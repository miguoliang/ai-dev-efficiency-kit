# AI Dev Efficiency Kit

[![CI](https://github.com/miguoliang/ai-dev-efficiency-kit/actions/workflows/ci.yml/badge.svg)](https://github.com/miguoliang/ai-dev-efficiency-kit/actions/workflows/ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

面向企业 **AI-Native 工程效能与工作流自动化** 的 Python 3.11+ 参考工具包。默认 **离线 mock 模式**，不需要任何 API Key 即可端到端运行；同时提供 OpenAI 兼容 / LiteLLM / Anthropic、Langfuse、OpenTelemetry 的干净适配器。

仓库：[`miguoliang/ai-dev-efficiency-kit`](https://github.com/miguoliang/ai-dev-efficiency-kit)

<p align="center">
  <img src="docs/assets/demo-terminal.png" alt="Offline mock demo: AI PR review, sample ROI summary, and 24 pytest tests passing" width="820" />
</p>

## 架构

```mermaid
flowchart TB
  subgraph surfaces [接入面]
    CLI[CLI / scripts/run_demo.py]
    API[FastAPI /v1]
    MCP[MCP JSON-RPC]
    GHA[GitHub Actions 质量门禁]
  end

  subgraph engines [五大支柱]
    REV[代码审查 review]
    KB[增量知识库 kb]
    WF[声明式工作流 workflow]
    OPS[AIOps 分流 aiops]
    TEL[ROI 遥测 telemetry]
  end

  subgraph adapters [可替换后端]
    MOCK[Mock LLM 默认]
    OA[OpenAI 兼容]
    LT[LiteLLM]
    AN[Anthropic]
    OTEL[OTLP / Console]
    LF[Langfuse 可选]
    SQL[(SQLite KB)]
  end

  CLI --> REV & KB & WF & OPS & TEL
  API --> REV & KB & WF & OPS & TEL
  MCP --> REV & KB & OPS & TEL
  GHA --> REV
  REV --> MOCK & OA & LT & AN
  WF --> MOCK
  KB --> SQL
  TEL --> OTEL & LF
```

## 五大支柱

| 支柱 | 位置 | 能力 |
|---|---|---|
| 1. AI-Native 资产 + MCP | `templates/` · `src/efficiency_kit/mcp/` | Cursor / Claude Code 规则、Skills、提示词；JSON-RPC（`initialize` / `tools/list` / `tools/call`）；RBAC 与审计日志 |
| 2. AI 代码审查门禁 | `src/efficiency_kit/review/` | 解析 unified diff；静态规则 + 可插拔 LLM；JSON/Markdown；CI 退出码 |
| 3. 工程知识库 RAG | `src/efficiency_kit/kb/` | SHA-256 增量索引；Markdown/Python 切分；BM25 + 哈希向量 + RRF；`file:line` 引用 |
| 4. 声明式工作流 | `src/efficiency_kit/workflow/` | YAML：`input` → `transform` → `ai_decision` → `branch` → `action`；低置信度人工回退 |
| 5. AIOps + ROI | `src/efficiency_kit/aiops/` · `telemetry/` | 错误突发聚类与 runbook；OTel span；按工作流 token/成本；样本 ROI 报告 |

## 快速开始

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"

# 零密钥端到端演示（五个支柱 + 报告）
python scripts/run_demo.py

# 测试与风格检查
pytest -q
ruff check src tests scripts
ruff format --check src tests scripts
```

本地 API：

```bash
efficiency-kit serve --host 127.0.0.1 --port 8080
# GET  /health
# POST /v1/review
# POST /v1/kb/query
# POST /v1/workflows/run
# POST /v1/aiops/triage
# GET  /v1/metrics/roi
```

Docker：

```bash
docker compose up --build app
# 可选观测后端
docker compose --profile otel up
docker compose --profile langfuse up
```

## MCP 工具

默认角色 `admin`，也可在 `initialize.params.role` 中指定 `reviewer` / `sre` / `analyst`。

| 工具 | 作用 | 允许角色 |
|---|---|---|
| `kb.search` | 混合检索 | admin, reviewer, sre, analyst |
| `review.diff` | 静态 + LLM 审查 | admin, reviewer |
| `aiops.triage` | 日志聚类与 runbook | admin, sre |
| `metrics.roi_summary` | 样本 ROI | admin, analyst |

```bash
efficiency-kit mcp --role admin
```

stdin/stdout 按行交换 JSON-RPC 2.0 消息。审计日志写入 `EFFICIENCY_KIT_AUDIT_LOG`（参数只存 SHA-256）。

## 工作流样本

- `workflows/incident_triage.yaml`：事故分流，超时突发则 page on-call；稀疏错误低置信度 → 人工队列
- `workflows/release_readiness.yaml`：发布 go / no-go；覆盖率不足 → 人工例外

二者在 mock 模式下即可运行：

```bash
efficiency-kit workflow --name incident_triage --input-json /tmp/payload.json
```

## 配置

复制 `.env.example`。关键变量：

- `EFFICIENCY_KIT_LLM_PROVIDER=mock|openai|litellm|anthropic`（默认 `mock`）
- `EFFICIENCY_KIT_FAIL_ON=blocker|warning|never`
- `OPENAI_API_KEY` / `OPENAI_BASE_URL` / `ANTHROPIC_API_KEY` / `LITELLM_API_BASE`
- `OTEL_EXPORTER_OTLP_ENDPOINT`、`LANGFUSE_HOST` + public/secret key

**未配置真实后端时不会发起外网调用。**

## 文档

- [ADR 001：AI-Native 开发工作流与质量门禁](docs/adr/001-ai-native-dev-workflow-and-quality-gate.md)
- [ADR 002：增量代码库知识库与 RAG](docs/adr/002-incremental-codebase-kb-rag.md)
- [ADR 003：AI 效能 ROI 与 Token 治理](docs/adr/003-ai-efficiency-roi-and-token-governance.md)

`samples/` 与 ROI 报告中的数字均为 **合成样本数据**，不是第三方基准，请勿对外引用为行业指标。

## 许可

MIT
