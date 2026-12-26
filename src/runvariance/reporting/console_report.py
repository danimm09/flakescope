from rich import box
from rich.console import Console
from rich.table import Table
from rich.markup import escape

from runvariance.analysis.patterns import summarize_failure_patterns
from runvariance.core.models import AnalysisSession


def render_session(session: AnalysisSession, console: Console | None = None) -> None:
    output = console or Console()
    output.print("\n[bold cyan]RUNVARIANCE[/bold cyan] [dim]TEST OUTCOME · PHASE TIMING · RUNTIME VARIANCE[/dim]")
    output.print(f"[dim]Project:[/dim] {escape(session.project_name)}    [dim]Session:[/dim] {escape(session.session_id)}")
    random_info = f"    [dim]Input:[/dim] {session.execution_source}    [dim]Random order:[/dim] {'yes' if session.random_order else 'no'}"
    if session.seed is not None:
        random_info += f"    [dim]Base seed:[/dim] {session.seed}"
    completed = session.runs_completed if session.runs_completed is not None else "unknown"
    output.print(f"[dim]Runs:[/dim] {completed}/{session.runs_requested} completed    [dim]Status:[/dim] {session.status}{random_info}\n")
    table = Table(title="Analysis results", box=box.SIMPLE_HEAVY)
    table.add_column("Test", overflow="ellipsis", max_width=55, no_wrap=True)
    table.add_column("Status", justify="center")
    table.add_column("Pass", justify="right")
    table.add_column("Fail", justify="right")
    table.add_column("Failure rate", justify="right")
    table.add_column("Evidence", justify="center")
    colors = {"STABLE_PASS": "green", "STABLE_FAIL": "red", "FLAKY": "yellow", "INCONCLUSIVE": "cyan", "ERROR": "red"}
    for result in session.test_analyses:
        rate = "—" if result.failure_rate is None else f"{result.failure_rate:.1%}"
        table.add_row(escape(result.nodeid), f"[{colors[result.status.value]}]{result.status.value}[/{colors[result.status.value]}]",
                      str(result.passed), str(result.failed), rate, result.evidence_level.value)
    output.print(table)
    counts = session.summary()
    collection_gaps = sum(1 for test in session.test_analyses if test.not_observed > 0)
    output.print("  ".join(f"{key}: {value}" for key, value in counts.items()))
    output.print(f"Tests not observed in every completed suite run: {collection_gaps}")
    patterns = summarize_failure_patterns([attempt for result in session.test_analyses for attempt in result.attempt_results])
    if patterns:
        output.print("\n[bold]Observed failure patterns[/bold]")
        for pattern in patterns:
            output.print(f"  {pattern['category']}: {pattern['count']} — {pattern['explanation']}")
    if session.run_errors:
        output.print(f"\n[bold red]Execution warnings/errors: {len(session.run_errors)}[/bold red]")
        for error in session.run_errors:
            output.print(f"  Run {error.run_index}: {error.kind} — {escape(error.message[:240])}")
