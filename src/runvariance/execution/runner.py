from __future__ import annotations

import json
import os
import platform
import secrets
import subprocess
import tempfile
import uuid
from pathlib import Path
from typing import Callable

from runvariance.adapters.pytest.adapter import PytestAdapter
from runvariance.analysis.detector import analyze_attempts
from runvariance.core.exceptions import ExecutionError
from runvariance.core.models import AnalysisSession, ExecutionAttempt, RunError, utc_now
from runvariance.execution.interpreter import resolve_pytest_interpreter
from runvariance.execution.process import run_process_with_timeout

ProgressCallback = Callable[[int, int, str], None]


class ExecutionRunner:
    def __init__(
        self,
        project_root: Path,
        timeout: int = 120,
        continue_on_error: bool = True,
        random_order: bool = False,
        seed: int | None = None,
        source_revision: str | None = None,
        python_executable: str | Path | None = None,
    ) -> None:
        self.project_root = project_root.resolve()
        self.timeout = timeout
        self.continue_on_error = continue_on_error
        self.random_order = bool(random_order or seed is not None)
        self.seed = seed if seed is not None else (secrets.randbits(32) if self.random_order else None)
        self.source_revision = (
            source_revision or os.environ.get("GITHUB_SHA") or os.environ.get("RUNVARIANCE_SOURCE_REVISION")
        )
        self.adapter = PytestAdapter()
        self.python_executable = str(python_executable) if python_executable is not None else None

    @staticmethod
    def _read_tail(path: Path, maximum_characters: int) -> str:
        if not path.exists():
            return ""
        with path.open("rb") as stream:
            stream.seek(0, 2)
            end = stream.tell()
            stream.seek(max(0, end - maximum_characters * 4))
            content = stream.read().decode("utf-8", errors="replace")
        return content[-maximum_characters:].strip()

    def run(
        self,
        targets: list[str],
        runs: int,
        minimum_runs: int,
        project_name: str,
        progress: ProgressCallback | None = None,
    ) -> AnalysisSession:
        if runs < 1:
            raise ValueError("runs must be at least 1")
        if not self.project_root.exists() or not self.project_root.is_dir():
            raise ExecutionError(f"Project directory does not exist: {self.project_root}")
        session_id = uuid.uuid4().hex[:12]
        started_at = utc_now()
        all_attempts: list[ExecutionAttempt] = []
        run_errors: list[RunError] = []
        completed_runs = 0
        pytest_interpreter = resolve_pytest_interpreter(self.project_root, self.python_executable)
        test_python_version = platform.python_version()
        test_platform = platform.platform()
        pytest_version: str | None = None
        try:
            version_result = run_process_with_timeout(
                [
                    pytest_interpreter,
                    "-c",
                    "import json, platform, pytest; print(json.dumps({"
                    "'pytest': pytest.__version__, 'python': platform.python_version(), "
                    "'platform': platform.platform()}))",
                ],
                cwd=self.project_root,
                stdin=subprocess.DEVNULL,
                timeout=8,
            )
            if version_result.returncode == 0 and not version_result.timed_out:
                interpreter_info = json.loads(version_result.stdout.strip().splitlines()[-1])
                pytest_version = str(interpreter_info["pytest"])
                test_python_version = str(interpreter_info["python"])
                test_platform = str(interpreter_info["platform"])
        except (OSError, ValueError, KeyError, IndexError, json.JSONDecodeError):
            # Interpreter selection already verified Python/pytest; retain safe
            # fallback metadata if version introspection is unexpectedly blocked.
            pass

        for run_index in range(1, runs + 1):
            if progress:
                progress(run_index, runs, "running")
            with tempfile.TemporaryDirectory(prefix="runvariance-") as temporary:
                event_file = Path(temporary) / "events.jsonl"
                command = self.adapter.build_command(targets, event_file, pytest_interpreter)
                environment = os.environ.copy()
                # Do not let coverage instrumentation used to measure RunVariance
                # leak into the target test process. Instrumenting the target suite
                # changes timings and may make child processes write to the parent's
                # coverage data file, distorting runtime analysis and hanging CI.
                for key in list(environment):
                    if key.startswith("COV_CORE_") or key in {"COVERAGE_PROCESS_START", "COVERAGE_FILE"}:
                        environment.pop(key, None)
                source_root = str(Path(__file__).resolve().parents[2])
                existing_pythonpath = environment.get("PYTHONPATH", "")
                environment["PYTHONPATH"] = source_root + (os.pathsep + existing_pythonpath if existing_pythonpath else "")
                environment["RUNVARIANCE_EVENTS_FILE"] = str(event_file)
                environment["RUNVARIANCE_RUN_INDEX"] = str(run_index)
                run_seed = ((self.seed + run_index - 1) & 0xFFFFFFFF) if self.seed is not None else None
                if self.random_order and run_seed is not None:
                    environment["RUNVARIANCE_RANDOM_ORDER"] = "1"
                    environment["RUNVARIANCE_RANDOM_SEED"] = str(run_seed)
                else:
                    environment.pop("RUNVARIANCE_RANDOM_ORDER", None)
                    environment.pop("RUNVARIANCE_RANDOM_SEED", None)
                log_file = Path(temporary) / "pytest-output.log"
                try:
                    with log_file.open("w", encoding="utf-8", errors="replace") as log_stream:
                        completed = run_process_with_timeout(
                            command,
                            cwd=self.project_root,
                            env=environment,
                            stdout=log_stream,
                            stderr=subprocess.STDOUT,
                            timeout=self.timeout,
                        )
                    event_files = [event_file] + sorted(
                        path
                        for path in event_file.parent.glob(f"{event_file.stem}.*.jsonl")
                        if path != event_file
                    )
                    run_attempts: list = []
                    for event_path in event_files:
                        run_attempts.extend(self.adapter.parse_events(event_path, run_index, run_seed))
                    all_attempts.extend(run_attempts)
                    if completed.timed_out:
                        output = self._read_tail(log_file, 2000)
                        run_errors.append(RunError(run_index, "TIMEOUT", f"Run exceeded {self.timeout}s. {output}".strip()))
                        if progress:
                            progress(run_index, runs, "timeout")
                    else:
                        if completed.returncode in {0, 1} and run_attempts:
                            completed_runs += 1
                        if completed.returncode not in {0, 1, 5}:
                            message = self._read_tail(log_file, 4000) or f"pytest exited with code {completed.returncode}"
                            run_errors.append(RunError(run_index, "PYTEST_PROCESS", message, completed.returncode))
                        elif completed.returncode == 5:
                            run_errors.append(RunError(run_index, "NO_TESTS_COLLECTED", "pytest collected no tests", 5))
                        elif completed.returncode == 1 and not run_attempts:
                            message = self._read_tail(log_file, 4000) or "pytest exited with code 1 without captured test results"
                            run_errors.append(RunError(run_index, "COLLECTION_OR_PLUGIN_ERROR", message, 1))
                        if progress:
                            progress(run_index, runs, "completed")
                except OSError as exc:
                    raise ExecutionError(f"Could not start pytest: {exc}") from exc
                if run_errors and not self.continue_on_error:
                    break

        session_status = "completed" if not run_errors else "partial" if all_attempts else "error"
        analyses = analyze_attempts(all_attempts, minimum_runs=minimum_runs, runs_completed=completed_runs)
        session = AnalysisSession(
            session_id=session_id,
            project_name=project_name or self.project_root.name,
            project_path=str(self.project_root),
            started_at=started_at,
            completed_at=utc_now(),
            runs_requested=runs,
            python_version=test_python_version,
            pytest_version=pytest_version,
            platform=test_platform,
            status=session_status,
            random_order=self.random_order,
            seed=self.seed,
            source_revision=self.source_revision,
            execution_source="pytest",
            runs_completed=completed_runs,
            test_analyses=analyses,
            run_errors=run_errors,
        )
        return session
