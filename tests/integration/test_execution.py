from pathlib import Path

from runvariance.execution.runner import ExecutionRunner


def test_runner_detects_deterministic_flaky_case(tmp_path: Path) -> None:
    (tmp_path / "test_flaky.py").write_text(
        "import os\ndef test_flaky():\n    assert int(os.environ.get('RUNVARIANCE_RUN_INDEX', '1')) % 2 == 0\n",
        encoding="utf-8",
    )
    runner = ExecutionRunner(tmp_path, timeout=30)
    session = runner.run([], runs=6, minimum_runs=5, project_name="test-project")
    assert len(session.test_analyses) == 1
    assert session.test_analyses[0].status.value == "FLAKY"
    assert session.test_analyses[0].passed == 3
    assert session.test_analyses[0].failed == 3


def test_runner_records_reproducible_random_order_seed(tmp_path: Path) -> None:
    (tmp_path / "test_stable.py").write_text(
        "def test_stable():\n    assert 1 + 1 == 2\n", encoding="utf-8"
    )
    runner = ExecutionRunner(tmp_path, timeout=30, random_order=True, seed=100)
    session = runner.run([], runs=3, minimum_runs=2, project_name="seeded-project")

    assert session.random_order is True
    assert session.seed == 100
    attempts = session.test_analyses[0].attempt_results
    assert [attempt.random_seed for attempt in attempts] == [100, 101, 102]




def test_runner_does_not_inherit_parent_coverage_instrumentation(tmp_path: Path, monkeypatch) -> None:
    (tmp_path / "test_environment.py").write_text(
        "import os\n"
        "def test_coverage_variables_are_not_inherited():\n"
        "    assert not any(key.startswith('COV_CORE_') for key in os.environ)\n"
        "    assert 'COVERAGE_PROCESS_START' not in os.environ\n"
        "    assert 'COVERAGE_FILE' not in os.environ\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("COV_CORE_SOURCE", "runvariance")
    monkeypatch.setenv("COV_CORE_DATAFILE", str(tmp_path / ".coverage"))
    monkeypatch.setenv("COVERAGE_PROCESS_START", str(tmp_path / "coverage.ini"))
    monkeypatch.setenv("COVERAGE_FILE", str(tmp_path / ".coverage"))

    session = ExecutionRunner(tmp_path, timeout=30).run(
        [], runs=2, minimum_runs=2, project_name="coverage-isolation"
    )
    assert session.runs_completed == 2
    assert session.test_analyses[0].status.value == "STABLE_PASS"
