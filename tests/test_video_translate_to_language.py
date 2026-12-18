from __future__ import annotations

import httpx
import pytest

from cutrix import Client, VideoTranslateToLanguageResponse
from cutrix.exceptions import APIError, RateLimitError

# ---------------------------------------------------------------------------
# Fixtures / helpers
# ---------------------------------------------------------------------------

_CLONE_ENVELOPE = {
    "code": 0,
    "message": "success",
    "detail": {
        "task_id": 232467,
        "source_task_id": 232466,
        "target_lang": "ja",
        "task_name": "demo-episode",
        "status": "lang-clone-init",
        "async_flow_id": "b1c2d3e4f5",
        "used_credits": 866,
        "requested_credits": 866,
        "discount_rate": 1.0,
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


# ---------------------------------------------------------------------------
# Request shape
# ---------------------------------------------------------------------------


def test_translate_to_language_posts_correct_method_path_and_auth() -> None:
    client, captured = _capturing_client(_CLONE_ENVELOPE)
    try:
        client.video.translate_to_language(task_id=232466, target_lang="ja")
    finally:
        client.close()

    assert len(captured) == 1
    request = captured[0]
    assert request.method == "POST"
    assert request.url.path == "/v1/translate_video_task/translate_to_language"
    assert request.headers["Authorization"] == "sk-test"
    assert "multipart/form-data" in request.headers.get("content-type", "")


def test_translate_to_language_sends_required_fields() -> None:
    client, captured = _capturing_client(_CLONE_ENVELOPE)
    try:
        client.video.translate_to_language(task_id=232466, target_lang="ja")
    finally:
        client.close()

    body = captured[0].read().decode()
    assert _multipart_value(body, "task_id") == "232466"
    assert _multipart_value(body, "target_lang") == "ja"


def test_translate_to_language_omits_unset_optionals() -> None:
    """Unpassed overrides must stay out of the body so the source task's value is reused."""
    client, captured = _capturing_client(_CLONE_ENVELOPE)
    try:
        client.video.translate_to_language(task_id=232466, target_lang="ja")
    finally:
        client.close()

    body = captured[0].read().decode()
    for field in (
        "task_name",
        "add_subtitle",
        "subtitle_pos_y",
        "is_logo",
        "remove_background_audio",
    ):
        assert f'name="{field}"' not in body


def test_translate_to_language_forwards_overrides() -> None:
    client, captured = _capturing_client(_CLONE_ENVELOPE)
    try:
        client.video.translate_to_language(
            task_id=232466,
            target_lang="ja",
            task_name="clone episode",
            add_subtitle=False,
            subtitle_pos_y=0.85,
            remove_cutrix_logo=True,
            remove_background_audio=True,
        )
    finally:
        client.close()

    body = captured[0].read().decode()
    assert _multipart_value(body, "task_name") == "clone episode"
    assert _multipart_value(body, "add_subtitle") == "false"
    assert _multipart_value(body, "subtitle_pos_y") == "0.85"
    # remove_cutrix_logo maps inversely to the API keep-logo field is_logo:
    # removing the logo (True) clears is_logo.
    assert _multipart_value(body, "is_logo") == "false"
    assert _multipart_value(body, "remove_background_audio") == "true"


def test_translate_to_language_sends_false_overrides_verbatim() -> None:
    """An explicit False must still be sent, not dropped as inherit."""
    client, captured = _capturing_client(_CLONE_ENVELOPE)
    try:
        client.video.translate_to_language(
            task_id=1,
            target_lang="th",
            add_subtitle=False,
            remove_cutrix_logo=False,
        )
    finally:
        client.close()

    body = captured[0].read().decode()
    assert _multipart_value(body, "add_subtitle") == "false"
    # remove_cutrix_logo=False keeps the logo, so inversely is_logo serializes to true
    # — the field is still present (not dropped) when the override is an explicit False.
    assert _multipart_value(body, "is_logo") == "true"


# ---------------------------------------------------------------------------
# Response parsing
# ---------------------------------------------------------------------------


def test_translate_to_language_returns_typed_model() -> None:
    client, _ = _capturing_client(_CLONE_ENVELOPE)
    try:
        result = client.video.translate_to_language(task_id=232466, target_lang="ja")
    finally:
        client.close()

    assert isinstance(result, VideoTranslateToLanguageResponse)
    assert result.task_id == 232467
    assert result.source_task_id == 232466
    assert result.target_lang == "ja"
    assert result.task_name == "demo-episode"
    assert result.status == "lang-clone-init"
    assert result.async_flow_id == "b1c2d3e4f5"
    assert result.used_credits == 866
    assert result.requested_credits == 866
    assert result.discount_rate == pytest.approx(1.0)


def test_translate_to_language_keeps_unknown_fields() -> None:
    client, _ = _capturing_client(_CLONE_ENVELOPE)
    try:
        result = client.video.translate_to_language(task_id=232466, target_lang="ja")
    finally:
        client.close()

    assert result.model_extra is not None


# ---------------------------------------------------------------------------
# Error mapping
# ---------------------------------------------------------------------------


def test_translate_to_language_maps_business_error_code() -> None:
    envelope = {
        "code": 100004,
        "message": "video_task_not_found",
        "detail": {"task_id": 232466},
    }
    client, _ = _capturing_client(envelope)
    try:
        with pytest.raises(APIError) as exc_info:
            client.video.translate_to_language(task_id=232466, target_lang="ja")
    finally:
        client.close()

    assert exc_info.value.message == "video_task_not_found"
    assert exc_info.value.raw_response["code"] == 100004


def test_translate_to_language_maps_http_rate_limit() -> None:
    client = Client(
        api_key="sk-test",
        http_client=httpx.Client(
            transport=httpx.MockTransport(
                lambda _: httpx.Response(429, json={"message": "too many tasks"})
            )
        ),
    )
    try:
        with pytest.raises(RateLimitError):
            client.video.translate_to_language(task_id=1, target_lang="ja")
    finally:
        client.close()
