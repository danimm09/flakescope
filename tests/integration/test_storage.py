from pathlib import Path

from runvariance.analysis.detector import analyze_attempts
from runvariance.core.enums import AttemptStatus
from runvariance.core.models import AnalysisSession, ExecutionAttempt, PhaseResult, utc_now
from runvariance.storage.database import Database


def test_session_round_trip(tmp_path: Path) -> None:
    attempts = [
        ExecutionAttempt("tests/test_a.py::test_a", i, AttemptStatus.PASSED, 0.1,
                         phases=[PhaseResult("call", "passed", 0.1)]) for i in range(1, 6)
    ]
    analyses = analyze_attempts(attempts, minimum_runs=5, runs_completed=6)
    session = AnalysisSession("abc123", "demo", str(tmp_path), utc_now(), utc_now(), 6,
                              "3.12", "8.0", "test-platform", "completed", analyses, [], runs_completed=6)
    db_path = tmp_path / "history.db"
    with Database(db_path) as database:
        database.save_session(session)
        stored = database.get_session("abc123")
        rows = database.get_results("abc123")
    assert stored is not None
    assert stored["project_name"] == "demo"
    assert stored["runs_completed"] == 6
    assert len(rows) == 1
    assert rows[0]["status"] == "STABLE_PASS"
    assert len(rows[0]["attempt_results"]) == 5
    assert rows[0]["not_observed"] == 1
    assert rows[0]["phase_duration_stats"]["call"]["count"] == 5


def test_random_order_metadata_round_trips(tmp_path: Path) -> None:
    attempts = [
        ExecutionAttempt("tests/test_a.py::test_a", i, AttemptStatus.PASSED, 0.1, random_seed=900 + i)
        for i in range(1, 4)
    ]
    analyses = analyze_attempts(attempts, minimum_runs=2)
    session = AnalysisSession(
        "seeded1", "seeded", str(tmp_path), utc_now(), utc_now(), 3,
        "3.13", "9.0", "test-platform", "completed", analyses, [],
        random_order=True, seed=900, source_revision="abc123def",
    )
    with Database(tmp_path / "seeded.db") as database:
        database.save_session(session)
        stored = database.get_session("seeded1")
        rows = database.get_results("seeded1")
    assert stored is not None
    assert stored["random_order"] == 1
    assert stored["seed"] == 900
    assert stored["source_revision"] == "abc123def"
    assert stored["execution_source"] == "pytest"
    assert [item["random_seed"] for item in rows[0]["attempt_results"]] == [901, 902, 903]


def test_schema_v1_database_is_migrated(tmp_path: Path) -> None:
    import sqlite3

    path = tmp_path / "legacy.db"
    connection = sqlite3.connect(path)
    connection.executescript("""
        CREATE TABLE metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL);
        INSERT INTO metadata(key, value) VALUES ('schema_version', '1');
        CREATE TABLE sessions (
            session_id TEXT PRIMARY KEY, project_name TEXT NOT NULL, project_path TEXT NOT NULL,
            started_at TEXT NOT NULL, completed_at TEXT, runs_requested INTEGER NOT NULL,
            python_version TEXT NOT NULL, pytest_version TEXT, platform TEXT NOT NULL,
            status TEXT NOT NULL, run_errors_json TEXT NOT NULL DEFAULT '[]'
        );
    """)
    connection.close()

    with Database(path) as database:
        columns = {row["name"] for row in database.connection.execute("PRAGMA table_info(sessions)")}
        version_row = database.connection.execute("SELECT value FROM metadata WHERE key='schema_version'").fetchone()
    assert "random_order" in columns
    assert "seed" in columns
    assert "execution_source" in columns
    assert "runs_completed" in columns
    assert version_row["value"] == "6"
