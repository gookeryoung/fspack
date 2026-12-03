# 核心概念

**谁该看**：读到 `entry`、`loader`、`runtime`、`slim`、`extras` 这些词不确定指什么的人；想明白「为什么零配置能跑」的人。
**读完你能**：看懂 `dist/` 里每个目录、看懂构建日志的每个阶段、判断什么时候必须自己写配置。
**前置**：无。本页不要求你跑过任何命令。

实现细节（模块结构、性能数据）不在这里，见 [架构与工作原理](../dev/architecture.rst)。

## 一句话

fspack 把「便携 Python 运行时 + 你的源码与字节码 + 精简后的第三方依赖 + 一个 C 启动器」组装进
`dist/`，让目标机不装 Python 也能双击运行。

```text
你的项目              fspack 产出（dist/）
pyproject.toml   ─┐
src/ *.py        ─┼─▶  <name>.exe  ← 启动器 loader
依赖声明          ─┘     runtime/     ← 便携 Python
                        src/          ← 你的代码（.py + .pyc）
                        runtime/Lib/site-packages/ ← 精简后的依赖
```

## 术语表

| 术语 | 含义 | 你会遇到它的地方 |
|------|------|------------------|
| **项目（project）** | 带 `pyproject.toml` 的目录；也指被 fspack 解析出的项目名/版本/入口 | 所有命令的第一个参数 |
| **入口（entry）** | 一个可执行文件的起点，来自 `[project.scripts]` 的一行（如 `gui = "myapp.gui:main"`）。多个入口 = 多个 exe | `dist/<entry>.exe`、`fsp r --entry` |
| **loader（启动器）** | 构建时编译出的小型 C 程序。它把 Python 运行时拉起来、执行入口、处理窗口/控制台子系统，是 exe 的「壳」 | 构建日志「编译启动器」；`fsp r --debug` 绕过它 |
| **runtime（运行时）** | 随产物分发的便携 Python。Windows 用官方 embed 包，Linux/macOS 用 python-build-standalone | `dist/runtime/`、`--py-version` |
| **dist** | 单次构建的全部产物的落地目录，可整体拷给用户 | 所有命令的默认输出目录 |
| **release** | `fsp p` 生成的安装包/压缩包目录 | `dist/release/` |
| **slim（wheel 精简）** | 按 import 闭包删掉 wheel 里用不到的 DLL/翻译/头文件（Qt 应用常见 300MB → 80MB） | 体积报告、`slim-include`/`slim-exclude` |
| **AST 依赖分析** | 静态扫描源码的 `import` 推断依赖，不执行你的代码 | 构建日志「分析依赖」，结果有缓存 |
| **extras** | `[project.optional-dependencies]` 里的可选依赖分组 | `--extra`、`[tool.fspack] extras` |
| **镜像（mirror）** | 下载 wheel/运行时的源（aliyun/huawei/tsinghua 等） | `--mirror`、`--find-links` |
| **缓存（cache）** | `~/.fspack/cache/` 下的运行时/wheel/编译产物；二次构建快到秒级的原因 | `fsp cache status`、`FSPACK_CACHE_DIR` |
| **离线模式** | 只读缓存、不联网；未命中立即报错 | `FSPACK_OFFLINE=1`、`fsp b -O` |
| **锁文件** | `requirements.lock`，记录精确版本 + wheel sha256，用于可复现构建 | `fsp b --lock` / `--frozen` |
| **manifest / SBOM** | 产物清单（文件级）与软件物料清单（依赖级，SPDX 2.3），供审计与差异对比 | `dist/release/*-manifest.json`、`fsp m` |

## `dist/` 目录结构

```text
dist/
├── <entry>.exe              # 入口可执行文件（多入口则有多个）
├── runtime/                 # 便携 Python
│   ├── python.exe           #   Windows embed；Linux/macOS 为 bin/python3
│   ├── Lib/                 #   标准库（已精简；Linux/macOS 默认 zip 化）
│   └── Lib/site-packages/   #   第三方依赖（精简 + 预编译字节码）
├── src/                     # 你的源码副本（排除 dist/.venv/缓存等）
└── release/                 # fsp p 的产物 + manifest/SBOM/兼容报告
```

多 Python 版本构建（`[tool.fspack] python-versions`）时，上面这套结构会落到 `dist/py<版本>/`，互不覆盖。

## 三步流水线（简化版）

1. **分析**：读 `pyproject.toml` 拿到项目名、版本、入口、Python 版本；AST 扫描源码 `import`，算出真正需要的第三方依赖并和声明比对。
2. **准备**：取运行时（缓存优先）、下载 wheel、按闭包精简、预编译字节码。
3. **组装**：复制源码、编译 loader、写产物与报告（体积报告 / manifest / SBOM / Win7 兼容报告）。

每步的完整阶段名、缓存键与失败语义见 [架构与工作原理](../dev/architecture.rst)；耗时分析用 `fsp b -P`。

## 为什么默认零配置

- 依赖从 `import` 推出来，不用手写 hidden-import 清单；
- Python 版本从 `--py-version` > `.python-version` > `requires-python` > 平台默认逐级解析；
- 图标自动搜索，子系统和入口类型（CLI/GUI/WEB）按入口推断。

**这时该写配置**：

| 情况 | 处理 |
|------|------|
| 动态导入（`importlib`、插件字符串）导致依赖漏抓 | 在 `[project].dependencies` 声明，或用 `--keep-module` 保留子模块 |
| 自动精简删掉了运行时才用的文件 | `[tool.fspack] slim-include` 强制保留 |
| 还想再瘦一圈（翻译/头文件/软件 OpenGL） | `[tool.fspack] slim-exclude` |
| 需要图标、私有源、多入口快捷方式、多版本打包 | 见 [配置参考](configuration.md) |

## 常见误解

**目标机需要装 Python 吗？** 不需要。`dist/` 自带 runtime，只需要系统库（Win7 另需 UCRT，见 [分发指南](distribution.md)）。

**能在我这台机器上打其它平台的包吗？** Windows 目标可从任意构建机产出；Linux/macOS 目标要求同平台构建机，因为 clang/gcc 无法可靠交叉产出对应格式。

**源码会被看到吗？** 默认保留 `.py` 并附 `.pyc`；`--pyc-strip` 可只留字节码（注意：字节码不是加密，反编译仍可行）。

**`fsp b` / `fsp r` / `fsp p` 有什么区别？** `b` 构建、`r` 运行刚构建的产物、`p` 在 `b` 的基础上出安装包。命令选择见 [CLI 参考](cli.md)。
