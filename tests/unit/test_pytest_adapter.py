import json
from pathlib import Path

from runvariance.adapters.pytest.adapter import PytestAdapter
from runvariance.core.enums import AttemptStatus


def test_parse_events_groups_phases(tmp_path: Path) -> None:
    event_file = tmp_path / "events.jsonl"
    records = [
        {"nodeid": "tests/test_x.py::test_x", "when": "setup", "outcome": "passed", "duration": 0.01},
        {"nodeid": "tests/test_x.py::test_x", "when": "call", "outcome": "failed", "duration": 0.02,
         "longrepr": "AssertionError: expected"},
        {"nodeid": "tests/test_x.py::test_x", "when": "teardown", "outcome": "passed", "duration": 0.01},
    ]
    event_file.write_text("".join(json.dumps(item) + "\n" for item in records), encoding="utf-8")
    parsed = PytestAdapter().parse_events(event_file, 1)
    assert len(parsed) == 1
    assert parsed[0].status == AttemptStatus.FAILED
    assert len(parsed[0].phases) == 3


def test_parse_events_skips_corrupt_lines_and_keeps_following_events(tmp_path: Path) -> None:
    import json

    from runvariance.adapters.pytest.adapter import PytestAdapter

    event_file = tmp_path / "events.jsonl"
    records = [
        {"nodeid": "tests/test_sample.py::test_one", "when": "setup", "outcome": "passed", "duration": 0.01},
        {"nodeid": "tests/test_sample.py::test_one", "when": "call", "outcome": "passed", "duration": 0.02},
    ]
    event_file.write_text(
        json.dumps(records[0]) + "\n{invalid json\n" + json.dumps(records[1]) + "\n",
        encoding="utf-8",
    )

    attempts = PytestAdapter().parse_events(event_file, run_index=1)

    assert len(attempts) == 1
    assert attempts[0].nodeid == records[0]["nodeid"]
    assert [phase.phase for phase in attempts[0].phases] == ["setup", "call"]


def test_parse_events_sanitizes_non_finite_durations_and_untrusted_error_values(tmp_path: Path) -> None:
    import json

    from runvariance.adapters.pytest.adapter import PytestAdapter

    event_file = tmp_path / "events.jsonl"
    event_file.write_text(
        json.dumps({
            "nodeid": "tests/test_sample.py::test_one",
            "when": "call",
            "outcome": "passed",
            "duration": float("inf"),
            "longrepr": {"unexpected": "object"},
        }) + "\n",
        encoding="utf-8",
    )

    attempts = PytestAdapter().parse_events(event_file, run_index=1)

    assert len(attempts) == 1
    assert attempts[0].duration_seconds == 0.0
    assert attempts[0].phases[0].error_text is None
