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

30-Second Quick Start
=====================

.. code-block:: bash

   pip install fspack
   cd your-project          # Python project with pyproject.toml
   fsp b                    # Produces dist/your-app.exe
   fsp p                    # Produces dist/release/your-app-setup.exe

Installation
============

.. code-block:: bash

   pip install fspack

Or with uv_:

.. code-block:: bash

   uv add fspack

.. _uv: https://docs.astral.sh/uv/

Usage
=====

From your Python project root (with ``pyproject.toml``):

.. code-block:: bash

   fsp b    # Build: produces dist/<name>.exe and dist/runtime/
   fsp r    # Run and verify
   fsp p    # Create installer: produces dist/release/<name>-setup.exe
   fsp c    # Clean up dist/

Specify project directory and options:

.. code-block:: bash

   fsp b /path/to/project --mirror aliyun --py-version 3.11.9 --target windows

Full command reference: :doc:`user/cli`. Configuration options: :doc:`user/configuration`.

Development
===========

.. code-block:: bash

   uv sync                       # Install dev dependencies (lint + test + docs)
   make go                       # F1: lint + typecheck + full fast test suite
   make pre-push                 # F2: before commit (adds Linux-platform typecheck)
   make check                    # F3: coverage + full local gates

Run ``make help`` for all shortcuts. The full OS × Python matrix and real-build
e2e jobs run in CI only; AI agents start from ``AGENTS.md``. Architecture and
implementation details: :doc:`dev/architecture`.
