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
    assert "RunVariance" in result.output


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
