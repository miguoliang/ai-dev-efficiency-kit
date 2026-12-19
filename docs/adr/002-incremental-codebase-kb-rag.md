# ADR 002：增量代码库知识库与 RAG

## 状态

已采纳

## 上下文

把整仓每次全量向量化既慢又贵，而且回答缺少可点击的出处。企业场景需要「文档 + 代码符号」混合检索，并在离线环境可演示。

## 决策

1. 以文件内容 SHA-256 为水位：哈希相同则跳过，变化则重切分，消失则删除 SQLite 中的文件与 chunk。
2. Markdown 按标题切段，Python 按模块 / 类 / 函数符号切段，保留 `start_line` / `end_line`。
3. 检索为混合通道：BM25（词法）+ 哈希技巧向量（无需外部 embedding API），用 Reciprocal Rank Fusion（RRF）融合。
4. 对外引用格式固定为 `file:line`，便于编辑器跳转。

## 后果

- 无 GPU、无 API Key 即可建立可用的工程知识库。
- 哈希向量不是语义 embedding，对同义改写召回弱于托管 embedding；切换真实向量后端时只需替换 `hash_vector`。
- SQLite 适合单仓 / 单服务参考实现；多租户生产需拆库或上移到 Postgres + 专用向量列。
