from pathlib import Path
import sys

from typer.testing import CliRunner

from runvariance.cli import app


def test_repeat_command_runs_external_runner_and_reports_flakiness(tmp_path: Path, monkeypatch) -> None:
    script = tmp_path / "fake_runner.py"
    script.write_text(
        "import os, pathlib\n"
        "run = int(os.environ['RUNVARIANCE_RUN_INDEX'])\n"
        "xml = pathlib.Path(os.environ['RUNVARIANCE_JUNIT_FILE'])\n"
        "xml.parent.mkdir(parents=True, exist_ok=True)\n"
        "failure = '<failure message=\\\"flaky\\\">failure</failure>' if run == 2 else ''\n"
        "xml.write_text('<testsuite><testcase classname=\\\"app\\\" name=\\\"test_auth\\\">' + failure + '</testcase></testsuite>', encoding='utf-8')\n"
        "raise SystemExit(1 if run == 2 else 0)\n",
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp_path)

    result = CliRunner().invoke(
        app,
        [
            "repeat",
            "--runs",
            "3",
            "--minimum-runs",
            "3",
            "--report-dir",
            "external-reports",
            "--no-store",
            "--",
            sys.executable,
            str(script),
        ],
    )

    assert result.exit_code == 0, result.output
    assert "FLAKY" in result.output
    assert len(list((tmp_path / "external-reports").rglob("results.xml"))) == 3


def test_repeat_requires_command_after_separator(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.chdir(tmp_path)
    result = CliRunner().invoke(app, ["repeat", "--runs", "2"])
    assert result.exit_code == 2
    assert "No test command supplied" in result.output



def test_repeat_command_separates_junit_and_final_report_directories(tmp_path: Path, monkeypatch) -> None:
    import sys

    from typer.testing import CliRunner
    from runvariance.cli import app

    script = tmp_path / "runner.py"
    script.write_text(
        """import os, pathlib

target = pathlib.Path(os.environ['RUNVARIANCE_JUNIT_FILE'])
target.parent.mkdir(parents=True, exist_ok=True)
target.write_text('<testsuite><testcase classname="sample" name="ok"/></testsuite>', encoding='utf-8')
""",
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp_path)
    result = CliRunner().invoke(
        app,
        ["repeat", "--runs", "2", "--minimum-runs", "2", "--report-dir", "junit-runs",
         "--output-dir", "final-reports", "--no-store", "--", sys.executable, str(script)],
    )
    assert result.exit_code == 0, result.output
    assert len(list((tmp_path / "junit-runs").rglob("results.xml"))) == 2
    assert len(list((tmp_path / "final-reports").glob("report-*.json"))) == 1
