"""公开 Python API 契约测试."""

from __future__ import annotations

from fspack import api


def test_public_api_exports_are_callable() -> None:
    """``fspack.api`` 的 __all__ 与可调用符号保持稳定."""
    assert set(api.__all__) == {
        "ReleaseRequest",
        "RunOptions",
        "build",
        "build_release",
        "clean_dist",
        "resolve_project_info",
        "run",
    }
    for name in api.__all__:
        assert callable(getattr(api, name)), name
