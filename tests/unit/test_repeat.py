from pathlib import Path
import sys

from runvariance.application.repeat import _render_argument, repeat_external_command


def test_render_argument_only_replaces_documented_tokens(tmp_path: Path) -> None:
    report_dir = tmp_path / "run-001"
    junit_file = report_dir / "results.xml"
    rendered = _render_argument(
        "--junit={junit_file} --output={run_dir} --index={run} --json={value}",
        run_index=1,
        run_dir=report_dir,
        junit_file=junit_file,
    )
    assert f"--junit={junit_file}" in rendered
    assert f"--output={report_dir}" in rendered
    assert "--index=1" in rendered
    assert "--json={value}" in rendered


def test_repeat_external_command_collects_xml_and_accepts_test_failure_exit_code(tmp_path: Path) -> None:
    script = tmp_path / "write_report.py"
    script.write_text(
        "import os, pathlib, sys\n"
        "run = int(os.environ['RUNVARIANCE_RUN_INDEX'])\n"
        "report = pathlib.Path(os.environ['RUNVARIANCE_JUNIT_FILE'])\n"
        "report.parent.mkdir(parents=True, exist_ok=True)\n"
        "failed = run % 2 == 0\n"
        "child = '<failure message=\\\"intermittent\\\">AssertionError</failure>' if failed else ''\n"
        "report.write_text('<testsuite><testcase classname=\\\"sample\\\" name=\\\"test_login\\\" time=\\\"0.1\\\">' + child + '</testcase></testsuite>', encoding='utf-8')\n"
        "raise SystemExit(1 if failed else 0)\n",
        encoding="utf-8",
    )

    session = repeat_external_command(
        project_root=tmp_path,
        command=[sys.executable, str(script), "--output", "{junit_file}"],
        runs=4,
        timeout=10,
        minimum_runs=4,
        project_name="external-demo",
        report_dir=Path("reports"),
    )

    assert session.status == "completed"
    assert session.runs_requested == 4
    assert session.runs_completed == 4
    assert session.execution_source == "external-command"
    assert len(session.test_analyses) == 1
    analysis = session.test_analyses[0]
    assert analysis.status.value == "FLAKY"
    assert analysis.passed == 2
    assert analysis.failed == 2
    assert len(list((tmp_path / "reports").rglob("results.xml"))) == 4


def test_repeat_external_command_marks_missing_reports_as_errors(tmp_path: Path) -> None:
    session = repeat_external_command(
        project_root=tmp_path,
        command=[sys.executable, "-c", "print('no report')"],
        runs=2,
        timeout=10,
        minimum_runs=2,
        project_name="missing-report-demo",
        report_dir=Path("reports"),
    )

    assert session.status == "error"
    assert session.runs_requested == 2
    assert session.runs_completed == 0
    assert len(session.run_errors) == 2
    assert {error.kind for error in session.run_errors} == {"NO_JUNIT_REPORT"}


def test_repeat_external_command_accepts_configured_runner_exit_code(tmp_path: Path) -> None:
    script = tmp_path / "write_report_then_exit.py"
    script.write_text(
        "import os, pathlib\n"
        "report = pathlib.Path(os.environ['RUNVARIANCE_JUNIT_FILE'])\n"
        "report.parent.mkdir(parents=True, exist_ok=True)\n"
        "report.write_text('<testsuite><testcase classname=\"sample\" name=\"test_one\"/></testsuite>', encoding='utf-8')\n"
        "raise SystemExit(101)\n",
        encoding="utf-8",
    )

    session = repeat_external_command(
        project_root=tmp_path,
        command=[sys.executable, str(script)],
        runs=2,
        timeout=10,
        minimum_runs=2,
        project_name="custom-exit-code",
        report_dir=Path("reports"),
        accepted_exit_codes={0, 1, 101},
    )

    assert session.status == "completed"
    assert session.runs_completed == 2
    assert session.test_analyses[0].status.value == "STABLE_PASS"


def test_repeat_external_command_does_not_inherit_parent_coverage_instrumentation(
    tmp_path: Path, monkeypatch
) -> None:
    script = tmp_path / "check_environment.py"
    script.write_text(
        "import os, pathlib\n"
        "assert not any(key.startswith('COV_CORE_') for key in os.environ)\n"
        "assert 'COVERAGE_PROCESS_START' not in os.environ\n"
        "assert 'COVERAGE_FILE' not in os.environ\n"
        "report = pathlib.Path(os.environ['RUNVARIANCE_JUNIT_FILE'])\n"
        "report.parent.mkdir(parents=True, exist_ok=True)\n"
        "report.write_text('<testsuite><testcase classname=\"sample\" name=\"test_env\"/></testsuite>', encoding='utf-8')\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("COV_CORE_SOURCE", "runvariance")
    monkeypatch.setenv("COV_CORE_DATAFILE", str(tmp_path / ".coverage"))
    monkeypatch.setenv("COVERAGE_PROCESS_START", str(tmp_path / "coverage.ini"))
    monkeypatch.setenv("COVERAGE_FILE", str(tmp_path / ".coverage"))

    session = repeat_external_command(
        project_root=tmp_path,
        command=[sys.executable, str(script)],
        runs=2,
        timeout=10,
        minimum_runs=2,
        project_name="coverage-isolation",
        report_dir=Path("reports"),
    )

    assert session.status == "completed"
    assert session.runs_completed == 2
