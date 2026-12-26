from __future__ import annotations

from runvariance.analysis.fingerprints import (
    FailureFingerprint,
    extract_fingerprints,
    normalize_error_text,
)
from runvariance.core.enums import AttemptStatus
from runvariance.core.models import ExecutionAttempt, PhaseResult, TestStatus, TestAnalysis


def _attempt(nodeid: str, run_index: int, status, duration=0.1, error_type=None, error_message=None, stacktrace=None, phase="call") -> ExecutionAttempt:
    phases = [PhaseResult(phase, "failed" if status.value == "FAILED" else "passed", duration, stacktrace)]
    return ExecutionAttempt(
        nodeid=nodeid,
        run_index=run_index,
        status=status,
        duration_seconds=duration,
        phases=phases,
        error_type=error_type,
        error_message=error_message,
        stacktrace=stacktrace,
    )


def _test_analysis(nodeid: str, status: TestStatus, attempts: list[ExecutionAttempt]) -> TestAnalysis:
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
        average_duration=0.1,
        duration_stddev=0.0,
        evidence_level=None,  # type: ignore[arg-type]
        failure_rate_ci_low=None,
        failure_rate_ci_high=None,
        attempt_results=attempts,
    )


def test_normalize_error_text_replaces_variable_values() -> None:
    text = 'File "/app/src/models.py", line 42, in connect\n  raise ConnectionError("connect to 10.0.0.5:5432 timed out after 3.14s")'
    normalized = normalize_error_text(text)
    assert normalized is not None
    # Variable values (paths, addresses, timestamps, numbers) are replaced.
    assert "<STR>" in normalized
    # Digits of any length are replaced by <INT>.
    assert "<INT>" in normalized
    assert "10.0.0.5" not in normalized
    assert "3.14" not in normalized
    assert "models.py" not in normalized
    assert "/app/src/models.py" not in normalized


def test_normalize_error_text_none_returns_none() -> None:
    assert normalize_error_text(None) is None


def test_extract_fingerprints_groups_similar_failures() -> None:
    attempts_a = [
        _attempt("tests/test_db.py::test_insert", 1, AttemptStatus.FAILED, error_type="ConnectionError", error_message="connection refused to db", stacktrace="ConnectionError: connection refused to db"),
        _attempt("tests/test_db.py::test_insert", 3, AttemptStatus.FAILED, error_type="ConnectionError", error_message="connection refused to db", stacktrace="ConnectionError: connection refused to db"),
    ]
    attempts_b = [
        _attempt("tests/test_cache.py::test_get", 1, AttemptStatus.FAILED, error_type="ConnectionError", error_message="connection refused to db", stacktrace="ConnectionError: connection refused to db"),
    ]
    tests = [
        _test_analysis("tests/test_db.py::test_insert", TestStatus.FLAKY, attempts_a),
        _test_analysis("tests/test_cache.py::test_get", TestStatus.FLAKY, attempts_b),
    ]
    fingerprints = extract_fingerprints(tests)
    # Both share ConnectionError + UNKNOWN category + call phase + same message -> same fingerprint.
    assert len(fingerprints) == 1
    fp = fingerprints[0]
    assert isinstance(fp, FailureFingerprint)
    assert fp.test_count == 2
    assert fp.attempt_count == 3
    assert "tests/test_db.py::test_insert" in fp.tests
    assert "tests/test_cache.py::test_get" in fp.tests


def test_extract_fingerprints_different_error_types_are_separate() -> None:
    attempts_a = [_attempt("tests/test_a.py::test_x", 1, AttemptStatus.FAILED, error_type="ZeroDivisionError", error_message="division by zero", stacktrace="ZeroDivisionError: division by zero")]
    attempts_b = [_attempt("tests/test_b.py::test_y", 1, AttemptStatus.FAILED, error_type="ConnectionError", error_message="connection refused", stacktrace="ConnectionError: connection refused")]
    tests = [
        _test_analysis("tests/test_a.py::test_x", TestStatus.FLAKY, attempts_a),
        _test_analysis("tests/test_b.py::test_y", TestStatus.FLAKY, attempts_b),
    ]
    fingerprints = extract_fingerprints(tests)
    assert len(fingerprints) == 2


def test_extract_fingerprints_ignores_passing_tests() -> None:
    attempts = [_attempt("tests/test_ok.py::test_ok", 1, AttemptStatus.PASSED)]
    tests = [_test_analysis("tests/test_ok.py::test_ok", TestStatus.STABLE_PASS, attempts)]
    fingerprints = extract_fingerprints(tests)
    assert fingerprints == []


def test_extract_fingerprints_uses_session_environment() -> None:
    attempts = [_attempt("tests/test_x.py::test_y", 1, AttemptStatus.FAILED, error_type="TimeoutError", error_message="timed out", stacktrace="TimeoutError: timed out")]
    tests = [_test_analysis("tests/test_x.py::test_y", TestStatus.FLAKY, attempts)]
    fingerprints = extract_fingerprints(
        tests,
        session_platform="Linux",
        session_python_version="3.12",
        session_source_revision="abc123",
        session_started_at="2026-01-01T00:00:00",
    )
    assert len(fingerprints) == 1
    env = fingerprints[0].environments
    assert any("Linux" in key for key in env)
