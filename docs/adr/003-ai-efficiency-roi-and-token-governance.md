# ADR 003：AI 效能 ROI 与 Token 治理

## 状态

已采纳

## 上下文

引入 LLM 后，工程效能与成本必须同时可见。若把内部样例数据包装成「行业基准」，会误导预算决策。Token 若只在供应商控制台查看，也无法按工作流归集。

## 决策

1. 每次 LLM 调用记录 `provider / model / prompt_tokens / completion_tokens / workflow / cost_usd`。
2. 默认导出 OpenTelemetry span 到内存与控制台；存在 `OTEL_EXPORTER_OTLP_ENDPOINT` 时附加 OTLP。Langfuse 仅在三件套密钥齐全时发送，缺省 no-op。
3. ROI 报告明确标注 **合成样本数据，不是第三方基准**。样本字段包括 CI 前置时间、AI 审查捕获率、Token 花费、估算节省人时。
4. 低置信度 AI 决策不得自动执行高风险动作，必须回退到人工队列，避免用「节省人时」掩盖错误自动化。

## 后果

- 成本与效能数字可在离线 demo 中复现，便于评审工具本身。
- 样本单价只用于相对比较，不能用于正式财务对账。
- 生产接入后应替换为真实单价表、真实 CI 前置时间与人工校准的捕获率。
