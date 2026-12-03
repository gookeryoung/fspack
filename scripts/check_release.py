"""校验版本号与发布产物（H9）.

唯一来源：``pyproject.toml`` 的 ``[project].version``。
副本：``src/fspack/__init__.py`` 的 ``__version__``（打包与运行时需要）。

用法::

    uv run python scripts/check_release.py                  # 版本一致性
    uv run python scripts/check_release.py --tag v0.7.2     # 额外校验发布 tag
    uv run python scripts/check_release.py --dist           # 额外校验 dist/ 产物
    uv run python scripts/check_release.py --dist out/dist  # 指定产物目录
"""

from __future__ import annotations

import argparse
import re
import sys
import tarfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PYPROJECT = ROOT / "pyproject.toml"
INIT = ROOT / "src" / "fspack" / "__init__.py"


def _version() -> str:
    text = PYPROJECT.read_text(encoding="utf-8")
    match = re.search(r'(?ms)^\[project\]\s*$.*?^version\s*=\s*"([^"]+)"', text)
    if match is None:
        raise SystemExit(f"{PYPROJECT}: 找不到 [project].version")
    return match.group(1)


def _check_version(version: str, tag: str) -> list[str]:
    errors: list[str] = []
    match = re.search(r'(?m)^__version__\s*=\s*"([^"]+)"', INIT.read_text(encoding="utf-8"))
    if match is None:
        errors.append(f"{INIT}: 找不到 __version__")
    elif match.group(1) != version:
        errors.append(f"版本不一致: pyproject={version} __init__={match.group(1)}")
    if tag and tag != f"v{version}":
        errors.append(f"发布 tag 不匹配: tag={tag} 期望=v{version}")
    return errors


def _check_wheel(dist: Path, version: str) -> list[str]:
    wheels = sorted(dist.glob("fspack-*.whl"))
    if len(wheels) != 1:
        return [f"期望 1 个 wheel，实际 {len(wheels)}"]

    wheel = wheels[0]
    errors = [f"wheel 文件名不含版本 {version}: {wheel.name}"] if f"-{version}-" not in wheel.name else []
    with zipfile.ZipFile(wheel) as archive:
        names = set(archive.namelist())
    for required in ("fspack/py.typed", "fspack/__init__.py"):
        if required not in names:
            errors.append(f"wheel 缺少 {required}")
    if not any(name.startswith("fspack/resources/") for name in names):
        errors.append("wheel 缺少 fspack/resources/")
    return errors


def _check_sdist(dist: Path, version: str) -> list[str]:
    sdists = sorted(dist.glob("fspack-*.tar.gz"))
    if len(sdists) != 1:
        return [f"期望 1 个 sdist，实际 {len(sdists)}"]

    sdist = sdists[0]
    errors = [f"sdist 文件名不含版本 {version}: {sdist.name}"] if f"-{version}" not in sdist.name else []
    with tarfile.open(sdist) as archive:
        names = set(archive.getnames())
    # sdist 内文件带顶层 `fspack-<version>/` 前缀
    suffixes = {"/".join(name.split("/")[1:]) for name in names}
    for required in ("pyproject.toml", "README.md", "src/fspack/__init__.py"):
        if required not in suffixes:
            errors.append(f"sdist 缺少 {required}")
    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="校验 fspack 版本号与发布产物")
    parser.add_argument("--tag", default="", help="发布 tag（如 v0.7.2）")
    parser.add_argument("--dist", nargs="?", const="dist", default=None, help="校验 dist 产物（默认 dist/）")
    args = parser.parse_args(argv)

    version = _version()
    errors = _check_version(version, args.tag)

    if args.dist is not None:
        dist = Path(args.dist)
        if not dist.is_absolute():
            dist = ROOT / dist
        if not dist.is_dir():
            errors.append(f"dist 目录不存在: {dist}")
        else:
            errors.extend(_check_wheel(dist, version))
            errors.extend(_check_sdist(dist, version))

    if errors:
        print("RELEASE CHECK FAIL")
        for error in errors:
            print(f"  - {error}")
        return 1

    suffix = f"，tag {args.tag}" if args.tag else ""
    suffix += "，wheel + sdist" if args.dist is not None else ""
    print(f"RELEASE CHECK OK: {version}{suffix}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
