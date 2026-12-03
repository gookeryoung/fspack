---
name: gate-runner
description: Use to run fspack gates and drive failures to green before a change is considered done. Fix root causes, never bypass hooks or exclude tests.
---

# 门禁自愈（gate-runner）

1. 按改动级别运行：`make doc`（L0）/ `make check-fast` + `make test`（L1）/ `make go`（L2 日常）→ `make pre-push`（提交前）；`make check` / CI 矩阵只在阶段收尾、发版或需要跨平台结论时跑。
2. 失败先看是否为环境问题（缺编译器 / 网络 / 镜像源），再定位根因；本机环境缺失用显式 skip 说明条件，且必须有 CI 对应 job 覆盖。
3. 只改代码 / 测试 / 文档修根因；禁止 `--no-verify`、跳过 prek、`-k` / `--ignore` 排除用例、注释断言、放宽覆盖率。
4. 修完重跑失败项（`make retest`），再跑一次完整级别门禁；记录未解决风险而不是隐瞒。
5. L2 收尾按 H6：`check-fast` → `make go` → `make pre-push` → 文档 / CHANGELOG；全平台矩阵交给 CI。
6. 不通过「删除 / 跳过失败矩阵格」让 CI 变绿；平台特有缺陷补实现或补可复现测试。

## 停止条件

- 对应级别门禁全绿；CI 同口径通过；
- 没有以任何方式绕过或降低门槛。
