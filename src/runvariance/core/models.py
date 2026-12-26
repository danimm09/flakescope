from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any

from runvariance.core.enums import AttemptStatus, EvidenceLevel, TestStatus


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@dataclass(slots=True)
class PhaseResult:
    phase: str
    outcome: str
    duration_seconds: float = 0.0
    error_text: str | None = None


@dataclass(slots=True)
class ExecutionAttempt:
    nodeid: str
    run_index: int
    status: AttemptStatus
    duration_seconds: float
    phases: list[PhaseResult] = field(default_factory=list)
    error_type: str | None = None
    error_message: str | None = None
    stacktrace: str | None = None
    random_seed: int | None = None
    retry_count: int = 0
    retry_failures: list[dict[str, str | None]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["status"] = self.status.value
        return data


@dataclass(slots=True)
class TestAnalysis:
    nodeid: str
    status: TestStatus
    attempts: int
    passed: int
    failed: int
    skipped: int
    error: int
    failure_rate: float | None
    pass_rate: float | None
    transitions: int
    average_duration: float | None
    duration_stddev: float | None
    evidence_level: EvidenceLevel
    failure_rate_ci_low: float | None
    failure_rate_ci_high: float | None
    attempt_results: list[ExecutionAttempt] = field(default_factory=list)
    observed_runs: int = 0
    not_observed: int = 0
    duration_p95: float | None = None
    duration_mad: float | None = None
    duration_cv: float | None = None
    median_duration: float | None = None
    phase_duration_stats: dict[str, dict[str, float | int | None]] = field(default_factory=dict)

    def to_dict(self, include_attempts: bool = True) -> dict[str, Any]:
        result: dict[str, Any] = {
            "nodeid": self.nodeid,
            "status": self.status.value,
            "attempts": self.attempts,
            "passed": self.passed,
            "failed": self.failed,
            "skipped": self.skipped,
            "error": self.error,
            "failure_rate": self.failure_rate,
            "pass_rate": self.pass_rate,
            "transitions": self.transitions,
            "average_duration": self.average_duration,
            "median_duration": self.median_duration,
            "duration_stddev": self.duration_stddev,
            "duration_p95": self.duration_p95,
            "duration_mad": self.duration_mad,
            "duration_cv": self.duration_cv,
            "observed_runs": self.observed_runs,
            "not_observed": self.not_observed,
            "phase_duration_stats": self.phase_duration_stats,
            "evidence_level": self.evidence_level.value,
            "failure_rate_ci_95": {
                "low": self.failure_rate_ci_low,
                "high": self.failure_rate_ci_high,
            },
        }
        if include_attempts:
            result["attempt_results"] = [attempt.to_dict() for attempt in self.attempt_results]
        return result


@dataclass(slots=True)
class RunError:
    run_index: int
    kind: str
    message: str
    return_code: int | None = None


@dataclass(slots=True)
class AnalysisSession:
    session_id: str
    project_name: str
    project_path: str
    started_at: str
    completed_at: str | None
    runs_requested: int
    python_version: str
    pytest_version: str | None
    platform: str
    status: str
    test_analyses: list[TestAnalysis] = field(default_factory=list)
    run_errors: list[RunError] = field(default_factory=list)
    random_order: bool = False
    seed: int | None = None
    source_revision: str | None = None
    execution_source: str = "pytest"
    runs_completed: int | None = None

    def summary(self) -> dict[str, int]:
        counts = {status.value: 0 for status in TestStatus}
        for test in self.test_analyses:
            counts[test.status.value] += 1
        return counts

    def to_dict(self, include_attempts: bool = True) -> dict[str, Any]:
        return {
            "schema_version": 2,
            "session_id": self.session_id,
            "project_name": self.project_name,
            "started_at": self.started_at,
            "completed_at": self.completed_at,
            "runs_requested": self.runs_requested,
            "runs_completed": self.runs_completed,
            "python_version": self.python_version,
            "pytest_version": self.pytest_version,
            "platform": self.platform,
            "status": self.status,
            "random_order": self.random_order,
            "seed": self.seed,
            "source_revision": self.source_revision,
            "execution_source": self.execution_source,
            "summary": self.summary(),
            "run_errors": [asdict(error) for error in self.run_errors],
            "tests": [test.to_dict(include_attempts=include_attempts) for test in self.test_analyses],
        }
