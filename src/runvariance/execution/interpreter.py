"""Resolve a Python interpreter that can run the target project's pytest suite."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

from runvariance.core.exceptions import ExecutionError
from runvariance.execution.process import run_process_with_timeout


def _candidate_paths(project_root: Path) -> list[Path]:
    """Return project-local virtualenv interpreters in conventional locations."""
    candidates: list[Path] = []
    for environment_name in (".venv", "venv", "env"):
        environment = project_root / environment_name
        candidates.extend(
            [
                environment / "Scripts" / "python.exe",
                environment / "Scripts" / "python",
                environment / "bin" / "python",
                environment / "bin" / "python3",
            ]
        )
    return candidates


def _normalise_executable(value: str | Path) -> str | None:
    raw = str(value).strip()
    if not raw:
        return None
    path = Path(raw).expanduser()
    if path.is_file():
        return str(path.absolute())
    located = shutil.which(raw)
    return str(Path(located).absolute()) if located else None


def _has_pytest(executable: str, project_root: Path) -> bool:
    try:
        result = run_process_with_timeout(
            [executable, "-c", "import sys, pytest; raise SystemExit(0 if sys.version_info >= (3, 11) else 2)"],
            cwd=project_root,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=8,
        )
    except OSError:
        return False
    return not result.timed_out and result.returncode == 0


def resolve_pytest_interpreter(
    project_root: Path,
    explicit: str | Path | None = None,
) -> str:
    """Find a Python interpreter with pytest installed.

    Order: explicit ``--python``, RUNVARIANCE_PYTHON, conventional project
    virtual environments, then the interpreter running FlakeScope.
    """
    if explicit is not None:
        executable = _normalise_executable(explicit)
        if executable is None:
            raise ExecutionError(f"Python interpreter was not found: {explicit}")
        if not _has_pytest(executable, project_root):
            raise ExecutionError(
                f"The selected interpreter must be Python 3.11+ and have pytest installed: {executable}\n"
                f"Install pytest with: \"{executable}\" -m pip install pytest"
            )
        return executable

    configured = os.environ.get("RUNVARIANCE_PYTHON")
    candidates: list[str] = []
    if configured:
        normalized = _normalise_executable(configured)
        if normalized is None:
            raise ExecutionError(f"RUNVARIANCE_PYTHON does not point to an executable: {configured}")
        if not _has_pytest(normalized, project_root):
            raise ExecutionError(
                f"RUNVARIANCE_PYTHON must be Python 3.11+ with pytest installed: {normalized}"
            )
        return normalized

    candidates.extend(
        str(path.absolute()) for path in _candidate_paths(project_root) if path.is_file()
    )
    candidates.append(str(Path(sys.executable).absolute()))

    seen: set[str] = set()
    for candidate in candidates:
        if candidate in seen:
            continue
        seen.add(candidate)
        if _has_pytest(candidate, project_root):
            return candidate

    raise ExecutionError(
        "FlakeScope could not find a Python interpreter with pytest installed.\n"
        "Install pytest in your project's environment, for example:\n"
        "  Windows:   .venv\\Scripts\\python -m pip install pytest\n"
        "  macOS/Linux: .venv/bin/python -m pip install pytest\n"
        "Or pass the interpreter explicitly with: runvariance run --python PATH\n"
        "For projects using another language or test runner, import JUnit XML with `runvariance import`."
    )
