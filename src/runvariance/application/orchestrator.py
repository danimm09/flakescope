from pathlib import Path
from runvariance.config import RunVarianceConfig
from runvariance.core.models import AnalysisSession
from runvariance.execution.runner import ExecutionRunner


def execute_analysis(
    project_root: Path,
    config: RunVarianceConfig,
    targets: list[str],
    runs: int,
    timeout: int,
    minimum_runs: int,
    project_name: str,
    progress=None,
    random_order: bool | None = None,
    seed: int | None = None,
    source_revision: str | None = None,
    python_executable: str | None = None,
) -> AnalysisSession:
    effective_random_order = config.execution.random_order if random_order is None else random_order
    effective_seed = seed if seed is not None else (config.execution.seed if effective_random_order else None)
    runner = ExecutionRunner(
        project_root,
        timeout=timeout,
        continue_on_error=config.execution.continue_on_error,
        random_order=effective_random_order,
        seed=effective_seed,
        source_revision=source_revision,
        python_executable=python_executable,
    )
    return runner.run(targets, runs, minimum_runs, project_name, progress=progress)
