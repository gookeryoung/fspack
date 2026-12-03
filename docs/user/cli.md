# CLI 参考

**谁该看**：已经知道要做什么、只差精确命令与选项的人。第一次用请先走 [从零到安装包](getting-started.md)。
**读完你能**：查到任意命令的任意选项、输出契约与退出码语义。

每条命令都有一个字母别名，日常用别名即可：`b`=build、`r`=run、`p`=package、`c`=clean、`i`=init、`d`=doctor、`m`=manifest。

## 我该用哪个命令

| 我想… | 用 | 备注 |
|--------|----|------|
| 把项目打成可执行文件 | `fsp b` | 最常用；先 `fsp b --dry-run` 看计划 |
| 从零建一个能打包的项目 | `fsp init` | 18 个模板，`fsp i --list` 查看 |
| 确认环境能不能打包 | `fsp doctor` | 缺编译器/NSIS 会给出安装命令 |
| 验证刚打出来的程序 | `fsp run` | 跑不起来加 `--debug` |
| 生成安装包 | `fsp package` | Windows NSIS / Linux deb+tar.gz / macOS pkg+dmg |
| 清空 `dist/` 重来 | `fsp clean` | — |
| 把打包接进 CI | `fsp b --frozen` + `fsp verify` | 锁文件校验 + 产物架构校验 |
| 排查磁盘上的缓存问题 | `fsp cache status` | 损坏文件扫描期自动删除 |
| 对比两次构建的产物差异 | `fsp manifest diff` | `--exit-code` 可做 CI 门禁 |
| 出问题不知道从哪下手 | [故障排查](troubleshooting.md) | 按症状索引 |

本页结构：全局选项 → 命令速查 → 逐命令详解（每个命令先给「常用选项」，再给完整选项表）。

## 全局选项

| 选项 | 说明 |
|------|------|
| `-V/--version` | 显示版本 |
| `-v/--verbose` | 开启 DEBUG 日志（完整路径、外部工具原始输出 `[pip]`/`[loader]`、每文件编译日志） |
| `-q/--quiet` | 静默模式：抑制步骤/阶段骨架/成功/警告与进度条，只保留错误与 `RESULT` 行 |
| `--json` | 在 stdout 输出单行 JSON 结果信封；人读进度全部改走 stderr |

全局选项需放在子命令之前：`fsp --json b .`、`fsp -q b .`；`-v/--verbose` 例外，
位置无关，`fsp -v b .` 与 `fsp b . -v` 等价（写在多处也只会是开启状态）。

默认输出只保留阶段级信息：

- 「已缓存且 hash 匹配 / 已存在，跳过 / 缓存命中，跳过 pip 调用」这类
  「按预期没做事」的日志降到 DEBUG，不占默认输出行；逐 wheel 的解压/精简/
  下载明细同样降到 DEBUG，汇总数字由阶段完成行与汇总表承担；
- 仍然保留的日志里的绝对路径按显示宽度中间省略为单行（CJK 按 2 列计算，
  保留盘符与文件名），`-v` 展开完整路径；被截断的完整路径同时以 DEBUG 记录，
  因此 CI 不传 `-v` 时默认写出的日志文件里仍是完整路径；
- 并行 `pip download` （含 uv 后端）与 loader 的 gcc/windres 输出被捕获后以
  `[pip]` / `[loader]` 前缀转发到 DEBUG：默认不显示，`-v` 与 CI 默认写出的
  日志文件里完整可见。
- 日志行前缀固定为 6 列级别标记（`DEBUG` / `INFO ` / `WARN ` / `ERROR`）加
  一个空格，正文从第 7 列开始，续行缩进与正文首列严格对齐；默认不显示时间戳
  （阶段行自带耗时），`-v` 才补 `HH:MM:SS` 便于给外部工具输出对时序。
- 放不下的路径按目录段折行，续行对齐且不劈开文件名；重定向/CI 环境下 rich
  自动去掉 ANSI，级别仍由文本标记表达，`build.log` 为纯文本。

### `--json` 信封边界

**输出信封**：`build`(b)、`package`(p)、`clean`(c)、`init`(i)、`doctor`(d)、`verify`。

**不输出信封**：`run`(r)、`manifest`(m)、`cache`。这些命令自身的主输出占用 stdout
（被运行程序的 stdout、`manifest diff` 的差异文本、缓存状态列表），再加信封会破坏其
既有输出契约。

信封 schema（单行、UTF-8、不换行）：

```json
{"ok": true, "command": "build", "version": "0.6.14", "data": {"project": "F:\\proj", "dist_dir": "F:\\proj\\dist"}, "error": null}
{"ok": false, "command": "build", "version": "0.6.14", "data": null, "error": {"type": "DependencyError", "message": "wheel 下载失败: ..."}}
```

- `data` 仅在成功时非空；`build`/`package` 含 `project` 与 `dist_dir`，其余命令含 `project`；
- `error` 仅在失败时非空，`type` 为异常类名（子命令显式退出时为 `ExecutionError`）；
- 退出码语义不变：成功 0，领域错误 2，`verify` 等命令沿用原有退出码；
- `--json` 下所有人类可读输出（阶段骨架、日志、`RESULT`、错误）都在 stderr。

命令速查：

| 命令 | 别名 | 说明 |
|------|------|------|
| `fsp build` | `fsp b` | 打包项目，生成可执行文件与运行时 |
| `fsp run` | `fsp r` | 运行已打包项目（Linux 原生，`.exe` 自动用 wine） |
| `fsp clean` | `fsp c` | 清理 dist/ 目录 |
| `fsp package` | `fsp p` | 生成安装包（Windows NSIS / Linux .deb + tar.gz / macOS pkg + dmg） |
| `fsp init` | `fsp i` | 从模板创建新项目（18 个模板可选） |
| `fsp doctor` | `fsp d` | 环境诊断：检查打包工具可用性与配置 |
| `fsp manifest` | `fsp m` | 产物清单生成与差异对比（generate/diff） |
| `fsp cache` | — | 缓存健康检查与清理（损坏/过期/孤儿文件） |
| `fsp verify` | — | 校验产物二进制格式与目标架构（PE/ELF/Mach-O） |

## fsp build

```text
fsp b [project] [--mirror <name>] [--py-version <ver>] [--target <platform>]
              [--keep-module <mod>] [--icon <path>] [--no-stdlib-trim]
              [--no-pyc] [--pyc-strip] [--pyc-optimize <0|1|2>] [--no-site] [--nuitka]
              [--extra <name>] [-R|--recursive] [--dry-run] [--no-size-report]
              [--require-hashes] [--lock] [--frozen]
              [--log-file <path>] [--log-format <text|json>]
              [--profile]
```

### 常用选项

日常够用的就是这几项，其余选项按需再查下文。

| 选项 | 说明 |
|------|------|
| `project` | 项目目录，默认当前目录 |
| `--mirror` | 镜像源（aliyun/huawei/tsinghua），默认 aliyun |
| `--icon` | exe 图标（.ico/.png/.jpg），覆盖配置与自动搜索 |
| `--extra` | 启用 `[project.optional-dependencies]` 分组（可重复，覆盖 `[tool.fspack] extras`） |
| `-R`/`--recursive` | 递归扫描子项目依次构建 |
| `--dry-run` | 仅预览打包计划，不执行实际构建（不下载/不编译/不复制） |
| `--nuitka` | 启用 Nuitka 本机编译（提速 30-50%） |
| `--log-file` | 将构建日志写入文件（UTF-8 追加，含时间戳/级别/异常栈） |

`--dry-run` 输出打包计划表格（项目信息/依赖分析/构建选项），便于打包前确认配置正确，避免无效构建。

### 进阶选项

| 选项 | 说明 |
|------|------|
| `--py-version` | Python 版本，默认 3.11.9（Windows）/ 3.11.15（Linux/macOS）；Windows 支持 3.8–3.14，Linux/macOS 仅 3.10–3.14（3.8/3.9 无上游运行时资产）。显式指定时只构建该版本并忽略 `[tool.fspack] python-versions`；未指定时按该配置逐版本构建到 `dist/py<版本>/` （见配置文档「多版本打包」） |
| `--target` | 目标平台（windows/linux/macos），默认当前平台；macOS 目标仅支持 macOS 构建机 |
| `--keep-module` | 显式保留子模块（如 `PySide2.QtGui`），可重复 |
| `--no-stdlib-trim` | 关闭标准库精简 |
| `--no-stdlib-zip` | 关闭 Linux/macOS 标准库 zip 化（默认打包为 `lib/pythonXY[t].zip`，省去 stdlib 目录 stat 遍历，冷启动提速 30-80ms） |
| `--slim-stdlib <default\|aggressive>` | Windows embed 标准库 zip 重写档位：`default` 保守（仅删纯文档数据）/ `aggressive` 激进（再删 xml/email/http/unittest/asyncio 等，剥离后 import 即失败）；覆盖 `[tool.fspack] slim-stdlib` |
| `--splash` | 启用 Windows splash 启动画面（默认关闭）：loader 启动期显示应用名，GUI 首窗口出现/WEB server 启动/30s 超时自动关闭 |
| `--no-pyc` | 关闭字节码预编译 |
| `--pyc-strip` | 剥离 `.py` 仅留 `.pyc` （减小体积） |
| `--pyc-optimize` | 字节码优化级别：0/1/2（默认 2，体积减 5-15%） |
| `--no-site` | 禁用 site.py（节省 ~20-30ms 启动） |
| `--compiler <auto\|msvc\|mingw>` | Windows Nuitka 编译器选择：`auto` （默认，MSVC > winlibs > zig）/ `msvc` （缺失 MSVC 时 fail-fast）/ `mingw` （强制 winlibs gcc）；仅 Windows + `--nuitka` 生效，覆盖配置 `compiler` |
| `--require-hashes` | 强制依赖哈希校验：用 `uv pip compile --generate-hashes` 生成哈希后下载；uv 不可用时**直接报错** （不再静默降级），离线场景改用 `--lock`/`--frozen` |
| `--lock` | 构建成功后写出项目根目录 `requirements.lock` （`name==version --hash=sha256:...`，按名称排序、无时间戳；同输入跨日结果一致），供提交与 CI 复用 |
| `--frozen` | 按 `requirements.lock` 校验本次下载结果：依赖集合必须完全一致，每个 wheel 的 sha256 必须命中锁文件；锁缺失/依赖缺失/哈希不符时构建失败（此时不复用 site-packages，保证每次都校验） |
| `--no-size-report` | 关闭构建结束后的体积报告 |
| `--log-format` | 日志文件格式：`text` （默认）/`json` （结构化，便于采集） |
| `--profile` | 启用耗时分析报告（wall/CPU/内存峰值 + 各阶段占比） |
| `--lazy-import <modules>` | 延迟导入的顶层模块名（逗号分隔，如 `--lazy-import numpy,pandas`）：首个属性访问时才执行 `__init__.py`；C 扩展无法延迟；覆盖配置 `lazy_imports` |
| `--open-browser` | WEB 应用启动后自动打开浏览器（WEB 类型默认启用；非 WEB 类型显式指定也可启用，与配置 `open_browser` 任一启用即生效） |

`--lock` 与 `--frozen` 组成可复现依赖流程：

```bash
fsp b --lock            # 联网构建一次，生成并提交 requirements.lock
fsp b --frozen          # CI/离线构建：按锁文件双向校验依赖集合与 wheel sha256
```

锁文件是 pip requirements 兼容子集，可直接用于 `pip install -r requirements.lock --require-hashes`。小步实现说明：`--frozen` 不做“提前钉版本”的解析约束（不替换项目声明的依赖），而是对下载结果做强校验——依赖漂移会让构建显式失败，避免静默产出不同产物。若需完全离线复用，可把已下载 wheel 目录传给 `--find-links` （见配置文档）配合 `--frozen`。

构建完成后默认输出体积报告：runtime/src/site-packages/其他 四类占比 + site-packages Top 10 包体积排序，帮助定位体积热点。`--no-size-report` 可关闭。

`--log-file` 将构建过程日志写入文件，便于 CI 上传与问题排查。`--log-format json` 输出结构化 JSON（每行一条记录，含 timestamp/level/logger/message/module/function/line 字段，支持 `extra=` 业务上下文），便于 ELK/Loki 采集。

`--profile` 启用耗时分析报告：构建结束后输出「耗时分析报告」表格（各阶段 wall time/占比/缓存命中/下载/节省）与「资源总览」表格（墙钟时间/CPU 时间/CPU 占比/内存峰值），识别瓶颈阶段。用标准库 `tracemalloc` 采集内存峰值，无新依赖。

## fsp run

```text
fsp r [project] [--entry <name>] [--debug] [--profile] [-- <args>...]
```

| 选项 | 说明 |
|------|------|
| `--entry <name>` | 多入口项目指定入口名 |
| `--debug` | 用 embed python 直跑（绕过 loader，输出可见） |
| `--profile` | 输出启动耗时剖析汇总（loader/环境准备/import 各阶段耗时） |
| `-- <args>` | 透传给目标程序的参数 |

`--profile` 启动耗时剖析：注入三级打点（C loader 阶段 / 入口包装器各阶段 / CPython 原生 `importtime` 逐模块导入），运行结束后输出对齐的耗时汇总表（各阶段与逐模块耗时、占总时长占比、未归因时间的"未细分"提示），定位启动性能优化点。可与 `--debug` 组合（无 loader 段）。旧 dist 构建的 wrapper 无打点时汇总缺 wrapper 段并提示重新构建，重新 `fsp b` 后完整。

剖析选项支持多次运行统计（`-PR N` 取 wall_ms 中位数实际样本做汇总与对比基准）与 GUI 界面就绪自终止（Qt/tkinter 主循环首帧上屏即打点）。详见 [性能文档](../dev/performance.md)。

(cli-package)=
## fsp package

```text
fsp p [project] [--mirror <name>] [--py-version <ver>] [--target <plat>] [--no-build] [--format <fmt>]
              [--codesign] [--sign-exe] [--sign-deb] [--extra <name>] [-R|--recursive]
```

| 选项 | 说明 |
|------|------|
| `--no-build` | 跳过重建，直接打包已有 dist |
| `--py-version` | 同 `fsp build`：显式指定时只打包该版本并忽略 `[tool.fspack] python-versions`；未指定时按配置逐版本从 `dist/py<版本>/` 打包 |
| `--format` | 发行包格式（auto/zip/7z/nsis/tar.gz/deb/pkg/dmg/all，默认 auto） |
| `--codesign` | macOS 产物做 ad-hoc 签名（`codesign --sign -`），仅 pkg/dmg 生效；仅用于本地执行 |
| `--sign-exe` | Windows 产物代码签名（signtool），需配合 `--sign-exe-certificate`；签名 dist 内 exe 与 NSIS 安装包 |
| `--sign-exe-certificate <pfx>` | Windows 代码签名 PFX 证书路径（与 `--sign-exe` 配套，配置 `sign-exe-certificate` 作为回退） |
| `--sign-exe-password <pwd>` | PFX 证书密码（配置 `sign-exe-password` 作为回退） |
| `--sign-deb` | Linux `.deb` 做 GPG 分离签名（产出 `<deb>.asc`），需配合 `--sign-deb-key` 或 GPG 默认密钥 |
| `--sign-deb-key <keyid>` | `.deb` GPG 签名密钥 ID（配置 `sign-deb-key` 作为回退） |
| `--extra` | 启用 `[project.optional-dependencies]` 分组（可重复，仅在重建时生效） |
| `-R`/`--recursive` | 递归扫描子项目依次打包 |

`--format` 选项：

| 格式 | 说明 |
|------|------|
| `auto` | 平台默认（Windows=nsis，Linux=tar.gz+deb，macOS=pkg+dmg） |
| `zip` | 跨平台便携包 |
| `7z` | 跨平台高压缩便携包（调用系统 7-Zip） |
| `nsis` | Windows 安装包 |
| `tar.gz`/`deb` | Linux 便携包/安装包 |
| `pkg`/`dmg` | macOS 安装包/磁盘镜像 |
| `all` | 当前平台全部格式 |

## fsp init

```text
fsp init [project_name] [--template <id>] [--list] [--description <desc>] [--directory <path>]
```

| 选项 | 说明 |
|------|------|
| `project_name` | 项目名（默认当前目录名） |
| `--template <id>` | 模板 id（未指定且 stdin 是 TTY 时交互式选择；非 TTY 用 helloworld） |
| `--list` | 列出所有可用模板后退出 |
| `--description <desc>` | 项目描述（写入 pyproject.toml） |
| `--directory <path>` | 父目录（默认当前目录） |

18 个模板按分类：CLI(4) / GUI(4) / 游戏(1) / 科学(3) / Web(3) / 配置(3)。详见 `fsp init --list`。

生成项目的 `requires-python` 默认 `>=3.8` （与 fspack 运行时及 CI 支持矩阵 3.8–3.14 一致）；`pyside2` 因 PySide2 无 3.10+ wheel 例外保留 `>=3.8,<3.10`。`fsp init` 不改写已有项目的 `pyproject.toml`。

## fsp manifest

```text
fsp manifest generate [project] [--py-version <ver>] [-o <output>]
fsp manifest diff <old.json> <new.json> [--exit-code]
```

| 子命令 | 说明 |
|--------|------|
| `generate` （别名 `g`） | 扫描项目 dist 目录生成 manifest JSON，默认写入 `dist/release/<name>-<version>-py<ver>-<platform>-manifest.json`；`--target` 指定目标平台，`-o/--output` 指定输出路径 |
| `diff` （别名 `d`） | 对比两份 manifest JSON 的差异（新增/删除/修改 + 分类汇总）；`--exit-code` 有差异时以退出码 1 退出，便于 CI 门禁判断产物变更 |

## fsp doctor

```text
fsp doctor                # 环境诊断：检查打包工具与配置
```

输出三色诊断报告（绿=OK / 黄=WARN / 红=ERROR）：

- **环境信息**：Python 版本、平台、fspack 版本、镜像源、缓存目录大小
- **工具检查**：mingw-w64/gcc/clang/NSIS/wine/pip/uv/Pillow（按平台过滤）
- **修复建议**：缺失工具给出安装命令（如 `choco install mingw` / `sudo apt install gcc`）

打包失败时先跑 `fsp doctor` 前置发现环境问题。

`fsp doctor --test` 用内置典型项目模板验证环境可打包性。`src/fspack/resources/templates/doctor/` 下共 8 个模板，每个代表一类打包能力维度（依赖形态/入口数/前端/运行时段）：

| 模板 | 类型 | 亮点 |
|------|------|------|
| `cli_complex` | CLI | 多文件结构 + lxml/ordered-set 二进制依赖，Python 3.14 |
| `tk_app` | GUI 应用 | tkinter 标准库，零第三方依赖 |
| `pyside2_qml_dashboard` | QML 应用 | PySide2+QML 仪表盘，uv.lock 真实项目形态 |
| `pygame_snake` | 游戏 | pygame 贪吃蛇，>=3.13 新运行时段 |
| `pygame_tetris` | 游戏 | pygame 俄罗斯方块，多模块结构，3.8-3.12 运行时段 |
| `sci_stack` | 科学计算 | NumPy+SciPy+numexpr+Matplotlib 流水线，free-threaded 3.14t |
| `webview_app` | 前后端分离 | Vue + Vite + pywebview |
| `multi_entry` | 多入口 | cli+gui+web 三入口 |

完整模板列表见 `src/fspack/resources/templates/init/` 目录。

`--test` 可选基准剖析选项（与 `fsp b -P`/`fsp r -P` 体系对齐）：`-P` 输出各模板构建阶段耗时报告并聚合落盘单个剖析日志（`.benchmarks/fsp-d-<时间戳>.json`），`-PO <路径>` 指定输出路径，`-PC [REF]` 与历史基准日志对比（不带值趋势表 / `last` / 近 N 次 / 基准文件路径）。

`--test --keep` 保留模板构建临时目录（构建结束后打印路径），便于检查 `dist/`、`sci_stack` 生成的 `fit_result.png` 等产物；默认测试结束即清理。

运行验证说明：`--test` 会实际启动每个构建成功的模板，但注入了 `FSPACK_TIMING=1`，GUI 模板在首帧上屏后由 wrapper 自终止钩子退出，因此窗口只会闪现或不明显；`sci_stack` 使用 Matplotlib Agg 后端，本来就没有窗口，只生成图片并打印结果。汇总表「运行」列为 `√ 成功` / `√ 已启动（首帧后自动退出）` / `√ 超时` 即表示进程确实启动过；加 `-v` 会在表格后打印各模板 stdout 首行。要人工看窗口，请对模板项目执行 `fsp b` 后运行 `fsp r`。

## fsp cache

```text
fsp cache status [--target <name>] [--verify]  # 扫描缓存目录健康状态
fsp cache clean  [--dry-run] [--stale] [--target <name>]  # 清理损坏与过期文件
```

扫描 `~/.fspack/cache/` 下全部 7 个子目录（wheels/embed/standalone/nuitka/loaders/ccache/tkinter），
识别三类问题：

- **损坏文件** （zip/tar 结构非法、PE 头缺失、空文件）：扫描期自动删除
- **过期文件** （版本不在 `KNOWN_*_VERSIONS` 中的旧 zip/tar/子目录）：需 `--stale` 显式清理
- **孤儿文件** （wheels 专用：未被 deps 引用的 wheel / 引用缺失 wheel 的 deps）

| 选项 | 说明 |
|------|------|
| `--target <name>` | 限定单 cache 类型（wheels/embed/standalone/nuitka/loaders/ccache/tkinter） |
| `--verify` | status 专用：全量校验 zip 归档完整性（embed/tkinter 逐文件 CRC 校验，慢但可发现数据区损坏；默认仅快检中心目录） |
| `--dry-run` | 仅预览将删除的文件，不实际删除（clean 专用） |
| `--stale` | 额外清理过期文件（默认仅清理损坏文件与 wheels 的 stale/orphan） |

缓存损坏（磁盘写满/下载中断）会导致构建失败，`fsp cache status` 可前置发现并自动删除损坏文件。
