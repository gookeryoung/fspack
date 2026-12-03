fspack
======

One-command Python packaging — build executables and installers.

.. note::

   This documentation is being progressively translated to English.
   Some reference guides (CLI, Configuration, etc.) are currently in Chinese
   and will be translated in upcoming releases.

.. image:: https://img.shields.io/pypi/v/fspack
   :target: https://pypi.org/project/fspack/
.. image:: https://github.com/gookeryoung/fspack/actions/workflows/ci.yml/badge.svg
   :target: https://github.com/gookeryoung/fspack/actions/workflows/ci.yml
.. image:: https://img.shields.io/badge/python-3.8%2B-blue.svg
.. image:: https://img.shields.io/badge/license-MIT-green.svg
.. image:: https://img.shields.io/badge/coverage-%E2%89%A595%25-brightgreen.svg

``fsp b`` produces ``.exe`` with one command, ``fsp p`` produces a Windows
installer or Linux ``.deb`` with another. No source code changes needed:
automatic AST ``import`` analysis infers dependencies, smart wheel slimming,
pre-compiled bytecode for fast startup.

.. toctree::
   :maxdepth: 2
   :caption: Guides

   user/offline
   user/distribution
   dev/integration
   dev/performance

.. toctree::
   :maxdepth: 2
   :caption: Reference

   user/cli
   user/configuration
   dev/architecture
   dev/api
   adr/0001-layering
   adr/0002-project-layout
   changelog

Getting Started
===============

.. code-block:: bash

   pip install fspack
   cd your-project          # Python project with pyproject.toml
   fsp b                    # Produces dist/your-app.exe
   fsp p                    # Produces dist/release/your-app-setup.exe

- Full command reference: :doc:`user/cli`
- Configuration: :doc:`user/configuration`
- Cross-platform output and signing: :doc:`user/distribution`
- Offline / air-gapped builds: :doc:`user/offline`
- Development and architecture: :doc:`dev/architecture`; AI agents start from ``AGENTS.md``
