"""dep_analyzer 子模块共享的 facade dispatch 与外部工具调用."""

from __future__ import annotations

import logging
import subprocess as _default_subprocess
from pathlib import Path
from typing import Any

__all__ = ["_D", "_run_tool"]

# dep_analyzer facade 延迟 dispatch：subprocess 模块 patch 点
_da_mod_holder: list[Any] = [None]


def _D(attr_name: str, fallback: Any) -> Any:
    """从 ``fspack.packaging.dep_analyzer`` 取模块属性，取不到时回退 fallback."""
    mod = _da_mod_holder[0]
    if mod is None:
        try:
            from fspack.packaging import dep_analyzer as _da_mod

            mod = _da_mod
            _da_mod_holder[0] = mod
        except ImportError:
            return fallback
    return getattr(mod, attr_name, fallback)


def _run_tool(
    cmd: list[str],
    path: Path,
    *,
    tool: str,
    logger: logging.Logger,
) -> _default_subprocess.CompletedProcess[str] | None:
    """执行依赖解析命令；超时 / 缺失 / 非零退出返回 None 并记录 warning."""
    subprocess_dispatch: Any = _D("subprocess", _default_subprocess)
    try:
        result = subprocess_dispatch.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
    except _default_subprocess.TimeoutExpired:
        logger.warning("%s 解析超时（10s），跳过: %s", tool, path)
        return None
    except OSError as e:
        logger.warning("%s 调用失败，跳过: %s（%s）", tool, path, e)
        return None

    if result.returncode != 0:
        return None
    return result
