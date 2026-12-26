from __future__ import annotations

from runvariance.analysis.regressions import RegressionReport, compare_sessions
from runvariance.core.enums import AttemptStatus, EvidenceLevel, TestStatus
from runvariance.core.models import (
    AnalysisSession,
    ExecutionAttempt,
    PhaseResult,
    TestAnalysis,
)


def _attempt(nodeid: str, run_index: int, status, duration=0.1) -> ExecutionAttempt:
    phases = [PhaseResult("call", "failed" if status.value == "FAILED" else "passed", duration)]
    return ExecutionAttempt(
        nodeid=nodeid,
        run_index=run_index,
        status=status,
        duration_seconds=duration,
        phases=phases,
    )


def _test_analysis(
    nodeid: str,
    status: TestStatus,
    attempts: list[ExecutionAttempt],
    avg_duration: float,
    p95: float,
    cv: float | None,
    phases: dict | None = None,
) -> TestAnalysis:
    return TestAnalysis(
        nodeid=nodeid,
        status=status,
        attempts=len(attempts),
        passed=sum(a.status == AttemptStatus.PASSED for a in attempts),
        failed=sum(a.status == AttemptStatus.FAILED for a in attempts),
        skipped=0,
        error=0,
        failure_rate=1.0 if status == TestStatus.STABLE_FAIL else 0.0,
        pass_rate=0.0,
        transitions=0,
        average_duration=avg_duration,
        duration_stddev=0.0,
        evidence_level=EvidenceLevel.HIGH,
        attempt_results=attempts,
        duration_p95=p95,
        duration_cv=cv,
        phase_duration_stats=phases or {},
        failure_rate_ci_low=None,
        failure_rate_ci_high=None,
    )


def _session(session_id: str, platform: str, python_version: str, revision: str, tests: list[TestAnalysis]) -> AnalysisSession:
    return AnalysisSession(
        session_id=session_id,
        project_name="proj",
        project_path="/proj",
        started_at="2026-01-01T00:00:00",
        completed_at="2026-01-01T00:01:00",
        runs_requested=5,
        runs_completed=5,
        python_version=python_version,
        pytest_version="8.0",
        platform=platform,
        status="completed",
        source_revision=revision,
        test_analyses=tests,
    )


def _stable_test(nodeid: str, duration: float) -> TestAnalysis:
    return _test_analysis(
        nodeid,
        TestStatus.STABLE_PASS,
        [_attempt(nodeid, i, AttemptStatus.PASSED, duration) for i in range(1, 4)],
        avg_duration=duration,
        p95=duration,
        cv=0.05,
        phases={"call": {"median": duration, "mean": duration, "p95": duration, "stddev": 0.0, "mad": 0.0, "cv": 0.05, "count": 3}},
    )


def test_compare_sessions_detects_duration_regression() -> None:
    before = _session("before-1", "Linux", "3.12", "rev-a", [_stable_test("tests/test_a.py::test_x", 0.10)])
    after = _session("after-1", "Linux", "3.12", "rev-b", [_stable_test("tests/test_a.py::test_x", 0.80)])
    report = compare_sessions(before, after)
    assert isinstance(report, RegressionReport)
    assert report.summary["regressed"] == 1
    assert report.tests_regressed[0].nodeid == "tests/test_a.py::test_x"
    assert report.tests_regressed[0].metric == "median_duration"
    assert report.tests_regressed[0].severity in {"high", "critical"}
    assert report.equivalent_environment is True


def test_compare_sessions_detects_improvement() -> None:
    before = _session("before-2", "Linux", "3.12", "rev-a", [_stable_test("tests/test_a.py::test_x", 0.80)])
    after = _session("after-2", "Linux", "3.12", "rev-b", [_stable_test("tests/test_a.py::test_x", 0.10)])
    report = compare_sessions(before, after)
    assert report.summary["improved"] == 1


def test_compare_sessions_flags_non_equivalent_environment() -> None:
    before = _session("before-3", "Linux", "3.12", "rev-a", [_stable_test("tests/test_a.py::test_x", 0.10)])
    after = _session("after-3", "Windows", "3.11", "rev-b", [_stable_test("tests/test_a.py::test_x", 0.10)])
    report = compare_sessions(before, after)
    assert report.equivalent_environment is False


def test_compare_sessions_skips_insufficient_observations() -> None:
    few_attempts = [_attempt("tests/test_a.py::test_x", 1, AttemptStatus.PASSED, 0.10)]
    test = _test_analysis("tests/test_a.py::test_x", TestStatus.INCONCLUSIVE, few_attempts, 0.10, 0.10, None)
    before = _session("before-4", "Linux", "3.12", "rev-a", [test])
    after = _session("after-4", "Linux", "3.12", "rev-b", [test])
    report = compare_sessions(before, after)
    assert report.summary["regressed"] == 0


def test_compare_sessions_different_tests_are_ignored() -> None:
    before = _session("before-5", "Linux", "3.12", "rev-a", [_stable_test("tests/test_a.py::test_x", 0.10)])
    after = _session("after-5", "Linux", "3.12", "rev-b", [_stable_test("tests/test_b.py::test_y", 0.80)])
    report = compare_sessions(before, after)
    assert report.summary["regressed"] == 0
    assert report.summary["improved"] == 0


def test_median_regression_ignores_single_extreme_duration_outlier() -> None:
    nodeid = "tests/test_a.py::test_robust"
    before_attempts = [_attempt(nodeid, i, AttemptStatus.PASSED, 0.1) for i in range(1, 6)]
    after_attempts = [
        _attempt(nodeid, 1, AttemptStatus.PASSED, 0.1),
        _attempt(nodeid, 2, AttemptStatus.PASSED, 0.1),
        _attempt(nodeid, 3, AttemptStatus.PASSED, 0.1),
        _attempt(nodeid, 4, AttemptStatus.PASSED, 0.1),
        _attempt(nodeid, 5, AttemptStatus.PASSED, 10.0),
    ]
    before_test = _test_analysis(nodeid, TestStatus.STABLE_PASS, before_attempts, 0.1, 0.1, 0.0)
    after_test = _test_analysis(nodeid, TestStatus.STABLE_PASS, after_attempts, 2.08, 10.0, 0.05)
    # Tests constructed by older integrations may not persist the median yet;
    # use values from the actual attempts when explicitly set below.
    before_test.median_duration = 0.1
    after_test.median_duration = 0.1
    after_test.duration_p95 = 0.1  # isolate median from the separately reported tail metric
    before = _session("robust-before", "Linux", "3.13", "rev-a", [before_test])
    after = _session("robust-after", "Linux", "3.13", "rev-b", [after_test])
    report = compare_sessions(before, after)
    assert report.summary["regressed"] == 0


def test_regression_threshold_is_applied_to_phase_metrics() -> None:
    nodeid = "tests/test_a.py::test_phase_threshold"
    before_test = _stable_test(nodeid, 0.1)
    after_test = _stable_test(nodeid, 0.2)
    before_test.median_duration = 0.1
    after_test.median_duration = 0.22
    before_test.phase_duration_stats = {"call": {"median": 0.1}}
    after_test.phase_duration_stats = {"call": {"median": 0.2}}
    before = _session("phase-before", "Linux", "3.13", "rev-a", [before_test])
    after = _session("phase-after", "Linux", "3.13", "rev-b", [after_test])
    report = compare_sessions(before, after, duration_ratio=2.1)
    assert len(report.tests_regressed) == 1
    assert report.tests_regressed[0].phase_regressions == {}



def test_environment_equivalence_includes_pytest_and_execution_source() -> None:
    before = _session("env-before", "Linux", "3.12", "rev-a", [_stable_test("tests/test_a.py::test_x", 0.1)])
    after = _session("env-after", "Linux", "3.12", "rev-b", [_stable_test("tests/test_a.py::test_x", 0.1)])
    after.pytest_version = "9.0"
    after.execution_source = "junit"

    report = compare_sessions(before, after)
    assert report.equivalent_environment is False
    assert report.environment_differences == ["pytest_version", "execution_source"]
    assert report.to_dict()["environment_differences"] == ["pytest_version", "execution_source"]
