# Cutrix Python SDK

> English | [简体中文](https://github.com/wujiedub/cutrix-sdk-python/blob/main/README_ZH.md)

The official Python SDK for the [Cutrix](https://www.cutrix.cc) AI video platform.
Translate, dub, and add subtitles to videos with a few lines of Python.

```python
from cutrix import Client

with Client(api_key="...") as client:
    result = client.video.translate(
        file_path="./demo.mp4",
        target_lang="zh",
    )
    print(result.task_id)
```

## Requirements

- Python 3.9+
- A Cutrix API key — register at [www.cutrix.cc](https://www.cutrix.cc) to get one

## Installation

```bash
pip install cutrix-video-translate-sdk
```

## Quick start

A complete, copy-paste end-to-end flow: create a translation task, poll it until it
finishes, download the translated subtitles and dubbed video, then re-translate the
same finished task into another language. Everything below runs against the public
API with only the calls the SDK already exposes — no other section required.

```python
import time

import httpx

from cutrix import Client

SUCCESS = {"succeed"}
FAILURE = {"failed"}


def wait_until_done(client: Client, task_id: int, *, timeout: float = 1200.0, interval: float = 10.0):
    """Poll get_task() until the task reaches a terminal status, then return it."""
    deadline = time.monotonic() + timeout
    while True:
        task = client.video.get_task(task_id=task_id)
        print(f"task {task_id}: {task.status}")
        if task.status in SUCCESS:
            return task
        if task.status in FAILURE:
            # failed_message maps known failed_code values to readable text
            raise RuntimeError(f"task {task_id} failed: {task.failed_message}")
        if time.monotonic() > deadline:
            raise TimeoutError(f"task {task_id} did not finish within {timeout}s")
        time.sleep(interval)  # get_task() is soft rate-limited to 1 call/second/client


def download(url: str, dest: str) -> None:
    """Stream a pre-signed URL (valid ~12h) down to a local file."""
    with httpx.stream("GET", url, follow_redirects=True) as resp:
        resp.raise_for_status()
        with open(dest, "wb") as fh:
            for chunk in resp.iter_bytes():
                fh.write(chunk)


with Client(api_key="your-cutrix-api-key") as client:
    # 1) Create a translation task from a local file. The SDK handles the whole
    #    upload for you (init -> upload to cloud storage -> complete -> create).
    #    Tip: pass origin_srt="./source.srt" to skip speech recognition, or
    #    target_srt="./done.srt" to skip translation and go straight to dubbing.
    created = client.video.translate(
        file_path="./demo.mp4",  # local video to translate
        source_lang="pt",        # "auto" detects the spoken language; or pin e.g. "pt", refer to the language code below
        target_lang="zh",        # translate into Chinese
        add_subtitle=True,       # burn the translated subtitles into the output video
        task_name="quickstart",  # optional human-readable label
    )
    task_id = created.task_id
    print("created task:", task_id, "| est. cost (min):", created.required_minutes)

    # 2) Wait for the translation to finish (status: pending -> started -> succeed).
    wait_until_done(client, task_id)

    # 3) Fetch the results. Subtitles come from a dedicated pre-signed URL; the
    #    dubbed video URL lives on the completed task record (output_video_path).
    srt_url = client.video.get_srt_download_url(task_id=task_id).url
    video_url = client.video.get_task(task_id=task_id).output_video_path
    download(srt_url, "translated.srt")
    download(video_url, "translated.mp4")
    print("saved translated.srt + translated.mp4")

    # 4) Re-translate the SAME finished task into another language (clone / 加译).
    #    It reuses the proofread text and recognition artifacts — no re-upload and no
    #    second speech recognition — and returns a brand-new task to poll.
    clone = client.video.translate_to_language(task_id=task_id, target_lang="ja")
    print("cloned -> Japanese, new task:", clone.task_id, "(from", clone.source_task_id, ")")
    wait_until_done(client, clone.task_id)
    download(client.video.get_task(task_id=clone.task_id).output_video_path, "translated_ja.mp4")
    print("saved translated_ja.mp4")
```

> **Submitting by URL:** instead of a local `file_path`, you can pass `url="https://..."`
> pointing at a public, downloadable video link — the server fetches it, so no upload
> happens and `progress_callback` never fires (the task starts in status `downloading`).
> `file_path` and `url` are mutually exclusive; provide exactly one. See "Translate a
> video" below.

## Agent integrations (OpenClaw / ClawHub)

For coding agents and skill marketplaces (for example [Claw Hub](https://clawhub.ai/) in the OpenClaw ecosystem), this repository ships a ready-to-publish skill folder at [`clawhub/cutrix-video-translate/`](https://github.com/wujiedub/cutrix-sdk-python/blob/main/clawhub/cutrix-video-translate/README.md). It contains `SKILL.md`, install pins, and notes for copying the same layout into domestic assistant products that use per-folder skills (for example WorkBuddy-style skill directories).

## Authentication

Sign up at [www.cutrix.cc](https://www.cutrix.cc) to get your API key, then pass it
when constructing the client:

```python
from cutrix import Client

client = Client(api_key="...")
```

Or read it from an environment variable to avoid hard-coding secrets:

```python
import os
from cutrix import Client

client = Client(api_key=os.environ["CUTRIX_API_KEY"])
```

Pass the key exactly as the console issues it — the SDK sends the value verbatim as the
`Authorization` header, so there is nothing to add: no `Bearer ` prefix, and no assumed
prefix, length, or other shape. Treat it as an opaque string.

## Translate a video

Submit a translation task from a **local file** (the SDK uploads it for you):

```python
from cutrix import Client

with Client(api_key="...") as client:
    result = client.video.translate(
        file_path="./demo.mp4",   # one of file_path / url — local video path
        target_lang="zh",          # required — target language (BCP-47)
        source_lang="auto",        # optional — default: "auto" (auto-detect)
        task_name="my task",       # optional — human-readable label
        add_subtitle=True,         # optional — burn subtitles into output, default True
        erase_original_subtitle=False,  # optional — erase hard-coded source subtitles
        remove_cutrix_logo=False,  # optional — remove the built-in Cutrix logo; default False keeps it (maps inversely to API is_logo)
        lip_sync=False,            # optional — whether sync lips according to the translated voice
        # subtitle_region_top_left=(116, 903),      # optional — subtitle area, see "Subtitle region"
        # subtitle_region_bottom_right=(1810, 1021),  # optional — subtitle area, see "Subtitle region"
        # origin_srt="./source.srt",  # optional — bring your own subtitles, see "Bring your own subtitles"
        # target_srt="./translated.srt",  # optional — skip translation entirely
        # progress_callback=on_progress,  # optional — receives upload progress 0-100
    )

    print(result.task_id)                   # int
    print(result.required_minutes)          # int   — estimated quota cost
    print(result.video_duration_seconds)    # float — source video duration
```

Or submit a **public video link** and let the server download it — pass `url` instead
of `file_path` (provide exactly one of the two; `progress_callback` does not fire
because there is no upload):

```python
from cutrix import Client

with Client(api_key="...") as client:
    result = client.video.translate(
        url="https://cdn.example.com/demo.mp4",  # public http(s) video link
        target_lang="zh",
    )
    # While the server fetches the link, the new task reports status "downloading".
    print(result.task_id, result.status)
```

> The create request blocks while the server downloads and probes the remote video, which
> can take well over the 30s client default on a slow CDN. For `url` submissions the SDK
> therefore raises that call's timeout to **at least 300 seconds** automatically (or to your
> own `Client(timeout=...)` when you configure a larger value). `file_path` submissions keep
> the normal client timeout.

`translate()` returns immediately with a `task_id`. The actual translation runs
asynchronously — use `get_task()` to poll for completion.

## Subtitle region

By default the service treats the **whole frame** as the subtitle area. When the source
video carries hard-coded subtitles only in one band — bottom captions, a top headline, a
promotional strip — pass the two corners of that rectangle and subtitle processing is
restricted to it.

```python
from cutrix import Client

with Client(api_key="...") as client:
    result = client.video.translate(
        file_path="./demo.mp4",
        target_lang="zh",
        erase_original_subtitle=True,                # the region only matters while erasing
        subtitle_region_top_left=(116, 903),         # (x1, y1) top-left corner
        subtitle_region_bottom_right=(1810, 1021),   # (x2, y2) bottom-right corner
    )
```

### Parameters

| Parameter | Type | Required | Default | Meaning |
|---|---|---|---|---|
| `subtitle_region_top_left` | `(x, y)` of `int` or `float` | only together with `subtitle_region_bottom_right` | `None` | Top-left corner of the subtitle rectangle |
| `subtitle_region_bottom_right` | `(x, y)` of `int` or `float` | only together with `subtitle_region_top_left` | `None` | Bottom-right corner of the subtitle rectangle |

Both parameters are keyword-only and are accepted by `translate()` as well as by the
`translate_file()` alias. They take effect when `erase_original_subtitle=True`; with
`erase_original_subtitle=False` the server keeps its own default handling for the region.

### Coordinate system

- The origin `(0, 0)` is the **top-left corner of the video frame**. `x` grows to the
  right, `y` grows downwards, so a bottom caption band has a *large* `y`.
- Values are **pixels of the source video's real resolution** — not a fraction, and not
  the resolution of the translated output. The band `y = 903..1021` is near the bottom of
  a 1920×1080 frame but only 47% down a 1080×1920 portrait frame.
- The rectangle has to stay inside the frame. The SDK cannot verify that because it does
  not decode the video, and the API does not reject out-of-bounds values either, so read
  the resolution first:

```bash
ffprobe -v error -select_streams v:0 -show_entries stream=width,height -of csv=p=0 ./demo.mp4
# 1920,1080
```

If you eyeballed the band on a screenshot, converting fractions of the frame is usually
easier than measuring pixels:

```python
def to_pixels(width, height, left, top, right, bottom):
    """Turn 0.0-1.0 frame fractions into the two (x, y) corners."""
    return ((int(left * width), int(top * height)),
            (int(right * width), int(bottom * height)))


top_left, bottom_right = to_pixels(1920, 1080, left=0.06, top=0.84, right=0.94, bottom=0.95)
# (115, 907) (1804, 1026)
```

### Examples

Landscape 1920×1080, erase the bottom caption band:

```python
client.video.translate(
    file_path="./demo.mp4",
    target_lang="zh",
    erase_original_subtitle=True,
    subtitle_region_top_left=(116, 903),
    subtitle_region_bottom_right=(1810, 1021),
)
```

Portrait 1080×1920, erase a headline sitting in the upper part of the frame:

```python
client.video.translate(
    file_path="./promo.mp4",
    target_lang="en",
    erase_original_subtitle=True,
    subtitle_region_top_left=(40, 187),
    subtitle_region_bottom_right=(411, 253),
)
```

Omit both parameters to keep the whole-screen default — the request body then stays
identical to earlier SDK versions.

### Validation

The corners are validated **before the upload starts**, so a typo never costs a full file
transfer. Every failure raises `SDKError`:

| Mistake | Message contains |
|---|---|
| Only one corner passed | `must be provided together` |
| Corner is not a two-item `(x, y)` pair | `must be an (x, y) pair of pixel coordinates` |
| Coordinate is not a number | `must be a number of pixels` |
| Coordinate is negative | `must not be negative` |
| `x2 <= x1` or `y2 <= y1` | `must be to the bottom-right of` |

Whole-number coordinates are serialized without a trailing `.0` (`34`, not `34.0`).
Internally the corners map to the API form fields `erase_subtitle_type="region"` and
`erase_subtitle_region="[x1,y1,x2,y2]"`.

### Live check

The bundled smoke test exposes the same option. It creates a real task and consumes
credits, so use it only when you want an end-to-end check:

```bash
CUTRIX_API_KEY=<your-api-key> python scripts/live_translate_file_check.py \
  --file-path ./demo.mp4 --target-lang zh \
  --erase-original-subtitle \
  --subtitle-region 116 903 1810 1021
```

## Bring your own subtitles

By default the pipeline runs **speech recognition → translation → dubbing** on the video
audio. When you already have a subtitle file, pass it in and the SDK uploads it with the
task so the server skips the stage it would otherwise compute:

- `origin_srt` — a source-language `.srt`. Speech recognition is skipped and the
  translation runs from your text instead of the audio.
- `target_srt` — a target-language `.srt`. Translation is skipped entirely and the
  pipeline goes straight to dubbing and burning subtitles.

```python
from cutrix import Client

with Client(api_key="...") as client:
    result = client.video.translate(
        file_path="./demo.mp4",
        target_lang="zh",
        origin_srt="./source.srt",   # optional — skip speech recognition
        # target_srt="./translated.srt",  # optional — skip translation instead
    )

    print(result.has_input_srt)          # bool — server accepted origin_srt
    print(result.has_input_target_srt)   # bool — server accepted target_srt
```

### Parameters

| Parameter | Type | Required | Default | Meaning |
|---|---|---|---|---|
| `origin_srt` | local path (`str` \| `Path`) | no | `None` | Source-language `.srt`; skips speech recognition when set |
| `target_srt` | local path (`str` \| `Path`) | no | `None` | Target-language `.srt`; skips translation when set |

Both are keyword-only and accepted by `translate()` and the `translate_file()` alias.
They are sent as `multipart/form-data` file parts on the create request, alongside the
`upload_video_id`; the video itself still goes through the normal COS upload.

The file is read **before the video upload starts**, so a missing path raises `SDKError`
without costing a full transfer. Format and content are validated server-side — a bad
`.srt` returns business `code` `100001` (`detail` explains why). Omit both parameters to
keep the audio-driven default; the request body then stays identical to earlier SDK
versions.

## Supported languages

You can inspect supported language codes at runtime:

```python
from cutrix import SOURCE_LANGUAGES, TARGET_LANGUAGES

print(sorted(SOURCE_LANGUAGES))
print(sorted(TARGET_LANGUAGES))
```

Supported source languages (`source_lang`):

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

Supported target languages (`target_lang`):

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
| `pt_br` | Brazilian Portuguese |
| `ro` | Romanian |
| `fil` | Filipino |


## Poll task status

Translation tasks run asynchronously. After submitting, poll `get_task()` until
the task reaches a terminal state:

| `status` | Meaning |
|---|---|
| `pending` | Task is queued, waiting to be picked up |
| `started` | Processing is in progress |
| `succeed` | Translation finished successfully — `output_video_path` is available |
| `failed` | Task failed — check `failed_code` for the reason |

```python
import time
from cutrix import Client

SUCCESS = {"succeed"}
FAILURE = {"failed"}

with Client(api_key="...") as client:
    # Submit
    result = client.video.translate(
        file_path="./demo.mp4",
        target_lang="zh",
    )

    # Poll until done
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

`get_task()` response fields:

| Field | Type | Description |
|---|---|---|
| `id` / `task_id` | `int` | Task identifier |
| `status` | `str \| None` | Current status (see table above) |
| `output_video_path` | `str` | Download URL of the translated video (populated on success) |
| `input_video_path` | `str` | URL of the original uploaded video |
| `source_lang` | `str \| None` | Detected or specified source language |
| `target_lang` | `str \| None` | Target language |
| `input_video_duration` | `float \| None` | Source video length in seconds |
| `name` | `str \| None` | Task label |
| `failed_code` | `int \| str \| None` | Error code when `status` is `failed` |
| `failed_message` | `str \| None` | SDK-provided human-readable message for known `failed_code` values |
| `created_at` | `datetime \| None` | Task creation time (UTC) |
| `estimate_finish_time` | `datetime \| None` | Estimated completion time (UTC) |
| `finished_at` | `datetime \| None` | Actual completion time (UTC) |

> **Note:** `get_task()` has a built-in soft rate limit (1 call/second per client
> instance) to prevent accidental hot-loop polling.

Known `failed_code` values:

| Code | Message |
|---|---|
| `2001` | Automatic language detection failed. Please select the source language manually and try again. |
| `2002` | No audio was detected. Please make sure the video contains an audio track. |
| `2003` | No video was detected. Please make sure the file contains video content. |
| `2004` | Unknown error. Please try again later or contact support. |
| `2005` | The source and target languages are the same, so translation is not needed. |

You can also access the raw mapping at runtime:

```python
from cutrix import FAILED_CODE_MESSAGES

print(FAILED_CODE_MESSAGES["2002"])
```

## Download translated artifacts

Once a task reaches `succeed`, the translated subtitles and the dubbed voice track are
available as a **pre-signed download URL**. The SDK hands back the link; it never streams
the bytes itself.

```python
from cutrix import Client

with Client(api_key="...") as client:
    srt = client.video.get_srt_download_url(task_id=task_id)
    voice = client.video.get_voice_download_url(task_id=task_id)

    print(srt.url)    # https://<bucket>.cos.<region>.myqcloud.com/...?q-sign-algorithm=sha1&...
    print(voice.url)
```

| Method | Endpoint | Artifact | URL validity |
|---|---|---|---|
| `get_srt_download_url(task_id=...)` | `POST /v1/get_task_srt_download_url` | translated subtitles (`.srt`) | 12 hours |
| `get_voice_download_url(task_id=...)` | `POST /v1/get_task_voice_download_url` | dubbed voice track (`.wav`, 24 kHz mono, no background audio) | 12 hours |

Both return `TaskDownloadUrlResponse`, which holds a single `url` field. Ask for a fresh
URL instead of caching one — an expired link is rejected by the storage service with `403`.
You cannot (and must not) pass a file name: the server resolves the real object path from
the task record and signs that.

> **Entitlement:** subtitle download belongs to the paid plans. On a `free` plan the API
> answers with business code `100003` and `detail.reason == "srt_requires_paid_plan"`,
> which the SDK raises as `APIError`.

Artifacts are written by the same job that renders the video, so a task that has *just*
turned `succeed` may still fail with `100001` and `detail.reason`
`translated_srt_not_ready` / `translated_voice_not_ready` — retry the call.

The bundled smoke check reads all three once a live task succeeds and prints them under
`artifacts` (an unavailable artifact is reported as `{"error": ...}` instead of failing the
run). It creates a real task and consumes credits:

```bash
CUTRIX_API_KEY=<your-api-key> python scripts/live_translate_file_check.py \
  --file-path ./demo.mp4 --target-lang zh
```

## Read the bilingual sentence list

`get_sentence_list()` returns the per-sentence timeline — timing, speaker, source text and
translation — directly in the response body, so it needs no download and never expires:

```python
from cutrix import Client

with Client(api_key="...") as client:
    sentences = client.video.get_sentence_list(task_id=task_id)

    print(sentences.time_unit)   # "milliseconds"
    for item in sentences.sentence_list:
        print(item.start, item.end, item.speaker, item.text, "->", item.translated_text)
```

| Field | Type | Notes |
|---|---|---|
| `task_id` | `int` | Task the rows belong to |
| `task_status` | `str \| None` | `succeed` for a successful call |
| `time_unit` | `str` | Fixed `"milliseconds"` — `start` / `end` are **not** seconds |
| `sentence_count` | `int` | Length of `sentence_list` |
| `sentence_list` | `list[SentenceItem]` | Timeline order exactly as stored by the service |

Every `SentenceItem` carries `start` / `end` (`float | None`, milliseconds), `speaker`
(a numeric string such as `"1"`, empty when the task has no speaker-separation result),
`text` (source language) and `translated_text`.

Convert milliseconds into an SRT cue with plain arithmetic:

```python
def to_srt_time(ms: float) -> str:
    hours, rest = divmod(int(ms), 3_600_000)
    minutes, rest = divmod(rest, 60_000)
    seconds, millis = divmod(rest, 1_000)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d},{millis:03d}"


to_srt_time(400)   # '00:00:00,400'
```

The sentence list is read live from the task's intermediate result; while that result is
missing or unreadable the call raises `APIError` with code `100001` and `detail.reason`
`intermediate_result_not_ready`, `intermediate_result_unparsable` or
`sentence_list_not_ready`.

## Translate to another language

Once a task reaches `succeed`, you can clone it into **another target language** without
re-uploading the video or re-running speech recognition. `translate_to_language()` reuses
the proofread text and the recognition artifacts, continuing straight from the translation
step, and returns a brand-new task:

```python
from cutrix import Client

with Client(api_key="...") as client:
    clone = client.video.translate_to_language(
        task_id=232466,       # required — a source task in status "succeed"
        target_lang="ja",     # required — must differ from the source task's language
        # task_name="ja cut",           # optional — omit to reuse the source name
        # add_subtitle=True,            # optional — omit to reuse the source setting
        # subtitle_pos_y=0.85,          # optional — subtitle vertical position
        # remove_cutrix_logo=True,      # optional — remove logo; maps inversely to API is_logo
        # remove_background_audio=True, # optional — keep vocals only
    )

    print(clone.task_id)         # int — the NEW task; poll this one with get_task()
    print(clone.source_task_id)  # int — the task it was cloned from
    print(clone.used_credits)    # int — credits re-charged for the new language
```

`clone.task_id` is the new task. Poll it with `get_task()` until `status == "succeed"`,
then read artifacts exactly as you would for a task created by `translate()`.

### Parameters

| Parameter | Type | Required | Default | Meaning |
|---|---|---|---|---|
| `task_id` | `int` | yes | — | Source task; must be `succeed` and belong to this account |
| `target_lang` | `str` | yes | — | New target language (BCP-47); must differ from the source task's |
| `task_name` | `str` | no | reuse source | Name for the new task (max 512 chars) |
| `add_subtitle` | `bool` | no | reuse source | Override subtitle burn-in |
| `subtitle_pos_y` | `float` | no | reuse source | Subtitle vertical position ratio (~`0~1`) |
| `remove_cutrix_logo` | `bool` | no | reuse source | Remove the built-in Cutrix logo; maps inversely to API `is_logo` (`True`→`is_logo=false`) |
| `remove_background_audio` | `bool` | no | reuse source | Override background-audio removal |

Every optional parameter is sent **only when you pass it** — leaving it out makes the
server inherit the source task's value. Pass it explicitly to override.

### Which tasks can be cloned

`get_task()` exposes `able_to_clone` so you can check before calling:

```python
task = client.video.get_task(task_id=232466)
if task.status == "succeed" and task.able_to_clone:
    client.video.translate_to_language(task_id=task.task_id, target_lang="ja")
```

It is `False` for tasks created more than **30 days** ago and for rewrite-type tasks
(`type="rewrite"`), which have no reusable intermediate artifacts. A clone is always an
independent single task and never joins a series/album. Cloning re-charges credits for the
new language; failures return `100001` (bad target, source not `succeed`, no active plan),
`100004` (unknown source task), `400005` (insufficient credits) or `429` (concurrency limit).

## Compatibility alias

`client.video.translate_file(...)` is still available as a thin alias of
`client.video.translate(...)`. The SDK handles the full upload flow for you:
init -> upload to cloud storage -> complete -> create task.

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
        progress_callback=on_progress,   # optional — receives 0–100
    )

    print(f"\ntask_id: {result.task_id}")
```

## Error handling

All SDK errors inherit from `SDKError`. HTTP errors inherit from `APIError`.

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

| Exception | When |
|---|---|
| `AuthenticationError` | HTTP 401 — invalid or missing API key |
| `RateLimitError` | HTTP 429 — too many requests |
| `APIError` | Any other HTTP error or non-zero `code` in API response |
| `SDKError` | Local errors (e.g. file not found, missing required dependency) |

`APIError` attributes: `message` (str), `status_code` (int | None), `raw_response` (any).

The service reports business failures with HTTP 200 and a non-zero `code` in the envelope.
The SDK raises `APIError` for those too: `message` carries `display_message` when the API
provides one and falls back to the machine-readable `message` otherwise, while `code`,
`detail` (including `detail.reason`) stay readable on `raw_response`:

```python
from cutrix.exceptions import APIError

try:
    client.video.get_srt_download_url(task_id=task_id)
except APIError as e:
    reason = (e.raw_response or {}).get("detail", {}).get("reason")
    if e.raw_response.get("code") == 100003 and reason == "srt_requires_paid_plan":
        ...  # upgrade the plan before retrying
```

## Advanced options

```python
from cutrix import Client

client = Client(
    api_key="...",
    base_url="https://www.cutrix.cc/v1",  # default
    timeout=60.0,                          # request timeout in seconds, default 30.0
)
```

You can also inject a pre-configured `httpx.Client` for full control over
connection pooling, proxies, or retry policies:

```python
import httpx
from cutrix import Client

transport = httpx.HTTPTransport(retries=3)
with Client(api_key="...", http_client=httpx.Client(transport=transport)) as client:
    ...
```
