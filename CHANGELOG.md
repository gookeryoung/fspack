# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

> 文档站版更新日志见 [docs/changelog.rst](docs/changelog.rst)，两处互为指针，历史版本均保留。

## [Unreleased]

### Added
- 文档站新增新用户学习路径：`docs/user/getting-started.md`（从零到安装包的分步教程，含环境自检、三种起点、预期输出与失败自查）、`docs/user/concepts.md`（术语表、`dist/` 目录结构、零配置边界）、`docs/user/troubleshooting.md`（按症状索引的排障手册，覆盖环境/入口/依赖下载/运行/体积启动/离线六类）
- 新增 `tests/unit/core/test_docstring_rst.py`：用 docutils 扫描 `src/fspack` 全部 docstring，快速捕获会让 docs job 的 `-W` 失败的行内标记错误（本地 `make go` 即可反馈，不必等 CI）；`test` extra 相应增加 `docutils` 依赖
- 新增 AI 开发契约 `AGENTS.md`（S/L/F 分级、内环、H1..H12 红线）与四角色操作卡 `.agents/skills/{spec-writer,implementer,gate-runner,release-manager}/SKILL.md`、需求卡片模板；规则只维护在 `AGENTS.md`，不另设流程副本
- `Makefile` 新增快反馈命令：`preflight`（版本 + lockfile + 工作区）、`check-fast`（F0）、`go`（F1）、`pre-push`（F2）、`retest`（只重跑失败）、`dist-check`；覆盖率阈值移除重复定义，只读 `pyproject.toml`
- 新增 `scripts/check_release.py`：同时校验 `pyproject.toml` / `__init__.py` 版本一致性、发布 tag（`vX.Y.Z`）与 `uv build` 产物（wheel 的 `py.typed` / `resources/` 与 sdist 关键文件）
- CI 新增 `changes` 变更域判定、`package`（twine + 产物内容）与 `docs` 构建 job；覆盖率只在 ubuntu + Python 3.12 单点判定，其余矩阵格跑功能测试；e2e / macOS 原生构建只在源码、依赖或构建配置变化时触发

### Changed
- 文档站首页与导航按「开始使用 / 专题任务 / 参考 / 开发与贡献」重组：`dev/*` 从用户指南组移出，首页改为按角色分流（第一次用 / 查功能 / 改 fspack）；CLI 与配置参考新增「我该用哪个命令」「按图索骥」决策表，`fsp b` 选项拆为「常用 / 进阶」两组（未删任何选项）；各用户页首段补「谁该看 / 读完你能 / 前置」；明确文档语言策略为中文单语（英文入口为 `README.md`，整站英文化另行排期），写入 `docs/index.rst` 与 `CONTRIBUTING.md`
- CI 与 Release 在 GitHub runner 上统一用 `UV_DEFAULT_INDEX` 覆盖回 PyPI 官方源，避免 `pyproject.toml` 的国内镜像在海外 runner 超时；测试 job 增加 `-n 4 --dist loadfile` 并行
- Release 的 PyPI job 在构建前校验 tag 与包版本一致，避免 tag 与产物版本漂移
- `.pre-commit-config.yaml` 增加 `check-toml` / `check-yaml` / `check-added-large-files` 钩子；README / CONTRIBUTING / 文档站的开发命令统一改为 `make` 快反馈入口
- `make push` 只推当前分支，不再自动推 tag：tag 与发布仍由人工授权，避免一次 `make push` 意外触发 Release
- 测试样板收敛：删除 config 中重复的 analyzer 用例；`_make_minimal_project` / `_make_info` / `_make_dist` / `fake_build` 统一到 `tests/_projects.py` 与 `tests/_stubs.py`；补充 uv 离线解析、manifest 分发、公开 API、默认图标与 NSIS 平台契约测试
- 开发期目录集合统一到 `fspack.core.devdirs`，`fingerprint` / `recursive` / `icon` / `sync` 共享基础集合；ELF / Mach-O 依赖解析共用 `dep_analyzer.dispatch`
- `.copier-answers.yml` 的 `min_python_version` 修正为 3.8；ruff 固定为 `0.16.8`，与 pre-commit 同步
- 修复全部 Sphinx 告警（159 → 0）：统一中文全角括号与行内标记的空格、补齐列表/定义列表空行、消除 autodoc 重复目标；`make doc` 与 CI docs job 启用 `-W --keep-going`，ReadTheDocs 同步 `fail_on_warning: true`
- 修复 `compare_entry` docstring 行内字面量后接符号（``all``= …）导致 CI docs job 的 `-W` 报错（Inline literal start-string without end-string），并补齐模块 docstring 中缺失的角色反引号
- 修复 benchmark gate 跨 runner 世代误报：系统性抖动改为统计「变慢 > 20%」的抖动敏感测试广度，不再只看超过类别阈值的少数项；重置 v3 基线缓存，并恢复 `.benchmarks` 隐藏目录 artifact 上传
- benchmark CI 改用 `--bench-fail-on deterministic`：仅 mock sleep / fake 工具链等确定性类别阻断，抖动敏感项只告警，shared runner 抖动不再导致 CI 失败；本地仍可用 `all` 做全量对比

### Removed
- 移除 `tox.ini`、`tox` / `tox-uv` 开发依赖与 `make tox`：多 Python 版本验证已由 CI 的 3.8–3.14 矩阵覆盖，不再维护第二套环境构建配置
- 移除 `make pub` 手动上传 PyPI 的路径，发布统一走 tag → `release.yml` OIDC，避免绕过发布校验
- 删除未纳入文档树且链接已失效的 `docs/analysis/*.md`；`docs/changelog.rst` 不再复制整份历史，改为指向仓库根 `CHANGELOG.md` 与 GitHub Releases
- 清理 Trae 残留配置：移除 `.gitignore` 的 `/.trae/` 与 `[tool.fspack].exclude` 的 `.trae`；AGENTS 直接作为 Trae 的原生入口，不维护工具专属副本。产品默认跳过列表仍保留 `.trae`，用于忽略用户项目中的 Trae 工作目录
- 删除 `docs/dev/performance.md` 的历史迭代记录与历史基线快照；`docs/dev/integration.md` 的自身发布流程改为链接 `release.yml`；README / `docs/index.rst` 中重复的安装、使用与平台细节收敛为链接

### Fixed
- 修复 `.github/ISSUE_TEMPLATE/bug_report.yml` 的 `placeholder` 未加引号导致 YAML 冒号解析失败（`check-yaml` 已可守护）
- 修复自打包产物（`fsp`/`fspack`）所有命令静默退出、`-V`/`-h` 无任何输出：`fspack/cli/__init__.py` 补回 `if __name__ == "__main__": main()` 守卫。`[project.scripts]` 的 `fspack.cli:main` 解析到包级 `__init__.py`（`function` 段按设计被忽略），wrapper 以 `runpy.run_module("fspack.cli.__init__", run_name="__main__")` 运行包体，缺少守卫时 `main()` 永不被调用；新增 `tests/unit/cli/test_cli.py::test_cli_package_is_runnable_as_entry_module` 用子进程按同样方式运行该模块来守护

## [0.7.0] - 2026-11-23

### Added
- `fsp doctor --test` 新增 `--keep`：保留模板构建临时目录并打印路径，便于检查 `dist/`、`sci_stack` 的 `fit_result.png` 等产物
- `fsp doctor --test` 运行验证可观测性：新增 `gui_ready`/stdout 首行采集，GUI 模板显示「已启动（首帧后自动退出）」，`-v` 下打印各模板 stdout 首行，区分「真的启动了但自动退出」与构建失败
- 新增 `[tool.fspack.shortcuts.<入口名>]` 多入口快捷方式：可配 `display-name`/`icon`/`desktop`/`start-menu`，Windows NSIS 安装器为每个列出的入口生成桌面与开始菜单 `.lnk`，卸载按同一名单清理；图标统一转为 `.ico` 复制到 `dist/assets/shortcut-icons/` 供 `CreateShortCut` 引用，转换失败回退 exe 图标；未配置或空表时行为与旧版完全一致
- 新增 `[tool.fspack] python-versions` 多版本打包：配置多个 Python 版本时 `fsp b` / `fsp p` 逐版本构建与打包，各版本产物分别落在 `dist/py<完整版本>/`（发行包在各自 `release/`，文件名含 `py<版本>`），互不覆盖；不配置或只配置一个版本时行为与旧版一致，CLI `--py-version` 显式指定优先于该配置
- 体积报告在 `pygments` 进入 Top N 时给出剥离提示：它是 rich 应用最常见的体积热点，仅语法高亮/富 traceback/`rich.markdown` 需要，未使用时可在 `[tool.fspack].slim-exclude` 中剥离
- 新增 `tests/test_self_build_slim.py` 护栏：静态扫描 fspack 运行期源码不得导入被自打包剥离的依赖，并用仓库真实 `slim-exclude` 配置验证整包剥离生效
- 终端输出美化（rich）：构建/`fsp init` 收尾改为圆角摘要面板（产物/输出目录/体积/耗时/下一步），`fsp doctor` 汇总结论改为红/绿结论面板（`--quiet` 下仍强制输出阻塞性错误），体积报告新增占比条形图与精简提示，表格统一标题/表头/边框样式，领域错误改为红框面板并附排查建议，失败阶段补「加 -v 查看完整命令」提示，`-v` 下 WARN/ERROR 级别标签反色高亮；非 TTY（CI/重定向）自动退化为可 grep 的纯文本行
- 新增 `tests/test_loader_perf_baseline.py`：普通门禁用假工具链守护 1/5/20 入口下 C 对象只编译 1 次、Windows 资源与链接按入口增长、热构建零工具调用、工具链身份热查询的探测/`which`/`stat` 有界；`slow + e2e` 用真实 MinGW 建立 `loader_build` 冷/热基线并校验热构建显著快于冷构建
- `fsp doctor --bench-compare` 新增 `loader_build` 基线类别（25% 阈值、5ms 噪声下限），CI benchmark job 纳入新基线文件

### Changed
- **项目结构重构（P0–P5）**：CLI 拆为 `fspack/cli/` 包与 `commands/*`；包内资源统一到 `resources/` 并经 `core.resources` 定位；叶子原语收拢 `core/`、展示层收拢 `ui/`、运行/profile 收拢 `runner/`、init 建项下沉 `templates/init.py`；测试按源码域镜像为 `tests/unit/<domain>/`、`tests/integration/`、`tests/perf/`；`pytest`/`coverage`/`ruff` 配置并入 `pyproject.toml`，文档分 `user/`/`dev/`；旧模块路径兼容垫片在 0.7.0 删除，并新增 `tests/unit/core/test_layout.py` 的 core 叶子层守卫
- 发布工作流改为按「平台 × Python 版本」矩阵逐格打包：Windows 发布 3.8–3.14 共 7 个版本、Linux 发布 3.10–3.14 共 5 个版本（3.8/3.9 无 standalone 运行时资产，仅 Windows 发布），每格显式 `--py-version` 打包、产物名含 `py<版本>`，统一汇入同一个 GitHub Release；新增 `tests/test_release_workflow.py` 守护矩阵与 `[tool.fspack] python-versions`、运行时资产表保持一致
- fspack 自打包 `[tool.fspack].slim-exclude` 排除 rich 从未使用的可选依赖 `pygments`/`markdown-it-py`/`mdurl`（约 4.5MB，占自身产物 site-packages 六成以上）；已在 `pyproject.toml` 注释与 `docs/user/configuration.md` 说明普通应用若用语法高亮/富 traceback/Markdown 不可照搬
- 多入口 C loader 改为共享缓存 C 对象、每入口独立 Windows 资源与链接；入口按有效子系统归并，缓存键纳入工具链与资源内容身份，同键构建单飞、原子发布并做 SHA256 校验
- Windows 资源缺失（含仅 manifest）不再缓存最终 exe，但保留已成功的 C 对象，修复后可重新链接补齐资源

### Fixed
- 修复多入口并行编译时 worker 共享 `StageRecorder` 的缓存命中计数竞态，改为 worker 本地记录、主线程聚合
- 并行编译收集全部入口失败并逐条记录，任一代表失败时不复制同组产物

### Removed
- **破坏性变更**：删除 0.6 系列保留的旧模块路径兼容垫片（`fspack.exceptions`/`_compat`/`platform`/`fsutil`/`archive`/`jsoncache`/`logutil`/`format`/`astutil`/`metrics`/`console`/`progress`/`wizard`/`runner_profile`/`cli_init`/`cli_parser`/`cli_help`）；请改用 `fspack.core.*`、`fspack.ui.*`、`fspack.runner.profile`、`fspack.templates.init`、`fspack.cli.*`

## [0.6.14] - 2026-11-13

### Added
- 新增 `fsp verify <path> [--target windows|linux|macos] [--arch x86_64|arm64]`：只读文件头校验产物是 PE/ELF/Mach-O 且机器类型与目标一致，不匹配时退出码 1；纯 `struct` 实现，无新增依赖，可在任意构建机校验任意平台产物
- 新增 macOS 原生真实构建 CI job（`e2e-macos`）双格矩阵：arm64（`macos-latest`）与 x86_64（`macos-15-intel`）各跑一次真实构建、`fsp verify` 校验 Mach-O 机器类型并运行产物；架构期望由宿主推导，不写死 arm64
- 新增 `tests/test_template_consistency.py` 护栏：以人工维护的契约期望表为独立 oracle，校验 init/doctor 模板 id 集合、分类、`app_type`、依赖与 `requires-python`，模板增删必须显式更新期望
- 新增 `tests/_projects.py` fixture 工厂（`write_project` / `doctor_template_dir` / `copy_doctor_project`），迁移 5 个测试文件的重复工程构造

### Changed
- **产物命名加架构段（破坏性变更）**：发行包基名由 `<name>-<ver>-py<ver>-<platform>-slim` 改为 `<name>-<ver>-py<ver>-<platform>-<arch>-slim`；manifest/SBOM 由 `<name>-<ver>-manifest.json` / `<name>-<ver>-sbom.json` 改为 `<name>-<ver>-py<ver>-<platform>-manifest.json` / `-sbom.json`；`.deb` 的 `Architecture` 由 Linux 目标架构推导（x86_64→amd64、arm64→arm64），不再写死 amd64
- **不保留旧名兼容开关**：`dist/release/` 只产出新名，不提供 `--legacy-names` 之类的回退。下游脚本请改用通配匹配（如 `*-windows-*-slim-setup.exe`、`*-linux-*-slim.tar.gz`、`*-manifest.json`），迁移对照与 release 说明写法见 [docs/user/distribution.md](docs/user/distribution.md#产物命名与迁移)
- macOS 架构探测由「非 macOS 宿主静默回退 x86_64」改为显式报错：非 macOS 宿主或未知架构直接失败，避免产物名与实际 Mach-O 架构不符
- 统一 18 个 init 模板的 `requires-python` 为 `>=3.8`（依据根 `pyproject.toml`、CI 矩阵 3.8–3.14、运行时 embed 3.8–3.14 / standalone 3.10–3.14）；PySide2 因无 3.10+ wheel 保留 `>=3.8,<3.10` 例外。`Template` 默认约束从 `>=3.13` 修正为 `>=3.8`，`cli_init` 详情区基线改为引用 `DEFAULT_REQUIRES_PYTHON`
- doctor 模板保留各自运行时段（`==3.14.*` / `>=3.13` / `>=3.8,<3.13` 等），不做归一；未声明 `requires-python` 的 `tk_app` 回退新默认 `>=3.8`
- 退役 `ProjectTemplate` 兼容 shim（删除 95 行），doctor 模板统一经 `list_templates(role="doctor")` / `get_template(id, role)` 加载；`test_template_loader` 改写为注册表 doctor 加载路径测试并补充缓存隔离
- 已生成项目不受影响：`fsp init` 不改写既有 `pyproject.toml`，新口径只作用于之后生成的项目

### Fixed
- 修复 init `game/snake` 的 `<3.12` 上界与 doctor `game/pygame_snake`（`>=3.13`）对同一示例给出互斥约束
- 修复 `test_init_smoke` 注释仍写「24 个模板」、断言仅要求 `>= 18` 导致模板误删无法发现

### Docs
- 新增 `docs/analysis/2026-11-13-template-test-fixture-consolidation-analysis.md` 模板与测试示例工程整合分析
- `docs/user/cli.md` 补充 init 模板 `requires-python` 默认值与 PySide2 例外，并说明已有项目不受影响
- 平台支持矩阵按实际能力校正：Linux/macOS 运行时仅 3.10–3.14、3.8/3.9 仅 Windows embed、macOS 尚无 CI 真实构建；补充「一次构建只产出一个目标、无 `--arch`、所有目标共用 `dist/`」说明
- 新增 `docs/analysis/2026-11-13-multi-target-packaging-analysis.md` 多目标打包方案与现状盘点

## [0.6.13] - 2026-11-13

### Added
- 新增端到端测试：真实构建并运行产物、多入口/包级入口、冷缓存并行下载、Linux 交叉构建 Windows 目标的 marker 取舍、`--lock`/`--frozen` 锁校验回归，由独立 CI job 执行
- 新增 `--lock`/`--frozen` 生成并校验 `requirements.lock`（`name==version + sha256`，同输入可复现）
- embed zip 与 standalone tarball 按 `runtime/hashes.py` 清单校验 sha256；`FSPACK_SKIP_RUNTIME_HASH=1` 可跳过，`FSPACK_STANDALONE_RELEASE_TAG` 可覆盖 release tag
- 新增通用增量 action 缓存，统一图标转换、embed stdlib 精简、Win7 dist 扫描、loader 校验与 manifest 哈希备忘录的键/版本/损坏语义
- Win7 兼容扫描与 PE 枚举复用优化，热构建跳过重复整树解析

### Changed
- 依赖解析链路重构：本地 wheel 缓存改用 `uv pip compile --no-index` 离线解析，替代 pip 全量预检（M1）
- manifest SHA256 改为按 (size, mtime_ns) 备忘录复用（M3）
- AST 并行门槛改按采样预估的串行成本决策，注释密集型源码保持串行（M5）
- 层间解耦：`config`↔`analyzer`、`slim`→`packaging`、`packaging`→`progress` 不再跨层往返
- wheel 下载模块拆分为 `pip_args`/`process`/`output`/`cache`，内嵌 C loader 源码外置到 `src/fspack/assets/loader/*.c`
- 单测门禁按实测耗时重新分档：超过 0.5 秒的用例标记 `slow`，主门禁只保留 0.5 秒以内用例
- 明确最低支持 Python 版本为 3.8（以 `pyproject.toml` 的 `requires-python` 为准）

### Fixed
- 修复并行下载输出解析只取最后一行导致冷缓存最终只装成 1 个依赖
- 修复环境标记未按目标 Python 版本与目标平台求值，导致 Linux 目标误下载 `pywin32`
- 修复包级 console script（`<pkg>/<mod>/__init__.py`）入口解析
- 修复 macOS arm64 运行时资产名误用 `arm64-apple-darwin`，归一化为上游名称 `aarch64-apple-darwin`
- 修复 Python 3.8 下 `ProcessPoolExecutor.shutdown(cancel_futures=)` 与 `typing.override` 兼容问题
- 修复 build_perf 基准 CI 假性退化，类别级绝对噪声下限判定
- 修复离线 e2e fixture 与交叉产物断言的跨平台问题
- 升级 certifi 至 2026.10.23，修复 pip-audit 漏洞告警

## [0.6.12] - 2026-10-30

### Added
- 新增 wheel 下载与依赖消解测试，覆盖冷/热缓存、sdist 回退与平台标记求值

### Changed
- 重构 Nuitka 编译流程与依赖分析并行处理
- 更新 pyrefly 与 `astral-sh/setup-uv` 版本

### Fixed
- 修复 slim_unpack 基准假性退化：把清理动作移出计时区，并配合类别级绝对噪声下限

## [0.6.11] - 2026-10-10

### Added
- 新增构建性能基准报告分析，重写基准对比引擎（+114/-45）
- 源码复制自动跳过 `.` 开头的配置/缓存目录（`.pnpm-store`/`.cnb`/`.codeup`/`.claude` 等），新增 `[tool.fspack] include-dirs` 强制包含

### Fixed
- 基准对比新增绝对噪声下限，修复微基准抖动误报退化
- 发行包不再携带构建中间标记 `.build_ok`/`.build_failed` 与 dist 内旧版残留的隐藏目录

### Removed
- 移除基准对比过渡 shim 并清理过期引用

## [0.6.10] - 2026-10-07

### Changed
- 多入口 loader 按配置分类去重，同配置只编译一次

## [0.6.9] - 2026-10-02

### Changed
- 更新版本 0.6.8 → 0.6.9，回填 0.5.6~0.6.8 更新日志与历史版本日期
- 更新 uv.lock 并移除多余的依赖标记

### Fixed
- 修复 `.gitignore` 全局 `wheels/` 模式导致 wheel 产物缺失 `packaging.wheels` 子包
- Python 3.8 下 `cast` 类型参数改为字符串前向引用，修复 CI 收集失败
- 修复失效文档引用与版本提示

## [0.6.8] - 2026-09-28

### Added
- 最低支持 Python 版本放宽至 3.8，`requires-python`、classifiers、CI 测试矩阵与 tox envlist 同步覆盖 3.8–3.14

### Fixed
- 修复 `_compat.py` 缺失 Python 3.10 兼容回退导致 CI 失败
- 修复 benchmark job 与 pytest 配置注入 xdist 选项的冲突
- 修复 xdist worker 的 module-not-measured 覆盖率警告
- tox envlist 补齐 py38/py39 与最低支持版本对齐
- 删除 pytest 配置中无效的 timeout 项

### Documentation
- 新增 git 提交规范、web 全栈开发规范及开发流程文档

## [0.6.7] - 2026-09-20

### Build
- 更新依赖包镜像源地址

## [0.6.6] - 2026-09-19

### Fixed
- 修复 cndb 项目打包错误
- 分析 Win DLL 打包目录结构并修正打包处理

## [0.6.5] - 2026-09-16

### Added
- 扩展 Python 版本支持与 tox 多版本测试

### Changed
- 移除对 Python 3.8/3.9 的支持

### Fixed
- 分析并修复 CI/CD 性能退化与 tox 测试错误
- 分析 PyInstaller 打包重复库问题
- 修复 GitHub Actions 缓存写入冲突问题

## [0.6.4] - 2026-09-15

### Added
- 新增 kernel32 shim 支持 Win8+ API 兼容（Win7 目标）

### Changed
- 移除 kernel32-shim 改用原地改名方案

### Fixed
- 修复 Win7 下 shim 无法加载的问题

## [0.6.3] - 2026-09-15

### Added
- Win7 新增 synch API Set shim 与就地编译能力
- Rust 1.78+ wheel 自动注入 Win7 shim

### Changed
- 统一归档解压逻辑并复用安全解压工具

## [0.6.2] - 2026-09-11

### Changed
- 清理无用代码，更新项目配置与打包性能日志

### Fixed
- parse_project 缓存键增加文件 size，兜底文件系统 mtime 精度不足
- 修复依赖扫描发现的漏洞问题并增加安全标记
- 修复测试异常与打包性能退化问题

## [0.6.1] - 2026-09-11

### Added
- 新增 `fsp doctor --bench-compare` 基准对比 CLI 入口，`compare_benchmark.py` 整合进 doctor 子包

### Fixed
- doctor 跳过非 dict 根格式的基准文件
- 修复测试用例中 mock 的函数路径错误

## [0.6.0] - 2026-09-11

### Changed
- 维护性版本发布，fspack 自依赖版本对齐 0.5.14

## [0.5.14] - 2026-09-11

### Added
- 更新 copier 模板版本到 v0.9.6

### Changed
- 最低支持 Python 版本升级至 3.13 并清理冗余兼容代码
- 统一使用 collections.abc 导入抽象类型

### Fixed
- doctor cache_contents 修复竞态检测与文件类型判断逻辑

### Build
- 更新 CI 配置的 Python 版本至 3.13

## [0.5.13] - 2026-09-01

### Changed
- 简化 config/parsing 与测试代码并优化错误提示格式

### Fixed
- 修复 Windows multiprocessing spawn 子进程启动失败问题

## [0.5.12] - 2026-08-31

### Changed
- 统一目录排除逻辑，修复 venv 多版本兼容与进程池守卫

### Fixed
- console 消息体 rich markup 转义，修复错误提示中方括号被吞

## [0.5.11] - 2026-08-30

### Changed
- webview_app 模板 Python 代码整合为单文件 app.py

## [0.5.10] - 2026-08-26

### Added
- `fsp d --bench` 新增 -P/-PO/-PC 基准剖析日志，与 fsp b/r 的 profile 体系对齐
- 新增 sci_stack 科学计算综合示例模板

### Changed
- 移除 `fsp d --bench` 冗余参数，-P/-PO/-PC 并入 `--test`，阶段耗时报告与性能分析由 -P 承接
- 精简回退冗余依赖：移除 tenacity 改用标准库退避重试，certifi 缺失改为明确报错，parsing.py 复用 `_compat` 的 tomllib 回退
- certifi 依赖显式声明到 pyproject，并将 `_util` 包铺平为 fspack 顶层模块
- 拆分 test_doctor/test_builder/test_nuitka 巨石测试为域文件，共享桩迁入 `_stubs`
- 模板体系精简整合，doctor 13→8、init 24→18

## [0.5.9] - 2026-08-26

### Added
- NSIS 纳入缓存管理，支持本地归档识别（zip/7z）与按需下载
- Nuitka Windows 构建新增 compiler 选项（msvc/mingw）

### Removed
- 移除 NSIS 下载与缓存管理（`nsis_tool` 模块及 `nsis` 缓存目录、doctor 对应盘点项），makensis 仅做 PATH 检查并在缺失时提示用户自行安装

### Fixed
- compiler=mingw 时补传 --mingw64 顶掉 MSVC，experimental 单传不选择 mingw
- `build(log_file=)` 在 root 日志级别高于 INFO 时降级，修复 API 调用日志文件恒空
- Win7 legacy 控制台 rich 显示乱码，检测无 VT 的真实 tty 后启用 ascii_only 渲染
- Qt 精简保留 PyQt5/PyQt6 私有 sip 运行时，修复打包后运行报找不到 sip

## [0.5.8] - 2026-08-26

### Added
- winlibs 工具链支持 .7z 归档，下载优先 7z 省一半流量，解压用系统 7-Zip
- doctor 新增压缩包缓存内容盘点诊断项

### Fixed
- doctor nuitka 缓存盘点纳入 wheels 下的 sdist 归档，避免放置归档却显示未缓存
- doctor winlibs 盘点识别 .7z 归档并区分版本匹配，不匹配时提示所需确切归档名
- 修复 GUI 导入钩子的无限递归问题
- 隔离离线 nuitka 测试的 wheel 缓存目录

### Build
- cov 目标启用 pytest-xdist 并行（-n 8）加速测试

## [0.5.7] - 2026-08-26

### Added
- Nuitka 支持本地 sdist 安装

## [0.5.6] - 2026-08-26

### Added
- 打包新增 7z 便携包格式，调用系统 7-Zip 实现 LZMA2 超高压缩与多线程并行
- init 模板选择改为两步向导（项目类型到具体模板），方向键导航替代数字菜单，高亮项动态显示描述与依赖

### Fixed
- 修复 make tox 多版本测试两类失败：help 串裸 `%` 转义（py314 构建 parser 即崩、全版本 `fsp b -h` 崩）与 doctor 测试固定宽度 fixture 往返缩水（COLUMNS/LINES 环境下宽度逐测试 -1 变负导致 rich 输出全空）
- runner_profile 集成测试打点值放大 20 倍，免疫真实子进程收尾耗时波动（py39 在 tox 并行负载下收尾实测 157ms 使 gap 占比超 30% 触发未细分行导致断言 flaky）

### Documentation
- README 精简为快速上手与核心用法，命令参考/配置参考/离线打包/分发指南拆分至 `docs/`（cli/configuration/offline/distribution）

## [0.5.5] - 2026-08-25

### Added
- `fsp b`/`fsp r` `--profile` 增加性能日志落盘与历史对比；剖析支持多次运行统计（`-PR N` 取 wall_ms 中位数实际样本）与 GUI 界面就绪自终止（Qt/tkinter 主循环首帧上屏即打点）
- 启动耗时剖析细分"未细分"段——实测进程创建/收尾/盲区与 C 层初始化，未细分行增加快程序高占比通道
- profile 选项统一 `-P`/`-PO`/`-PC` 短别名，`-PC` 默认输出历次趋势表与中位数统计基准；交叉构建守卫扩展至 Linux 目标
- macOS 目标交叉构建守卫（非 macOS 构建机明确报错拦截），CI 测试矩阵增加 macOS runner
- 新增 Windows embed 标准库 zip 重写精简，默认保守档删纯文档数据，aggressive 档可选剥离大块模块
- 移除 `[tool.fspack.entries]` 配置支持（迁移至 `[project.scripts]`），新增 `-O` 单次离线与 Nuitka winlibs 工具链缓存
- Nuitka 编译跳过 data-dirs 数据资源目录，模板示例项目不再逐一编译；winlibs 缓存识别本地 zip 归档解压替代下载

### Changed
- 参数过多的函数用 dataclass 收敛，profile 链路引入 options 对象

### Fixed
- 根治 Nuitka 编译 pyd 大量损坏——编译中间缓存全量重定向隔离系统位置污染，检测到 MSVC 时跳过 winlibs 预填充，产物损坏过半自动清缓存重试一轮
- Nuitka 编译检测 Win7 重编译版 runtime 并跳过无效编译；Nuitka 与 Win7 重编译版 runtime 互斥配置在构建入口归一化
- `.deb` 架构固定 amd64 与 Linux 目标 runtime 一致，修复 macOS arm64 CI 误标 arm64

## [0.5.4] - 2026-08-24

### Added
- loader 错误提示完善、启动提速与可选 splash 启动画面

### Changed
- 整理代码格式与补充测试用例

### Fixed
- 修复多处标准库 zip 路径格式与 WSL 包管理器/挂载路径检测问题、跨平台 tkinter 加载与 runtime 精简问题

### Performance
- 新增 Linux/macOS 标准库 zip 化，构建期打包 stdlib 加快发行版冷启动

### Build
- 简化 sdist 打包排除规则；pyside2 模板 Python 版本约束调整至 <3.11 并固定 `.python-version`

## [0.5.3] - 2026-08-24

### Added
- `fsp r` 新增 `--profile` 启动耗时剖析汇总（loader/环境准备/import 各阶段对齐表格）
- 剖析汇总表增加占比条形图并细分用户入口执行段

### Performance
- 结合启动剖析优化自身启动，glob/logging 延迟导入并修复剖析锚点

## [0.5.2] - 2026-08-23

### Added
- 新增 `--no-win7-dll` 选项跳过 Win7 兼容 DLL 注入

### Changed
- 入口声明默认使用 `[project.scripts]`，已声明时无需再定义 `[tool.fspack.entries]`

## [0.5.1] - 2026-08-21

### Fixed
- 修复 Python 3.12+ tar 解压跳过安全预检导致恶意条目漏拒

## [0.5.0] - 2026-08-21

### Added
- 支持 Python 3.13t/3.14t 自由线程版本打包（ABI 标签 `cp3XYt`、运行时目录 `python3XYt`、Win7 目标明确报错）

### Removed
- 移除无引用死代码 `_merge_excludes` 与废弃别名 `_templates_root`

### Fixed
- 修复自由线程版本运行时找不到 encodings、依赖下载 `--python-version` 带 t 后缀报错、解析出无 cp3XXt wheel 版本、embed+tkinter 误判 standalone 布局
- doctor 模板复制过滤本地残留（修复 webview_app 构建超时）；Win7 运行时改整套组件同源替换（修复 numpy 导入崩溃）；修复增量同步类型互换崩溃与依赖误报归一化并补齐子进程超时防护；导入名与 PyPI 包名不一致时 missing 依赖误报；多入口安装器 exe 名与构建产物对齐
- 前端构建命令（`pnpm install`/`run build`）改为流式透传输出并增加 600s 超时保护。原实现静默捕获输出且无超时，vite/vue-tsc 构建数分钟无任何显示被误认为卡死，真卡死时无限阻塞；超时后 Windows 用 `taskkill /T /F` 递归终止 `pnpm.CMD → node → vite` 整棵进程树（仅杀直接子进程时孙进程持有管道写端，drain 线程等不到 EOF 永久阻塞），失败与超时均抛含输出尾部的明确错误

### Performance
- SBOM 与体积报告逐包并行化，SHA256 哈希与 stat I/O 释放 GIL 真并行

### Documentation
- 回填 v0.3.0 至 v0.4.15 更新日志

### Tests
- 新增 init 模板冒烟矩阵，全部模板生成后执行 build dry-run 全链路验证

### Build
- 移除覆盖度低的简单示例模板（`cli_helloworld`/`cli_office`/`pygame_cli`），测试改用 `tk_app`（无依赖）与 `web_app`（flask 依赖）等现存模板，同步更新 README 示例清单与集成文档中的模板路径

## [0.4.15] - 2026-08-18

### Added
- `fsp b` 自动识别 web 项目结构并在打包前构建前端，产物仅含前端构建结果、源码不再进入 dist
- 新增 Win7 产物兼容保障——loader exe PE 导入表硬校验与 dist 全量兼容扫描报告；新增 win7 重编译版 `python3XX.dll` 清单驱动下载并集成 `runtime_stage`，Windows 3.12+ 目标自动替换官方 DLL
- `fsp doctor` 新增 Win7 兼容自检项，NSIS 安装包增加 UCRT 缺失检测提示
- 新增 `webview_app` 前后端分离 Web 模板（Vue + Vite + pywebview），并精简模板依赖（移除未使用的 psutil/pyperclip/win10toast 与 hatch 前端构建钩子）

### Changed
- 大模块按职责拆分为子模块——packaging 顶层 runtime/pyc/win7 三家族归组为子包，loader/compile、installer/base、config/parsing、wheels/resolver、doctor/envs 与 doctor/templates 各自拆分，facade 保持导入路径兼容

### Fixed
- 落实全量审查修复约 60 项（PE 导入表错位、缓存误删、stamp 键缺失、网络重试盲区等），包 `__init__` 职责迁移至子模块并保持 facade 兼容
- 字节码预编译用解释器 `-O`/`-OO` 标志替代 `compileall -o`，修复 Python 3.8 报 unrecognized arguments 导致预编译整体跳过
- Nuitka 产物验证区分二进制损坏与依赖缺失，依赖缺失不再误删 `.pyd` 并保留 `.py`
- Nuitka 编译参数改用 `--mode=module` 并显式 `--nofollow-imports`，消除 4.x 下两类警告
- `fsp c` 清理 dist 时长路径删除失败导致残留

### Performance
- Nuitka 构建优先复用构建机 python 并共享 standalone tarball 缓存

### Documentation
- 同步架构文档与迭代记录，清理已完成的 Win7 兼容开发计划文档

### Build
- 调整示例项目配置，修复 CI 无 mingw 环境下 loader 测试失败与 wheel 下载基线测试 mock 签名，统一代码格式化

## [0.4.14] - 2026-08-14

### Added
- `fsp cache` 扩展为多 cache 类型健康检查与清理，覆盖 `~/.fspack/cache/` 下全部 7 个子目录（wheels/embed/standalone/nuitka/loaders/ccache/tkinter）。新增 `--target <name>` 限定单 cache 类型，`--stale` 启用过期文件清理。各扫描器识别三类问题：损坏文件（zip/tar 结构非法、PE 头缺失、空文件，扫描期自动删除）、过期文件（版本不在 `KNOWN_*_VERSIONS` 的旧 zip/tar/子目录，需 `--stale` 显式清理）、孤儿文件（wheels 专用：未被 deps 引用的 wheel）。默认扫描全部 cache 类型，逐个渲染详细报告

### Fixed
- loader 缓存健康检查在非 Windows 平台漏检损坏 exe

## [0.4.13] - 2026-08-13

### Fixed
- 修复应用清单版本号格式错误

## [0.4.12] - 2026-08-13

### Fixed
- loader 资源编译修复——补全 Windows 资源脚本中 StringFileInfo 的 END 配对，资源编译失败时跳过缓存写入

## [0.4.11] - 2026-08-13

### Documentation
- 新增安全与分发章节

## [0.4.10] - 2026-08-13

### Added
- Windows loader exe 自动嵌入 PE 资源段（VS_VERSIONINFO + application manifest），降低 Defender 等杀软启发式误报。版本信息从 `pyproject.toml` 的 `[project].description` 与 `[project].authors[0].name` 提取填充 CompanyName/FileDescription/ProductName 等字段；manifest 声明 asInvoker、PerMonitorV2 DPI 感知、Win7-11 supportedOS；资源段变化纳入 loader 缓存键触发重编。README 新增「安全与分发」章节，补充代码签名（signtool）使用与误报申诉指引

### Changed
- 重构资源编译逻辑，统一资源编译入口与测试用例，调整导入顺序并替换内置 xml 转义实现

## [0.4.9] - 2026-08-13

### Changed
- 调整 Qt DLL 加载的环境变量设置逻辑

### Build
- 移除未使用的 pytest-asyncio 依赖

## [0.4.8] - 2026-08-12

### Added
- wheel 下载实时速度显示——单包下载流式输出 pip 进度条，`_DownloadMonitor` 监控 `cache_dir` 文件大小变化显示实时下载速度

### Fixed
- 单包下载加事件日志，避免静默下载被误判为卡住

## [0.4.7] - 2026-08-12

### Fixed
- 清理 data-dirs 下 compileall 生成的 `__pycache__`

### Performance
- 并行化 pyc 编译与 SBOM/manifest 生成，修复 tracemalloc 内存峰值采集 bug

## [0.4.6] - 2026-08-12

### Changed
- 模板加载增加缓存文件与目录的跳过过滤

### Fixed
- 消除命令因未捕获异常抛出原始 traceback 的严重缺陷
- 完善配置和源码文件读取的错误处理

## [0.4.5] - 2026-08-12

### Fixed
- 模板加载遇非 UTF-8 文件跳过而非崩溃

## [0.4.4] - 2026-08-12

### Added
- 新增 `manifest` 子命令，init/doctor 子命令拆分与配置缓存优化

### Changed
- 整合项目代码与包结构，doctor/analyzer 子包化并抽取公用工具
- 数据驱动整合 6 个 CLI 声明文件为 2 个

### Performance
- 优化依赖分析与缓存写入的性能与内存占用

### Build
- sdist 隐藏文件改为 `.*` 全局排除 + 三白名单 force-include

## [0.4.3] - 2026-08-11

### Added
- `data-dirs` 配置支持排除数据资源目录的依赖扫描和指纹计算

### Changed
- 模板系统重构为文件模板加载机制，消除 registry.py 硬编码，统一模板数据结构与加载逻辑

### Fixed
- PySide2 模板限制 Python<3.10，避免 3.10+ 无 wheel 导致下载失败
- tkinter 打包检测缓存损坏并自动重建

## [0.4.2] - 2026-08-11

### Added
- 新增前后端分离 Web 打包功能（`AppType.WEB` + `web-static-dirs` 配置 + 项目模板）

### Changed
- 删除 `RuntimeDownloader.ensure` 死代码方法

### Fixed
- 修正前后端分离模板的静态资源目录配置

## [0.4.1] - 2026-08-11

### Added
- 新增 `data-dirs` 配置以保留数据资源目录

## [0.4.0] - 2026-08-11

### Added
- 多入口默认入口选择改为 GUI 优先、同类型按字母排序

### Changed
- site-packages 平铺到 `dist/site-packages`，与 runtime 平级

### Fixed
- 修复 `_validate_tar_member` 误拒 terminfo 合法别名链接导致 Linux 打包失败
- 修复 `.gitignore` 的 `wheels/` 规则误匹配 `src/fspack/packaging/wheels/` 子包导致 PyPI 发布包缺失 wheels 模块

## [0.3.26] - 2026-08-07

### Changed
- 预编译拆分为两次 `compileall` 调用适配不同优化级别，拆分 `_precompile_pyc` 并新增 stamp 键逻辑测试

### Fixed
- 豁免 `numpy/_core/tests/_natype.py` 与 `_locales.py` 不被嵌套 tests 规则剥离，修复 scipy 项目打包后 `import scipy` 触发 numpy.testing 导入失败
- 修复 python-build-standalone tarball 相对路径符号链接被误拒

## [0.3.25] - 2026-08-07

### Changed
- 修复 QML 项目 SVG 与控件加载失败问题

## [0.3.24] - 2026-08-07

### Fixed
- 修复 QML 项目 SVG 加载失败，自动绑定 QtSvg 依赖并补全 Widgets 强制保留逻辑

## [0.3.23] - 2026-08-07

### Fixed
- slim): QML 项目自动绑定 QtSvg 支持。QML 无 `import QtSvg` 语法但 `Image { source: "*.svg" }` 通过 imageformats 插件加载 SVG，fspack 检测到 `Qml` 在闭包中时自动加入 `Svg` 子模块，使 `Qt5Svg.dll`/`Qt6Svg.dll` 与 `plugins/imageformats/qsvg.dll` 都保留，无需用户显式声明；非 QML 项目不用 SVG 时剥离 `qsvg.dll` 与 `Qt5Svg.dll`，消除"插件保留但依赖 DLL 被剥离"的矛盾

### Build
- 默认镜像源切换至阿里云

## [0.3.22] - 2026-08-07

### Added
- 新增 `fsp cache` 子命令与缓存健康检查工具
- wheel 下载 uv 加速，uv 可用时优先用 `uv pip download` 替代 pip download
- 构建中断恢复——`--auto-clean` 自动清理 dist 半成品，`.build_failed` 记录失败信息
- Nuitka 编译并行化与健壮性基础修复
- 多入口 loader 并行编译，`ThreadPoolExecutor` 并行编译 entry loader，共享 `TemporaryDirectory` 每入口独立子目录
- AST 调优、冷启动惰性化、安全 extract、编译验证增强、依赖分析容错
- `compare_benchmark` 支持按基线类别分组对比，不同类别设不同退化阈值

### Tests
- 新增打包速度、entry wrapper 启动、wheel 下载、Nuitka 编译等性能基线测试

## [0.3.21] - 2026-08-04

### Added
- `fsp init` 新增 `--python-version` 参数与 Win7 fastapi 守卫

### Performance
- 延迟 console/profile 导入，`import fspack.builder` 84ms→56ms

### Build
- 放宽 benchmark gate systemic 检测阈值，修复机器抖动误阻断

## [0.3.20] - 2026-08-02

### Performance
- 延迟导入重模块与进度模块，优化 builder 热路径加载性能

## [0.3.19] - 2026-08-02

### Performance
- CLI 启动懒加载与结构解耦优化，`import fspack.cli` 提速 67%

### Documentation
- 更新文档特性说明与排版，批量移除代码注释中的迭代版本标记

## [0.3.18] - 2026-08-02

### Added
- 安全加固——依赖哈希校验、SBOM 生成、Windows/Linux 代码签名
- 新增启动时间优化，entry wrapper 注入 lazy-import 钩子与 `path_importer_cache` 预填充

### Changed
- packaging 模块按职责拆分为 nuitka/wheels/installer/loader/pipeline 五个子包，`cli_doctor.py`/`analyzer.py`/`slim/qt.py` 拆分为 facade + 职责子模块
- 抽取 site-packages 路径查找与包名规范化共性到 `site_packages.py`，修复 RECORD 路径含逗号时解析错位的潜在 BUG

### Fixed
- 修复 `_EXCLUDED_DIRS` 缺少 `.uv-cache`/`node_modules`/`.pyrefly_cache`/`htmlcov` 导致第三方包源码被误扫描

### Tests
- 补全性能基线矩阵，新增 Nuitka ensure_env 与 wheel 缓存命中基线测试

### Build
- `fsp doctor` 新增别名 `d`，更新 benchmark 基线快照

## [0.3.17] - 2026-07-29

### Fixed
- extras 信息在构建与打包汇总表中体现

### Performance
- 优化打包性能与内存使用，增强信息提示

## [0.3.16] - 2026-07-29

### Build
- benchmark gate 新增系统性退化检测，机器负载波动不阻断 CI

## [0.3.15] - 2026-07-29

### Added
- 新增 `[project.optional-dependencies]` 可选依赖分组支持（PEP 621）。`fsp b`/`fsp p` 新增 `--extra <name>` CLI 参数（可多次指定）启用分组，等价 `pip install pkg[extra]` 语义；`[tool.fspack] extras` 配置默认启用分组；CLI `--extra` 完全覆盖配置默认（集合语义，非合并）；自引用 `my-pkg[extra]` 递归展开（含循环保护），第三方 `pkg[extra]` 原样透传 pip；扩展后依赖纳入依赖分析缓存键，extras 变化触发缓存失效；未知分组名报错并列出可选分组

### Fixed
- matplotlib 模板显式 import tkinter 与 TkAgg 后端，修复打包后 `plt.show` 报 FigureCanvasAgg 非交互错误

### Build
- benchmark gate 对比策略从「与上一次基线对比」改为「与历史最佳基准对比」。新增 `scripts/compare_benchmark.py` 扫描 `.benchmarks/` 下所有历史 JSON，按测试名找最小 median 作为最佳基准，当前运行与最佳对比，median 超过最佳 25% 视为退化（exit 1）。与上一次基线对比相比，最佳基准过滤了 GitHub Actions 共享机器性能波动导致的慢运行，减少误报

## [0.3.14] - 2026-07-29

### Fixed
- `fsp init` 模板 `requires-python` 增加 Python 上限版本约束 `<3.12`（PySide2 模板保持已有的 `<3.11` 不变），避免生成的项目在 3.12+ 环境因依赖兼容性问题无法安装

### Build
- `pyproject.toml` 移除 templates 文件排除规则

## [0.3.13] - 2026-07-29

### Fixed
- NSIS 卸载旧版不生效，用 `_?=` 参数让 ExecWait 等待卸载真正完成

## [0.3.12] - 2026-07-29

### Added
- NSIS 安装包支持升级安装，`.onInit` 检测注册表已安装版本；同版本直接覆盖不打扰，不同版本弹出对话框询问"是否先卸载再安装"，确认后静默调用旧版 `uninstall.exe /S _?=$INSTDIR` 等待真正卸载完成再继续（`_?=` 参数阻止卸载器自我复制到 `%TEMP%`，否则 `ExecWait` 不等待）；`InstallDirRegKey` 读取上次安装路径作为默认目录，避免重复选择

## [0.3.11] - 2026-07-29

### Added
- 支持 `[project.scripts]` 入口识别与 flat/src layout 自动识别
- `doctor --bench` 基准增强——历史基准持久化与横向对比、历史扁平化存储、应用调用响应速度统计、基准机器信息匿名化

### Tests
- 修复 Windows 无符号链接权限与 Rich Table 窄终端换行导致的测试失败，补充 `[project.scripts]` 入口识别典型场景测试

## [0.3.10] - 2026-07-29

### Added
- 新增 `fsp doctor` 环境诊断子命令，整合 examples 为 assets/templates 并支持 `--test` 模板可调用性验证与 `--bench` 基准测试
- 新增 `fsp init` 命令与 22 个项目模板
- 新增 macOS 平台 runtime 与 loader 支持，及 `.pkg`/`.dmg`/codesign 安装包生成
- `fsp b` 新增 `--dry-run` 预览模式、体积报告、`--log-file` 日志持久化（text/json 双格式）与 `--profile` 耗时分析报告
- 离线环境支持——`FSPACK_CACHE_DIR`/`FSPACK_OFFLINE` 环境变量、下载层 fail-fast 与 wheel 本地搜索增强
- 新增二进制依赖分析与 QML 依赖扫描，补全 Qt 运行时依赖
- 新增 standalone runtime 精简阶段，Linux 打包体积减少约 100MB

### Changed
- 拆分 `wheel_pip.py`/`pipeline.py`/`nuitka_compile.py` 等大模块为职责单一的模块，重构模板加载与 cli_doctor 运行验证逻辑

### Removed
- 抽离 CI 兼容逻辑到 `_compat` 模块，移除始终失效的 `inject_mingw_runtime_dlls` 函数

### Fixed
- 修复 tk app 打包后 `_tkinter` ImportError
- 修复顶层模式 `runpy.run_path` 下本地绝对导入失败
- 修复 PySide2 QML 打包后运行错误并约束 Python 版本
- 并行下载多包 sdist 回退合并所有失败包 stderr
- 兼容旧版 Python 的 tomllib 导入，修复多入口模板 doctor 运行验证跳过问题

### Performance
- `ProjectInfo.from_dir` 增加 lru_cache 缓存，避免构建流程内重复解析

### Documentation
- README 重构为使用导向并添加 doctor 命令说明，技术细节移到 `docs/dev/architecture.rst`

### Tests
- 补充 dep_analyzer 单元测试至 74 个、Linux 平台离线集成测试与 py313 pygame conway CI 测试

### Build
- CI 三 job 增强（Windows 矩阵 + slow-e2e cron + benchmark 门禁），actions 升级 v5/v6 消除 Node.js 20 警告，benchmark 退化门禁改为监控模式
- 删除废弃的 pyqt5_cli_pyall 模板与 GitHub Actions 工作流模板，简化 PyQt/PySide 模板配置

## [0.3.9] - 2026-07-28

### Fixed
- icon 转换使用 `bitmap_format=png` 保留完整 8-bit alpha 通道

### Build
- sdist 排除 `.benchmarks`/`.github`/`.trae` 等 11 项开发内部目录，新增项目 favicon.ico 资源

## [0.3.8] - 2026-07-27

### Added
- 新增 `--recursive`/`-R` 递归打包模式，`fsp b -R [project]`/`fsp p -R [project]` 递归扫描 project 目录下所有含 `pyproject.toml` 的子项目依次构建/打包；跳过 `.venv`/`dist`/`build`/`.git` 等开发期目录；单项目失败不中断后续项目，最后汇总成功/失败列表并通过退出码（0=全部成功，1=有失败）传播结果，便于 CI 检测

### Performance
- `analyzer.source_fingerprint` 哈希算法从 SHA-256 改为 BLAKE2b（digest_size=32，输出 64 hex 字符与原一致），CPython 实现略快 10-20%
- `analyzer._local_packages` 用 `os.scandir` 替代 `Path.iterdir`，`DirEntry.is_file`/`is_dir` 复用枚举时的 stat 缓存减少系统调用
- `analyzer._parse_serial`/`_parse_file_worker` 用 `Path.read_bytes()` + `ast.parse(bytes)` 替代 `read_text(encoding="utf-8")` + `ast.parse(str)`，`ast.parse` 内部 C 解码快于 Python 层 `.decode`，50 文件场景 `analyze_dependencies` 提速约 14%

### Build
- 新增 py313 康威生命游戏示例，清理旧示例文件

## [0.3.7] - 2026-07-27

### Added
- 新增 scikit-learn 精简规则，剥离 datasets/descr/ 描述文件与 datasets/images/ 示例图片（保留 data/ 运行时必需），fit/predict/transform 等算法 API 不受影响
- 新增 pyarrow 精简规则，剥离 includes/ C++ 头文件与 Cython 定义目录（.pxd 文件需本 spec 覆盖，.h 已由 STRIP_EXTS 剥离），顶层 C 扩展（lib.pyd 等）始终保留

### Changed
- 嵌套 tests 目录剥离提升到 `SlimSpec.NESTED_TEST_DIRS` 基类属性，所有走兜底的库（pandas/scikit-learn 等）无需专门 spec 即可自动剥离 `pkg/sub/tests/` 三级嵌套测试目录；`testing`（单数，numpy 公共 API）不受影响
- 拆分 `wheels.py` 与 `slim/base.py` 为职责单一的模块，完成剩余模块拆分与代码质量优化

### Performance
- `.pyi` 类型存根文件纳入 `STRIP_EXTS` 统一剥离（mypy/pyrefly 等类型检查工具用，应用运行时不需要），所有 spec 共享，无需专门处理；从 `SUBMODULE_EXTS` 移除避免按子模块选择性保留

### Documentation
- 同步架构文档与模块索引

### Tests
- 新增 4 个端到端 slow 测试覆盖 PySide2 QML、Nuitka 编译与 slim-include 规则

## [0.3.6] - 2026-07-27

### Added
- 新增 `[tool.fspack] slim-include`/`slim-exclude` wheel 精简用户自定义规则，支持 fnmatch glob 模式强制保留/剥离特定文件；优先级 `slim-include` > `slim-exclude` > spec 自动分类；用于覆盖 AST 闭包误判、强制剥离 `opengl32sw.dll`/`translations` 等不需要的文件
- 构建汇总表新增"节省"列，wheel 精简与标准库精简阶段累计剥离字节数直观显示（如 "45.2MB"），无需翻阅逐 wheel 日志；无剥离时显示 "-" 避免误导
- wheel 精简统计日志，解压完成后输出"剥离 N 个文件，节省 X.YMB / Y.YMB (Z%)"，便于评估精简效果

### Changed
- 抽离 SlimRules 共用类，合并三个相似解析函数

### Fixed
- slim): 修复 PySide6 6.6+ 拆分 wheel（pyside6_essentials/addons）全量解压问题；`_detect_top_pkg` 回退匹配使 QtSlimSpec 识别拆分 wheel 的 `PySide6` 顶层目录，共享主包 keep_subs；补全 WebEngineCore/WebEngineWidgets 的 Quick/QuickWidgets/PrintSupport 依赖与 Quick 的 OpenGL/QmlMeta 依赖（dumpbin 验证 C 层 DLL 导入表）
- 补全 Quick 闭包的 Qt6OpenGL/Qt6QmlMeta 依赖与 WebEngine 闭包的 C 层 DLL 依赖

### Documentation
- 完善 wheel 精简用户规则文档与代码注释

## [0.3.5] - 2026-07-26

### Build
- 切换到 Python 3.11，支持 Win7

## [0.3.4] - 2026-07-26

### Fixed
- Nuitka 编译后 Win7 无法运行，注入 MinGW 运行时 DLL 并限制 `_WIN32_WINNT=0x0601`

### Build
- 更新 fspack 依赖到 0.3.3 并移除 nuitka/ccache 配置

## [0.3.3] - 2026-07-26

### Added
- Qt 库精简智能识别 FFmpeg/QML ABI/opengl32sw/lib/cmake/metatypes/QtAsyncio 等可剥离资源

### Fixed
- 修复 standalone python 缺 Win7 兼容 DLL 导致 fspack 自身打包后在 Win7 上无法运行 nuitka 编译

## [0.3.2] - 2026-07-26

### Added
- 新增 `--extra-index-url`/`--find-links` 私有包源支持，可多次指定；与 `[tool.fspack] extra-index-urls`/`find-links` 配置合并（CLI 追加在后、去重保留首次出现），透传给 pip/uv 的 `--extra-index-url`/`--find-links`；私有包源纳入依赖解析缓存键，切换源后强制重新解析；sdist 回退路径（`pip wheel`）同步透传私有包源
- 新增 `nuitka_packages` 配置项与 `--nuitka-pkg` CLI 标志，支持手动指定第三方依赖用 Nuitka 编译

### Fixed
- Nuitka 编译稳定性修复——启用 `.pyd` 可加载性验证防止 zig 编译损坏产物、避免 4.x ziglang 交互式下载阻塞构建、修复编译后访问违例与 `.build` 残留
- 修复 ccache 反复下载，Windows zip 解压后迁移子目录可执行文件到根
- `pyc_strip` 删除 `.py` 前迁移 `.pyc` 到 legacy 布局，修复 ModuleNotFoundError
- 打包时排除 `.dep_cache.json`/`.nuitka_compile_stamp`/`.pyc_stamp`/`*.build` 等构建中间文件
- 入口包装器在 GUI 子系统下用 `os.devnull` 替代 None 标准流
- slim 模块名提取用 `split('.')[0]` 替代 `Path.stem`，避免 ABI 标签导致 C 扩展误剥离
- subprocess 调用统一用 UTF-8 解码，避免中文 Windows GBK 解码失败
- `_satisfies` 支持 PEP 440 通配符前缀匹配 `==3.12.*`

### Build
- 修复 release 工作流三处失败——`gh release create` 幂等处理重打 tag、Install NSIS 步骤写入 `GITHUB_PATH`、release job 显式指定 `GH_REPO`
- `pyproject.toml` 增加 Nuitka 打包依赖白名单
- 新增 Python 3.14 complex CLI 示例项目，示例项目增加 Python 版本标识覆盖多版本场景

## [0.3.1] - 2026-07-26

### Added
- 新增 `[tool.fspack]` 配置支持，可声明 `exclude` 排除目录与 `nuitka`/`pyc_strip`/`no_site`/`pyc_optimize` 等构建默认值
- 新增 `ccache` 配置项与 `--ccache` CLI 标志，加速 Nuitka 重复编译
- Nuitka 环境就绪失败时回退到 `.pyc` 模式，避免中断构建

### Changed
- 引入 BuildContext 聚合阶段函数上下文，按职责拆分大函数（最大函数从 260 行降到 91 行）

### Fixed
- `fsp p` 透传 `[tool.fspack]` 构建默认值到 `build()`，修复 nuitka 等配置不生效
- `pyc_strip` 保留入口 `.py` 文件，修复 Nuitka 打包后 `runpy.run_module` ImportError
- 修复 Windows CI 上 RichHandler 输出中文日志时 UnicodeEncodeError

### Performance
- `fsp p` 默认复用已就绪 dist，避免 `fsp b` 后重复构建
- Nuitka 编译跳过 `__init__.py`，避免无收益的 subprocess 开销

### Build
- 测试 mock makensis 调用修复 Linux CI 无 NSIS 时 4 个测试失败，自身打包排除 templates 目录

## [0.3.0] - 2026-07-26

### Added
- 新增 `--nuitka` 编译模式，用户源码编译为 .pyd 本机执行（速度提升 30-50%）；按 Python 版本锁定 Nuitka 版本（3.8/3.9→2.5.1，3.10+→4.1.3），自动装到本地缓存 `~/.fspack/cache/nuitka/` 不污染 dist/runtime；Windows 用缓存的 standalone python 运行编译，避免 embed python 触发 reExecute fork bomb；入口文件保留 .py 兼容 `runpy.run_path()`；stamp 缓存命中跳过整个阶段；缺 pip 时 ensurepip/uv 两轮自救
- 新增 `--pyc-optimize` 字节码优化级别与 `--no-site` 禁用 site.py 加载选项
- QtWebEngine 资源按需保留（.debug.pak 无条件剥离，icudtl.dat/QtWebEngineProcess 按 WebEngine 使用情况保留）
- 打包阶段（生成 NSIS 脚本/编译安装包）纳入 BuildTracker 汇总表统计
- pyside2-qml-dashboard): 新增 WSL 管理仪表盘 QML 示例项目

### Changed
- 重构依赖检测与版本选择逻辑，修复镜像与命名问题

### Removed
- 封装 BuildOptions 聚合 build 开关参数，移除 commands/ 目录薄包装层

### Fixed
- Nuitka 编译用心跳线程与流式输出显示进度，避免长时间无输出被误认为卡死；`--jobs=1` 限制 C 编译并行度
- `tarfile.extractall` 加 PEP 706 `filter="data"` 过滤器（Python 3.12+），消除 DeprecationWarning 并阻止路径穿越（runtime.py 与 nuitka.py 两处）
- test): Linux e2e 测试增加平台跳过条件，Windows 上的 mingw gcc 缺 `dlfcn.h` 无法交叉编译 Linux loader
- 转义 CLI help 字符串中的 `%` 避免 argparse 格式化崩溃

## [0.2.6] - 2026-07-24

### Fixed
- linux): wrapper 显式添加 site-packages 到 sys.path
- ci): CI 环境下禁用 rich legacy_windows 渲染

## [0.2.5] - 2026-07-24

### Fixed
- ci): 修复 CI 自打包三处失败

### Build
- 更新 fspack 依赖版本到 0.2.4

## [0.2.4] - 2026-07-24

### Fixed
- ci): release.yml 在 uv sync 后显式安装 pip，修复 fspack download_wheels 失败

### Build
- 更新 fspack 依赖包版本到 0.2.3

## [0.2.3] - 2026-07-24

### Changed
- 删除 slim/__init__.py 中无用的 import zipfile 及相关注释

### Documentation
- README 与 integration.md 补充 fspack 自身原生平台打包发布流程说明

### Build
- release.yml 增加 Windows/Linux 原生平台自打包 job，发布构建版到 GitHub Release
- 同步 .python-version 至 3.13 并更新 uv.lock

## [0.2.2] - 2026-07-24

### Added
- 发行包文件名 Python 版本标签使用完整版本号（如 py3.13.14）而非 major.minor

### Fixed
- 修复 --py-version 传短版本号（如 3.13）时未映射到完整版本导致下载 404
- 修复 .python-version 文件为 UTF-16 编码时解码失败的问题
- 安装包文件名使用与构建一致的 Python 版本

### Performance
- 优化 find_favicon 性能并补充解析图标阶段追踪

### Build
- 更新 3.13 embed 版本映射为 3.13.14，升级 Python 版本到 3.13

## [0.2.1] - 2026-07-24

### Fixed
- 修复 CI Linux 上交叉构建守卫导致预编译测试失败

### Performance
- 重复构建增量优化——source_fingerprint os.walk 剪枝、预编译 stamp 缓存、copy_source 跳过未改动文件、保留 __pycache__、分析依赖缓存

### Build
- python): 调整 Python 版本要求为 3.11

## [0.2.0] - 2026-07-24

### Added
- 新增标准库精简与字节码预编译阶段，构建汇总体现精简解压
- 新增 fsp p --format 选项，支持 zip 跨平台便携包与多格式发行包调度
- 注入 Win7 兼容 DLL 支持 Python 3.9+ 在 Win7 上运行
- 新增 favicon 自动搜索与多格式图片 icon 支持
- KNOWN_EMBED_VERSIONS 新增 3.14 映射，发行包文件名体现 Python 版本与 slim 精简标识

### Changed
- 清理 packaging/__init__ 死代码，find_favicon 改用 os.walk 浅层目录优先

### Fixed
- C loader 改用 SetDllDirectoryW/LoadLibraryExW 修复 Win7 上 DLL 搜索路径问题
- 修复 .python-version=3.13 解析为短版本号致 embed 下载 404

### Build
- 默认镜像源切换至清华源，更新 Python 版本要求与开发依赖分组

## [0.1.9] - 2026-07-23

### Changed
- analyzer): 新增开发期目录排除规则，添加对应测试

## [0.1.8] - 2026-07-23

### Added
- 新增 tkinter 内置库打包，从 python-build-standalone Windows 构建提取 tkinter 组件，并新增 tk_app 示例验证
- 新增 numpy/lxml、matplotlib/scipy 等大型库精简规则与可复用分类辅助
- 默认精简规则剥离 examples/docs/tests 等非必要子目录，精简 dist-info 元数据与 .h/.cpp/.lib/.pdb/.pyc/.exe 等扩展名
- 精简 dist/src 复制内容，剥离开发期元数据/工具配置/凭证/文档/测试代码；installer 文件名加入版本号

### Changed
- 打包过程模块抽象为 packaging 包，提取 RuntimeDownloader/LoaderCompiler/Installer 基类；整合 mirror/wheel_cache/project 模块消除循环依赖；优化 PySide2/6 依赖自动闭包逻辑

### Fixed
- 修复 embed python 3.8 typing_extensions 崩溃、matplotlib ft2font C 扩展误剥离、sci_scipy ModuleNotFoundError、PySide2 qml 目录误保留、slim spec 注册顺序依赖等多个问题
- NSIS 安装包排除 uv build 产物、loader 缓存命中不再创建空目录、修复示例代码 bug

### Performance
- 惰性策略优化——CLI 按需导入 command、合并 AST 遍历与 zip 打开

### Tests
- 为 cli_complex/cli_office/pygame_conway/pygame_gktetris 补充 slow 端到端测试

### Build
- 修复 ruff/pyrefly 配置漂移，批量更新项目配置与文档

## [0.1.7] - 2026-07-22

### Added
- NSIS 安装包默认为所有应用类型生成桌面快捷方式与开始菜单程序快捷方式
- NSIS 安装包新增添加/删除程序注册表条目与开始菜单卸载快捷方式
- clean 清理 dist 时保留 installer.nsi 便于改代码后重新打包分发
- slim 改进 Qt 库白名单精简策略，按子模块动态扩展并自动计算 C 层依赖闭包

### Documentation
- 完成 req-19 简化策略收尾，新增 iter-19 迭代记录并归档需求

### Build
- 增加自身打包配置

## [0.1.6] - 2026-07-22

### Added
- 用 uv pip compile 在线解析依赖图，避免 pip resolution-too-deep
- 添加 pip 下载过程实时流式输出可视化

### Fixed
- 修复 src-layout 项目入口包装器无法识别包模式的问题
- uv 路径加 sdist 回退，处理无 wheel 的包（如 win-unicode-console），重试用 -i index 而非 --no-index
- 修复 _stream_subprocess 在 bufsize=0 时 stderr 无 read1 方法导致崩溃

## [0.1.5] - 2026-07-22

### Fixed
- 修复依赖下载时 python_version 环境标记未过滤和无 wheel 包无法下载的问题

## [0.1.4] - 2026-07-22

### Fixed
- cli_office): 改进 PDF 文件生成的错误处理

### Build
- vscode): 新增 Python 格式化器与保存动作配置
- 将 fspack 依赖版本更新至 0.1.3

## [0.1.3] - 2026-07-15

### Added
- 实现 exe 图标自定义功能，支持 CLI 指定与配置文件配置
- 新增入口包装器，支持 Qt 插件路径与相对导入，添加默认应用图标

### Documentation
- 修复 README 中仓库链接的下划线错误

### Tests
- 新增 multi_entry slow 端到端测试，完善 release-pack.yml 多入口支持

### Build
- 调整 lint 配置与示例代码，整理代码格式与清理冗余文件，更新 copier 模板版本到 v0.8.5

## [0.1.2] - 2026-07-15

### Build
- 维护性版本发布，仅更新 uv.lock 依赖锁文件

## [0.1.1] - 2026-07-15

### Added
- 新增单项目多入口打包功能，支持 cli/gui/web 混合类型
- 依赖解析缓存跳过 pip 调用，wheel 下载优先 --no-index 本地缓存解析，拆分下载与解压 stage
- 添加构建进度跟踪与可视化功能，添加复杂 cli 示例项目

### Changed
- dataclass 工厂方法下沉为 from_* 类方法，wheel 缓存移至 ~/.fspack/cache/wheels 支持跨项目复用

### Documentation
- 新增 CI/CD 集成指南与可复用 workflow 模板

### Build
- pyproject): 新增 fsp 作为 fspack 的别名命令

## [0.1.0] - 2026-07-12

### Added
- 实现 fspack P1 CLI 与 C loader 垂直切片，新增 fsp p 子命令生成 NSIS 安装包（P2）
- 新增 P3 Linux 平台支持（python-build-standalone + gcc loader）
- 新增 5 类典型示例端到端验证并修复 _pth 位置与镜像源（P5）
- 新增 Linux 安装包支持 .deb + tar.gz 便携包（P7）
- wheel 缓存复用，按 uv→pip→fspack 缓存→下载优先级获取依赖
- 精简打包按子模块 import 选择性解压 wheel，Qt5 原生 DLL 归 shared 避免运行时加载失败
- Python 版本自动解析（.python-version + requires-python），引入 rich 彩色进度显示

### Fixed
- 修复 Linux loader 运行崩溃、pygame SysFont Windows 崩溃、wheel 缓存重复下载等多个问题

### Documentation
- 重写 README 突出 fspack 打包 CLI 核心功能，文档化 embed python 不含 tkinter 的 Windows 打包限制

### Build
- 调整 ruff、pyrefly 和 bumpversion 排除路径，更新 tox 命令和新增 pypi 发布任务
