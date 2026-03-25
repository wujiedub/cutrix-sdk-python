# Development Guide

本文件面向 SDK 开发者和贡献者。

## 环境搭建

```bash
source ~/miniconda3/etc/profile.d/conda.sh
conda activate cutrix-sdk
python -m pip install --no-build-isolation -e ".[dev,upload]"
```

仓库使用 `src/` 布局。`--no-build-isolation` 在离线或受限环境中可避免 pip 联网拉取构建依赖。

## 运行测试

```bash
pytest
```

或使用 conda 环境：

```bash
conda run -n cutrix-sdk pytest
```

## 类型检查

```bash
python -m mypy src/
```

## Linter

```bash
python -m ruff check src/ tests/
```

## Live API Check

在有真实 API Key 的情况下，可以用以下脚本端到端验证 SDK 行为。

URL 翻译：

```bash
python scripts/live_translate_check.py \
  --api-key 'your-api-key' \
  --url 'https://www.youtube.com/shorts/b0xFhKZtTnI' \
  --wait-timeout 600 \
  --poll-interval 5
```

本地文件翻译：

```bash
python scripts/live_translate_file_check.py \
  --api-key 'your-api-key' \
  --file-path './scripts/test.mp4' \
  --wait-timeout 600 \
  --poll-interval 5
```

也可以通过环境变量传入参数：

```bash
export CUTRIX_API_KEY='your-api-key'
export CUTRIX_BASE_URL='https://www.cutrix.cc/v1'
```

脚本会先创建任务，再自动轮询 `client.video.get_task(...)`，直到任务进入终态或超时。

## AI 协作规范

后续 AI 开发默认遵循以下文档：

1. `AGENTS.md`：AI 开发工作规则和交付清单
2. `docs/ARCHITECTURE.md`：模块职责、数据流和关键架构边界
3. `docs/CHANGELOG.md`：单文件总变更日志
4. `docs/sdk-product-spec.md`：对标 OpenAI 风格的产品级 SDK 设计规范
5. `docs/project-memory.md`：项目长期记忆索引，帮助 AI 快速理解当前状态
