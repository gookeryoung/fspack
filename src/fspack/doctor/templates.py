"""``fsp doctor --test`` 模板构建测试与基准剖析.

从 ``assets/templates/`` 加载所有项目模板，逐个复制到临时目录并执行
:func:`fspack.builder.build`，收集成功/失败/耗时/产物大小/运行验证结果，
输出汇总表格。``--test -P`` 时每个模板启用 ``profile=True`` 输出各阶段
耗时报告，并将一次运行聚合为单个剖析日志落盘并与历史对比
（见 :mod:`fspack.doctor.bench`），与 ``fsp b -P/-PC``/``fsp r -P/-PC``
的剖析日志体系对齐。

运行验证统一用超时策略处理 CLI/GUI/Web 应用，无需依赖 ``app_type``：

- 进程自行退出且退出码 ``0`` → 成功（CLI 正常执行完成）
- 进程自行退出且退出码非 ``0`` → 失败（启动崩溃，捕获 stderr 首行）
- 超时未退出 → 视为成功（GUI/Web 进入事件循环不退出），主动终止

debug 模式优先用 embed python + 入口包装器（模拟 ``fsp r --debug``）：
console 子系统 stdout 可见，wrapper 设置 Qt 插件路径、Tcl/Tk 环境变量、
site-packages sys.path 等，避免 GUI 应用因环境变量缺失启动失败。debug
模式不可用时回退直跑 loader exe（Linux 下 ``.exe`` 用 wine）。

汇总表格与性能分析渲染已拆分至 :mod:`fspack.doctor.template_report`。
"""

from __future__ import annotations

import logging
import os
import shutil
import subprocess
import tempfile
import time
from collections.abc import Mapping
from pathlib import Path
from typing import TYPE_CHECKING

from fspack.doctor.bench import _save_and_compare_bench
from fspack.doctor.envs import _dir_size, _format_size
from fspack.doctor.models import TemplateBuildResult, TemplateRunResult
from fspack.doctor.template_report import _print_template_build_summary
from fspack.packaging.profile_log import ProfileOptions
from fspack.templates.registry import _TEMPLATE_SKIP_DIRS, _TEMPLATE_SKIP_SUFFIXES
from fspack.ui.console import console

if TYPE_CHECKING:
    from fspack.templates.registry import Template

__all__ = [
    "_build_debug_cmd",
    "_build_run_cmd",
    "_build_single_template",
    "_filter_platform_supported",
    "_find_debug_python",
    "_find_dist_exe",
    "_find_wrapper",
    "_platform_skip_reason",
    "_run_template",
    "run_doctor_test",
]

_logger = logging.getLogger(__name__)

# frozen 不可变单例，作为 run_doctor_test profile 参数的默认值安全共享
_DEFAULT_PROFILE = ProfileOptions()

# 运行验证超时（秒）：CLI 应用通常 <1s 退出，GUI/Web 进入事件循环不退出。
# 5s 给慢启动足够余量，超时后视为「启动成功」（GUI 正常运行）并主动终止。
# 注入 FSPACK_TIMING=1 后 GUI 模板由 wrapper 自终止钩子在进入界面后自然
# 退出（duration_sec 为真实启动耗时），超时仅为钩子未覆盖框架的兜底。
_RUN_TIMEOUT_SEC = 5.0

# stdout/stderr 首行截断长度：报告只展示足以判断「确实有输出」的片段
_OUTPUT_SNIPPET_MAX = 200

# 终止进程后的等待时间（秒）：terminate 后给进程 2s 清理，仍不退出则 kill。
_TERMINATE_GRACE_SEC = 2.0

# copytree 复制模板时跳过的目录：在 registry 扫描过滤（node_modules/__pycache__ 等）
# 基础上追加构建产物目录（dist/deploy 为 ``fsp b`` 与前端构建输出）。模板源目录中
# 这些均为本地测试残留（git 已忽略），带入 doctor 临时环境会破坏构建语义——
# node_modules 含 pnpm 硬链接且 virtualStoreDir 路径不匹配，触发交互式询问在
# 非 TTY 下挂起直至超时；dist/deploy 非空会让前端阶段误判产物就绪跳过构建。
_COPY_IGNORE_DIRS: frozenset[str] = _TEMPLATE_SKIP_DIRS | frozenset({"dist", "deploy"})


def _copy_ignore(_src: str, names: list[str]) -> set[str]:
    """copytree ignore 回调：跳过本地开发/构建残留目录与编译产物文件.

    :param _src: copytree 传入的源目录（未使用）
    :param names: 当前层级目录条目名列表
    :return: 应忽略的条目名集合
    """
    return {n for n in names if n in _COPY_IGNORE_DIRS or Path(n).suffix in _TEMPLATE_SKIP_SUFFIXES}


def _find_dist_exe(proj_dir: Path, name: str) -> Path | None:
    """在 ``proj_dir/dist/`` 下查找项目可执行文件.

    与 :func:`fspack.runner._find_exe` 同逻辑，但接收 ``proj_dir`` 而非
    project（doctor 在临时工作目录下构建，project 路径即 ``proj_dir``）。

    Linux 优先原生无后缀可执行文件，回退 ``.exe`` （用 wine 运行）；
    Windows/macOS 仅查 ``.exe``。

    :param proj_dir: 项目根目录（含 ``dist/``）
    :param name: 可执行文件名（取自 ``pyproject.toml`` 的 ``name``）
    :return: 可执行文件路径或 ``None`` （未找到）
    """
    from fspack.core.platform import Platform, detect_platform

    dist = proj_dir / "dist"
    candidates: list[Path]
    if detect_platform() is Platform.LINUX:
        candidates = [dist / name, dist / f"{name}.exe"]
    else:
        candidates = [dist / f"{name}.exe"]
    for cand in candidates:
        if cand.is_file():
            return cand
    return None


def _build_run_cmd(exe: Path) -> list[str]:
    """构造运行命令：Linux 下 ``.exe`` 用 wine，原生可执行文件直跑.

    与 :func:`fspack.runner._build_cmd` 同逻辑，独立于 runner 模块以避免
    doctor ↔ runner 循环依赖。wine 不在 PATH 时回退字符串 ``"wine"``，
    :func:`_run_template` 会捕获 :class:`FileNotFoundError` 报告未安装。

    仅作为 debug 模式不可用时的回退方案（直跑 loader exe）。
    """
    from fspack.core.platform import Platform, detect_platform

    if exe.suffix == ".exe" and detect_platform() is Platform.LINUX:
        wine = shutil.which("wine") or "wine"
        return [wine, str(exe)]
    return [str(exe)]


def _find_debug_python(proj_dir: Path, py_version: str | None = None) -> Path | None:
    """查找 debug 模式用的 embed python 路径.

    Windows 用 ``dist/runtime/python.exe``，Linux/macOS 用
    ``dist/runtime/python/bin/python3.X`` （standalone python）。

    Linux/macOS 侧用 glob 枚举 ``bin/`` 下条目后按候选集精确匹配
    （``pythonX.Y`` > ``pythonX`` > ``python3`` > ``python``），避免
    ``python3.11-config`` 等带后缀工具被 ``sorted(glob)[0]`` 误选。
    """
    from fspack.core.platform import Platform, detect_platform

    dist = proj_dir / "dist"
    if detect_platform() is Platform.WINDOWS:
        py = dist / "runtime" / "python.exe"
        return py if py.is_file() else None
    # 延迟导入：复用 runner 的候选集匹配实现，避免模块级拉起 runner 及其重依赖
    from fspack.runner import _find_bin_python

    return _find_bin_python(dist, py_version)


def _find_wrapper(proj_dir: Path, name: str) -> Path | None:
    """查找入口包装器 ``dist/_entry_<name>.py`` 路径."""
    wrapper = proj_dir / "dist" / f"_entry_{name}.py"
    return wrapper if wrapper.is_file() else None


def _build_debug_cmd(
    proj_dir: Path,
    name: str,
    py_version: str | None = None,
) -> tuple[list[str], dict[str, str]] | None:
    """构造 debug 模式运行命令：embed python + 入口包装器.

    模拟 ``fsp r --debug`` 行为：用 console 子系统的 embed python 直跑
    ``_entry_<name>.py`` 包装器，使 stdout/stderr 可见（GUI subsystem
    下被 Windows 吞掉），且 wrapper 设置 Qt 插件路径、Tcl/Tk 环境变量、
    site-packages sys.path 等，避免 GUI 应用（PySide2/PyQt5/tkinter）
    因环境变量缺失启动失败。

    与直跑 loader exe 的差异：

    - debug 模式用 console 子系统，``print`` 输出可见，便于诊断
    - Linux 用原生 standalone python（不需 wine），避免 wine 下 GUI 应用
      缺 X11/Qt 插件路径问题
    - wrapper 显式设置 ``PYTHONHOME`` （Linux）使 standalone python 找到标准库

    :param proj_dir: 项目根目录（含 ``dist/``）
    :param name: 入口名（``pyproject.toml`` 的 ``name``）
    :param py_version: 项目 Python 版本（如 ``3.11.9``），用于 Linux/macOS
        侧 ``bin/`` 下解释器候选集精确匹配；``None`` 时仅匹配通用候选名
    :return: ``(cmd, env)`` 或 ``None`` （wrapper/embed python 缺失，调用方回退直跑 exe）
    """
    from fspack.core.platform import Platform, detect_platform

    py = _find_debug_python(proj_dir, py_version)
    wrapper = _find_wrapper(proj_dir, name)
    if py is None or wrapper is None:
        return None
    cmd = [str(py), str(wrapper)]
    env: dict[str, str] = {**os.environ, "PYTHONUNBUFFERED": "1"}
    if detect_platform() is not Platform.WINDOWS:
        env["PYTHONHOME"] = str(proj_dir / "dist" / "runtime" / "python")
    return cmd, env


def _first_nonempty_line(text: str | None) -> str:
    """返回文本首个非空行（截断到 :data:`_OUTPUT_SNIPPET_MAX`）."""
    line = next((ln for ln in (text or "").splitlines() if ln.strip()), "")
    return line[: _OUTPUT_SNIPPET_MAX - 3] + "..." if len(line) > _OUTPUT_SNIPPET_MAX else line


def _has_gui_ready(stderr: str | None) -> bool:
    """wrapper 是否输出 ``gui_ready`` 打点（GUI 首帧上屏后自终止）."""
    return any(line.startswith("[fspack timing] gui_ready") for line in (stderr or "").splitlines())


def _run_template(
    cmd: list[str],
    env: Mapping[str, str] | None = None,
    *,
    timeout: float = _RUN_TIMEOUT_SEC,
) -> TemplateRunResult:
    """运行已构建的可执行文件，验证可调用性.

    统一用超时策略处理 CLI/GUI/Web 应用，无需依赖 ``app_type`` 字段：

    - 进程自行退出且退出码 ``0`` → 成功（CLI 正常执行完成，或 GUI 由
      wrapper 自终止钩子在「进入界面」后自然退出——见下）
    - 进程自行退出且退出码非 ``0`` → 失败（启动崩溃，捕获 stderr 首行，
      跳过 ``[fspack`` 开头的打点行）
    - 超时未退出 → 视为成功（GUI/Web 进入事件循环不退出），
      主动 ``terminate`` + ``kill``，``exit_code=None``

    注入 ``FSPACK_TIMING=1`` 激活 wrapper 的 GUI 事件循环自终止钩子
    （Qt ``QApplication.exec``/tkinter ``Tk.mainloop`` 进入前打点并返回）：
    GUI 模板「进入界面后自行终止」，``duration_sec`` 为真实启动耗时而非
    超时阈值；钩子未覆盖的框架仍走超时兜底。CLI 应用不受该环境变量影响
    （wrapper 仅输出打点行，退出行为不变）。

    :param cmd: 运行命令（debug 模式为 ``[python, wrapper]``，回退为 ``[exe]``/``[wine, exe]``）
    :param env: 环境变量（debug 模式含 ``PYTHONHOME``/``PYTHONUNBUFFERED``），
        ``None`` 继承当前环境；无论来源均追加 ``FSPACK_TIMING=1``
    :param timeout: 超时秒数（默认 :data:`_RUN_TIMEOUT_SEC`）
    :return: 运行验证结果
    """
    run_env = {**(env or os.environ), "FSPACK_TIMING": "1"}
    start = time.perf_counter()
    try:
        proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            env=run_env,
        )
    except (OSError, ValueError) as exc:
        elapsed = time.perf_counter() - start
        return TemplateRunResult(
            success=False,
            timed_out=False,
            exit_code=None,
            duration_sec=elapsed,
            error=f"启动失败: {exc}",
        )

    try:
        stdout, stderr = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        # 超时未退出 → 视为 GUI/Web 事件循环正常运行，主动终止
        proc.terminate()
        try:
            stdout, stderr = proc.communicate(timeout=_TERMINATE_GRACE_SEC)
        except subprocess.TimeoutExpired:
            proc.kill()
            stdout, stderr = proc.communicate()
        elapsed = time.perf_counter() - start
        _logger.debug("模板运行超时（视为 GUI/Web 事件循环正常）: %s", " ".join(cmd))
        return TemplateRunResult(
            success=True,
            timed_out=True,
            exit_code=None,
            duration_sec=elapsed,
            gui_ready=_has_gui_ready(stderr),
            stdout_first_line=_first_nonempty_line(stdout),
        )

    elapsed = time.perf_counter() - start
    if proc.returncode == 0:
        return TemplateRunResult(
            success=True,
            timed_out=False,
            exit_code=0,
            duration_sec=elapsed,
            gui_ready=_has_gui_ready(stderr),
            stdout_first_line=_first_nonempty_line(stdout),
        )
    # stderr 首个非打点行做错误信息（[fspack 开头的 loader/wrapper/timing
    # 打点行是正常输出，不能当错误展示）；超 200 字符截断
    stderr_first = next(
        (ln for ln in (stderr or "").splitlines() if ln and not ln.startswith("[fspack")),
        "",
    )
    if len(stderr_first) > 200:
        stderr_first = stderr_first[:197] + "..."
    _logger.warning("模板运行失败 %s: 退出码 %s", " ".join(cmd), proc.returncode)
    return TemplateRunResult(
        success=False,
        timed_out=False,
        exit_code=proc.returncode,
        duration_sec=elapsed,
        error=stderr_first or f"退出码 {proc.returncode}",
        gui_ready=_has_gui_ready(stderr),
        stdout_first_line=_first_nonempty_line(stdout),
    )


def _platform_skip_reason(tpl: Template) -> str | None:
    """当前平台无法满足模板 ``requires-python`` 时返回跳过原因，可构建返回 ``None``.

    与 :func:`fspack.builder.build` 内 :func:`resolve_py_version` 同判据：按目标
    平台取已知版本表（Linux/macOS 为 standalone，Windows 为 embed），无任何已知
    版本满足约束即跳过。典型场景：PySide2 模板 ``requires-python >=3.8,<3.10``，
    Linux 无 3.8/3.9 standalone 运行时（EOL，astral-sh 不再发布），Windows embed
    仍可正常构建——跳过而非失败，避免 doctor 在 Linux 上永久误报。
    """
    from fspack.config.versions import _satisfies, known_versions
    from fspack.core.platform import detect_platform

    versions = known_versions(detect_platform())
    if any(_satisfies(v, tpl.requires_python) for v in versions.values()):
        return None
    return f"requires-python: {tpl.requires_python}，当前平台无已知兼容 python 版本"


def _filter_platform_supported(templates: list[Template]) -> tuple[list[Template], list[tuple[Template, str]]]:
    """拆分模板列表为 (可构建, 平台不支持跳过及原因)."""
    buildable: list[Template] = []
    skipped: list[tuple[Template, str]] = []
    for tpl in templates:
        reason = _platform_skip_reason(tpl)
        if reason is None:
            buildable.append(tpl)
        else:
            skipped.append((tpl, reason))
    return buildable, skipped


def _build_single_template(  # pragma: no cover
    template: Template,
    work_dir: Path,
    *,
    bench: bool = False,
) -> TemplateBuildResult:
    """构建单个模板项目，返回结果.

    :param template: 项目模板（统一 :class:`Template`，含 ``dir`` 字段用于 ``copytree``）
    :param work_dir: 临时工作目录（构建在此目录下的子目录进行）
    :param bench: ``True`` 时启用 ``profile=True``，输出详细性能报告
    """
    from fspack.builder import build
    from fspack.config import BuildOptions, ProjectInfo, get_mirror
    from fspack.core.platform import detect_platform

    proj_dir = work_dir / template.id
    shutil.copytree(template.dir, proj_dir, dirs_exist_ok=True, ignore=_copy_ignore)

    opts = BuildOptions(no_size_report=True)
    mirror = get_mirror()
    target = detect_platform()

    start = time.perf_counter()
    try:
        build(
            proj_dir,
            mirror,
            target=target,
            options=opts,
            profile=ProfileOptions(enabled=bench),
        )
    except Exception as e:
        elapsed = time.perf_counter() - start
        err_msg = str(e)[:200]
        _logger.warning("模板 %s 构建失败: %s", template.id, err_msg)
        return TemplateBuildResult(
            template_id=template.id,
            success=False,
            duration_sec=elapsed,
            error=err_msg,
        )

    elapsed = time.perf_counter() - start
    dist_dir = proj_dir / "dist"
    dist_size = _dir_size(dist_dir) if dist_dir.is_dir() else 0

    # 构建成功后解析项目入口：多入口项目产出的 exe 名是 [project.scripts]
    # 的键（如 cli/gui/web），不等于 template.name。用
    # ProjectInfo.default_entry
    # 取默认入口名（GUI 优先、同类型按字母排序，与 `fsp r` 默认行为一致），
    # 避免多入口项目跳过运行验证。
    info = ProjectInfo.from_dir(proj_dir)
    entry_name = info.default_entry.name

    # 入口计数：按项目声明的入口逐个检查 dist 顶层产物（<name>.exe 或无后缀
    # <name>）。Linux/macOS 产物无 .exe 后缀，仅统计 *.exe 会漏计；且多入口
    # 项目（cli/gui/web）非默认入口的无后缀产物也须计入，故按入口名精确匹配
    if dist_dir.is_dir():
        entry_count = sum(
            1 for ep in info.all_entries if (dist_dir / f"{ep.name}.exe").is_file() or (dist_dir / ep.name).is_file()
        )
    else:
        entry_count = 0

    # 运行验证：优先用 debug 模式（embed python + wrapper），模拟 `fsp r --debug`：
    # console 子系统 stdout 可见，wrapper 设置 Qt 插件路径、Tcl/Tk 环境变量、
    # site-packages sys.path 等，避免 GUI 应用因环境变量缺失启动失败。
    # debug 模式不可用（wrapper/embed python 缺失）时回退直跑 loader exe。
    debug = _build_debug_cmd(proj_dir, entry_name, info.py_version)
    if debug is not None:
        cmd, env = debug
        run_result = _run_template(cmd, env)
    else:
        exe = _find_dist_exe(proj_dir, entry_name)
        if exe is not None:
            run_result = _run_template(_build_run_cmd(exe))
        else:
            run_result = None
        if exe is None and entry_count > 0:
            _logger.debug("模板 %s 未找到入口 %s 的可执行文件，跳过运行验证", template.id, entry_name)

    return TemplateBuildResult(
        template_id=template.id,
        success=True,
        duration_sec=elapsed,
        dist_size=dist_size,
        entry_count=entry_count,
        run_result=run_result,
    )


def run_doctor_test(  # pragma: no cover
    profile: ProfileOptions = _DEFAULT_PROFILE, *, keep: bool = False
) -> None:
    """运行所有项目模板构建，打印汇总结果，可选基准剖析落盘与历史对比.

    从 ``assets/templates/`` 加载所有项目模板，逐个复制到临时目录并执行
    :func:`fspack.builder.build`，收集成功/失败/耗时/产物大小/运行验证
    结果，输出汇总表格。用于验证打包流程对所有模板项目的兼容性，CI 中
    可作为回归门禁。

    ``profile.enabled=True`` （``--test -P``）时，每个模板启用
    ``profile=True`` 输出各阶段耗时报告，汇总表格追加性能分析（耗时
    排名、产物大小排名、总时间），并将一次运行聚合为单个剖析日志落盘
    （默认 ``<当前目录>/.benchmarks/fsp-d-<时间戳>.json``），
    ``profile.compare`` 指定时与历史 ``fsp-d-*`` 日志对比（趋势表/
    ``last``/近 N 次/基准路径），与 ``fsp b -P/-PC``、``fsp r -P/-PC``
    的剖析日志体系对齐（见 :func:`fspack.doctor.bench._save_and_compare_bench`）。

    用于建立性能基准，后续优化措施可与此基准对比评估效果。

    :param profile: 基准剖析日志选项（``-P``/``-PO``/``-PC``）
    :param keep: 保留临时构建目录（``--keep``），便于查看模板产物/生成文件
    """
    from fspack.templates import list_templates

    templates = list(list_templates(role="doctor"))
    if not templates:
        console.warn("未找到项目模板")
        return

    buildable, skipped = _filter_platform_supported(templates)
    console.step(f"模板构建测试（{len(buildable)} 个模板）")
    for tpl, reason in skipped:
        console.rich.print(f"  [yellow]-[/yellow] 跳过 {tpl.id}: {reason}")

    results: list[TemplateBuildResult] = []
    bench_start = time.perf_counter()

    tmp_dir: tempfile.TemporaryDirectory[str] | None = None
    if keep:
        work_dir = Path(tempfile.mkdtemp(prefix="fsp-doctor-test-"))
    else:
        tmp_dir = tempfile.TemporaryDirectory(prefix="fsp-doctor-test-")
        work_dir = Path(tmp_dir.name)
    try:
        for i, tpl in enumerate(buildable, 1):
            console.rich.print(f"[cyan][{i}/{len(buildable)}][/cyan] 构建 {tpl.id} ...")
            result = _build_single_template(tpl, work_dir, bench=profile.enabled)
            results.append(result)
            if result.success:
                console.rich.print(
                    f"  [green]√[/green] 成功 ({result.duration_sec:.1f}s, {_format_size(result.dist_size)})"
                )
            else:
                console.rich.print(f"  [red]×[/red] 失败: {result.error}")
    finally:
        if tmp_dir is not None:
            tmp_dir.cleanup()
        else:
            console.step(f"模板构建目录已保留: {work_dir}")

    wall_time = time.perf_counter() - bench_start
    _print_template_build_summary(results, bench=profile.enabled)
    if profile.enabled:
        _save_and_compare_bench(results, wall_time, profile)
