# 配置参考

**谁该看**：默认行为不满足需求、要找具体 `[tool.fspack]` 字段的人。
**读完你能**：判断哪些事情必须写配置（以及写在哪），哪些交给默认值与 CLI 旗标就行。
**前置**：已能跑通一次 `fsp b`；没跑通先看 [从零到安装包](getting-started.md)。

所有配置项都是可选的：不写任何 `[tool.fspack]` 也能打包。需要写配置的典型场景见
[核心概念 · 为什么默认零配置](concepts.md) 末尾的表。

## 按图索骥

| 我想… | 看哪节 | 关键字段 |
|--------|--------|----------|
| 换 exe 图标 | 本页开头示例 | `icon` |
| 让产物体积更小 | [wheel 精简用户规则](#conf-slim) | `slim-include` / `slim-exclude` |
| 不要把某些目录拷进 `dist/src` | [源码复制排除规则](#conf-exclude) | `exclude` / `include-dirs` |
| 用私有 PyPI / 本地 wheel | 本页开头示例 | `extra-index-urls` / `find-links` |
| 一个项目出多个 exe | [多入口声明](#conf-scripts) | `[project.scripts]` |
| 一个项目出多个 Python 版本的包 | [多版本打包](#conf-versions) | `python-versions` |
| 默认开启 Nuitka / 关掉体积报告 | [构建默认值](#conf-defaults) | `nuitka`、`no_size_report` 等 |
| 桌面/开始菜单快捷方式 | [多入口快捷方式](#conf-shortcuts) | `[tool.fspack.shortcuts.<入口名>]` |
| 安装包代码签名 | [分发指南](distribution.md) | `sign-exe-certificate` 等 |
| 可选依赖按需打包 | [可选依赖分组（extras）](#conf-extras) | `--extra` / `extras` |

## 最小可用配置

从这两三行开始就够了，其余字段用到再加（完整字段在下文各节与「构建默认值」）：

```toml
[tool.fspack]
icon = "assets/app.ico"

[project.scripts]              # 入口声明用 PEP 621 标准，fspack 没有自己的一套
gui = "myapp.gui:main"
```

## 全部字段总览

下面是完整的 `[tool.fspack]` 示例（每个字段的含义见对应小节）：

```toml
[tool.fspack]
icon = "assets/app.ico"                    # exe 图标
exclude = ["examples", "docs"]             # 源码复制时额外排除的 glob 模式
include-dirs = [".claude/skills"]          # 强制包含（命中的隐藏目录不被自动排除）
slim-include = ["PySide6/Qt6Charts.dll"]   # wheel 精简：强制保留
slim-exclude = [                           # wheel 精简：强制剥离
    "PySide6/opengl32sw.dll",
    "PySide6/translations/*",
]
extra-index-urls = ["https://pypi.company.com/simple/"]  # 私有 PyPI 源
find-links = ["./wheels"]                  # 本地 wheel 目录

[project.scripts]                          # 多入口声明（PEP 621 标准）
cli = "myapp.cli:main"
gui = "myapp.gui:main"
```

(conf-slim)=
## wheel 精简用户规则

`slim-include`/`slim-exclude` 支持 fnmatch glob 模式，匹配 wheel 内 POSIX 相对路径。

**优先级**：`slim-include` > `slim-exclude` > 自动分类

典型场景：

```toml
# 强制保留被自动闭包排除的 Qt 模块
slim-include = ["PySide6/Qt6Charts.dll"]

# 剥离不需要的大体积文件
slim-exclude = [
    "PySide6/opengl32sw.dll",      # 软件 OpenGL 后备（20MB）
    "PySide6/translations/*",      # 翻译资源（29MB）
    "PySide6/include/*",           # C 头文件（14MB）
]
```

### 依赖 `rich` 的应用：`pygments` 往往可以剥离

`rich` 硬依赖 `pygments`，但 `rich` 只在 **语法高亮** （`rich.syntax`）与
**富 traceback** （`rich.traceback`）时才导入它；`rich.markdown` 还会带入
`markdown-it-py` 与 `mdurl`。若应用只用 `Console`/`Table`/`Panel`/`Progress`
等基础组件，这几个包就是纯体积开销。

它们体积不小：`pygments` 约 4.2MB（其中 `lexers/` 占 3.9MB、263 个文件），
通常是 rich 应用 site-packages 中占比最大的项。确认不使用后可这样剥离：

```toml
[tool.fspack]
slim-exclude = [
    "pygments/**",
    "pygments-*.dist-info/**",
    "markdown_it/**",
    "markdown_it_py-*.dist-info/**",
    "mdurl/**",
    "mdurl-*.dist-info/**",
]
```

注意：

- 一旦剥离，`rich.syntax`/`rich.traceback`/`rich.markdown` 会在运行时抛
  `ImportError`；若用到这些能力请保留。
- 间接使用也算：例如 `typer` 的富帮助面板会走 `rich.markdown`，此时不能剥离。
- fspack 自身的 `pyproject.toml` 就是按上述方式排除这三者的（fspack 运行期
  从不导入它们），可作为参考。

(conf-exclude)=
## 源码复制排除规则

`fsp b` 复制源码到 `dist/src` 时自动排除以下内容：

- 构建产物与缓存：`dist`/`build`/`__pycache__`/`*.egg-info` 等
- 虚拟环境与工具缓存：`.venv`/`.tox`/`.pytest_cache`/`.ruff_cache`/`.uv-cache` 等
- **隐藏目录**：所有 `.` 开头的**目录** （如 `.pnpm-store`/`.pnpm`/`.cnb`/`.codeup`/`.claude`/`.cache`），
  dotfile（如 `.prettierrc.json`）不受此规则影响
- 版本控制、IDE 配置、凭证（`.env`）、CI/CD、测试目录、文档（`*.md`/`docs`）
- 项目元数据：`pyproject.toml`/`uv.lock`/`setup.py` 等

增量构建会同步删除 `dist/src` 中已被排除的旧残留。若确需打包某个隐藏目录，
用 `include-dirs` 强制包含：

```toml
[tool.fspack]
include-dirs = [".claude/skills"]   # 该目录树原样进入 dist/src
```

`include-dirs` 仅对隐藏目录自动排除生效，对 `node_modules`/`.env`/元数据等
具名排除规则无强制效果；`exclude` 显式排除始终优先。

(conf-defaults)=
## 构建默认值

以下配置项作为 CLI 标志未显式指定时的回退默认值：

```toml
[tool.fspack]
nuitka = false               # 启用 Nuitka 编译模式
pyc_strip = false            # 剥离 .py 仅留 .pyc
pyc_optimize = 2             # 字节码优化级别 0/1/2
no_site = false              # 禁用 site.py
no_pyc = false               # 关闭字节码预编译
no_stdlib_trim = false       # 关闭标准库精简
no_slim_runtime = false      # 关闭 Linux/macOS runtime 精简（保留调试符号/二进制/头文件）
no_stdlib_zip = false        # 关闭 Linux/macOS 标准库 zip 化
slim-stdlib = "default"      # Windows embed stdlib zip 档位：default / aggressive
splash = false               # Windows splash 启动画面（默认关闭）
ccache = false               # Nuitka 编译启用 ccache
nuitka_packages = []         # Nuitka 编译包含的额外包
no_size_report = false       # 关闭构建结束后的体积报告
analyze_deps = false         # 启用二进制依赖分析（默认关闭）
lazy_imports = []            # 延迟导入的顶层模块名（如 ["numpy", "pandas"]）
require_hashes = false       # 依赖下载强制哈希校验（uv 不可用时 fail-fast）
no_sbom = false              # 关闭 SBOM 生成
no_manifest = false          # 关闭产物清单生成
sign-exe-certificate = ""    # Windows 代码签名 PFX 路径（CLI --sign-exe-certificate 优先）
sign-exe-password = ""       # PFX 证书密码
sign-deb-key = ""            # Linux .deb GPG 签名密钥 ID（CLI --sign-deb-key 优先）
open_browser = false         # WEB 应用启动后自动打开浏览器（WEB 类型默认启用）
compiler = "auto"            # Windows Nuitka 编译器：auto / msvc / mingw
python-versions = []         # 多版本打包的目标 Python 版本（空/省略 = 单版本，行为不变）
```

(conf-extras)=
## 可选依赖分组（extras）

fspack 支持 [PEP 621](https://peps.python.org/pep-0621/) 的 `[project.optional-dependencies]`，
按需启用分组依赖。等价 `pip install pkg[extra]` 语义：分组内依赖合并到下载集合，
自引用 `my-pkg[extra]` 递归展开，第三方 `pkg[extra]` 原样透传 pip。

```toml
[project.optional-dependencies]
gui = ["PySide2"]
web = ["flask", "uvicorn"]
full = ["myapp[gui]", "myapp[web]", "numpy"]  # 自引用递归展开

[tool.fspack]
extras = ["gui"]   # 配置默认启用分组（可省略，用 CLI --extra 覆盖）
```

```bash
fsp b --extra gui --extra web    # CLI 启用多个分组（覆盖配置默认）
fsp p --extra full               # package 子命令同样支持
```

**优先级**：CLI `--extra` 完全覆盖 `[tool.fspack] extras` 配置默认（集合语义，非合并）。
未指定 CLI `--extra` 时用配置默认；两者均未指定时仅打包 `[project] dependencies`。
未知分组名报错并列出可选分组。extras 变化触发依赖分析缓存失效（重新分析）。

(conf-versions)=
## 多版本打包

`[tool.fspack] python-versions` 可一次产出多个 Python 版本的产物。版本号支持
短形式（如 `"3.11"`），构建时按目标平台归一化为完整版本（如 `3.11.9`）。

```toml
[tool.fspack]
python-versions = ["3.11", "3.12"]
```

```bash
fsp b          # 逐版本构建：dist/py3.11.9/、dist/py3.12.10/
fsp p          # 逐版本打包：各版本 release/ 下产出对应发行包
```

行为约定：

- **不配置** （或空列表）：单版本构建，产物仍在 `dist/` 根，行为与旧版完全一致。
- **只配置 1 个版本**：等价于 `--py-version <版本>`，仍输出到 `dist/` 根。
- **配置 ≥2 个版本**：每个版本构建到 `dist/py<完整版本>/` （含 `runtime`/`src`/
  `site-packages`/入口 exe），发行包落在各自 `dist/py<版本>/release/`，文件名已含
  `py<版本>` 段，各版本互不覆盖。
- **CLI 优先**：`--py-version` 显式指定时忽略 `python-versions`，只构建该版本一次。

(conf-scripts)=
## 多入口声明

入口声明使用 PEP 621 标准的 `[project.scripts]`，fspack 自动识别 flat/src layout，
将 dotted module 解析为脚本路径：

```toml
[project.scripts]
cli = "myapp.cli:main"   # 生成 cli.exe
gui = "myapp.gui:main"   # 生成 gui.exe（GUI 类型，无控制台窗口）
web = "myapp.web:main"   # 生成 web.exe
```

顶层脚本（单段模块名）同样支持，如 `cli = "cli:main"` 解析为项目根目录的
`cli.py`。

> 历史版本的 `[tool.fspack.entries]` 已移除：声明该表时会报错并提示迁移到
> `[project.scripts]`。

(conf-shortcuts)=
### 多入口快捷方式

默认（未配置）时，Windows 安装包只为默认入口生成一个以项目名命名的桌面与
开始菜单快捷方式。多入口项目可用 `[tool.fspack.shortcuts.<入口名>]` 逐个入口
配置快捷方式，键须为 `[project.scripts]` 已声明的入口名：

```toml
[tool.fspack.shortcuts.main]
display-name = "我的工具"          # 快捷方式显示名，缺省用入口名
icon = "assets/main.ico"          # 可选；.ico 直接用，其他图片自动转换
desktop = true                    # 是否创建桌面快捷方式（默认 true）
start-menu = true                 # 是否创建开始菜单快捷方式（默认 true）

[tool.fspack.shortcuts.admin]
display-name = "我的工具（管理员）"
desktop = true
start-menu = false
```

行为约定：

- **不配置或空表**：完全沿用旧行为（项目名单个桌面/开始菜单快捷方式）。
- **配置后**：只为列出的入口生成，目标为 `$INSTDIR\<入口名>.exe`；旧的
  项目名快捷方式不再重复生成。开始菜单文件夹、卸载快捷方式、添加/删除程序
  注册表条目仍为项目级。
- **图标**：`icon` 为项目相对路径。`.ico` 直接使用，其他图片经 Pillow 转换；
  未装 Pillow 或转换失败时告警并回退 exe 自带图标。图标只会复制到
  `dist/assets/shortcut-icons/<入口名>.ico` 供 `.lnk` 引用，不修改 exe 内嵌
  图标。
- **校验**：未知入口名、空/重复显示名（大小写不敏感）、非布尔的
  `desktop`/`start-menu`、未知字段、图标文件不存在均报错。
- **平台**：当前仅 Windows NSIS 安装器生成 `.lnk`。macOS（`.pkg`/`.dmg`）
  与 Linux（`.deb`/tar.gz）暂不生成快捷方式/桌面项，配置字段按跨平台语义
  保留。
