"""Deterministic flaky-test fixture for the public benchmark.

Alternates outcome based on FLAKESCOPE_RUN_INDEX so FlakeScope observes both
PASS and FAIL across repetitions and classifies the test as FLAKY.
"""

import os


def test_deterministically_alternating() -> None:
    run_index = int(os.environ.get("FLAKESCOPE_RUN_INDEX", "1"))
    assert run_index % 2 == 0, "Benchmark flaky failure on odd-numbered runs"
