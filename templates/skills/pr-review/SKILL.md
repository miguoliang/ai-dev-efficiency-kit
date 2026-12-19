# Skill：PR 审查

用于 Cursor / Claude Code 的可复用技能。对给定 unified diff 执行与 CI 相同的质量门禁。

## 何时使用

用户要求审查 PR、解释失败的 AI review job，或在合并前做本地预检。

## 步骤

1. 读取 unified diff（`git diff` / `git diff origin/main`）。
2. 先跑确定性静态规则：密钥、eval/exec、不安全 SQL、过大 PR、缺少测试。
3. 再调用 LLM reviewer（默认 mock）。
4. 输出 Markdown 表 + JSON；若存在 `blocker` 则给出修复建议。
5. 使用 `efficiency-kit review --diff-file <patch>` 与 CI 对齐。

## 输出格式

- Severity：`blocker` | `warning` | `info`
- 位置：`path:line`
- 来源：`static` 或 `llm`
