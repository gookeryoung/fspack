---
name: implementer
description: Use when implementing a confirmed S0/S1 requirement or an accepted S2 ADR in fspack. Implement in small phases, write tests in the same round, keep make go green.
---

# 实现与测试（implementer）

## 输入

- S0：已确认的意图；S1：需求卡片；S2：已接受的 ADR
- `AGENTS.md`、相关 H# 与 ADR

## 步骤

1. **拆步**：S2 按 P0 → P1 → P2；S0 / S1 按最小内聚改动拆步。
2. **分层**：遵守 ADR-0001 / 0002 的依赖方向；叶子模块只依赖标准库 / `core.exceptions`；纯逻辑模块不得 import `fspack.ui.*`。
3. **兼容**：`src/` 与 `tests/` 保持 Python 3.8 语法；跨平台分支（Windows / Linux / macOS）显式处理，不静默回退。
4. **测试同轮**：按改动补 `tests/unit/<domain>/`、`tests/integration/`；真实构建链路标 `slow + e2e` 交给 CI，不把网络 / 工具链依赖塞进快测。
5. **内环**：每改完跑 `make go`（F0 + 全量快测，≤60s）；失败修根因后重跑。
6. **回填**：同步更新 ADR、相关 `docs/dev/*` / `docs/user/*` 与 `CHANGELOG.md`「未发布」段。

## 停止条件

- 目标 L 级门禁全绿；
- S2 的落地表与实际代码 / 测试一致；
- 不做未授权的提交、推送、打 tag。
