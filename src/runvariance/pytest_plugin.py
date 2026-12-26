"""Minimal pytest plugin that emits privacy-conscious JSONL phase events."""

from __future__ import annotations

import json
import os
import random
from pathlib import Path
from threading import Lock
from typing import Any

import pytest

_OUTPUT_PATH = os.environ.get("RUNVARIANCE_EVENTS_FILE")
_LOCK = Lock()


def _events_path() -> Path | None:
    """Resolve the JSONL events file for the current pytest process.

    Under ``pytest-xdist`` each worker is a separate OS process that shares the
    same ``RUNVARIANCE_EVENTS_FILE`` environment variable. A :mod:`threading`
    lock only serializes writers inside one process, so workers would corrupt a
    single shared file. Each worker therefore appends to its own file named
    ``events.<worker-id>.jsonl`` next to the configured path; the parent
    RunVariance process combines all of them after every repetition.
    """
    if not _OUTPUT_PATH:
        return None
    base = Path(_OUTPUT_PATH)
    worker = os.environ.get("PYTEST_XDIST_WORKER")
    if worker:
        return base.with_name(f"{base.stem}.{worker}{base.suffix}")
    return base


def pytest_runtest_logreport(report: Any) -> None:
    path = _events_path()
    if not path:
        return
    record = {
        "nodeid": str(report.nodeid),
        "when": str(report.when),
        "outcome": str(report.outcome),
        "duration": float(getattr(report, "duration", 0.0) or 0.0),
        "longrepr": str(getattr(report, "longreprtext", ""))[:20000] if report.failed else None,
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    with _LOCK:
        with path.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(record, ensure_ascii=False) + "\n")


@pytest.hookimpl(trylast=True)
def pytest_collection_modifyitems(session: Any, config: Any, items: list[Any]) -> None:
    """Optionally shuffle test order with a reproducible per-run seed.

    This is deliberately opt-in: changing test order can expose order-dependent
    state leaks, but it can also change the behaviour of suites that rely on
    ordering. The seed is supplied by the parent RunVariance process.
    """
    if os.environ.get("RUNVARIANCE_RANDOM_ORDER") != "1":
        return
    raw_seed = os.environ.get("RUNVARIANCE_RANDOM_SEED")
    if raw_seed is None:
        return
    try:
        seed = int(raw_seed)
    except ValueError:
        return
    random.Random(seed).shuffle(items)
