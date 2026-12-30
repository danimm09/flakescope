from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any


def prioritize_triage_rows(
    rows: Sequence[Mapping[str, Any]], min_duration_cv: float = 0.5
) -> list[Mapping[str, Any]]:
    """Select and rank observations that deserve engineering investigation.

    This is deterministic ordering, not a predictive risk score. Explicitly
    observed outcome inconsistency ranks first, followed by stable failures,
    collection gaps, and runtime variability.
    """
    if min_duration_cv < 0:
        raise ValueError("min_duration_cv must be non-negative")

    candidates = [
        row for row in rows
        if row.get("status") in {"FLAKY", "STABLE_FAIL"}
        or int(row.get("not_observed", 0) or 0) > 0
        or (
            row.get("duration_cv") is not None
            and float(row["duration_cv"]) >= min_duration_cv
        )
    ]

    def rank(row: Mapping[str, Any]) -> tuple[Any, ...]:
        status_raw = row.get("status")
        status: str = str(status_raw) if status_raw is not None else ""
        status_rank = {"FLAKY": 0, "STABLE_FAIL": 1}.get(status, 2)
        if status_rank is None:
            status_rank = 2
        duration_cv_raw = row.get("duration_cv")
        duration_cv: float = float(duration_cv_raw) if duration_cv_raw is not None else -1.0
        failure_rate_raw = row.get("failure_rate")
        failure_rate: float = float(failure_rate_raw) if failure_rate_raw is not None else -1.0
        return (
            status_rank,
            -int(row.get("not_observed", 0) or 0),
            -duration_cv,
            -failure_rate,
            -int(row.get("failed", 0) or 0),
            str(row.get("nodeid", "")),
        )

    return sorted(candidates, key=rank)
