from __future__ import annotations

import platform
import uuid
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

from runvariance.adapters.junit_xml import parse_junit_file
from runvariance.analysis.detector import analyze_attempts
from runvariance.core.exceptions import JUnitImportError
from runvariance.core.models import AnalysisSession, RunError


def ingest_junit_run_groups(
    report_groups: list[tuple[int, list[Path]]],
    project_root: Path,
    project_name: str,
    minimum_runs: int = 2,
    source_revision: str | None = None,
    run_errors: list[RunError] | None = None,
    runs_requested: int | None = None,
    execution_source: str = "junit-xml",
    session_id: str | None = None,
) -> AnalysisSession:
    """Import explicit groups of JUnit reports, preserving the requested run indexes.

    Each ``(run_index, paths)`` pair represents one complete suite execution. A
    group is all-or-nothing: if one XML file is invalid or duplicates a test
    identity from another shard in the same run, every report in that group is
    excluded from the statistical sample.
    """
    if minimum_runs < 2:
        raise ValueError("minimum_runs must be at least 2")
    if not report_groups and not run_errors:
        raise ValueError("At least one JUnit report group or execution error is required")

    started_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    attempts = []
    errors = list(run_errors or [])
    completed_runs = 0

    for run_index, paths_for_run in report_groups:
        run_attempts = []
        seen: set[str] = set()
        group_valid = bool(paths_for_run)
        for path in paths_for_run:
            try:
                parsed = parse_junit_file(path, run_index)
                duplicates = seen.intersection(item.nodeid for item in parsed)
                if duplicates:
                    names = ", ".join(sorted(duplicates)[:5])
                    raise JUnitImportError(
                        f"Duplicate test identity across XML files for run {run_index}: {names}. "
                        "Use one final record per test in a grouped run."
                    )
                seen.update(item.nodeid for item in parsed)
                run_attempts.extend(parsed)
            except JUnitImportError as exc:
                group_valid = False
                errors.append(RunError(run_index, "JUNIT_IMPORT", str(exc)))

        if group_valid and run_attempts:
            attempts.extend(run_attempts)
            completed_runs += 1

    requested = runs_requested if runs_requested is not None else len(report_groups)
    analyses = analyze_attempts(attempts, minimum_runs=minimum_runs, runs_completed=completed_runs)
    status = "completed" if not errors else "partial" if attempts else "error"
    return AnalysisSession(
        session_id=session_id or uuid.uuid4().hex[:12],
        project_name=project_name or project_root.name,
        project_path=str(project_root.resolve()),
        started_at=started_at,
        completed_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        runs_requested=requested,
        runs_completed=completed_runs,
        python_version=platform.python_version(),
        pytest_version=None,
        platform=platform.platform(),
        status=status,
        source_revision=source_revision,
        execution_source=execution_source,
        test_analyses=analyses,
        run_errors=errors,
    )


def ingest_junit_reports(
    report_paths: list[Path],
    project_root: Path,
    project_name: str,
    minimum_runs: int = 2,
    source_revision: str | None = None,
    group_by_parent: bool = False,
) -> AnalysisSession:
    """Build one reliability session from JUnit files or sharded report folders.

    Each XML file is one independent suite run by default. With
    ``group_by_parent=True``, all files sharing the same immediate parent
    directory form one complete suite run.
    """
    if minimum_runs < 2:
        raise ValueError("minimum_runs must be at least 2")
    if not report_paths:
        raise ValueError("At least one JUnit XML report is required")

    if group_by_parent:
        grouped_paths: dict[Path, list[Path]] = defaultdict(list)
        for path in report_paths:
            grouped_paths[path.parent.resolve()].append(path)
        groups = [sorted(grouped_paths[parent]) for parent in sorted(grouped_paths)]
    else:
        groups = [[path] for path in report_paths]

    report_groups = [(run_index, group) for run_index, group in enumerate(groups, start=1)]
    return ingest_junit_run_groups(
        report_groups,
        project_root,
        project_name,
        minimum_runs=minimum_runs,
        source_revision=source_revision,
        runs_requested=len(report_groups),
    )
