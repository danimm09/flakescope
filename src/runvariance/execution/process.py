"""Run subprocesses with guaranteed process-tree cleanup on timeout.

``subprocess.run(timeout=...)`` only signals the parent process. When a test
runner (pytest, a browser, a coverage-instrumented suite) spawns its own
children, those can survive a timeout and become orphaned processes that keep
files, ports, or database connections open. That is the most likely cause of
the interleaved-suite lock reported when unit, end-to-end and integration tests
run back to back.

This module starts every child in its own process group (POSIX) or process
group (Windows) and, on timeout, terminates the whole tree so no descendant is
left behind.
"""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping, Optional


@dataclass
class ProcessResult:
    """Outcome of a timed subprocess execution."""

    returncode: int
    stdout: str
    stderr: str
    timed_out: bool
    command: list[str]


def _terminate_process_tree(process: "subprocess.Popen[str]", timeout: float = 5.0) -> None:
    """Best-effort termination of ``process`` and all of its descendants.

    POSIX: the process was started with ``start_new_session=True``, so it is the
    leader of its own process group; ``os.killpg`` reaches every descendant.
    Windows: ``taskkill /F /T /PID`` removes the process tree rooted at the
    child started with ``CREATE_NEW_PROCESS_GROUP``.
    """
    if process.poll() is not None:
        return
    pid = process.pid
    if pid is None:
        return
    try:
        if sys.platform == "win32":
            subprocess.run(
                ["taskkill", "/F", "/T", "/PID", str(pid)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
                timeout=timeout,
            )
        else:
            try:
                os.killpg(pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
            deadline = time.monotonic() + timeout
            while time.monotonic() < deadline:
                if process.poll() is not None:
                    break
                time.sleep(0.05)
            if process.poll() is None:
                try:
                    os.killpg(pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
    except (OSError, subprocess.SubprocessError):
        # Best effort: the process may already be gone or unreachable.
        pass


def run_process_with_timeout(
    command: list[str],
    *,
    cwd: Optional[str | Path] = None,
    env: Optional[Mapping[str, str]] = None,
    timeout: float,
    stdin=None,
    stdout=None,
    stderr=None,
    text: bool = True,
) -> ProcessResult:
    """Run ``command`` and guarantee its process tree is cleaned up.

    Parameters mirror ``subprocess.Popen``. When ``stdout``/``stderr`` are not
    supplied (``None``), output is captured through pipes and returned in the
    result. When a file object is supplied (for example an open log stream),
    output is written to that stream and the captured text is ``None``.
    """
    creationflags = 0
    start_new_session = False
    if sys.platform == "win32":
        creationflags = subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        start_new_session = True

    process = subprocess.Popen(
        command,
        cwd=str(cwd) if cwd is not None else None,
        env=env,
        stdin=stdin,
        stdout=stdout if stdout is not None else subprocess.PIPE,
        stderr=stderr if stderr is not None else subprocess.PIPE,
        text=text,
        creationflags=creationflags,
        start_new_session=start_new_session,
    )

    timed_out = False
    stdout_data: Optional[str] = None
    stderr_data: Optional[str] = None
    try:
        stdout_data, stderr_data = process.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        timed_out = True
        _terminate_process_tree(process)
        try:
            stdout_data, stderr_data = process.communicate()
        except Exception:
            stdout_data, stderr_data = None, None
    finally:
        try:
            process.kill()
        except Exception:
            pass

    return ProcessResult(
        returncode=process.returncode if process.returncode is not None else -1,
        stdout=stdout_data or "",
        stderr=stderr_data or "",
        timed_out=timed_out,
        command=list(command),
    )
