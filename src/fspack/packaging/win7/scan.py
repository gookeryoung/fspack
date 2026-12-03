"""dist 产物 Win7 兼容门禁：loader exe 硬门禁 + dist 全量扫描报告 + shim 自动注入.

P1 产物门禁补全的三道防线（配合 win7_dll 的 python3XX.dll 门禁形成完整链路）：

- :func:`enforce_win7_loaders`：loader exe 导入表校验，违规抛
  :class:`Win7ScanError` 阻断构建。loader 由 fspack 内置 C 源码 + mingw
  编译，若引入 Win8+ API 属 fspack 自身回归，必须在构建期立即暴露，
  不允许带病出包。
- :func:`scan_dist_win7`：dist 下全部 ``.dll``/``.pyd``/``.exe`` 导入表
  扫描。第三方依赖（site-packages 的 pyd/dll）与 Nuitka 用户产物违规
  无法自动修复（只能更换依赖版本），故不阻断构建，聚合渲染为文本报告
  （``dist/release/win7-compat-report.txt``）供人工决策。python3XX.dll
  已由 :func:`fspack.packaging.win7.dll.ensure_win7_dll` 单独硬门禁。
- :func:`inject_win7_shims`：扫描后自动将内置 shim DLL 注入 ``runtime/``
  目录。当前支持三类 shim：``api-ms-win-core-path-l1-1-0.dll`` （Win8+
  PathCch*）、``api-ms-win-core-synch-l1-2-0.dll`` （Win8+ WaitOnAddress +
  Sleep/SleepEx 转发到 kernel32，源自 cndb 的 stub.c）、``bcryptprimitives.dll``
  （Win10+ ProcessPrng，Rust 1.78+ wheel 硬链接）。
  注入目标为 ``dist/runtime/`` （fspack loader 用 ``SetDllDirectoryW``
  把 DLL 搜索路径指向 runtime/，python3XX.dll 及其传递依赖只从 runtime/
  查找——dist 根目录的 shim 不会生效）。runtime_stage 会在 runtime 准备
  阶段无条件注入全部 3 个 shim，本函数作为 executor 阶段的补充，按扫描
  结果按需注入。
- kernel32 的 Win8+ 函数导入（pydantic-core 2.18+ / libpq 等，KnownDLL
  无法遮蔽）由 :func:`fspack.packaging.win7.patch.patch_dist_win7` 在扫描
  **之前**原地改名为 Win7 原生等价函数，扫描阶段只做复核——报告中的
  违规即改写后仍不兼容的剩余项。

报告包含：违规文件与 API 明细、需 shim 文件数、已注入 shim 列表、
api-ms-win-crt-* 依赖提示（Win7 SP1 需 KB2999226 UCRT）。
"""

from __future__ import annotations

import logging
import os
import shutil
import sys
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import cast

from fspack.core import logutil
from fspack.core.exceptions import FspackError
from fspack.packaging import action_cache
from fspack.packaging.win7 import check as _check_mod
from fspack.packaging.win7.check import (
    PeParseError,
    Win7ApiViolation,
    Win7CheckResult,
    check_win7_imports,
)
from fspack.packaging.win7.dll import WIN7_SHIM_DLL_PATH, WIN7_SYSTEM_SHIMS

__all__ = [
    "Win7ScanError",
    "Win7ScanReport",
    "enforce_win7_loaders",
    "inject_win7_shims",
    "iter_pe_files",
    "render_win7_report",
    "scan_dist_win7",
    "write_win7_report",
]

_logger = logging.getLogger(__name__)

# 扫描的 PE 扩展名（小写）
_SCAN_SUFFIXES = frozenset({".dll", ".pyd", ".exe"})

# 排除的 dist 一级子目录：build 为编译中间产物，release 为报告输出目录
_EXCLUDE_PARTS = frozenset({"build", "release"})

# 报告输出文件名（write_win7_report 写到 dist/release/ 下）
REPORT_FILENAME = "win7-compat-report.txt"

# 扫描结果增量缓存：dist/build/ 下（build 是编译中间产物目录，不参与扫描，
# 也不会被 NSIS 打进安装包）。缓存键为 (相对路径, size, mtime_ns)。
_SCAN_CACHE_NAME = "win7scan"
_LOADER_CACHE_NAME = "win7loaders"


def _rules_signature() -> str:
    """规则/逻辑签名：本模块与判定模块源码变化即整表失效.

    替代原先手写的 ``_SCAN_CACHE_VERSION``——API 黑名单、shim 导出校验与
    解析逻辑都在这两个模块里，源码字节变化足以覆盖"规则已更新"这一失效
    条件，避免新增一条规则却忘记升版本号而沿用旧结论。
    """
    return action_cache.fingerprint(
        "win7-rules",
        action_cache.source_digest(_check_mod),
        action_cache.source_digest(sys.modules[__name__]),
    )


class Win7ScanError(FspackError):
    """Win7 产物门禁失败（loader exe 导入表含 Win8+ 静态导入）。"""


@dataclass(frozen=True)
class Win7ScanReport:
    """dist 全量 Win7 扫描汇总（不阻断构建，供报告渲染）.

    scanned 为成功解析的 PE 数；skipped 为扩展名匹配但解析失败（非 PE/
    截断）的文件名；violations 为存在违规的文件结果（ok=False）；
    injected_shims 为本次注入的 shim DLL 文件名（dist 根目录下已存在的
    shim 也包含在内）；patched 为扫描前导入表原地改名的文件记录
    （(相对路径, ("KERNEL32.dll!旧名→新名", ...)) 元组）；shim_names 为
    扫描发现的 shim 需求名（小写，供 inject_win7_shims 复用免重扫）。
    """

    scanned: int = 0
    skipped: tuple[str, ...] = ()
    violations: tuple[Win7CheckResult, ...] = ()
    shim_files: int = 0
    ucrt_files: int = 0
    injected_shims: tuple[str, ...] = ()
    patched: tuple[tuple[str, tuple[str, ...]], ...] = ()
    shim_names: frozenset[str] = frozenset()
    dist_dir: Path | None = None
    cache_hits: int = 0

    @property
    def ok(self) -> bool:
        """是否全部通过（无违规文件）。"""
        return not self.violations


def _is_pe_name(name: str) -> bool:
    """按后缀判定 PE 候选，语义等同 ``name.suffix.lower() in _SCAN_SUFFIXES``。

    手写 ``rpartition`` 而非 ``Path(name).suffix``/``os.path.splitext``：热路径对
    每个目录项都要判定一次，省去 Path 构造（``.dll`` 这类纯点前缀名与 pathlib
    一致地视为无后缀）。
    """
    stem, dot, ext = name.rpartition(".")
    return bool(dot and stem) and f".{ext.lower()}" in _SCAN_SUFFIXES


def _walk_pe_files(dir_path: Path, *, top_level: bool) -> Iterator[Path]:
    """深度优先 yield ``dir_path`` 下的 PE 文件；``top_level`` 时跳过一级 ``build``/``release``。

    ``os.scandir`` 的 ``DirEntry`` 复用目录项自带的类型信息，避免
    ``Path.rglob`` + ``Path.is_file()`` 对每个文件重复 stat 与路径解析；
    一级子目录命中排除集时整棵子树不进入（rglob 会先遍历再过滤）。
    遍历失败（权限/竞态删除）的目录静默跳过，与 rglob 行为一致。
    """
    try:
        with os.scandir(dir_path) as it:
            entries = sorted(it, key=lambda e: e.name)
    except OSError:
        return
    for entry in entries:
        try:
            if entry.is_dir(follow_symlinks=False):
                if top_level and entry.name in _EXCLUDE_PARTS:
                    continue
                yield from _walk_pe_files(Path(entry.path), top_level=False)
            elif entry.is_file(follow_symlinks=True) and _is_pe_name(entry.name):
                yield Path(entry.path)
        except OSError:
            continue


def iter_pe_files(dist_dir: Path) -> list[Path]:
    """收集 dist 下待扫描的 PE 文件（排除 build/release，排序保证确定性）.

    公开给 NSIS 生成器复用（UCRT 依赖检测遍历同一文件集合）。
    """
    return sorted(_walk_pe_files(dist_dir, top_level=True))


def _shim_signature(shim: Path | None) -> str:
    """shim 校验输入签名（路径+size+mtime_ns），shim 变化使整张缓存失效."""
    if shim is None:
        return ""
    try:
        st = shim.stat()
    except OSError:
        return f"{shim}:missing"
    return f"{shim.name}:{st.st_size}:{st.st_mtime_ns}"


def _load_cache(cache_dir: Path, name: str, signature: str) -> dict[str, dict[str, object]]:
    """读取 cache_dir 下的增量缓存；键（规则 + shim 签名）不符或损坏时返回空表."""
    rec = action_cache.load(cache_dir, name)
    if rec is None or rec["key"] != signature:
        return {}
    payload = rec.get("payload")
    entries = payload.get("files") if isinstance(payload, dict) else None
    if not isinstance(entries, dict):
        return {}
    return {k: v for k, v in entries.items() if isinstance(k, str) and isinstance(v, dict)}


def _save_cache(cache_dir: Path, name: str, signature: str, entries: dict[str, dict[str, object]]) -> None:
    """写入增量缓存（失败仅告警，不阻断构建）."""
    action_cache.save(cache_dir, name, signature, payload={"files": entries})


def _cache_key(path: Path) -> str:
    """文件缓存键：size + mtime_ns（构建产物被替换时 mtime 必变）."""
    st = path.stat()
    return f"{st.st_size}:{st.st_mtime_ns}"


def _result_to_cache(result: Win7CheckResult, key: str) -> dict[str, object]:
    """把单文件检查结果序列化为缓存条目."""
    return {
        "k": key,
        "violations": [[v.target, v.reason] for v in result.violations],
        "shim_dlls": list(result.shim_dlls),
        "shim_missing": list(result.shim_missing),
        "notes": list(result.notes),
    }


def _result_from_cache(entry: dict[str, object], path: Path) -> Win7CheckResult:
    """从缓存条目还原检查结果（键已校验，结构由 _result_to_cache 保证）."""
    violations = cast("list[list[str]]", entry.get("violations") or [])
    return Win7CheckResult(
        path=path,
        violations=tuple(Win7ApiViolation(str(v[0]), str(v[1])) for v in violations),
        shim_dlls=tuple(cast("list[str]", entry.get("shim_dlls") or [])),
        shim_missing=tuple(cast("list[str]", entry.get("shim_missing") or [])),
        notes=tuple(cast("list[str]", entry.get("notes") or [])),
    )


def scan_dist_win7(
    dist_dir: Path,
    *,
    shim: Path | None = WIN7_SHIM_DLL_PATH,
    pe_files: Iterable[Path] | None = None,
) -> Win7ScanReport:
    """扫描 dist 下全部 .dll/.pyd/.exe 的导入表 Win7 兼容性.

    单文件解析失败（非 PE/截断）跳过并记入 ``skipped``，不中断扫描；
    违规聚合到 ``violations``，由调用方决定输出报告（不阻断构建）。

    增量：每文件结果按 (size, mtime_ns) 缓存到 ``dist/build/action-win7scan.json``，
    未变更文件直接复用上次结果（热构建省去重复 PE 解析）。``shim`` 变化、
    规则源码变化（自动签名，无需手升版本号）或文件被替换时对应条目失效重扫；
    解析失败的文件不缓存。

    Args:
        dist_dir: dist 根目录（内含 runtime/、site-packages/、loader exe 等）。
        shim: api-ms-win-core-path shim 路径，用于校验 PathCch* 导出覆盖；
            传 None 跳过 shim 覆盖校验。
        pe_files: 已枚举的 PE 文件列表（与 patch 阶段共用一次遍历）；None 时
            现场遍历 dist。
    """
    signature = f"{_rules_signature()}|{_shim_signature(shim)}"
    cached = _load_cache(dist_dir / "build", _SCAN_CACHE_NAME, signature)
    fresh: dict[str, dict[str, object]] = {}
    scanned = 0
    cache_hits = 0
    skipped: list[str] = []
    violations: list[Win7CheckResult] = []
    shim_files = 0
    ucrt_files = 0
    shim_names: set[str] = set()
    for path in iter_pe_files(dist_dir) if pe_files is None else pe_files:
        rel = path.relative_to(dist_dir).as_posix()
        try:
            key = _cache_key(path)
        except OSError:
            continue
        entry = cached.get(rel)
        if entry is not None and entry.get("k") == key:
            result = _result_from_cache(entry, path)
            fresh[rel] = entry
            cache_hits += 1
        else:
            try:
                result = check_win7_imports(path, shim=shim)
            except PeParseError as exc:
                skipped.append(path.name)
                _logger.warning("Win7 扫描跳过非 PE 文件 %s: %s", path, exc)
                continue
            fresh[rel] = _result_to_cache(result, key)
        scanned += 1
        if result.shim_dlls:
            shim_files += 1
            shim_names.update(d.lower() for d in result.shim_dlls)
        if any("api-ms-win-crt" in note for note in result.notes):
            ucrt_files += 1
        if not result.ok:
            violations.append(result)
    if fresh != cached:
        _save_cache(dist_dir / "build", _SCAN_CACHE_NAME, signature, fresh)
    return Win7ScanReport(
        scanned=scanned,
        skipped=tuple(skipped),
        violations=tuple(violations),
        shim_files=shim_files,
        ucrt_files=ucrt_files,
        shim_names=frozenset(shim_names),
        dist_dir=dist_dir,
        cache_hits=cache_hits,
    )


def enforce_win7_loaders(
    exes: list[Path] | tuple[Path, ...],
    *,
    shim: Path | None = WIN7_SHIM_DLL_PATH,
    cache_dir: Path | None = None,
) -> None:
    """校验 loader exe 导入表 Win7 兼容性，违规抛 :class:`Win7ScanError` 阻断构建.

    loader 由 fspack 内置 C 源码 + mingw 交叉编译，正常只依赖 Win7 可用
    API；违规意味着 C 源码或工具链引入了 Win8+ 导入（fspack 回归），须
    立即修复而非出包。缓存命中的 exe 同样校验（PE 解析毫秒级，开销可忽略）。

    exe 缺失或非合法 PE 镜像时仅告警跳过：真实构建产物必为 mingw 生成的
    合法 PE，缺失仅出现在测试 stub 等场景，宽容处理避免误伤；核心门禁
    （Win8+ API 拦截）不受影响。

    ``cache_dir`` 非 None 时按 (size, mtime_ns) + shim 签名缓存**通过**结论到
    ``cache_dir/win7loaders.json``：loader 每次构建由 loader 缓存 ``copy2``
    到 dist（保留 mtime），未重新编译时键不变，可省去重复 PE 解析；未通过
    的 exe 不写缓存，保证每次构建都会重新报错。

    Raises:
        Win7ScanError: 任一 exe 含 Win8+ 静态导入（消息含全部违规明细）。
    """
    signature = f"{_rules_signature()}|{_shim_signature(shim)}"
    cached: dict[str, dict[str, object]] = (
        _load_cache(cache_dir, _LOADER_CACHE_NAME, signature) if cache_dir is not None else {}
    )
    fresh: dict[str, dict[str, object]] = {}
    failures: list[str] = []
    for exe in exes:
        try:
            key = _cache_key(exe)
        except OSError as exc:
            _logger.warning("Win7 门禁跳过非 PE loader %s: %s", exe, exc)
            continue
        entry = cached.get(str(exe))
        if entry is not None and entry.get("k") == key:
            fresh[str(exe)] = entry
            continue
        try:
            result = check_win7_imports(exe, shim=shim)
        except (PeParseError, OSError) as exc:
            _logger.warning("Win7 门禁跳过非 PE loader %s: %s", exe, exc)
            continue
        if result.ok:
            fresh[str(exe)] = {"k": key}
            continue
        detail = "；".join(f"{v.target}（{v.reason}）" for v in result.violations)
        failures.append(f"{exe.name}: {detail}")
    if cache_dir is not None and fresh != cached:
        _save_cache(cache_dir, _LOADER_CACHE_NAME, signature, fresh)
    if failures:
        raise Win7ScanError(
            "loader exe 导入表含 Win8+ 依赖，无法在 Win7 上加载（fspack 回归，请修复 loader 源码或工具链）:\n  "
            + "\n  ".join(failures)
        )


def inject_win7_shims(dist_dir: Path, *, needed: frozenset[str] | set[str] | None = None) -> tuple[str, ...]:
    """扫描 dist PE 导入表，自动注入内置 Win7 兼容 shim DLL 到 runtime 目录.

    覆盖三类已知 Win7 不兼容场景：

    1. **api-ms-win-core-path-l1-1-0.dll** （Win8+ PathCch* 系列）：Python 3.9+
       的 embed runtime 与部分依赖静态导入，Win7 上缺失；
    2. **api-ms-win-core-synch-l1-2-0.dll** （Win8+ WaitOnAddress/WakeByAddress*/
       Sleep/SleepEx）：Rust wheel（pydantic-core 等）静态导入，Win7 上整个
       API set DLL 不存在；shim 用 CONDITION_VARIABLE polyfill 实现
       WaitOnAddress，并转发 Sleep/SleepEx 到 kernel32（源自 cndb 的 stub.c）；
    3. **bcryptprimitives.dll** （Win10+ ProcessPrng）：Rust 1.78（2024-05）
       将 Windows 默认 target 最低 OS 提升到 Win10，之后编译的 Rust 扩展
       wheel（pydantic-core/bcrypt/cryptography/watchfiles 等）硬链接
       ProcessPrng，导致 Win7 加载失败（WinError 127）。

    **注入位置：** 目标为 ``dist_dir / "runtime"`` 而非 dist 根。fspack
    loader 调用 ``SetDllDirectoryW(runtime_dir)`` 替换默认 DLL 搜索路径后，
    python3XX.dll 及其传递依赖（含 site-packages 中 .pyd）只在 runtime/ 中
    查找——dist 根目录的 shim 不会被找到。runtime 级别的注入由
    :func:`fspack.packaging.win7.dll.inject_win7_shims` 在 runtime 准备阶段
    无条件完成（所有 3 个 shim），本函数作为 executor 阶段的补充：拿到本次
    扫描的 shim 需求名（``needed``）后按需注入，确保 site-packages 中后来
    解压的 Rust wheel 所需 shim 不遗漏，且不重复整树扫描。

    Args:
        dist_dir: dist 根目录。
        needed: 已扫描出的 shim DLL 名集合（``Win7ScanReport.shim_names``）；
            传 None 时回退为现场扫描 dist 全量 PE（兼容独立调用）。

    Returns:
        本次注入的 shim DLL 文件名元组（不含已存在跳过的）。返回空元组
        表示 dist 中无 PE 需 shim 或所有 shim 已在 runtime 中存在。

    Raises:
        OSError: 源 shim DLL 缺失或目标目录写入失败（硬错误，阻断构建）。
    """
    runtime_dir = dist_dir / "runtime"
    if not runtime_dir.is_dir():
        _logger.warning("runtime 目录不存在 %s，跳过 Win7 shim 注入（dist 结构异常）", runtime_dir)
        return ()

    # 扫描 dist PE 导入表，收集需要 shim 的 DLL 名（调用方已有扫描结果时直接复用）
    if needed is None:
        found: set[str] = set()
        for path in iter_pe_files(dist_dir):
            try:
                result = check_win7_imports(path)
            except PeParseError:
                continue
            for shim_dll in result.shim_dlls:
                low = shim_dll.lower()
                if low in WIN7_SYSTEM_SHIMS:
                    found.add(low)
        needed = found

    if not needed:
        _logger.debug("dist 下无 PE 需额外 Win7 shim，跳过注入")
        return ()

    injected: list[str] = []
    for dll_name in sorted(needed):
        src = WIN7_SYSTEM_SHIMS[dll_name]
        if not src.is_file():
            raise OSError(f"Win7 shim 源文件缺失: {src}（dll: {dll_name}）")
        dest = runtime_dir / dll_name
        if dest.is_file():
            _logger.debug("Win7 shim 已在 runtime/ 中存在，跳过: %s", dest)
            continue
        shutil.copy2(src, dest)
        _logger.info("注入 Win7 shim 到 runtime/: %s", logutil.short_path(dest))
        _logger.debug("Win7 shim 大小: %d bytes", src.stat().st_size)
        injected.append(dll_name)

    return tuple(injected)


def render_win7_report(report: Win7ScanReport) -> str:
    """把扫描汇总渲染为多行中文文本报告."""
    lines = [
        "Win7 兼容性扫描报告",
        "=" * 40,
        "扫描范围: dist 下 .dll/.pyd/.exe（排除 build/release）",
        f"扫描文件: {report.scanned}（通过 {report.scanned - len(report.violations)}，"
        f"违规 {len(report.violations)}，跳过 {len(report.skipped)}）",
        f"缓存命中: {report.cache_hits}/{report.scanned}（未变更文件复用上次解析结果）",
    ]
    for result in report.violations:
        rel = result.path.relative_to(report.dist_dir) if report.dist_dir else result.path.name
        lines.append("")
        lines.append(f"[违规] {rel}")
        lines.extend(f"  {v.target} — {v.reason}" for v in result.violations)
    lines.append("")
    if report.patched:
        lines.append(f"[已改写] 导入表 Win8+ API 原地改名（→ Win7 原生等价函数）: {len(report.patched)} 个文件")
        for rel, records in report.patched:
            lines.append(f"  {rel}")
            lines.extend(f"    {record}" for record in records)
    if report.injected_shims:
        lines.append(f"[已注入] Win7 shim DLL: {', '.join(report.injected_shims)}")
    if report.shim_files:
        lines.append(f"[提示] {report.shim_files} 个文件依赖 Win8+ 系统库（shim 已自动注入，见上方）")
    if report.ucrt_files:
        lines.append(f"[提示] {report.ucrt_files} 个文件依赖 api-ms-win-crt-* （Win7 SP1 需 KB2999226 UCRT）")
    if report.skipped:
        lines.append(f"[提示] 跳过非 PE 文件: {', '.join(report.skipped)}")
    if report.ok:
        lines.append("结论: 全部通过，产物可在 Win7 SP1 加载（前提：系统已装 UCRT）")
    else:
        lines.append(f"结论: {len(report.violations)} 个文件在 Win7 上可能无法加载，详见上方明细")
        lines.append("      （第三方依赖无法自动修复，可考虑更换依赖版本；本扫描不阻断构建）")
    return "\n".join(lines) + "\n"


def write_win7_report(report: Win7ScanReport, dist_dir: Path) -> Path:
    """渲染扫描报告并写入 ``dist/release/win7-compat-report.txt``，返回路径."""
    out_dir = dist_dir / "release"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / REPORT_FILENAME
    out_path.write_text(render_win7_report(report), encoding="utf-8")
    _logger.info("Win7 兼容报告已写入: %s", logutil.short_path(out_path))
    return out_path
