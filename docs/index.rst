fspack
======

一条命令把 Python 项目打成可双击运行的程序与安装包。

.. image:: https://img.shields.io/pypi/v/fspack
   :target: https://pypi.org/project/fspack/
.. image:: https://github.com/gookeryoung/fspack/actions/workflows/ci.yml/badge.svg
   :target: https://github.com/gookeryoung/fspack/actions/workflows/ci.yml
.. image:: https://img.shields.io/badge/python-3.8%2B-blue.svg
.. image:: https://img.shields.io/badge/license-MIT-green.svg
.. image:: https://img.shields.io/badge/coverage-%E2%89%A595%25-brightgreen.svg

``fsp b`` 产出一个可执行文件，``fsp p`` 产出安装包。不用改源码：AST 分析自动推断依赖、
按 import 闭包精简 wheel、预编译字节码，目标机无需安装 Python。

文档正文以中文撰写（`docs/user/**`、`docs/dev/**` 保持单语，不逐页混排）；英文快速开始见 `README.md
<https://github.com/gookeryoung/fspack/blob/main/README.md>`_，中文版见 `README.zh-CN.md
<https://github.com/gookeryoung/fspack/blob/main/README.zh-CN.md>`_。文档站整体英文化是单独排期的任务，
在此之前新增页面一律用中文。

按你的角色选路线
----------------

- **第一次用** → :doc:`user/getting-started`：15 分钟从空目录到安装包，每步给命令与预期输出。
- **已经在用，想查某个功能** → :doc:`user/cli` 找命令、:doc:`user/configuration` 找配置项；
  报错了直接看 :doc:`user/troubleshooting`。
- **想改 fspack 本身** → :doc:`dev/architecture`、:doc:`dev/api`；AI 协作与门禁契约从仓库根
  ``AGENTS.md`` 开始。

先跑起来
--------

.. code-block:: bash

   pip install fspack
   fsp d                    # 环境自检：缺编译器/NSIS 会直接给安装命令
   cd your-project          # 需要 pyproject.toml；没有项目就 fsp init my-app --template tkinter
   fsp b                    # → dist/your-app.exe
   fsp r                    # 验证产物能跑
   fsp p                    # → dist/release/your-app-setup.exe

完整分步讲解、失败时的检查清单、以及每个产物的用途见 :doc:`user/getting-started`。

文档地图
--------

.. toctree::
   :maxdepth: 2
   :caption: 开始使用

   user/getting-started
   user/concepts
   user/troubleshooting

.. toctree::
   :maxdepth: 2
   :caption: 专题任务

   user/offline
   user/distribution

.. toctree::
   :maxdepth: 2
   :caption: 参考

   user/cli
   user/configuration
   changelog

.. toctree::
   :maxdepth: 2
   :caption: 开发与贡献

   dev/architecture
   dev/integration
   dev/performance
   dev/api
   adr/0001-layering
   adr/0002-project-layout

平台支持一览
------------

.. list-table::
   :header-rows: 1

   * - 平台
     - 架构
     - 可用 Python
     - 安装包格式
   * - Windows
     - x86_64
     - 3.8–3.14
     - NSIS ``.exe``
   * - Linux
     - x86_64
     - 3.10–3.14
     - ``.deb`` + ``.tar.gz``
   * - macOS
     - x86_64 / arm64
     - 3.10–3.14
     - ``.pkg`` + ``.dmg``

一次调用产出一个目标，产物统一写入 ``dist/``；架构由构建机决定，Python 版本由
``--py-version`` 指定。版本下限来自上游运行时资产（3.8/3.9 仅 Windows），
跨平台构建规则与 Win7 兼容见 :doc:`user/distribution`。
