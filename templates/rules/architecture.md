# 架构规则（AI-Native 工程）

## 分层

```
API / CLI / MCP
        ↓
  domain engines (review / kb / workflow / aiops)
        ↓
  adapters (llm, otel, langfuse, sqlite)
```

- **引擎不直接打 HTTP。** LLM、遥测、对象存储都通过适配器。
- **默认实现必须是 mock / in-memory / sqlite。** 真实后端通过环境变量打开。
- **工作流用声明式 YAML。** 业务路由不要写死在 Python 里。
- **知识库索引必须增量。** SHA-256 未变化的文件禁止重切分。
- **质量门禁是策略，不是模型。** 静态规则给出 blocker；模型只追加发现。

## 决策记录

重大选择写入 `docs/adr/`，用中文说明上下文、决策与后果，避免把架构讨论散落在 PR 描述里。
