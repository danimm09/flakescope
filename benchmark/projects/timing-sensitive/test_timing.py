"""Timing-sensitive tests for the public benchmark.

Tests always pass but introduce variable sleeps so RunVariance observes a high
runtime coefficient of variation (CV). This validates runtime-variance reporting
without outcome flakiness.
"""

import time


def test_fast_path() -> None:
    time.sleep(0.01)


def test_slow_path() -> None:
    time.sleep(0.05)
