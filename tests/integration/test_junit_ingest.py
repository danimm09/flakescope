from pathlib import Path

from typer.testing import CliRunner

from runvariance.cli import app
from runvariance.storage.database import Database


def _write_report(path: Path, result: str) -> None:
    failure = '<failure type="AssertionError" message="not equal">assert 1 == 2</failure>' if result == "failed" else ""
    path.write_text(
        '<testsuites><testsuite name="pytest">'
        f'<testcase classname="tests.test_auth" name="test_login" time="0.12">{failure}</testcase>'
        '</testsuite></testsuites>',
        encoding="utf-8",
    )


def test_ingest_junit_cli_persists_flaky_history_and_reports(tmp_path: Path, monkeypatch) -> None:
    reports = tmp_path / "junit"
    reports.mkdir()
    _write_report(reports / "run-1.xml", "passed")
    _write_report(reports / "run-2.xml", "failed")
    monkeypatch.chdir(tmp_path)

    result = CliRunner().invoke(app, [
        "ingest-junit", "junit", "--minimum-runs", "2", "--project-name", "sample-app",
        "--source-revision", "feedface123"
    ])

    assert result.exit_code == 0, result.output
    assert "FLAKY" in result.output
    assert "Session saved" in result.output
    assert list((tmp_path / "runvariance-reports").glob("*.html"))
    assert list((tmp_path / "runvariance-reports").glob("*.json"))
    with Database(tmp_path / ".runvariance/history.db") as database:
        sessions = database.list_sessions()
        rows = database.get_results(sessions[0]["session_id"])
        stored_session = database.get_session(sessions[0]["session_id"])
    assert len(sessions) == 1
    assert rows[0]["status"] == "FLAKY"
    assert rows[0]["attempts"] == 2
    assert rows[0]["phase_duration_stats"]["total"]["count"] == 2
    assert stored_session["execution_source"] == "junit-xml"
    assert stored_session["source_revision"] == "feedface123"
    assert stored_session["runs_completed"] == 2


def test_ingest_junit_can_fail_pipeline_on_flaky_results(tmp_path: Path, monkeypatch) -> None:
    reports = tmp_path / "junit"
    reports.mkdir()
    _write_report(reports / "a.xml", "passed")
    _write_report(reports / "b.xml", "failed")
    monkeypatch.chdir(tmp_path)

    result = CliRunner().invoke(app, ["ingest-junit", "junit", "--minimum-runs", "2", "--fail-on-flaky"])

    assert result.exit_code == 1


def test_group_by_parent_combines_sharded_reports_into_full_suite_runs(tmp_path: Path) -> None:
    from runvariance.application.junit_ingest import ingest_junit_reports
    from runvariance.adapters.junit_xml import resolve_junit_paths

    run_one = tmp_path / "run-001"
    run_two = tmp_path / "run-002"
    run_one.mkdir()
    run_two.mkdir()
    _write_report(run_one / "auth.xml", "passed")
    _write_report(run_two / "auth.xml", "failed")
    (run_one / "catalog.xml").write_text(
        '<testsuite><testcase classname="tests.catalog" name="test_list" time="0.2" /></testsuite>',
        encoding="utf-8",
    )
    (run_two / "catalog.xml").write_text(
        '<testsuite><testcase classname="tests.catalog" name="test_list" time="0.4"><failure message="intermittent">failed</failure></testcase></testsuite>',
        encoding="utf-8",
    )

    paths = resolve_junit_paths([str(tmp_path)])
    session = ingest_junit_reports(paths, tmp_path, "sample", minimum_runs=2, group_by_parent=True)

    assert session.runs_requested == 2
    assert session.runs_completed == 2
    assert session.execution_source == "junit-xml"
    assert all(item.status.value == "FLAKY" for item in session.test_analyses)
    assert all(item.observed_runs == 2 for item in session.test_analyses)


def test_grouped_run_with_invalid_shard_is_discarded_as_incomplete(tmp_path: Path) -> None:
    from runvariance.application.junit_ingest import ingest_junit_reports
    from runvariance.adapters.junit_xml import resolve_junit_paths

    run_one = tmp_path / "run-001"
    run_two = tmp_path / "run-002"
    run_one.mkdir()
    run_two.mkdir()
    _write_report(run_one / "auth.xml", "passed")
    (run_one / "catalog.xml").write_text("<testsuite><testcase", encoding="utf-8")
    _write_report(run_two / "auth.xml", "passed")
    (run_two / "catalog.xml").write_text(
        '<testsuite><testcase classname="tests.catalog" name="test_list" time="0.2" /></testsuite>',
        encoding="utf-8",
    )

    paths = resolve_junit_paths([str(tmp_path)])
    session = ingest_junit_reports(paths, tmp_path, "sample", minimum_runs=2, group_by_parent=True)

    assert session.status == "partial"
    assert session.runs_requested == 2
    assert session.runs_completed == 1
    # The valid auth shard from run-001 is discarded together with the bad shard.
    assert all(item.attempts == 1 for item in session.test_analyses)
    assert all(item.status.value == "INCONCLUSIVE" for item in session.test_analyses)


def test_partial_junit_import_requires_explicit_opt_in(tmp_path: Path, monkeypatch) -> None:
    reports = tmp_path / "junit"
    reports.mkdir()
    _write_report(reports / "run-1.xml", "passed")
    (reports / "run-2.xml").write_text("<testsuite><testcase", encoding="utf-8")
    monkeypatch.chdir(tmp_path)

    strict_result = CliRunner().invoke(app, ["ingest-junit", "junit", "--minimum-runs", "2"])
    partial_result = CliRunner().invoke(
        app, ["ingest-junit", "junit", "--minimum-runs", "2", "--allow-partial"]
    )

    assert strict_result.exit_code == 3
    assert partial_result.exit_code == 0
