# Cutrix Python SDK

> 简体中文 | [English](https://github.com/wujiedub/cutrix-sdk-python/blob/main/README.md)

[Cutrix](https://www.cutrix.cc) AI 视频平台官方 Python SDK。几行 Python 即可完成视频翻译、配音与字幕。

```python
from cutrix import Client

with Client(api_key="...") as client:
    result = client.video.translate(
        file_path="./demo.mp4",
        target_lang="zh",
    )
    print(result.task_id)
```

## 环境要求

- Python 3.9+
- 一把 Cutrix API Key（在 [www.cutrix.cc](https://www.cutrix.cc) 注册获取）

## 安装

```bash
pip install cutrix-video-translate-sdk
```

## 快速上手

一段可直接复制的端到端完整流程：创建翻译任务、轮询直到完成、下载翻译后的字幕与配音成片，再把同一个已完成任务翻译成另一种语言。以下代码全部只用到 SDK 已提供的接口，无需再翻其它章节。

```python
import time

import httpx

from cutrix import Client

SUCCESS = {"succeed"}
FAILURE = {"failed"}


def wait_until_done(client: Client, task_id: int, *, timeout: float = 1200.0, interval: float = 20.0):
    """轮询 get_task() 直到任务进入终态，然后返回任务详情。"""
    deadline = time.monotonic() + timeout
    while True:
        task = client.video.get_task(task_id=task_id)
        print(f"任务 {task_id}: {task.status}")
        if task.status in SUCCESS:
            return task
        if task.status in FAILURE:
            # failed_message 会把已知的 failed_code 映射成可读文案
            raise RuntimeError(f"任务 {task_id} 失败：{task.failed_message}")
        if time.monotonic() > deadline:
            raise TimeoutError(f"任务 {task_id} 未在 {timeout}s 内完成")
        time.sleep(interval)  # get_task() 内置每客户端 1 次/秒的软限流


def download(url: str, dest: str) -> None:
    """把一个预签名地址（有效期约 12 小时）流式下载到本地文件。"""
    with httpx.stream("GET", url, follow_redirects=True) as resp:
        resp.raise_for_status()
        with open(dest, "wb") as fh:
            for chunk in resp.iter_bytes():
                fh.write(chunk)


with Client(api_key="your-cutrix-api-key") as client:
    # 1) 用本地文件创建翻译任务。SDK 会帮你跑完整个上传流程
    #    （init -> 上传对象存储 -> complete -> 创建任务）。
    #    提示：传 origin_srt="./source.srt" 可跳过语音识别，
    #    传 target_srt="./done.srt" 可跳过翻译、直接进入配音。
    created = client.video.translate(
        file_path="./demo.mp4",  # 待翻译的本地视频
        source_lang="auto",      # "auto" 自动识别口播语言，也可直接指定如 "pt", 语言代码可参考后续表格
        target_lang="zh",        # 翻译成中文
        add_subtitle=True,       # 把译文烧录进输出视频
        task_name="quickstart",  # 可选的人类可读任务名
    )
    task_id = created.task_id
    print("已创建任务：", task_id, "| 预计消耗（分钟）：", created.required_minutes)

    # 2) 等待翻译完成（状态：pending -> started -> succeed）。
    wait_until_done(client, task_id)

    # 3) 取回产物。字幕走专用的预签名地址；配音成片地址在已完成
    #    任务记录的 output_video_path 字段上。
    srt_url = client.video.get_srt_download_url(task_id=task_id).url
    video_url = client.video.get_task(task_id=task_id).output_video_path
    download(srt_url, "translated.srt")
    download(video_url, "translated.mp4")
    print("已保存 translated.srt + translated.mp4")

    # 4) 把同一个已完成任务再翻译成另一种语言（clone / 加译）。
    #    它复用已校对文案与识别中间产物——不重新上传、不再跑语音识别——
    #    并返回一个全新任务供轮询。
    clone = client.video.translate_to_language(task_id=task_id, target_lang="ja")
    print("已克隆 -> 日语，新任务：", clone.task_id, "（源任务", clone.source_task_id, "）")
    wait_until_done(client, clone.task_id)
    download(client.video.get_task(task_id=clone.task_id).output_video_path, "translated_ja.mp4")
    print("已保存 translated_ja.mp4")
```

> **用 URL 提交：** 除了本地 `file_path`，也可以传 `url="https://..."` 指向一个公网可下载的
> 视频直链——由服务端代下载，SDK 不再上传（因此 `progress_callback` 不会触发，任务初始
> `status` 为 `downloading`）。`file_path` 与 `url` 互斥，二者必须且只能指定其一，详见下方
> 「翻译视频」。

## Agent 集成（OpenClaw / ClawHub）

面向编码代理与技能市场（例如 OpenClaw 生态的 [Claw Hub](https://clawhub.ai/)），本仓库附带了可直接发布的技能目录 [`clawhub/cutrix-video-translate/`](https://github.com/wujiedub/cutrix-sdk-python/blob/main/clawhub/cutrix-video-translate/README.md)，内含 `SKILL.md`、安装版本约束，以及把同样结构复制进使用「单目录一技能」的国内助手产品（例如 WorkBuddy 类技能目录）的说明。

## 鉴权

在 [www.cutrix.cc](https://www.cutrix.cc) 注册并获取 API Key，构造客户端时传入：

```python
from cutrix import Client

client = Client(api_key="...")
```

或者从环境变量读取，避免把密钥硬编码进代码：

```python
import os
from cutrix import Client

client = Client(api_key=os.environ["CUTRIX_API_KEY"])
```

请按控制台签发的**原值**传入：SDK 会把这个值原样放进 `Authorization` 请求头，因此不需要额外拼接任何内容——不加 `Bearer ` 前缀，也不要假设 key 有固定前缀、长度或其它形态，把它当成不透明字符串处理。

## 翻译视频

用**本地文件**提交一个翻译任务（SDK 代你完成上传）：

```python
from cutrix import Client

with Client(api_key="...") as client:
    result = client.video.translate(
        file_path="./demo.mp4",   # file_path / url 二选一 — 本地视频路径
        target_lang="zh",          # 必填 — 目标语言（BCP-47）
        source_lang="auto",        # 可选 — 默认 "auto"（自动识别）
        task_name="my task",       # 可选 — 任务名称
        add_subtitle=True,         # 可选 — 是否把字幕烧进成片，默认 True
        erase_original_subtitle=False,  # 可选 — 是否擦除源视频的硬字幕
        remove_cutrix_logo=False,  # 可选 — 是否去除成片中的 Cutrix 内置 logo；默认 False 保留（与 API is_logo 反向映射）
        lip_sync=False,            # 可选 — 是否按翻译后的语音做口型同步
        # subtitle_region_top_left=(116, 903),      # 可选 — 字幕区域，见「字幕区域」
        # subtitle_region_bottom_right=(1810, 1021),  # 可选 — 字幕区域，见「字幕区域」
        # origin_srt="./source.srt",  # 可选 — 自带字幕，见「自带字幕文件」
        # target_srt="./translated.srt",  # 可选 — 直接跳过翻译
        # progress_callback=on_progress,  # 可选 — 接收 0-100 的上传进度
    )

    print(result.task_id)                   # int
    print(result.required_minutes)          # int   — 预计消耗的额度分钟数
    print(result.video_duration_seconds)    # float — 源视频时长（秒）
```

也可以直接提交一个**公网视频直链**，让服务端代下载——把 `file_path` 换成 `url`（二者必须
且只能指定其一；因为没有上传，`progress_callback` 不会触发）：

```python
from cutrix import Client

with Client(api_key="...") as client:
    result = client.video.translate(
        url="https://cdn.example.com/demo.mp4",  # 公网 http(s) 视频直链
        target_lang="zh",
    )
    # 服务端下载源文件期间，新任务的 status 为 "downloading"。
    print(result.task_id, result.status)
```

> 创建请求会阻塞直到服务端下载并探测完外链视频，慢速 CDN 下耗时可能远超 30s 的客户端默认超时。
> 因此对 `url` 提交，SDK 会自动把这一次请求的超时抬到**至少 300 秒**（若你自定义了
> `Client(timeout=...)` 且更大，则取你的值）。`file_path` 提交仍沿用常规的客户端超时。

`translate()` 会立即返回 `task_id`，真正的翻译在服务端异步执行——用 `get_task()` 轮询直到完成。

## 字幕区域

默认情况下服务把**整个画面**当作字幕区域。当源视频的字幕只出现在某一条带内——底部字幕、顶部标题、宣传条——传入该矩形的两个角点，字幕处理就只限定在这个区域。

```python
from cutrix import Client

with Client(api_key="...") as client:
    result = client.video.translate(
        file_path="./demo.mp4",
        target_lang="zh",
        erase_original_subtitle=True,                # 只有在擦除阶段区域参数才有意义
        subtitle_region_top_left=(116, 903),         # (x1, y1) 左上角
        subtitle_region_bottom_right=(1810, 1021),   # (x2, y2) 右下角
    )
```

### 参数

| 参数 | 类型 | 必填 | 默认值 | 含义 |
|---|---|---|---|---|
| `subtitle_region_top_left` | `int` 或 `float` 组成的 `(x, y)` | 仅可与 `subtitle_region_bottom_right` 一起传 | `None` | 字幕矩形左上角 |
| `subtitle_region_bottom_right` | `int` 或 `float` 组成的 `(x, y)` | 仅可与 `subtitle_region_top_left` 一起传 | `None` | 字幕矩形右下角 |

两个参数都是关键字参数，`translate()` 与兼容别名 `translate_file()` 都接受。它们在 `erase_original_subtitle=True` 时生效；`erase_original_subtitle=False` 时服务端继续按自己的默认方式处理区域。

### 坐标系

- 原点 `(0, 0)` 是**视频画面的左上角**。`x` 向右增大，`y` 向下增大，因此底部字幕带的 `y` 值很*大*。
- 取值是**源视频真实分辨率下的像素**——不是比例，也不是翻译后成片的分辨率。同一条 `y = 903..1021` 的字幕带，在 1920×1080 画面上接近底部，但在 1080×1920 竖屏上只到 47% 的位置。
- 矩形必须落在画面内。SDK 无法校验这一点（它不会去解码视频），API 也不会拒绝越界取值，所以请先读出分辨率：

```bash
ffprobe -v error -select_streams v:0 -show_entries stream=width,height -of csv=p=0 ./demo.mp4
# 1920,1080
```

如果你是在截图上目测字幕带，用画面比例换算通常比量像素更省事：

```python
def to_pixels(width, height, left, top, right, bottom):
    """把 0.0-1.0 的画面比例换算成两个 (x, y) 角点。"""
    return ((int(left * width), int(top * height)),
            (int(right * width), int(bottom * height)))


top_left, bottom_right = to_pixels(1920, 1080, left=0.06, top=0.84, right=0.94, bottom=0.95)
# (115, 907) (1804, 1026)
```

### 示例

横屏 1920×1080，擦除底部字幕带：

```python
client.video.translate(
    file_path="./demo.mp4",
    target_lang="zh",
    erase_original_subtitle=True,
    subtitle_region_top_left=(116, 903),
    subtitle_region_bottom_right=(1810, 1021),
)
```

竖屏 1080×1920，擦除位于画面上半部分的标题：

```python
client.video.translate(
    file_path="./promo.mp4",
    target_lang="en",
    erase_original_subtitle=True,
    subtitle_region_top_left=(40, 187),
    subtitle_region_bottom_right=(411, 253),
)
```

两个参数都不传即保持整屏默认——此时请求体与更早版本的 SDK 完全一致。

### 参数校验

角点在**上传开始之前**完成校验，因此写错参数不会白跑一次文件传输。所有校验失败都抛 `SDKError`：

| 错误写法 | 异常信息包含 |
|---|---|
| 只传了一个角点 | `must be provided together` |
| 角点不是长度为 2 的 `(x, y)` | `must be an (x, y) pair of pixel coordinates` |
| 坐标不是数字 | `must be a number of pixels` |
| 坐标是负数 | `must not be negative` |
| `x2 <= x1` 或 `y2 <= y1` | `must be to the bottom-right of` |

整数坐标序列化时不带 `.0` 后缀（写成 `34` 而不是 `34.0`）。内部把它们映射为 API 表单字段 `erase_subtitle_type="region"` 与 `erase_subtitle_region="[x1,y1,x2,y2]"`。

### 真实环境冒烟检查

仓库自带的冒烟脚本暴露了同样的选项。它会创建**真实任务并消耗额度**，只在需要端到端验证时使用：

```bash
CUTRIX_API_KEY=<your-api-key> python scripts/live_translate_file_check.py \
  --file-path ./demo.mp4 --target-lang zh \
  --erase-original-subtitle \
  --subtitle-region 116 903 1810 1021
```

## 自带字幕文件

默认流程在视频音频上跑 **语音识别 → 翻译 → 配音**。如果你已经有字幕文件，传入后 SDK 会随任务一起上传，服务端会跳过它本要计算的那个阶段：

- `origin_srt` — 源语言 `.srt`。跳过语音识别，改为从你的文本进行翻译。
- `target_srt` — 目标语言 `.srt`。完全跳过翻译，流程直接进入配音和烧字幕。

```python
from cutrix import Client

with Client(api_key="...") as client:
    result = client.video.translate(
        file_path="./demo.mp4",
        target_lang="zh",
        origin_srt="./source.srt",   # 可选 — 跳过语音识别
        # target_srt="./translated.srt",  # 可选 — 改为跳过翻译
    )

    print(result.has_input_srt)          # bool — 服务端是否接受 origin_srt
    print(result.has_input_target_srt)   # bool — 服务端是否接受 target_srt
```

### 参数

| 参数 | 类型 | 必填 | 默认 | 含义 |
|---|---|---|---|---|
| `origin_srt` | 本地路径（`str` \| `Path`） | 否 | `None` | 源语言 `.srt`；传入则跳过语音识别 |
| `target_srt` | 本地路径（`str` \| `Path`） | 否 | `None` | 目标语言 `.srt`；传入则跳过翻译 |

两者都是仅关键字参数，`translate()` 与别名 `translate_file()` 都接受。它们以 `multipart/form-data` 文件部件的形式随创建请求一起发送，与 `upload_video_id` 并存；视频本身仍走正常的 COS 上传。

文件会在**视频开始上传之前**读取，因此路径不存在会抛 `SDKError`，不会白白浪费一次完整传输。格式与内容由服务端校验——不合法的 `.srt` 返回业务 `code` `100001`（`detail` 会说明原因）。两者都不传则保持音频驱动的默认流程，请求体与早期 SDK 版本完全一致。

## 支持的语言

可以在运行时读取支持的语言码：

```python
from cutrix import SOURCE_LANGUAGES, TARGET_LANGUAGES

print(sorted(SOURCE_LANGUAGES))
print(sorted(TARGET_LANGUAGES))
```

支持的源语言（`source_lang`）：

| 语言码 | 语言 |
|---|---|
| `auto` | 自动识别 |
| `zh` | 中文（普通话） |
| `en` | 英语 |
| `yue` | 粤语 |
| `ar` | 阿拉伯语 |
| `cs` | 捷克语 |
| `da` | 丹麦语 |
| `de` | 德语 |
| `el` | 希腊语 |
| `es` | 西班牙语 |
| `fa` | 波斯语 |
| `fi` | 芬兰语 |
| `fil` | 菲律宾语 |
| `fr` | 法语 |
| `hi` | 印地语 |
| `hu` | 匈牙利语 |
| `id` | 印度尼西亚语 |
| `it` | 意大利语 |
| `ja` | 日语 |
| `ko` | 韩语 |
| `mk` | 马其顿语 |
| `ms` | 马来语 |
| `nl` | 荷兰语 |
| `pl` | 波兰语 |
| `pt` | 葡萄牙语 |
| `ro` | 罗马尼亚语 |
| `ru` | 俄语 |
| `sv` | 瑞典语 |
| `th` | 泰语 |
| `tr` | 土耳其语 |
| `vi` | 越南语 |

支持的目标语言（`target_lang`）：

| 语言码 | 语言 |
|---|---|
| `zh` | 中文（普通话） |
| `en` | 英语 |
| `ar` | 阿拉伯语 |
| `da` | 丹麦语 |
| `de` | 德语 |
| `el` | 希腊语 |
| `es` | 西班牙语 |
| `fi` | 芬兰语 |
| `fr` | 法语 |
| `he` | 希伯来语 |
| `hi` | 印地语 |
| `id` | 印度尼西亚语 |
| `it` | 意大利语 |
| `ja` | 日语 |
| `ko` | 韩语 |
| `ms` | 马来语 |
| `nl` | 荷兰语 |
| `no` | 挪威语 |
| `pl` | 波兰语 |
| `pt` | 葡萄牙语 |
| `ru` | 俄语 |
| `sv` | 瑞典语 |
| `sw` | 斯瓦希里语 |
| `th` | 泰语 |
| `tr` | 土耳其语 |
| `vi` | 越南语 |
| `pt_br` | 巴西葡萄牙语 |
| `ro` | 罗马尼亚语 |
| `fil` | 菲律宾语 |

## 轮询任务状态

翻译任务异步执行。提交后轮询 `get_task()`，直到任务进入终态：

| `status` | 含义 |
|---|---|
| `pending` | 任务排队中，等待调度 |
| `started` | 正在处理 |
| `succeed` | 翻译成功——`output_video_path` 可用 |
| `failed` | 任务失败——原因见 `failed_code` |

```python
import time
from cutrix import Client

SUCCESS = {"succeed"}
FAILURE = {"failed"}

with Client(api_key="...") as client:
    # 提交
    result = client.video.translate(
        file_path="./demo.mp4",
        target_lang="zh",
    )

    # 轮询直到终态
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

`get_task()` 返回字段：

| 字段 | 类型 | 说明 |
|---|---|---|
| `id` / `task_id` | `int` | 任务 ID |
| `status` | `str \| None` | 当前状态（见上表） |
| `output_video_path` | `str` | 翻译后视频的下载地址（成功时有值） |
| `input_video_path` | `str` | 原始上传视频的地址 |
| `source_lang` | `str \| None` | 识别出或指定的源语言 |
| `target_lang` | `str \| None` | 目标语言 |
| `input_video_duration` | `float \| None` | 源视频时长（秒） |
| `name` | `str \| None` | 任务名称 |
| `failed_code` | `int \| str \| None` | `status` 为 `failed` 时的失败码 |
| `failed_message` | `str \| None` | SDK 为已知 `failed_code` 提供的可读说明 |
| `created_at` | `datetime \| None` | 创建时间（UTC） |
| `estimate_finish_time` | `datetime \| None` | 预计完成时间（UTC） |
| `finished_at` | `datetime \| None` | 实际完成时间（UTC） |

> **注意：** `get_task()` 内置软限流（每个客户端实例约 1 次/秒），用于避免无意识的高频轮询。

已知 `failed_code`：

| 码 | 说明 |
|---|---|
| `2001` | 自动语种识别失败，请手动指定源语言后重试。 |
| `2002` | 未检测到音频，请确认视频包含音轨。 |
| `2003` | 未检测到视频，请确认文件包含视频内容。 |
| `2004` | 未知错误，请稍后重试或联系支持。 |
| `2005` | 源语言与目标语言相同，无需翻译。 |

也可以在运行时直接读取原始映射：

```python
from cutrix import FAILED_CODE_MESSAGES

print(FAILED_CODE_MESSAGES["2002"])
```

## 下载翻译产物

任务进入 `succeed` 后，翻译字幕与配音人声以**预签名下载地址**的形式提供。SDK 只负责返回链接，不代为下载字节：

```python
from cutrix import Client

with Client(api_key="...") as client:
    srt = client.video.get_srt_download_url(task_id=task_id)
    voice = client.video.get_voice_download_url(task_id=task_id)

    print(srt.url)    # https://<bucket>.cos.<region>.myqcloud.com/...?q-sign-algorithm=sha1&...
    print(voice.url)
```

| 方法 | 接口 | 产物 | 地址有效期 |
|---|---|---|---|
| `get_srt_download_url(task_id=...)` | `POST /v1/get_task_srt_download_url` | 翻译后字幕（`.srt`） | 12 小时 |
| `get_voice_download_url(task_id=...)` | `POST /v1/get_task_voice_download_url` | 配音纯人声（`.wav`，24 kHz 单声道，不含背景音） | 12 小时 |

两者都返回 `TaskDownloadUrlResponse`，其中只有一个 `url` 字段。请勿缓存地址——过期后存储服务会返回 `403`，需要时重新调用取新地址。你不能（也不需要）传文件名：服务端会从任务记录里解析出真实对象路径再签名。

> **权益：** 字幕下载属于付费套餐能力。`free` 套餐下 API 返回业务码 `100003`，`detail.reason == "srt_requires_paid_plan"`，SDK 会抛出 `APIError`。

这些产物由渲染成片的同一个任务写出，因此**刚刚**变成 `succeed` 的任务仍可能返回 `100001`，`detail.reason` 为 `translated_srt_not_ready` / `translated_voice_not_ready`——重试即可。

仓库自带的冒烟脚本会在真实任务成功后读取这三项并打印在 `artifacts` 字段（某个产物暂不可用时记为 `{"error": ...}`，不会让整次检查失败）。该脚本会创建真实任务并消耗额度：

```bash
CUTRIX_API_KEY=<your-api-key> python scripts/live_translate_file_check.py \
  --file-path ./demo.mp4 --target-lang zh
```

## 获取逐句对照表

`get_sentence_list()` 直接在响应体里返回逐句时间轴——起止时间、说话人、原文与译文，因此无需下载、也不会过期：

```python
from cutrix import Client

with Client(api_key="...") as client:
    sentences = client.video.get_sentence_list(task_id=task_id)

    print(sentences.time_unit)   # "milliseconds"
    for item in sentences.sentence_list:
        print(item.start, item.end, item.speaker, item.text, "->", item.translated_text)
```

| 字段 | 类型 | 说明 |
|---|---|---|
| `task_id` | `int` | 这些句子所属的任务 |
| `task_status` | `str \| None` | 调用成功时为 `succeed` |
| `time_unit` | `str` | 固定 `"milliseconds"`——`start` / `end` **不是**秒 |
| `sentence_count` | `int` | `sentence_list` 的长度 |
| `sentence_list` | `list[SentenceItem]` | 完全按服务端存储的时间轴顺序 |

每条 `SentenceItem` 含 `start` / `end`（`float | None`，毫秒）、`speaker`（`"1"` 这类数字字符串，任务没有人声分离结果时为空串）、`text`（原文）与 `translated_text`（译文）。

把毫秒换算成 SRT 时间轴只需基础运算：

```python
def to_srt_time(ms: float) -> str:
    hours, rest = divmod(int(ms), 3_600_000)
    minutes, rest = divmod(rest, 60_000)
    seconds, millis = divmod(rest, 1_000)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d},{millis:03d}"


to_srt_time(400)   # '00:00:00,400'
```

逐句数据是实时读取任务中间结果得到的；当该结果缺失或不可读时，调用抛 `APIError`，业务码 `100001`，`detail.reason` 为 `intermediate_result_not_ready`、`intermediate_result_unparsable` 或 `sentence_list_not_ready`。

## 翻译成其它语言

任务达到 `succeed` 后，可以把它克隆到**另一种目标语言**，无需重新上传视频、也无需重跑语音识别。`translate_to_language()` 复用已校对的文案与识别中间产物，直接从翻译步骤继续，并返回一个全新任务：

```python
from cutrix import Client

with Client(api_key="...") as client:
    clone = client.video.translate_to_language(
        task_id=232466,       # 必填 — 一个 status 为 succeed 的源任务
        target_lang="ja",     # 必填 — 不能与源任务的目标语言相同
        # task_name="ja cut",           # 可选 — 不传沿用源任务名
        # add_subtitle=True,            # 可选 — 不传沿用源任务设置
        # subtitle_pos_y=0.85,          # 可选 — 字幕纵向位置
        # remove_cutrix_logo=True,      # 可选 — 去除 logo；与 API 字段 is_logo 反向映射
        # remove_background_audio=True, # 可选 — 仅保留人声
    )

    print(clone.task_id)         # int — 新任务；用 get_task() 轮询它
    print(clone.source_task_id)  # int — 被克隆的源任务
    print(clone.used_credits)    # int — 为新语言本次重新扣减的积分
```

`clone.task_id` 是新任务。用 `get_task()` 轮询它直到 `status == "succeed"`，之后取产物的方式与 `translate()` 创建的任务完全一致。

### 参数

| 参数 | 类型 | 必填 | 默认 | 含义 |
|---|---|---|---|---|
| `task_id` | `int` | 是 | — | 源任务；必须 `succeed` 且属于当前账号 |
| `target_lang` | `str` | 是 | — | 新目标语言（BCP-47）；不能与源任务的目标语言相同 |
| `task_name` | `str` | 否 | 沿用源任务 | 新任务名（最多 512 字符） |
| `add_subtitle` | `bool` | 否 | 沿用源任务 | 覆盖是否烧录字幕 |
| `subtitle_pos_y` | `float` | 否 | 沿用源任务 | 字幕纵向位置比例（约 `0~1`） |
| `remove_cutrix_logo` | `bool` | 否 | 沿用源任务 | 是否去除 Cutrix 内置 logo；与 API `is_logo` 反向映射（`True`→`is_logo=false`） |
| `remove_background_audio` | `bool` | 否 | 沿用源任务 | 覆盖是否去背景音 |

每个可选参数**只在你显式传入时**才会发送——不传则服务端沿用源任务的值；传入即为覆盖。

### 哪些任务可以加译

`get_task()` 会返回 `able_to_clone`，可在调用前先判断：

```python
task = client.video.get_task(task_id=232466)
if task.status == "succeed" and task.able_to_clone:
    client.video.translate_to_language(task_id=task.task_id, target_lang="ja")
```

创建超过 **30 天** 的任务、以及改写类任务（`type="rewrite"`）该值为 `False`，它们没有可复用的中间产物。加译克隆出的始终是独立单任务，不会归入任何剧集合集。加译会按新目标语言重新扣一次积分；失败返回 `100001`（目标语言非法、源任务未完成、无有效套餐）、`100004`（源任务不存在）、`400005`（积分不足）或 `429`（并发已满）。

## 兼容别名

`client.video.translate_file(...)` 仍保留，是 `client.video.translate(...)` 的薄别名。SDK 会完成整条上传链路：初始化 -> 上传云存储 -> 完成回调 -> 创建任务。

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
        progress_callback=on_progress,   # 可选 — 接收 0–100
    )

    print(f"\ntask_id: {result.task_id}")
```

## 错误处理

所有 SDK 异常都继承自 `SDKError`，HTTP 相关异常继承自 `APIError`。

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
        print("API Key 无效")
    except RateLimitError:
        print("触发限流 — 请放慢请求")
    except APIError as e:
        print(f"API error {e.status_code}: {e.message}")
    except SDKError as e:
        print(f"SDK error: {e}")
```

| 异常 | 触发时机 |
|---|---|
| `AuthenticationError` | HTTP 401 —— API Key 无效或缺失 |
| `RateLimitError` | HTTP 429 —— 请求过多 |
| `APIError` | 其它 HTTP 错误，或响应中 `code` 非 0 |
| `SDKError` | 本地错误（例如文件不存在、缺少依赖） |

`APIError` 属性：`message`（str）、`status_code`（int | None）、`raw_response`（any）。

服务端返回业务失败时，HTTP 状态码仍是 200，只是响应信封里的 `code` 非 0。对这种情况 SDK 同样抛 `APIError`：`message` 优先取服务端给的 `display_message`，没有就退回机器可读的 `message`；而 `code`、`detail`（含 `detail.reason`）保留在 `raw_response` 上：

```python
from cutrix.exceptions import APIError

try:
    client.video.get_srt_download_url(task_id=task_id)
except APIError as e:
    reason = (e.raw_response or {}).get("detail", {}).get("reason")
    if e.raw_response.get("code") == 100003 and reason == "srt_requires_paid_plan":
        ...  # 需要先升级套餐再重试
```

## 高级选项

```python
from cutrix import Client

client = Client(
    api_key="...",
    base_url="https://www.cutrix.cc/v1",  # 默认值
    timeout=60.0,                          # 请求超时（秒），默认 30.0
)
```

也可以注入一个预先配置好的 `httpx.Client`，完全掌控连接池、代理或重试策略：

```python
import httpx
from cutrix import Client

transport = httpx.HTTPTransport(retries=3)
with Client(api_key="...", http_client=httpx.Client(transport=transport)) as client:
    ...
```
