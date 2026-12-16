from runvariance.analysis.classifier import classify_failure
from runvariance.core.enums import AttemptStatus
from runvariance.core.models import ExecutionAttempt, PhaseResult


def test_assertion_category() -> None:
    attempt = ExecutionAttempt("test_a", 1, AttemptStatus.FAILED, 0.1,
                               phases=[PhaseResult("call", "failed", 0.1, "AssertionError: expected 1")])
    assert classify_failure(attempt)[0] == "ASSERTION"


def test_timeout_category() -> None:
    attempt = ExecutionAttempt("test_a", 1, AttemptStatus.TIMEOUT, 1.0)
    assert classify_failure(attempt)[0] == "TIMEOUT"
