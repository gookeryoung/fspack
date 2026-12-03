"""开发期目录名集合（构建产物、缓存、IDE、版本控制）.

多处需要跳过这些目录：源码指纹、递归找项目、favicon 搜索、源码复制。
这里维护唯一基础集合，各调用方按语义追加（如测试/文档目录、IDE 目录）。
"""

from __future__ import annotations

__all__ = ["DEV_DIRS"]

DEV_DIRS: frozenset[str] = frozenset(
    {
        "dist",
        "build",
        ".git",
        "__pycache__",
        ".venv",
        ".tox",
        ".fspack",
        ".trae",
        ".pytest_cache",
        ".ruff_cache",
        ".mypy_cache",
        ".pyrefly_cache",
        ".uv-cache",
        "htmlcov",
        "node_modules",
    }
)
