# 需求卡片：面向初级用户的帮助文档重构

- 编号：0001（无关联 ADR：不触碰分层、公开 API、CLI 契约、产物命名，S1）
- 来源 / 提出人：项目维护者（本会话）
- 日期：2026-02-14
- 关联 ADR：无（S1，方案并入本卡）

## 需求原句（逐字）

> 请基于初级用户的需求，完善docs帮助文档。目前其结构设计和内容不符合帮助文档的最佳实践。

## 可实施约束（C1..Cn）

| # | 需求句（原文片段） | 可实施约束 | 涉及模块 | 验收方式 |
|---|---|---|---|---|
| C1 | 结构设计不符合最佳实践 | 文档站必须能被「第一次打开的人」在 3 次点击内到达首次成功路径：首页给出路线分流，`新手入门` 组排在最前，`dev/*` 从用户指南组移出到独立「开发与贡献」组 | `docs/index.rst` | `make doc` |
| C2 | 基于初级用户的需求 | 新增「从零到安装包」分步教程：前置检查 → 三种起点 → 首次构建 → 验证 → 出安装包 → 失败怎么办 → 下一步，每步给命令与预期输出 | `docs/user/getting-started.md` | `make doc` + 人工通读 |
| C3 | 内容不符合最佳实践 | 新增概念页：术语表（entry / loader / runtime / slim / extras / 镜像 / 缓存 / 离线）+ `dist/` 目录结构 + 三段式原理，供其它页面引用而不重复解释 | `docs/user/concepts.md` | `make doc` |
| C4 | 内容不符合最佳实践 | 新增排障页：症状索引表（我看到的报错 → 小节）覆盖环境、依赖下载、运行、体积/启动、分发、离线六类，每条给「原因 + 处理 + 深入链接」 | `docs/user/troubleshooting.md` | `make doc` |
| C5 | 基于初级用户的需求 | 参考页补读者定位：`cli.md` 顶部加「我该用哪个命令」决策表 + 本页目录 + 把 `build` 选项拆成「常用」「进阶」两组（不删选项）；`configuration.md` 顶部加最小可跑配置与场景索引 | `docs/user/cli.md`、`docs/user/configuration.md` | `make doc` |
| C6 | 结构设计不符合最佳实践 | 每个用户页首段说明「谁该看 / 看完能做什么 / 前置条件」，深链回概念页与排障页，避免零上下文进入 | `docs/user/*.md` | 人工通读 |
| C7 | — | 新增页面全部进入 toctree（`-W` 下不留 orphan 警告），交叉引用可解析 | `docs/index.rst` | `make doc`（`-W --keep-going`） |
| C8 | — | 记录变更：`CHANGELOG.md` 未发布段补一条用户可见的文档改进 | `CHANGELOG.md` | 人工核对 |

## 自主决策（需人工确认）

- **语言**：用户文档正文长期以中文撰写（`user/*.md`、`dev/architecture.rst` 等），而 `index.rst` 原本为英文并声明「正在逐步翻译为英文」。本次把首页改为中文优先，与正文一致，顶部保留英文入口（`README.md`）；若维护者计划整体英文化，需另行排期，本次不改其余页面语言。

## 现状影响面（候选，已核实）

| # | 疑似受影响能力 | 候选位置 | 备注 |
|---|---|---|---|
| 1 | 首页只有 4 行代码块，无路线分流 | `docs/index.rst:47` | Guides 组把 `dev/integration`、`dev/performance` 排在用户指南里 |
| 2 | 无入门教程 | `docs/user/` 缺 getting-started | 新人只能从 CLI 参考的选项表反推用法 |
| 3 | 无术语解释 | — | `entry`/`loader`/`runtime`/`slim` 在正文中直接用 |
| 4 | 无排障入口 | — | 失败信息只在 `offline.md` 局部出现 |

## 兼容性检查

- [x] Python 3.8 语法与运行时（仅改文档，无代码）
- [x] Windows / Linux / macOS 分支（内容按平台分列）
- [x] 公开 API / CLI / 产物命名是否变化（无变化，故 S1 不升 S2）

## 未决问题

- [x] 文档语言策略：**已决定中文优先**（2026-02-14）。`docs/user/**`、`docs/dev/**` 保持中文单语，
  英文仅落在 `README.md`；文档站整体英文化归为单独需求。策略已落到 `docs/index.rst`（语言说明）
  与 `CONTRIBUTING.md`（PR 流程第 3 条），不再逐页混排。

## 卡点

- 需求确认：用户已在本会话直接提出并授权执行。
- 门禁级别：L0（仅 `*.md` / `docs/**`）→ `make doc`。

## 实施记录

- 新增页：`docs/user/getting-started.md`、`docs/user/concepts.md`、`docs/user/troubleshooting.md`。
- 首页 `docs/index.rst` 重写为「按角色分流 + 四组 toctree」；`dev/*` 移入「开发与贡献」。
- 参考页补决策表与分组：`cli.md`（我该用哪个命令 / 常用 vs 进阶）、`configuration.md`（按图索骥 / 最小可用配置）。
- 深链锚点用 MyST 显式目标 `(label)=` + `{#label}` / `{ref}`：docutils 把纯中文标题的 id 退化成
  `id1`/`id2`，自动锚点不可引用，故显式标注 6 处（`ts-*`）、7 处（`conf-*`）、1 处（`cli-package`）。
- 门禁：`make doc`（`-W --keep-going`）全绿；`make check-fast` 全绿（改动仅 docs/README/CHANGELOG）。
