# Changelog

所有非琐碎变更都必须在这里追加一条，格式见 `AGENTS.md` Rule 12。

未发布的改动统一写在 `[Unreleased]` 区块；发布时将其内容移入新版本条目，并同步更新 `pyproject.toml`。

---

## [Unreleased]

- `README.md`：在"Poll task status"章节补充任务状态说明表（pending / started / completed / failed 等），并更新轮询示例使用具名常量集合；修正 `get_task()` 字段表中 `output_video_path` 和时间字段的描述
- `scripts/live_translate_file_check.py`、`scripts/live_translate_check.py`：所有 `print()` 调用加 `flush=True`，解决 stdout 非 TTY 时输出被缓冲的问题；轮询结束后正确区分成功/失败，`ok` 字段和 exit code 随终态变化
- `src/cutrix/languages.py`：新增 `SOURCE_LANGUAGES`（31 个语言码，含 `"auto"`）和 `TARGET_LANGUAGES`（23 个语言码）两个 `FrozenSet[str]` 常量，以及对应的 `SourceLanguage` / `TargetLanguage` `Literal` 类型别名，供 IDE 自动补全使用
- `src/cutrix/__init__.py`：将 `SOURCE_LANGUAGES`、`TARGET_LANGUAGES`、`SourceLanguage`、`TargetLanguage` 加入公共导出
- `src/cutrix/resources/video.py`：更新 `translate()`、`translate_file()` 文档字符串，引用新语言常量
- `tests/test_languages.py`：新增 16 条测试，覆盖 frozenset 成员校验、Literal 与 frozenset 一致性、公共导出正确性
- 兼容性：兼容（纯新增，不影响现有 API）

---

## [0.1.0] [2026-03-25] - 首版发布

- `src/cutrix/client.py`、`src/cutrix/_http.py`：完成同步 `Client`、统一 HTTP、认证、错误映射和 `multipart/form-data` 请求支持
- `src/cutrix/resources/video.py`：提供 `translate(...)`、`translate_file(...)`、`get_task(...)` 三条核心能力；本地文件链路包含上传初始化、COS 上传、上传完成回调与任务创建
- `src/cutrix/models/video.py`：提供 `VideoTranslateTaskResponse`、`VideoTaskDetailResponse`、上传初始化/完成/STS 响应模型；`UploadVideoSTS` 字段使用 snake_case + `Field(alias=...)` 对齐 API 响应；`VideoTaskDetailResponse` 提供 `task_id` property 与 `VideoTranslateTaskResponse.task_id` 一致
- `src/cutrix/__init__.py`、`src/cutrix_sdk/`：整理公共导出与兼容层转发
- `src/cutrix/py.typed`：声明 PEP 561 类型信息支持
- `pyproject.toml`：`cos-python-sdk-v5` 为 optional extra `[upload]`，基础安装只依赖 `httpx` 和 `pydantic`；配置 `py.typed` 打包与 `mypy.overrides`
- `scripts/live_translate_check.py`、`scripts/live_translate_file_check.py`：提供 URL / 本地文件两条 live check 脚本，并在创建后自动轮询 `get_task(...)`
- `tests/test_client.py`、`tests/test_video_translate.py`：覆盖客户端装配、创建任务、本地上传、查询任务、查询节流和错误映射
- `README.md`、`docs/ARCHITECTURE.md`、`docs/project-memory.md`：同步补齐使用示例、架构边界和项目记忆
- 兼容性：兼容（首版发布）
