# Changelog

所有非琐碎变更都必须在这里追加一条，格式见 `AGENTS.md` Rule 12。

未发布的改动统一写在 `[Unreleased]` 区块；发布时将其内容移入新版本条目，并同步更新 `pyproject.toml`。

---

## [Unreleased]

- `clawhub/cutrix-python-sdk/README.md`：按 OpenClaw 官方文档更新 ClawHub 发布步骤（`npm i -g clawhub`、`clawhub skill publish` 参数、登录与发布后说明）
- `clawhub/cutrix-python-sdk/SKILL.md`：技能版本升至 `1.1.0`，补充与根目录 `README.md` 对齐的源/目标语言码表、`translate`/`translate_file` 全参数示例、`get_task` 轮询与返回字段表、`failed_code` 与异常对照、可选 `Client` 高级配置说明
- `clawhub/cutrix-python-sdk/SKILL.md`：技能正文与 `description` frontmatter 改为中英双语对照（English / 中文），便于 Claw Hub 与国内助手场景检索
- `clawhub/cutrix-python-sdk/`、`README.md`、`docs/ARCHITECTURE.md`、`docs/project-memory.md`：新增 ClawHub（OpenClaw）兼容技能包（`SKILL.md`、`requirements.txt`、`.env.example`、`scripts/check_install.py`）及发布说明；补充 WorkBuddy 等国内「小龙虾」类助手通过技能目录加载的兼容说明
- 兼容性：兼容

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
