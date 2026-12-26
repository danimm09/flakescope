from runvariance.analysis.patterns import summarize_failure_patterns
from runvariance.analysis.recommendations import recommendations_for
from runvariance.analysis.detector import analyze_attempts
from runvariance.core.enums import AttemptStatus
from runvariance.core.models import ExecutionAttempt, PhaseResult


def test_failure_patterns_group_assertion_failures() -> None:
    attempts = [
        ExecutionAttempt("test_a", 1, AttemptStatus.FAILED, 0.1,
                         [PhaseResult("call", "failed", 0.1, "AssertionError: expected 1")]),
        ExecutionAttempt("test_b", 1, AttemptStatus.FAILED, 0.1,
                         [PhaseResult("call", "failed", 0.1, "AssertionError: expected 2")]),
    ]
    patterns = summarize_failure_patterns(attempts)
    assert patterns[0]["category"] == "ASSERTION"
    assert patterns[0]["count"] == 2


def test_flaky_recommendations_include_isolation_and_state_checks() -> None:
    attempts = [ExecutionAttempt("test_a", 1, AttemptStatus.PASSED, 0.1),
                ExecutionAttempt("test_a", 2, AttemptStatus.FAILED, 0.1),
                ExecutionAttempt("test_a", 3, AttemptStatus.PASSED, 0.1),
                ExecutionAttempt("test_a", 4, AttemptStatus.FAILED, 0.1),
                ExecutionAttempt("test_a", 5, AttemptStatus.PASSED, 0.1)]
    analysis = analyze_attempts(attempts)[0]
    recommendations = recommendations_for(analysis)
    assert any("isolation" in item for item in recommendations)
    assert any("shared state" in item for item in recommendations)


def test_triage_prioritizes_high_runtime_variability_without_calling_it_flaky() -> None:
    from runvariance.analysis.prioritization import prioritize_triage_rows

    rows = [
        {"nodeid": "stable-fast", "status": "STABLE_PASS", "duration_cv": 0.1},
        {"nodeid": "stable-variable", "status": "STABLE_PASS", "duration_cv": 0.8},
        {"nodeid": "flaky", "status": "FLAKY", "duration_cv": 0.1},
    ]
    prioritized = prioritize_triage_rows(rows, min_duration_cv=0.5)
    assert [row["nodeid"] for row in prioritized] == ["flaky", "stable-variable"]


def test_triage_threshold_can_be_lowered_and_validated() -> None:
    import pytest
    from runvariance.analysis.prioritization import prioritize_triage_rows

    rows = [{"nodeid": "variable", "status": "STABLE_PASS", "duration_cv": 0.2}]
    assert [row["nodeid"] for row in prioritize_triage_rows(rows, min_duration_cv=0.1)] == ["variable"]
    with pytest.raises(ValueError):
        prioritize_triage_rows(rows, min_duration_cv=-0.1)
