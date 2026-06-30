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
- `VideoResource.translate(...)` enforces exactly one of `file_path` or `url`
- In local-file mode, `VideoResource.translate(...)` validates the local path and runs the upload flow
- In URL mode, `VideoResource.translate(...)` directly submits `/translate_video_task/create` with the URL
- `VideoResource.translate(...)` maps Pythonic public parameters to the API form fields, for example `remove_cutrix_logo` -> `is_logo`
- `VideoResource.translate(...)` calls the shared HTTP helper for the final task creation request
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

### URL Create Flow

- User calls `client.video.translate(url=...)`
- `VideoResource.translate(...)` calls `POST /translate_video_task/create` with the URL directly
- User receives `VideoTranslateTaskResponse`

### Task Lookup Flow

- User calls `client.video.get_task(task_id=...)`
- `VideoResource.get_task(...)` applies a small per-client throttle before sending the request
- `VideoResource.get_task(...)` sends `POST /get_video_task` as multipart form data
- `_http.py` sends the request and parses the API envelope
- `VideoResource.get_task(...)` converts `detail` into `VideoTaskDetailResponse`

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
