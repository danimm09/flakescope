"""Runtime Regression Intelligence: duration regression detection across sessions.

Compares two AnalysisSession snapshots (before / after) and surfaces tests whose
runtime characteristics have materially deteriorated. The comparison is
descriptive and environment-aware: it reports whether the two sessions ran on
equivalent platforms and Python versions so a slower machine is not mistaken
for a software regression.

All thresholds are configurable and all signals are explainable: each reported
regression names the metric, the before/after values, the magnitude, and the
affected execution phase(s).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from runvariance.core.models import AnalysisSession, TestAnalysis

DEFAULT_DURATION_REGRESSION_RATIO = 1.50
DEFAULT_P95_REGRESSION_RATIO = 1.50
DEFAULT_CV_REGRESSION_DELTA = 0.20
DEFAULT_CV_REGRESSION_RATIO = 2.00
DEFAULT_MIN_OBSERVATIONS = 3

_SEVERITY_BANDS: list[tuple[float, str]] = [
    (2.00, "critical"),
    (1.50, "high"),
    (1.25, "medium"),
    (1.10, "low"),
]


def _severity_for(ratio: float) -> str:
    for threshold, label in _SEVERITY_BANDS:
        if ratio >= threshold:
            return label
    return "low"


def _safe_ratio(after: float | None, before: float | None) -> float | None:
    if before is None or after is None or before <= 0:
        return None
    return after / before


def _phase_regressions(
    before_phases: dict[str, dict[str, Any]],
    after_phases: dict[str, dict[str, Any]],
    duration_ratio: float,
) -> dict[str, dict[str, Any]]:
    deteriorated: dict[str, dict[str, Any]] = {}
    for phase_name, after_stats in after_phases.items():
        before_stats = before_phases.get(phase_name, {})
        before_median = before_stats.get("median")
        after_median = after_stats.get("median")
        if before_median is None or after_median is None or before_median <= 0:
            continue
        ratio = after_median / before_median
        if ratio >= duration_ratio:
            deteriorated[phase_name] = {
                "before_median": before_median,
                "after_median": after_median,
                "ratio": round(ratio, 4),
                "severity": _severity_for(ratio),
            }
    return deteriorated


@dataclass(slots=True)
class RegressionSignal:
    """One detected regression for a single test."""

    nodeid: str
    metric: str
    before: float | None
    after: float | None
    absolute_delta: float | None
    relative_delta_percent: float | None
    ratio: float | None
    severity: str
    phase_regressions: dict[str, dict[str, Any]] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "nodeid": self.nodeid,
            "metric": self.metric,
            "before": self.before,
            "after": self.after,
            "absolute_delta": self.absolute_delta,
            "relative_delta_percent": self.relative_delta_percent,
            "ratio": self.ratio,
            "severity": self.severity,
            "phase_regressions": self.phase_regressions,
        }


@dataclass(slots=True)
class RegressionReport:
    """Full regression comparison between two sessions."""

    before_session_id: str
    after_session_id: str
    before_revision: str | None
    after_revision: str | None
    before_platform: str | None
    after_platform: str | None
    before_python_version: str | None
    after_python_version: str | None
    equivalent_environment: bool
    environment_differences: list[str] = field(default_factory=list)
    tests_regressed: list[RegressionSignal] = field(default_factory=list)
    tests_improved: list[RegressionSignal] = field(default_factory=list)
    summary: dict[str, int] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "before_session_id": self.before_session_id,
            "after_session_id": self.after_session_id,
            "before_revision": self.before_revision,
            "after_revision": self.after_revision,
            "before_platform": self.before_platform,
            "after_platform": self.after_platform,
            "before_python_version": self.before_python_version,
            "after_python_version": self.after_python_version,
            "equivalent_environment": self.equivalent_environment,
            "environment_differences": self.environment_differences,
            "tests_regressed": [s.to_dict() for s in self.tests_regressed],
            "tests_improved": [s.to_dict() for s in self.tests_improved],
            "summary": self.summary,
        }


def _build_index(tests: list[TestAnalysis]) -> dict[str, TestAnalysis]:
    return {test.nodeid: test for test in tests}


def _environment_differences(before: AnalysisSession, after: AnalysisSession) -> list[str]:
    """Return environment dimensions that make timing comparisons less direct."""
    differences: list[str] = []
    if before.platform != after.platform:
        differences.append("platform")
    if before.python_version != after.python_version:
        differences.append("python_version")
    if before.pytest_version != after.pytest_version:
        differences.append("pytest_version")
    if before.execution_source != after.execution_source:
        differences.append("execution_source")
    return differences


def _equivalent_environment(before: AnalysisSession, after: AnalysisSession) -> bool:
    return not _environment_differences(before, after)


def compare_sessions(
    before: AnalysisSession,
    after: AnalysisSession,
    *,
    duration_ratio: float = DEFAULT_DURATION_REGRESSION_RATIO,
    p95_ratio: float = DEFAULT_P95_REGRESSION_RATIO,
    cv_delta: float = DEFAULT_CV_REGRESSION_DELTA,
    cv_ratio: float = DEFAULT_CV_REGRESSION_RATIO,
    min_observations: int = DEFAULT_MIN_OBSERVATIONS,
) -> RegressionReport:
    """Compare ``before`` and ``after`` sessions and return regression signals.

    Only tests present in both sessions with enough valid observations on each
    side are considered. A regression is reported when the median, p95, or
    coefficient of variation deteriorates beyond the configured thresholds.
    """
    before_index = _build_index(before.test_analyses)
    after_index = _build_index(after.test_analyses)

    regressed: list[RegressionSignal] = []
    improved: list[RegressionSignal] = []

    common_nodeids = sorted(set(before_index) & set(after_index))
    for nodeid in common_nodeids:
        b = before_index[nodeid]
        a = after_index[nodeid]

        if (b.passed + b.failed) < min_observations or (a.passed + a.failed) < min_observations:
            continue

        phase_regressions = _phase_regressions(
            b.phase_duration_stats, a.phase_duration_stats, duration_ratio
        )

        before_median = b.median_duration if b.median_duration is not None else b.average_duration
        after_median = a.median_duration if a.median_duration is not None else a.average_duration
        ratio = _safe_ratio(after_median, before_median)
        if ratio is not None and ratio >= duration_ratio:
            regressed.append(
                RegressionSignal(
                    nodeid=nodeid,
                    metric="median_duration",
                    before=before_median,
                    after=after_median,
                    absolute_delta=round((after_median or 0) - (before_median or 0), 6),
                    relative_delta_percent=round((ratio - 1.0) * 100, 2),
                    ratio=round(ratio, 4),
                    severity=_severity_for(ratio),
                    phase_regressions=phase_regressions,
                )
            )
        elif ratio is not None and ratio <= (1.0 / duration_ratio):
            improved.append(
                RegressionSignal(
                    nodeid=nodeid,
                    metric="median_duration",
                    before=before_median,
                    after=after_median,
                    absolute_delta=round((after_median or 0) - (before_median or 0), 6),
                    relative_delta_percent=round((ratio - 1.0) * 100, 2),
                    ratio=round(ratio, 4),
                    severity="low",
                    phase_regressions={},
                )
            )

        ratio_p95 = _safe_ratio(a.duration_p95, b.duration_p95)
        if ratio_p95 is not None and ratio_p95 >= p95_ratio:
            if not any(s.nodeid == nodeid for s in regressed):
                regressed.append(
                    RegressionSignal(
                        nodeid=nodeid,
                        metric="duration_p95",
                        before=b.duration_p95,
                        after=a.duration_p95,
                        absolute_delta=round((a.duration_p95 or 0) - (b.duration_p95 or 0), 6),
                        relative_delta_percent=round((ratio_p95 - 1.0) * 100, 2),
                        ratio=round(ratio_p95, 4),
                        severity=_severity_for(ratio_p95),
                        phase_regressions=phase_regressions,
                    )
                )

        b_cv = b.duration_cv
        a_cv = a.duration_cv
        cv_worsened = False
        if b_cv is not None and a_cv is not None:
            if (a_cv - b_cv) >= cv_delta or (b_cv > 0 and (a_cv / b_cv) >= cv_ratio):
                cv_worsened = True
        if cv_worsened:
            if not any(s.nodeid == nodeid for s in regressed):
                regressed.append(
                    RegressionSignal(
                        nodeid=nodeid,
                        metric="duration_cv",
                        before=b_cv,
                        after=a_cv,
                        absolute_delta=round((a_cv or 0) - (b_cv or 0), 6) if b_cv is not None else None,
                        relative_delta_percent=round(((a_cv or 0) / (b_cv or 1) - 1.0) * 100, 2)
                        if b_cv is not None and b_cv > 0
                        else None,
                        ratio=round((a_cv or 0) / (b_cv or 1), 4) if b_cv is not None and b_cv > 0 else None,
                        severity="medium",
                        phase_regressions=phase_regressions,
                    )
                )

    regressed.sort(key=lambda s: {"critical": 0, "high": 1, "medium": 2, "low": 3}.get(s.severity, 9))

    summary = {
        "regressed": len(regressed),
        "improved": len(improved),
        "critical": sum(1 for s in regressed if s.severity == "critical"),
        "high": sum(1 for s in regressed if s.severity == "high"),
        "medium": sum(1 for s in regressed if s.severity == "medium"),
        "low": sum(1 for s in regressed if s.severity == "low"),
    }

    return RegressionReport(
        before_session_id=before.session_id,
        after_session_id=after.session_id,
        before_revision=before.source_revision,
        after_revision=after.source_revision,
        before_platform=before.platform,
        after_platform=after.platform,
        before_python_version=before.python_version,
        after_python_version=after.python_version,
        equivalent_environment=_equivalent_environment(before, after),
        environment_differences=_environment_differences(before, after),
        tests_regressed=regressed,
        tests_improved=improved,
        summary=summary,
    )

