"""Deterministic runtime variation without outcome instability."""

import os
import time


def _run_index() -> int:
    return int(os.environ.get("RUNVARIANCE_RUN_INDEX", "1"))


def test_fast_path() -> None:
    time.sleep(0.004 + (_run_index() % 5) * 0.006)


def test_slow_path() -> None:
    time.sleep(0.025 + (_run_index() % 5) * 0.025)
