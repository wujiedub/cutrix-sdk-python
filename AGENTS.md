# AI Development Rules

本项目长期以 AI 为主进行开发。后续任何 AI 或自动化代理在开始改动前，都必须先阅读本文件、`docs/project-memory.md` 和 `docs/ARCHITECTURE.md`。

## 1. 开发目标

本 SDK 目标是做成对标 OpenAI 官方 SDK 风格的产品级 Python SDK：

- 面向全球开发者，服务 AI 视频平台场景，例如翻译、配音、字幕生成
- 当前阶段提供同步 `Client`；`AsyncClient` 是未来扩展目标，当前结构必须兼容但不要求实现
- 提供稳定、清晰、低惊讶的公共 API
- 强类型、良好的错误模型、可测试、可维护
- 文档、示例、测试、变更记录必须与代码一起演进
- 同时保持 MVP 简洁，避免过度设计和过早抽象

SDK 的首要产品体验目标：

- Pythonic，符合 Python 开发者直觉
- 1 到 2 行完成主要任务
- 整体调用体验接近 OpenAI 风格 SDK
- 内部结构可扩展，但不为了未来假设引入复杂框架

## 2. 每次改动的强制交付项

任何功能、修复、重构完成后，必须同时检查并补齐以下内容：

- 代码实现
- `pytest` 测试
- 必要的类型标注
- 用户文档或示例
- `docs/CHANGELOG.md`（追加一条，格式见 Rule 12）
- `docs/ARCHITECTURE.md`（若模块职责、数据流或结构边界发生变化）
- `docs/project-memory.md`（更新当前状态和待办）

如果某项暂时无法补齐，必须在最终说明中明确写出原因、影响范围和后续建议。

## 3. 测试规则

- 新增公开 API：必须新增对应的单元测试。
- 修复 bug：必须先补一个能复现问题的测试，再修复。
- 涉及 HTTP 行为：使用 `httpx.MockTransport` 测试，不依赖真实网络。
- 涉及错误映射、重试、分页、流式输出：必须覆盖成功路径和失败路径。
- 不允许只改实现不补测试，除非本次任务明确是纯文档改动。

推荐最低测试维度：

- 参数透传是否正确
- 返回值解析是否正确
- 异常映射是否正确
- 向后兼容行为是否保持
- 若同步/异步双实现均存在，需覆盖一致性测试

## 4. 代码规范

- Python 版本基线：`>=3.9`
- 包结构使用 `src/` 布局
- 所有公开接口必须有类型标注
- 优先小函数、小模块，避免单文件膨胀
- 公共 API 设计优先稳定，内部实现可演进
- 默认不暴露原始 `dict` 拼接逻辑给用户，优先封装请求模型或资源方法
- 错误必须收敛到 SDK 自己的异常体系
- 不在业务代码里散落硬编码 header、base url、重试策略
- 不使用元类、插件系统、依赖注入框架等超出 MVP 需要的复杂机制
- 命名应专业、清晰、稳定，避免为“通用性”制造多余抽象

## 5. SDK 结构硬约束

如无充分理由，不要偏离以下目标结构：

```text
cutrix/
  __init__.py
  client.py
  _http.py
  exceptions.py
  resources/
    __init__.py
    video.py
  models/
    __init__.py
    video.py
```

当前仓库仍可保留过渡结构，但后续演进应向以上公共结构靠拢。

结构约束如下：

- `client.py` 负责组装资源入口，不承载底层 HTTP 细节
- `_http.py` 集中处理所有 HTTP 请求、认证、解析和错误抛出
- `exceptions.py` 只定义 SDK 异常体系
- `resources/` 一类能力一个资源文件
- `models/` 放用户可感知的请求或响应模型
- 不允许在资源层重复实现 HTTP、认证或错误映射逻辑

## 6. API 设计规范

- 用户入口统一放在客户端对象上，不直接让用户拼接底层 transport
- 资源按领域拆分，例如 `video`、`files`、`models`
- 同步和异步 API 命名、参数、返回结构保持一致
- 参数命名尽量贴近 HTTP API，但要兼顾 Python 可读性
- 公共方法签名一旦发布，修改前必须评估兼容性
- 破坏性变更必须记录在变更文档中

公共 API 风格以如下体验为目标：

```python
from cutrix import Client

client = Client(api_key="...")

result = client.video.translate(
    file_path="./demo.mp4",
    target_language="zh",
)

print(result.text)
```

设计要求：

- 默认用户入口为 `from cutrix import Client`
- 认证默认只需 `Client(api_key="...")`
- 主路径优先采用 `client.video.translate(...)`
- 结构上要兼容未来扩展为 `client.video.translations.create(...)`
- 不要一开始就实现过深的资源嵌套，先保证主路径简单稳定

## 7. HTTP 与认证规则

- HTTP 底层统一使用 `httpx`
- 所有 HTTP 逻辑必须收敛在 `_http.py`
- `_http.py` 至少统一处理：
  - `base_url`
  - `timeout`
  - 默认 headers
  - `Authorization: <api_key>`
  - JSON 响应解析
  - 结构化错误抛出
- 资源层不得直接操作裸 `httpx` 响应对象
- 不允许在多个文件重复拼装认证头和 URL

## 8. 模型与返回值规则

- 对用户暴露的响应必须是类型化对象，不返回裸 `dict`
- 响应模型默认优先使用 `pydantic`
- 典型模型应放在 `models/` 中，例如 `models/video.py`
- 资源方法返回模型实例，例如 `VideoTranslateResponse`
- 内部过渡层若使用 `dict`，必须在资源边界前转成模型

## 9. 错误系统规则

- 异常必须从 HTTP 层统一抛出，不能散落在资源层
- MVP 至少包含以下异常：
  - `SDKError`
  - `APIError`
  - `AuthenticationError`
  - `RateLimitError`
- `APIError` 至少应包含：
  - `status_code`
  - `message`
  - `raw_response`
- `401` 必须映射为 `AuthenticationError`
- `429` 必须映射为 `RateLimitError`

## 10. 扩展性规则

代码结构必须为以下能力预留演进空间，但当前阶段不要求全部实现：

- `AsyncClient`
- streaming responses
- retries / backoff
- pagination

规则是：

- 可以预留结构，但不要为了“未来可能支持”引入复杂抽象
- 若当前未实现某能力，代码设计也不能把后续实现路径堵死
- 优先选择简单、可读、可演进的方案

## 11. 文档规范

- 新增公开能力时，至少补一段最小示例
- 重要资源至少补一段接近真实业务的示例
- README 只放高频入口；深入设计放到 `docs/`
- `README_ZH.md` 是 `README.md` 的简体中文镜像，章节顺序、表格与代码块必须逐段对应；改 `README.md` 的 API、参数、错误或安装说明时，同批修改中文版
- 如果引入重要约束或架构决策，必须记录到变更文档
- 面向 AI 的文档表达优先使用简单、明确、可检索的语言
- 避免使用“优化了”“增强了”这类模糊表述，优先写清楚具体模块、函数和行为

## 12. 变更记录规则

所有非琐碎变更都必须追加一条到 `docs/CHANGELOG.md`。

格式：

日常开发时，新条目一律追加到文件顶部的 `[Unreleased]` 区块，**不要新建版本号条目、不要修改 `pyproject.toml`**：

```
## [Unreleased]

- <模块/文件>：<具体做了什么，一句话>
- 兼容性：兼容 / 需要注意 / 破坏性
```

**只有在真正准备发布时**，才将 `[Unreleased]` 内容移入带版本号的新条目，并同步更新 `pyproject.toml`：

```
## [版本号] [YYYY-MM-DD] - <10 字以内标题>

- <模块/文件>：<具体做了什么，一句话>
- <模块/文件>：<具体做了什么，一句话>
- 兼容性：兼容 / 需要注意 / 破坏性
```

版本 bump 规则（仅发版时适用）：

- **patch**：bug 修复、文档更新、不影响公共 API 的内部重构
- **minor**：新增公共 API 或能力（向后兼容）
- **major**：破坏性变更（删除/重命名公共 API、修改方法签名）

发版时同步更新 `pyproject.toml` 中的 `version` 字段（`_http.py` 的 User-Agent 已改为动态读取，无需手动改）。

不记录纯格式化、纯注释或无行为变化的小修改。

## 13. 架构记忆规则

必须维护 `docs/ARCHITECTURE.md`，用于描述：

- SDK 总体结构
- 每个核心模块的职责
- 关键设计决策
- 数据流，例如 `Client -> Resource -> HTTP`

更新时要求：

- 使用 AI 易读的显式语言
- 明确写出模块名、类名、函数名
- 当架构变化时必须同步更新，不能滞后

## 14. 代码与文档链接规则

在关键实现处可以加入简短注释指向文档，例如：

```python
# See: docs/ARCHITECTURE.md#http-layer
```

适用场景：

- HTTP 层边界
- 复杂资源装配
- 错误映射
- 后续容易被 AI 误改的关键结构

要求：

- 只在关键处添加，避免噪音
- 注释必须指向真实存在的文档段落
- 当文档标题变化时同步修正引用

## 15. 测试可追溯性规则

- 测试文件名应尽量反映对应功能，例如 `test_video_translate.py`
- 测试内容应能对应到 changelog 中描述的行为变化
- 新增核心行为时，测试名称应体现具体方法或场景

## 16. 修改原则

- 不做无记录的大改
- 不做未写入 `docs/CHANGELOG.md` 的功能改动
- 不做无测试的公开 API 变更
- 不在同一次提交里混入无关重构
- 不随意重命名公共模块或符号
- 不破坏同步/异步接口的一致性
- 不为了抽象而抽象
- 不输出伪代码、占位实现或“以后再补”的关键逻辑
- 不做 silent refactor
- 不引入没有说明的 magic behavior
- 结果应达到“今天可发布到 PyPI”的专业度标准

## 17. 完成定义

一次任务只有同时满足以下条件，才算真正完成：

- 功能代码已落地
- 测试已补齐并通过，或者明确说明未通过原因
- 文档已更新
- `docs/CHANGELOG.md` 已追加一条
- `docs/ARCHITECTURE.md` 已在需要时更新
- `docs/project-memory.md` 已更新
