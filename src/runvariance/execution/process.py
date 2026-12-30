"""Bounded subprocess execution with process-group cleanup.

Test runners frequently create worker/browser processes. A child may outlive its
parent and inherit stdout/stderr, which can make ``Popen.communicate()`` wait
forever even after the command itself exited. This module redirects output to
bounded-on-read temporary files, applies a timeout to the process, and cleans
up the process group even when the group leader has already exited.
"""

from __future__ import annotations

import os
import signal
import subprocess
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import IO, Mapping

_DEFAULT_OUTPUT_LIMIT = 256 * 1024


class _WindowsJob:
    """Best-effort Windows Job Object with kill-on-close semantics."""

    def __init__(self) -> None:
        import ctypes
        from ctypes import wintypes

        class BasicLimitInformation(ctypes.Structure):
            _fields_ = [
                ("PerProcessUserTimeLimit", ctypes.c_longlong),
                ("PerJobUserTimeLimit", ctypes.c_longlong),
                ("LimitFlags", wintypes.DWORD),
                ("MinimumWorkingSetSize", ctypes.c_size_t),
                ("MaximumWorkingSetSize", ctypes.c_size_t),
                ("ActiveProcessLimit", wintypes.DWORD),
                ("Affinity", ctypes.c_size_t),
                ("PriorityClass", wintypes.DWORD),
                ("SchedulingClass", wintypes.DWORD),
            ]

        class IoCounters(ctypes.Structure):
            _fields_ = [
                ("ReadOperationCount", ctypes.c_ulonglong),
                ("WriteOperationCount", ctypes.c_ulonglong),
                ("OtherOperationCount", ctypes.c_ulonglong),
                ("ReadTransferCount", ctypes.c_ulonglong),
                ("WriteTransferCount", ctypes.c_ulonglong),
                ("OtherTransferCount", ctypes.c_ulonglong),
            ]

        class ExtendedLimitInformation(ctypes.Structure):
            _fields_ = [
                ("BasicLimitInformation", BasicLimitInformation),
                ("IoInfo", IoCounters),
                ("ProcessMemoryLimit", ctypes.c_size_t),
                ("JobMemoryLimit", ctypes.c_size_t),
                ("PeakProcessMemoryUsed", ctypes.c_size_t),
                ("PeakJobMemoryUsed", ctypes.c_size_t),
            ]

        # WinDLL/get_last_error are Windows-only. Resolve them dynamically so
        # static checking on Linux and macOS does not assume these attributes exist.
        win_dll = getattr(ctypes, "WinDLL", None)
        if win_dll is None:
            raise OSError("Windows Job Objects are only available on Windows")
        self._ctypes = ctypes
        self._get_last_error = getattr(ctypes, "get_last_error", ctypes.get_errno)
        self._kernel32 = win_dll("kernel32", use_last_error=True)
        self._kernel32.CreateJobObjectW.restype = wintypes.HANDLE
        self._kernel32.SetInformationJobObject.argtypes = [
            wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD
        ]
        self._kernel32.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
        self._kernel32.TerminateJobObject.argtypes = [wintypes.HANDLE, wintypes.UINT]
        self._kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
        self.handle = self._kernel32.CreateJobObjectW(None, None)
        if not self.handle:
            raise OSError(self._get_last_error(), "CreateJobObjectW failed")
        info = ExtendedLimitInformation()
        info.BasicLimitInformation.LimitFlags = 0x00002000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        if not self._kernel32.SetInformationJobObject(
            self.handle, 9, ctypes.byref(info), ctypes.sizeof(info)
        ):
            error = self._get_last_error()
            self.close()
            raise OSError(error, "SetInformationJobObject failed")

    def assign(self, process_handle: int) -> None:
        if not self._kernel32.AssignProcessToJobObject(self.handle, process_handle):
            raise OSError(self._ctypes.get_last_error(), "AssignProcessToJobObject failed")

    def terminate(self) -> None:
        if self.handle:
            self._kernel32.TerminateJobObject(self.handle, 1)

    def close(self) -> None:
        if self.handle:
            self._kernel32.CloseHandle(self.handle)
            self.handle = None


@dataclass(slots=True)
class ProcessResult:
    """Outcome of a timed subprocess execution."""

    returncode: int
    stdout: str
    stderr: str
    timed_out: bool
    command: list[str]
    stdout_truncated: bool = False
    stderr_truncated: bool = False
    descendants_terminated: bool = False


def _read_tail(stream: IO[bytes] | None, limit: int, encoding: str = "utf-8") -> tuple[str, bool]:
    if stream is None:
        return "", False
    stream.flush()
    stream.seek(0, os.SEEK_END)
    size = stream.tell()
    truncated = size > limit
    stream.seek(max(0, size - limit), os.SEEK_SET)
    data = stream.read(limit)
    return data.decode(encoding, errors="replace"), truncated


def _posix_group_exists(pgid: int) -> bool:
    try:
        os.killpg(pgid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def _terminate_process_tree(
    process: subprocess.Popen[bytes], grace: float = 0.5, job: _WindowsJob | None = None
) -> bool:
    """Terminate a process tree, even if its group leader has exited.

    On POSIX, the process is its own session/process-group leader. Sending a
    signal to the group remains valid after the leader exits as long as any
    descendants are still members of that group.
    """
    pid = process.pid
    if pid is None:
        return False

    if os.name == "nt":
        if job is not None:
            try:
                job.terminate()
                return True
            except OSError:
                pass
        # Fallback for environments where the process cannot be assigned to a
        # Job Object (for example, nested-job restrictions on older Windows).
        try:
            subprocess.run(
                ["taskkill", "/F", "/T", "/PID", str(pid)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
                timeout=max(1.0, grace + 0.5),
            )
            return True
        except (OSError, subprocess.SubprocessError):
            return False

    terminated = False
    try:
        # Do not gate this on process.poll(): the parent can have exited while
        # descendants still hold resources or inherited descriptors.
        os.killpg(pid, signal.SIGTERM)
        terminated = True
    except ProcessLookupError:
        return False
    except OSError:
        return False

    deadline = time.monotonic() + max(0.0, grace)
    while time.monotonic() < deadline and _posix_group_exists(pid):
        time.sleep(0.025)
    if _posix_group_exists(pid):
        try:
            os.killpg(pid, signal.SIGKILL)
            terminated = True
        except ProcessLookupError:
            pass
        except OSError:
            pass
    return terminated


def run_process_with_timeout(
    command: list[str],
    *,
    cwd: str | Path | None = None,
    env: Mapping[str, str] | None = None,
    timeout: float,
    stdin=None,
    stdout=None,
    stderr=None,
    text: bool = True,
    max_output_bytes: int = _DEFAULT_OUTPUT_LIMIT,
) -> ProcessResult:
    """Run ``command`` without unbounded in-memory output or pipe deadlocks.

    When stdout/stderr are omitted, output is spooled to temporary files and
    only the last ``max_output_bytes`` of each stream is returned. Supplied
    file objects and ``subprocess.STDOUT`` keep their standard Popen semantics.
    A timeout applies to the command process; remaining descendants in its
    process group are terminated even if the group leader has already exited.
    """
    if not command:
        raise ValueError("command must contain an executable")
    if timeout <= 0:
        raise ValueError("timeout must be greater than zero")
    if max_output_bytes < 0:
        raise ValueError("max_output_bytes must be non-negative")

    own_stdout = stdout is None
    own_stderr = stderr is None
    stdout_spool = tempfile.TemporaryFile(mode="w+b") if own_stdout else None
    # When stderr is redirected to STDOUT, preserve the caller's intent and do
    # not allocate a redundant spool file.
    stderr_spool = tempfile.TemporaryFile(mode="w+b") if own_stderr and stderr != subprocess.STDOUT else None
    stdout_target = stdout_spool if own_stdout else stdout
    stderr_target = stderr_spool if stderr_spool is not None else stderr

    creationflags = 0
    start_new_session = False
    job: _WindowsJob | None = None
    if os.name == "nt":
        creationflags = int(getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x00000200))
        try:
            job = _WindowsJob()
        except (OSError, AttributeError):
            job = None
    else:
        start_new_session = True

    timed_out = False
    descendants_terminated = False
    returncode = -1
    try:
        process = subprocess.Popen(
            command,
            cwd=str(cwd) if cwd is not None else None,
            env=dict(env) if env is not None else None,
            stdin=stdin,
            stdout=stdout_target,
            stderr=stderr_target,
            text=False,
            creationflags=creationflags,
            start_new_session=start_new_session,
        )
        if job is not None:
            try:
                # Assignment happens immediately after process creation. Any
                # descendants created after assignment inherit job membership.
                job.assign(process._handle)  # type: ignore[attr-defined]
            except OSError:
                job.close()
                job = None
        try:
            returncode = process.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
            descendants_terminated = _terminate_process_tree(process, job=job)
            try:
                returncode = process.wait(timeout=2.0)
            except subprocess.TimeoutExpired:
                try:
                    process.kill()
                except OSError:
                    pass
                try:
                    returncode = process.wait(timeout=1.0)
                except subprocess.TimeoutExpired:
                    returncode = -1
        else:
            # A runner may have exited after spawning a worker/server process.
            # Give cooperative children a very short grace period, then clean
            # up anything left in this isolated group.
            if os.name != "nt" and _posix_group_exists(process.pid):
                descendants_terminated = _terminate_process_tree(process, grace=0.1)

        if stdout_spool is not None:
            stdout_text, stdout_truncated = _read_tail(stdout_spool, max_output_bytes)
        else:
            stdout_text, stdout_truncated = "", False
        if stderr_spool is not None:
            stderr_text, stderr_truncated = _read_tail(stderr_spool, max_output_bytes)
        elif stderr == subprocess.STDOUT and stdout_spool is not None:
            stderr_text, stderr_truncated = "", False
        else:
            stderr_text, stderr_truncated = "", False

        return ProcessResult(
            returncode=returncode,
            stdout=stdout_text,
            stderr=stderr_text,
            timed_out=timed_out,
            command=list(command),
            stdout_truncated=stdout_truncated,
            stderr_truncated=stderr_truncated,
            descendants_terminated=descendants_terminated,
        )
    finally:
        if job is not None:
            # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE terminates any remaining child
            # processes after the test runner has completed.
            job.close()
        if stdout_spool is not None:
            stdout_spool.close()
        if stderr_spool is not None:
            stderr_spool.close()
