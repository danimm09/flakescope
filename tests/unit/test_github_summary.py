from pathlib import Path

from runvariance.analysis.detector import analyze_attempts
from runvariance.core.enums import AttemptStatus
from runvariance.core.models import AnalysisSession, ExecutionAttempt, utc_now
from runvariance.reporting.github_summary import render_github_summary, write_github_summary


def test_github_summary_prioritizes_observed_flaky_tests_and_escapes_cells(tmp_path: Path) -> None:
    attempts = [
        ExecutionAttempt("tests/test_<login>|critical.py::test_auth", 1, AttemptStatus.PASSED, 0.1),
        ExecutionAttempt("tests/test_<login>|critical.py::test_auth", 2, AttemptStatus.FAILED, 0.2),
        ExecutionAttempt("tests/test_<login>|critical.py::test_auth", 3, AttemptStatus.PASSED, 0.1),
    ]
    session = AnalysisSession(
        "abc123", "demo <project>", str(tmp_path), utc_now(), utc_now(), 3,
        "3.13", "9.0", "platform", "completed", analyze_attempts(attempts, minimum_runs=2), [],
    )
    markdown = render_github_summary(session)
    assert "`FLAKY`" in markdown
    assert "&lt;project&gt;" in markdown
    assert "\\|critical.py" in markdown

    destination = write_github_summary(session, tmp_path / "step-summary.md")
    assert destination.read_text(encoding="utf-8") == markdown
