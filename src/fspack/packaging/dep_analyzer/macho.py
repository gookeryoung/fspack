"""Mach-O 依赖解析（otool -L）.

输出行 ``@rpath/libfoo.dylib (compatibility version ...)`` 截取首个空格前路径。
subprocess 经共享 dispatch 模块延迟取 dep_analyzer facade 属性，保证 patch 生效。
"""

from __future__ import annotations

import logging
from pathlib import Path

from fspack.packaging.dep_analyzer.dispatch import _run_tool

_logger = logging.getLogger(__name__)


def _parse_otool_deps(path: Path) -> list[str] | None:
    """用 ``otool -L`` 解析 Mach-O 依赖."""
    result = _run_tool(["otool", "-L", str(path)], path, tool="otool", logger=_logger)
    if result is None:
        return None

    deps: list[str] = []
    for raw_line in result.stdout.splitlines()[1:]:
        stripped = raw_line.strip()
        if not stripped:
            continue
        dep = stripped.split(" ", 1)[0].strip()
        if dep:
            deps.append(dep)
    return deps
