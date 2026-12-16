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
