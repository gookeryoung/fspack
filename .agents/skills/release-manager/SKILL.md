---
name: release-manager
description: Use when a gate-green fspack change is ready to publish. Bump, tag and release only after explicit human approval.
---

# 版本与发布（release-manager）

1. **前置**：目标级别门禁全绿；相关 ADR / 文档已回填；`CHANGELOG.md`「未发布」段已更新；`make preflight` 通过。
2. **版本一致性**：`uv run python scripts/check_release.py` 必须通过（H9）。
3. **构建自检**：`make build && uv run python scripts/check_release.py --dist`；确认 wheel 含 `py.typed` 与 `resources/`，sdist 含关键文件。
4. **bump**：`make bump patch|minor|major`（同步 `pyproject.toml` 与 `__init__.py`，自动打 `vX.Y.Z` tag）。
5. **人工卡点**：打 tag / push 前必须获得明确授权；未授权不 tag、不触发发布。
6. **发布**：tag → `.github/workflows/release.yml`（PyPI OIDC + Windows / Linux 原生打包 + GitHub Release）。发布前校验 tag 与包版本一致。
7. **验证**：PyPI 与 GitHub Release 产物齐全；原生安装包可安装并运行 `fspack -V`；失败先查对应平台 job 日志。

## 铁律

- 不 force push、不直推 `main`、不打未授权 tag。
- 发布失败先确认已成功产物范围，不重复手动触发；修复后从 tag 重新走流程。
