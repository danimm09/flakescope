from pathlib import Path
from typing import Protocol

from runvariance.core.models import ExecutionAttempt


class TestFrameworkAdapter(Protocol):
    """Contract implemented by each supported test-framework adapter."""

    name: str

    def build_command(self, targets: list[str], event_file: Path) -> list[str]: ...

    def parse_events(
        self, event_file: Path, run_index: int, random_seed: int | None = None
    ) -> list[ExecutionAttempt]: ...
