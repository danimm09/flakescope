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
    assert report.tests_regressed[0].metric == "average_duration"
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
