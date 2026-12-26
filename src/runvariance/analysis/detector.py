from __future__ import annotations

import math
from collections import defaultdict
from statistics import mean, median, pstdev
from typing import Iterable

from runvariance.core.enums import AttemptStatus, EvidenceLevel, TestStatus
from runvariance.core.models import ExecutionAttempt, TestAnalysis


def wilson_interval(successes: int, total: int, z: float = 1.959963984540054) -> tuple[float, float] | None:
    """Return a two-sided Wilson score interval for a binomial proportion."""
    if total <= 0:
        return None
    proportion = successes / total
    denominator = 1 + (z * z / total)
    centre = (proportion + (z * z / (2 * total))) / denominator
    margin = (z * math.sqrt((proportion * (1 - proportion) / total) + (z * z / (4 * total * total)))) / denominator
    return max(0.0, centre - margin), min(1.0, centre + margin)


def _status_for(attempts: list[ExecutionAttempt], minimum_runs: int) -> TestStatus:
    if not attempts:
        return TestStatus.ERROR
    # Some JUnit producers record an earlier failed retry on the final passing
    # testcase. That is direct evidence of within-run flakiness even though the
    # suite-level final outcome is PASS.
    if any(attempt.retry_failures for attempt in attempts):
        return TestStatus.FLAKY
    valid = [a for a in attempts if a.status in {AttemptStatus.PASSED, AttemptStatus.FAILED}]
    if any(a.status in {AttemptStatus.ERROR, AttemptStatus.TIMEOUT, AttemptStatus.INTERRUPTED} for a in attempts) and not valid:
        return TestStatus.ERROR
    if len(valid) < minimum_runs:
        return TestStatus.INCONCLUSIVE
    outcomes = {a.status for a in valid}
    if outcomes == {AttemptStatus.PASSED, AttemptStatus.FAILED}:
        return TestStatus.FLAKY
    if outcomes == {AttemptStatus.PASSED}:
        return TestStatus.STABLE_PASS
    if outcomes == {AttemptStatus.FAILED}:
        return TestStatus.STABLE_FAIL
    return TestStatus.INCONCLUSIVE


def _nearest_rank(values: list[float], quantile: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    index = max(0, min(len(ordered) - 1, math.ceil(quantile * len(ordered)) - 1))
    return ordered[index]


def _phase_statistics(items: list[ExecutionAttempt]) -> dict[str, dict[str, float | int | None]]:
    grouped: dict[str, list[float]] = defaultdict(list)
    for attempt in items:
        for phase in attempt.phases:
            if math.isfinite(phase.duration_seconds) and phase.duration_seconds >= 0:
                grouped[phase.phase].append(phase.duration_seconds)
    result: dict[str, dict[str, float | int | None]] = {}
    for name, durations in sorted(grouped.items()):
        centre = median(durations)
        phase_mean = mean(durations)
        phase_stddev = pstdev(durations) if len(durations) > 1 else 0.0
        result[name] = {
            "count": len(durations),
            "mean": phase_mean,
            "median": centre,
            "p95": _nearest_rank(durations, 0.95),
            "stddev": phase_stddev,
            "mad": median([abs(value - centre) for value in durations]),
            "cv": phase_stddev / phase_mean if phase_mean > 0 else None,
        }
    return result


def analyze_attempts(
    attempts: Iterable[ExecutionAttempt], minimum_runs: int = 5, runs_completed: int | None = None
) -> list[TestAnalysis]:
    """Aggregate attempts by test and classify only when evidence is sufficient.

    A mixed PASS/FAIL history is classified as FLAKY only after at least
    ``minimum_runs`` valid (PASS or FAIL) observations. Skips are reported but
    excluded from the failure-rate denominator. Infrastructure errors are not
    treated as test failures. When ``runs_completed`` is supplied, collection
    gaps are measured against completed suite runs, not merely requested runs.
    """
    if minimum_runs < 2:
        raise ValueError("minimum_runs must be at least 2")
    grouped: dict[str, list[ExecutionAttempt]] = defaultdict(list)
    for attempt in attempts:
        grouped[attempt.nodeid].append(attempt)

    analyses: list[TestAnalysis] = []
    for nodeid in sorted(grouped):
        items = sorted(grouped[nodeid], key=lambda item: item.run_index)
        passed = sum(item.status == AttemptStatus.PASSED for item in items)
        failed = sum(item.status == AttemptStatus.FAILED for item in items)
        skipped = sum(item.status == AttemptStatus.SKIPPED for item in items)
        errors = sum(item.status in {AttemptStatus.ERROR, AttemptStatus.TIMEOUT, AttemptStatus.INTERRUPTED} for item in items)
        valid_count = passed + failed
        failure_rate = failed / valid_count if valid_count else None
        pass_rate = passed / valid_count if valid_count else None
        valid_outcomes = [item.status for item in items if item.status in {AttemptStatus.PASSED, AttemptStatus.FAILED}]
        transitions = sum(left != right for left, right in zip(valid_outcomes, valid_outcomes[1:]))
        durations = [item.duration_seconds for item in items if math.isfinite(item.duration_seconds) and item.duration_seconds >= 0]
        avg_duration = mean(durations) if durations else None
        std_duration = pstdev(durations) if len(durations) > 1 else (0.0 if durations else None)
        duration_median = median(durations) if durations else None
        duration_mad = median([abs(value - duration_median) for value in durations]) if duration_median is not None else None
        duration_p95 = _nearest_rank(durations, 0.95)
        duration_cv = (std_duration / avg_duration) if std_duration is not None and avg_duration and avg_duration > 0 else None
        observed_runs = len({item.run_index for item in items})
        not_observed = max(0, runs_completed - observed_runs) if runs_completed is not None else 0
        interval = wilson_interval(failed, valid_count)
        evidence = EvidenceLevel.LOW if valid_count < 5 else EvidenceLevel.MODERATE if valid_count < 20 else EvidenceLevel.HIGH
        analyses.append(TestAnalysis(
            nodeid=nodeid,
            status=_status_for(items, minimum_runs),
            attempts=len(items),
            passed=passed,
            failed=failed,
            skipped=skipped,
            error=errors,
            failure_rate=failure_rate,
            pass_rate=pass_rate,
            transitions=transitions,
            average_duration=avg_duration,
            median_duration=duration_median,
            duration_stddev=std_duration,
            evidence_level=evidence,
            failure_rate_ci_low=interval[0] if interval else None,
            failure_rate_ci_high=interval[1] if interval else None,
            attempt_results=items,
            observed_runs=observed_runs,
            not_observed=not_observed,
            duration_p95=duration_p95,
            duration_mad=duration_mad,
            duration_cv=duration_cv,
            phase_duration_stats=_phase_statistics(items),
        ))
    return analyses
