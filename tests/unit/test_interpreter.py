from pathlib import Path

import pytest

from runvariance.core.exceptions import ExecutionError
from runvariance.execution.interpreter import resolve_pytest_interpreter


def test_prefers_project_virtual_environment_when_it_has_pytest(tmp_path: Path, monkeypatch) -> None:
    candidate = tmp_path / ".venv" / "bin" / "python"
    candidate.parent.mkdir(parents=True)
    candidate.write_text("placeholder", encoding="utf-8")
    monkeypatch.setattr(
        "runvariance.execution.interpreter._has_pytest",
        lambda executable, root: executable == str(candidate.resolve()),
    )

    assert resolve_pytest_interpreter(tmp_path) == str(candidate.resolve())


def test_explicit_interpreter_must_exist(tmp_path: Path) -> None:
    with pytest.raises(ExecutionError, match="was not found"):
        resolve_pytest_interpreter(tmp_path, tmp_path / "missing-python")


def test_explicit_interpreter_must_have_pytest(tmp_path: Path, monkeypatch) -> None:
    candidate = tmp_path / "python"
    candidate.write_text("placeholder", encoding="utf-8")
    monkeypatch.setattr("runvariance.execution.interpreter._has_pytest", lambda *_: False)

    with pytest.raises(ExecutionError, match=r"must be Python 3\.11\+ and have pytest installed"):
        resolve_pytest_interpreter(tmp_path, candidate)


def test_uses_runvariance_python_override_before_project_venv(tmp_path: Path, monkeypatch) -> None:
    override = tmp_path / "custom-python"
    override.write_text("placeholder", encoding="utf-8")
    monkeypatch.setenv("RUNVARIANCE_PYTHON", str(override))
    monkeypatch.setattr(
        "runvariance.execution.interpreter._has_pytest",
        lambda executable, root: executable == str(override.resolve()),
    )

    assert resolve_pytest_interpreter(tmp_path) == str(override.resolve())


def test_preserves_project_virtualenv_symlink_instead_of_resolving_base_python(tmp_path: Path, monkeypatch) -> None:
    project = tmp_path / "demo-project"
    environment = project / ".venv" / "bin"
    environment.mkdir(parents=True)
    base_python = tmp_path / "base-python"
    base_python.write_text("placeholder", encoding="utf-8")
    interpreter = environment / "python"
    try:
        interpreter.symlink_to(base_python)
    except OSError:
        pytest.skip("This platform does not allow creating interpreter symlinks.")

    expected = str(interpreter.absolute())
    monkeypatch.setattr(
        "runvariance.execution.interpreter._has_pytest",
        lambda executable, root: executable == expected,
    )

    assert resolve_pytest_interpreter(project) == expected
