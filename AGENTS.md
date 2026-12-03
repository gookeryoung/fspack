# AI 开发入口（fspack）

> 唯一执行契约：只写「做什么 / 何时停 / 去哪里看」，不写历史与实现细节。
> 架构与分层 → [ADR 0001](docs/adr/0001-layering.md)、[ADR 0002](docs/adr/0002-project-layout.md)。
> 工具适配只靠原生约定：`AGENTS.md` + `.agents/skills/*/SKILL.md`（Pi / Trae / WorkBuddy 均原生发现，不维护 `.trae/` 等工具专属副本）。同一规则只在一个文件维护，其它位置只写摘要 + 链接 / H#。

## 1. 唯一来源

| 内容 | 唯一来源 |
|---|---|
| 执行契约（开工、定级、内环、收工） | `AGENTS.md` |
| 硬约束 H1..Hn | 本文件第 7 节；修改须人工确认 |
| 分层 / 依赖方向 / 叶子模块 | `docs/adr/0001-layering.md`、`docs/adr/0002-project-layout.md` |
| 架构 / 性能 / 集成契约 | `docs/dev/architecture.rst`、`docs/dev/performance.md`、`docs/dev/integration.md` |
| 命令与耗时预算 | `Makefile`（`make help`） |
| 需求原文与 C1..Cn | `.agents/requirements/NNNN-*.md`（模板 `.agents/templates/requirement-card.md`） |
| 4 个角色操作卡 | `.agents/skills/*/SKILL.md` |

## 2. 开工顺序（换会话 / 换 Agent 必做）

1. 读本文件，按第 3 节给出 S 级 + L 级，再决定是否写需求卡 / ADR。
2. **按需读取，不整读大文件**：架构先读 `docs/dev/architecture.rst` 的目录与对应章节；性能问题只读 `docs/dev/performance.md` 相关小节；`CHANGELOG.md` 永不整读（写用「未发布」段，历史在 git / `docs/changelog.rst`）。
3. 跑 `make preflight`（版本一致性 + lockfile + 工作区）。失败先修基线，不把红带进新改动。
4. 设计触碰分层、公开 API、CLI 契约、打包产物命名 / 布局时，先核对对应 ADR / 文档；S2 先出需求卡 + ADR，等人工确认再写码（H1）。

读取预算：`AGENTS.md` 必读；`CHANGELOG.md` 永不整读（只改「未发布」段）；`architecture.rst`（26 KB）按目录跳读；`performance.md`（22 KB）只读相关小节；`docs/adr/` 当前 2 份，涉及分层 / 目录时全读。

## 3. 分级：先定性，再选流程

### 3.1 需求级（S）

| 级别 | 判定 | 产物 | 人工卡点 |
|---|---|---|---|
| **S0 小改** | bug 修复、文案 / 注释 / 单点改动，无 API / 产物 / 平台行为变化 | 无卡片、无 ADR | 意图确认 |
| **S1 常规功能** | 跨 2+ 模块，或多个约束但无架构分叉 | 需求卡片（方案并入） | 需求确认 |
| **S2 重大项** | 公开 API / CLI 契约、产物命名或目录布局、分层依赖、跨平台支持范围、发布流程变化，或方案有实质分叉 | 需求卡片 + ADR | 需求确认 + ADR 评审 |

拿不准升一级；实现中发现设计分叉，S1 升 S2 补 ADR。

### 3.2 门禁级（L，按改动路径判定）

| 级别 | 范围 | 必跑 |
|---|---|---|
| **L0 文档** | 仅 `*.md` / `docs/**` | `make doc`（Sphinx 构建通过） |
| **L1 配置** | `Makefile`、`pyproject.toml`、`uv.lock`、`.github/**`、`.pre-commit-config.yaml` | `make check-fast` + `make test`；触及发布 / 打包矩阵时加 `make build`，或推分支让 CI 跑 |
| **L2 代码** | `src/**`、`tests/**`、`scripts/**` | `make go`；提交前 `make pre-push`；阶段收尾 / 发版 / 改覆盖率口径才 `make check` |

- 混合改动按最高级；拿不准按 L2（fail-safe）。
- **本地只做快反馈，CI 是唯一全量裁判**：CI 的 `changes` job 按 `code` / `docs` / `e2e` 分流，无关 job 不陪跑；全平台 × 全 Python 矩阵只归 CI。
- 平台特有逻辑失败不得靠 mock / skip 绕过（H5）；本机无法复现时推分支让 CI 矩阵裁定。

### 3.3 反馈速度与耗时预算

F 级只决定「多快拿到反馈」，**不减免 3.2 的验证集**：

| 级 | 命令 | 用途 | 预算 |
|---|---|---|---|
| **F0 静态** | `make check-fast` | 每轮改完立刻跑（ruff + pyrefly） | ≤10s |
| **F1 内环** | `make go`（F0 + 全量快测） | 日常内环；快测套件本身 ~15s | ≤60s |
| **F2 预推送** | `make pre-push`（F1 + Linux 平台类型检查） | 提交前一次 | ≤90s |
| **F3 收尾 / 发版** | `make check` / `make doc` / CI 矩阵 | 阶段收尾、发版、跨版本验证 | 按需，归 CI |

- 快测套件已经过 xdist 并行（`-n 8 --dist loadfile`），不需要再写 `-k` 收窄。
- 覆盖率只在 `make check` / CI 单点判定，阈值唯一来源 `pyproject.toml` 的 `fail_under`（H4）。
- 只重跑失败：`make retest`（`pytest --lf`）；仍以完整 `make go` 结论为准。
- 不要跳过用例、不注释断言、不放宽覆盖率、不用 `--no-verify`（H3、H6）。
- 需要全平台结论时早推功能分支让 CI 并行跑（未授权不直推 `main`，H6）；e2e / 真实构建由 CI 的 `e2e` 与 `e2e-macos` job 负责。

## 4. 实施循环

1. **方案**：S1 落需求卡；S2 写 ADR 并人工评审为已接受（H1）。
2. **小步**：S2 按 P0 → P1 → P2，每期一个内聚改动。
3. **内环**：每改完跑 `make go`；红了先修根因，不堆代码。
4. **测试同轮**：单测 / 集成 / 平台分支与本次改动同轮补齐，不留「以后再补」（H12）。
5. **兼容**：`src/` 与 `tests/` 保持 Python 3.8 语法兼容（CI 矩阵含 3.8，H11）。
6. **回填**：同步更新相关 ADR、`docs/dev/*` 与 `CHANGELOG.md`「未发布」段（H8）。

## 5. 收工与提交

1. 按 3.2 跑到对应级别全绿；CI 同口径通过。
2. 更新 `CHANGELOG.md`「未发布」段：一条一语、说清用户可见变化与破坏性变更；细节留在 ADR / 提交信息。
3. conventional commits（H2）：L0 `docs:`；L1 `chore:` / `ci:` / `build:`；L2 `feat:` / `fix:` / `refactor:` / `test:` / `perf:`。
4. 版本号 bump 用 `make bump [patch|minor|major]`，自动同步 `pyproject.toml` 与 `src/fspack/__init__.py` 并打 tag（H9）。
5. 禁止 `--no-verify`、跳过 prek、改 git config、未授权 force push / 直推 `main` / 打 tag（H6）。
6. 打 tag 与 PyPI / GitHub Release 发布是人工卡点，未确认不执行。

## 6. 角色

| 阶段 | Skill | 产出 | 人工卡点 |
|---|---|---|---|
| A 需求 + B 方案 | `spec-writer` | 需求卡片；S2 的 ADR | 需求确认 / ADR 评审 |
| C 实现 + D 测试 | `implementer` | 代码、测试、文档 | — |
| E 门禁 | `gate-runner` | 全绿门禁与自愈记录 | — |
| F 版本 + G 发布 | `release-manager` | bump、tag、PyPI / GitHub Release | tag 与发布授权 |

## 7. 红线（H1..H12）

- **H1 先方案后代码**：S2 未经人工确认不得进入实现。
- **H2 Conventional Commits**：提交信息必须符合 `type(scope): description`。
- **H3 门禁失败只修根因**：不跳过 / 排除用例、不注释断言、不放宽阈值、不用参数绕过。
- **H4 覆盖率唯一口径**：阈值只在 `pyproject.toml` 的 `[tool.coverage.report].fail_under`；不得在 Makefile / CI 另写一套，也不得为过门禁下调。
- **H5 平台矩阵不绕过**：CI 的 Windows / macOS / Python 版本矩阵失败即真实缺陷，不得改成 mock / skip / `continue-on-error` 掩盖。
- **H6 不破坏审计链**：禁止 `--no-verify`、跳过 prek、改 git config、未授权 force push / 直推 `main` / 打 tag / 发布。
- **H7 分层不得回退**：依赖方向以 ADR-0001 为准，`tests/unit/core/test_layout.py` 为守卫；纯逻辑模块不得引入 `fspack.ui.*`。
- **H8 文档与变更同轮**：公开 API / CLI / 配置 / 产物命名变化必须同轮更新 `docs/` 与 `CHANGELOG.md`。
- **H9 版本号单点一致**：`pyproject.toml` 与 `src/fspack/__init__.py` 的版本必须一致；bump 只经 `make bump`，发布前由 `scripts/check_release.py` 校验 tag（`vX.Y.Z`）与版本一致。
- **H10 依赖与锁同轮**：改 `pyproject.toml` 依赖必须同步 `uv.lock`（`uv lock`），CI `uv sync --frozen` 为准。
- **H11 Python 3.8 兼容**：`src/`、`tests/` 与 `scripts/` 不使用 3.9+ 语法；新类型优先 `from __future__ import annotations` + `typing_extensions`。
- **H12 测试同轮**：新功能 / 修复必须带可回归的测试；不得用 `pytest.skip` 代替修复（环境缺失的显式 skip 须说明条件）。
