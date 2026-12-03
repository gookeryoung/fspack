"""`fspack.doctor.benchmark_compare` 单元测试.

CI benchmark gate 完全依赖该模块的判定逻辑，零测试覆盖是盲点。本测试守护
核心判定路径：systemic 检测阈值、最佳基线构建、JSON 解析容错、退出码语义。

模块已迁入 `src/fspack/doctor/benchmark_compare.py`，通过包导入加载。
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from fspack.doctor import benchmark_compare as cb


def _row(  # noqa: PLR0913
    name: str,
    current: float,
    best: float,
    *,
    is_regression: bool = False,
    is_first_run: bool = False,
    delta_pct: float | None = None,
    is_deterministic: bool = False,
) -> cb.ComparisonRow:
    """构造对比行，``delta_pct`` 默认按 current/best 计算."""
    if delta_pct is None:
        delta_pct = (current - best) / best * 100.0 if best > 0 else 0.0
    return cb.ComparisonRow(
        name=name,
        current_median=current,
        best_median=best,
        best_source="hist.json",
        delta_pct=delta_pct,
        is_regression=is_regression,
        is_current_best=False,
        is_first_run=is_first_run,
        is_deterministic=is_deterministic,
    )


def _report(
    rows: list[cb.ComparisonRow],
    *,
    no_history: int = 0,
    regressions: int | None = None,
) -> cb.ComparisonReport:
    """构造对比报告，``regressions`` 默认按 rows 中 is_regression 计数."""
    if regressions is None:
        regressions = sum(1 for r in rows if r.is_regression)
    return cb.ComparisonReport(
        rows=rows,
        current_file="cur.json",
        total_benchmarks=len(rows),
        regressions=regressions,
        improvements=0,
        no_history=no_history,
    )


class TestDetectSystemicRegression:
    """_detect_systemic_regression 阈值边界.

    阈值定义（2026-11-23 调整后）：
    - 可比测试数 ≥ 5
    - 无确定性类别（mock sleep）测试退化
    - 抖动敏感测试中「变慢 > 20%」的比例 ≥ 40%
    - 变慢测试的平均幅度 ≥ 20%

    阈值依据：run #275 实测 5/9 退化 + 平均 43.2% 应触发；2026-09-16 run
    12/26 退化 + 平均 23.4% 跨 11 模块确认为机器抖动，应触发但因旧阈值
    （50%/中位 30%）漏判。2026-11-23 run 整体 14/36（38.9%）但
    14/29 抖动敏感测试（48.3%）：确定性 mock sleep 测试全部正常，
    因此退化率只按抖动敏感测试计算。
    """

    def test_typical_ci_jitter_triggers_systemic(self) -> None:
        """5/9 退化 + 中位 45.9% 应触发（run #275 真实场景）."""
        # 5 个退化项：31.9, 32.2, 45.9, 49.3, 56.8（中位 45.9）
        # 4 个正常项
        rows = [
            _row("t1", 1.319, 1.0, is_regression=True, delta_pct=31.9),
            _row("t2", 1.322, 1.0, is_regression=True, delta_pct=32.2),
            _row("t3", 1.459, 1.0, is_regression=True, delta_pct=45.9),
            _row("t4", 1.493, 1.0, is_regression=True, delta_pct=49.3),
            _row("t5", 1.568, 1.0, is_regression=True, delta_pct=56.8),
            _row("t6", 1.10, 1.0, is_regression=False, delta_pct=10.0),
            _row("t7", 1.05, 1.0, is_regression=False, delta_pct=5.0),
            _row("t8", 1.20, 1.0, is_regression=False, delta_pct=20.0),
            _row("t9", 1.15, 1.0, is_regression=False, delta_pct=15.0),
        ]
        report = _report(rows)
        cb._detect_systemic_regression(report)
        assert report.is_systemic is True
        assert "5/9" in report.systemic_detail

    def test_low_regression_rate_does_not_trigger(self) -> None:
        """3/9 退化（退化率 33% < 40%）不触发."""
        rows = [
            _row("t1", 1.45, 1.0, is_regression=True, delta_pct=45.0),
            _row("t2", 1.45, 1.0, is_regression=True, delta_pct=45.0),
            _row("t3", 1.45, 1.0, is_regression=True, delta_pct=45.0),
            _row("t4", 1.10, 1.0, is_regression=False, delta_pct=10.0),
            _row("t5", 1.05, 1.0, is_regression=False, delta_pct=5.0),
            _row("t6", 1.20, 1.0, is_regression=False, delta_pct=20.0),
            _row("t7", 1.15, 1.0, is_regression=False, delta_pct=15.0),
            _row("t8", 1.08, 1.0, is_regression=False, delta_pct=8.0),
            _row("t9", 1.03, 1.0, is_regression=False, delta_pct=3.0),
        ]
        report = _report(rows)
        cb._detect_systemic_regression(report)
        assert report.is_systemic is False

    def test_low_avg_delta_does_not_trigger(self) -> None:
        """5/9 退化但平均幅度 16.4% < 20% 不触发（边缘抖动）."""
        rows = [
            _row("t1", 1.12, 1.0, is_regression=True, delta_pct=12.0),
            _row("t2", 1.14, 1.0, is_regression=True, delta_pct=14.0),
            _row("t3", 1.17, 1.0, is_regression=True, delta_pct=17.0),
            _row("t4", 1.19, 1.0, is_regression=True, delta_pct=19.0),
            _row("t5", 1.20, 1.0, is_regression=True, delta_pct=20.0),
            _row("t6", 1.10, 1.0, is_regression=False, delta_pct=10.0),
            _row("t7", 1.05, 1.0, is_regression=False, delta_pct=5.0),
            _row("t8", 1.20, 1.0, is_regression=False, delta_pct=20.0),
            _row("t9", 1.15, 1.0, is_regression=False, delta_pct=15.0),
        ]
        report = _report(rows)
        cb._detect_systemic_regression(report)
        assert report.is_systemic is False

    def test_insufficient_comparable_does_not_trigger(self) -> None:
        """可比测试数 < 5 不触发（样本太少）."""
        # 4 个可比，全部退化，中位 50%——仍不触发因 comparable < 5
        rows = [
            _row("t1", 1.50, 1.0, is_regression=True, delta_pct=50.0),
            _row("t2", 1.50, 1.0, is_regression=True, delta_pct=50.0),
            _row("t3", 1.50, 1.0, is_regression=True, delta_pct=50.0),
            _row("t4", 1.50, 1.0, is_regression=True, delta_pct=50.0),
        ]
        report = _report(rows)
        cb._detect_systemic_regression(report)
        assert report.is_systemic is False

    def test_exact_threshold_boundary_triggers(self) -> None:
        """边界值：comparable=5, 退化率=50%, 中位幅度=30% 触发."""
        # 5 个可比，3 个退化（3/5=60%≥50%），退化中位 30%
        # 退化项 delta: 28, 30, 40 → 中位 30
        rows = [
            _row("t1", 1.28, 1.0, is_regression=True, delta_pct=28.0),
            _row("t2", 1.30, 1.0, is_regression=True, delta_pct=30.0),
            _row("t3", 1.40, 1.0, is_regression=True, delta_pct=40.0),
            _row("t4", 1.10, 1.0, is_regression=False, delta_pct=10.0),
            _row("t5", 1.05, 1.0, is_regression=False, delta_pct=5.0),
        ]
        report = _report(rows)
        cb._detect_systemic_regression(report)
        assert report.is_systemic is True

    def test_no_history_excluded_from_comparable(self) -> None:
        """no_history 测试不计入 comparable 分母."""
        # 10 个 total，3 个 no_history → comparable=7
        # 4 个退化（4/7=57%≥50%），中位 40% → 触发
        rows_reg = [
            _row("t1", 1.40, 1.0, is_regression=True, delta_pct=40.0),
            _row("t2", 1.40, 1.0, is_regression=True, delta_pct=40.0),
            _row("t3", 1.40, 1.0, is_regression=True, delta_pct=40.0),
            _row("t4", 1.40, 1.0, is_regression=True, delta_pct=40.0),
        ]
        rows_ok = [
            _row("t5", 1.10, 1.0, is_regression=False, delta_pct=10.0),
            _row("t6", 1.05, 1.0, is_regression=False, delta_pct=5.0),
            _row("t7", 1.20, 1.0, is_regression=False, delta_pct=20.0),
        ]
        rows_first = [
            _row("t8", 1.0, 1.0, is_first_run=True, delta_pct=0.0),
            _row("t9", 1.0, 1.0, is_first_run=True, delta_pct=0.0),
            _row("t10", 1.0, 1.0, is_first_run=True, delta_pct=0.0),
        ]
        report = _report(rows_reg + rows_ok + rows_first, no_history=3)
        cb._detect_systemic_regression(report)
        assert report.is_systemic is True
        assert "4/7" in report.systemic_detail

    def test_broad_slowdown_below_category_thresholds_triggers(self) -> None:
        """整体慢 1.5-2x 但多数未过类别阈值（AST 100%）时仍判系统性抖动.

        2026-12-03 CI 真实场景：9 项超过各自阈值，另有大量 60-160% 的
        抖动敏感测试因类别阈值宽松未计入 is_regression；用「变慢 > 20%」
        统计广度后 24/29=83%，应触发系统性抖动而非阻断。
        """
        rows = (
            [_row(f"r{i}", 2.0, 1.0, is_regression=True, delta_pct=60.0 + i) for i in range(9)]
            + [_row(f"s{i}", 1.5, 1.0, is_regression=False, delta_pct=60.0 - i) for i in range(15)]
            + [_row(f"f{i}", 1.05, 1.0, is_regression=False, delta_pct=5.0) for i in range(5)]
        )
        report = _report(rows)
        cb._detect_systemic_regression(report)
        assert report.is_systemic is True
        assert "24/29" in report.systemic_detail

    def test_deterministic_tests_excluded_from_jitter_rate(self) -> None:
        """确定性 mock sleep 测试不计入抖动敏感分母（2026-11-23 真实场景）.

        整体 14/36（38.9%，低于 40% 旧门槛），但 7 个确定性测试全部正常，
        抖动敏感分母为 29，14/29 = 48.3%，应判定为系统性抖动.
        """
        jitter_rows = [_row(f"t{i}", 1.35, 1.0, is_regression=True, delta_pct=35.0) for i in range(14)] + [
            _row(f"t{i}", 1.05, 1.0, is_regression=False, delta_pct=5.0) for i in range(14, 29)
        ]
        det_rows = [
            _row(f"d{i}", 1.002, 1.0, is_regression=False, delta_pct=0.2, is_deterministic=True) for i in range(7)
        ]
        report = _report(jitter_rows + det_rows)
        cb._detect_systemic_regression(report)
        assert report.is_systemic is True
        assert "14/29" in report.systemic_detail

    def test_deterministic_regression_blocks_systemic(self) -> None:
        """确定性测试退化是真实代码信号，不允许抖动豁免."""
        rows = [
            _row("d1", 1.50, 1.0, is_regression=True, delta_pct=50.0, is_deterministic=True),
            _row("t1", 1.50, 1.0, is_regression=True, delta_pct=50.0),
            _row("t2", 1.50, 1.0, is_regression=True, delta_pct=50.0),
            _row("t3", 1.50, 1.0, is_regression=True, delta_pct=50.0),
            _row("t4", 1.50, 1.0, is_regression=True, delta_pct=50.0),
            _row("t5", 1.50, 1.0, is_regression=True, delta_pct=50.0),
        ]
        report = _report(rows)
        cb._detect_systemic_regression(report)
        assert report.is_systemic is False

    def test_too_few_jitter_sensitive_tests_no_trigger(self) -> None:
        """抖动敏感可比测试 < 5（其余均为确定性测试）不触发."""
        rows = [
            _row("d1", 1.10, 1.0, is_regression=False, delta_pct=10.0, is_deterministic=True),
            _row("d2", 1.10, 1.0, is_regression=False, delta_pct=10.0, is_deterministic=True),
            _row("t1", 1.50, 1.0, is_regression=True, delta_pct=50.0),
            _row("t2", 1.50, 1.0, is_regression=True, delta_pct=50.0),
            _row("t3", 1.50, 1.0, is_regression=True, delta_pct=50.0),
            _row("t4", 1.50, 1.0, is_regression=True, delta_pct=50.0),
        ]
        report = _report(rows)
        cb._detect_systemic_regression(report)
        assert report.is_systemic is False


class TestParseBenchmarkFile:
    """_parse_benchmark_file 格式容错."""

    def test_pytest_benchmark_format(self, tmp_path: Path) -> None:
        """标准 pytest-benchmark JSON 正确解析."""
        data = {
            "benchmarks": [
                {
                    "name": "test_foo",
                    "stats": {"median": 0.001, "min": 0.0009, "mean": 0.0011, "stddev": 0.0001, "rounds": 20},
                }
            ]
        }
        p = tmp_path / "foo.json"
        p.write_text(json.dumps(data), encoding="utf-8")
        entries = cb._parse_benchmark_file(p)
        assert len(entries) == 1
        assert entries[0].name == "test_foo"
        assert entries[0].median == 0.001
        assert entries[0].rounds == 20
        assert entries[0].source_file == "foo.json"

    def test_doctor_custom_format_skipped(self, tmp_path: Path) -> None:
        """doctor 测试自定义 JSON 格式（results 而非 benchmarks）返回空."""
        data = {"results": [{"template_id": "x", "duration_sec": 0.5}]}
        p = tmp_path / "doctor.json"
        p.write_text(json.dumps(data), encoding="utf-8")
        entries = cb._parse_benchmark_file(p)
        assert entries == []

    def test_invalid_json_returns_empty(self, tmp_path: Path) -> None:
        """JSON 解析失败返回空列表."""
        p = tmp_path / "broken.json"
        p.write_text("{not valid json", encoding="utf-8")
        assert cb._parse_benchmark_file(p) == []

    def test_missing_benchmarks_key_returns_empty(self, tmp_path: Path) -> None:
        """缺失 benchmarks 键返回空."""
        p = tmp_path / "empty.json"
        p.write_text(json.dumps({"machine": {}}), encoding="utf-8")
        assert cb._parse_benchmark_file(p) == []

    def test_list_root_json_returns_empty(self, tmp_path: Path) -> None:
        """list 根 JSON（非 pytest-benchmark 格式）返回空."""
        p = tmp_path / "list.json"
        p.write_text(json.dumps([{"name": "foo"}, {"name": "bar"}]), encoding="utf-8")
        assert cb._parse_benchmark_file(p) == []

    def test_non_positive_median_skipped(self, tmp_path: Path) -> None:
        """median ≤ 0 的条目跳过."""
        data = {
            "benchmarks": [
                {"name": "a", "stats": {"median": 0}},
                {"name": "b", "stats": {"median": -1}},
                {"name": "c", "stats": {"median": 0.001}},
            ]
        }
        p = tmp_path / "mixed.json"
        p.write_text(json.dumps(data), encoding="utf-8")
        entries = cb._parse_benchmark_file(p)
        assert [e.name for e in entries] == ["c"]


class TestBuildBestBaseline:
    """_build_best_baseline 历史最佳（最小 median）构建."""

    def test_picks_min_median_per_name(self) -> None:
        """每个测试名取最小 median 作为最佳."""
        all_entries: dict[str, list[cb.BenchmarkEntry]] = {
            "t1": [
                cb.BenchmarkEntry("t1", 0.5, 0.4, 0.5, 0.05, 20, "a.json"),
                cb.BenchmarkEntry("t1", 0.3, 0.25, 0.3, 0.02, 20, "b.json"),
                cb.BenchmarkEntry("t1", 0.4, 0.35, 0.4, 0.03, 20, "c.json"),
            ],
            "t2": [
                cb.BenchmarkEntry("t2", 0.01, 0.009, 0.01, 0.001, 20, "a.json"),
                cb.BenchmarkEntry("t2", 0.02, 0.018, 0.02, 0.002, 20, "b.json"),
            ],
        }
        best = cb._build_best_baseline(all_entries)
        assert best["t1"].median == 0.3
        assert best["t1"].source_file == "b.json"
        assert best["t2"].median == 0.01
        assert best["t2"].source_file == "a.json"

    def test_excludes_current_file(self) -> None:
        """排除当前运行文件后构建最佳基准."""
        all_entries: dict[str, list[cb.BenchmarkEntry]] = {
            "t1": [
                cb.BenchmarkEntry("t1", 0.5, 0.4, 0.5, 0.05, 20, "cur.json"),
                cb.BenchmarkEntry("t1", 0.3, 0.25, 0.3, 0.02, 20, "hist.json"),
            ],
        }
        best = cb._build_best_baseline(all_entries, exclude_file="cur.json")
        assert best["t1"].median == 0.3
        assert best["t1"].source_file == "hist.json"

    def test_only_current_returns_empty(self) -> None:
        """仅当前运行（无历史）时返回空基准."""
        all_entries: dict[str, list[cb.BenchmarkEntry]] = {
            "t1": [cb.BenchmarkEntry("t1", 0.5, 0.4, 0.5, 0.05, 20, "cur.json")],
        }
        best = cb._build_best_baseline(all_entries, exclude_file="cur.json")
        assert best == {}


class TestCompareEndToEnd:
    """compare 端到端：扫描目录生成报告."""

    def _write_bench_file(self, path: Path, entries: list[tuple[str, float]], mtime_offset: float = 0.0) -> None:
        """写一个 pytest-benchmark JSON 文件."""
        data: dict[str, Any] = {
            "benchmarks": [
                {"name": n, "stats": {"median": m, "min": m, "mean": m, "stddev": 0, "rounds": 20}} for n, m in entries
            ]
        }
        path.write_text(json.dumps(data), encoding="utf-8")
        if mtime_offset:
            import os

            ts = path.stat().st_mtime + mtime_offset
            os.utime(path, (ts, ts))

    def test_single_file_all_no_history(self, tmp_path: Path) -> None:
        """仅当前运行，所有测试无历史可比."""
        self._write_bench_file(tmp_path / "001.json", [("t1", 0.1), ("t2", 0.2)])
        report = cb.compare(tmp_path)
        assert report.total_benchmarks == 2
        assert report.no_history == 2
        assert report.regressions == 0
        assert report.is_systemic is False

    def test_regression_detected(self, tmp_path: Path) -> None:
        """当前比历史慢 30% 触发退化."""
        self._write_bench_file(tmp_path / "001_hist.json", [("t1", 0.100)], mtime_offset=-100)
        self._write_bench_file(tmp_path / "002_cur.json", [("t1", 0.130)], mtime_offset=0)
        report = cb.compare(tmp_path, threshold=25.0)
        assert report.regressions == 1
        assert report.rows[0].is_regression is True
        assert report.rows[0].delta_pct == pytest.approx(30.0, abs=0.01)

    def test_no_regression_within_threshold(self, tmp_path: Path) -> None:
        """当前比历史慢 20% 但阈值 25% 不触发退化."""
        self._write_bench_file(tmp_path / "001_hist.json", [("t1", 0.100)], mtime_offset=-100)
        self._write_bench_file(tmp_path / "002_cur.json", [("t1", 0.120)], mtime_offset=0)
        report = cb.compare(tmp_path, threshold=25.0)
        assert report.regressions == 0
        assert report.rows[0].is_regression is False

    def test_micro_benchmark_noise_floor_suppresses_regression(self, tmp_path: Path) -> None:
        """微基准绝对差低于噪声下限：百分比超阈值也不判退化.

        复现真实 CI 误报场景：150µs 级 stat 密集测试 Δ=+17µs（+12.2%），
        超 10% 阈值但绝对差 < 50µs，属文件系统抖动而非代码退化.
        """
        self._write_bench_file(tmp_path / "001_hist.json", [("t_fp", 0.0001407)], mtime_offset=-100)
        self._write_bench_file(tmp_path / "002_cur.json", [("t_fp", 0.0001579)], mtime_offset=0)
        report = cb.compare(tmp_path, threshold=25.0)
        assert report.regressions == 0
        assert report.rows[0].is_regression is False
        # delta_pct 仍如实反映相对差，供人工审查
        assert report.rows[0].delta_pct == pytest.approx(12.2, abs=0.1)

    def test_noise_floor_does_not_mask_real_regression(self, tmp_path: Path) -> None:
        """真实退化（绝对差远超下限）仍被捕获."""
        self._write_bench_file(tmp_path / "001_hist.json", [("t1", 0.0001)], mtime_offset=-100)
        self._write_bench_file(tmp_path / "002_cur.json", [("t1", 0.0005)], mtime_offset=0)
        report = cb.compare(tmp_path, threshold=25.0)
        assert report.regressions == 1
        assert report.rows[0].is_regression is True

    def test_systemic_jitter_not_blocking(self, tmp_path: Path) -> None:
        """5/9 测试同步退化 45% 中位幅度，触发 systemic 不计入退化阻断."""
        # 历史基线：9 个测试 median=1.0
        hist_entries = [(f"t{i}", 1.0) for i in range(9)]
        # 当前：5 个退化到 1.45（+45%），4 个保持 1.0
        cur_entries = [(f"t{i}", 1.45) for i in range(5)] + [(f"t{i}", 1.0) for i in range(5, 9)]
        self._write_bench_file(tmp_path / "001_hist.json", hist_entries, mtime_offset=-100)
        self._write_bench_file(tmp_path / "002_cur.json", cur_entries, mtime_offset=0)
        report = cb.compare(tmp_path, threshold=25.0)
        # systemic 检测应触发，regressions 仍计数但 compare_entry 不阻断
        assert report.is_systemic is True
        assert report.regressions == 5


class TestCompareEntryExitCode:
    """compare_entry 退出码语义."""

    def test_no_files_exit_zero(self, tmp_path: Path) -> None:
        """无 benchmark 文件 exit 0."""
        empty = tmp_path / "empty"
        empty.mkdir()
        assert cb.compare_entry(bench_dir=empty) == 0

    def test_regression_exit_one(self, tmp_path: Path) -> None:
        """单测试退化超阈值 exit 1."""
        data_hist = {
            "benchmarks": [{"name": "t1", "stats": {"median": 0.1, "min": 0.1, "mean": 0.1, "stddev": 0, "rounds": 20}}]
        }
        data_cur = {
            "benchmarks": [{"name": "t1", "stats": {"median": 0.2, "min": 0.2, "mean": 0.2, "stddev": 0, "rounds": 20}}]
        }
        (tmp_path / "001.json").write_text(json.dumps(data_hist), encoding="utf-8")
        import os

        cur = tmp_path / "002.json"
        cur.write_text(json.dumps(data_cur), encoding="utf-8")
        ts = cur.stat().st_mtime + 100
        os.utime(cur, (ts, ts))
        assert cb.compare_entry(bench_dir=tmp_path, threshold=25.0) == 1

    def _write_pair(self, tmp_path: Path, name: str) -> None:
        """写入历史 .1 与当前 .2 的 benchmark 对，当前文件更新."""
        hist = {
            "benchmarks": [{"name": name, "stats": {"median": 0.1, "min": 0.1, "mean": 0.1, "stddev": 0, "rounds": 20}}]
        }
        cur = {
            "benchmarks": [{"name": name, "stats": {"median": 0.2, "min": 0.2, "mean": 0.2, "stddev": 0, "rounds": 20}}]
        }
        (tmp_path / "001.json").write_text(json.dumps(hist), encoding="utf-8")
        cur_path = tmp_path / "002.json"
        cur_path.write_text(json.dumps(cur), encoding="utf-8")
        import os

        ts = cur_path.stat().st_mtime + 100
        os.utime(cur_path, (ts, ts))

    def test_fail_on_deterministic_ignores_jitter(self, tmp_path: Path) -> None:
        """fail_on=deterministic：抖动敏感项 +100% 只告警，exit 0."""
        self._write_pair(tmp_path, "test_project_info_from_dir_baseline")
        assert cb.compare_entry(bench_dir=tmp_path, threshold=10.0, fail_on="deterministic") == 0

    def test_fail_on_deterministic_blocks_deterministic(self, tmp_path: Path) -> None:
        """fail_on=deterministic：确定性类别 +100% 仍 exit 1."""
        self._write_pair(tmp_path, "test_serial_compile_baseline")
        assert cb.compare_entry(bench_dir=tmp_path, threshold=10.0, fail_on="deterministic") == 1

    def test_fail_on_invalid_raises(self, tmp_path: Path) -> None:
        """非法 fail_on 明确报错，避免静默退化为不阻断."""
        with pytest.raises(ValueError, match="fail_on"):
            cb.compare_entry(bench_dir=tmp_path, fail_on="never")

    def test_systemic_exit_zero(self, tmp_path: Path) -> None:
        """systemic 退化 exit 0（机器抖动不阻断）."""
        hist_entries = [(f"t{i}", 1.0) for i in range(9)]
        cur_entries = [(f"t{i}", 1.45) for i in range(5)] + [(f"t{i}", 1.0) for i in range(5, 9)]
        (tmp_path / "001.json").write_text(
            json.dumps(
                {
                    "benchmarks": [
                        {"name": n, "stats": {"median": m, "min": m, "mean": m, "stddev": 0, "rounds": 20}}
                        for n, m in hist_entries
                    ]
                }
            ),
            encoding="utf-8",
        )
        import os

        cur = tmp_path / "002.json"
        cur.write_text(
            json.dumps(
                {
                    "benchmarks": [
                        {"name": n, "stats": {"median": m, "min": m, "mean": m, "stddev": 0, "rounds": 20}}
                        for n, m in cur_entries
                    ]
                }
            ),
            encoding="utf-8",
        )
        ts = cur.stat().st_mtime + 100
        os.utime(cur, (ts, ts))
        assert cb.compare_entry(bench_dir=tmp_path, threshold=25.0) == 0


class TestMatchCategory:
    """_match_category 类别匹配."""

    def test_core_category_matched(self) -> None:
        """test_perf_baseline.py 的 7 个核心测试匹配 core 类别（AST/指纹单独成类）."""
        for name in (
            "test_classify_entry_baseline",
            "test_slim_unpack_baseline",
            "test_project_info_from_dir_baseline",
            "test_project_info_from_dir_cached_baseline",
            "test_generate_wrapper_source_baseline",
            "test_ensure_env_cache_hit_baseline",
            "test_wheel_download_cache_hit_baseline",
        ):
            cat = cb._match_category(name)
            assert cat is not None
            assert cat.name == "core"
            assert cat.threshold == 10.0

    def test_ast_analysis_category_matched(self) -> None:
        """AST 收集/依赖分析匹配 ast_analysis（50% 阈值 + 2ms 下限）."""
        for name in (
            "test_collect_imports_and_submodules_baseline",
            "test_analyze_dependencies_baseline",
        ):
            cat = cb._match_category(name)
            assert cat is not None
            assert cat.name == "ast_analysis"
            assert cat.threshold == 50.0
            assert cat.noise_floor == pytest.approx(2e-3)
            assert cat.deterministic is False

    def test_ast_scheduling_categories_matched(self) -> None:
        """带参数化的 AST 调度基线按小/大样本匹配独立类别."""
        small = cb._match_category("test_small_files[ast_scheduling_project0-serial]")
        assert small is not None
        assert small.name == "ast_scheduling_small"
        assert small.threshold == 100.0
        assert small.noise_floor == pytest.approx(8e-3)

        large = cb._match_category("test_large_files[ast_scheduling_project1-default]")
        assert large is not None
        assert large.name == "ast_scheduling_large"
        assert large.threshold == 100.0
        assert large.noise_floor == pytest.approx(0.6)

    def test_fingerprint_category_matched(self) -> None:
        """源码指纹微基准单独匹配 fingerprint 类别（专属 120µs 噪声下限）."""
        cat = cb._match_category("test_source_fingerprint_baseline")
        assert cat is not None
        assert cat.name == "fingerprint"
        assert cat.threshold == 10.0
        assert cat.noise_floor == pytest.approx(1.2e-4)

    def test_build_perf_category_matched(self) -> None:
        """test_build_perf_baseline.py 的 4 个测试匹配 build_perf 类别."""
        for name in (
            "test_small_project_cold_cache_baseline",
            "test_small_project_warm_cache_baseline",
            "test_medium_project_cold_cache_baseline",
            "test_medium_project_warm_cache_baseline",
        ):
            cat = cb._match_category(name)
            assert cat is not None
            assert cat.name == "build_perf"
            assert cat.threshold == 25.0
            # ms 级 I/O 类别专属绝对噪声下限（覆盖 runner 世代差异 2.23~5.93ms）
            assert cat.noise_floor == pytest.approx(4e-3)

    def test_nuitka_compile_category_matched(self) -> None:
        """test_nuitka_compile_baseline.py 的 4 个测试匹配 nuitka_compile 类别."""
        for name in (
            "test_serial_compile_baseline",
            "test_parallel_compile_baseline",
            "test_ccache_hit_baseline",
            "test_ccache_miss_baseline",
        ):
            cat = cb._match_category(name)
            assert cat is not None
            assert cat.name == "nuitka_compile"
            assert cat.threshold == 10.0

    def test_wheel_download_category_matched(self) -> None:
        """test_wheel_download_baseline.py 的 pip/uv/冷下载匹配 wheel_download 类别（确定性）."""
        for name in (
            "test_pip_parallel_download_baseline",
            "test_uv_parallel_download_baseline",
            "test_cold_download_baseline",
        ):
            cat = cb._match_category(name)
            assert cat is not None
            assert cat.name == "wheel_download"
            assert cat.threshold == 10.0
            assert cat.deterministic is True

    def test_wheel_cache_category_matched(self) -> None:
        """缓存命中基线单独成类（含 50 次文件检查，非确定性）."""
        cat = cb._match_category("test_cache_hit_baseline")
        assert cat is not None
        assert cat.name == "wheel_cache"
        assert cat.threshold == 10.0
        assert cat.noise_floor == pytest.approx(3e-4)
        assert cat.deterministic is False

    def test_entry_startup_category_matched(self) -> None:
        """test_entry_startup_baseline.py 的 4 个测试匹配 entry_startup 类别."""
        for name in (
            "test_default_startup_baseline",
            "test_lazy_import_startup_baseline",
            "test_no_site_startup_baseline",
            "test_no_site_lazy_combined_baseline",
        ):
            cat = cb._match_category(name)
            assert cat is not None
            assert cat.name == "entry_startup"
            assert cat.threshold == 15.0

    def test_loader_build_category_matched(self) -> None:
        """test_loader_perf_baseline.py 的 3 个冷/热构建测试匹配 loader_build 类别."""
        for name in (
            "test_loader_single_entry_cold_baseline",
            "test_loader_multi_entry_cold_baseline",
            "test_loader_multi_entry_warm_baseline",
        ):
            cat = cb._match_category(name)
            assert cat is not None
            assert cat.name == "loader_build"
            assert cat.threshold == 25.0
            assert cat.noise_floor == pytest.approx(5e-3)

    def test_unknown_test_no_match(self) -> None:
        """未知测试名不匹配任何类别."""
        assert cb._match_category("test_unknown_baseline") is None
        assert cb._match_category("t1") is None

    def test_no_collision_between_cache_hit_tests(self) -> None:
        """test_cache_hit_baseline（wheel_cache）与 test_wheel_download_cache_hit_baseline
        （core）分别匹配到不同类别，验证正则无歧义."""
        hit = cb._match_category("test_cache_hit_baseline")
        assert hit is not None
        assert hit.name == "wheel_cache"

        miss = cb._match_category("test_wheel_download_cache_hit_baseline")
        assert miss is not None
        assert miss.name == "core"

    def test_custom_categories(self) -> None:
        """自定义类别列表覆盖默认."""
        custom = (
            cb.BenchmarkCategory(
                name="custom",
                pattern=r"^test_custom_.*",
                threshold=5.0,
                description="custom",
            ),
        )
        cat = cb._match_category("test_custom_foo", custom)
        assert cat is not None
        assert cat.name == "custom"
        # 不在自定义列表中的测试不匹配
        assert cb._match_category("test_serial_compile_baseline", custom) is None

    def test_empty_categories_returns_none(self) -> None:
        """空类别列表对任何测试都不匹配."""
        assert cb._match_category("test_anything", ()) is None


class TestCompareWithCategories:
    """compare 按类别阈值判定退化."""

    def _write_bench_file(self, path: Path, entries: list[tuple[str, float]], mtime_offset: float = 0.0) -> None:
        """写一个 pytest-benchmark JSON 文件."""
        data: dict[str, Any] = {
            "benchmarks": [
                {"name": n, "stats": {"median": m, "min": m, "mean": m, "stddev": 0, "rounds": 20}} for n, m in entries
            ]
        }
        path.write_text(json.dumps(data), encoding="utf-8")
        if mtime_offset:
            import os

            ts = path.stat().st_mtime + mtime_offset
            os.utime(path, (ts, ts))

    def test_category_threshold_applied(self, tmp_path: Path) -> None:
        """nuitka_compile 测试退化 12% 触发退化（类别阈值 10%），全局阈值 25% 不触发."""
        # 历史：test_serial_compile_baseline median=0.5
        self._write_bench_file(
            tmp_path / "001_hist.json",
            [("test_serial_compile_baseline", 0.500)],
            mtime_offset=-100,
        )
        # 当前：median=0.56，退化 12%
        self._write_bench_file(
            tmp_path / "002_cur.json",
            [("test_serial_compile_baseline", 0.560)],
            mtime_offset=0,
        )
        # 用默认类别（nuitka_compile 阈值 10%）
        report = cb.compare(tmp_path, threshold=25.0)
        assert report.regressions == 1
        row = report.rows[0]
        assert row.is_regression is True
        assert row.category == "nuitka_compile"
        assert row.threshold == 10.0
        assert row.delta_pct == pytest.approx(12.0, abs=0.1)

    def test_category_threshold_not_triggered(self, tmp_path: Path) -> None:
        """nuitka_compile 测试退化 8% 不触发退化（类别阈值 10%）。"""
        self._write_bench_file(
            tmp_path / "001_hist.json",
            [("test_serial_compile_baseline", 0.500)],
            mtime_offset=-100,
        )
        self._write_bench_file(
            tmp_path / "002_cur.json",
            [("test_serial_compile_baseline", 0.540)],
            mtime_offset=0,
        )
        report = cb.compare(tmp_path, threshold=25.0)
        assert report.regressions == 0
        row = report.rows[0]
        assert row.is_regression is False
        assert row.category == "nuitka_compile"
        assert row.threshold == 10.0

    def test_build_perf_category_higher_threshold(self, tmp_path: Path) -> None:
        """build_perf 测试退化 20% 不触发退化（类别阈值 25%），即使全局阈值 10% 也不影响."""
        self._write_bench_file(
            tmp_path / "001_hist.json",
            [("test_small_project_cold_cache_baseline", 0.005)],
            mtime_offset=-100,
        )
        self._write_bench_file(
            tmp_path / "002_cur.json",
            [("test_small_project_cold_cache_baseline", 0.006)],
            mtime_offset=0,
        )
        # 全局阈值设为 10%，但 build_perf 类别阈值 25% 应优先
        report = cb.compare(tmp_path, threshold=10.0)
        assert report.regressions == 0
        row = report.rows[0]
        assert row.category == "build_perf"
        assert row.threshold == 25.0
        # 退化 20% < 25% 类别阈值
        assert row.delta_pct == pytest.approx(20.0, abs=0.1)
        assert row.is_regression is False

    def test_build_perf_regression_below_noise_floor_not_triggered(self, tmp_path: Path) -> None:
        """build_perf 超类别阈值但绝对差低于类别噪声下限 4ms，不判退化.

        复现 2026-11-23 CI run 误报：run 级 I/O 抖动表现为加性 ~3ms 偏移，
        小项目冷缓存 3.67→6.66ms（+81.5%），但同 run 内 4 项 build_perf
        绝对差一致落在 +2.90~+3.17ms，且同 run 的 AST 调度测试反而比历史
        run 更快——加性偏移是抖动特征。绝对差 < 4ms 时抑制判定。
        """
        self._write_bench_file(
            tmp_path / "001_hist.json",
            [("test_small_project_cold_cache_baseline", 0.00367)],
            mtime_offset=-100,
        )
        self._write_bench_file(
            tmp_path / "002_cur.json",
            [("test_small_project_cold_cache_baseline", 0.00666)],
            mtime_offset=0,
        )
        report = cb.compare(tmp_path, threshold=25.0)
        assert report.regressions == 0
        row = report.rows[0]
        # 相对量越阈值（+81.5% > 25%），但绝对差 2.99ms < 4ms 类别下限
        assert row.delta_pct == pytest.approx(81.5, abs=0.1)
        assert row.is_regression is False

    def test_build_perf_regression_above_noise_floor_triggered(self, tmp_path: Path) -> None:
        """build_perf 超类别阈值且绝对差 ≥ 4ms，正常判退化（真实退化不被下限掩盖）."""
        self._write_bench_file(
            tmp_path / "001_hist.json",
            [("test_small_project_cold_cache_baseline", 0.00437)],
            mtime_offset=-100,
        )
        # 8.80ms：+101.4%，绝对差 4.43ms ≥ 4ms
        self._write_bench_file(
            tmp_path / "002_cur.json",
            [("test_small_project_cold_cache_baseline", 0.00880)],
            mtime_offset=0,
        )
        report = cb.compare(tmp_path, threshold=25.0)
        assert report.regressions == 1
        row = report.rows[0]
        assert row.is_regression is True

    def test_build_perf_small_pct_large_abs_not_triggered(self, tmp_path: Path) -> None:
        """build_perf 绝对差 ≥ 4ms 但百分比未超类别阈值，不判退化（相对门禁仍生效）."""
        # 20.2ms 基线 +4.7ms = +23.3%，绝对差过 4ms 下限但百分比未过 25%
        self._write_bench_file(
            tmp_path / "001_hist.json",
            [("test_medium_project_cold_cache_baseline", 0.0202)],
            mtime_offset=-100,
        )
        self._write_bench_file(
            tmp_path / "002_cur.json",
            [("test_medium_project_cold_cache_baseline", 0.0249)],
            mtime_offset=0,
        )
        report = cb.compare(tmp_path, threshold=25.0)
        assert report.regressions == 0
        row = report.rows[0]
        assert row.is_regression is False

    def test_fingerprint_runner_jitter_not_triggered(self, tmp_path: Path) -> None:
        """复现 2026-11-12 CI 误报：指纹 98.5µs → 152.4µs 不判退化.

        同一份代码在不同 runner 实测 152.4/199.5/202.9µs（最快 run 98.5µs），
        绝对差 54-104µs 属 stat/调度抖动；fingerprint 类别下限 120µs 抑制误报。
        """
        self._write_bench_file(
            tmp_path / "001_hist.json",
            [("test_source_fingerprint_baseline", 0.0000985)],
            mtime_offset=-100,
        )
        self._write_bench_file(
            tmp_path / "002_cur.json",
            [("test_source_fingerprint_baseline", 0.0001524)],
            mtime_offset=0,
        )
        report = cb.compare(tmp_path, threshold=25.0)
        assert report.regressions == 0
        row = report.rows[0]
        assert row.category == "fingerprint"
        assert row.delta_pct == pytest.approx(54.7, abs=0.1)
        assert row.is_regression is False

    def test_fingerprint_real_regression_triggered(self, tmp_path: Path) -> None:
        """指纹真实退化（98.5µs → 400µs，绝对差 301µs ≥ 120µs）仍判退化."""
        self._write_bench_file(
            tmp_path / "001_hist.json",
            [("test_source_fingerprint_baseline", 0.0000985)],
            mtime_offset=-100,
        )
        self._write_bench_file(
            tmp_path / "002_cur.json",
            [("test_source_fingerprint_baseline", 0.0004000)],
            mtime_offset=0,
        )
        report = cb.compare(tmp_path, threshold=25.0)
        assert report.regressions == 1
        row = report.rows[0]
        assert row.category == "fingerprint"
        assert row.is_regression is True

    def test_other_categories_use_global_noise_floor(self, tmp_path: Path) -> None:
        """其他类别无专属下限，沿用全局 NOISE_FLOOR_SECONDS（50µs）."""
        # nuitka_compile：绝对差 200µs > 全局下限，百分比 12% > 10%，触发
        self._write_bench_file(
            tmp_path / "001_hist.json",
            [("test_serial_compile_baseline", 0.500)],
            mtime_offset=-100,
        )
        self._write_bench_file(
            tmp_path / "002_cur.json",
            [("test_serial_compile_baseline", 0.560)],
            mtime_offset=0,
        )
        report = cb.compare(tmp_path, threshold=25.0)
        assert report.regressions == 1
        assert report.rows[0].is_regression is True

    def test_unmatched_test_uses_global_threshold(self, tmp_path: Path) -> None:
        """未匹配类别的测试用全局 threshold."""
        self._write_bench_file(tmp_path / "001_hist.json", [("test_unknown_baseline", 0.100)], mtime_offset=-100)
        self._write_bench_file(tmp_path / "002_cur.json", [("test_unknown_baseline", 0.130)], mtime_offset=0)
        # 全局阈值 25%，退化 30% 触发
        report = cb.compare(tmp_path, threshold=25.0)
        assert report.regressions == 1
        row = report.rows[0]
        assert row.category == ""
        assert row.threshold == 25.0
        assert row.is_regression is True

    def test_no_categories_disables_grouping(self, tmp_path: Path) -> None:
        """categories=None 禁用类别分组，所有测试用全局 threshold."""
        self._write_bench_file(
            tmp_path / "001_hist.json",
            [("test_serial_compile_baseline", 0.500)],
            mtime_offset=-100,
        )
        # 退化 12%，全局阈值 25% 不触发，类别阈值 10% 会触发
        self._write_bench_file(
            tmp_path / "002_cur.json",
            [("test_serial_compile_baseline", 0.560)],
            mtime_offset=0,
        )
        # 传 None 禁用类别
        report = cb.compare(tmp_path, threshold=25.0, categories=None)
        assert report.regressions == 0
        row = report.rows[0]
        assert row.category == ""
        assert row.threshold == 25.0
        assert row.is_regression is False

    def test_empty_categories_disables_grouping(self, tmp_path: Path) -> None:
        """categories=() 等价于 None，禁用类别分组."""
        self._write_bench_file(
            tmp_path / "001_hist.json",
            [("test_serial_compile_baseline", 0.500)],
            mtime_offset=-100,
        )
        self._write_bench_file(
            tmp_path / "002_cur.json",
            [("test_serial_compile_baseline", 0.560)],
            mtime_offset=0,
        )
        report = cb.compare(tmp_path, threshold=25.0, categories=())
        assert report.regressions == 0
        assert report.rows[0].category == ""
        assert report.rows[0].threshold == 25.0

    def test_first_run_row_has_category(self, tmp_path: Path) -> None:
        """首次运行的测试也记录类别信息."""
        self._write_bench_file(
            tmp_path / "001.json",
            [("test_serial_compile_baseline", 0.500)],
        )
        report = cb.compare(tmp_path, threshold=25.0)
        assert report.no_history == 1
        row = report.rows[0]
        assert row.is_first_run is True
        assert row.category == "nuitka_compile"
        assert row.threshold == 10.0

    def test_mixed_categories_in_one_report(self, tmp_path: Path) -> None:
        """同一报告中多个类别的测试各自用对应阈值."""
        # build_perf（25%）+ nuitka_compile（10%）+ 未知（全局 25%）
        hist = [
            ("test_small_project_warm_cache_baseline", 0.003),
            ("test_serial_compile_baseline", 0.500),
            ("test_unknown_baseline", 0.100),
        ]
        cur = [
            # build_perf 退化 20% < 25%，不触发
            ("test_small_project_warm_cache_baseline", 0.0036),
            # nuitka_compile 退化 12% > 10%，触发
            ("test_serial_compile_baseline", 0.560),
            # 未知退化 30% > 25%，触发
            ("test_unknown_baseline", 0.130),
        ]
        self._write_bench_file(tmp_path / "001_hist.json", hist, mtime_offset=-100)
        self._write_bench_file(tmp_path / "002_cur.json", cur, mtime_offset=0)
        report = cb.compare(tmp_path, threshold=25.0)
        assert report.regressions == 2
        # 按写入顺序检查
        rows_by_name = {r.name: r for r in report.rows}
        assert rows_by_name["test_small_project_warm_cache_baseline"].is_regression is False
        assert rows_by_name["test_serial_compile_baseline"].is_regression is True
        assert rows_by_name["test_unknown_baseline"].is_regression is True


class TestStddevNoiseFloor:
    """本轮实测 stddev 作为绝对噪声下限（2026-11-23 run 45195738275 误报）."""

    def _write(self, path: Path, entries: list[tuple[str, float, float]], mtime_offset: float = 0.0) -> None:
        """写 pytest-benchmark JSON，条目为 (name, median, stddev)."""
        import os

        data: dict[str, Any] = {
            "benchmarks": [
                {"name": n, "stats": {"median": m, "min": m, "mean": m, "stddev": s, "rounds": 20}}
                for n, m, s in entries
            ]
        }
        path.write_text(json.dumps(data), encoding="utf-8")
        if mtime_offset:
            ts = path.stat().st_mtime + mtime_offset
            os.utime(path, (ts, ts))

    def test_within_stddev_not_regression(self, tmp_path: Path) -> None:
        """Δ 小于本轮 stddev 时不判退化（真实 CI 误报场景）.

        历史最佳 191.4µs（低抖动世代），当前 249.9µs + stddev 99.8µs：
        Δ=+58.5µs/+30.6% 超过 core 10% 阈值与 50µs 固定下限，但仅 0.59 个标准差。
        """
        self._write(tmp_path / "001_hist.json", [("test_project_info_from_dir_baseline", 0.0001914, 0.000010)], -100)
        self._write(tmp_path / "002_cur.json", [("test_project_info_from_dir_baseline", 0.0002499, 0.0000998)], 0)
        report = cb.compare(tmp_path, threshold=25.0)
        assert report.regressions == 0
        row = report.rows[0]
        assert row.category == "core"
        assert row.delta_pct == pytest.approx(30.6, abs=0.1)
        assert row.is_regression is False

    def test_beyond_stddev_real_regression_triggered(self, tmp_path: Path) -> None:
        """绝对差远超 stddev 的真实退化仍被捕获（191.4µs → 500µs）."""
        self._write(tmp_path / "001_hist.json", [("test_project_info_from_dir_baseline", 0.0001914, 0.000010)], -100)
        self._write(tmp_path / "002_cur.json", [("test_project_info_from_dir_baseline", 0.0005000, 0.000020)], 0)
        report = cb.compare(tmp_path, threshold=25.0)
        assert report.regressions == 1
        assert report.rows[0].is_regression is True

    def test_deterministic_category_still_checked(self, tmp_path: Path) -> None:
        """确定性类别 stddev 极小，stddev 下限不会掩盖 12% 真实退化."""
        self._write(tmp_path / "001_hist.json", [("test_serial_compile_baseline", 0.500, 0.001)], -100)
        self._write(tmp_path / "002_cur.json", [("test_serial_compile_baseline", 0.560, 0.001)], 0)
        report = cb.compare(tmp_path, threshold=25.0)
        assert report.regressions == 1
        assert report.rows[0].is_regression is True


class TestCompareEntryCategoryArgs:
    """compare_entry 类别相关参数."""

    def test_list_categories_exit_zero(self, capsys: pytest.CaptureFixture[str]) -> None:
        """list_categories=True 列出类别后 exit 0."""
        assert cb.compare_entry(list_categories=True) == 0
        out = capsys.readouterr().out
        assert "build_perf" in out
        assert "nuitka_compile" in out
        assert "wheel_download" in out
        assert "entry_startup" in out
        assert "core" in out

    def test_no_categories_uses_global_threshold(self, tmp_path: Path) -> None:
        """categories=None 禁用类别分组，用全局阈值."""
        data_hist = {
            "benchmarks": [
                {
                    "name": "test_serial_compile_baseline",
                    "stats": {"median": 0.5, "min": 0.5, "mean": 0.5, "stddev": 0, "rounds": 20},
                }
            ]
        }
        data_cur = {
            "benchmarks": [
                {
                    "name": "test_serial_compile_baseline",
                    "stats": {"median": 0.56, "min": 0.56, "mean": 0.56, "stddev": 0, "rounds": 20},
                }
            ]
        }
        (tmp_path / "001.json").write_text(json.dumps(data_hist), encoding="utf-8")
        import os

        cur = tmp_path / "002.json"
        cur.write_text(json.dumps(data_cur), encoding="utf-8")
        ts = cur.stat().st_mtime + 100
        os.utime(cur, (ts, ts))
        # 退化 12%，全局阈值 25% 不触发，但若类别启用（10%）会触发
        assert cb.compare_entry(bench_dir=tmp_path, threshold=25.0, categories=None) == 0
        # 不传 categories=None 时类别启用，退化 12% > 10% 触发
        assert cb.compare_entry(bench_dir=tmp_path, threshold=25.0) == 1

    def test_category_regression_exit_one(self, tmp_path: Path) -> None:
        """类别阈值触发的退化 exit 1，且输出含类别信息."""
        data_hist = {
            "benchmarks": [
                {
                    "name": "test_serial_compile_baseline",
                    "stats": {"median": 0.5, "min": 0.5, "mean": 0.5, "stddev": 0, "rounds": 20},
                }
            ]
        }
        data_cur = {
            "benchmarks": [
                {
                    "name": "test_serial_compile_baseline",
                    "stats": {"median": 0.60, "min": 0.60, "mean": 0.60, "stddev": 0, "rounds": 20},
                }
            ]
        }
        (tmp_path / "001.json").write_text(json.dumps(data_hist), encoding="utf-8")
        import os

        cur = tmp_path / "002.json"
        cur.write_text(json.dumps(data_cur), encoding="utf-8")
        ts = cur.stat().st_mtime + 100
        os.utime(cur, (ts, ts))
        # 退化 20% > 10% 类别阈值
        assert cb.compare_entry(bench_dir=tmp_path, threshold=25.0) == 1


class TestFindBenchmarkFilesEdge:
    """_find_benchmark_files 与 _identify_current_file 边界."""

    def test_non_directory_returns_empty(self, tmp_path: Path) -> None:
        """bench_dir 非目录时返回空列表."""
        file_path = tmp_path / "not_a_dir.json"
        file_path.write_text("{}", encoding="utf-8")
        assert cb._find_benchmark_files(file_path) == []

    def test_identify_current_empty(self) -> None:
        """空文件列表返回 None."""
        assert cb._identify_current_file([]) is None


class TestParseBenchmarkFileEdge:
    """_parse_benchmark_file 容错边界."""

    def test_non_dict_benchmark_entry_skipped(self, tmp_path: Path) -> None:
        """benchmarks 列表中非 dict 条目（如 string）跳过."""
        data = {
            "benchmarks": [
                "not a dict",
                {"name": "good", "stats": {"median": 0.001}},
                123,
            ]
        }
        p = tmp_path / "mixed.json"
        p.write_text(json.dumps(data), encoding="utf-8")
        entries = cb._parse_benchmark_file(p)
        assert len(entries) == 1
        assert entries[0].name == "good"

    def test_malformed_name_or_stats_skipped(self, tmp_path: Path) -> None:
        """name 非 str 或 stats 非 dict 时跳过该条目."""
        data = {
            "benchmarks": [
                {"name": 123, "stats": {"median": 0.001}},
                {"name": "bad", "stats": "not a dict"},
                {"name": "good", "stats": {"median": 0.002}},
            ]
        }
        p = tmp_path / "malformed.json"
        p.write_text(json.dumps(data), encoding="utf-8")
        entries = cb._parse_benchmark_file(p)
        assert len(entries) == 1
        assert entries[0].name == "good"


class TestImprovementsBranch:
    """compare 中 improvements > 0 的提升分支."""

    def test_current_faster_than_best_counts_improvement(self, tmp_path: Path) -> None:
        """当前 median 比历史最佳低 30% 时计入 improvements."""

        self._write_bench_file(tmp_path / "001_hist.json", [("t1", 0.100)], mtime_offset=-100)
        self._write_bench_file(tmp_path / "002_cur.json", [("t1", 0.070)], mtime_offset=0)
        report = cb.compare(tmp_path, threshold=25.0)
        assert report.improvements == 1
        row = report.rows[0]
        assert row.delta_pct == pytest.approx(-30.0, abs=0.1)
        assert row.is_regression is False
        assert row.is_current_best is True

    def _write_bench_file(self, path: Path, entries: list[tuple[str, float]], mtime_offset: float = 0.0) -> None:
        import os

        data: dict[str, Any] = {
            "benchmarks": [
                {"name": n, "stats": {"median": m, "min": m, "mean": m, "stddev": 0, "rounds": 20}} for n, m in entries
            ]
        }
        path.write_text(json.dumps(data), encoding="utf-8")
        if mtime_offset:
            ts = path.stat().st_mtime + mtime_offset
            os.utime(path, (ts, ts))


class TestDetectSystemicRegressionEdge:
    """_detect_systemic_regression 边界：退化列表为空."""

    def test_no_regression_rows_no_trigger(self) -> None:
        """无退化行时 regressed_deltas 为空，不触发 systemic."""
        rows = [
            _row("t1", 1.10, 1.0, is_regression=False, delta_pct=10.0),
            _row("t2", 1.05, 1.0, is_regression=False, delta_pct=5.0),
            _row("t3", 1.08, 1.0, is_regression=False, delta_pct=8.0),
            _row("t4", 1.02, 1.0, is_regression=False, delta_pct=2.0),
            _row("t5", 1.12, 1.0, is_regression=False, delta_pct=12.0),
        ]
        report = _report(rows)
        cb._detect_systemic_regression(report)
        assert report.is_systemic is False

    def test_manual_regressions_count_mismatch(self) -> None:
        """手工 report.regressions=5 但所有行 is_regression=False，regressed_deltas 为空."""
        rows = [
            _row("t1", 1.20, 1.0, is_regression=False, delta_pct=20.0),
            _row("t2", 1.20, 1.0, is_regression=False, delta_pct=20.0),
            _row("t3", 1.20, 1.0, is_regression=False, delta_pct=20.0),
            _row("t4", 1.20, 1.0, is_regression=False, delta_pct=20.0),
            _row("t5", 1.20, 1.0, is_regression=False, delta_pct=20.0),
        ]
        report = _report(rows, regressions=5)
        cb._detect_systemic_regression(report)
        assert report.is_systemic is False


class TestFormatHelpers:
    """_format_time 与 _format_pct 边界分支."""

    def test_format_time_microseconds(self) -> None:
        """< 1ms 的耗时格式化为 µs."""
        result = cb._format_time(0.0005)
        assert "µs" in result
        assert "500" in result

    def test_format_pct_negative(self) -> None:
        """负百分比不加 + 前缀."""
        assert cb._format_pct(-15.5) == "-15.5%"


class TestPrintReportStatus:
    """print_report 状态列渲染边界."""

    def test_print_report_first_run_status(self, capsys: pytest.CaptureFixture[str]) -> None:
        """首次运行的测试在状态列显示 '首次'."""
        rows = [_row("t1", 1.0, 1.0, is_first_run=True)]
        report = _report(rows, no_history=1)
        cb.print_report(report, threshold=25.0)
        out = capsys.readouterr().out
        assert "首次" in out

    def test_print_report_improvement_status(self, capsys: pytest.CaptureFixture[str]) -> None:
        """显著提升的测试显示 '提升'."""
        rows = [_row("t1", 0.70, 1.0, delta_pct=-30.0)]
        report = _report(rows)
        cb.print_report(report, threshold=25.0)
        out = capsys.readouterr().out
        assert "提升" in out

    def test_print_report_regression_detail_list(self, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
        """compare_entry 有退化时输出退化详情列表（for 循环覆盖）."""
        import os

        data_hist = {
            "benchmarks": [{"name": "t1", "stats": {"median": 0.1, "min": 0.1, "mean": 0.1, "stddev": 0, "rounds": 20}}]
        }
        data_cur = {
            "benchmarks": [{"name": "t1", "stats": {"median": 0.2, "min": 0.2, "mean": 0.2, "stddev": 0, "rounds": 20}}]
        }
        p1 = tmp_path / "001.json"
        p1.write_text(json.dumps(data_hist), encoding="utf-8")
        p2 = tmp_path / "002.json"
        p2.write_text(json.dumps(data_cur), encoding="utf-8")
        ts = p2.stat().st_mtime + 100
        os.utime(p2, (ts, ts))
        exit_code = cb.compare_entry(bench_dir=tmp_path, threshold=25.0)
        out = capsys.readouterr().out
        assert "退化" in out
        assert exit_code == 1


class TestCompareEntryDefaults:
    """compare_entry 默认参数与 None 路径."""

    def test_compare_entry_defaults_bench_dir_none(self, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
        """bench_dir=None 时使用默认的 Path('.benchmarks')."""
        bench = tmp_path / ".benchmarks"
        bench.mkdir()
        old_cwd = Path.cwd()
        import os

        os.chdir(tmp_path)
        try:
            exit_code = cb.compare_entry(bench_dir=None, threshold=25.0)
        finally:
            os.chdir(old_cwd)
        assert exit_code == 0
        out = capsys.readouterr().out
        assert "无 benchmark" in out


class TestCompareDefensive:
    """compare 与 compare_entry 防御性分支."""

    def test_identify_current_returns_none_defensive(self, tmp_path: Path) -> None:
        """patch _identify_current_file 返回 None，触发 279 行防御分支."""
        import json
        from unittest.mock import patch

        data = {
            "benchmarks": [{"name": "t1", "stats": {"median": 0.1, "min": 0.1, "mean": 0.1, "stddev": 0, "rounds": 20}}]
        }
        p = tmp_path / "001.json"
        p.write_text(json.dumps(data), encoding="utf-8")
        with patch.object(cb, "_identify_current_file", return_value=None):
            report = cb.compare(tmp_path)
        # 直接返回空 report
        assert report.total_benchmarks == 0
        assert report.rows == []

    def test_regressions_but_empty_rows(self, capsys: pytest.CaptureFixture[str]) -> None:
        """手工 report.regressions>0 但 rows 为空——for 循环零迭代覆盖 branch."""
        report = cb.ComparisonReport(regressions=1, total_benchmarks=1)
        exit_code = cb.compare_entry.__wrapped__ if hasattr(cb.compare_entry, "__wrapped__") else cb.compare_entry
        # 直接调用内部函数构造 report.regressions>0 但 rows=[]
        # 改走 print_report + 手工 report
        cb.print_report(report, threshold=25.0)
        # 单独验证 compare_entry 的退化列表输出逻辑
        # 用手工构造的 report：regressions=1 但 rows 没有 is_regression
        report2 = cb.ComparisonReport(
            rows=[],
            regressions=1,
            total_benchmarks=1,
        )
        # 直接调用函数体跳过 compare（无文件 bench_dir=None）
        from unittest.mock import patch as _patch

        with _patch.object(cb, "compare", return_value=report2):
            exit_code = cb.compare_entry(bench_dir=None, threshold=25.0)
        assert exit_code == 1


class TestMixedRegressionsAndNormal:
    """compare_entry 退化详情：有 regressions 也有非退化行."""

    def test_regression_detail_mixed_rows(self, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
        """两个测试：一个退化、一个不退化，覆盖 if row.is_regression=False 分支."""
        import os

        data_hist = {
            "benchmarks": [
                {"name": "t_reg", "stats": {"median": 0.1, "min": 0.1, "mean": 0.1, "stddev": 0, "rounds": 20}},
                {"name": "t_ok", "stats": {"median": 0.1, "min": 0.1, "mean": 0.1, "stddev": 0, "rounds": 20}},
            ]
        }
        data_cur = {
            "benchmarks": [
                {"name": "t_reg", "stats": {"median": 0.2, "min": 0.2, "mean": 0.2, "stddev": 0, "rounds": 20}},
                {"name": "t_ok", "stats": {"median": 0.105, "min": 0.105, "mean": 0.105, "stddev": 0, "rounds": 20}},
            ]
        }
        p1 = tmp_path / "001.json"
        p1.write_text(json.dumps(data_hist), encoding="utf-8")
        p2 = tmp_path / "002.json"
        p2.write_text(json.dumps(data_cur), encoding="utf-8")
        ts = p2.stat().st_mtime + 100
        os.utime(p2, (ts, ts))
        exit_code = cb.compare_entry(bench_dir=tmp_path, threshold=25.0)
        out = capsys.readouterr().out
        assert "t_reg" in out
        assert exit_code == 1
