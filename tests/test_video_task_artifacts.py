from __future__ import annotations

import httpx
import pytest

from cutrix import Client, SentenceListResponse, TaskDownloadUrlResponse
from cutrix.exceptions import APIError

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

_SRT_ENVELOPE = {
    "code": 0,
    "message": "success",
    "detail": {
        "url": "https://bucket.cos.ap-shanghai.myqcloud.com/output_translated.srt"
        "?q-sign-algorithm=sha1&q-sign-time=1760000000;1760043200"
    },
}

_VOICE_ENVELOPE = {
    "code": 0,
    "message": "success",
    "detail": {
        "url": "https://bucket.cos.ap-shanghai.myqcloud.com/translated_voice.wav"
        "?q-sign-algorithm=sha1&q-sign-time=1760000000;1760043200"
    },
}

_SENTENCE_LIST_ENVELOPE = {
    "code": 0,
    "message": "success",
    "detail": {
        "task_id": 232466,
        "task_status": "succeed",
        "time_unit": "milliseconds",
        "sentence_count": 2,
        "sentence_list": [
            {
                "start": 400.0,
                "end": 3700.0,
                "speaker": "1",
                "text": "Algunos vikingos se hacían surcos en la madera.",
                "translated_text": "Some Vikings carved grooves in the wood.",
            },
            {
                "start": 3700.0,
                "end": 6100.0,
                "speaker": "2",
                "text": "Otros grababan runas.",
                "translated_text": "Others carved runes.",
            },
        ],
    },
}


def _capturing_client(response: dict) -> tuple[Client, list]:
    captured: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(request)
        return httpx.Response(200, json=response)

    client = Client(
        api_key="sk-test",
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )
    return client, captured


def _multipart_value(body: str, field_name: str) -> str | None:
    """Return the value of a text part inside a multipart/form-data request body."""
    marker = f'name="{field_name}"'
    index = body.find(marker)
    if index == -1:
        return None
    remainder = body[index + len(marker):]
    _, value = remainder.split("\r\n\r\n", 1)
    return value.split("\r\n", 1)[0]


@pytest.mark.parametrize(
    ("method_name", "path", "envelope"),
    [
        ("get_srt_download_url", "/v1/get_task_srt_download_url", _SRT_ENVELOPE),
        ("get_voice_download_url", "/v1/get_task_voice_download_url", _VOICE_ENVELOPE),
        ("get_sentence_list", "/v1/get_sentence_list", _SENTENCE_LIST_ENVELOPE),
    ],
)
def test_artifact_method_posts_task_id_as_form_data(method_name, path, envelope) -> None:
    client, captured = _capturing_client(envelope)
    try:
        getattr(client.video, method_name)(task_id=232466)
    finally:
        client.close()

    assert len(captured) == 1
    request = captured[0]
    assert request.method == "POST"
    assert request.url.path == path
    assert request.headers["Authorization"] == "sk-test"
    assert "multipart/form-data" in request.headers.get("content-type", "")
    assert _multipart_value(request.read().decode(), "task_id") == "232466"


def test_get_srt_download_url_returns_typed_model() -> None:
    client, _ = _capturing_client(_SRT_ENVELOPE)
    try:
        result = client.video.get_srt_download_url(task_id=232466)
    finally:
        client.close()

    assert isinstance(result, TaskDownloadUrlResponse)
    assert result.url == _SRT_ENVELOPE["detail"]["url"]


def test_get_voice_download_url_returns_typed_model() -> None:
    client, _ = _capturing_client(_VOICE_ENVELOPE)
    try:
        result = client.video.get_voice_download_url(task_id=232466)
    finally:
        client.close()

    assert isinstance(result, TaskDownloadUrlResponse)
    assert result.url.startswith("https://bucket.cos.")
    assert "translated_voice.wav" in result.url


def test_get_sentence_list_returns_typed_model() -> None:
    client, _ = _capturing_client(_SENTENCE_LIST_ENVELOPE)
    try:
        result = client.video.get_sentence_list(task_id=232466)
    finally:
        client.close()

    assert isinstance(result, SentenceListResponse)
    assert result.task_id == 232466
    assert result.task_status == "succeed"
    assert result.time_unit == "milliseconds"
    assert result.sentence_count == 2
    assert [item.speaker for item in result.sentence_list] == ["1", "2"]
    assert result.sentence_list[0].start == pytest.approx(400.0)
    assert result.sentence_list[0].end == pytest.approx(3700.0)
    assert result.sentence_list[1].translated_text == "Others carved runes."


def test_get_sentence_list_keeps_server_order() -> None:
    client, _ = _capturing_client(_SENTENCE_LIST_ENVELOPE)
    try:
        result = client.video.get_sentence_list(task_id=232466)
    finally:
        client.close()

    assert [item.text for item in result.sentence_list] == [
        "Algunos vikingos se hacían surcos en la madera.",
        "Otros grababan runas.",
    ]


def test_get_sentence_list_defaults_for_null_rows() -> None:
    """The server nulls unparsable timestamps and empties missing text; the model keeps that."""
    envelope = {
        "code": 0,
        "message": "success",
        "detail": {
            "task_id": 232466,
            "task_status": "succeed",
            "time_unit": "milliseconds",
            "sentence_count": 1,
            "sentence_list": [{"start": None, "end": None, "text": "only text"}],
        },
    }
    client, _ = _capturing_client(envelope)
    try:
        result = client.video.get_sentence_list(task_id=232466)
    finally:
        client.close()

    item = result.sentence_list[0]
    assert item.start is None
    assert item.end is None
    assert item.speaker == ""
    assert item.text == "only text"
    assert item.translated_text == ""


def test_artifact_models_keep_unknown_fields() -> None:
    envelope = {
        "code": 0,
        "message": "success",
        "detail": {"url": "https://example.com/a.srt", "expires_in": 43200},
    }
    client, _ = _capturing_client(envelope)
    try:
        result = client.video.get_srt_download_url(task_id=1)
    finally:
        client.close()

    assert result.model_extra is not None
    assert result.model_extra["expires_in"] == 43200


# ---------------------------------------------------------------------------
# Error mapping
# ---------------------------------------------------------------------------


def test_srt_paid_plan_error_uses_display_message() -> None:
    envelope = {
        "code": 100003,
        "message": "permission_denied",
        "display_message": "no permission",
        "detail": {"task_id": 232466, "plan_code": "free", "reason": "srt_requires_paid_plan"},
    }
    client, _ = _capturing_client(envelope)
    try:
        with pytest.raises(APIError) as exc_info:
            client.video.get_srt_download_url(task_id=232466)
    finally:
        client.close()

    assert exc_info.value.message == "no permission"
    # The business code and reason stay available on the raw envelope.
    assert exc_info.value.raw_response["code"] == 100003
    assert exc_info.value.raw_response["detail"]["reason"] == "srt_requires_paid_plan"


def test_task_not_found_error_falls_back_to_machine_message() -> None:
    envelope = {
        "code": 400001,
        "message": "video_task_not_found",
        "detail": {"task_id": 232466},
    }
    client, _ = _capturing_client(envelope)
    try:
        with pytest.raises(APIError) as exc_info:
            client.video.get_sentence_list(task_id=232466)
    finally:
        client.close()

    assert exc_info.value.message == "video_task_not_found"
    assert exc_info.value.raw_response["detail"]["task_id"] == 232466


def test_blank_display_message_falls_back_to_machine_message() -> None:
    envelope = {
        "code": 100001,
        "message": "invalid_request",
        "display_message": "",
        "detail": {"reason": "task_not_succeed"},
    }
    client, _ = _capturing_client(envelope)
    try:
        with pytest.raises(APIError) as exc_info:
            client.video.get_voice_download_url(task_id=232466)
    finally:
        client.close()

    assert exc_info.value.message == "invalid_request"


def test_error_envelope_without_detail_raises_api_error() -> None:
    envelope = {"code": 500000, "message": "system_internal_error"}
    client, _ = _capturing_client(envelope)
    try:
        with pytest.raises(APIError) as exc_info:
            client.video.get_voice_download_url(task_id=232466)
    finally:
        client.close()

    assert exc_info.value.message == "system_internal_error"


def test_artifact_methods_are_not_throttled(monkeypatch: pytest.MonkeyPatch) -> None:
    """Download addresses are fetched on demand, so they must not inherit the poll throttle."""
    sleep_calls: list[float] = []
    monkeypatch.setattr("cutrix.resources.video.time.sleep", sleep_calls.append)
    client, captured = _capturing_client(_SRT_ENVELOPE)
    try:
        client.video.get_srt_download_url(task_id=1)
        client.video.get_srt_download_url(task_id=2)
    finally:
        client.close()

    assert len(captured) == 2
    assert sleep_calls == []
