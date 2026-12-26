from pathlib import Path
from typer.testing import CliRunner

from runvariance.cli import app


def test_init_cli_creates_config(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.chdir(tmp_path)
    result = CliRunner().invoke(app, ["init"])
    assert result.exit_code == 0, result.output
    assert (tmp_path / ".runvariance.toml").exists()


def test_version_cli() -> None:
    result = CliRunner().invoke(app, ["version"])
    assert result.exit_code == 0
    assert "FlakeScope" in result.output


def test_doctor_allows_junit_only_environment(tmp_path, monkeypatch) -> None:
    monkeypatch.chdir(tmp_path)
    from runvariance.core.exceptions import ExecutionError

    def no_pytest(*args, **kwargs):
        raise ExecutionError("pytest unavailable")

    monkeypatch.setattr("runvariance.cli.resolve_pytest_interpreter", no_pytest)
    result = CliRunner().invoke(app, ["doctor"])
    assert result.exit_code == 0, result.output
    assert "JUnit XML import remains available" in result.output


def test_run_partial_session_fails_closed_unless_allowed(tmp_path, monkeypatch) -> None:
    from runvariance.core.models import AnalysisSession, RunError

    monkeypatch.chdir(tmp_path)
    partial_session = AnalysisSession(
        session_id="partial123",
        project_name="partial-project",
        project_path=str(tmp_path),
        started_at="2026-12-15T00:00:00+00:00",
        completed_at="2026-12-15T00:00:01+00:00",
        runs_requested=2,
        runs_completed=1,
        python_version="3.13.5",
        pytest_version="9.0.2",
        platform="test-platform",
        status="partial",
        run_errors=[RunError(run_index=2, kind="TIMEOUT", message="run timed out")],
    )
    monkeypatch.setattr("runvariance.cli.execute_analysis", lambda *args, **kwargs: partial_session)

    strict = CliRunner().invoke(app, ["run", "--no-store"])
    accepted = CliRunner().invoke(app, ["run", "--no-store", "--allow-partial"])

    assert strict.exit_code == 3
    assert accepted.exit_code == 0
    assert "partial" in strict.output.lower()


def test_doctor_detects_node_and_go_projects(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.chdir(tmp_path)
    (tmp_path / "package.json").write_text('{"name":"web-app"}', encoding="utf-8")
    (tmp_path / "go.mod").write_text("module example.com/app\n", encoding="utf-8")
    from runvariance.core.exceptions import ExecutionError

    def no_pytest(*args, **kwargs):
        raise ExecutionError("pytest unavailable")

    monkeypatch.setattr("runvariance.cli.resolve_pytest_interpreter", no_pytest)

    result = CliRunner().invoke(app, ["doctor"])

    assert result.exit_code == 0, result.output
    assert "JavaScript / TypeScript" in result.output
    assert "Go" in result.output
    assert "JUnit XML import" in result.output


def test_import_alias_accepts_junit_file(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.chdir(tmp_path)
    report = tmp_path / "one-run.xml"
    report.write_text(
        '<testsuites><testsuite><testcase classname="sample" name="test_one" time="0.01"/></testsuite></testsuites>',
        encoding="utf-8",
    )

    result = CliRunner().invoke(app, ["import", str(report), "--no-store"])

    assert result.exit_code == 0, result.output
    assert "test_one" in result.output


def test_history_prune_previews_then_deletes_and_vacuums(tmp_path: Path, monkeypatch) -> None:
    from runvariance.core.models import AnalysisSession
    from runvariance.storage.database import Database

    monkeypatch.chdir(tmp_path)
    config_dir = tmp_path / ".runvariance"
    config_dir.mkdir()
    db_path = config_dir / "history.db"
    with Database(db_path) as database:
        for index in range(3):
            database.save_session(
                AnalysisSession(
                    session_id=f"session{index:04d}",
                    project_name="demo",
                    project_path=str(tmp_path),
                    started_at=f"2026-01-0{index + 1}T00:00:00+00:00",
                    completed_at=None,
                    runs_requested=3,
                    python_version="3.13",
                    pytest_version="9.0",
                    platform="Linux",
                    status="completed",
                )
            )

    preview = CliRunner().invoke(app, ["history-prune", "--keep-last", "1"])
    assert preview.exit_code == 0, preview.output
    assert "Would delete 2" in preview.output
    with Database(db_path) as database:
        assert len(database.list_sessions(limit=10)) == 3

    result = CliRunner().invoke(app, ["history-prune", "--keep-last", "1", "--execute", "--vacuum"])
    assert result.exit_code == 0, result.output
    with Database(db_path) as database:
        assert len(database.list_sessions(limit=10)) == 1


def test_reports_prune_only_targets_generated_reports_and_previews(tmp_path: Path, monkeypatch) -> None:
    import os
    import time

    monkeypatch.chdir(tmp_path)
    reports = tmp_path / "runvariance-reports"
    reports.mkdir()
    generated = reports / "report-012345abcdef.html"
    unrelated = reports / "important.json"
    nested = reports / "archive"
    nested.mkdir()
    nested_report = nested / "report-012345abcdef.html"
    generated.write_text("generated", encoding="utf-8")
    unrelated.write_text("keep", encoding="utf-8")
    nested_report.write_text("nested", encoding="utf-8")
    old_time = time.time() - 90 * 86400
    os.utime(generated, (old_time, old_time))
    os.utime(unrelated, (old_time, old_time))

    preview = CliRunner().invoke(app, ["reports-prune", "--older-than-days", "30"])
    assert preview.exit_code == 0, preview.output
    assert generated.exists()

    result = CliRunner().invoke(app, ["reports-prune", "--older-than-days", "30", "--execute"])
    assert result.exit_code == 0, result.output
    assert not generated.exists()
    assert unrelated.exists()
    assert nested_report.exists()



def test_import_command_respects_report_directory_override(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.chdir(tmp_path)
    report = tmp_path / "one-run.xml"
    report.write_text(
        '<testsuites><testsuite><testcase classname="suite" name="test_one" time="0.01"/></testsuite></testsuites>',
        encoding="utf-8",
    )

    result = CliRunner().invoke(
        app, ["import", str(report), "--no-store", "--report-dir", "custom-reports"]
    )

    assert result.exit_code == 0, result.output
    generated = list((tmp_path / "custom-reports").glob("report-*.json"))
    assert len(generated) == 1
    assert not (tmp_path / "runvariance-reports").exists()


def test_run_command_respects_report_directory_override(tmp_path: Path, monkeypatch) -> None:
    from runvariance.core.models import AnalysisSession

    monkeypatch.chdir(tmp_path)
    session = AnalysisSession(
        session_id="123456abcdef",
        project_name="demo",
        project_path=str(tmp_path),
        started_at="2026-12-26T00:00:00+00:00",
        completed_at="2026-12-26T00:00:01+00:00",
        runs_requested=2,
        runs_completed=2,
        python_version="3.13",
        pytest_version="9.0",
        platform="Linux",
        status="completed",
    )
    monkeypatch.setattr("runvariance.cli.execute_analysis", lambda *args, **kwargs: session)
    result = CliRunner().invoke(app, ["run", "--no-store", "--report-dir", "custom-native"])
    assert result.exit_code == 0, result.output
    assert (tmp_path / "custom-native" / "report-123456abcdef.json").is_file()
