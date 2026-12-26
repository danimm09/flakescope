"""Repeat arbitrary test commands and analyze their JUnit XML output."""

from __future__ import annotations

import os
import subprocess
import uuid
from pathlib import Path
from typing import Callable

from runvariance.application.junit_ingest import ingest_junit_run_groups
from runvariance.core.models import AnalysisSession, RunError
from runvariance.execution.process import run_process_with_timeout

ProgressCallback = Callable[[int, int, str], None]


def _render_argument(argument: str, *, run_index: int, run_dir: Path, junit_file: Path) -> str:
    """Replace only documented placeholders; leave other braces untouched."""
    return (
        argument.replace("{run}", str(run_index))
        .replace("{run_dir}", str(run_dir))
        .replace("{junit_file}", str(junit_file))
    )


def repeat_external_command(
    project_root: Path,
    command: list[str],
    runs: int,
    timeout: int,
    minimum_runs: int,
    project_name: str,
    report_dir: Path,
    source_revision: str | None = None,
    progress: ProgressCallback | None = None,
    accepted_exit_codes: set[int] | None = None,
) -> AnalysisSession:
    """Run an external test command and import one JUnit report group per run.

    The command executes without a shell. It can consume the environment
    variables RUNVARIANCE_RUN_INDEX, RUNVARIANCE_REPORT_DIR,
    RUNVARIANCE_JUNIT_FILE, JEST_JUNIT_OUTPUT_DIR and
    JEST_JUNIT_OUTPUT_NAME. Arguments may use {run}, {run_dir}, and
    {junit_file} placeholders.
    """
    root = project_root.resolve()
    if not root.is_dir():
        raise ValueError(f"Project directory does not exist: {root}")
    if not command:
        raise ValueError("A test command is required after `--`.")
    if runs < 1:
        raise ValueError("runs must be at least 1")
    if timeout < 1:
        raise ValueError("timeout must be at least 1 second")
    if minimum_runs < 2:
        raise ValueError("minimum_runs must be at least 2")

    session_folder = uuid.uuid4().hex[:12]
    accepted_codes = accepted_exit_codes if accepted_exit_codes is not None else {0, 1}
    base_dir = report_dir if report_dir.is_absolute() else root / report_dir
    session_dir = base_dir.resolve() / f"session-{session_folder}"
    session_dir.mkdir(parents=True, exist_ok=False)

    report_groups: list[tuple[int, list[Path]]] = []
    run_errors: list[RunError] = []
    for run_index in range(1, runs + 1):
        run_dir = session_dir / f"run-{run_index:03d}"
        run_dir.mkdir(parents=True, exist_ok=False)
        junit_file = run_dir / "results.xml"
        environment = os.environ.copy()
        # Do not let RunVariance's own coverage instrumentation leak into the
        # user's test command. Child coverage changes timings and can write to
        # the same data file as the parent test process.
        for key in list(environment):
            if key.startswith("COV_CORE_") or key in {"COVERAGE_PROCESS_START", "COVERAGE_FILE"}:
                environment.pop(key, None)
        environment.update(
            {
                "RUNVARIANCE_RUN_INDEX": str(run_index),
                "RUNVARIANCE_REPORT_DIR": str(run_dir),
                "RUNVARIANCE_JUNIT_FILE": str(junit_file),
                "JEST_JUNIT_OUTPUT_DIR": str(run_dir),
                "JEST_JUNIT_OUTPUT_NAME": "results.xml",
            }
        )
        rendered_command = [
            _render_argument(arg, run_index=run_index, run_dir=run_dir, junit_file=junit_file)
            for arg in command
        ]
        if progress:
            progress(run_index, runs, "running")
        try:
            completed = run_process_with_timeout(
                rendered_command,
                cwd=root,
                env=environment,
                stdin=subprocess.DEVNULL,
                timeout=timeout,
            )
        except OSError as exc:
            run_errors.append(RunError(run_index, "COMMAND_START", f"Could not start test command: {exc}"))
            if progress:
                progress(run_index, runs, "error")
            continue
        if completed.timed_out:
            run_errors.append(RunError(run_index, "TIMEOUT", f"Test command exceeded {timeout}s."))
            if progress:
                progress(run_index, runs, "timeout")
            continue

        reports = sorted(path.resolve() for path in run_dir.rglob("*.xml") if path.is_file())
        if completed.returncode not in accepted_codes:
            run_errors.append(
                RunError(
                    run_index,
                    "COMMAND_EXIT",
                    f"Test command exited with code {completed.returncode}; this run was not imported.",
                    completed.returncode,
                )
            )
            if progress:
                progress(run_index, runs, "error")
            continue
        if not reports:
            run_errors.append(
                RunError(
                    run_index,
                    "NO_JUNIT_REPORT",
                    "The test command completed but did not produce any XML report in "
                    f"{run_dir}. Configure the runner to use RUNVARIANCE_JUNIT_FILE or {run_dir}.",
                    completed.returncode,
                )
            )
            if progress:
                progress(run_index, runs, "no-report")
            continue

        report_groups.append((run_index, reports))
        if progress:
            progress(run_index, runs, "completed")

    revision = source_revision or os.environ.get("GITHUB_SHA") or os.environ.get("RUNVARIANCE_SOURCE_REVISION")
    session = ingest_junit_run_groups(
        report_groups,
        root,
        project_name,
        minimum_runs=minimum_runs,
        source_revision=revision,
        run_errors=run_errors,
        runs_requested=runs,
        execution_source="external-command",
        session_id=session_folder,
    )
    return session
