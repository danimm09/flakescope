from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

from runvariance.core.exceptions import StorageError
from runvariance.core.models import AnalysisSession

SCHEMA_VERSION = 6


class Database:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        try:
            self.connection = sqlite3.connect(path)
            self.connection.row_factory = sqlite3.Row
            self.connection.execute("PRAGMA foreign_keys = ON")
            self.connection.execute("PRAGMA journal_mode = WAL")
            self._initialize()
        except sqlite3.Error as exc:
            raise StorageError(f"Could not initialize database {path}: {exc}") from exc

    def _initialize(self) -> None:
        self.connection.executescript("""
            CREATE TABLE IF NOT EXISTS metadata (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS sessions (
                session_id TEXT PRIMARY KEY,
                project_name TEXT NOT NULL,
                project_path TEXT NOT NULL,
                started_at TEXT NOT NULL,
                completed_at TEXT,
                runs_requested INTEGER NOT NULL,
                python_version TEXT NOT NULL,
                pytest_version TEXT,
                platform TEXT NOT NULL,
                status TEXT NOT NULL,
                run_errors_json TEXT NOT NULL DEFAULT '[]',
                random_order INTEGER NOT NULL DEFAULT 0,
                seed INTEGER,
                source_revision TEXT,
                execution_source TEXT NOT NULL DEFAULT 'pytest',
                runs_completed INTEGER
            );
            CREATE TABLE IF NOT EXISTS test_results (
                session_id TEXT NOT NULL REFERENCES sessions(session_id) ON DELETE CASCADE,
                nodeid TEXT NOT NULL,
                status TEXT NOT NULL,
                attempts INTEGER NOT NULL,
                passed INTEGER NOT NULL,
                failed INTEGER NOT NULL,
                skipped INTEGER NOT NULL,
                errors INTEGER NOT NULL,
                failure_rate REAL,
                pass_rate REAL,
                transitions INTEGER NOT NULL,
                average_duration REAL,
                median_duration REAL,
                duration_stddev REAL,
                evidence_level TEXT NOT NULL,
                ci_low REAL,
                ci_high REAL,
                observed_runs INTEGER NOT NULL DEFAULT 0,
                not_observed INTEGER NOT NULL DEFAULT 0,
                duration_p95 REAL,
                duration_mad REAL,
                duration_cv REAL,
                phase_duration_stats_json TEXT NOT NULL DEFAULT '{}',
                PRIMARY KEY (session_id, nodeid)
            );
            CREATE TABLE IF NOT EXISTS attempts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                nodeid TEXT NOT NULL,
                run_index INTEGER NOT NULL,
                status TEXT NOT NULL,
                duration_seconds REAL NOT NULL,
                details_json TEXT NOT NULL,
                UNIQUE (session_id, nodeid, run_index),
                FOREIGN KEY (session_id, nodeid) REFERENCES test_results(session_id, nodeid) ON DELETE CASCADE
            );
            CREATE INDEX IF NOT EXISTS idx_sessions_started ON sessions(started_at DESC);
            CREATE INDEX IF NOT EXISTS idx_results_status ON test_results(status);
            CREATE INDEX IF NOT EXISTS idx_attempts_nodeid ON attempts(nodeid);
            CREATE INDEX IF NOT EXISTS idx_attempts_session_node_run ON attempts(session_id, nodeid, run_index);
        """)
        row = self.connection.execute("SELECT value FROM metadata WHERE key='schema_version'").fetchone()
        if row is not None and int(row["value"]) > SCHEMA_VERSION:
            raise StorageError("Database schema is newer than this FlakeScope version.")

        # Forward-only, additive migrations keep existing local history usable.
        session_columns = {item["name"] for item in self.connection.execute("PRAGMA table_info(sessions)")}
        if "random_order" not in session_columns:
            self.connection.execute("ALTER TABLE sessions ADD COLUMN random_order INTEGER NOT NULL DEFAULT 0")
        if "seed" not in session_columns:
            self.connection.execute("ALTER TABLE sessions ADD COLUMN seed INTEGER")
        if "source_revision" not in session_columns:
            self.connection.execute("ALTER TABLE sessions ADD COLUMN source_revision TEXT")
        if "execution_source" not in session_columns:
            self.connection.execute("ALTER TABLE sessions ADD COLUMN execution_source TEXT NOT NULL DEFAULT 'pytest'")
        if "runs_completed" not in session_columns:
            self.connection.execute("ALTER TABLE sessions ADD COLUMN runs_completed INTEGER")

        result_columns = {item["name"] for item in self.connection.execute("PRAGMA table_info(test_results)")}
        result_migrations = {
            "observed_runs": "INTEGER NOT NULL DEFAULT 0",
            "not_observed": "INTEGER NOT NULL DEFAULT 0",
            "median_duration": "REAL",
            "duration_p95": "REAL",
            "duration_mad": "REAL",
            "duration_cv": "REAL",
            "phase_duration_stats_json": "TEXT NOT NULL DEFAULT '{}'",
        }
        for column, definition in result_migrations.items():
            if column not in result_columns:
                self.connection.execute(f"ALTER TABLE test_results ADD COLUMN {column} {definition}")
        if row is None:
            self.connection.execute("INSERT INTO metadata(key, value) VALUES('schema_version', ?)", (str(SCHEMA_VERSION),))
        else:
            self.connection.execute("UPDATE metadata SET value = ? WHERE key='schema_version'", (str(SCHEMA_VERSION),))
        self.connection.commit()

    def save_session(self, session: AnalysisSession) -> None:
        try:
            with self.connection:
                self.connection.execute(
                    """INSERT INTO sessions (session_id, project_name, project_path, started_at, completed_at,
                       runs_requested, python_version, pytest_version, platform, status, run_errors_json, random_order, seed, source_revision, execution_source, runs_completed)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (session.session_id, session.project_name, session.project_path, session.started_at,
                     session.completed_at, session.runs_requested, session.python_version,
                     session.pytest_version, session.platform, session.status,
                     json.dumps([error.__dict__ if hasattr(error, "__dict__") else {
                         "run_index": error.run_index, "kind": error.kind, "message": error.message,
                         "return_code": error.return_code} for error in session.run_errors]),
                     int(session.random_order), session.seed, session.source_revision, session.execution_source, session.runs_completed),
                )
                for test in session.test_analyses:
                    self.connection.execute(
                        """INSERT INTO test_results (
                            session_id, nodeid, status, attempts, passed, failed, skipped, errors,
                            failure_rate, pass_rate, transitions, average_duration, median_duration, duration_stddev,
                            evidence_level, ci_low, ci_high, observed_runs, not_observed,
                            duration_p95, duration_mad, duration_cv, phase_duration_stats_json
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                        (session.session_id, test.nodeid, test.status.value, test.attempts, test.passed,
                         test.failed, test.skipped, test.error, test.failure_rate, test.pass_rate,
                         test.transitions, test.average_duration, test.median_duration, test.duration_stddev,
                         test.evidence_level.value, test.failure_rate_ci_low, test.failure_rate_ci_high,
                         test.observed_runs, test.not_observed, test.duration_p95, test.duration_mad,
                         test.duration_cv, json.dumps(test.phase_duration_stats)),
                    )
                    for attempt in test.attempt_results:
                        self.connection.execute(
                            """INSERT INTO attempts(session_id, nodeid, run_index, status, duration_seconds, details_json)
                               VALUES (?, ?, ?, ?, ?, ?)""",
                            (session.session_id, attempt.nodeid, attempt.run_index, attempt.status.value,
                             attempt.duration_seconds, json.dumps(attempt.to_dict(), ensure_ascii=False)),
                        )
        except sqlite3.Error as exc:
            raise StorageError(f"Could not save analysis session: {exc}") from exc

    def list_sessions(self, limit: int = 20) -> list[dict[str, Any]]:
        rows = self.connection.execute(
            "SELECT session_id, project_name, started_at, completed_at, status, runs_requested, runs_completed, source_revision, execution_source FROM sessions ORDER BY started_at DESC, rowid DESC LIMIT ?",
            (limit,),
        ).fetchall()
        return [dict(row) for row in rows]

    def get_session(self, session_id: str) -> dict[str, Any] | None:
        row = self.connection.execute("SELECT * FROM sessions WHERE session_id = ?", (session_id,)).fetchone()
        return dict(row) if row else None

    def get_results(self, session_id: str) -> list[dict[str, Any]]:
        rows = self.connection.execute(
            "SELECT * FROM test_results WHERE session_id = ? ORDER BY nodeid", (session_id,)
        ).fetchall()
        # Fetch all attempts in one indexed query instead of issuing one query
        # per test result (the former N+1 pattern became expensive on histories
        # with thousands of distinct test IDs).
        attempt_rows = self.connection.execute(
            "SELECT nodeid, details_json FROM attempts WHERE session_id = ? ORDER BY nodeid, run_index",
            (session_id,),
        ).fetchall()
        attempts_by_node: dict[str, list[dict[str, Any]]] = {}
        for attempt in attempt_rows:
            attempts_by_node.setdefault(attempt["nodeid"], []).append(json.loads(attempt["details_json"]))

        results: list[dict[str, Any]] = []
        for row in rows:
            item = dict(row)
            item["attempt_results"] = attempts_by_node.get(row["nodeid"], [])
            item["phase_duration_stats"] = json.loads(item.get("phase_duration_stats_json") or "{}")
            results.append(item)
        return results


    def sessions_to_prune(self, keep_last: int = 100) -> list[str]:
        """Return session IDs older than the newest ``keep_last`` sessions."""
        if keep_last < 0:
            raise ValueError("keep_last must be non-negative")
        rows = self.connection.execute(
            "SELECT session_id FROM sessions ORDER BY started_at DESC, rowid DESC LIMIT -1 OFFSET ?",
            (keep_last,),
        ).fetchall()
        return [str(row["session_id"]) for row in rows]

    def delete_sessions(self, session_ids: list[str]) -> int:
        """Delete selected sessions and their dependent rows in one transaction."""
        if not session_ids:
            return 0
        try:
            with self.connection:
                cursor = self.connection.executemany(
                    "DELETE FROM sessions WHERE session_id = ?",
                    [(session_id,) for session_id in session_ids],
                )
            return max(0, cursor.rowcount)
        except sqlite3.Error as exc:
            raise StorageError(f"Could not prune analysis history: {exc}") from exc

    def vacuum(self) -> None:
        """Compact the SQLite file. This can take time and briefly lock the DB."""
        try:
            self.connection.execute("VACUUM")
        except sqlite3.Error as exc:
            raise StorageError(f"Could not compact analysis history: {exc}") from exc

    def close(self) -> None:
        self.connection.close()

    def __enter__(self) -> "Database":
        return self

    def __exit__(self, *_: object) -> None:
        self.close()
