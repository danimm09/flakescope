"""Externally dependent tests for the public benchmark.

The test fails when RUNVARIANCE_EXTERNAL_SERVICE=0, simulating a third-party
service being unavailable. With the service "up" (default) it passes; with it
"down" every run fails, exercising STABLE_FAIL / flaky boundary behaviour.
"""

import os


def test_depends_on_service() -> None:
    service_up = os.environ.get("RUNVARIANCE_EXTERNAL_SERVICE", "1") != "0"
    assert service_up, "external service is unavailable"
