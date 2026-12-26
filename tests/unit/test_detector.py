from runvariance.analysis.detector import analyze_attempts, wilson_interval
from runvariance.core.enums import AttemptStatus, EvidenceLevel, TestStatus
from runvariance.core.models import ExecutionAttempt, PhaseResult


def attempt(status: AttemptStatus, run: int) -> ExecutionAttempt:
    return ExecutionAttempt("test_sample", run, status, 0.1)


def test_mixed_results_are_flaky_after_minimum_observations() -> None:
    results = analyze_attempts([attempt(AttemptStatus.PASSED, 1), attempt(AttemptStatus.FAILED, 2),
                                attempt(AttemptStatus.PASSED, 3), attempt(AttemptStatus.FAILED, 4),
                                attempt(AttemptStatus.PASSED, 5)], minimum_runs=5)
    assert results[0].status == TestStatus.FLAKY
    assert results[0].failure_rate == 0.4
    assert results[0].transitions == 4


def test_all_pass_is_stable_pass() -> None:
    results = analyze_attempts([attempt(AttemptStatus.PASSED, run) for run in range(1, 6)])
    assert results[0].status == TestStatus.STABLE_PASS
    assert results[0].failure_rate == 0


def test_all_fail_is_stable_fail() -> None:
    results = analyze_attempts([attempt(AttemptStatus.FAILED, run) for run in range(1, 6)])
    assert results[0].status == TestStatus.STABLE_FAIL
    assert results[0].failure_rate == 1


def test_too_few_observations_are_inconclusive() -> None:
    results = analyze_attempts([attempt(AttemptStatus.PASSED, 1), attempt(AttemptStatus.FAILED, 2)], minimum_runs=5)
    assert results[0].status == TestStatus.INCONCLUSIVE
    assert results[0].evidence_level == EvidenceLevel.LOW


def test_skips_are_excluded_from_rate() -> None:
    results = analyze_attempts([attempt(AttemptStatus.PASSED, 1), attempt(AttemptStatus.SKIPPED, 2),
                                attempt(AttemptStatus.PASSED, 3), attempt(AttemptStatus.PASSED, 4),
                                attempt(AttemptStatus.PASSED, 5), attempt(AttemptStatus.PASSED, 6)], minimum_runs=5)
    assert results[0].status == TestStatus.STABLE_PASS
    assert results[0].skipped == 1
    assert results[0].pass_rate == 1


def test_wilson_interval_is_bounded_and_contains_estimate() -> None:
    interval = wilson_interval(2, 10)
    assert interval is not None
    assert interval[0] <= 0.2 <= interval[1]
    assert 0 <= interval[0] <= interval[1] <= 1


def test_phase_timing_and_collection_gaps_are_reported() -> None:
    observations = [
        ExecutionAttempt(
            "test_profiled", 1, AttemptStatus.PASSED, 0.30,
            phases=[PhaseResult("setup", "passed", 0.10), PhaseResult("call", "passed", 0.20)],
        ),
        ExecutionAttempt(
            "test_profiled", 2, AttemptStatus.PASSED, 0.60,
            phases=[PhaseResult("setup", "passed", 0.20), PhaseResult("call", "passed", 0.40)],
        ),
        ExecutionAttempt(
            "test_profiled", 3, AttemptStatus.FAILED, 0.90,
            phases=[PhaseResult("setup", "passed", 0.30), PhaseResult("call", "failed", 0.60)],
        ),
    ]

    result = analyze_attempts(observations, minimum_runs=2, runs_completed=5)[0]

    assert result.observed_runs == 3
    assert result.not_observed == 2
    assert result.duration_p95 == 0.9
    assert result.duration_mad == 0.3
    assert result.duration_cv is not None and result.duration_cv > 0
    assert result.phase_duration_stats["setup"]["mean"] == 0.2
    assert result.phase_duration_stats["call"]["p95"] == 0.6
