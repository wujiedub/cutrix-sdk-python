# Product SDK Spec

本文档定义 Cutrix Python SDK 的产品级设计目标，整体风格对标 OpenAI、Stripe、AWS 等现代 SDK 的专业水准，但公共 API 风格优先贴近 OpenAI 官方 SDK。

## 1. 设计原则

- 易上手：默认路径应尽量短，能让用户快速完成第一次调用
- 一致性：同步与异步、不同资源模块之间的调用体验一致
- 可扩展：便于后续加入流式输出、分页、重试、中间件、上传下载
- 可维护：模块职责清晰，方便 AI 和人工长期协作
- 可诊断：错误信息、请求上下文和类型定义足够清楚
- 避免过度设计：这是产品级 MVP，不是企业级 v3 基础设施

额外强调：

- API 必须 Pythonic
- 主要任务应能在 1 到 2 行完成
- 既要为未来扩展留接口，也要避免现在引入沉重抽象
- 设计结果应具备“今天可以发布到 PyPI”的完成度

## 2. 目标目录结构

```text
src/cutrix/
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

这是 MVP 阶段的首选结构，不应无故偏离。

后续扩展时，可在不破坏公共 API 的前提下演进为：

```text
src/cutrix/
  __init__.py
  _base_client.py
  _sync_client.py
  _async_client.py
  _http.py
  exceptions.py
  _types.py
  _streaming.py
  _pagination.py
  resources/
    __init__.py
    files.py
    models.py
    video.py
  types/
    __init__.py
    files.py
    shared.py
    video.py
```

说明：

- MVP 优先 `client.py + _http.py + resources/ + models/`
- 下划线模块用于内部实现，公开导出通过 `__init__.py` 控制
- `resources/` 放资源入口
- `models/` 或 `types/` 放用户可见的请求和响应类型
- 除非遇到明确复杂度阈值，否则不要过早拆出过多内部模块

## 3. 客户端规范

最低应支持：

- `Client`

结构上必须兼容未来支持：

- `AsyncClient`

客户端能力建议包含：

- `base_url`
- `api_key`
- `timeout`
- 自定义 headers

后续扩展建议预留：

- `max_retries`
- 自定义 `httpx.Client` 或 transport 扩展点

客户端对象应负责：

- 接受配置参数（`api_key`、`base_url`、`timeout`、`headers`）
- 构建并持有 HTTP helper（`_http.py`）
- 挂载资源对象（如 `self.video`）

认证、请求构建、响应解析和错误映射由 HTTP layer（`_http.py`）负责，不在 `client.py` 中直接实现。

未来可以逐步吸纳：

- 重试策略
- 流式会话管理
- 分页迭代封装

资源对象应负责：

- 组织领域 API
- 参数校验
- 返回类型封装

推荐主路径：

```python
from cutrix import Client

client = Client(api_key="sk-xxx")

result = client.video.translate(
    video_url="https://example.com/video.mp4",
    target_language="zh",
)
```

未来兼容扩展路径：

```python
client.video.translations.create(...)
```

MVP 阶段不要为了这一路径提前实现深层资源树，但命名和结构不能阻塞后续演进。

## 4. HTTP 层规范

HTTP 层必须集中在 `_http.py`，统一处理：

- `base_url`
- `timeout`
- 默认 headers
- `Authorization: <api_key>`
- JSON 解析
- 结构化错误抛出

硬约束：

- 所有 `httpx` 细节都应收敛到 `_http.py`
- 资源层只描述业务动作，不碰底层认证或错误处理
- 不向用户泄漏裸 `httpx.Response`

## 5. 错误模型

MVP 至少包括：

- `SDKError`
- `APIError`
- `AuthenticationError`
- `RateLimitError`

后续可扩展：

- `APIConnectionError`
- `APITimeoutError`
- `PermissionDeniedError`
- `BadRequestError`
- `NotFoundError`
- `ConflictError`
- `InternalServerError`

要求：

- HTTP 状态码与异常类型有稳定映射
- `APIError` 至少保留 `status_code`、`message`、`raw_response`
- 网络错误和服务端错误要明确区分
- `401` 映射为 `AuthenticationError`
- `429` 映射为 `RateLimitError`

## 6. 类型设计

- 所有公开方法都应有完整类型标注
- 请求参数优先明确字段，而不是大而全的 `dict[str, Any]`
- 响应对象默认优先使用 `pydantic` 模型
- 内部允许保留少量 `Mapping[str, Any]` 作为过渡层，但不要直接暴露给高层 API

典型示例：

```python
from pydantic import BaseModel


class VideoTranslateResponse(BaseModel):
    text: str
    language: str
```

规则：

- 不向用户返回原始 `dict`
- 资源层负责把 HTTP 返回数据转成模型实例
- 模型字段命名优先保持 API 语义清晰和 Python 可读性平衡

## 7. 测试设计

**MVP 阶段**：测试文件平铺在 `tests/` 下，文件名反映被测功能，例如 `test_video_translate.py`。

当满足以下任一条件时，迁移为分层结构：
- 测试文件超过 10 个
- 出现需要真实网络 / 外部服务的集成测试
- 需要固定公共 API 行为的契约测试

分层结构目标：

- `tests/unit/`：资源方法、参数处理、异常映射
- `tests/integration/`：对接 mock transport 的多模块联调
- `tests/contracts/`：可选，用于固定公共 API 行为

重点覆盖：

- 请求 method/path/body/query 是否正确（用 `json.loads` 比较，不用 raw bytes）
- 认证 header 是否正确
- JSON 和非 JSON 响应处理
- 各类错误映射
- 重试次数和边界条件（待实现后补充）
- 流式返回和分页行为（待实现后补充）

MVP 阶段至少要求：

- 每个公开资源方法都有单元测试
- 每次 bug 修复都有复现测试
- HTTP 层错误映射有独立测试
- 模型解析有覆盖测试

## 8. 文档与示例

每个公开资源至少应配：

- 一个最小调用示例
- 一个异常处理示例
- 必要时补异步示例

README 解决“如何开始”，`docs/` 解决“为什么这样设计”和“如何扩展”。

## 9. 扩展性边界

结构必须为以下能力保留空间，但当前不要求全部完整实现：

- async client
- streaming responses
- retries / backoff
- pagination

禁止事项：

- 不为这些未来能力预先引入复杂框架
- 不使用元类
- 不使用插件系统
- 不引入依赖注入框架

## 10. 版本与兼容性

- 遵循语义化版本
- 公共 API 变更默认视为兼容性敏感
- 删除或重命名公开符号前，优先考虑弃用周期
- 所有破坏性变更都必须写入变更记录
