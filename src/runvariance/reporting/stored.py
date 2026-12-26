from __future__ import annotations

import json
from runvariance.core.enums import AttemptStatus, EvidenceLevel, TestStatus
from runvariance.core.models import AnalysisSession, ExecutionAttempt, PhaseResult, RunError, TestAnalysis


def stored_to_session(session_row: dict, rows: list[dict]) -> AnalysisSession:
    tests = []
    for row in rows:
        attempts = []
        for raw in row.get("attempt_results", []):
            phases = [PhaseResult(**phase) for phase in raw.get("phases", [])]
            attempts.append(ExecutionAttempt(
                nodeid=raw["nodeid"], run_index=raw["run_index"], status=AttemptStatus(raw["status"]),
                duration_seconds=raw["duration_seconds"], phases=phases, error_type=raw.get("error_type"),
                error_message=raw.get("error_message"), stacktrace=raw.get("stacktrace"),
                random_seed=raw.get("random_seed"), retry_count=raw.get("retry_count", 0),
                retry_failures=raw.get("retry_failures", []),
            ))
        median_duration = row.get("median_duration")
        if median_duration is None and attempts:
            from statistics import median
            median_duration = median(a.duration_seconds for a in attempts if a.duration_seconds >= 0)
        tests.append(TestAnalysis(
            nodeid=row["nodeid"], status=TestStatus(row["status"]), attempts=row["attempts"], passed=row["passed"],
            failed=row["failed"], skipped=row["skipped"], error=row["errors"], failure_rate=row["failure_rate"],
            pass_rate=row["pass_rate"], transitions=row["transitions"], average_duration=row["average_duration"],
            duration_stddev=row["duration_stddev"], evidence_level=EvidenceLevel(row["evidence_level"]),
            failure_rate_ci_low=row["ci_low"], failure_rate_ci_high=row["ci_high"], attempt_results=attempts,
            observed_runs=row.get("observed_runs", 0), not_observed=row.get("not_observed", 0),
            median_duration=median_duration, duration_p95=row.get("duration_p95"), duration_mad=row.get("duration_mad"),
            duration_cv=row.get("duration_cv"), phase_duration_stats=row.get("phase_duration_stats", {}),
        ))
    run_errors = [RunError(**item) for item in json.loads(session_row["run_errors_json"])]
    return AnalysisSession(
        session_id=session_row["session_id"], project_name=session_row["project_name"],
        project_path=session_row["project_path"], started_at=session_row["started_at"],
        completed_at=session_row["completed_at"], runs_requested=session_row["runs_requested"],
        runs_completed=session_row.get("runs_completed"),
        python_version=session_row["python_version"], pytest_version=session_row["pytest_version"],
        platform=session_row["platform"], status=session_row["status"],
        random_order=bool(session_row.get("random_order", 0)), seed=session_row.get("seed"),
        source_revision=session_row.get("source_revision"),
        execution_source=session_row.get("execution_source", "pytest"),
        test_analyses=tests, run_errors=run_errors,
    )
