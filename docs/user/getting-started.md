# 从零到安装包：15 分钟上手

**谁该看**：第一次用 fspack、或想确认自己没漏步骤的人。
**读完你能**：把任意一个 Python 项目打成可双击运行的程序，并生成安装包。
**前置**：一台能联网的构建机；不需要目标机装 Python。

本页只走一条最短成功路径。术语卡住时看 [核心概念](concepts.md)，报错时看 [故障排查](troubleshooting.md)。

## 0. 准备构建机（三个东西）

| 需要 | 用途 | 检查方式 |
|------|------|----------|
| Python 3.8+ | 运行 fspack 自身 | `python -V` |
| C 编译器 | 编译启动器（loader） | Windows `x86_64-w64-mingw32-gcc --version` / Linux `gcc --version` / macOS `clang --version` |
| NSIS（仅 Windows） | 只在 `fsp p` 出安装包时需要 | `makensis -VERSION` |

```bash
# 安装 fspack
pip install fspack          # 或用 uv：uv add fspack

# 安装编译器（按需）
choco install mingw nsis    # Windows
sudo apt install gcc nsis   # Debian/Ubuntu
xcode-select --install      # macOS
```

装完先自检，绿/黄/红三色报告会把缺失项和修复命令列出来：

```bash
fsp d        # = fsp doctor
```

> 黄（WARN）是可选项，比如 Linux 上的 `wine` 只影响 `fsp r` 能不能跑 `.exe`；红（ERROR）会阻塞打包，先修掉再继续。

## 1. 选一个起点

### 起点 A：已有 Python 项目

项目根目录需要有 `pyproject.toml`（有 `[project]` 段和入口，例如 `[project.scripts]`）。不需要改任何源码：

```bash
cd your-project
```

### 起点 B：还没有项目

从内置模板生成一个可直接打包的骨架，然后进去：

```bash
fsp init my-app --template tkinter   # 18 个模板可选
fsp init --list                      # 按分类列出全部模板
cd my-app
```

### 起点 C：只想先试一下

```bash
fsp init hello --template helloworld
cd hello
```

模板按场景分 CLI / GUI / 游戏 / 科学 / Web / 配置六类。

## 2. 第一次打包

先空跑一遍看计划，不下载、不编译、不复制，几秒就出结论：

```bash
fsp b --dry-run
```

计划表没问题，正式构建：

```bash
fsp b
```

**你会看到什么**（具体行数与阶段名随项目、平台变化）：

```text
> [1] 解析项目 ...
  [1] 解析项目  0.1s
> [2] 下载运行时 ...
> [3] 分析依赖 ...
> [4] 下载依赖 ...
> [5] 复制源码 ...
> [6] 生成 C loader ...
╭─ √ 构建完成 ─────────────────────────────╮
│ 产物     F:\hello\dist\hello.exe          │
│ 输出目录 F:\hello\dist                    │
│ 总体积   28.4 MB / 1234 文件              │
│ 总耗时   42.3s                            │
│                                           │
│ 直接运行 `F:\hello\dist\hello.exe` 验证；  │
│ 分发时打包整个 dist 目录。                 │
╰───────────────────────────────────────────╯
```

构建后还会打印体积报告（runtime / src / site-packages / 其他 的占比 + Top 10 包），体积异常时看这里。

单次构建约 30 秒到 3 分钟：首次要下载运行时和 wheel，之后命中缓存会快很多。

产物在 `dist/`：

```text
dist/
├── hello.exe        # 可双击运行的程序
├── runtime/         # 便携 Python 运行时（目标机不需要装 Python）
├── src/             # 你的源码
└── release/         # fsp p 生成的安装包
```

## 3. 验证产物

```bash
fsp r                    # 运行刚打好的程序
fsp r --entry gui        # 多入口项目指定入口
fsp r --debug            # 绕过 loader 直跑，错误信息可见
```

也可以直接双击 `dist/` 里的可执行文件，或把整个 `dist/` 拷到一台**没装 Python** 的机器上试。

- 启动很快但窗口没出来 → 用 `fsp r --debug` 看真实报错，见 [故障排查](troubleshooting.md)。
- 想量化启动耗时 → `fsp r -P`，细节见 [性能文档](../dev/performance.md)。

## 4. 生成安装包（可选）

```bash
fsp p            # 默认重建 + 打包
fsp p --no-build # 直接打包已有 dist，不重建
```

| 平台 | 默认产物 | 位置 |
|------|----------|------|
| Windows | NSIS `*-setup.exe` | `dist/release/` |
| Linux | `.tar.gz` + `.deb` | `dist/release/` |
| macOS | `.pkg` + `.dmg` | `dist/release/` |

要 zip/7z 等其他格式用 `fsp p --format zip|7z|all`，完整清单见 {ref}`CLI 参考 · fsp package <cli-package>`。

## 5. 第一次就失败？

按这个顺序自查，九成问题当场解决：

1. `fsp d` — 缺编译器 / NSIS / 磁盘空间 / 缓存损坏，报告里都写了修复命令；
2. 加 `-v` 重跑一次拿完整日志：`fsp b -v`，或写文件 `fsp b --log-file build.log`；
3. 对照 [故障排查](troubleshooting.md) 的「症状 → 原因 → 处理」表。

不要靠删代码或跳过步骤绕开报错——门禁失败通常是环境或依赖声明问题。

## 6. 下一步

| 想做的事 | 去哪里 |
|----------|--------|
| 换图标、剥离无用文件让体积变小、加多入口/多 Python 版本 | [配置参考](configuration.md) |
| 弄清 `dist/` 各目录、`entry`/`loader`/`slim` 到底指什么 | [核心概念](concepts.md) |
| 内网 / 无网机器打包 | [离线打包](offline.md) |
| 上架分发、代码签名、防杀软误报、Win7 兼容 | [分发指南](distribution.md) |
| 把打包接进 GitHub Actions | [CI/CD 集成](../dev/integration.md) |
| 全部命令与选项 | [CLI 参考](cli.md) |
