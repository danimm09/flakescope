from __future__ import annotations

from pathlib import Path

from runvariance.core.models import AnalysisSession


def _cell(value: object) -> str:
    """Keep user-controlled test names and messages safe inside Markdown tables."""
    return str(value).replace("|", "\\|").replace("\r", " ").replace("\n", " ").replace("<", "&lt;").replace(">", "&gt;")


def render_github_summary(session: AnalysisSession, limit: int = 20) -> str:
    counts = session.summary()
    valid_total = sum(test.passed + test.failed for test in session.test_analyses)
    failures = sum(test.failed for test in session.test_analyses)
    collection_gaps = sum(1 for test in session.test_analyses if test.not_observed > 0)
    failure_rate = (failures / valid_total * 100) if valid_total else None
    lines = [
        "## RunVariance · Test reliability summary",
        "",
        f"**Project:** {_cell(session.project_name)}  ",
        f"**Session:** `{_cell(session.session_id)}` · **Status:** `{_cell(session.status)}`  ",
        f"**Runs completed:** {session.runs_completed if session.runs_completed is not None else 'unknown'}/{session.runs_requested} requested · **Randomized order:** {'yes' if session.random_order else 'no'}",
        f"**Source revision:** `{_cell(session.source_revision or 'not recorded')}` · **Input:** `{_cell(session.execution_source)}`",
        "",
        "| Metric | Count |",
        "|---|---:|",
        f"| Tests analyzed | {len(session.test_analyses)} |",
        f"| Flaky | {counts.get('FLAKY', 0)} |",
        f"| Stable failing | {counts.get('STABLE_FAIL', 0)} |",
        f"| Stable passing | {counts.get('STABLE_PASS', 0)} |",
        f"| Inconclusive | {counts.get('INCONCLUSIVE', 0)} |",
        f"| Execution errors | {counts.get('ERROR', 0)} |",
        f"| Tests not observed in every completed suite run | {collection_gaps} |",
        f"| Observed failure rate | {'—' if failure_rate is None else f'{failure_rate:.1f}%'} |",
        "",
    ]
    prioritized = sorted(
        (test for test in session.test_analyses if test.status.value in {"FLAKY", "STABLE_FAIL"}),
        key=lambda test: (
            test.status.value != "FLAKY",
            -(test.failure_rate if test.failure_rate is not None else -1),
            -test.failed,
            test.nodeid,
        ),
    )[:limit]
    if prioritized:
        lines.extend([
            "### Tests to investigate",
            "",
            "| Test | Status | Pass | Fail | Failure rate | Evidence |",
            "|---|---|---:|---:|---:|---|",
        ])
        for test in prioritized:
            rate = "—" if test.failure_rate is None else f"{test.failure_rate * 100:.1f}%"
            lines.append(
                f"| `{_cell(test.nodeid)}` | `{test.status.value}` | {test.passed} | "
                f"{test.failed} | {rate} | {test.evidence_level.value} |"
            )
        lines.append("")
    if session.run_errors:
        lines.extend(["### Execution warnings", ""])
        for error in session.run_errors[:10]:
            lines.append(f"- Run {error.run_index}: **{_cell(error.kind)}** — {_cell(error.message[:300])}")
        lines.append("")
    lines.extend([
        "<sub>Generated locally by RunVariance. A FLAKY label records observed PASS/FAIL inconsistency; it does not prove root cause.</sub>",
        "",
    ])
    return "\n".join(lines)


def write_github_summary(session: AnalysisSession, destination: Path) -> Path:
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("a", encoding="utf-8", newline="\n") as stream:
        stream.write(render_github_summary(session))
    return destination
