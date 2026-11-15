from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path
from typing import Any

from cutrix import Client

SUCCESS_STATUSES = {"succeed"}
FAILURE_STATUSES = {"failed"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Create a live Cutrix video translation task from a local file."
    )
    parser.add_argument(
        "--api-key",
        default=os.environ.get("CUTRIX_API_KEY"),
        help="Cutrix API key. Defaults to CUTRIX_API_KEY.",
    )
    parser.add_argument(
        "--base-url",
        default=os.environ.get("CUTRIX_BASE_URL", "https://www.cutrix.cc/v1"),
        help="Cutrix API base URL. Defaults to CUTRIX_BASE_URL or the public API URL.",
    )
    parser.add_argument(
        "--file-path",
        required=True,
        help="Local video file path to upload.",
    )
    parser.add_argument(
        "--target-lang",
        default="zh",
        help="Target language code. Defaults to zh.",
    )
    parser.add_argument(
        "--source-lang",
        default="auto",
        help="Source language code. Defaults to auto.",
    )
    parser.add_argument(
        "--task-name",
        default=None,
        help="Optional task name shown in Cutrix.",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=120.0,
        help="Request timeout in seconds. Defaults to 120.",
    )
    parser.add_argument(
        "--wait-timeout",
        type=float,
        default=600.0,
        help="Max seconds to wait for task completion. Defaults to 600.",
    )
    parser.add_argument(
        "--poll-interval",
        type=float,
        default=5.0,
        help="Polling interval in seconds when querying task status. Defaults to 5.",
    )
    parser.add_argument(
        "--no-subtitle",
        action="store_true",
        help="Disable burned-in translated subtitles.",
    )
    parser.add_argument(
        "--erase-original-subtitle",
        action="store_true",
        help="Erase hard-coded subtitles from the source video before translating.",
    )
    parser.add_argument(
        "--subtitle-region",
        type=float,
        nargs=4,
        metavar=("X1", "Y1", "X2", "Y2"),
        default=None,
        help=(
            "Subtitle area in source-video pixels: top-left corner (X1, Y1) and "
            "bottom-right corner (X2, Y2). Use together with "
            "--erase-original-subtitle."
        ),
    )
    return parser.parse_args()


def _region_corner(region: list[float] | None, index: int) -> tuple[float, float] | None:
    """Pick one (x, y) corner out of the flat --subtitle-region values."""
    if region is None:
        return None
    return (region[index * 2], region[index * 2 + 1])


def _sentence_summary(client: Client, task_id: int) -> dict[str, Any]:
    """Reduce the sentence list to what a smoke check needs; timestamps are milliseconds."""
    result = client.video.get_sentence_list(task_id=task_id)
    first = result.sentence_list[0].model_dump() if result.sentence_list else None
    return {
        "time_unit": result.time_unit,
        "sentence_count": result.sentence_count,
        "first_sentence": first,
    }


def _collect_artifacts(client: Client, task_id: int) -> dict[str, Any]:
    """Best-effort read of the artifact endpoints for a finished task.

    Each artifact can be legitimately unavailable — a free plan rejects the subtitle
    download, an intermediate result may still be settling — so a failure is recorded as
    ``{"error": ...}`` instead of aborting the live check.
    """
    attempts: tuple[tuple[str, Any], ...] = (
        (
            "srt_download_url",
            lambda: client.video.get_srt_download_url(task_id=task_id).url,
        ),
        (
            "voice_download_url",
            lambda: client.video.get_voice_download_url(task_id=task_id).url,
        ),
        ("sentence_list", lambda: _sentence_summary(client, task_id)),
    )

    artifacts: dict[str, Any] = {}
    for name, call in attempts:
        try:
            artifacts[name] = call()
        except Exception as exc:
            artifacts[name] = {"error": getattr(exc, "message", str(exc))}
    return artifacts


def main() -> int:
    args = parse_args()
    if not args.api_key:
        print(
            json.dumps(
                {
                    "ok": False,
                    "error": "Missing API key. Pass --api-key or set CUTRIX_API_KEY.",
                }
            )
        )
        return 2

    file_path = Path(args.file_path).expanduser()
    if not file_path.is_file():
        print(
            json.dumps(
                {
                    "ok": False,
                    "error": f"Local file does not exist: {file_path}",
                },
                ensure_ascii=False,
            )
        )
        return 2
    if args.wait_timeout <= 0:
        print(json.dumps({"ok": False, "error": "--wait-timeout must be greater than 0."}))
        return 2
    if args.poll_interval <= 0:
        print(json.dumps({"ok": False, "error": "--poll-interval must be greater than 0."}))
        return 2

    progress_updates: list[int] = []

    def on_progress(percent: int) -> None:
        progress_updates.append(percent)
        print(json.dumps({"event": "upload_progress", "percent": percent}, ensure_ascii=False), flush=True)

    try:
        client = Client(
            api_key=args.api_key,
            base_url=args.base_url,
            timeout=args.timeout,
        )
        try:
            result = client.video.translate(
                file_path=file_path,
                target_lang=args.target_lang,
                source_lang=args.source_lang,
                task_name=args.task_name,
                add_subtitle=not args.no_subtitle,
                erase_original_subtitle=args.erase_original_subtitle,
                subtitle_region_top_left=_region_corner(args.subtitle_region, 0),
                subtitle_region_bottom_right=_region_corner(args.subtitle_region, 1),
                progress_callback=on_progress,
            )
            print(
                json.dumps(
                    {
                        "event": "task_created",
                        "task_id": result.task_id,
                        "required_minutes": result.required_minutes,
                        "video_duration_seconds": result.video_duration_seconds,
                        "progress_updates": progress_updates,
                    },
                    ensure_ascii=False,
                ),
                flush=True,
            )

            deadline = time.monotonic() + args.wait_timeout
            while True:
                task = client.video.get_task(task_id=result.task_id)
                print(
                    json.dumps(
                        {
                            "event": "task_polled",
                            "task_id": task.id,
                            "status": task.status,
                            "failed_code": task.failed_code,
                        },
                        ensure_ascii=False,
                        default=str,
                    ),
                    flush=True,
                )
                status = (task.status or "").strip().lower()
                if status in SUCCESS_STATUSES or status in FAILURE_STATUSES:
                    break

                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise RuntimeError(
                        f"Timed out waiting for task {result.task_id} after "
                        f"{args.wait_timeout} seconds."
                    )
                time.sleep(min(args.poll_interval, remaining))

            artifacts = (
                _collect_artifacts(client, result.task_id)
                if status in SUCCESS_STATUSES
                else {}
            )
        finally:
            client.close()
    except Exception as exc:
        payload: dict[str, Any] = {
            "ok": False,
            "type": type(exc).__name__,
            "message": getattr(exc, "message", str(exc)),
            "status_code": getattr(exc, "status_code", None),
            "raw_response": getattr(exc, "raw_response", None),
        }
        print(json.dumps(payload, ensure_ascii=False, default=str), flush=True)
        return 1

    final_status = (task.status or "").strip().lower()
    task_succeeded = final_status in SUCCESS_STATUSES
    print(
        json.dumps(
            {
                "ok": task_succeeded,
                "file_path": str(file_path),
                "task_id": task.id,
                "status": task.status,
                "type": task.type,
                "name": task.name,
                "source_lang": task.source_lang,
                "target_lang": task.target_lang,
                "input_video_duration": task.input_video_duration,
                "output_video_path": task.output_video_path,
                "input_video_path": task.input_video_path,
                "failed_code": task.failed_code,
                "created_at": task.created_at,
                "estimate_finish_time": task.estimate_finish_time,
                "finished_at": task.finished_at,
                "artifacts": artifacts,
                "progress_updates": progress_updates,
            },
            ensure_ascii=False,
            default=str,
        ),
        flush=True,
    )
    return 0 if task_succeeded else 1


if __name__ == "__main__":
    sys.exit(main())
