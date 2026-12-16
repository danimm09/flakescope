from __future__ import annotations

import json
import math
import sys
from pathlib import Path
from typing import Any

from runvariance.core.enums import AttemptStatus
from runvariance.core.models import ExecutionAttempt, PhaseResult


class PytestAdapter:
    name = "pytest"

    def build_command(
        self, targets: list[str], event_file: Path, python_executable: str | None = None
    ) -> list[str]:
        """Build a platform-neutral command for the selected project interpreter."""
        return [
            python_executable or sys.executable,
            "-m",
            "pytest",
            "-p",
            "runvariance.pytest_plugin",
            "-q",
            "--tb=short",
            "--",
            *targets,
        ]

    def parse_events(
        self, event_file: Path, run_index: int, random_seed: int | None = None
    ) -> list[ExecutionAttempt]:
        """Read JSONL phase events without allowing one malformed line to hide later evidence."""
        grouped: dict[str, list[PhaseResult]] = {}
        try:
            stream = event_file.open("r", encoding="utf-8", errors="replace")
        except OSError:
            return []

        with stream:
            for line in stream:
                if not line.strip():
                    continue
                try:
                    record: Any = json.loads(line)
                    if not isinstance(record, dict) or not record.get("nodeid"):
                        continue
                    nodeid = str(record["nodeid"])
                    duration_value = float(record.get("duration", 0.0))
                    duration = duration_value if math.isfinite(duration_value) and duration_value >= 0 else 0.0
                    raw_error = record.get("longrepr")
                    phase = PhaseResult(
                        phase=str(record.get("when", "unknown")),
                        outcome=str(record.get("outcome", "unknown")),
                        duration_seconds=duration,
                        error_text=raw_error if isinstance(raw_error, str) else None,
                    )
                except (json.JSONDecodeError, KeyError, TypeError, ValueError, OverflowError):
                    # A damaged event must not hide valid records written after it.
                    continue
                grouped.setdefault(nodeid, []).append(phase)

        attempts: list[ExecutionAttempt] = []
        for nodeid, phases in grouped.items():
            outcomes = {phase.outcome for phase in phases}
            if "failed" in outcomes:
                status = AttemptStatus.FAILED
            elif "skipped" in outcomes:
                status = AttemptStatus.SKIPPED
            elif "passed" in outcomes:
                status = AttemptStatus.PASSED
            else:
                status = AttemptStatus.ERROR
            error_text = "\n".join(phase.error_text or "" for phase in phases if phase.outcome == "failed")
            error_type = None
            error_message = None
            if error_text:
                last_line = next((line.strip() for line in reversed(error_text.splitlines()) if line.strip()), "")
                error_message = last_line[:1000]
                first = error_text.splitlines()
                for line in reversed(first):
                    stripped = line.strip()
                    if stripped.startswith("E   "):
                        error_type = stripped[4:].split(":", 1)[0].split("(", 1)[0].strip() or None
                        break
            attempts.append(ExecutionAttempt(
                nodeid=nodeid,
                run_index=run_index,
                status=status,
                duration_seconds=sum(phase.duration_seconds for phase in phases),
                phases=phases,
                error_type=error_type,
                error_message=error_message,
                stacktrace=error_text[-12000:] if error_text else None,
                random_seed=random_seed,
            ))
        return attempts
