"""Deterministic simulated third-party service instability."""

import os


def test_depends_on_service() -> None:
    service_enabled = os.environ.get("FLAKESCOPE_EXTERNAL_SERVICE", "1") != "0"
    run_index = int(os.environ.get("FLAKESCOPE_RUN_INDEX", "1"))
    # Simulate intermittent availability so the ground truth is genuinely flaky.
    assert service_enabled or run_index % 2 == 0, "simulated external service is unavailable"
