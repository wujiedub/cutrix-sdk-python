# Architecture

本文件是面向 AI 的架构记忆文档。开始改动前，先读取与本次任务相关的章节。

## Overview

- Package goal: build a production-grade Python SDK for an AI video platform
- Target public API: `from cutrix import Client` and `client.video.translate(...)`
- Current repository state: primary SDK package now exists in `src/cutrix/`
- Compatibility shim still exists in `src/cutrix_sdk/`

## Package Structure

当前主结构：

- `src/cutrix/__init__.py`: public package exports
- `src/cutrix/client.py`: construct `Client` and attach resources
- `src/cutrix/_http.py`: own HTTP transport, auth header, parsing, and error mapping
- `src/cutrix/exceptions.py`: define SDK error hierarchy
- `src/cutrix/resources/video.py`: define `VideoResource`
- `src/cutrix/models/video.py`: define Pydantic response models

兼容层：

- `src/cutrix_sdk/__init__.py`: legacy compatibility exports that forward to `cutrix`
- `src/cutrix_sdk/client.py`: compatibility import for `Client`
- `src/cutrix_sdk/exceptions.py`: compatibility imports for exception types

ClawHub / OpenClaw 技能资产（非运行时包的一部分）：

- `clawhub/cutrix-video-translate/SKILL.md`：面向编码代理的技能说明与 ClawHub frontmatter
- `clawhub/cutrix-video-translate/README.md`：发布到 Claw Hub 与国内助手技能目录的说明

## Module Responsibilities

### Client Layer

- Module: `client.py`
- Responsibility: create the top-level `Client`
- Responsibility: accept `api_key`, `base_url`, `timeout`, and headers
- Responsibility: attach resource objects such as `client.video`
- Must not: implement low-level HTTP request logic directly

### Resource Layer

- Module path: `resources/*.py`
- Responsibility: expose user-facing business methods such as `video.translate`
- Responsibility: prepare request payloads and map responses to models
- Must receive: a shared HTTP client object
- Must not: handle auth headers, raw `httpx` response parsing, or error mapping

### HTTP Layer

- Module: `_http.py`
- Responsibility: centralize all `httpx` usage
- Responsibility: attach `Authorization: <api_key>`
- Responsibility: handle `base_url`, `timeout`, and default headers
- Responsibility: expose the client `timeout` as a read-only `HTTPClient.timeout` property so resources can raise it per-call for known-slow endpoints
- Responsibility: build request URLs even when the caller passes a custom `httpx.Client`
- Responsibility: parse JSON responses
- Responsibility: raise structured SDK exceptions

### Models Layer

- Module path: `models/*.py`
- Responsibility: define user-visible typed response models
- Technology choice: prefer `pydantic`
- Rule: do not return raw `dict` objects to SDK users

### Exceptions Layer

- Module: `exceptions.py`
- Responsibility: define and export SDK error types
- MVP minimum: `SDKError`, `APIError`, `AuthenticationError`, `RateLimitError`

## Data Flow

### Client To HTTP

- `Client(...)` receives configuration
- `Client` constructs or owns a shared HTTP helper
- `Client` injects that HTTP helper into resources

### Client To Resource To HTTP

- User calls `client.video.translate(file_path=...)` or `client.video.translate(url=...)`
- `VideoResource.translate(...)` first enforces exactly one source: passing both `file_path` and `url`, or neither, raises `SDKError`. With `file_path` it validates the local path and runs the upload flow (init -> COS upload -> complete) and records `upload_video_id`; with `url` it skips the upload entirely, validates the link scheme through `_validate_video_url()` (module level in `resources/video.py`, must start with `http(s)://`), and leaves `upload_video_id` empty. `_build_create_form(...)` always sends both `url` and `upload_video_id` with exactly one non-empty, matching the server's interchangeable source fields
- `VideoResource.translate(...)` maps Pythonic public parameters to the API form fields, for example `remove_cutrix_logo` -> `is_logo` **inversely** (`is_logo = not remove_cutrix_logo`, since `is_logo` is a keep-logo flag): `remove_cutrix_logo=False` (default) keeps the logo (`is_logo=true`), `True` removes it (`is_logo=false`)
- `VideoResource.translate(...)` validates `subtitle_region_top_left` / `subtitle_region_bottom_right` through `_format_subtitle_region()` (module level in `resources/video.py`) before the upload starts, then maps them to `erase_subtitle_type="region"` + `erase_subtitle_region="[x1,y1,x2,y2]"`; when both corners are omitted neither field is sent
- `VideoResource.translate(...)` reads optional `origin_srt` / `target_srt` local files through `_read_srt_part()` (module level in `resources/video.py`) before the upload starts, so a missing path raises `SDKError` without costing a transfer; each present file becomes a `multipart/form-data` file part on the create request
- `VideoResource.translate(...)` calls the shared HTTP helper for the final task creation request, passing text fields in `data=` and subtitle files in `files=`
- When the source is a `url`, `VideoResource.translate(...)` passes a per-call `timeout` to `request_form` = `max(_URL_CREATE_MIN_TIMEOUT_SECONDS=300.0, http_client.timeout)`, because the server downloads and probes the remote video synchronously before answering and can block past the 30s client default (`file_path` requests keep the plain client timeout). This is the only place a resource overrides the HTTP timeout; the override is read-only via `HTTPClient.timeout`
- `_http.py` `request_form(...)` merges `data` text parts (sent as `(None, value)`) with `files` binary parts (`(filename, content, content_type)`) into one multipart body; when `files` is omitted the request is byte-identical to earlier versions
- `_http.py` sends the request and parses the response
- `VideoResource.translate(...)` converts parsed data into a Pydantic model
- User receives a typed response object

### Local File Upload Flow

- User calls `client.video.translate(file_path=...)`
- `VideoResource.translate(...)` validates the local path
- `VideoResource.translate(...)` calls `/upload_video/init`
- `VideoResource._upload_to_cos(...)` uploads bytes to Tencent COS with STS credentials
- `VideoResource.translate(...)` calls `/upload_video/complete`
- `VideoResource.translate(...)` creates `/translate_video_task/create` with `upload_video_id`
- `VideoResource.translate_file(...)` is only a backward-compatible alias to the same local-file flow
- User receives `VideoTranslateTaskResponse`

### Task Lookup Flow

- User calls `client.video.get_task(task_id=...)`
- `VideoResource.get_task(...)` applies a small per-client throttle before sending the request
- `VideoResource.get_task(...)` sends `POST /get_video_task` as multipart form data
- `_http.py` sends the request and parses the API envelope
- `VideoResource.get_task(...)` converts `detail` into `VideoTaskDetailResponse`

### Task Artifact Retrieval Flow

- User calls `client.video.get_srt_download_url(task_id=...)` or `client.video.get_voice_download_url(task_id=...)`
- Both delegate to `VideoResource._request_download_url(path, task_id=...)`, which sends `POST` multipart form data and validates `detail` into `TaskDownloadUrlResponse`
- The endpoints only sign a URL; the SDK never streams artifact bytes, so no download helper lives in the resource layer
- User calls `client.video.get_sentence_list(task_id=...)`; `detail` maps to `SentenceListResponse`, whose `sentence_list` holds `SentenceItem` rows with `start` / `end` in **milliseconds** exactly as the API returns them
- These three methods are deliberately not throttled; only `get_task(...)` carries the polling guard `_throttle_get_task()`
- Artifact endpoints reject the request in the envelope (`code` `400001` / `100001` / `100003`), never via HTTP status, so the mapping stays inside `_unwrap()`

### Re-translate (加译) Flow

- User calls `client.video.translate_to_language(task_id=..., target_lang=..., ...)`
- `VideoResource.translate_to_language(...)` builds the form through `_build_clone_form(...)` (same helper family as `_build_create_form`), which always sends `task_id` / `target_lang` and only includes `task_name`, `add_subtitle`, `subtitle_pos_y`, `is_logo`, `remove_background_audio` when the caller passed them — omitted fields make the server inherit the source task's value
- `remove_cutrix_logo` reuses the `translate(...)` naming and maps inversely to the API field `is_logo` (`is_logo = not remove_cutrix_logo`) in `_build_clone_form(...)`, the same inversion used in `_build_create_form(...)`
- The method sends `POST /translate_video_task/translate_to_language` as multipart form data (no upload pipeline) and validates `detail` into `VideoTranslateToLanguageResponse`; the returned `task_id` is the new task, polled via `get_task(...)` like any other
- `VideoTaskDetailResponse.able_to_clone` is the client-side gate for whether a task can be re-translated

### Envelope Error Text

- `_envelope_error_message(raw, code)` in `resources/video.py` picks `display_message` first, then `message`, then `API returned code <code>`
- Rule: only the text is normalized. The business `code` and `detail` are not lifted onto `APIError`; callers read them from `APIError.raw_response`

## Key Design Decisions

- Public API should feel like OpenAI-style SDKs
- MVP should stay small and readable
- Future async, streaming, retries, and pagination must remain possible
- No plugin systems, dependency injection frameworks, or metaclass-heavy designs

## Documentation Linking

Use short references in key implementation points when they help future AI navigation.

Example:

```python
# See: docs/ARCHITECTURE.md#http-layer
```

Recommended link targets:

- `#client-layer`
- `#resource-layer`
- `#http-layer`
- `#models-layer`
- `#exceptions-layer`
