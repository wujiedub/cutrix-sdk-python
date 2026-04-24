from __future__ import annotations

import argparse
import json
import os
import sys
import time
from typing import Any

from cutrix import Client

SUCCESS_STATUSES = {"succeed"}
FAILURE_STATUSES = {"failed"}


def _task_payload(task: Any) -> dict[str, Any]:
    if hasattr(task, "model_dump") and callable(task.model_dump):
        payload = dict(task.model_dump())
    else:
        payload = dict(getattr(task, "__dict__", {}))

    payload["task_id"] = getattr(task, "task_id", getattr(task, "id", None))
    payload["failed_message"] = getattr(task, "failed_message", None)
    return payload


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Create a live Cutrix video translation task from a video URL."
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
        "--url",
        required=True,
        help="Public video URL used to create the task.",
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
        "--remove-background-audio",
        action="store_true",
        help="Remove background audio from the source video before translating.",
    )
    return parser.parse_args()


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

    if args.wait_timeout <= 0:
        print(json.dumps({"ok": False, "error": "--wait-timeout must be greater than 0."}))
        return 2
    if args.poll_interval <= 0:
        print(json.dumps({"ok": False, "error": "--poll-interval must be greater than 0."}))
        return 2

    video_url = args.url.strip()
    if not video_url:
        print(json.dumps({"ok": False, "error": "--url must not be empty."}))
        return 2

    try:
        client = Client(
            api_key=args.api_key,
            base_url=args.base_url,
            timeout=args.timeout,
        )
        try:
            result = client.video.translate(
                url=video_url,
                target_lang=args.target_lang,
                source_lang=args.source_lang,
                task_name=args.task_name,
                add_subtitle=not args.no_subtitle,
                erase_original_subtitle=args.erase_original_subtitle,
                remove_background_audio=args.remove_background_audio,
            )
            print(
                json.dumps(
                    {
                        "event": "task_created",
                        "url": video_url,
                        "task_id": result.task_id,
                        "required_minutes": result.required_minutes,
                        "video_duration_seconds": result.video_duration_seconds,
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
    task_payload = _task_payload(task)
    print(
        json.dumps(
            {
                "ok": task_succeeded,
                "url": video_url,
                **task_payload,
            },
            ensure_ascii=False,
            default=str,
        ),
        flush=True,
    )
    return 0 if task_succeeded else 1


if __name__ == "__main__":
    sys.exit(main())
