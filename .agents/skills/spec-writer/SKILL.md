---
name: spec-writer
description: Use when a raw fspack requirement needs an implementable spec or an ADR. Produce the requirement card for S1/S2, then the ADR for S2; research and design only, never implement code.
---

# 需求与方案（spec-writer）

## 输入

- 用户需求原句
- `AGENTS.md`
- 相关 ADR（分层 / 目录）与现有代码；涉及公开 API 时读 `docs/dev/api.rst`

## 步骤

1. **定级**：按 AGENTS 3.1 判定 S0 / S1 / S2；S0 直接交给 implementer。
2. **需求卡片（S1 / S2）**：逐字保留需求原句，逐句拆 C1..Cn；粗查受影响代码，标候选 `file:line`；未决问题清零。模板 `.agents/templates/requirement-card.md`，卡片存 `.agents/requirements/NNNN-<topic>.md`。
3. **人工确认**：S1 卡片确认后才进入实现；S2 继续写 ADR。
4. **ADR（S2）**：只补设计落点，不复制需求原文；核对真实代码，写不变量 I#、决策 D#、边界、兼容性（Python 3.8 / 三平台）、测试与分期。文件放 `docs/adr/NNNN-<topic>.md`，与现有 ADR 编号连续。
5. **登记**：新 ADR 加入 `docs/index.rst` 的 ADR toctree；术语 / 公开契约变化同步 `docs/dev/*`。
6. **评审**：`make doc` 构建通过；人工评审后在 ADR 头部标记「已接受」，再交给 implementer。

## 停止条件

- S1：需求卡片经人工确认。
- S2：ADR 经人工评审并标记已接受，决策记录无「待定」。
- 不写实现代码，不改业务逻辑。
