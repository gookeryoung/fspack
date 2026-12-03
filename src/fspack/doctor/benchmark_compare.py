"""pytest-benchmark 最佳基准对比：扫描历史 JSON，与当前运行对比判退化.

pytest-benchmark 的 `--benchmark-compare` 仅与上一次运行对比，GitHub Actions
共享机器性能波动 12-29% 时易误报退化。本模块扫描 `.benchmarks/` 下所有历史
pytest-benchmark 格式 JSON，按测试名找最小 median 作为最佳基准，当前运行与
最佳对比，超过阈值报退化。

支持按基线类别分组对比：不同类别的测试有不同的 StdDev 特性，单一全局阈值会让
确定性高的测试（StdDev <1%）容差过大，让 I/O 抖动大的测试（StdDev 5-27%）
误报频繁。按类别设阈值后，确定性测试可用 10% 严格阈值，抖动测试用 15-25%
宽松阈值，减少误报同时保留检测灵敏度。判定退化时除固定绝对噪声下限外，还以
本轮实测 stddev 兜底：median 差在一个标准差以内不判退化。

系统性退化判定只统计"对 runner 抖动敏感"的测试：mock ``time.sleep`` 的类别
（:attr:`BenchmarkCategory.deterministic`）耗时与机器负载无关，一旦退化即视为
真实代码回归信号，不做抖动豁免。

与 :mod:`fspack.doctor.bench` 的关系：后者处理 doctor 自身模板构建基准剖析
（schema `fspack/doctor-bench-profile/1`，落盘 `fsp-d-*.json`），本模块
处理 pytest-benchmark 原生 JSON（`{"benchmarks": [...]}`）。两类 JSON 同目录
共存但结构完全不同，本模块解析时跳过非 pytest-benchmark 格式的 JSON（如
doctor / profile_log 系列）。

CLI 入口见 :func:`compare_entry`，由 ``fspack.cli._run_doctor`` 在 doctor 子
命令 `--bench-compare` 触发。

退出码：0=无退化或无历史基线，1=有退化超过阈值。
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

__all__ = [
    "DEFAULT_CATEGORIES",
    "DEFAULT_THRESHOLD",
    "BenchmarkCategory",
    "BenchmarkEntry",
    "ComparisonReport",
    "ComparisonRow",
    "compare",
    "compare_entry",
    "print_report",
]

# 全局退化阈值默认值：median 超过最佳基准 25% 视为退化
# 用于未匹配任何类别的测试，GitHub Actions 共享机器性能波动可达 12-29%，
# 25% 容忍正常抖动。匹配类别的测试使用类别专属阈值（见 DEFAULT_CATEGORIES）
DEFAULT_THRESHOLD = 25.0

# 绝对噪声下限（秒）：median 绝对差低于此值不判退化，即使百分比超阈值
# stat 密集微基准（如 source_fingerprint ~150µs，50 个文件的 mtime/size 哈希）
# 的调度/文件系统抖动绝对量在几十 µs 内，但相对量可达 10-27%——纯相对判定
# 会把 µs 级抖动放大成百分比误报（实测 run：Δ=+17µs 判 +12.2% 超过 core
# 10% 阈值导致 CI 失败，本地复跑同代码 median 反而更快）。下限只抑制"绝对
# 差极小"的退化判定，真实代码退化（数倍变慢）绝对差远超下限仍会被捕获。
# ms 级 I/O 类别（如 build_perf）抖动绝对量在 ms 级，全局下限不够用，
# 通过 BenchmarkCategory.noise_floor 按类别覆盖
#
# 除固定下限外，还取本轮实测 stddev 作为下限：median 差小于一个标准差时，
# 抖动与退化在统计上不可区分。2026-11-23 run 45195738275 的
# test_project_info_from_dir_baseline 实测 249.9µs（stddev 99.8µs）对历史最佳
# 191.4µs 差 +58.5µs/+30.6%，刚过 50µs 固定下限被判退化，但 Δ 仅 0.59 个
# 标准差；同 run 内 mock sleep 测试全部 ≤1.4%、其余 I/O/CPU 敏感项普遍慢
# 20-110%，属 runner 世代差异。真实退化（≥2x）绝对差仍远超 stddev。
NOISE_FLOOR_SECONDS = 5e-5

# 系统性抖动判定：抖动敏感测试只要「变慢」超过该幅度就计入广度，
# 不要求超过各自类别阈值。类别阈值（如 ast_scheduling 100%）是为
# 单测试退化设计的，跨 runner 世代整体慢 1.5-2x 时多数测试未过阈值，
# 却已构成系统性抖动。
SYSTEMIC_MIN_DELTA_PCT = 20.0


@dataclass(frozen=True)
class BenchmarkEntry:
    """单个 benchmark 测试项的单次运行记录."""

    name: str
    median: float
    min: float
    mean: float
    stddev: float
    rounds: int
    source_file: str  # 来源 JSON 文件名（便于排查）


@dataclass(frozen=True)
class BenchmarkCategory:
    """基线测试类别：按测试名正则匹配一组测试，应用统一阈值.

    不同类别的基线测试有不同的 StdDev 特性（mock sleep <1%，subprocess 5-8%，
    I/O 抖动 5-27%），单一全局阈值要么让确定性测试容差过大，要么让抖动测试
    误报频繁。按类别设阈值后可兼顾检测灵敏度与误报控制.
    """

    name: str  # 类别名（如 "nuitka_compile"）
    pattern: str  # 测试名匹配正则（re.match，需锚定 ^）
    threshold: float  # 退化阈值百分比
    description: str  # 类别说明（含 StdDev 依据）
    noise_floor: float = 0.0  # 类别专属绝对噪声下限（秒），0 用全局 NOISE_FLOOR_SECONDS
    deterministic: bool = False  # 耗时是否与 runner 负载无关（mock sleep/fake 工具链）


# 默认基线类别阈值（基于 iter-141~144 实测 StdDev 设定）
# 顺序重要：具体类别在前，core 兜底在后。_match_category 返回首个匹配
DEFAULT_CATEGORIES: tuple[BenchmarkCategory, ...] = (
    # test_perf_baseline.py AST 调度基线（test_small_files/large_files）：
    # 多文件 AST 解析含进程池启动与文件 I/O，跨 runner 实测波动 2.2-4.5x
    # （2026-11-23 前后同一份代码：small project0-serial 16.59/21.95/24.37/36.25ms，
    # large project0-serial 1.171/1.578/1.691/2.227s）。测试文件本身已声明
    # "不对跨机器耗时比值作硬断言"，故阈值设为 100%（仅捕获 ≥2x 灾难性退化），
    # 并配 ms/百 ms 级绝对下限吸收 runner 世代差异
    BenchmarkCategory(
        name="ast_scheduling_small",
        pattern=r"^test_small_files\[",
        threshold=100.0,
        description="AST 调度小样本基线，跨 runner 波动 2.2x，仅捕获 ≥2x 退化",
        noise_floor=8e-3,
    ),
    BenchmarkCategory(
        name="ast_scheduling_large",
        pattern=r"^test_large_files\[",
        threshold=100.0,
        description="AST 调度大样本基线，跨 runner 波动 2.0x，仅捕获 ≥2x 退化",
        noise_floor=0.6,
    ),
    # test_perf_baseline.py 的两个 AST 解析测试：CPU/文件系统敏感，跨 runner
    # 实测 4.28~9.27ms（2.2x）。50% 阈值 + 2ms 下限吸收抖动，仍能捕获 ≥2x 退化
    BenchmarkCategory(
        name="ast_analysis",
        pattern=r"^test_(collect_imports_and_submodules|analyze_dependencies)_baseline$",
        threshold=50.0,
        description="AST 收集/依赖分析基线，跨 runner 实测 2.2x 波动，配 2ms 下限",
        noise_floor=2e-3,
    ),
    # test_build_perf_baseline.py：含 AST 扫描与文件 I/O，StdDev 5-27%
    # noise_floor=4ms：2026-11-23 前后连续 5 次 CI run 实测绝对差 +2.23~+5.93ms
    # （基线 3.29~4.40ms 的 51-135%），1.5ms 下限已无法覆盖 runner 世代差异；
    # 4ms 下限等价于"约 2x 才告警"，与 Jitter 幅度匹配，更大规模退化仍被捕获
    BenchmarkCategory(
        name="build_perf",
        pattern=r"^test_(small|medium)_project_.*_baseline$",
        threshold=25.0,
        description="test_build_perf_baseline.py 端到端编排基线，含 AST 扫描与文件 I/O 抖动 StdDev 5-27%",
        noise_floor=4e-3,
    ),
    # test_nuitka_compile_baseline.py：mock time.sleep，StdDev <1%
    BenchmarkCategory(
        name="nuitka_compile",
        pattern=r"^test_(serial_compile|parallel_compile|ccache_hit|ccache_miss)_baseline$",
        threshold=10.0,
        description="test_nuitka_compile_baseline.py 编译基线，mock time.sleep 确定性高 StdDev <1%",
        deterministic=True,
    ),
    # test_wheel_download_baseline.py 的 pip/uv/冷下载：mock time.sleep，StdDev <1%
    BenchmarkCategory(
        name="wheel_download",
        pattern=r"^test_(pip_parallel_download|uv_parallel_download|cold_download)_baseline$",
        threshold=10.0,
        description="test_wheel_download_baseline.py 下载基线，mock time.sleep 确定性高 StdDev <1%",
        deterministic=True,
    ),
    # test_cache_hit_baseline：缓存命中分支含 50 次 is_file()，文件系统抖动 µs 级
    # 2026-11-23 run 实测 +160.6µs（+22.4%），属 stat/调度抖动；300µs 下限吸收该量级
    BenchmarkCategory(
        name="wheel_cache",
        pattern=r"^test_cache_hit_baseline$",
        threshold=10.0,
        description="wheel 缓存命中基线，含 50 次文件存在性检查，配 300µs 绝对下限",
        noise_floor=3e-4,
    ),
    # test_entry_startup_baseline.py：真实 subprocess，StdDev 5-8%
    BenchmarkCategory(
        name="entry_startup",
        pattern=r"^test_(default_startup|lazy_import_startup|no_site_startup|no_site_lazy_combined)_baseline$",
        threshold=15.0,
        description="test_entry_startup_baseline.py 启动基线，真实 subprocess 抖动 StdDev 5-8%",
    ),
    # test_loader_perf_baseline.py：真实 MinGW 编译/链接，冷构建 StdDev 5-20%，
    # 热构建仅校验复制（~20ms）；5ms 绝对下限抑制热路径毫秒级抖动
    BenchmarkCategory(
        name="loader_build",
        pattern=r"^test_loader_(single_entry_cold|multi_entry_cold|multi_entry_warm)_baseline$",
        threshold=25.0,
        description="test_loader_perf_baseline.py 多入口 loader 冷/热构建，真实 MinGW subprocess 抖动",
        noise_floor=5e-3,
    ),
    # test_perf_baseline.py 源码指纹微基准：stat 密集，跨 runner 绝对抖动大
    # noise_floor=1.2e-4（120µs）：同一份代码在 2026-11-11~12 的 CI run 实测
    # 152.4/199.5/202.9µs，最快 run（0006_main.json，11-11）为 98.5µs——相对差
    # 55-106%，绝对差 54-104µs。µs 级 stat 密集测试的绝对差落在共享 runner
    # 世代/负载抖动包络内，真实退化（数倍变慢）绝对差远超 120µs 仍会被捕获
    BenchmarkCategory(
        name="fingerprint",
        pattern=r"^test_source_fingerprint_baseline$",
        threshold=10.0,
        description="test_perf_baseline.py 源码指纹基线，stat 密集 µs 级，跨 runner 绝对抖动可达 ~100µs",
        noise_floor=1.2e-4,
    ),
    # test_perf_baseline.py 其余核心测试：确定性高 StdDev <1%
    BenchmarkCategory(
        name="core",
        pattern=(
            r"^test_(classify_entry|"
            r"slim_unpack|project_info_from_dir|project_info_from_dir_cached|"
            r"generate_wrapper_source|ensure_env_cache_hit|wheel_download_cache_hit)_baseline$"
        ),
        threshold=10.0,
        description="test_perf_baseline.py 核心场景基线，确定性高 StdDev <1%",
    ),
)


def _match_category(
    test_name: str,
    categories: tuple[BenchmarkCategory, ...] | None = None,
) -> BenchmarkCategory | None:
    """根据测试名匹配基线类别，返回首个匹配的类别.

    Args:
        test_name: benchmark 测试函数名
        categories: 类别列表，默认用 DEFAULT_CATEGORIES
    """
    if categories is None:
        categories = DEFAULT_CATEGORIES
    for cat in categories:
        if re.match(cat.pattern, test_name):
            return cat
    return None


@dataclass
class ComparisonRow:
    """对比表一行：当前运行 vs 历史最佳."""

    name: str
    current_median: float
    best_median: float
    best_source: str  # 最佳基准来源文件
    delta_pct: float  # (current - best) / best * 100，正=退化，负=提升
    is_regression: bool
    is_current_best: bool  # 当前运行即为历史最佳
    is_first_run: bool  # 仅当前运行、无历史可比
    category: str = ""  # 匹配的类别名（空表示未匹配，用全局阈值）
    threshold: float = DEFAULT_THRESHOLD  # 应用于此测试的退化阈值
    is_deterministic: bool = False  # 匹配到确定性类别（mock sleep，不受 runner 负载影响）


@dataclass
class ComparisonReport:
    """完整对比报告."""

    rows: list[ComparisonRow] = field(default_factory=list)
    current_file: str = ""
    total_benchmarks: int = 0
    regressions: int = 0
    improvements: int = 0
    no_history: int = 0  # 仅当前运行、无历史可比的测试数
    is_systemic: bool = False  # 系统性退化（机器负载波动，非代码问题）
    systemic_detail: str = ""  # 系统性退化判定依据描述


def _find_benchmark_files(bench_dir: Path) -> list[Path]:
    """递归查找 ``.benchmarks/`` 下所有 JSON 文件，按修改时间升序."""
    if not bench_dir.is_dir():
        return []
    files = sorted(bench_dir.rglob("*.json"), key=lambda p: p.stat().st_mtime)
    return files


def _parse_benchmark_file(path: Path) -> list[BenchmarkEntry]:
    """解析单个 pytest-benchmark JSON 文件，返回测试项列表.

    延迟 `import json` 避免顶层加载。

    pytest-benchmark JSON 格式::

        {
          "benchmarks": [
            {"name": "test_foo", "stats": {"median": 0.001, "min": ..., ...}}
          ]
        }

    跳过非 pytest-benchmark 格式的 JSON（如 doctor 测试自定义格式）。
    """
    import json

    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return []
    # 非 dict 根（list、string、number 等）不是 pytest-benchmark 格式，跳过
    if not isinstance(data, dict):
        return []
    benchmarks = data.get("benchmarks")
    if not isinstance(benchmarks, list):
        return []
    entries: list[BenchmarkEntry] = []
    for bm in benchmarks:
        if not isinstance(bm, dict):
            continue
        name = bm.get("name")
        stats = bm.get("stats")
        if not isinstance(name, str) or not isinstance(stats, dict):
            continue
        median = stats.get("median")
        if not isinstance(median, (int, float)) or median <= 0:
            continue
        entries.append(
            BenchmarkEntry(
                name=name,
                median=float(median),
                min=float(stats.get("min", 0)),
                mean=float(stats.get("mean", 0)),
                stddev=float(stats.get("stddev", 0)),
                rounds=int(stats.get("rounds", 0)),
                source_file=path.name,
            )
        )
    return entries


def _build_best_baseline(
    all_entries: dict[str, list[BenchmarkEntry]],
    exclude_file: str | None = None,
) -> dict[str, BenchmarkEntry]:
    """按测试名构建历史最佳基准（最小 median）.

    Args:
        all_entries: 测试名 → 所有历史运行记录
        exclude_file: 排除的来源文件名（构建最佳基准时排除当前运行）
    """
    best: dict[str, BenchmarkEntry] = {}
    for name, entries in all_entries.items():
        candidates = [e for e in entries if exclude_file is None or e.source_file != exclude_file]
        if not candidates:
            continue
        best[name] = min(candidates, key=lambda e: e.median)
    return best


def _identify_current_file(files: list[Path]) -> Path | None:
    """识别当前运行的 JSON 文件（最新修改的文件）."""
    if not files:
        return None
    return max(files, key=lambda p: p.stat().st_mtime)


def compare(
    bench_dir: Path,
    threshold: float = DEFAULT_THRESHOLD,
    categories: tuple[BenchmarkCategory, ...] | None = DEFAULT_CATEGORIES,
) -> ComparisonReport:
    """扫描 benchmark 目录，生成当前运行 vs 历史最佳的对比报告.

    Args:
        bench_dir: ``.benchmarks/`` 目录
        threshold: 全局退化阈值百分比（用于未匹配任何类别的测试）
        categories: 基线类别列表，按类别应用专属阈值。传入空元组或 None
            禁用类别分组，所有测试用全局 threshold
    """
    files = _find_benchmark_files(bench_dir)
    report = ComparisonReport()

    if not files:
        return report

    current_path = _identify_current_file(files)
    if current_path is None:
        return report
    report.current_file = current_path.name

    # 按测试名聚合所有历史运行
    all_entries: dict[str, list[BenchmarkEntry]] = {}
    for f in files:
        for entry in _parse_benchmark_file(f):
            all_entries.setdefault(entry.name, []).append(entry)

    # 当前运行记录
    current_entries = {e.name: e for e in _parse_benchmark_file(current_path)}

    # 历史最佳（排除当前运行）
    best_baseline = _build_best_baseline(all_entries, exclude_file=current_path.name)

    for name, current in current_entries.items():
        report.total_benchmarks += 1

        # 匹配类别，确定本测试的退化阈值
        cat = _match_category(name, categories) if categories else None
        cat_name = cat.name if cat else ""
        row_threshold = cat.threshold if cat else threshold
        is_deterministic = bool(cat and cat.deterministic)

        best = best_baseline.get(name)
        if best is None:
            # 无历史可比（仅当前运行）
            report.no_history += 1
            report.rows.append(
                ComparisonRow(
                    name=name,
                    current_median=current.median,
                    best_median=current.median,
                    best_source=current.source_file,
                    delta_pct=0.0,
                    is_regression=False,
                    is_current_best=True,
                    is_first_run=True,
                    category=cat_name,
                    threshold=row_threshold,
                    is_deterministic=is_deterministic,
                )
            )
            continue

        delta_pct = (current.median - best.median) / best.median * 100.0
        # 噪声下限：绝对差低于下限视为抖动，不判退化。类别专属下限
        # （ms 级 I/O 类别）优先，否则用全局 NOISE_FLOOR_SECONDS（µs 级微基准）；
        # 再取本轮实测 stddev 兜底——median 差在一个标准差以内无法区分抖动与退化
        abs_delta = current.median - best.median
        floor = max(cat.noise_floor, NOISE_FLOOR_SECONDS) if cat else NOISE_FLOOR_SECONDS
        floor = max(floor, current.stddev)
        is_regression = delta_pct > row_threshold and abs_delta >= floor
        # 当前运行是否为所有运行中最快（含当前）
        all_medians = [e.median for e in all_entries[name]]
        is_current_best = current.median <= min(all_medians)

        if is_regression:
            report.regressions += 1
        elif delta_pct < -row_threshold:
            report.improvements += 1

        report.rows.append(
            ComparisonRow(
                name=name,
                current_median=current.median,
                best_median=best.median,
                best_source=best.source_file,
                delta_pct=delta_pct,
                is_regression=is_regression,
                is_current_best=is_current_best,
                is_first_run=False,
                category=cat_name,
                threshold=row_threshold,
                is_deterministic=is_deterministic,
            )
        )

    _detect_systemic_regression(report)
    return report


def _detect_systemic_regression(report: ComparisonReport) -> None:
    """检测系统性退化：多个不相关测试同步中等幅度退化时判定为机器负载波动.

    GitHub Actions 共享机器性能波动可达 2-3x，会让多个相互独立的测试同步
    退化。真实代码退化只影响特定测试（如 AST 优化只影响 analyze_dependencies），
    不会让 collect_imports/slim_unpack/fingerprint 等无关测试同时退化。

    判定条件（同时满足）：
    - 可比测试数 ≥ 5（样本足够，避免小样本误判）
    - 无确定性类别测试退化（mock ``time.sleep`` 的耗时与 runner 负载无关，
      这类测试退化是真实代码信号，不做抖动豁免）
    - 抖动敏感测试中「变慢 > 20%」的比例 ≥ 40%（至少四成测试同步变慢）
    - 这些变慢测试的平均幅度 ≥ 20%（中等幅度，排除边缘抖动）

    阈值依据：
    - 2026-08-02 run #275：5/9 退化（56%），中位 45.9%，平均 43.2%
      （AST 收集/分析、slim 分类、指纹、ProjectInfo 解析四个不相关领域）
    - 2026-09-16 run：12/26 退化（46%），中位 21.8%，平均 23.4%
      （跨 11 个模块 3 个类别：AST/wheel/fs/pyproject/Nuitka/cache/subprocess...
       nuitka_compile / pip / uv mock sleep 测试完全没退化 <1%，
       确认为机器抖动而非真实代码退化）
    - 2026-11-23 run：整体 14/36（38.9%，差 0.4 个百分点未触发旧门槛）但
      14/29 抖动敏感测试（48.3%），平均 46.4%，退化全部落在 AST 调度/
      build_perf/缓存命中，4 个 nuitka + 3 个 mock 下载测试退化 0.2-0.5%；
      同代码跨 run 实测 small_files 16.59/21.95/24.37/36.25ms，
      build_perf 3.67~9.60ms，确认为 runner 抖动。因此退化率只按
      "抖动敏感"测试计算，mock sleep 测试仅作为真实回归信号
    - mock time.sleep 测试不受 CPU 调度影响，退化 <1% 可作为无抖动基准；
      I/O 密集测试（文件 stat/zip 解压）受调度影响大，退化幅度 12-45%。
      这种"覆盖广但幅度中等"的退化分布是机器抖动的典型特征

    用平均退化替代中位退化：中位对极端值不敏感，覆盖广的中等幅度抖动
    （12-30% 区间）会被中位拉低而漏判（本次中位 21.8% < 旧 30% 阈值）；
    平均能正确反映整体退化强度。

    判定为系统性退化时设置 ``report.is_systemic = True``，``main()`` 据此
    输出警告但不阻断 CI（exit 0），建议人工审查 artifact 确认无真实退化。
    """
    comparable = [r for r in report.rows if not r.is_first_run]
    if len(comparable) < 5:
        return

    # 确定性测试（mock sleep）退化与 runner 负载无关，直接视为真实回归信号
    if any(r.is_deterministic and r.is_regression for r in comparable):
        return

    jitter_sensitive = [r for r in comparable if not r.is_deterministic]
    if len(jitter_sensitive) < 5:
        return

    # 广度用「变慢 > 20%」而不是 is_regression：类别阈值（如 AST 调度 100%）
    # 是为单测试退化设计的，跨 runner 世代整体慢 1.5-2x 时多数测试未过
    # 各自阈值，但同样属于系统性抖动。
    slowed = [r for r in jitter_sensitive if r.delta_pct > SYSTEMIC_MIN_DELTA_PCT]
    if not slowed:
        return

    slow_rate = len(slowed) / len(jitter_sensitive)
    if slow_rate < 0.4:
        return

    avg_delta = sum(r.delta_pct for r in slowed) / len(slowed)
    if avg_delta < 20.0:
        return

    report.is_systemic = True
    report.systemic_detail = (
        f"{len(slowed)}/{len(jitter_sensitive)} 抖动敏感测试变慢"
        f"（变慢率 {slow_rate * 100:.0f}%），"
        f"平均幅度 {avg_delta:.1f}%，判定为机器负载波动"
    )


def _format_time(seconds: float) -> str:
    """格式化耗时为人类可读字符串."""
    if seconds < 1e-3:
        return f"{seconds * 1e6:.1f} µs"
    if seconds < 1.0:
        return f"{seconds * 1e3:.2f} ms"
    return f"{seconds:.3f} s"


def _format_pct(pct: float) -> str:
    """格式化百分比，正数加 ``+`` 前缀."""
    if pct > 0:
        return f"+{pct:.1f}%"
    return f"{pct:.1f}%"


def print_report(
    report: ComparisonReport,
    threshold: float,
    categories: tuple[BenchmarkCategory, ...] | None = DEFAULT_CATEGORIES,
) -> None:
    """打印对比报告表到 stdout.

    Args:
        report: 对比报告
        threshold: 全局退化阈值（用于汇总显示与未匹配类别的测试）
        categories: 启用的基线类别列表，None 表示禁用类别分组
    """
    if not report.rows:
        print("无 benchmark 结果可对比。")
        return

    print(f"\n当前运行: {report.current_file}")
    if categories:
        cat_summary = ", ".join(f"{c.name}={c.threshold:.0f}%" for c in categories)
        print(f"类别阈值: {cat_summary} | 全局阈值: {threshold:.0f}%")
    else:
        print(f"退化阈值: median > {threshold:.0f}% (类别分组已禁用)")
    print()

    # 计算列宽
    name_w = max(len(r.name) for r in report.rows)
    name_w = max(name_w, len("测试名"), 20)

    # 表头
    header = (
        f"{'测试名':<{name_w}}  {'当前 median':>14}  {'最佳 median':>14}  "
        f"{'Δ':>10}  {'阈值':>6}  {'类别':>14}  {'最佳来源':>14}  {'状态':>8}"
    )
    print(header)
    print("-" * len(header))

    for row in report.rows:
        if row.is_first_run:
            status = "首次"
        elif row.is_current_best:
            status = "最佳"
        elif row.is_regression:
            status = "退化!"
        elif row.delta_pct < -row.threshold:
            status = "提升"
        else:
            status = "正常"

        delta_str = _format_pct(row.delta_pct) if not row.is_current_best else "—"
        cat_display = row.category if row.category else "（全局）"
        print(
            f"{row.name:<{name_w}}  {_format_time(row.current_median):>14}  "
            f"{_format_time(row.best_median):>14}  {delta_str:>10}  "
            f"{row.threshold:>5.0f}%  {cat_display:>14}  "
            f"{row.best_source:>14}  {status:>8}"
        )

    print()
    print(
        f"汇总: {report.total_benchmarks} 项 | "
        f"退化 {report.regressions} | 提升 {report.improvements} | "
        f"首次 {report.no_history} | 全局阈值 {threshold:.0f}%"
    )
    if report.is_systemic:
        print(f"\n⚠ 系统性退化检测: {report.systemic_detail}")
        print("全部测试同步大幅退化，判定为机器负载波动，不阻断 CI。")
        print("建议人工审查 artifact 中的 JSON 数据确认无真实退化。")


def compare_entry(
    bench_dir: Path | None = None,
    threshold: float = DEFAULT_THRESHOLD,
    categories: tuple[BenchmarkCategory, ...] | None = DEFAULT_CATEGORIES,
    list_categories: bool = False,
    fail_on: str = "all",
) -> int:
    """CLI 入口：参数分发、执行对比、打印报告、返回退出码.

    `fsp doctor --bench-compare` 的实际执行函数（参数由 CLI 层解析后直接
    传入）。退出码语义：0=通过，1=有阻断级退化。

    :param bench_dir: benchmark JSON 目录，默认 ``Path(".benchmarks")``
    :param threshold: 全局退化阈值百分比
    :param categories: 启用的基线类别列表，传 None 禁用类别分组
    :param list_categories: True 时仅打印类别阈值并返回 0
    :param fail_on: ``all`` 表示所有类别退化都阻断；``deterministic`` 表示只有
        :attr:`BenchmarkCategory.deterministic` 类别阻断，抖动敏感项只告警
        （shared runner 上推荐，避免机器世代差异导致 CI 失败）
    :return: 退出码
    """
    if fail_on not in ("all", "deterministic"):
        raise ValueError(f"fail_on 必须是 all/deterministic，实际: {fail_on!r}")

    if list_categories:
        print("基线类别与阈值：")
        for cat in DEFAULT_CATEGORIES:
            print(f"  {cat.name:<16} 阈值 {cat.threshold:>4.0f}%  {cat.description}")
        print(f"  {'（全局）':<16} 阈值 {threshold:>4.0f}%  未匹配类别的测试用此阈值")
        return 0

    if bench_dir is None:
        bench_dir = Path(".benchmarks")

    report = compare(bench_dir, threshold, categories)
    print_report(report, threshold, categories)

    if report.is_systemic:
        # 系统性退化（机器负载波动）：输出警告但不阻断 CI
        return 0

    blocking = report.rows if fail_on == "all" else [r for r in report.rows if r.is_deterministic]
    blocking_regressions = [r for r in blocking if r.is_regression]
    jitter_regressions = [r for r in report.rows if r.is_regression and not r.is_deterministic]

    if fail_on == "deterministic" and jitter_regressions:
        print(
            f"\n提示: {len(jitter_regressions)} 项抖动敏感退化未阻断"
            "（shared runner 抖动，仅告警；需查看 artifact 人工确认）"
        )

    # 防御性兜底：report 计数与 rows 不一致时仍按计数阻断（正常路径不会出现）
    if fail_on == "all" and report.regressions > 0 and not blocking_regressions:
        print(f"\n失败: {report.regressions} 项退化超过阈值（全局 {threshold:.0f}%）")
        return 1

    if blocking_regressions:
        label = "确定性" if fail_on == "deterministic" else "全部"
        print(f"\n失败: {len(blocking_regressions)} 项{label}退化超过阈值（全局 {threshold:.0f}%）")
        for row in blocking_regressions:
            abs_delta = row.current_median - row.best_median
            print(
                f"  {row.name}  Δ={_format_pct(row.delta_pct)}（{_format_time(abs_delta)}）  "
                f"阈值={row.threshold:.0f}%  类别={row.category or '（全局）'}"
            )
        return 1
    return 0
