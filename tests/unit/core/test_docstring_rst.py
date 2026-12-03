"""Docstring 行内标记守卫：防止 ``make doc`` / CI docs job 的 ``-W`` 被脏 RST 打红.

``make go`` 不构建文档，而 autodoc 会把源码 docstring 当 RST 解析，于是
docstring 里的行内标记错误只能在 ``make doc`` 或 CI docs job 才暴露（上一次
``compare_entry`` 的 `` ``all``=… `` 就是这样把 docs job 打红的）。

本测试用 docutils 直接解析 ``src/fspack`` 下全部模块/类/函数 docstring，只把
"行内标记不闭合"这类**必然导致 Sphinx -W 失败**的告警判为失败；``:mod:`` /
``:func:`` 等 Sphinx 专有角色在裸 docutils 下报的 unknown role 与本地无关，
不在此列。纯 AST + docutils 扫描，不导入被测模块，秒级完成。
"""

from __future__ import annotations

import ast
import io
from pathlib import Path
from typing import Any, Iterator

import docutils.frontend
import docutils.parsers.rst
import docutils.utils

import fspack

PACKAGE_ROOT = Path(fspack.__file__).parent
# 包内资源（模板工程）是打包载荷，其中的 .py 是模板占位符（含 `$entry_module`），
# 不是 fspack 自身源码，不参与文档构建。
_SKIP_DIRS = ("resources",)

# 行内标记未闭合：docutils 报这条时 Sphinx -W 必然失败
_UNCLOSED_MARKERS = (
    "Inline literal start-string without end-string",
    "Inline interpreted text or phrase reference start-string without end-string",
    "Inline literal end-string without start-string",
    "Inline interpreted text or phrase reference end-string without start-string",
)

_DOCSTRING_OWNERS = (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)


def _iter_docstrings(path: Path) -> Iterator[tuple[str, str]]:
    """产出 ``(文件:行号, 去缩进后的 docstring 文本)``."""
    source = path.read_text(encoding="utf-8")
    try:
        tree = ast.parse(source)
    except SyntaxError:  # 模板占位符等非合法 Python
        return
    for node in ast.walk(tree):
        if not isinstance(node, _DOCSTRING_OWNERS) or not node.body:
            continue
        first = node.body[0]
        if not (
            isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) and isinstance(first.value.value, str)
        ):
            continue
        yield f"{path}:{first.lineno}", ast.get_docstring(node, clean=True) or ""


def _make_parser() -> tuple[Any, Any]:
    """返回 ``(settings, parser)``：report_level=1 收集告警，halt_level=5 不中断."""
    parser = docutils.parsers.rst.Parser()
    # docutils 文档写法是传 Parser 类，但其类型存根只接受实例；传实例行为等价
    settings = docutils.frontend.get_default_settings(parser)
    settings.report_level = 1
    settings.halt_level = 5
    return settings, parser


def _parse_warnings(text: str, settings: Any, parser: Any) -> list[str]:
    """用 docutils 解析一段 docstring，返回其告警行."""
    stream = io.StringIO()
    settings.warning_stream = stream
    document = docutils.utils.new_document("<docstring>", settings=settings)
    parser.parse(text, document)
    return stream.getvalue().splitlines()


def test_source_docstrings_have_closed_inline_markup():
    settings, parser = _make_parser()
    failures = []
    checked = 0
    for path in sorted(PACKAGE_ROOT.rglob("*.py")):
        if any(part in _SKIP_DIRS for part in path.parts):
            continue
        for location, text in _iter_docstrings(path):
            checked += 1
            for line in _parse_warnings(text, settings, parser):
                if any(marker in line for marker in _UNCLOSED_MARKERS):
                    failures.append(f"{location}: {line.strip()}")

    # 扫描范围为空说明路径解析错了，否则这个守卫会默默通过
    assert checked > 0, f"no docstrings found under {PACKAGE_ROOT}"
    assert not failures, "docstring 行内标记未闭合（Sphinx -W 会失败）:\n" + "\n".join(failures)


def test_detector_flags_known_bad_markup():
    """守卫自检：历史上真实打红 docs job 的写法必须被捕获（否则守卫是空的）."""
    settings, parser = _make_parser()

    bad_docstrings = [
        # f9b72fd 打入 ``all``=…：结束标记后紧跟 ``=``（数学符号，不认标点）
        ":param fail_on: ``all``=所有类别退化都阻断；``deterministic``=只有",
        # 行内字面量内容以空格结尾：``INFO ``（结束标记前不允许空白）
        "构造固定宽度前缀：``INFO `` 或 ``HH:MM:SS INFO ``.",
        # 结束标记后紧跟全角括号：``HH:MM:SS INFO``（…
        "构造固定宽度前缀：``INFO`` 或 ``HH:MM:SS INFO``（右侧补齐空格）.",
    ]
    for text in bad_docstrings:
        lines = _parse_warnings(text, settings, parser)
        assert any(marker in line for line in lines for marker in _UNCLOSED_MARKERS), (
            f"检测器未捕获已知错误写法: {text!r}"
        )
