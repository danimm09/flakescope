from pathlib import Path

from typer.testing import CliRunner

from runvariance.cli import app
from runvariance.storage.database import Database


def test_cli_full_workflow(tmp_path: Path, monkeypatch) -> None:
    project = tmp_path / "demo-project"
    tests = project / "tests"
    tests.mkdir(parents=True)
    (tests / "test_demo.py").write_text(
        "import os\n"
        "def test_alternates():\n"
        "    assert int(os.environ.get('RUNVARIANCE_RUN_INDEX', '1')) % 2 == 0\n"
        "def test_stable():\n"
        "    assert 2 + 2 == 4\n",
        encoding="utf-8",
    )
    monkeypatch.chdir(project)
    runner = CliRunner()

    assert runner.invoke(app, ["init"]).exit_code == 0
    assert runner.invoke(app, ["doctor"]).exit_code == 0
    assert runner.invoke(app, ["config-show"]).exit_code == 0

    summary_path = project / "github-summary.md"
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary_path))
    first = runner.invoke(app, ["run", "--runs", "2", "--minimum-runs", "2", "--random-order", "--seed", "41", "--source-revision", "feedface", "tests"])
    assert first.exit_code == 0, first.output
    assert summary_path.exists()
    assert "RunVariance" in summary_path.read_text(encoding="utf-8")
    second = runner.invoke(app, ["run", "--runs", "2", "--minimum-runs", "2", "tests"])
    assert second.exit_code == 0, second.output

    with Database(project / ".runvariance/history.db") as database:
        sessions = database.list_sessions(limit=2)
    assert len(sessions) == 2
    with Database(project / ".runvariance/history.db") as database:
        first_stored = database.get_session(sessions[1]["session_id"])
    assert first_stored is not None
    assert first_stored["random_order"] == 1
    assert first_stored["seed"] == 41
    assert first_stored["runs_completed"] == 2
    assert first_stored["source_revision"] == "feedface"
    first_id, second_id = sessions[1]["session_id"], sessions[0]["session_id"]

    assert runner.invoke(app, ["history"]).exit_code == 0
    triage = runner.invoke(app, ["triage", first_id])
    assert triage.exit_code == 0, triage.output
    assert "FLAKY" in triage.output
    assert "Fail%" in triage.output
    assert runner.invoke(app, ["analyze", second_id]).exit_code == 0
    assert runner.invoke(app, ["report", second_id, "--format", "html"]).exit_code == 0
    assert runner.invoke(app, ["report", second_id, "--format", "json"]).exit_code == 0
    assert runner.invoke(app, ["compare", first_id, second_id]).exit_code == 0
    assert list((project / "runvariance-reports").glob("*.html"))
    assert list((project / "runvariance-reports").glob("*.json"))
