# Changelog

所有非琐碎变更都必须在这里追加一条，格式见 `AGENTS.md` Rule 12。

未发布的改动统一写在 `[Unreleased]` 区块；发布时将其内容移入新版本条目，并同步更新 `pyproject.toml`。

---

## [Unreleased]

- （待追加）

---

## [0.0.11] [2026-12-18] - URL 创建任务放宽超时

- `src/cutrix/resources/video.py`：用 `url` 创建翻译任务时，`/translate_video_task/create` 改为单独使用更长的请求超时（`_URL_CREATE_MIN_TIMEOUT_SECONDS = 300.0`，取其与客户端 `timeout` 的较大值，只抬不降）；服务端需同步下载并探测外链视频，慢 CDN 链接此前会卡在 30s 客户端默认超时上、以 `httpx.ReadTimeout` 报错（用户实测某外链耗时 ~30s、复现 ~48s）。`file_path` 上传路径仍沿用客户端默认超时，不受影响
- `src/cutrix/_http.py`：`HTTPClient` 新增只读 `timeout` 属性，供资源层读取客户端超时以计算 `max()`
- `tests/test_video_translate.py`：新增 3 个用例（URL 创建请求超时为 300s、客户端配置更长超时时生效为 600s、`file_path` 路径保持 30s 默认），通过 `request.extensions["timeout"]` 断言
- 兼容性：兼容（仅放宽 URL 创建超时，未改公共签名）

---

## [0.0.10] [2026-12-18] - 支持视频直链创建并修正 logo 语义

- `src/cutrix/resources/video.py`：`translate()` / `translate_file()` 新增 `url` 参数，支持用公网 `http(s)://` 视频直链创建任务（服务端代下载，跳过整段本地上传链路，`progress_callback` 不触发）；`file_path` 由必填改为可选，与 `url` **二选一必填**，同时传或都不传抛 `SDKError`；新增模块级 `_validate_video_url()` 在发请求前校验协议前缀（非 `http(s)://` 立即报错，对应服务端 `100001`），`_build_create_form()` 新增 `url` 形参、将直链写入 API `url` 字段（文件路径时该字段仍为 `""`）
- `src/cutrix/models/video.py`：`VideoTranslateTaskResponse` 新增可选 `status: str | None = None` 字段，回显用 `url` 创建时服务端返回的 `"downloading"`（文件上传路径为 `None`）
- `src/cutrix/resources/video.py`：修正 `remove_cutrix_logo` 与 API 字段 `is_logo`（保留水印标志）的**反向语义**——`is_logo = not remove_cutrix_logo`（`False`→带水印 `is_logo=true`，`True`→去水印 `is_logo=false`）；`_build_create_form()` 统一改为 `str(not remove_cutrix_logo).lower()`，并修复 `_build_clone_form()`（加译）此前未反转、直接透传 `is_logo=remove_cutrix_logo` 的错误；`translate_file()` 别名的 `remove_cutrix_logo` 默认由误写的 `True` 改为与 `translate()` 一致的 `False`
- `tests/test_video_translate.py`：新增 8 组 URL 创建用例（直链透传 `url` 且 `upload_video_id` 为空、跳过上传链路、`url` 不触发 `progress_callback`、`downloading` 状态解析、`url` 仍带 `origin_srt`、`translate_file` 转发 `url`、`file_path`+`url` 同传/都不传报 `SDKError`、非 `http(s)://` 前置报错），并新增 `remove_cutrix_logo`→`is_logo` 反向映射断言
- `tests/test_video_translate_to_language.py`：修正加译 `is_logo` 断言为反向映射语义
- `README.md`、`README_ZH.md`、`clawhub/cutrix-video-translate/SKILL.md`、`docs/ARCHITECTURE.md`、`docs/project-memory.md`：新增 `url` 直链创建说明与示例（`file_path`/`url` 互斥、`downloading` 状态），并将“映射到 `is_logo`”更正为“反向映射”、示例默认改为 `False`
- 兼容性：**需要注意** —— `url`/`status`/`file_path` 向后兼容（未传 `url` 时文件路径请求体与旧版本字节一致）；`is_logo` 反向语义为 bug 修复，`translate()`/`translate_file()` 默认 `remove_cutrix_logo=False`（带水印），此前误依赖旧默认 `True`（实为去水印错误行为）的调用方需注意水印结果变化

---

## [0.0.9] [2026-12-01] - 修复 PyPI 页面上的中文/相对链接

- `README.md`、`README_ZH.md`：顶部的中/英文切换链接以及技能目录链接由相对路径改为绝对 GitHub URL（`https://github.com/wujiedub/cutrix-sdk-python/blob/main/...`），修复在 PyPI 项目页点击后 404 的问题（PyPI 只渲染 `pyproject.toml` 中 `readme` 指定的单一 README，相对链接无法解析）
- `pyproject.toml`：新增 `[project.urls]`（Homepage / Repository / Documentation），使 PyPI 侧栏展示仓库与文档入口
- 兼容性：兼容（仅文档与包元数据，无代码/公共 API 变更）

---

## [0.0.8] [2026-12-01] - 新增端到端快速上手示例

- `README.md`、`README_ZH.md`：在顶部“安装”后新增“Quick start / 快速上手”章节，给出一段带注释、可直接复制的端到端示例（本地文件创建任务 → `get_task()` 轮询 → `get_srt_download_url()` + `output_video_path` 下载字幕与成片 → `translate_to_language()` 加译到另一语言），并注明基于 URL 的创建尚未在 SDK 暴露
- 兼容性：兼容（纯文档新增，无代码变更）

---

## [0.0.7] [2026-11-30] - 支持字幕上传与多语言加译

- `src/cutrix/resources/video.py`：新增 `translate_to_language()`（加译），对接 `POST /translate_video_task/translate_to_language`，把一个 `succeed` 任务克隆到新目标语言（复用已校对文案与 ASR/VSR 中间产物、跳过语音识别、不重新上传视频）；必填 `task_id`、`target_lang`，可选覆盖 `task_name`、`add_subtitle`、`subtitle_pos_y`、`remove_cutrix_logo`（映射到 `is_logo`）、`remove_background_audio`，均由 `_build_clone_form()` 装配，仅在调用方传入时发送（不传则服务端沿用源任务值）
- `src/cutrix/models/video.py`：新增 `VideoTranslateToLanguageResponse`（`task_id` 为新任务、`source_task_id` 回指源任务，另含 `target_lang`/`task_name`/`status`/`async_flow_id`/`used_credits`/`requested_credits`/`discount_rate`）；`VideoTaskDetailResponse` 新增 `able_to_clone: bool | None` 字段
- `src/cutrix/models/__init__.py`、`src/cutrix/__init__.py`、`src/cutrix_sdk/__init__.py`：导出 `VideoTranslateToLanguageResponse`
- `tests/test_video_translate_to_language.py`：新增 9 例，覆盖方法/路径/鉴权头、必填字段透传、未传可选字段不出现在请求体（沿用源任务语义）、显式 `False` 仍序列化为 `false`、`remove_cutrix_logo`→`is_logo` 映射、类型化响应解析、`extra="allow"`、业务码 `100004` 与 HTTP `429` 错误映射
- `README.md`、`README_ZH.md`、`clawhub/cutrix-video-translate/SKILL.md`、`docs/ARCHITECTURE.md`、`docs/project-memory.md`：补充加译接口的参数表、“不传即沿用”语义、`able_to_clone` 可用性判断与失败码说明
- 兼容性：兼容（新增方法与模型，`VideoTaskDetailResponse` 新增可选字段，不影响现有 API）

- `src/cutrix/resources/video.py`：`translate()` / `translate_file()` 新增 `origin_srt`、`target_srt` 参数，接受本地 `.srt` 字幕文件路径（`str | Path`）；`origin_srt` 跳过语音识别、`target_srt` 跳过翻译，均由新增的模块级 `_read_srt_part()` 在上传前读取，路径不存在抛 `SDKError`
- `src/cutrix/_http.py`：`request_form()` 新增可选 `files=` 参数，将 `(filename, content, content_type)` 二进制部件与 `data` 文本部件合并到同一个 multipart 请求体；不传 `files` 时请求体与旧版本字节一致
- `src/cutrix/models/video.py`：`VideoTranslateTaskResponse` 新增 `has_input_srt`、`has_input_target_srt` 两个 `bool` 字段（默认 `False`），回显服务端是否接受对应字幕
- `tests/test_video_translate.py`：新增 7 例，覆盖 `origin_srt` / `target_srt` / 两者同时上传的 multipart 文件部件透传、未传时不出现 srt 字段、缺失文件在上传前抛 `SDKError`、`translate_file` 别名转发、`has_input_srt` 响应解析
- `README.md`、`README_ZH.md`、`clawhub/cutrix-video-translate/SKILL.md`、`docs/ARCHITECTURE.md`、`docs/project-memory.md`：补充自带字幕文件参数说明、跳过阶段语义、上传前校验与服务端 `100001` 错误约定
- 兼容性：兼容（新增可选关键字参数与响应字段；未传 `origin_srt`/`target_srt` 时请求体与旧版本完全一致）

---

## [0.0.6] [2025-11-15] - 发布 v0.0.6

- `README.md`、`README_ZH.md`、`clawhub/cutrix-video-translate/SKILL.md`：删除 `Client(...)` 示例中虚构的 `headers={"X-Custom-Header": "value"}` 一行（`headers` 参数本身保留，仍见 `docs/ARCHITECTURE.md` 与客户端签名）
- `README.md`、`README_ZH.md`、`docs/ARCHITECTURE.md`：技能目录路径由已改名的 `clawhub/cutrix-python-sdk/` 更正为 `clawhub/cutrix-video-translate/`
- 新增 `README_ZH.md`：`README.md` 的简体中文镜像，章节 / 表格 / 代码块与英文版逐段对应，两份文档顶部互设切换链接；`AGENTS.md` 文档规范与 `clawhub` 技能权威文档列表已登记该镜像，改 `README.md` 时须同步中文版
- `README.md`：示例中的 `api_key` 不再写成 `sk-...`，统一为 `api_key="..."`（shell 示例用 `CUTRIX_API_KEY=<your-api-key>`），并在 `Authentication` 说明 Key 是原样透传的不透明字符串、无固定格式、不加 `Bearer` 前缀；`AGENTS.md`、`docs/project-memory.md`、`docs/sdk-product-spec.md` 的占位符同步
- `src/cutrix/resources/video.py`：`translate()` / `translate_file()` 新增 `subtitle_region_top_left`、`subtitle_region_bottom_right` 像素角点参数，由 `_format_subtitle_region()` 校验并序列化为 API 字段 `erase_subtitle_type="region"` 与 `erase_subtitle_region="[x1,y1,x2,y2]"`
- `tests/test_video_translate.py`：新增字幕区域字段透传、小数坐标格式化、`translate_file` 别名转发，以及角点缺失/为负/非数字/方向反转的 `SDKError` 校验测试
- `scripts/live_translate_file_check.py`：新增 `--subtitle-region X1 Y1 X2 Y2`，用于真实环境验证字幕区域参数
- `README.md`、`clawhub/cutrix-video-translate/SKILL.md`、`docs/ARCHITECTURE.md`、`docs/project-memory.md`：补充字幕区域参数说明、约束规则与示例
- `README.md`：`Subtitle region` 章节扩写为参数表 + 坐标系说明（原点为画面左上角、`y` 向下增大、单位为源视频真实分辨率像素）+ `ffprobe`/比例换算取数方式 + 横竖屏示例 + 校验规则表 + live check 用法
- `clawhub/cutrix-video-translate/SKILL.md`：字幕区域段落补写坐标原点与像素单位约定
- `clawhub/cutrix-python-sdk/README.md`：按 OpenClaw 官方文档更新 ClawHub 发布步骤（`npm i -g clawhub`、`clawhub skill publish` 参数、登录与发布后说明）
- `clawhub/cutrix-python-sdk/SKILL.md`：技能版本升至 `1.1.0`，补充与根目录 `README.md` 对齐的源/目标语言码表、`translate`/`translate_file` 全参数示例、`get_task` 轮询与返回字段表、`failed_code` 与异常对照、可选 `Client` 高级配置说明
- `clawhub/cutrix-python-sdk/SKILL.md`：技能正文与 `description` frontmatter 改为中英双语对照（English / 中文），便于 Claw Hub 与国内助手场景检索
- `clawhub/cutrix-python-sdk/`、`README.md`、`docs/ARCHITECTURE.md`、`docs/project-memory.md`：新增 ClawHub（OpenClaw）兼容技能包（`SKILL.md`、`requirements.txt`、`.env.example`、`scripts/check_install.py`）及发布说明；补充 WorkBuddy 等国内「小龙虾」类助手通过技能目录加载的兼容说明
- `src/cutrix/resources/video.py`、`src/cutrix/models/video.py`：新增 `get_srt_download_url()` / `get_voice_download_url()`（对接 `/get_task_srt_download_url`、`/get_task_voice_download_url`，返回 12 小时有效的签名地址 `TaskDownloadUrlResponse.url`）与 `get_sentence_list()`（对接 `/get_sentence_list`，返回 `SentenceListResponse`，`start`/`end` 为毫秒）
- `src/cutrix/resources/video.py`：`_unwrap()` 的非 0 业务码文案改由 `_envelope_error_message()` 生成，优先 `display_message`、回退 `message`；业务 `code` 与 `detail` 仍通过 `APIError.raw_response` 读取，未新增异常属性
- `src/cutrix/models/__init__.py`、`src/cutrix/__init__.py`、`src/cutrix_sdk/__init__.py`：导出 `TaskDownloadUrlResponse`、`SentenceListResponse`、`SentenceItem`
- `tests/test_video_task_artifacts.py`：新增 14 例，覆盖三个接口的方法/路径/multipart `task_id`、类型化解析与时间轴顺序、空值默认、`extra="allow"`、`100003`/`400001`/空 `display_message`/无 `detail` 的错误文案与 `raw_response` 透传、下载接口不继承 `get_task` 节流
- `scripts/live_translate_file_check.py`：任务成功后调用 `_collect_artifacts()` 读取字幕/语音签名地址与逐句摘要，输出在最终 JSON 的 `artifacts` 字段；单个产物不可用（如 free 套餐拒绝字幕）只记 `{"error": ...}`，不中断冒烟检查
- `README.md`、`docs/ARCHITECTURE.md`、`docs/project-memory.md`、`clawhub/cutrix-video-translate/SKILL.md`：补充字幕/语音签名地址与逐句对照表用法、12 小时有效期、free 套餐字幕权益（`100003` + `srt_requires_paid_plan`）与错误码说明
- 兼容性：兼容（新增可选关键字参数、新增方法与模型；未传新参数时请求体与旧版本完全一致）

## [0.0.2] [2026-04-17] - 发布 v0.0.2

- `pyproject.toml`、`DEVELOPMENT.md`、`.github/workflows/publish.yml`、`docs/project-memory.md`：切换到 `setuptools-scm` 基于 Git tag 自动管理版本，新增 `publish` 依赖组、`python -m build` / `twine` 发布流程和 GitHub Actions 自动发布配置
- `src/cutrix/languages.py`、`tests/test_languages.py`、`README.md`、`docs/project-memory.md`：为 `target_lang` 新增 `id`、`th`、`vi` 三个目标语言，并同步更新公开语言列表与数量说明
- `src/cutrix/models/video.py`、`src/cutrix/__init__.py`、`src/cutrix/models/__init__.py`、`src/cutrix_sdk/__init__.py`、`tests/test_video_translate.py`、`README.md`、`docs/project-memory.md`：新增 `FAILED_CODE_MESSAGES` 失败码映射，并为 `VideoTaskDetailResponse` 提供 `failed_message` 属性
- `README.md`、`scripts/live_translate_file_check.py`：修正任务状态判断，成功终态改为 `succeed`，失败终态收敛为 `failed`，删除不存在的 `error` / `cancelled` / `canceled` / `completed` / `success` / `finished` 状态说明
- `README.md`：新增支持的源语言和目标语言列表，并补充 `SOURCE_LANGUAGES` / `TARGET_LANGUAGES` 运行时常量示例
- `src/cutrix/resources/video.py`、`tests/test_video_translate.py`、`README.md`、`docs/project-memory.md`、`docs/ARCHITECTURE.md`：公开 `remove_cutrix_logo` 参数，并在请求层继续映射到 API 字段 `is_logo`
- `src/cutrix/resources/video.py`：移除 URL 创建任务逻辑，`client.video.translate(...)` 改为只接受本地文件上传；`translate_file(...)` 保留为同语义别名
- `pyproject.toml`、`README.md`、`docs/project-memory.md`、`src/cutrix/resources/video.py`：将 `cos-python-sdk-v5` 从 `[upload]` extra 调整为默认依赖，安装主包即可使用本地上传
- `tests/test_video_translate.py`、`tests/test_client.py`：重写创建任务测试为本地文件上传路径，并覆盖 `translate_file(...)` 别名行为
- `README.md`、`DEVELOPMENT.md`、`docs/ARCHITECTURE.md`、`docs/project-memory.md`、`docs/sdk-product-spec.md`、`AGENTS.md`：删除 URL 创建示例，统一为本地文件创建说明
- `pyproject.toml`、`src/cutrix/_http.py`：将未发布版本号调整为 `0.0.1`，并把分发包名统一为 `cutrix-video-translate-sdk`
- 兼容性：需要注意（未发布阶段调整创建任务入口，不再支持 URL 创建）
- `README.md`：在"Poll task status"章节补充任务状态说明表（pending / started / succeed / failed），并更新轮询示例使用具名常量集合；修正 `get_task()` 字段表中 `output_video_path` 和时间字段的描述
- `scripts/live_translate_file_check.py`：所有 `print()` 调用加 `flush=True`，解决 stdout 非 TTY 时输出被缓冲的问题；轮询结束后正确区分成功/失败，`ok` 字段和 exit code 随终态变化
- `src/cutrix/languages.py`：新增 `SOURCE_LANGUAGES`（31 个语言码，含 `"auto"`）和 `TARGET_LANGUAGES`（26 个语言码）两个 `FrozenSet[str]` 常量，以及对应的 `SourceLanguage` / `TargetLanguage` `Literal` 类型别名，供 IDE 自动补全使用
- `src/cutrix/__init__.py`：将 `SOURCE_LANGUAGES`、`TARGET_LANGUAGES`、`SourceLanguage`、`TargetLanguage` 加入公共导出
- `src/cutrix/resources/video.py`：更新 `translate()`、`translate_file()` 文档字符串，引用新语言常量
- `tests/test_languages.py`：新增 16 条测试，覆盖 frozenset 成员校验、Literal 与 frozenset 一致性、公共导出正确性
- 兼容性：兼容（纯新增，不影响现有 API）
