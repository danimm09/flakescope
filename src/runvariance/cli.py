from __future__ import annotations

import json
import os
import platform
import re
import sys
import tempfile
import time
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.table import Table
from rich.markup import escape

from runvariance import __version__
from runvariance.application.orchestrator import execute_analysis
from runvariance.application.junit_ingest import ingest_junit_reports
from runvariance.application.repeat import repeat_external_command
from runvariance.adapters.junit_xml import resolve_junit_paths
from runvariance.config import CONFIG_FILENAME, load_config, RunVarianceConfig, write_default_config
from runvariance.core.exceptions import ConfigurationError, ExecutionError, RunVarianceError
from runvariance.execution.interpreter import resolve_pytest_interpreter
from runvariance.project_discovery import detect_project_ecosystems
from runvariance.reporting.console_report import render_session
from runvariance.reporting.html_report import write_html_report
from runvariance.reporting.github_summary import write_github_summary
from runvariance.analysis.prioritization import prioritize_triage_rows
from runvariance.analysis.fingerprints import extract_fingerprints
from runvariance.analysis.regressions import compare_sessions
from runvariance.reporting.json_report import write_json_report
from runvariance.storage.database import Database

app = typer.Typer(name="flakescope", help="Local-first test reliability analysis.", no_args_is_help=True, rich_markup_mode="rich")
console = Console()


def _root() -> Path:
    return Path.cwd().resolve()


def _db_path(root: Path, config: RunVarianceConfig) -> Path:
    return (root / config.storage.database).resolve()


def _session_from_storage(root: Path, config: RunVarianceConfig, session_id: str | None) -> tuple[dict, list[dict]]:
    if not config.storage.enabled:
        raise typer.BadParameter("Storage is disabled in .runvariance.toml; this command requires storage.")
    path = _db_path(root, config)
    if not path.exists():
        raise typer.BadParameter("No FlakeScope history database found. Run `flakescope run` first.")
    with Database(path) as database:
        if session_id:
            full = database.get_session(session_id)
        else:
            latest = database.list_sessions(limit=1)
            full = database.get_session(latest[0]["session_id"]) if latest else None
        if not full:
            raise typer.BadParameter(f"Session not found: {session_id or '(latest)'}")
        selected_id = full["session_id"]
        return full, database.get_results(selected_id)


def _session_to_export(session_row: dict, rows: list[dict]) -> dict:
    from json import loads
    return {
        "session_id": session_row["session_id"], "project_name": session_row["project_name"],
        "started_at": session_row["started_at"], "completed_at": session_row["completed_at"],
        "runs_requested": session_row["runs_requested"],
        "runs_completed": session_row.get("runs_completed", 0), "python_version": session_row["python_version"],
        "pytest_version": session_row["pytest_version"], "platform": session_row["platform"],
        "status": session_row["status"],
        "random_order": bool(session_row.get("random_order", 0)), "seed": session_row.get("seed"),
        "source_revision": session_row.get("source_revision"),
        "execution_source": session_row.get("execution_source", "pytest"),
        "run_errors": loads(session_row["run_errors_json"]), "tests": rows,
    }


@app.command()
def init() -> None:
    """Create a starter .runvariance.toml in the current project."""
    try:
        path = write_default_config(_root(), _root().name)
    except ConfigurationError as exc:
        console.print(f"[yellow]{exc}[/yellow]")
        raise typer.Exit(1) from exc
    console.print(f"[green]Created[/green] {path.name}")
    console.print("Review the defaults, then run [bold]runvariance doctor[/bold].")


@app.command()
def doctor() -> None:
    """Check the environment and show how this project can be analyzed."""
    root = _root()
    load_config(root)  # Validate configuration before running environment checks.
    console.print("[bold cyan]FlakeScope environment check[/bold cyan]")
    checks = [
        ("Project directory", root.is_dir(), str(root)),
        ("Python version", sys.version_info >= (3, 11), platform.python_version()),
        ("Configuration", True, str(root / CONFIG_FILENAME) if (root / CONFIG_FILENAME).exists() else "using defaults"),
        ("Storage directory writable", _writable(root), "project directory"),
    ]
    table = Table()
    table.add_column("Check")
    table.add_column("Result")
    table.add_column("Details")
    for name, ok, detail in checks:
        table.add_row(name, "[green]PASS[/green]" if ok else "[red]FAIL[/red]", detail)
    console.print(table)

    try:
        pytest_interpreter = resolve_pytest_interpreter(root)
    except ExecutionError:
        pytest_interpreter = None
    if pytest_interpreter:
        console.print(f"[green]Native pytest runner:[/green] {pytest_interpreter}")
    else:
        console.print("[yellow]Native pytest runner:[/yellow] not found")
        console.print("[dim]Optional pytest runner: not installed · external-command repeat available.[/dim]")
        console.print("[dim]JUnit XML import remains available.[/dim]")
        console.print("[dim]Install pytest in the project environment, use `repeat` with a JUnit reporter, or import existing XML.[/dim]")

    detections = detect_project_ecosystems(root)
    if detections:
        ecosystem_table = Table(title="Detected project ecosystems")
        ecosystem_table.add_column("Ecosystem")
        ecosystem_table.add_column("Markers")
        ecosystem_table.add_column("Recommended path")
        for item in detections:
            ecosystem_table.add_row(
                escape(item.ecosystem),
                escape(", ".join(item.markers)),
                escape(item.native_runner or "External command + JUnit XML"),
            )
        console.print(ecosystem_table)
        for item in detections:
            console.print(f"[dim]{item.ecosystem}:[/dim] {item.import_hint}")
    else:
        console.print("[dim]No common ecosystem marker found. You can still import compatible JUnit XML reports.[/dim]")
    console.print("[dim]External commands can be repeated automatically when their runner writes compatible JUnit XML; existing XML can also be imported.[/dim]")
    if not all(item[1] for item in checks):
        raise typer.Exit(1)



def _render_and_store_session(
    session, root: Path, config, no_store: bool = False, github_summary: bool = False,
    report_dir: Path | None = None,
) -> None:
    render_session(session, console)
    generated = []
    output_dir = Path(report_dir) if report_dir is not None else Path(config.report.output_dir)
    if not output_dir.is_absolute():
        output_dir = root / output_dir
    if "html" in config.report.formats:
        generated.append(write_html_report(session, output_dir / f"report-{session.session_id}.html"))
    if "json" in config.report.formats:
        generated.append(write_json_report(session, output_dir / f"report-{session.session_id}.json"))
    for path in generated:
        console.print(f"[dim]Report:[/dim] {path}")
    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if github_summary and not summary_path:
        console.print("[yellow]--github-summary was requested, but GITHUB_STEP_SUMMARY is not set.[/yellow]")
    elif summary_path and (github_summary or os.environ.get("GITHUB_ACTIONS") == "true"):
        written = write_github_summary(session, Path(summary_path))
        console.print(f"[dim]GitHub Actions summary:[/dim] {written}")
    if config.storage.enabled and not no_store:
        with Database(_db_path(root, config)) as database:
            database.save_session(session)
        console.print(f"[dim]Session saved:[/dim] {session.session_id}")
    elif no_store:
        console.print("[dim]Session was not stored (--no-store).[/dim]")

def _writable(root: Path) -> bool:
    if not root.exists() or not root.is_dir():
        return False
    try:
        with tempfile.TemporaryFile(dir=root):
            return True
    except OSError:
        return False


@app.command()
def run(
    targets: list[str] = typer.Argument(None, help="Optional pytest targets, such as tests/test_auth.py."),
    runs: Optional[int] = typer.Option(None, "--runs", min=1, max=1000, help="Number of full test-suite repetitions."),
    timeout: Optional[int] = typer.Option(None, "--timeout", min=1, help="Maximum seconds for each repetition."),
    minimum_runs: Optional[int] = typer.Option(None, "--minimum-runs", min=2, help="Minimum valid observations required for a classification."),
    no_store: bool = typer.Option(False, "--no-store", help="Do not persist this session in SQLite."),
    fail_on_flaky: bool = typer.Option(False, "--fail-on-flaky", help="Exit with code 1 if any flaky tests are detected."),
    allow_partial: bool = typer.Option(False, "--allow-partial", help="Return success when some repetitions fail but usable results were captured."),
    random_order: Optional[bool] = typer.Option(None, "--random-order/--no-random-order", help="Shuffle test order on each repetition using a recorded deterministic seed."),
    seed: Optional[int] = typer.Option(None, "--seed", min=0, max=4294967295, help="Base seed for reproducible randomized ordering; implies --random-order."),
    github_summary: bool = typer.Option(False, "--github-summary", help="Write a Markdown summary to GITHUB_STEP_SUMMARY."),
    source_revision: Optional[str] = typer.Option(None, "--source-revision", help="Commit SHA or source revision for this test session."),
    python_executable: Optional[str] = typer.Option(None, "--python", help="Python executable to use for pytest; auto-detects project .venv/venv by default."),
    report_dir: Optional[Path] = typer.Option(None, "--report-dir", help="Override the configured HTML/JSON report output directory."),
) -> None:
    """Repeat pytest runs, analyze reliability, and generate local reports."""
    root = _root()
    try:
        config = load_config(root)
        effective_runs = runs or config.execution.runs
        effective_timeout = timeout or config.execution.timeout
        effective_minimum = minimum_runs or config.analysis.minimum_runs
        effective_random_order = config.execution.random_order if random_order is None else random_order
        effective_seed = seed if seed is not None else (config.execution.seed if effective_random_order else None)
        project_name = config.project.name or root.name
        console.print(f"[bold cyan]FlakeScope[/bold cyan] [dim]v{__version__}[/dim] — analyzing [bold]{escape(project_name)}[/bold]")
        def progress(index: int, total: int, state: str) -> None:
            color = "yellow" if state == "timeout" else "green"
            console.print(f"  [{color}]Run {index}/{total}: {state}[/{color}]")
        session = execute_analysis(
            root, config, targets or config.pytest.test_paths, effective_runs,
            effective_timeout, effective_minimum, project_name, progress,
            random_order=effective_random_order, seed=effective_seed,
            source_revision=source_revision, python_executable=python_executable,
        )
        _render_and_store_session(session, root, config, no_store, github_summary, report_dir)
        if session.status == "error" or (session.status == "partial" and not allow_partial):
            raise typer.Exit(3)
        if fail_on_flaky and any(test.status.value == "FLAKY" for test in session.test_analyses):
            raise typer.Exit(1)
    except RunVarianceError as exc:
        console.print(f"[bold red]FlakeScope error:[/bold red] {exc}")
        raise typer.Exit(4) from exc




@app.command(context_settings={"allow_extra_args": True, "ignore_unknown_options": True})
def repeat(
    ctx: typer.Context,
    runs: Optional[int] = typer.Option(None, "--runs", min=1, max=1000, help="Number of times to execute the external command."),
    timeout: Optional[int] = typer.Option(None, "--timeout", min=1, help="Maximum seconds for each command execution."),
    minimum_runs: Optional[int] = typer.Option(None, "--minimum-runs", min=2, help="Minimum valid observations required for a classification."),
    report_dir: Path = typer.Option(Path(".runvariance/junit-runs"), "--report-dir", help="Base directory for generated per-run JUnit reports."),
    no_store: bool = typer.Option(False, "--no-store", help="Do not persist this session in SQLite."),
    fail_on_flaky: bool = typer.Option(False, "--fail-on-flaky", help="Exit with code 1 if any flaky tests are detected."),
    allow_partial: bool = typer.Option(False, "--allow-partial", help="Return success when some repetitions fail but usable reports were captured."),
    github_summary: bool = typer.Option(False, "--github-summary", help="Write a Markdown summary to GITHUB_STEP_SUMMARY."),
    source_revision: Optional[str] = typer.Option(None, "--source-revision", help="Commit SHA or source revision for this test session."),
    accept_exit_code: list[int] = typer.Option([], "--accept-exit-code", help="Additional external exit code treated as a completed test run when JUnit reports exist. Repeat for additional codes; 0 and 1 are accepted by default."),
    report_output_dir: Optional[Path] = typer.Option(None, "--output-dir", help="Override the configured HTML/JSON report output directory."),
) -> None:
    """Repeat any test command and analyze its JUnit XML output.

    Pass the test command after `--`. The command runs without a shell.
    """
    command = list(ctx.args)
    if command and command[0] == "--":
        command = command[1:]
    if not command:
        console.print(
            "[bold red]No test command supplied.[/bold red] Example: "
            "runvariance repeat --runs 5 -- npx jest"
        )
        raise typer.Exit(2)

    root = _root()
    try:
        config = load_config(root)
        effective_runs = runs or config.execution.runs
        effective_timeout = timeout or config.execution.timeout
        effective_minimum = minimum_runs or config.analysis.minimum_runs
        project_name = config.project.name or root.name
        console.print(
            f"[bold cyan]FlakeScope[/bold cyan] [dim]v{__version__}[/dim] — "
            f"repeating external command for [bold]{escape(project_name)}[/bold]"
        )
        console.print(f"  [dim]Command:[/dim] {escape(' '.join(command))}")

        def progress(index: int, total: int, state: str) -> None:
            color = "green" if state == "completed" else "yellow" if state == "running" else "red"
            console.print(f"  [{color}]Run {index}/{total}: {escape(state)}[/{color}]")

        session = repeat_external_command(
            root, command, effective_runs, effective_timeout, effective_minimum,
            project_name, report_dir, source_revision=source_revision, progress=progress,
            accepted_exit_codes={0, 1, *accept_exit_code},
        )
        _render_and_store_session(session, root, config, no_store, github_summary, report_output_dir)
        if session.status == "error" or (session.status == "partial" and not allow_partial):
            raise typer.Exit(3)
        if fail_on_flaky and any(test.status.value == "FLAKY" for test in session.test_analyses):
            raise typer.Exit(1)
    except RunVarianceError as exc:
        console.print(f"[bold red]FlakeScope error:[/bold red] {exc}")
        raise typer.Exit(4) from exc


@app.command("ingest-junit")
def ingest_junit(
    reports: list[str] = typer.Argument(..., help="JUnit XML files, directories, or recursive globs. Each file represents one suite run."),
    minimum_runs: int = typer.Option(2, "--minimum-runs", min=2, max=1000, help="Minimum valid observations required for a classification."),
    project_name: Optional[str] = typer.Option(None, "--project-name", help="Name to show in reports; defaults to the current directory."),
    no_store: bool = typer.Option(False, "--no-store", help="Do not persist this session in SQLite."),
    fail_on_flaky: bool = typer.Option(False, "--fail-on-flaky", help="Exit with code 1 if any flaky tests are detected."),
    allow_partial: bool = typer.Option(False, "--allow-partial", help="Return success when some reports fail but usable complete runs were imported."),
    github_summary: bool = typer.Option(False, "--github-summary", help="Write a Markdown summary to GITHUB_STEP_SUMMARY."),
    source_revision: Optional[str] = typer.Option(None, "--source-revision", help="Commit SHA or source revision shared by the imported reports."),
    group_by_parent: bool = typer.Option(False, "--group-by-parent", help="Treat all XML files in each parent directory as one suite run (useful for Maven Surefire report folders)."),
    report_dir: Optional[Path] = typer.Option(None, "--report-dir", help="Override the configured HTML/JSON report output directory."),
) -> None:
    """Import JUnit XML from compatible test runners and analyze run history."""
    root = _root()
    try:
        config = load_config(root)
        paths = resolve_junit_paths(reports)
        if not paths:
            raise typer.BadParameter("No JUnit XML files matched the supplied paths.")
        name = project_name or config.project.name or root.name
        console.print(f"[bold cyan]FlakeScope[/bold cyan] [dim]v{__version__}[/dim] — importing [bold]{escape(name)}[/bold]")
        console.print(f"  [dim]JUnit reports:[/dim] {len(paths)}    [dim]Minimum observations:[/dim] {minimum_runs}")
        if group_by_parent:
            console.print("  [dim]Grouping:[/dim] one full run per parent directory")
        else:
            console.print("  [dim]Grouping:[/dim] one full run per XML file")
        revision = source_revision or os.environ.get("GITHUB_SHA") or os.environ.get("RUNVARIANCE_SOURCE_REVISION")
        session = ingest_junit_reports(
            paths, root, name, minimum_runs=minimum_runs, source_revision=revision,
            group_by_parent=group_by_parent,
        )
        _render_and_store_session(session, root, config, no_store, github_summary, report_dir)
        if session.status == "error" or (session.status == "partial" and not allow_partial):
            raise typer.Exit(3)
        if fail_on_flaky and any(test.status.value == "FLAKY" for test in session.test_analyses):
            raise typer.Exit(1)
    except RunVarianceError as exc:
        console.print(f"[bold red]FlakeScope error:[/bold red] {exc}")
        raise typer.Exit(4) from exc


# Friendly alias: `import` is easier to remember for non-Python projects.
app.command("import", help="Import compatible JUnit XML reports (alias for ingest-junit)")(ingest_junit)


@app.command()
def history(
    limit: int = typer.Option(20, "--limit", min=1, max=500),
    test: Optional[str] = typer.Option(None, "--test", help="Filter results by test node ID substring."),
) -> None:
    """List stored analysis sessions."""
    root = _root()
    config = load_config(root)
    if not config.storage.enabled:
        console.print("[yellow]Storage is disabled in configuration.[/yellow]")
        raise typer.Exit(1)
    path = _db_path(root, config)
    if not path.exists():
        console.print("No history found. Run `runvariance run` first.")
        return
    with Database(path) as database:
        sessions = database.list_sessions(limit=limit)
        if not sessions:
            console.print("No history found.")
            return
        table = Table(title="FlakeScope history")
        for column in ("Session", "Project", "Started", "Status", "Runs"):
            table.add_column(column)
        for row in sessions:
            if test:
                matching = [r for r in database.get_results(row["session_id"]) if test.lower() in r["nodeid"].lower()]
                if not matching:
                    continue
            table.add_row(escape(row["session_id"]), escape(row["project_name"]), escape(row["started_at"]), escape(row["status"]), str(row["runs_requested"]))
        console.print(table)


@app.command("history-prune")
def history_prune(
    keep_last: int = typer.Option(100, "--keep-last", min=0, max=100000, help="Retain this many newest sessions."),
    execute: bool = typer.Option(False, "--execute", help="Actually delete the selected sessions; otherwise preview only."),
    vacuum: bool = typer.Option(False, "--vacuum", help="Compact SQLite after deletion (requires --execute)."),
) -> None:
    """Preview or delete old local sessions while keeping recent history."""
    if vacuum and not execute:
        raise typer.BadParameter("--vacuum requires --execute")
    root = _root()
    config = load_config(root)
    if not config.storage.enabled:
        console.print("[yellow]Storage is disabled in configuration.[/yellow]")
        raise typer.Exit(1)
    path = _db_path(root, config)
    if not path.exists():
        console.print("No history database found; nothing to prune.")
        return
    try:
        with Database(path) as database:
            selected = database.sessions_to_prune(keep_last=keep_last)
            if not selected:
                console.print(f"History is within the retention limit ({keep_last} sessions).")
                return
            if not execute:
                console.print(f"Would delete {len(selected)} session(s); newest {keep_last} would be retained.")
                console.print("Preview only. Re-run with --execute to delete these sessions.")
                return
            deleted = database.delete_sessions(selected)
            if vacuum:
                database.vacuum()
        console.print(f"[green]Deleted {deleted} session(s).[/green]")
        if vacuum:
            console.print("[dim]SQLite history compacted.[/dim]")
    except RunVarianceError as exc:
        console.print(f"[bold red]{exc}[/bold red]")
        raise typer.Exit(1) from exc


@app.command("reports-prune")
def reports_prune(
    older_than_days: int = typer.Option(30, "--older-than-days", min=1, max=36500, help="Select generated reports older than this age."),
    execute: bool = typer.Option(False, "--execute", help="Actually delete selected generated reports; otherwise preview only."),
) -> None:
    """Preview or remove old FlakeScope-generated HTML/JSON reports only."""
    root = _root()
    config = load_config(root)
    output_dir = Path(config.report.output_dir)
    if not output_dir.is_absolute():
        output_dir = root / output_dir
    if not output_dir.is_dir():
        console.print("Report directory does not exist; nothing to prune.")
        return
    cutoff = time.time() - older_than_days * 86400
    generated_name = re.compile(r"report-[0-9a-f]{12}\.(?:html|json)$", re.IGNORECASE)
    selected = [
        path for path in output_dir.iterdir()
        if path.is_file() and generated_name.fullmatch(path.name) and path.stat().st_mtime < cutoff
    ]
    if not selected:
        console.print(f"No generated reports older than {older_than_days} days were found.")
        return
    if not execute:
        console.print(f"Would delete {len(selected)} generated report(s) older than {older_than_days} days:")
        for path in selected[:20]:
            console.print(f"  {escape(path.name)}")
        if len(selected) > 20:
            console.print(f"  … and {len(selected) - 20} more")
        console.print("Preview only. Re-run with --execute to delete these reports.")
        return
    deleted = 0
    for path in selected:
        try:
            path.unlink()
            deleted += 1
        except OSError as exc:
            console.print(f"[yellow]Could not delete {escape(path.name)}: {escape(str(exc))}[/yellow]")
    console.print(f"[green]Deleted {deleted} generated report(s).[/green]")


@app.command()
def analyze(session_id: Optional[str] = typer.Argument(None, help="Session ID; defaults to the latest.")) -> None:
    """Inspect the stored analysis summary for a session."""
    root = _root()
    config = load_config(root)
    try:
        session_row, rows = _session_from_storage(root, config, session_id)
    except typer.BadParameter as exc:
        console.print(f"[yellow]{exc}[/yellow]")
        raise typer.Exit(1) from exc
    export = _session_to_export(session_row, rows)
    console.print(f"[bold cyan]Session {escape(export['session_id'])}[/bold cyan] — {escape(export['project_name'])}")
    counts = {status: sum(1 for row in rows if row["status"] == status) for status in ("FLAKY", "STABLE_PASS", "STABLE_FAIL", "INCONCLUSIVE", "ERROR")}
    console.print("  ".join(f"{key}: {value}" for key, value in counts.items()))


@app.command()
def report(
    session_id: Optional[str] = typer.Argument(None, help="Session ID; defaults to the latest."),
    format: str = typer.Option("html", "--format", help="Report format: html or json."),
    output: Optional[Path] = typer.Option(None, "--output", help="Optional destination file."),
) -> None:
    """Export a stored session as HTML or JSON."""
    if format not in {"html", "json"}:
        raise typer.BadParameter("format must be 'html' or 'json'")
    root = _root()
    config = load_config(root)
    try:
        session_row, rows = _session_from_storage(root, config, session_id)
    except typer.BadParameter as exc:
        console.print(f"[yellow]{exc}[/yellow]")
        raise typer.Exit(1) from exc
    # Reconstruct a lightweight report session from persisted records.
    from runvariance.reporting.stored import stored_to_session
    session = stored_to_session(session_row, rows)
    destination = output or (root / config.report.output_dir / f"report-{session.session_id}.{format}")
    path = write_html_report(session, destination) if format == "html" else write_json_report(session, destination)
    console.print(f"[green]Report generated:[/green] {escape(str(path))}")


@app.command()
def compare(session_a: str = typer.Argument(...), session_b: str = typer.Argument(...)) -> None:
    """Compare test reliability across two stored sessions."""
    root = _root()
    config = load_config(root)
    try:
        metadata_a, results_a = _session_from_storage(root, config, session_a)
        metadata_b, results_b = _session_from_storage(root, config, session_b)
    except typer.BadParameter as exc:
        console.print(f"[yellow]{exc}[/yellow]")
        raise typer.Exit(1) from exc
    revision_a = metadata_a.get("source_revision")
    revision_b = metadata_b.get("source_revision")
    if revision_a and revision_b and revision_a != revision_b:
        console.print("[yellow]Warning: source revisions differ. Outcome and duration changes may reflect code changes, not only test instability.[/yellow]")
    elif not revision_a or not revision_b:
        console.print("[dim]Note: one or both sessions lack source revision metadata; commit comparability is unknown.[/dim]")
    map_a = {row["nodeid"]: row for row in results_a}
    map_b = {row["nodeid"]: row for row in results_b}
    table = Table(title=f"Compare {session_a} → {session_b}")
    table.add_column("Test", overflow="ellipsis", max_width=55, no_wrap=True)
    table.add_column("Before")
    table.add_column("After")
    table.add_column("Failure-rate Δ")
    table.add_column("Median-time Δ")
    table.add_column("Observed A → B")
    for nodeid in sorted(set(map_a) | set(map_b)):
        before, after = map_a.get(nodeid), map_b.get(nodeid)
        old = before["status"] if before else "NOT PRESENT"
        new = after["status"] if after else "NOT PRESENT"
        old_rate = before["failure_rate"] if before else None
        new_rate = after["failure_rate"] if after else None
        delta = "—" if old_rate is None or new_rate is None else f"{(new_rate-old_rate)*100:+.1f} pp"
        old_time = (before.get("median_duration") if before else None)
        new_time = (after.get("median_duration") if after else None)
        if old_time is None and before:
            old_time = before.get("average_duration")
        if new_time is None and after:
            new_time = after.get("average_duration")
        if old_time is None or new_time is None:
            time_delta = "—"
        else:
            absolute = new_time - old_time
            percent = (absolute / old_time * 100) if old_time > 0 else None
            time_delta = f"{absolute:+.3f}s" + (f" ({percent:+.1f}%)" if percent is not None else "")
        observed_a = before.get("observed_runs", 0) if before else 0
        observed_b = after.get("observed_runs", 0) if after else 0
        table.add_row(escape(nodeid), escape(old), escape(new), escape(delta), escape(time_delta), f"{observed_a} → {observed_b}")
    console.print(table)


@app.command()
def triage(
    session_id: Optional[str] = typer.Argument(None, help="Session ID; defaults to the latest."),
    limit: int = typer.Option(20, "--limit", min=1, max=200, help="Maximum number of tests to show."),
    min_duration_cv: float = typer.Option(0.5, "--min-duration-cv", min=0.0, help="Include tests at or above this runtime coefficient of variation."),
) -> None:
    """Prioritize outcome instability, collection gaps, and runtime variability."""
    root = _root()
    config = load_config(root)
    try:
        _, rows = _session_from_storage(root, config, session_id)
    except typer.BadParameter as exc:
        console.print(f"[yellow]{exc}[/yellow]")
        raise typer.Exit(1) from exc
    candidates = prioritize_triage_rows(rows, min_duration_cv=min_duration_cv)
    table = Table(title="FlakeScope triage · observed evidence")
    table.add_column("Test", overflow="ellipsis", max_width=62, no_wrap=True)
    table.add_column("Status", no_wrap=True)
    table.add_column("Fail%", justify="right", no_wrap=True)
    table.add_column("Seen", justify="right", no_wrap=True)
    table.add_column("Miss", justify="right", no_wrap=True)
    table.add_column("CV", justify="right", no_wrap=True)
    for row in candidates[:limit]:
        rate = "—" if row["failure_rate"] is None else f"{row['failure_rate'] * 100:.1f}%"
        cv = "—" if row.get("duration_cv") is None else f"{row['duration_cv']:.2f}"
        table.add_row(escape(row["nodeid"]), escape(row["status"]), rate,
                      str(row["observed_runs"]), str(row["not_observed"]), cv)
    if not candidates:
        console.print("No tests meet the current triage criteria. Lower --min-duration-cv to include more runtime variation.")
        return
    console.print(table)
    console.print("[dim]Ordering uses observed status, collection gaps, runtime CV, and failure rate; it is not a predictive risk score.[/dim]")


@app.command()
def config_show() -> None:
    """Display effective configuration."""
    config = load_config(_root())
    console.print_json(json.dumps(config.model_dump(), indent=2))
    console.print(f"[dim]Source: {_root() / CONFIG_FILENAME} (defaults used when absent)[/dim]")


@app.command()
def version() -> None:
    """Show FlakeScope version."""
    console.print(f"FlakeScope {__version__}")


def _session_from_storage_for_fingerprints(root: Path, config: RunVarianceConfig, session_id: str | None):
    """Reconstruct an AnalysisSession from storage for fingerprint/regression commands."""
    if not config.storage.enabled:
        raise typer.BadParameter("Storage is disabled in .runvariance.toml; this command requires storage.")
    path = _db_path(root, config)
    if not path.exists():
        raise typer.BadParameter("No FlakeScope history database found. Run `flakescope run` first.")
    with Database(path) as database:
        if session_id:
            full = database.get_session(session_id)
        else:
            latest = database.list_sessions(limit=1)
            full = database.get_session(latest[0]["session_id"]) if latest else None
        if not full:
            raise typer.BadParameter(f"Session not found: {session_id or '(latest)'}")
        selected_id = full["session_id"]
        rows = database.get_results(selected_id)
    from runvariance.reporting.stored import stored_to_session
    return stored_to_session(full, rows)


@app.command()
def fingerprints(
    session_id: Optional[str] = typer.Argument(None, help="Session ID; defaults to the latest."),
    limit: int = typer.Option(25, "--limit", min=1, max=500, help="Maximum number of fingerprints to show."),
) -> None:
    """Show reliability fingerprints: clusters of tests sharing failure patterns."""
    root = _root()
    config = load_config(root)
    try:
        session = _session_from_storage_for_fingerprints(root, config, session_id)
    except typer.BadParameter as exc:
        console.print(f"[yellow]{exc}[/yellow]")
        raise typer.Exit(1) from exc

    fingerprints = extract_fingerprints(
        session.test_analyses,
        session_platform=session.platform,
        session_python_version=session.python_version,
        session_source_revision=session.source_revision,
        session_started_at=session.started_at,
    )
    if not fingerprints:
        console.print(f"[bold cyan]Session {escape(session.session_id)}[/bold cyan] — no failure fingerprints detected.")
        return

    table = Table(title=f"Reliability fingerprints · session {session.session_id}")
    table.add_column("ID", no_wrap=True)
    table.add_column("Tests", justify="right", no_wrap=True)
    table.add_column("Attempts", justify="right", no_wrap=True)
    table.add_column("Category", no_wrap=True)
    table.add_column("Phase", no_wrap=True)
    table.add_column("Signature", overflow="ellipsis", max_width=60)
    for fp in fingerprints[:limit]:
        table.add_row(
            escape(fp.fingerprint_id),
            str(fp.test_count),
            str(fp.attempt_count),
            escape(fp.category or "—"),
            escape(fp.phase or "—"),
            escape(fp.signature or "—"),
        )
    console.print(table)
    console.print("[dim]Fingerprints group tests that share the same error type, failure category, phase, and normalized error signature.[/dim]")

@app.command()
def regressions(
    session_a: str = typer.Argument(..., help="Before session ID."),
    session_b: str = typer.Argument(..., help="After session ID."),
    duration_ratio: float = typer.Option(1.50, "--duration-ratio", min=1.0, help="Median-duration regression ratio."),
    p95_ratio: float = typer.Option(1.50, "--p95-ratio", min=1.0, help="p95-duration regression ratio."),
    cv_delta: float = typer.Option(0.20, "--cv-delta", min=0.0, help="Absolute increase in duration coefficient of variation."),
    cv_ratio: float = typer.Option(2.00, "--cv-ratio", min=1.0, help="Relative increase in duration coefficient of variation."),
    min_observations: int = typer.Option(3, "--min-observations", min=2, help="Minimum valid observations on each side."),
    output_json: Optional[Path] = typer.Option(None, "--output-json", help="Write the machine-readable comparison report."),
) -> None:
    """Compare two sessions and surface configurable runtime regressions."""
    root = _root()
    config = load_config(root)
    try:
        before = _session_from_storage_for_fingerprints(root, config, session_a)
        after = _session_from_storage_for_fingerprints(root, config, session_b)
    except typer.BadParameter as exc:
        console.print(f"[yellow]{exc}[/yellow]")
        raise typer.Exit(1) from exc

    report = compare_sessions(
        before, after, duration_ratio=duration_ratio, p95_ratio=p95_ratio,
        cv_delta=cv_delta, cv_ratio=cv_ratio, min_observations=min_observations,
    )
    if output_json is not None:
        output_json.parent.mkdir(parents=True, exist_ok=True)
        output_json.write_text(json.dumps(report.to_dict(), indent=2) + "\n", encoding="utf-8")
        console.print(f"[green]Regression report written:[/green] {escape(str(output_json))}")
    console.print(
        f"[bold cyan]Regression comparison[/bold cyan] {escape(session_a)} → {escape(session_b)}"
    )
    console.print(
        f"  before revision={escape(str(report.before_revision))} platform={escape(str(report.before_platform))} python={escape(str(report.before_python_version))}"
    )
    console.print(
        f"  after  revision={escape(str(report.after_revision))} platform={escape(str(report.after_platform))} python={escape(str(report.after_python_version))}"
    )
    env_note = "equivalent" if report.equivalent_environment else "DIFFERENT"
    console.print(f"  environment: [bold]{env_note}[/bold]  ·  regressed={report.summary['regressed']}  improved={report.summary['improved']}")
    if not report.equivalent_environment:
        dimensions = ", ".join(report.environment_differences)
        console.print(f"[yellow]Warning: environment differs ({escape(dimensions)}); timing changes may reflect the runner or test adapter, not only the software.[/yellow]")

    if not report.tests_regressed and not report.tests_improved:
        console.print("No runtime regressions or improvements detected between the two sessions.")
        return

    if report.tests_regressed:
        table = Table(title="Runtime regressions (sorted by severity)")
        table.add_column("Severity", no_wrap=True)
        table.add_column("Test", overflow="ellipsis", max_width=55)
        table.add_column("Metric", no_wrap=True)
        table.add_column("Before", justify="right", no_wrap=True)
        table.add_column("After", justify="right", no_wrap=True)
        table.add_column("Δ %", justify="right", no_wrap=True)
        for signal in report.tests_regressed:
            delta = signal.relative_delta_percent
            delta_str = f"{delta:+.1f}%" if delta is not None else "—"
            table.add_row(
                f"[bold]{signal.severity}[/bold]",
                escape(signal.nodeid),
                escape(signal.metric),
                f"{signal.before:.4f}s" if signal.before is not None else "—",
                f"{signal.after:.4f}s" if signal.after is not None else "—",
                escape(delta_str),
            )
        console.print(table)

    if report.tests_improved:
        table = Table(title="Runtime improvements")
        table.add_column("Test", overflow="ellipsis", max_width=55)
        table.add_column("Metric", no_wrap=True)
        table.add_column("Before", justify="right", no_wrap=True)
        table.add_column("After", justify="right", no_wrap=True)
        table.add_column("Δ %", justify="right", no_wrap=True)
        for signal in report.tests_improved:
            delta = signal.relative_delta_percent
            delta_str = f"{delta:+.1f}%" if delta is not None else "—"
            table.add_row(
                escape(signal.nodeid),
                escape(signal.metric),
                f"{signal.before:.4f}s" if signal.before is not None else "—",
                f"{signal.after:.4f}s" if signal.after is not None else "—",
                escape(delta_str),
            )
        console.print(table)


