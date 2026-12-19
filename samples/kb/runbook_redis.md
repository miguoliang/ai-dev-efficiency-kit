# Runbook：Redis 超时（样本）

1. 确认 `payment-svc` 错误突发是否集中在同一可用区。
2. 检查 Redis `connected_clients` 与 `instantaneous_ops_per_sec`。
3. 若主库无响应超过 2 分钟，切换到副本。
4. 在知识库中记录本次签名，便于下次 RAG 命中 `file:line` 引用。
