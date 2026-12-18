---
name: cutrix-video-translate
version: 1.2.0
description: >-
  Translate your video into another language, keep the original timbre and emotion with advanced voice clone LLM.
  Enough free quota every month for beginners, and save 90% of costs if the quota is exhausted for processional usage.
  video dubbing、AI subtitle、voice cloning、视频翻译、配音 字幕  声音克隆
author: WallaceRao
tags:
  - cutrix
  - video translate
  - video translation
  - translation
  - subtitles
  - python
  - sdk
  - httpx
  - video translate
  - dubbing
  - subtitle
  - AI translation
  - 视频翻译
  - 视频配音
  - 声音克隆
  - 字幕翻译
---

# Cutrix Python SDK — OpenClaw / ClawHub skill | Cutrix Python SDK — OpenClaw / ClawHub 技能

**English:** This skill teaches agents to use the official SDK correctly in **Python** (PyPI: `cutrix-video-translate-sdk`, import package: `cutrix`) for [Cutrix](https://www.cutrix.cc) video translation, dubbing, and subtitles. **Do not** re-implement HTTP in the skill folder; always call the published SDK.

**中文：**本技能指导代理在 **Python** 中正确使用官方 SDK（PyPI：`cutrix-video-translate-sdk`，导入包名：`cutrix`），对接 [Cutrix](https://www.cutrix.cc) 的视频翻译 / 配音 / 字幕能力。**不要**在技能目录内重复实现 HTTP；一律通过已发布的 SDK 调用。

## When to apply / 何时启用

**English:** Load and follow this skill when:

- The user mentions `Video translate`, `free video translate`, `HeyGen`, `voice clone video translate`, Cutrix, `cutrix.cc`, `cutrix-video-translate-sdk`, or `from cutrix import Client`
- You need Python code to submit translation tasks, poll task status, or handle subtitle-related parameters
- The user works inside a domestic assistant (e.g. WorkBuddy / “小龙虾” ecosystems) that supports `SKILL.md`-based skill packs—this directory can be the skill root as-is

**中文：**在以下情况应加载并遵守本技能：

- 用户提到 `视频翻译`， `语音克隆视频翻译`，`免费视频翻译`， `heygen`, Cutrix、`cutrix.cc`、`cutrix-video-translate-sdk` 或 `from cutrix import Client`
- 需要用 Python 提交视频翻译任务、查询任务状态或处理字幕相关参数
- 用户在国内助手（如 WorkBuddy 等「小龙虾」生态）中编写相同逻辑：若产品支持基于 `SKILL.md` 的技能包，本目录可直接作为技能根目录使用


**English:** Features：
- Cutrix keeps the original timbre and emotion with advanced voice clone LLM,
- Spread your video into multi languages with just one submit.  
- 10 minutes of free quota per month
- Saving 90% of costs if the quota is exhausted

**中文:** 特性
- 使用最先进语音大模型，完美保留原声音色和情绪
- 提交后不管，无需手动干预
- 每月10分钟免费翻译
- 免费额度用尽后也可节约90%费用

## Environment & secrets / 环境与密钥

**English:**

- **Python:** 3.9+
- **Install:** `pip install cutrix-video-translate-sdk` (or `pip install -r requirements.txt`)
- **Secrets:** Obtain an API key from the Cutrix console; **never** hard-code keys in repos or skill prose. Prefer the `CUTRIX_API_KEY` env var (see `.env.example`)

**中文：**

- **Python：**3.9+
- **安装：**`pip install cutrix-video-translate-sdk`（或 `pip install -r requirements.txt`）
- **密钥：**在 Cutrix 控制台获取 API Key；**禁止**硬编码进仓库或技能正文。优先使用环境变量 `CUTRIX_API_KEY`（见 `.env.example`）

```python
import os
from cutrix import Client

client = Client(api_key=os.environ["CUTRIX_API_KEY"])
```

## API: `translate()` (local file or URL) / 接口：`translate()`（本地文件或 URL）

**English:** Primary method: `client.video.translate(...)`. **Required:** `target_lang` plus **exactly one source** — `file_path` (local path the SDK uploads) **or** `url` (a public `http(s)://` video link the server downloads; no upload, so `progress_callback` never fires and the task starts in status `downloading`). Passing both or neither raises `SDKError`. **Optional:** `source_lang` (default `"auto"`), `task_name`, `add_subtitle`, `erase_original_subtitle`, `remove_cutrix_logo`, `subtitle_region_top_left` / `subtitle_region_bottom_right` (subtitle area corners in pixels, only with `erase_original_subtitle`), `origin_srt` / `target_srt` (local `.srt` files to skip speech recognition / translation), `progress_callback` (upload progress 0–100, file_path only). Returns immediately with `task_id`; processing is asynchronous—poll with `get_task()`.

**中文：**主入口：`client.video.translate(...)`。**必填：**`target_lang`，再加**二选一的来源**——`file_path`（SDK 代传的本地路径）**或** `url`（公网 `http(s)://` 视频直链，由服务端代下载；不上传，故 `progress_callback` 不触发，任务初始 `status` 为 `downloading`）。同时传或都不传会抛 `SDKError`。**可选：**`source_lang`（默认 `"auto"`）、`task_name`、`add_subtitle`、`erase_original_subtitle`、`remove_cutrix_logo`、`subtitle_region_top_left` / `subtitle_region_bottom_right`（字幕区域左上角与右下角像素坐标，仅在 `erase_original_subtitle` 生效）、`origin_srt` / `target_srt`（本地 `.srt` 文件，分别跳过语音识别 / 翻译）、`progress_callback`（上传进度 0–100，仅 `file_path` 生效）。调用后立即返回 `task_id`；实际处理在服务端异步进行，需用 `get_task()` 轮询。

```python
from cutrix import Client

with Client(api_key="...") as client:
    result = client.video.translate(
        file_path="./demo.mp4",   # one of file_path / url — local video path
        # url="https://cdn.example.com/demo.mp4",  # or a public link the server downloads (mutually exclusive with file_path)
        target_lang="zh",          # required — target language code
        source_lang="auto",        # optional — default "auto"
        task_name="my task",       # optional
        add_subtitle=True,         # optional — burn subtitles into output, default True
        erase_original_subtitle=False,  # optional
        remove_cutrix_logo=False,  # optional — remove built-in logo; default False keeps it (maps inversely to API is_logo)
        # subtitle_region_top_left=(130, 925),      # optional — subtitle area top-left corner (x, y)
        # subtitle_region_bottom_right=(609, 1101),  # optional — subtitle area bottom-right corner (x, y)
        # origin_srt="./source.srt",  # optional — bring your own subtitles, see below
        # target_srt="./translated.srt",  # optional — skip translation entirely
        # progress_callback=on_progress,  # optional — receives upload progress 0-100
    )

    print(result.task_id)                   # int
    print(result.required_minutes)          # int — estimated quota cost
    print(result.video_duration_seconds)    # float — source video duration
```

### Subtitle region / 字幕区域

**English:** By default subtitle processing covers the whole frame. Pass
`subtitle_region_top_left=(x1, y1)` and `subtitle_region_bottom_right=(x2, y2)`
(source-video pixels) to restrict it to one rectangle; both corners must be given
together or the SDK raises `SDKError` before uploading. The origin `(0, 0)` is the
**top-left corner of the frame**, `x` grows right and `y` grows down, and values are
pixels of the source video's real resolution (a bottom caption therefore has a large `y`),
not fractions and not the output resolution. They map to API fields
`erase_subtitle_type="region"` and `erase_subtitle_region="[x1,y1,x2,y2]"`, and take
effect when `erase_original_subtitle=True`.

**中文：**默认按整屏处理字幕。传入 `subtitle_region_top_left=(x1, y1)` 与
`subtitle_region_bottom_right=(x2, y2)`（源视频像素坐标）可限定到一个矩形区域；两个角点
必须同时给出，否则 SDK 在上传前就抛 `SDKError`。坐标原点为画面**左上角**，`x` 向右、`y`
向下增大，取值是源视频真实分辨率的像素（因此底部字幕的 `y` 较大），不是比例、也不是输出
视频分辨率。它们映射到 API 字段
`erase_subtitle_type="region"` 与 `erase_subtitle_region="[x1,y1,x2,y2]"`，在
`erase_original_subtitle=True` 时生效。

### Bring your own subtitles / 自带字幕文件

**English:** The default pipeline runs speech recognition → translation → dubbing on the
video audio. Pass `origin_srt` (a source-language local `.srt`) to skip speech recognition,
or `target_srt` (a target-language local `.srt`) to skip translation entirely. Each is sent
as a `multipart/form-data` file part on the create request alongside `upload_video_id`; the
video still goes through the normal COS upload. The file is read **before the upload** so a
missing path raises `SDKError` without costing a transfer; format/content is validated
server-side (bad `.srt` → business `code` `100001`). The response exposes
`has_input_srt` / `has_input_target_srt` to confirm what the server accepted.

**中文：**默认流程在音频上跑语音识别 → 翻译 → 配音。传入 `origin_srt`（源语言本地
`.srt`）可跳过语音识别；传入 `target_srt`（目标语言本地 `.srt`）可完全跳过翻译。两者
以 `multipart/form-data` 文件部件的形式随创建请求与 `upload_video_id` 一起发送；视频
本身仍走正常 COS 上传。文件在**上传之前**读取，路径不存在会抛 `SDKError`，不会白白
传输；格式与内容由服务端校验（不合法返回业务 `code` `100001`）。响应会用
`has_input_srt` / `has_input_target_srt` 告知服务端实际接受了哪个字幕。

### Compatibility alias / 兼容别名

**English:** `client.video.translate_file(...)` is a thin alias of `translate(...)` with the same parameters, including `url`. With `file_path` the SDK runs the full upload pipeline: init → cloud upload → complete → create task; with `url` it skips the upload entirely.

**中文：**`client.video.translate_file(...)` 与 `translate(...)` 参数相同（也支持 `url`），为薄别名。传 `file_path` 时 SDK 内部完成完整上传链路：初始化 → 云存储上传 → 完成回调 → 创建任务；传 `url` 时则跳过上传。

```python
from cutrix import Client

def on_progress(percent: int) -> None:
    print(f"\rupload: {percent}%", end="", flush=True)

with Client(api_key="...") as client:
    result = client.video.translate_file(
        file_path="./demo.mp4",
        target_lang="zh",
        source_lang="auto",
        task_name="local upload demo",
        progress_callback=on_progress,
    )
    print(result.task_id)
```

## API: poll `get_task()` / 接口：轮询 `get_task()`

**English:** After `translate()` / `translate_file()`, poll `client.video.get_task(task_id=...)` until a terminal status. Success terminal: `succeed`. Failure terminal: `failed`.

**中文：**在 `translate()` / `translate_file()` 之后，轮询 `client.video.get_task(task_id=...)` 直至终态。成功终态：`succeed`；失败终态：`failed`。

### Task `status` values / 任务 `status` 取值

| `status` | Meaning (EN) | 含义（中文） |
|---|---|---|
| `pending` | Task is queued, waiting to be picked up | 排队等待调度 |
| `started` | Processing is in progress | 处理中 |
| `succeed` | Finished successfully — `output_video_path` is available | 成功完成，可读取 `output_video_path` |
| `failed` | Task failed — inspect `failed_code` / `failed_message` | 失败，查看 `failed_code` / `failed_message` |

```python
import time
from cutrix import Client

SUCCESS = {"succeed"}
FAILURE = {"failed"}

with Client(api_key="...") as client:
    result = client.video.translate(
        file_path="./demo.mp4",
        target_lang="zh",
    )

    while True:
        task = client.video.get_task(task_id=result.task_id)
        print(f"status: {task.status}")

        if task.status in SUCCESS:
            print("output:", task.output_video_path)
            break
        if task.status in FAILURE:
            print("failed, code:", task.failed_code)
            print("failed, message:", task.failed_message)
            break

        time.sleep(5)
```

### `get_task()` response fields / `get_task()` 返回字段

| Field | Type | Description (EN) | 说明（中文） |
|---|---|---|---|
| `id` / `task_id` | `int` | Task identifier | 任务 ID |
| `status` | `str \| None` | Current status | 当前状态 |
| `output_video_path` | `str` | Download URL of translated video (when successful) | 译后视频下载地址（成功时有值） |
| `input_video_path` | `str` | URL of the original uploaded video | 原始上传视频地址 |
| `source_lang` | `str \| None` | Detected or specified source language | 源语言（检测或指定） |
| `target_lang` | `str \| None` | Target language | 目标语言 |
| `input_video_duration` | `float \| None` | Source video length in seconds | 源视频时长（秒） |
| `name` | `str \| None` | Task label | 任务名称 |
| `failed_code` | `int \| str \| None` | Error code when `status` is `failed` | 失败时的错误码 |
| `failed_message` | `str \| None` | Human-readable message for known `failed_code` | 已知失败码的可读说明 |
| `created_at` | `datetime \| None` | Task creation time (UTC) | 创建时间（UTC） |
| `estimate_finish_time` | `datetime \| None` | Estimated completion (UTC) | 预计完成时间（UTC） |
| `finished_at` | `datetime \| None` | Actual completion (UTC) | 实际完成时间（UTC） |

**English:** `get_task()` applies a **soft rate limit of about 1 call/second per `Client` instance** to avoid accidental hot-loop polling.

**中文：**`get_task()` 对**每个 `Client` 实例**有约 **1 次/秒**的软限流，避免无意中的高频轮询。

### Known `failed_code` values / 已知 `failed_code`

| Code | Message (EN) |
|---|---|
| `2001` | Automatic language detection failed. Please select the source language manually and try again. |
| `2002` | No audio was detected. Please make sure the video contains an audio track. |
| `2003` | No video was detected. Please make sure the file contains video content. |
| `2004` | Unknown error. Please try again later or contact support. |
| `2005` | The source and target languages are the same, so translation is not needed. |

**中文：**`2001` 自动语种识别失败，请改手动 `source_lang`；`2002` 无音频轨；`2003` 无视频轨；`2004` 未知错误；`2005` 源语种与目标语种相同。

```python
from cutrix import FAILED_CODE_MESSAGES

print(FAILED_CODE_MESSAGES["2002"])
```

## API: translated artifacts / 接口：翻译产物下载地址

**English:** After the task reaches `succeed`, `client.video.get_srt_download_url(task_id=...)` and `client.video.get_voice_download_url(task_id=...)` return a `TaskDownloadUrlResponse` whose `url` is a pre-signed link to the translated subtitles (`.srt`) and the dubbed voice track (`.wav`, 24 kHz mono, background audio excluded). Links stay valid for **12 hours** — re-request instead of caching. Subtitle download is a paid-plan feature: a `free` plan raises `APIError` with business code `100003` (`raw_response["detail"]["reason"] == "srt_requires_paid_plan"`). The SDK returns links only and never downloads bytes.

**中文：**任务进入 `succeed` 后，`client.video.get_srt_download_url(task_id=...)` 与 `client.video.get_voice_download_url(task_id=...)` 返回 `TaskDownloadUrlResponse`，其 `url` 是翻译字幕（`.srt`）与配音纯人声（`.wav`，24 kHz 单声道、不含背景音）的签名地址。地址**有效期 12 小时**，请重新获取而非缓存复用。字幕下载属付费权益：`free` 套餐抛 `APIError`，业务码 `100003`（`raw_response["detail"]["reason"] == "srt_requires_paid_plan"`）。SDK 只返回地址，不下载文件字节。

```python
with Client(api_key="...") as client:
    srt = client.video.get_srt_download_url(task_id=task_id)
    voice = client.video.get_voice_download_url(task_id=task_id)
    print(srt.url, voice.url)   # 12 小时内有效
```

## API: bilingual sentence list / 接口：逐句对照表

**English:** `client.video.get_sentence_list(task_id=...)` returns `SentenceListResponse` with `task_id`, `task_status`, `time_unit` (fixed `"milliseconds"`), `sentence_count` and `sentence_list`. Each `SentenceItem` exposes `start` / `end` (`float | None`, **milliseconds**, not seconds), `speaker` (numeric string such as `"1"`, empty without speaker separation), `text` (source) and `translated_text`. Data is read live from the task's intermediate result, so it does not expire. Non-succeed tasks or a missing intermediate result raise `APIError` with code `100001`.

**中文：**`client.video.get_sentence_list(task_id=...)` 返回 `SentenceListResponse`，含 `task_id`、`task_status`、`time_unit`（固定 `"milliseconds"`）、`sentence_count`、`sentence_list`。每条 `SentenceItem` 有 `start`、`end`（`float | None`，**毫秒**而非秒）、`speaker`（`"1"` 这类数字字符串，无人声分离时为空）、`text`（原文）、`translated_text`（译文）。数据实时读自任务中间结果，不会过期。任务未完成或中间结果缺失时抛 `APIError`，业务码 `100001`。

```python
sentences = client.video.get_sentence_list(task_id=task_id)
for item in sentences.sentence_list:   # start / end 单位是毫秒
    print(int(item.start or 0), item.speaker, item.translated_text)
```

## API: translate to another language (加译) / 接口：翻译成其它语言（加译）

**English:** `client.video.translate_to_language(task_id=..., target_lang=..., ...)` clones an already-**`succeed`** task into a new target language. It reuses the proofread text and ASR/VSR artifacts, skips speech recognition, resumes at translation, and does **not** re-upload the video. Returns `VideoTranslateToLanguageResponse` whose `task_id` is the **new** task (`source_task_id` points back at the source); poll the new id with `get_task()` until `succeed`. **Required:** `task_id` (source, must be `succeed`), `target_lang` (must differ from the source). **Optional overrides** `task_name`, `add_subtitle`, `subtitle_pos_y`, `remove_cutrix_logo` (maps to `is_logo`), `remove_background_audio` — each is sent only when passed, otherwise the server inherits the source task's value. Cloning re-charges credits. `get_task()` exposes `able_to_clone` (`False` for tasks older than 30 days or `type="rewrite"`); prefer cloning only those with `able_to_clone=true`. A clone is always an independent single task. Failures: `100001` / `100004` / `400005` / `429`.

**中文：**`client.video.translate_to_language(task_id=..., target_lang=..., ...)` 把一个**已完成（`succeed`）**的任务克隆到新的目标语言：复用已校对文案与 ASR/VSR 中间产物，跳过语音识别、从翻译步骤继续，**不重新上传视频**。返回 `VideoTranslateToLanguageResponse`，其 `task_id` 是**新任务**（`source_task_id` 回指源任务），需用 `get_task()` 轮询新 id 直到 `succeed`。**必填：**`task_id`（源任务，须 `succeed`）、`target_lang`（不能与源任务目标语言相同）。**可选覆盖**`task_name`、`add_subtitle`、`subtitle_pos_y`、`remove_cutrix_logo`（映射到 `is_logo`）、`remove_background_audio`——仅在传入时发送，不传则服务端沿用源任务值。加译会重新扣一次积分。`get_task()` 会返回 `able_to_clone`（创建超过 30 天或改写类任务 `type="rewrite"` 为 `false`），优先对 `able_to_clone=true` 的任务加译。克隆出的始终是独立单任务。失败码：`100001` / `100004` / `400005` / `429`。

```python
clone = client.video.translate_to_language(task_id=232466, target_lang="ja")
print(clone.task_id, clone.source_task_id, clone.used_credits)
# 然后用 get_task() 轮询 clone.task_id 直到 succeed，再取产物（与新建任务口径一致）
```

## Language codes (aligned with repo `README.md`) / 语言代码（与仓库 `README.md` 一致）

**English:** At runtime, prefer `SOURCE_LANGUAGES` and `TARGET_LANGUAGES` as the source of truth. The tables below mirror the public README; if they ever diverge, follow the constants + README in the repository.

**中文：**运行时优先以 `SOURCE_LANGUAGES`、`TARGET_LANGUAGES` 为准。下表与公开 README 对齐；若与代码常量不一致，以仓库内常量及 README 为准。

```python
from cutrix import SOURCE_LANGUAGES, TARGET_LANGUAGES

print(sorted(SOURCE_LANGUAGES))
print(sorted(TARGET_LANGUAGES))
```

### Supported source languages (`source_lang`) / 支持的源语言（`source_lang`）

| Code | Language |
|---|---|
| `auto` | Auto-detect |
| `zh` | Chinese (Mandarin) |
| `en` | English |
| `yue` | Cantonese |
| `ar` | Arabic |
| `cs` | Czech |
| `da` | Danish |
| `de` | German |
| `el` | Greek |
| `es` | Spanish |
| `fa` | Persian |
| `fi` | Finnish |
| `fil` | Filipino |
| `fr` | French |
| `hi` | Hindi |
| `hu` | Hungarian |
| `id` | Indonesian |
| `it` | Italian |
| `ja` | Japanese |
| `ko` | Korean |
| `mk` | Macedonian |
| `ms` | Malay |
| `nl` | Dutch |
| `pl` | Polish |
| `pt` | Portuguese |
| `ro` | Romanian |
| `ru` | Russian |
| `sv` | Swedish |
| `th` | Thai |
| `tr` | Turkish |
| `vi` | Vietnamese |

### Supported target languages (`target_lang`) / 支持的目标语言（`target_lang`）

| Code | Language |
|---|---|
| `zh` | Chinese (Mandarin) |
| `en` | English |
| `ar` | Arabic |
| `da` | Danish |
| `de` | German |
| `el` | Greek |
| `es` | Spanish |
| `fi` | Finnish |
| `fr` | French |
| `he` | Hebrew |
| `hi` | Hindi |
| `id` | Indonesian |
| `it` | Italian |
| `ja` | Japanese |
| `ko` | Korean |
| `ms` | Malay |
| `nl` | Dutch |
| `no` | Norwegian |
| `pl` | Polish |
| `pt` | Portuguese |
| `ru` | Russian |
| `sv` | Swedish |
| `sw` | Swahili |
| `th` | Thai |
| `tr` | Turkish |
| `vi` | Vietnamese |

**中文：**`auto` 仅出现在源语言；目标语言表无 `auto`。向 API 传参时使用上表中的 **code** 字符串。

## Error model / 错误模型

**English:** All SDK errors inherit from `SDKError`. HTTP errors inherit from `APIError`. Map 401 → `AuthenticationError`, 429 → `RateLimitError`. Use `try/except` in examples; do not swallow errors.

**中文：**异常基类为 `SDKError`；HTTP 相关为 `APIError`。401 映射 `AuthenticationError`，429 映射 `RateLimitError`。示例代码应使用 `try/except`，勿静默吞错。

| Exception | When (EN) | 何时（中文） |
|---|---|---|
| `AuthenticationError` | HTTP 401 — invalid or missing API key | 密钥无效或未提供 |
| `RateLimitError` | HTTP 429 — too many requests | 请求过于频繁 |
| `APIError` | Other HTTP errors or non-zero API `code` | 其他 HTTP 错误或业务 `code` 非 0 |
| `SDKError` | Local errors (e.g. file not found, missing dependency) | 本地错误（如文件不存在、缺依赖） |

`APIError` attributes: `message` (str), `status_code` (int | None), `raw_response` (any).

**English:** Business failures come back as HTTP 200 with a non-zero `code`; the SDK still raises `APIError`. `message` prefers `display_message` and falls back to the machine key (`permission_denied`, `invalid_request`, `video_task_not_found`). The business `code` and `detail` (including `detail.reason`) are on `raw_response`.

**中文：**业务失败也是 HTTP 200 + 非 0 `code`，SDK 同样抛 `APIError`。`message` 优先取 `display_message`，否则取机器码文案（`permission_denied`、`invalid_request`、`video_task_not_found`）；业务 `code` 与 `detail`（含 `detail.reason`）在 `raw_response` 上。

```python
from cutrix import Client, AuthenticationError, RateLimitError
from cutrix.exceptions import APIError, SDKError

with Client(api_key="...") as client:
    try:
        result = client.video.translate(
            file_path="./demo.mp4",
            target_lang="zh",
        )
    except AuthenticationError:
        print("Invalid API key")
    except RateLimitError:
        print("Rate limit hit — slow down")
    except APIError as e:
        print(f"API error {e.status_code}: {e.message}")
    except SDKError as e:
        print(f"SDK error: {e}")
```

## Advanced `Client` options (optional) / 高级 `Client` 选项（可选）

**English:** Defaults: `base_url="https://www.cutrix.cc/v1"`, `timeout=30.0`. You may pass custom `headers` or an `httpx.Client` via `http_client` for proxies/pooling/retries.

**中文：**默认 `base_url="https://www.cutrix.cc/v1"`，`timeout=30.0`。可传额外 `headers`，或通过 `http_client` 注入自定义 `httpx.Client` 以配置代理、连接池、重试等。

```python
from cutrix import Client

client = Client(
    api_key="...",
    base_url="https://www.cutrix.cc/v1",
    timeout=60.0,
)
```

## Network & dependencies / 网络与依赖

**English:** Default install includes `httpx`, `pydantic`, and COS upload-related pieces; task creation follows the official upload flow. Do not assume hidden endpoints or fields not documented in README or official docs.

**中文：**默认安装包含 `httpx`、`pydantic` 与 COS 上传相关依赖；创建任务走官方上传链路。不要假设 README 或官方文档未列出的隐藏端点或字段。

## Domestic assistants (WorkBuddy / 小龙虾) / 国内助手（WorkBuddy / 小龙虾）

**English:** If the product uses a **one folder, one skill** layout similar to **Cursor Agent Skills**:

1. Place the entire `cutrix-python-sdk` folder where the product expects skills (often `.cursor/skills/cutrix-python-sdk/`—check that product’s docs).
2. Keep `SKILL.md` at the folder root.
3. Have the user run `pip install cutrix-video-translate-sdk` or `pip install -r requirements.txt` in the runtime environment.

To publish to **Claw Hub**, see `clawhub/cutrix-python-sdk/README.md` for `clawhub validate` / `clawhub publish`; ensure frontmatter `author` matches your clawhub.ai publisher id before publishing.

**中文：**若目标产品采用与 **Cursor Agent Skills** 类似的「单目录一技能」结构：

1. 将整个 `cutrix-python-sdk` 文件夹放到该产品要求的技能根路径（常见为项目内 `.cursor/skills/cutrix-python-sdk/`，以各产品文档为准）。
2. 保证目录根部存在本文件 `SKILL.md`。
3. 由用户在运行环境中执行 `pip install cutrix-video-translate-sdk` 或 `pip install -r requirements.txt`。

发布到 **Claw Hub** 时，见仓库内 `clawhub/cutrix-python-sdk/README.md` 的 `clawhub validate` / `clawhub publish` 步骤；发布前确认 frontmatter 的 `author` 与你在 clawhub.ai 上的发布者 ID 一致。

## Verification snippet (no network, no API key) / 验证用执行片段（无网络、无密钥）

**English:** Confirms the distribution is installed and `import cutrix` works; **does not** call the Cutrix API. Equivalent script: `python scripts/check_install.py`.

**中文：**仅确认已安装发行包且可 `import cutrix`，**不**调用 Cutrix API。等价脚本：`python scripts/check_install.py`。

```python
from __future__ import annotations

import importlib.metadata


def execute() -> dict[str, object]:
    import cutrix  # noqa: F401

    try:
        dist_ver = importlib.metadata.version("cutrix-video-translate-sdk")
    except importlib.metadata.PackageNotFoundError:
        dist_ver = "unknown"
    return {"import_ok": True, "distribution_version": dist_ver}
```

## Canonical docs / 权威文档

**English:**

- Repository root `README.md`: authoritative install, parameters, polling, language lists, and edge notes
- Repository root `README_ZH.md`: Simplified-Chinese mirror of `README.md`, kept in sync section by section
- `docs/ARCHITECTURE.md`: data flow `Client` → `VideoResource` → `_http`

Keep answers aligned with those sources. Skill semver (`version` in this file) is independent from the PyPI SDK version—bump `requirements.txt` pins and this `version` separately when releasing.

**中文：**

- 本仓库根目录 `README.md`：安装、参数、轮询、语言表与边界说明的权威来源
- 本仓库根目录 `README_ZH.md`：`README.md` 的简体中文镜像，章节与英文版逐段对应
- `docs/ARCHITECTURE.md`：`Client` → `VideoResource` → `_http` 数据流

回答用户时应与上述文档保持一致；本文件中的技能 `version` 与 PyPI SDK 版本独立维护，发布新 SDK 后可分别更新 `requirements.txt` 与技能 `version`（semver）。
