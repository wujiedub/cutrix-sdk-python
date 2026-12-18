from collections.abc import Callable
from pathlib import Path

import httpx
import pytest

from cutrix import (
    AuthenticationError,
    Client,
    FAILED_CODE_MESSAGES,
    RateLimitError,
    SDKError,
    UploadVideoCompleteResponse,
    UploadVideoInitResponse,
    UploadVideoSTS,
    VideoTaskDetailResponse,
    VideoTranslateTaskResponse,
)
from cutrix.exceptions import APIError

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_SUCCESS_ENVELOPE = {
    "code": 0,
    "message": "success",
    "detail": {
        "task_id": 945,
        "required_minutes": 1,
        "video_duration_seconds": 16.767667,
    },
}

_TASK_DETAIL_ENVELOPE = {
    "code": 0,
    "message": "success",
    "detail": {
        "id": 945,
        "type": "one_click",
        "status": "pending",
        "created_at": "2026-03-25T12:00:00",
        "estimate_finish_time": "2026-03-25T12:05:00",
        "finished_at": None,
        "source_lang": "en",
        "target_lang": "zh",
        "input_video_duration": 16.767667,
        "name": "demo task",
        "failed_code": None,
        "input_video_jpg": "",
        "output_video_path": "",
        "input_video_path": "",
    },
}


def _make_client(handler: httpx.MockTransport | None = None) -> Client:
    transport = handler or httpx.MockTransport(
        lambda _: httpx.Response(200, json=_SUCCESS_ENVELOPE)
    )
    return Client(api_key="sk-test", http_client=httpx.Client(transport=transport))


def _patch_upload_pipeline(
    client: Client,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        client.video,
        "_init_upload_video",
        lambda _: UploadVideoInitResponse(
            upload_video_id="upload-123",
            upload_cos_key="videos/demo.mp4",
            sts=UploadVideoSTS(
                session_token="token",
                tmp_secret_id="secret-id",
                tmp_secret_key="secret-key",
                expired_time=1,
                start_time=1,
                bucket="bucket-123",
                region="ap-shanghai",
            ),
        ),
    )
    monkeypatch.setattr(client.video, "_upload_to_cos", lambda **_: None)
    monkeypatch.setattr(
        client.video,
        "_complete_upload_video",
        lambda upload_video_id: UploadVideoCompleteResponse(
            upload_video_id=upload_video_id,
            size=123,
            content_type="video/mp4",
            etag="etag",
            crc64="crc64",
            status="completed",
        ),
    )


# ---------------------------------------------------------------------------
# Happy-path tests
# ---------------------------------------------------------------------------


def test_translate_returns_typed_model(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client = _make_client()
    _patch_upload_pipeline(client, monkeypatch)
    file_path = tmp_path / "demo.mp4"
    file_path.write_bytes(b"fake video bytes")
    try:
        result = client.video.translate(
            file_path=file_path,
            target_lang="zh",
        )
    finally:
        client.close()

    assert isinstance(result, VideoTranslateTaskResponse)
    assert result.task_id == 945
    assert result.required_minutes == 1
    assert result.video_duration_seconds == pytest.approx(16.767667)


def test_translate_sends_correct_method_and_path(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(request)
        return httpx.Response(200, json=_SUCCESS_ENVELOPE)

    client = _make_client(httpx.MockTransport(handler))
    _patch_upload_pipeline(client, monkeypatch)
    file_path = tmp_path / "demo.mp4"
    file_path.write_bytes(b"fake video bytes")
    try:
        client.video.translate(file_path=file_path, target_lang="zh")
    finally:
        client.close()

    assert len(captured) == 1
    req = captured[0]
    assert req.method == "POST"
    assert req.url.path == "/v1/translate_video_task/create"


def test_translate_sends_auth_header(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(request)
        return httpx.Response(200, json=_SUCCESS_ENVELOPE)

    client = _make_client(httpx.MockTransport(handler))
    _patch_upload_pipeline(client, monkeypatch)
    file_path = tmp_path / "demo.mp4"
    file_path.write_bytes(b"fake video bytes")
    try:
        client.video.translate(file_path=file_path, target_lang="zh")
    finally:
        client.close()

    assert captured[0].headers["Authorization"] == "sk-test"


def test_translate_sends_required_form_fields(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(request)
        return httpx.Response(200, json=_SUCCESS_ENVELOPE)

    client = _make_client(httpx.MockTransport(handler))
    _patch_upload_pipeline(client, monkeypatch)
    file_path = tmp_path / "demo.mp4"
    file_path.write_bytes(b"fake video bytes")
    try:
        client.video.translate(
            file_path=file_path,
            target_lang="zh",
            source_lang="en",
            task_name="my task",
            add_subtitle=False,
            erase_original_subtitle=True,
            remove_cutrix_logo=False,
        )
    finally:
        client.close()

    content_type = captured[0].headers.get("content-type", "")
    assert "multipart/form-data" in content_type

    body = captured[0].read().decode()
    assert "upload-123" in body
    assert "zh" in body
    assert "en" in body
    assert "my task" in body
    assert 'name="is_logo"' in body
    assert "false" in body   # add_subtitle=False
    assert "true" in body    # erase_original_subtitle=True


def test_translate_source_lang_defaults_to_auto(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(request)
        return httpx.Response(200, json=_SUCCESS_ENVELOPE)

    client = _make_client(httpx.MockTransport(handler))
    _patch_upload_pipeline(client, monkeypatch)
    file_path = tmp_path / "demo.mp4"
    file_path.write_bytes(b"fake video bytes")
    try:
        client.video.translate(file_path=file_path, target_lang="zh")
    finally:
        client.close()

    body = captured[0].read().decode()
    assert "auto" in body


def test_translate_file_alias_uploads_then_creates_task(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: list[httpx.Request] = []
    upload_events: list[tuple[str, str]] = []
    progress_updates: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(request)
        return httpx.Response(200, json=_SUCCESS_ENVELOPE)

    client = _make_client(httpx.MockTransport(handler))
    file_path = tmp_path / "demo.mp4"
    file_path.write_bytes(b"fake video bytes")

    def fake_init(file_name: str) -> UploadVideoInitResponse:
        upload_events.append(("init", file_name))
        return UploadVideoInitResponse(
            upload_video_id="upload-123",
            upload_cos_key="videos/demo.mp4",
            sts=UploadVideoSTS(
                session_token="token",
                tmp_secret_id="secret-id",
                tmp_secret_key="secret-key",
                expired_time=1,
                start_time=1,
                bucket="bucket-123",
                region="ap-shanghai",
            ),
        )

    def fake_upload(
        *,
        file_path: Path,
        init: UploadVideoInitResponse,
        progress_callback: Callable[[int], None] | None,
    ) -> None:
        upload_events.append(("upload", str(file_path)))
        assert init.upload_video_id == "upload-123"
        assert progress_callback is not None
        progress_callback(47)

    def fake_complete(upload_video_id: str) -> UploadVideoCompleteResponse:
        upload_events.append(("complete", upload_video_id))
        return UploadVideoCompleteResponse(
            upload_video_id=upload_video_id,
            size=123,
            content_type="video/mp4",
            etag="etag",
            crc64="crc64",
            status="completed",
        )

    monkeypatch.setattr(client.video, "_init_upload_video", fake_init)
    monkeypatch.setattr(client.video, "_upload_to_cos", fake_upload)
    monkeypatch.setattr(client.video, "_complete_upload_video", fake_complete)

    try:
        result = client.video.translate_file(
            file_path=file_path,
            target_lang="zh",
            source_lang="en",
            task_name="local demo",
            progress_callback=progress_updates.append,
        )
    finally:
        client.close()

    assert isinstance(result, VideoTranslateTaskResponse)
    assert upload_events == [
        ("init", "demo.mp4"),
        ("upload", str(file_path)),
        ("complete", "upload-123"),
    ]
    assert progress_updates == [0, 47, 100]

    assert len(captured) == 1
    assert captured[0].url.path == "/v1/translate_video_task/create"
    body = captured[0].read().decode()
    assert "upload-123" in body
    assert "local demo" in body
    assert "https://example.com/video.mp4" not in body


def test_translate_file_raises_when_local_file_is_missing(tmp_path: Path) -> None:
    client = _make_client()
    missing = tmp_path / "missing.mp4"

    try:
        with pytest.raises(SDKError) as exc_info:
            client.video.translate_file(file_path=missing, target_lang="zh")
    finally:
        client.close()

    assert str(missing) in str(exc_info.value)


# ---------------------------------------------------------------------------
# Subtitle region tests
# ---------------------------------------------------------------------------


def _captured_handler(
    captured: list[httpx.Request],
) -> httpx.MockTransport:
    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(request)
        return httpx.Response(200, json=_SUCCESS_ENVELOPE)

    return httpx.MockTransport(handler)


def _multipart_value(body: str, field_name: str) -> str | None:
    """Return the value of a text part inside a multipart/form-data request body."""
    marker = f'name="{field_name}"'
    index = body.find(marker)
    if index == -1:
        return None
    remainder = body[index + len(marker):]
    _, value = remainder.split("\r\n\r\n", 1)
    return value.split("\r\n", 1)[0]


def _write_video(tmp_path: Path) -> Path:
    file_path = tmp_path / "demo.mp4"
    file_path.write_bytes(b"fake video bytes")
    return file_path


def test_translate_sends_subtitle_region_fields(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: list[httpx.Request] = []
    client = _make_client(_captured_handler(captured))
    _patch_upload_pipeline(client, monkeypatch)
    file_path = _write_video(tmp_path)
    try:
        client.video.translate(
            file_path=file_path,
            target_lang="zh",
            subtitle_region_top_left=(34, 477),
            subtitle_region_bottom_right=(282, 538),
        )
    finally:
        client.close()

    body = captured[-1].read().decode()
    assert _multipart_value(body, "erase_subtitle_type") == "region"
    assert _multipart_value(body, "erase_subtitle_region") == "[34,477,282,538]"


def test_translate_keeps_whole_screen_default_without_subtitle_region(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: list[httpx.Request] = []
    client = _make_client(_captured_handler(captured))
    _patch_upload_pipeline(client, monkeypatch)
    file_path = _write_video(tmp_path)
    try:
        client.video.translate(file_path=file_path, target_lang="zh")
    finally:
        client.close()

    body = captured[-1].read().decode()
    assert 'name="erase_subtitle_type"' not in body
    assert 'name="erase_subtitle_region"' not in body


def test_translate_maps_remove_cutrix_logo_inversely_to_is_logo(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """``is_logo`` is the keep-logo flag: it inverts ``remove_cutrix_logo``."""
    captured: list[httpx.Request] = []
    client = _make_client(_captured_handler(captured))
    _patch_upload_pipeline(client, monkeypatch)
    file_path = _write_video(tmp_path)
    try:
        # Default (False) keeps the logo, so is_logo stays true.
        client.video.translate(file_path=file_path, target_lang="zh")
        assert _multipart_value(captured[-1].read().decode(), "is_logo") == "true"

        # Asking to remove the logo clears is_logo.
        client.video.translate(
            file_path=file_path, target_lang="zh", remove_cutrix_logo=True
        )
        assert _multipart_value(captured[-1].read().decode(), "is_logo") == "false"
    finally:
        client.close()


def test_translate_formats_fractional_subtitle_region_coordinates(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: list[httpx.Request] = []
    client = _make_client(_captured_handler(captured))
    _patch_upload_pipeline(client, monkeypatch)
    file_path = _write_video(tmp_path)
    try:
        client.video.translate(
            file_path=file_path,
            target_lang="zh",
            subtitle_region_top_left=(34.5, 477),
            subtitle_region_bottom_right=(282.0, 538),
        )
    finally:
        client.close()

    body = captured[-1].read().decode()
    assert _multipart_value(body, "erase_subtitle_region") == "[34.5,477,282,538]"


@pytest.mark.parametrize(
    ("top_left", "bottom_right", "expected"),
    [
        ((34, 477), None, "must be provided together"),
        (None, (282, 538), "must be provided together"),
        ((34, 477), (34, 538), "must be to the bottom-right"),
        ((34, 477), (282, 400), "must be to the bottom-right"),
        ((-1, 477), (282, 538), "must not be negative"),
        (("a", 477), (282, 538), "must be a number of pixels"),
        ((34,), (282, 538), "must be an (x, y) pair"),
    ],
)
def test_translate_rejects_invalid_subtitle_region(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    top_left: object,
    bottom_right: object,
    expected: str,
) -> None:
    captured: list[httpx.Request] = []
    client = _make_client(_captured_handler(captured))
    _patch_upload_pipeline(client, monkeypatch)
    file_path = _write_video(tmp_path)
    try:
        with pytest.raises(SDKError) as exc_info:
            client.video.translate(
                file_path=file_path,
                target_lang="zh",
                subtitle_region_top_left=top_left,  # type: ignore[arg-type]
                subtitle_region_bottom_right=bottom_right,  # type: ignore[arg-type]
            )
    finally:
        client.close()

    assert expected in str(exc_info.value)
    # The region is validated before the upload, so nothing was sent to the API.
    assert captured == []


def test_translate_file_forwards_subtitle_region(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: list[httpx.Request] = []
    client = _make_client(_captured_handler(captured))
    _patch_upload_pipeline(client, monkeypatch)
    file_path = _write_video(tmp_path)
    try:
        client.video.translate_file(
            file_path=file_path,
            target_lang="zh",
            subtitle_region_top_left=(130, 925),
            subtitle_region_bottom_right=(609, 1101),
        )
    finally:
        client.close()

    body = captured[-1].read().decode()
    assert _multipart_value(body, "erase_subtitle_type") == "region"
    assert _multipart_value(body, "erase_subtitle_region") == "[130,925,609,1101]"


# ---------------------------------------------------------------------------
# Subtitle (origin_srt / target_srt) upload tests
# ---------------------------------------------------------------------------


def _write_srt(tmp_path: Path, name: str, content: str) -> Path:
    srt_path = tmp_path / name
    srt_path.write_text(content, encoding="utf-8")
    return srt_path


def _multipart_file_part(body: str, field_name: str) -> str | None:
    """Return the raw bytes of a *file* part, or ``None`` when the field is absent.

    A file part carries ``filename=`` in its Content-Disposition, followed by any
    extra headers (e.g. ``Content-Type``) and a blank line before the content,
    which runs up to the next ``\r\n--`` boundary delimiter.
    """
    import re

    match = re.search(
        rf'name="{field_name}"; filename="[^"]*".*?\r\n\r\n(.*?)\r\n--',
        body,
        flags=re.DOTALL,
    )
    return match.group(1) if match else None


def test_translate_uploads_origin_srt(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: list[httpx.Request] = []
    client = _make_client(_captured_handler(captured))
    _patch_upload_pipeline(client, monkeypatch)
    file_path = _write_video(tmp_path)
    srt = "1\n00:00:01,000 --> 00:00:02,000\nHola\n"
    srt_path = _write_srt(tmp_path, "source.srt", srt)
    try:
        client.video.translate(
            file_path=file_path,
            target_lang="zh",
            origin_srt=srt_path,
        )
    finally:
        client.close()

    body = captured[-1].read().decode()
    assert 'name="origin_srt"; filename="source.srt"' in body
    assert _multipart_file_part(body, "origin_srt") == srt


def test_translate_uploads_target_srt(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: list[httpx.Request] = []
    client = _make_client(_captured_handler(captured))
    _patch_upload_pipeline(client, monkeypatch)
    file_path = _write_video(tmp_path)
    srt = "1\n00:00:01,000 --> 00:00:02,000\n\u4f60\u597d\n"
    srt_path = _write_srt(tmp_path, "target.srt", srt)
    try:
        client.video.translate(
            file_path=file_path,
            target_lang="zh",
            target_srt=srt_path,
        )
    finally:
        client.close()

    body = captured[-1].read().decode()
    assert 'name="target_srt"; filename="target.srt"' in body
    assert _multipart_file_part(body, "target_srt") == srt


def test_translate_uploads_both_srt_files(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: list[httpx.Request] = []
    client = _make_client(_captured_handler(captured))
    _patch_upload_pipeline(client, monkeypatch)
    file_path = _write_video(tmp_path)
    origin = _write_srt(tmp_path, "o.srt", "origin text\n")
    target = _write_srt(tmp_path, "t.srt", "target text\n")
    try:
        client.video.translate(
            file_path=file_path,
            target_lang="zh",
            origin_srt=origin,
            target_srt=target,
        )
    finally:
        client.close()

    body = captured[-1].read().decode()
    assert _multipart_file_part(body, "origin_srt") == "origin text\n"
    assert _multipart_file_part(body, "target_srt") == "target text\n"


def test_translate_omits_srt_parts_when_not_provided(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: list[httpx.Request] = []
    client = _make_client(_captured_handler(captured))
    _patch_upload_pipeline(client, monkeypatch)
    file_path = _write_video(tmp_path)
    try:
        client.video.translate(file_path=file_path, target_lang="zh")
    finally:
        client.close()

    body = captured[-1].read().decode()
    assert 'name="origin_srt"' not in body
    assert 'name="target_srt"' not in body


def test_translate_raises_when_origin_srt_missing(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: list[httpx.Request] = []
    client = _make_client(_captured_handler(captured))
    _patch_upload_pipeline(client, monkeypatch)
    file_path = _write_video(tmp_path)
    missing = tmp_path / "nope.srt"
    try:
        with pytest.raises(SDKError) as exc_info:
            client.video.translate(
                file_path=file_path,
                target_lang="zh",
                origin_srt=missing,
            )
    finally:
        client.close()

    assert str(missing) in str(exc_info.value)
    assert "origin_srt" in str(exc_info.value)
    # The .srt is read before the upload, so a missing file sends nothing.
    assert captured == []


def test_translate_file_forwards_srt_files(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: list[httpx.Request] = []
    client = _make_client(_captured_handler(captured))
    _patch_upload_pipeline(client, monkeypatch)
    file_path = _write_video(tmp_path)
    origin = _write_srt(tmp_path, "o.srt", "forwarded origin\n")
    target = _write_srt(tmp_path, "t.srt", "forwarded target\n")
    try:
        client.video.translate_file(
            file_path=file_path,
            target_lang="zh",
            origin_srt=origin,
            target_srt=target,
        )
    finally:
        client.close()

    body = captured[-1].read().decode()
    assert _multipart_file_part(body, "origin_srt") == "forwarded origin\n"
    assert _multipart_file_part(body, "target_srt") == "forwarded target\n"


def test_translate_parses_input_srt_flags(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The server echoes whether it accepted each uploaded subtitle."""
    envelope = {
        "code": 0,
        "message": "success",
        "detail": {
            "task_id": 945,
            "required_minutes": 1,
            "video_duration_seconds": 43.33,
            "has_input_srt": True,
            "has_input_target_srt": False,
        },
    }
    client = _make_client(httpx.MockTransport(lambda _: httpx.Response(200, json=envelope)))
    _patch_upload_pipeline(client, monkeypatch)
    file_path = _write_video(tmp_path)
    origin = _write_srt(tmp_path, "o.srt", "origin\n")
    try:
        result = client.video.translate(
            file_path=file_path,
            target_lang="zh",
            origin_srt=origin,
        )
    finally:
        client.close()

    assert result.has_input_srt is True
    assert result.has_input_target_srt is False


# ---------------------------------------------------------------------------
# URL-based creation tests
# ---------------------------------------------------------------------------


def _fail_if_upload_called(client: Client, monkeypatch: pytest.MonkeyPatch) -> None:
    """Make any upload-pipeline call blow up, proving the URL path skips the upload."""

    def _boom(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("URL creation must not run the upload pipeline")

    monkeypatch.setattr(client.video, "_init_upload_video", _boom)
    monkeypatch.setattr(client.video, "_upload_to_cos", _boom)
    monkeypatch.setattr(client.video, "_complete_upload_video", _boom)


def test_translate_with_url_skips_upload_and_sends_url(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: list[httpx.Request] = []
    client = _make_client(_captured_handler(captured))
    _fail_if_upload_called(client, monkeypatch)
    try:
        result = client.video.translate(
            url="https://cdn.example.com/demo.mp4",
            target_lang="zh",
        )
    finally:
        client.close()

    assert isinstance(result, VideoTranslateTaskResponse)
    assert len(captured) == 1
    assert captured[0].url.path == "/v1/translate_video_task/create"
    body = captured[0].read().decode()
    assert _multipart_value(body, "url") == "https://cdn.example.com/demo.mp4"
    assert _multipart_value(body, "upload_video_id") == ""


def test_translate_with_url_does_not_fire_progress_callback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: list[httpx.Request] = []
    client = _make_client(_captured_handler(captured))
    _fail_if_upload_called(client, monkeypatch)
    progress: list[int] = []
    try:
        client.video.translate(
            url="https://cdn.example.com/demo.mp4",
            target_lang="zh",
            progress_callback=progress.append,
        )
    finally:
        client.close()

    assert progress == []


def test_translate_with_url_uses_extended_timeout(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """URL create is a slow server-side download, so it must not stay on 30s."""
    captured: list[httpx.Request] = []
    client = _make_client(_captured_handler(captured))
    _fail_if_upload_called(client, monkeypatch)
    try:
        client.video.translate(
            url="https://cdn.example.com/demo.mp4",
            target_lang="zh",
        )
    finally:
        client.close()

    assert len(captured) == 1
    timeout = captured[0].extensions["timeout"]
    assert timeout["read"] == 300.0
    assert timeout["connect"] == 300.0


def test_translate_with_url_respects_larger_client_timeout(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A caller-configured timeout longer than 300s must win (only raise, never lower)."""
    captured: list[httpx.Request] = []
    client = Client(
        api_key="sk-test",
        timeout=600.0,
        http_client=httpx.Client(transport=_captured_handler(captured)),
    )
    _fail_if_upload_called(client, monkeypatch)
    try:
        client.video.translate(
            url="https://cdn.example.com/demo.mp4",
            target_lang="zh",
        )
    finally:
        client.close()

    assert captured[0].extensions["timeout"]["read"] == 600.0


def test_translate_with_file_path_keeps_default_timeout(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The extended timeout applies to URL only; the upload path keeps the client default."""
    captured: list[httpx.Request] = []
    client = _make_client(_captured_handler(captured))
    _patch_upload_pipeline(client, monkeypatch)
    file_path = tmp_path / "demo.mp4"
    file_path.write_bytes(b"fake video bytes")
    try:
        client.video.translate(file_path=file_path, target_lang="zh")
    finally:
        client.close()

    assert captured[0].extensions["timeout"]["read"] == 30.0


def test_translate_with_url_parses_downloading_status(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    envelope = {
        "code": 0,
        "message": "success",
        "detail": {
            "task_id": 232466,
            "required_minutes": 1,
            "video_duration_seconds": 43.33,
            "status": "downloading",
        },
    }
    client = _make_client(httpx.MockTransport(lambda _: httpx.Response(200, json=envelope)))
    _fail_if_upload_called(client, monkeypatch)
    try:
        result = client.video.translate(
            url="https://cdn.example.com/demo.mp4",
            target_lang="zh",
        )
    finally:
        client.close()

    assert result.status == "downloading"


def test_translate_with_url_still_sends_srt_files(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: list[httpx.Request] = []
    client = _make_client(_captured_handler(captured))
    _fail_if_upload_called(client, monkeypatch)
    origin = _write_srt(tmp_path, "o.srt", "url origin\n")
    try:
        client.video.translate(
            url="https://cdn.example.com/demo.mp4",
            target_lang="zh",
            origin_srt=origin,
        )
    finally:
        client.close()

    body = captured[-1].read().decode()
    assert _multipart_value(body, "url") == "https://cdn.example.com/demo.mp4"
    assert _multipart_file_part(body, "origin_srt") == "url origin\n"


def test_translate_file_alias_forwards_url(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: list[httpx.Request] = []
    client = _make_client(_captured_handler(captured))
    _fail_if_upload_called(client, monkeypatch)
    try:
        client.video.translate_file(
            url="https://cdn.example.com/demo.mp4",
            target_lang="zh",
        )
    finally:
        client.close()

    body = captured[-1].read().decode()
    assert _multipart_value(body, "url") == "https://cdn.example.com/demo.mp4"


def test_translate_rejects_both_file_path_and_url(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: list[httpx.Request] = []
    client = _make_client(_captured_handler(captured))
    _fail_if_upload_called(client, monkeypatch)
    file_path = _write_video(tmp_path)
    try:
        with pytest.raises(SDKError) as exc_info:
            client.video.translate(
                file_path=file_path,
                url="https://cdn.example.com/demo.mp4",
                target_lang="zh",
            )
    finally:
        client.close()

    assert "not both" in str(exc_info.value)
    assert captured == []


def test_translate_requires_file_path_or_url() -> None:
    captured: list[httpx.Request] = []
    client = _make_client(_captured_handler(captured))
    try:
        with pytest.raises(SDKError) as exc_info:
            client.video.translate(target_lang="zh")
    finally:
        client.close()

    assert "Provide one of" in str(exc_info.value)
    assert captured == []


@pytest.mark.parametrize(
    "bad_url",
    ["", "ftp://cdn.example.com/demo.mp4", "cdn.example.com/demo.mp4", "//cdn.example.com"],
)
def test_translate_rejects_non_http_url(
    bad_url: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: list[httpx.Request] = []
    client = _make_client(_captured_handler(captured))
    _fail_if_upload_called(client, monkeypatch)
    try:
        with pytest.raises(SDKError) as exc_info:
            client.video.translate(url=bad_url, target_lang="zh")
    finally:
        client.close()

    assert "http://" in str(exc_info.value) or "https://" in str(exc_info.value)
    # The scheme is validated before any request, so nothing was sent.
    assert captured == []


def test_get_task_returns_typed_model() -> None:
    transport = httpx.MockTransport(lambda _: httpx.Response(200, json=_TASK_DETAIL_ENVELOPE))
    client = Client(api_key="sk-test", http_client=httpx.Client(transport=transport))
    try:
        result = client.video.get_task(task_id=945)
    finally:
        client.close()

    assert isinstance(result, VideoTaskDetailResponse)
    assert result.id == 945
    assert result.status == "pending"
    assert result.target_lang == "zh"
    assert result.input_video_duration == pytest.approx(16.767667)
    assert result.failed_message is None


def test_get_task_exposes_failed_message_for_known_failed_code() -> None:
    envelope = {
        **_TASK_DETAIL_ENVELOPE,
        "detail": {
            **_TASK_DETAIL_ENVELOPE["detail"],
            "status": "failed",
            "failed_code": 2002,
        },
    }
    transport = httpx.MockTransport(lambda _: httpx.Response(200, json=envelope))
    client = Client(api_key="sk-test", http_client=httpx.Client(transport=transport))
    try:
        result = client.video.get_task(task_id=945)
    finally:
        client.close()

    assert result.failed_code == 2002
    assert result.failed_message == (
        "No audio was detected. Please make sure the video contains an audio track."
    )


def test_failed_code_messages_export_contains_known_codes() -> None:
    assert FAILED_CODE_MESSAGES["2001"] == (
        "Automatic language detection failed. Please select the source language manually "
        "and try again."
    )
    assert FAILED_CODE_MESSAGES["2005"] == (
        "The source and target languages are the same, so translation is not needed."
    )


def test_get_task_sends_correct_method_path_and_form_data() -> None:
    captured: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(request)
        return httpx.Response(200, json=_TASK_DETAIL_ENVELOPE)

    transport = httpx.Client(transport=httpx.MockTransport(handler))
    client = Client(api_key="sk-test", http_client=transport)
    try:
        client.video.get_task(task_id=945)
    finally:
        client.close()

    assert len(captured) == 1
    req = captured[0]
    assert req.method == "POST"
    assert req.url.path == "/v1/get_video_task"
    assert req.headers["Authorization"] == "sk-test"
    body = req.read().decode()
    assert "945" in body


def test_get_task_rate_limits_high_frequency_calls(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: list[httpx.Request] = []
    monotonic_values = iter([100.0, 100.2])
    sleep_calls: list[float] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(request)
        return httpx.Response(200, json=_TASK_DETAIL_ENVELOPE)

    def fake_monotonic() -> float:
        return next(monotonic_values)

    def fake_sleep(seconds: float) -> None:
        sleep_calls.append(seconds)

    transport = httpx.Client(transport=httpx.MockTransport(handler))
    client = Client(api_key="sk-test", http_client=transport)
    monkeypatch.setattr("cutrix.resources.video.time.monotonic", fake_monotonic)
    monkeypatch.setattr("cutrix.resources.video.time.sleep", fake_sleep)
    try:
        client.video.get_task(task_id=945)
        client.video.get_task(task_id=946)
    finally:
        client.close()

    assert len(captured) == 2
    assert sleep_calls == [pytest.approx(0.8)]


# ---------------------------------------------------------------------------
# Error-mapping tests
# ---------------------------------------------------------------------------


def test_translate_maps_authentication_errors(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    transport = httpx.MockTransport(
        lambda _: httpx.Response(401, json={"error": {"message": "Invalid API key"}})
    )
    client = Client(api_key="bad-key", http_client=httpx.Client(transport=transport))
    _patch_upload_pipeline(client, monkeypatch)
    file_path = tmp_path / "demo.mp4"
    file_path.write_bytes(b"fake video bytes")
    try:
        with pytest.raises(AuthenticationError) as exc_info:
            client.video.translate(file_path=file_path, target_lang="zh")
    finally:
        client.close()

    assert exc_info.value.status_code == 401
    assert exc_info.value.message == "Invalid API key"


def test_translate_maps_rate_limit_errors(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    transport = httpx.MockTransport(
        lambda _: httpx.Response(429, json={"message": "Too many requests"})
    )
    client = Client(api_key="sk-test", http_client=httpx.Client(transport=transport))
    _patch_upload_pipeline(client, monkeypatch)
    file_path = tmp_path / "demo.mp4"
    file_path.write_bytes(b"fake video bytes")
    try:
        with pytest.raises(RateLimitError) as exc_info:
            client.video.translate(file_path=file_path, target_lang="zh")
    finally:
        client.close()

    assert exc_info.value.status_code == 429
    assert exc_info.value.message == "Too many requests"


def test_translate_raises_on_nonzero_api_code(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A 200 response with code != 0 should raise APIError."""
    transport = httpx.MockTransport(
        lambda _: httpx.Response(
            200, json={"code": 1001, "message": "Insufficient credits", "detail": None}
        )
    )
    client = Client(api_key="sk-test", http_client=httpx.Client(transport=transport))
    _patch_upload_pipeline(client, monkeypatch)
    file_path = tmp_path / "demo.mp4"
    file_path.write_bytes(b"fake video bytes")
    try:
        with pytest.raises(APIError) as exc_info:
            client.video.translate(file_path=file_path, target_lang="zh")
    finally:
        client.close()

    assert "Insufficient credits" in exc_info.value.message
