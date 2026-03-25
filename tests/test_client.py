import httpx

from cutrix import Client


def test_client_attaches_video_resource() -> None:
    client = Client(api_key="secret")

    try:
        assert client.video is not None
    finally:
        client.close()


def test_client_uses_raw_authorization_value_with_custom_http_client() -> None:
    captured: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(request)
        return httpx.Response(
            200,
            json={"code": 0, "message": "success", "detail": {
                "task_id": 1, "required_minutes": 1, "video_duration_seconds": 5.0
            }},
        )

    http_client = httpx.Client(transport=httpx.MockTransport(handler))
    client = Client(api_key="secret", http_client=http_client)

    try:
        client.video.translate(url="https://example.com/v.mp4", target_lang="en")
    finally:
        client.close()

    assert len(captured) == 1
    # Authorization header must be injected even when a custom client is used,
    # and the original http_client must NOT be mutated.
    assert captured[0].headers["Authorization"] == "secret"
    assert "Authorization" not in http_client.headers
