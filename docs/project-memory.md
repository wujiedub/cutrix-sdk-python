# Project Memory

本文件是给未来 AI 快速建立上下文的项目记忆入口。每次重要变更后都必须更新。

开始任何非琐碎任务前，应优先阅读：

- `AGENTS.md`
- `docs/ARCHITECTURE.md`
- `docs/CHANGELOG.md`

## 当前目标

- 构建一个对标 OpenAI 风格的产品级 Python SDK
- 面向 AI 视频平台场景，例如翻译、配音、字幕生成
- 当前阶段以 SDK 基础设施、规范和可扩展骨架为主
- 目标是既可产品级发布，又保持 MVP 简洁

## 当前代码状态

- 已有第一版 `cutrix` 主包骨架，版本改由 Git tag + `setuptools-scm` 自动生成
- Python 分发包名为 `cutrix-video-translate-sdk`，运行时导入包名仍为 `cutrix`
- 已有 `Client`、集中式 `_http.py`、`VideoResource` 和 `pydantic` 响应模型
- 已保留 `cutrix_sdk` 兼容导出层
- 已有 `pytest` 测试骨架，覆盖资源装配、Bearer Token 和视频翻译路径
- 创建任务支持两种来源（二选一必填）：本地文件上传链路（初始化上传、COS 上传、上传完成回调、再创建翻译任务），或公网视频直链 `url`（服务端代下载，跳过整段上传链路，任务初始 `status` 为 `downloading`）；`file_path` 与 `url` 同时传或都不传在发请求前抛 `SDKError`，`url` 协议前缀由 `resources/video.py` 的 `_validate_video_url()` 校验
- 用 `url` 创建任务时，服务端会同步下载并探测外链视频后才返回，慢 CDN 下耗时可能超过 30s 客户端默认超时、以 `httpx.ReadTimeout` 报错（用户实测：某外链创建 ~30s、复现 ~48s）。`VideoResource.translate()` 针对该 create 请求单独传 `timeout=max(_URL_CREATE_MIN_TIMEOUT_SECONDS=300.0, http_client.timeout)`（只抬不降，尊重用户自定义的更大超时），`file_path` 路径不受影响；`_http.py` 为此新增只读 `HTTPClient.timeout` 属性。测试见 `tests/test_video_translate.py` 的 `test_translate_with_url_uses_extended_timeout` 等（通过 `request.extensions["timeout"]` 断言）
- 已支持通过 `client.video.get_task(task_id=...)` 获取单个任务详情
- 已支持 `client.video.get_srt_download_url(task_id=...)` 与 `client.video.get_voice_download_url(task_id=...)`，分别对接 `/get_task_srt_download_url`、`/get_task_voice_download_url`，返回 `TaskDownloadUrlResponse.url`（签名地址 12 小时有效，SDK 只给地址不下字节）
- 已支持 `client.video.get_sentence_list(task_id=...)`，对接 `/get_sentence_list`，返回 `SentenceListResponse`：每句 `start`/`end` 为**毫秒**、`speaker`、`text`、`translated_text`，另带 `time_unit` 与 `sentence_count`
- 已支持 `client.video.translate_to_language(task_id=..., target_lang=..., ...)`（加译），对接 `/translate_video_task/translate_to_language`，把一个 `succeed` 任务克隆到新目标语言（跳过语音识别、复用中间产物、不重新上传视频），返回 `VideoTranslateToLanguageResponse`（`task_id` 为新任务、`source_task_id` 回指源任务）；`task_name`/`add_subtitle`/`subtitle_pos_y`/`remove_cutrix_logo`(反向映射到`is_logo`)/`remove_background_audio` 均为可选覆盖，仅在传入时发送（不传沿用源任务），逻辑在 `_build_clone_form()`；`VideoTaskDetailResponse` 新增 `able_to_clone` 字段供调用前判断能否加译
- 字幕下载沿用服务端非 free 套餐权益：free 套餐返回业务码 `100003`（`detail.reason=srt_requires_paid_plan`），SDK 抛 `APIError`，`code`/`detail` 需从 `raw_response` 读取
- `_unwrap()` 抛出的 `APIError.message` 优先取 `display_message`、缺失时回退 `message`，逻辑集中在 `resources/video.py` 的 `_envelope_error_message()`；未给 `APIError` 增加新属性
- 服务端的 `/get_task_video_download_url` 暂未在 SDK 暴露，译后视频地址仍走 `get_task(...).output_video_path`
- `get_task(...)` 内部带有轻量节流，避免同一客户端实例超高频轮询状态
- 当前保留 `scripts/live_translate_file_check.py`，会在创建任务后自动轮询 `get_task(...)`，直到终态或超时；支持 `--subtitle-region X1 Y1 X2 Y2` 验证字幕区域参数
- `translate()` / `translate_file()` 支持 `subtitle_region_top_left`、`subtitle_region_bottom_right` 指定字幕区域左上角与右下角（源视频像素坐标），内部映射为 `erase_subtitle_type="region"` + `erase_subtitle_region="[x1,y1,x2,y2]"`；校验集中在 `resources/video.py` 的 `_format_subtitle_region()`，在上传前完成
- `translate()` / `translate_file()` 支持 `origin_srt`、`target_srt` 传入本地 `.srt` 字幕文件路径，分别跳过语音识别 / 翻译；由 `resources/video.py` 的 `_read_srt_part()` 在上传前读取（路径不存在抛 `SDKError`），作为 `multipart/form-data` 文件部件随创建请求发送；`_http.py` 的 `request_form()` 新增可选 `files=` 参数承载二进制部件，不传时请求体与旧版本完全一致。`VideoTranslateTaskResponse` 新增 `has_input_srt` / `has_input_target_srt` 字段
- 新增 `README_ZH.md`：`README.md` 的简体中文镜像，章节顺序 / 表格 / 代码块与英文版逐段对应，顶部互设切换语言链接；`AGENTS.md` 文档规范与 ClawHub 技能已要求改 `README.md` 时同步中文版
- 已建立 AI 开发规则、产品设计规范和变更记录机制
- 已建立单文件 changelog 和架构记忆文档
- 规则已明确要求未来公共 API 向 `from cutrix import Client` 和 `client.video.translate(...)` 风格收敛
- 规则已明确要求 HTTP 逻辑集中在 `_http.py`，响应默认使用 `pydantic` 模型
- `UploadVideoSTS` 字段已改为 snake_case（通过 `Field(alias=...)` 兼容 API 响应）
- `VideoTaskDetailResponse` 新增 `task_id` property 与 `VideoTranslateTaskResponse.task_id` 对齐
- `VideoTaskDetailResponse` 现提供 `failed_message` property，并通过 `FAILED_CODE_MESSAGES` 暴露已知任务失败码映射
- `cos-python-sdk-v5` 已改为默认依赖，安装 SDK 时会一并安装
- 包含 `py.typed` 标记文件，支持 PEP 561 下游类型检查
- README 已补充支持的源语言和目标语言列表，并说明可通过 `SOURCE_LANGUAGES` / `TARGET_LANGUAGES` 运行时读取
- 当前文档和 live check 脚本已按真实状态值收敛：成功终态为 `succeed`，失败终态为 `failed`
- 当前打包配置已切换到 `pyproject.toml` + `setuptools` + `setuptools-scm`，支持 `python -m build`
- 已增加 `publish` 依赖组（`build`、`twine`）和 GitHub Actions tag 发布工作流
- 仓库内新增 `clawhub/cutrix-video-translate/`：面向 ClawHub（OpenClaw）市场的技能目录，含 `SKILL.md`、安装说明与国内助手（WorkBuddy 等）通过技能文件夹加载的说明；`SKILL.md` 已与根目录 `README.md` 对齐补充语言码表与 `translate` / `get_task` 等接口说明（技能元数据 `version` 当前为 `1.1.0`）；发布需在 `SKILL.md` frontmatter 填写真实 `author` 后执行 `clawhub publish`

## 推荐下一步开发顺序

1. 根据真实 API 补充 `video` 资源中的更多方法
2. 增加请求模型、更多响应模型和更完整的错误映射
3. 引入 `AsyncClient`
4. 增加 retries、streaming、pagination 等基础能力
5. 评估何时移除 `cutrix_sdk` 兼容层

## 当前 API 行为

```python
from cutrix import Client

client = Client(api_key="...")

result = client.video.translate(
    file_path="./demo.mp4",   # 与 url 二选一：本地文件（SDK 代传）
    # url="https://cdn.example.com/demo.mp4",  # 或公网视频直链（服务端代下载）
    target_lang="zh",           # 必填
    source_lang="auto",         # 可选，默认 "auto"
    task_name="demo",           # 可选
    add_subtitle=True,          # 可选，默认 True
    erase_original_subtitle=False,  # 可选，默认 False
    remove_cutrix_logo=False,   # 可选，默认 False 带水印；与 API is_logo 反向映射（True 去水印）
    subtitle_region_top_left=(130, 925),      # 可选，字幕区域左上角像素坐标
    subtitle_region_bottom_right=(609, 1101), # 可选，字幕区域右下角像素坐标
    origin_srt="./source.srt",    # 可选，本地源语言 .srt，跳过语音识别
    target_srt="./translated.srt",  # 可选，本地目标语言 .srt，跳过翻译
)

print(result.task_id)               # int
print(result.required_minutes)      # int
print(result.video_duration_seconds)  # float
```

端点：`POST https://www.cutrix.cc/v1/translate_video_task/create`（multipart/form-data）

响应信封：`{"code": 0, "message": "success", "detail": {...}}`，由 `VideoResource._unwrap()` 解包。

兼容别名：

```python
result = client.video.translate_file(
    file_path="./demo.mp4",
    target_lang="zh",
    task_name="demo",
)
```

上传流程：`POST /upload_video/init` -> COS 上传 -> `POST /upload_video/complete` -> `POST /translate_video_task/create`

任务查询：

```python
task = client.video.get_task(task_id=1444)
print(task.status)
print(task.output_video_path)
```

端点：`POST https://www.cutrix.cc/v1/get_video_task`（multipart/form-data）

## 最近重要变更

- 2026-12-18：修正 `remove_cutrix_logo` 与 API 字段 `is_logo`（保留水印标志）的反向语义——`is_logo = not remove_cutrix_logo`；`translate()` 默认保持 `False`（带水印），`translate_file()` 别名默认由误写的 `True` 改为 `False`，并修正 `_build_clone_form()`（加译）里未反转的 `is_logo` 映射；新增创建路径反转映射测试、修正加译测试断言，同步更新 docstring 与 README / README_ZH / SKILL / ARCHITECTURE 中“映射到 is_logo”的描述为“反向映射”
- 2026-12-18：`client.video.translate(...)` / `translate_file(...)` 新增 `url` 参数，支持用公网 `http(s)://` 视频直链创建任务（服务端代下载、跳过本地上传、`progress_callback` 不触发）；`file_path` 改为与 `url` 二选一必填，同传/都不传抛 `SDKError`，协议校验在 `_validate_video_url()`；`VideoTranslateTaskResponse` 新增 `status` 字段回显 `downloading`；配套 `tests/test_video_translate.py` 新增 8 组用例与 README / README_ZH / ClawHub 技能 / ARCHITECTURE 文档
- 2026-11-30：新增 `client.video.translate_to_language(...)`（加译），对接服务端 `/translate_video_task/translate_to_language`，将已完成任务克隆到新目标语言（跳过语音识别、不重新上传）；新增 `VideoTranslateToLanguageResponse` 模型与 `VideoTaskDetailResponse.able_to_clone` 字段，配套 `tests/test_video_translate_to_language.py`（9 例）与 README / README_ZH / ClawHub 技能 / ARCHITECTURE 文档
- 2026-11-30：`client.video.translate(...)` / `translate_file(...)` 新增 `origin_srt`、`target_srt` 参数，支持上传本地 `.srt` 字幕以跳过语音识别 / 翻译；`_http.py` 的 `request_form()` 新增 `files=` 支持 multipart 文件部件，`VideoTranslateTaskResponse` 新增 `has_input_srt` / `has_input_target_srt`，配套 `tests/test_video_translate.py` 新增用例与 README / README_ZH / ClawHub 技能文档
- 2026-11-15：`client.video` 新增 `get_srt_download_url()`、`get_voice_download_url()`、`get_sentence_list()` 三个翻译产物接口，配套 `TaskDownloadUrlResponse` / `SentenceListResponse` / `SentenceItem` 模型与 `tests/test_video_task_artifacts.py`；`_unwrap()` 错误文案改为优先 `display_message`
- 2026-11-13：`client.video.translate(...)` / `translate_file(...)` 新增字幕区域两角点参数 `subtitle_region_top_left`、`subtitle_region_bottom_right`，映射到 API 字段 `erase_subtitle_type` / `erase_subtitle_region`，并补齐测试、README、ClawHub 技能文档与 live check 参数
- 2026-03-25：全面 review 修复：UploadVideoSTS snake_case、cos 可选依赖、py.typed、mypy 错误码修复、VideoTaskDetailResponse.task_id alias、删除 setup.py、合并 CHANGELOG 重复条目、README 英文化
- 2026-03-18：初始化 SDK 基础骨架
- 2026-03-18：新增 AI 开发规则、产品级 SDK 设计规范、项目记忆和变更记录模板
- 2026-03-18：根据产品级 SDK 架构 prompt 强化规则，明确 OpenAI 风格 API、HTTP 层边界、Pydantic 模型与 MVP 限制
- 2026-03-18：新增 `docs/CHANGELOG.md` 和 `docs/ARCHITECTURE.md`，强化 AI 可检索的变更与架构记忆
- 2026-03-18：重构为第一版 `cutrix` SDK 骨架，新增主包、HTTP 层、视频资源、Pydantic 模型与兼容导出层
- 2026-03-18：架构和规则 review 修复：User-Agent 动态版本、timeout 修复、自定义 client 不再被 mutate、AGENTS.md 规则矛盾修复、移除死代码
- 2026-03-18：实现真实视频翻译任务 API（`/translate_video_task/create`），新增 `request_form`、`VideoTranslateTaskResponse`、response envelope 解包
- 2026-03-25：实现本地文件上传创建视频翻译任务，新增 `client.video.translate_file(...)`、上传初始化/完成响应模型、COS 上传集成与对应测试
- 2026-03-25：新增 `scripts/live_translate_file_check.py`，用于真实验证本地文件上传创建任务链路
- 2026-03-25：新增 `client.video.get_task(...)`，对接 `/get_video_task` 并返回结构化任务详情模型
- 2026-03-25：为 `client.video.get_task(...)` 增加 SDK 内部轻量限流，避免高频状态查询
- 2026-03-25：为两个 live check 脚本增加创建后自动轮询任务状态的逻辑
- 2026-03-25：适配 `src/` 布局的开发体验，根目录可直接运行 `pytest`，并将 editable install 的构建后端切换为离线可用的 `setuptools`
- 2026-03-25：新增 `languages.py`，暴露 `SOURCE_LANGUAGES`、`TARGET_LANGUAGES` 常量及 `SourceLanguage`、`TargetLanguage` Literal 类型别名
- 2026-04-16：移除 URL 创建任务路径，`client.video.translate(...)` 改为只接受本地文件；`client.video.translate_file(...)` 保留为同语义别名
- 2026-04-16：将未发布版本号重置为 `0.0.1`，清理错误的 `0.1.0` 已发布表述
- 2026-04-16：将 `cos-python-sdk-v5` 从 optional extra 改为默认依赖，安装 `cutrix-video-translate-sdk` 即包含本地上传所需依赖
- 2026-04-16：公开 `remove_cutrix_logo` 参数，SDK 内部继续向 API 传 `is_logo`
- 2026-04-16：README 新增支持的源语言 / 目标语言列表，以及 `SOURCE_LANGUAGES` / `TARGET_LANGUAGES` 使用示例
- 2026-04-16：修正任务状态枚举，确认成功终态为 `succeed`、失败终态为 `failed`，并同步更新 README 与 live check 脚本
- 2026-04-16：新增任务失败码映射 `FAILED_CODE_MESSAGES`，并为 `VideoTaskDetailResponse` 提供 `failed_message` 属性
- 2026-04-17：为 `target_lang` 新增 `id`、`th`、`vi` 三个目标语言
- 2026-04-17：打包配置切换到 `setuptools-scm`，版本不再手写；新增 `publish` 依赖组和基于 tag 的 GitHub Actions 自动发布流程

## 约束与约定

- 任何非琐碎改动都要补测试
- 任何非琐碎改动都要更新 `docs/CHANGELOG.md`，格式为 `## [版本号] [YYYY-MM-DD] - <title>`
- 架构变化时必须更新 `docs/ARCHITECTURE.md`
- 对外 API 设计优先稳定，不轻易重命名
- 不向用户暴露裸 `dict` 响应
- 不在资源层散落 HTTP 和错误处理逻辑
- 不使用 `respx`，所有 HTTP mock 统一用 `httpx.MockTransport`
- 测试中比较 request body 使用 `json.loads`，不比较 raw bytes

## 待办与风险

- 当前只有同步客户端，没有异步客户端（AsyncClient 是未来目标，不是当前要求）
- 当前错误模型仍是 MVP 级别（缺少 APIConnectionError、APITimeoutError 等网络层错误）
- 当前本地文件上传依赖腾讯 COS Python SDK `cos-python-sdk-v5`（已改为默认依赖）
- 发布版本不再手写在 `pyproject.toml`；由 Git tag（如 `v0.0.1`）驱动 `setuptools-scm` 自动生成
- 已新增 `src/cutrix/languages.py`，暴露 `SOURCE_LANGUAGES`（31 个，含 `"auto"`）和 `TARGET_LANGUAGES`（26 个）常量及对应 `Literal` 类型别名
- 虽然本地开发与测试导入路径已适配，但首次安装运行时依然依赖环境内已有基础打包工具 `setuptools`
