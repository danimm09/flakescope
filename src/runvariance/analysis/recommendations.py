from runvariance.core.models import TestAnalysis


def recommendations_for(test: TestAnalysis) -> list[str]:
    suggestions: list[str] = []
    if test.status.value == "FLAKY":
        suggestions.append("Reproduce the test in isolation and compare failing versus passing attempts.")
        if test.transitions > 0:
            suggestions.append("Inspect shared state, test ordering, and cleanup between attempts.")
        if test.duration_stddev is not None and test.average_duration and test.duration_stddev / test.average_duration > 0.5:
            suggestions.append("Investigate timing sensitivity, external services, and resource contention.")
    if test.failed and test.passed == 0:
        suggestions.append("Investigate this as a consistently failing test rather than assuming flakiness.")
    if test.skipped:
        suggestions.append("Review skip conditions; skipped attempts are excluded from pass/failure rates.")
    if test.not_observed:
        suggestions.append(
            f"This test was not present in {test.not_observed} completed suite run(s); review collection drift, conditional discovery, and partial runner reports."
        )
    variable_phases: list[tuple[str, float]] = []
    for name, stats in test.phase_duration_stats.items():
        cv_val = stats.get("cv")
        if cv_val is not None and float(cv_val) >= 0.5:
            variable_phases.append((name, float(cv_val)))
    if variable_phases:
        phase_name, phase_cv = max(variable_phases, key=lambda item: item[1])
        suggestions.append(
            f"The {phase_name} phase has high observed duration variability (CV {phase_cv:.2f}); inspect work and external dependencies in that phase."
        )
    elif test.duration_cv is not None and test.duration_cv >= 0.5:
        suggestions.append(
            "Total test duration varies substantially across observations; compare machine load, caches, data size, and external services."
        )
    if test.evidence_level.value == "LOW":
        suggestions.append("Collect more valid observations before drawing a reliability conclusion.")
    return suggestions
