from __future__ import annotations

import sys
from pathlib import Path

from runvariance.execution.process import run_process_with_timeout


def test_run_process_completes_normally_and_captures_output(tmp_path: Path) -> None:
    script = tmp_path / "emit.py"
    script.write_text("print('hello-from-child')\nraise SystemExit(0)", encoding="utf-8")
    result = run_process_with_timeout([sys.executable, str(script)], timeout=10)
    assert result.timed_out is False
    assert result.returncode == 0
    assert "hello-from-child" in result.stdout


def test_run_process_respects_timeout_and_terminates(tmp_path: Path) -> None:
    script = tmp_path / "sleep.py"
    script.write_text("import time; time.sleep(30)\n", encoding="utf-8")
    result = run_process_with_timeout([sys.executable, str(script)], timeout=1)
    assert result.timed_out is True
    assert result.returncode != 0


def test_run_process_missing_command_raises_os_error() -> None:
    try:
        run_process_with_timeout(["definitely-not-a-real-command-xyz"], timeout=1)
    except OSError:
        return
    raise AssertionError("expected OSError for a missing command")
