from __future__ import annotations

import random

from flakescope.pytest_plugin import pytest_collection_modifyitems


def test_collection_order_shuffle_is_repeatable(monkeypatch) -> None:
    original = list("abcdefg")
    monkeypatch.setenv("FLAKESCOPE_RANDOM_ORDER", "1")
    monkeypatch.setenv("FLAKESCOPE_RANDOM_SEED", "1234")

    first = original.copy()
    second = original.copy()
    pytest_collection_modifyitems(None, None, first)
    pytest_collection_modifyitems(None, None, second)

    expected = original.copy()
    random.Random(1234).shuffle(expected)
    assert first == second == expected
    assert first != original


def test_collection_order_is_unchanged_when_disabled(monkeypatch) -> None:
    original = list("abcde")
    monkeypatch.delenv("FLAKESCOPE_RANDOM_ORDER", raising=False)
    monkeypatch.setenv("FLAKESCOPE_RANDOM_SEED", "1234")
    shuffled = original.copy()
    pytest_collection_modifyitems(None, None, shuffled)
    assert shuffled == original


def test_runner_gives_guidance_when_pytest_is_missing(tmp_path, monkeypatch) -> None:
    from flakescope.core.exceptions import ExecutionError
    from flakescope.execution.runner import ExecutionRunner

    monkeypatch.setattr("flakescope.execution.interpreter._has_pytest", lambda *_: False)
    runner = ExecutionRunner(tmp_path)
    try:
        runner.run(["tests"], 1, 2, "demo")
    except ExecutionError as exc:
        assert "flakescope import" in str(exc)
        assert "--python PATH" in str(exc)
    else:
        raise AssertionError("Expected a helpful missing-pytest error")
