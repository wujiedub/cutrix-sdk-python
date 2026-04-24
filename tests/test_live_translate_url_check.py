from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path


def _load_script_module():
    script_path = (
        Path(__file__).resolve().parent.parent / "scripts" / "live_translate_url_check.py"
    )
    spec = importlib.util.spec_from_file_location("live_translate_url_check", script_path)
    if spec is None or spec.loader is None:
        raise AssertionError("Failed to load script module spec.")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_main_returns_2_when_api_key_missing(monkeypatch, capsys) -> None:
    module = _load_script_module()
    monkeypatch.setattr(sys, "argv", ["live_translate_url_check.py", "--url", "https://example.com/demo.mp4"])
    monkeypatch.delenv("CUTRIX_API_KEY", raising=False)

    exit_code = module.main()
    output = capsys.readouterr().out

    assert exit_code == 2
    assert "Missing API key" in output


def test_main_submits_url_and_polls_until_succeed(monkeypatch, capsys) -> None:
    module = _load_script_module()
    call_log: list[tuple[str, object]] = []

    class _Result:
        task_id = 123
        required_minutes = 1
        video_duration_seconds = 10.5

    class _Task:
        id = 123
        status = "succeed"
        type = "one_click"
        name = "demo"
        source_lang = "en"
        target_lang = "zh"
        input_video_duration = 10.5
        output_video_path = "https://example.com/output.mp4"
        input_video_path = "https://example.com/input.mp4"
        failed_code = None
        created_at = None
        estimate_finish_time = None
        finished_at = None
        failed_message = None

        def model_dump(self) -> dict[str, object]:
            return {
                "id": self.id,
                "status": self.status,
                "type": self.type,
                "name": self.name,
                "source_lang": self.source_lang,
                "target_lang": self.target_lang,
                "input_video_duration": self.input_video_duration,
                "output_video_path": self.output_video_path,
                "input_video_path": self.input_video_path,
                "failed_code": self.failed_code,
                "created_at": self.created_at,
                "estimate_finish_time": self.estimate_finish_time,
                "finished_at": self.finished_at,
                "extra_field": "extra-value",
            }

    class _VideoAPI:
        def translate(self, **kwargs):
            call_log.append(("translate", kwargs))
            return _Result()

        def get_task(self, *, task_id: int):
            call_log.append(("get_task", task_id))
            return _Task()

    class _FakeClient:
        def __init__(self, **kwargs):
            call_log.append(("client_init", kwargs))
            self.video = _VideoAPI()

        def close(self) -> None:
            call_log.append(("close", None))

    monkeypatch.setattr(module, "Client", _FakeClient)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "live_translate_url_check.py",
            "--api-key",
            "sk-test",
            "--url",
            "https://example.com/demo.mp4",
            "--target-lang",
            "zh",
        ],
    )

    exit_code = module.main()
    output = capsys.readouterr().out

    assert exit_code == 0
    assert '"ok": true' in output
    assert any(name == "translate" for name, _ in call_log)
    translate_call = [item for item in call_log if item[0] == "translate"][0][1]
    assert translate_call["url"] == "https://example.com/demo.mp4"
    assert translate_call["target_lang"] == "zh"
    assert translate_call["remove_background_audio"] is False
    final_payload = json.loads(output.strip().splitlines()[-1])
    assert final_payload["extra_field"] == "extra-value"


def test_main_passes_remove_background_audio_when_flag_enabled(monkeypatch, capsys) -> None:
    module = _load_script_module()
    call_log: list[tuple[str, object]] = []

    class _Result:
        task_id = 123
        required_minutes = 1
        video_duration_seconds = 10.5

    class _Task:
        id = 123
        status = "succeed"
        failed_code = None

        def model_dump(self) -> dict[str, object]:
            return {"id": self.id, "status": self.status}

    class _VideoAPI:
        def translate(self, **kwargs):
            call_log.append(("translate", kwargs))
            return _Result()

        def get_task(self, *, task_id: int):
            call_log.append(("get_task", task_id))
            return _Task()

    class _FakeClient:
        def __init__(self, **kwargs):
            self.video = _VideoAPI()

        def close(self) -> None:
            return None

    monkeypatch.setattr(module, "Client", _FakeClient)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "live_translate_url_check.py",
            "--api-key",
            "sk-test",
            "--url",
            "https://example.com/demo.mp4",
            "--remove-background-audio",
        ],
    )

    exit_code = module.main()
    _ = capsys.readouterr().out
    assert exit_code == 0

    translate_call = [item for item in call_log if item[0] == "translate"][0][1]
    assert translate_call["remove_background_audio"] is True
