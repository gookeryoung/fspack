# 故障排查

**谁该看**：命令报错、产物跑不起来、体积或启动时间不符合预期的人。
**读完你能**：独立定位大多数构建失败、运行失败与分发问题的根因。
**前置**：知道自己在跑哪条命令（`fsp b` / `fsp r` / `fsp p`）。术语不熟先看 [核心概念](concepts.md)。

本页按「症状」组织。先按第 1 节做四步自查，命中不了再按第 2 节跳到对应小节。

## 1. 先做四步自查

```bash
fsp d                                   # ① 环境报告：缺什么、怎么装，报告里直接给了修复命令
fsp b -v                                # ② 重跑一次拿完整日志（外部工具原始输出以 [pip]/[loader] 为前缀）
fsp b --log-file build.log              # ③ 日志落盘，便于贴到 issue
fsp cache status                        # ④ 缓存健康检查（损坏/过期/孤儿文件）
```

失败时 fspack 会打印红色错误面板，底部提示通常是「加 -v 查看详细日志；运行 `fsp d` 检查环境是否就绪」——按它做即可。

## 2. 症状速查

| 你看到的 | 去哪节 |
|----------|--------|
| `未找到编译器 ...` / `LoaderError` | [3. 环境与工具](#ts-env) |
| `生成 Windows 安装包需要 NSIS` / `makensis` 相关 | [3. 环境与工具](#ts-env) |
| `未找到 pyproject.toml` / 入口相关报错 | [4. 项目与入口](#ts-project) |
| `DependencyError` / 下载超时 / 找不到 wheel | [5. 依赖下载](#ts-deps) |
| 双击没反应、窗口闪一下就消失、`fsp r` 报错 | [6. 运行与产物](#ts-run) |
| 体积太大 / 启动太慢 | [7. 体积与启动](#ts-size) |
| `离线模式下依赖缓存未命中` | [8. 离线与缓存](#ts-cache) |
| 杀软报警、Win7 打不开、要签名 | [分发指南](distribution.md)（不是构建问题） |

(ts-env)=
## 3. 环境与工具

### `未找到编译器 x86_64-w64-mingw32-gcc，请安装 mingw-w64`

构建期要编译 C 启动器（loader），缺编译器就无法产出 exe。

```bash
choco install mingw            # Windows（或用 MSYS2 / winlibs）
sudo apt install gcc           # Debian/Ubuntu
xcode-select --install         # macOS
```

装完确认命令在 PATH 里：`x86_64-w64-mingw32-gcc --version`。Windows 上若同时装了 MSVC，
Nuitka 相关流程会优先用 MSVC，`--compiler mingw` 可强制走 mingw。

### `生成 Windows 安装包需要 NSIS` / `makensis` 未找到

只有 `fsp p` 出 `.exe` 安装包才需要 NSIS：

```bash
choco install nsis             # Windows
sudo apt install nsis          # Linux（交叉打 Windows 安装包时）
```

暂时不想装：用 `fsp p --format zip` 出便携包，或 `--format tar.gz` 出 Linux 便携包。
注意 `NSIS 安装包仅支持 Windows 目标`——在 Linux 上只能交叉产出 zip/7z，不产出 `.exe` 安装器。

### `fsp d` 报缓存损坏 / 磁盘空间不足

构建中途被中断（磁盘写满、Ctrl-C、下载截断）会留下损坏的 zip/tar。

```bash
fsp cache status                # 发现损坏文件会直接删除（默认只快检）
fsp cache status --verify       # 全量 CRC 校验，慢但能发现数据区损坏
fsp cache clean --stale         # 额外清理不属于当前版本清单的过期文件
```

(ts-project)=
## 4. 项目与入口

### `未找到 pyproject.toml: <路径>`

- 在项目根目录执行，或显式传目录：`fsp b /path/to/project`；
- 项目必须有 `pyproject.toml` 且含 `[project]` 段。纯 `requirements.txt` 项目先用 `fsp init` 建骨架再搬代码；
- 找不到入口时（没有 `[project.scripts]`）fspack 会按约定探测 `main.py`/`__main__.py`，探测不中就要显式声明：

```toml
[project.scripts]
myapp = "myapp.main:main"
```

### `pyproject.toml 编码错误（需 UTF-8）`

文件被保存成 GBK/UTF-16（常见于 Windows 记事本「ANSI」）。用编辑器另存为 UTF-8 再重试。

### `[project.scripts] 入口名无效` / `[...] 的入口规范为空`

入口名必须能当文件名（字母/数字/`-`/`_`），规范必须形如 `"包.模块:函数"`。
空表直接删掉该表，或至少声明一个入口。

### `未知的 extras 分组: [...], 可选: [...]`

`--extra` 传的分组名必须在 `[project.optional-dependencies]` 里，按报错里列出的可选值改。

### `未找到 dist 目录: ... （请先执行 fsp b）`

`fsp p --no-build` 要求已有构建产物。去掉 `--no-build`，或先跑 `fsp b`。

(ts-deps)=
## 5. 依赖下载

### 下载超时 / 连接被重置 / 找不到包

按顺序试：

1. 换镜像：`fsp b --mirror tsinghua`（可选 aliyun/huawei/tsinghua，默认 aliyun）；
2. 私有源写进配置，不要每次敲：`[tool.fspack] extra-index-urls`；
3. 本地已有 wheel：`--find-links /path/to/wheels` 或 `[tool.fspack] find-links`；
4. 公司代理：设置 `HTTPS_PROXY`/`HTTP_PROXY` 环境变量后重试；
5. 完全无网：走 [离线打包](offline.md)。

### 依赖漏抓，运行时 `ModuleNotFoundError`

AST 只能看见字面量 `import`。动态导入（`importlib.import_module("x")`、插件名写在配置/字符串里、只在模板里出现的包）不会被推断出来：

- 首选：把包写进 `[project].dependencies`（声明依赖会参与下载）；
- 子模块被精简掉时：`--keep-module PySide2.QtGui` 或 `[tool.fspack] slim-include`；
- 确认是不是精简误删：用 `fsp b --no-stdlib-trim` 与默认配置各打一次对比。

### `--require-hashes` 报错说找不到 uv

`--require-hashes` 依赖 `uv pip compile --generate-hashes`，uv 缺失时**直接报错**（不再静默降级）。装 uv（`pip install uv`），或改用 `--lock`/`--frozen` 流程。

### `--frozen` 校验失败（依赖缺失 / 哈希不符）

锁文件与本次下载结果必须双向一致：依赖集合相同、每个 wheel 的 sha256 命中 `requirements.lock`。依赖漂移时这是**预期失败**，说明锁文件过期：

```bash
fsp b --lock      # 重新生成并提交 requirements.lock
```

(ts-run)=
## 6. 运行与产物

### 双击没反应 / 窗口闪一下就消失

GUI 子系统下控制台不显示，错误被吞掉。按顺序查：

```bash
fsp r --debug                     # 绕过 loader 直跑，错误信息可见
fsp r --debug -- <你的参数>        # 复现特定启动参数
```

- 直接跑 `dist/runtime/python.exe` 之类手动 import 你的入口模块，确认不是代码问题；
- 确认 `dist/src` 与 `dist/runtime/Lib/site-packages` 都在（拷贝产物时漏了目录是最常见原因）；
- 用 `fsp b --log-file build.log -v` 回看构建期是否有精简误删、依赖漏抓的告警。

### Linux 上 `fsp r` 报 wine 相关错误

`fsp r` 在 Linux 上跑 Windows `.exe` 需要 wine（可选工具，`fsp d` 里是黄色 WARN）。
装 `sudo apt install wine`，或改为在 Windows 上验证。

### Win7 上打不开 / 报缺少 DLL

Win7 需要 UCRT（装 KB2999226，Win10/11 自带）。构建期已自动做 Win7 兼容处理并输出
`dist/release/win7-compat-report.txt`。第三方 `.pyd` 若链接了 Win8+ API，fspack 只能报告不能修复——换依赖版本。
细节与限制见 [分发指南](distribution.md)。

(ts-size)=
## 7. 体积与启动

### 产物太大

1. 先看构建结束的体积报告：四类占比（runtime / src / site-packages / 其他）+ Top 10 包；
2. 常见热点是软件 OpenGL、翻译、C 头文件、`pygments`（只被 `rich` 的语法高亮/富 traceback/Markdown 用到）：

```toml
[tool.fspack]
slim-exclude = [
    "PySide6/opengl32sw.dll",
    "PySide6/translations/*",
    "PySide6/include/*",
    "pygments/**", "pygments-*.dist-info/**",
]
```

3. 关掉字节码以外的冗余：`--pyc-strip`（只留 `.pyc`）、`--pyc-optimize 2`、`--no-site`；
4. 仍不够就上 Nuitka：`fsp b --nuitka`（体积与启动通常同时改善，但首次编译慢）。

### 启动太慢

```bash
fsp r -P                 # 启动耗时剖析：loader / 环境准备 / import 各阶段 + 逐模块耗时
fsp b --no-site          # 省掉 site.py（~20-30ms）
fsp b --lazy-import numpy,pandas   # 延迟导入大模块
fsp b --nuitka           # 提速 30-50%
```

Linux/macOS 默认把标准库 zip 化以加速冷启动，不要用 `--no-stdlib-zip` 关掉。
完整方法与基准见 [性能文档](../dev/performance.md)。

(ts-cache)=
## 8. 离线与缓存

### `离线模式下依赖缓存未命中: <包>，已搜索路径: ...`

离线模式只读缓存，未命中立即失败。按报错里的「已搜索路径」补 wheel：

```bash
pip download -d <cache_path>/wheels <包名>
fsp b -O --find-links /data/wheels --frozen
```

完整流程（预下载 → 拷贝缓存 → 离线构建 → 锁文件复用）见 [离线打包](offline.md)。

### 自建镜像后运行时哈希校验失败

运行时归档按内置 sha256 清单校验。自建镜像改写了归档内容时：

```bash
export FSPACK_SKIP_RUNTIME_HASH=1
```

## 9. 还是没解决

报告问题时带上这些，能把往返次数降到最低：

```bash
fsp -V                           # 版本
fsp d                            # 环境报告
fsp b -v --log-file build.log    # 复现日志（含完整异常栈与外部工具输出）
```

- `--json` 可拿单行机读结果信封（含 `error.type` 与 `error.message`），便于脚本比对；
- 提交 issue 见仓库 issue 模板；先搜 [已知问题](https://github.com/gookeryoung/fspack/issues)。
