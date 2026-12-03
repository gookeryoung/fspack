"""ELF 依赖解析（objdump -p）.

解析 ``NEEDED libfoo.so.6`` 条目。subprocess 经共享 dispatch 模块延迟取
dep_analyzer facade 属性，保证 ``monkeypatch.setattr("dep_analyzer.subprocess.run", ...)``
patch 生效。
"""

from __future__ import annotations

import logging
from pathlib import Path

from fspack.packaging.dep_analyzer.dispatch import _run_tool

_logger = logging.getLogger(__name__)


def _parse_objdump_deps(path: Path) -> list[str] | None:
    """用 ``objdump -p`` 解析 ELF 依赖（NEEDED 条目）."""
    result = _run_tool(["objdump", "-p", str(path)], path, tool="objdump", logger=_logger)
    if result is None:
        return None

    deps: list[str] = []
    for raw_line in result.stdout.splitlines():
        stripped = raw_line.strip()
        if stripped.startswith("NEEDED "):
            deps.append(stripped[len("NEEDED ") :].strip())
    return deps
