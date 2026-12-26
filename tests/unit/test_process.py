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


def test_process_group_cleanup_runs_after_parent_exits(tmp_path: Path) -> None:
    """A child may outlive its parent and keep inherited descriptors open."""
    import os
    import time
    import pytest

    if os.name == "nt":
        pytest.skip("POSIX process-group assertion")

    pid_file = tmp_path / "child.pid"
    parent = tmp_path / "spawn_child.py"
    parent.write_text(
        "import pathlib, subprocess, sys\n"
        "child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(30)'])\n"
        f"pathlib.Path({str(pid_file)!r}).write_text(str(child.pid), encoding='utf-8')\n"
        "print('parent-exiting')\n",
        encoding="utf-8",
    )

    result = run_process_with_timeout([sys.executable, str(parent)], timeout=5)
    assert result.returncode == 0
    assert result.timed_out is False
    assert result.descendants_terminated is True
    child_pid = int(pid_file.read_text(encoding="utf-8"))

    # The child may briefly remain as a zombie until the container's init
    # process reaps it; a zombie is no longer executing and cannot retain FDs.
    deadline = time.monotonic() + 2
    while time.monotonic() < deadline:
        stat_path = Path(f"/proc/{child_pid}/stat")
        if not stat_path.exists():
            break
        state = stat_path.read_text(encoding="utf-8").split()[2]
        if state == "Z":
            break
        time.sleep(0.025)
    else:
        raise AssertionError("descendant process survived process-group cleanup")


def test_process_output_capture_is_bounded_and_keeps_tail(tmp_path: Path) -> None:
    script = tmp_path / "large_output.py"
    script.write_text(
        "print('A' * 10000)\nprint('FINAL-MARKER')\n",
        encoding="utf-8",
    )
    result = run_process_with_timeout(
        [sys.executable, str(script)], timeout=5, max_output_bytes=512
    )
    assert result.returncode == 0
    assert result.stdout_truncated is True
    assert "FINAL-MARKER" in result.stdout
    assert len(result.stdout.encode("utf-8")) <= 512



def test_timeout_terminates_descendants_when_parent_is_still_running(tmp_path: Path) -> None:
    import os
    import time
    import pytest

    if os.name == "nt":
        pytest.skip("POSIX process-group assertion")

    pid_file = tmp_path / "timeout-child.pid"
    parent = tmp_path / "spawn_then_sleep.py"
    parent.write_text(
        "import pathlib, subprocess, sys, time\n"
        "child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(30)'])\n"
        f"pathlib.Path({str(pid_file)!r}).write_text(str(child.pid), encoding='utf-8')\n"
        "time.sleep(30)\n",
        encoding="utf-8",
    )
    result = run_process_with_timeout([sys.executable, str(parent)], timeout=1)
    assert result.timed_out is True
    assert result.descendants_terminated is True
    child_pid = int(pid_file.read_text(encoding="utf-8"))

    deadline = time.monotonic() + 2
    while time.monotonic() < deadline:
        stat_path = Path(f"/proc/{child_pid}/stat")
        if not stat_path.exists():
            break
        state = stat_path.read_text(encoding="utf-8").split()[2]
        if state == "Z":
            break
        time.sleep(0.025)
    else:
        raise AssertionError("descendant process survived timeout cleanup")
