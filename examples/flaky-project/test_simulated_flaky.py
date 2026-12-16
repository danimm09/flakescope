"""Deterministic flaky-test fixture for demonstrating RunVariance.

This deliberately alternates outcomes based on RUNVARIANCE_RUN_INDEX. It is not
random and is not intended to represent a production test pattern.
"""

import os


def test_deterministically_alternating() -> None:
    run_index = int(os.environ.get("RUNVARIANCE_RUN_INDEX", "1"))
    assert run_index % 2 == 0, "Demonstration failure on odd-numbered RunVariance runs"
