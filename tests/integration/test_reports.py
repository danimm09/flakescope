from pathlib import Path

from runvariance.analysis.detector import analyze_attempts
from runvariance.core.enums import AttemptStatus
from runvariance.core.models import AnalysisSession, ExecutionAttempt, PhaseResult, utc_now
from runvariance.reporting.html_report import write_html_report
from runvariance.reporting.json_report import write_json_report


def test_reports_are_generated_and_html_escapes_test_names(tmp_path: Path) -> None:
    attempts = [
        ExecutionAttempt(
            "test_<script>alert(1)</script>", i, AttemptStatus.PASSED, 0.01,
            phases=[PhaseResult("call", "passed", 0.01)],
        ) for i in range(1, 6)
    ]
    analyses = analyze_attempts(attempts, runs_completed=6)
    session = AnalysisSession("session1", "demo", str(tmp_path), utc_now(), utc_now(), 6, "3.12", "8.0",
                              "platform", "completed", analyses, [], source_revision="deadbeef", runs_completed=6)
    html_path = write_html_report(session, tmp_path / "report.html")
    json_path = write_json_report(session, tmp_path / "report.json")
    html = html_path.read_text(encoding="utf-8")
    assert "&lt;script&gt;" in html
    assert "<script>alert(1)</script>" not in html
    assert "Timing profile" in html
    assert 'id="themeToggle"' in html
    assert 'id="sortOrder"' in html
    assert 'data-duration-cv=' in html
    assert "5 / 6" in html
    assert "deadbeef" in html
    assert json_path.exists()
    import json
    payload = json.loads(json_path.read_text(encoding="utf-8"))
    assert payload["schema_version"] == 2
    assert payload["execution_source"] == "pytest"
    assert payload["runs_completed"] == 6
