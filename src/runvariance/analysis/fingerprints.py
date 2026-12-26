"""Reliability fingerprints: deterministic, explainable failure-pattern clustering.

Groups tests that share similar failure signatures so investigators can see
whether an infrastructure problem, a flaky dependency, or a shared-state bug
is affecting multiple tests at once — instead of looking at each flaky test
in isolation.

All algorithms are deterministic and explainable: no model training, no
probabilistic clustering, no external AI dependency. Two failures belong to
the same fingerprint when they share the same error type, failure category,
execution phase, and a normalized error signature.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from typing import Any

from runvariance.analysis.classifier import classify_failure
from runvariance.core.models import ExecutionAttempt, TestAnalysis

_NORMALIZERS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"0x[0-9a-fA-F]+"), "<ADDR>"),
    (re.compile(r"\b\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:?\d{2})?\b"), "<TS>"),
    (re.compile(r"\b\d+\.\d+\b"), "<NUM>"),
    (re.compile(r"\b\d{5,}\b"), "<INT>"),
    (re.compile(r"\b\d{1,4}\b"), "<INT>"),
    (re.compile(r"[A-Za-z]:[\\/][^\s\"'<>]*|[\\/](?:[^\s\"'<>]+[\\/])+[^\s\"'<>]*"), "<PATH>"),
    (re.compile(r'"[^"]*"'), "<STR>"),
    (re.compile(r"'[^']*'"), "<STR>"),
]


def normalize_error_text(text: str | None) -> str | None:
    """Return a deterministic normalization of an error message / stacktrace."""
    if text is None:
        return None
    normalized = text
    for pattern, replacement in _NORMALIZERS:
        normalized = pattern.sub(replacement, normalized)
    normalized = re.sub(r"\s+", " ", normalized).strip()
    return normalized or None


def _fingerprint_id(error_type: str | None, category: str | None, phase: str | None, signature: str) -> str:
    material = "|".join(
        [str(error_type or ""), str(category or ""), str(phase or ""), signature]
    )
    return hashlib.sha256(material.encode("utf-8")).hexdigest()[:12]


def _attempt_fingerprint(attempt: ExecutionAttempt) -> tuple[str, dict[str, Any]] | None:
    if attempt.status.value not in {"FAILED", "TIMEOUT", "ERROR"}:
        return None
    category, explanation = classify_failure(attempt)
    error_text = "\n".join(phase.error_text or "" for phase in attempt.phases if phase.error_text)
    phase = attempt.phases[-1].phase if attempt.phases else "total"
    for phase_result in reversed(attempt.phases):
        if phase_result.error_text:
            phase = phase_result.phase
            break
    normalized = normalize_error_text(attempt.error_message or error_text or explanation)
    signature = normalized or attempt.error_type or category or "unknown"
    fingerprint_id = _fingerprint_id(attempt.error_type, category, phase, signature)
    details = {
        "error_type": attempt.error_type,
        "category": category,
        "phase": phase,
        "normalized_message": normalized,
        "raw_error_message": attempt.error_message,
        "stacktrace": attempt.stacktrace,
        "run_index": attempt.run_index,
        "random_seed": attempt.random_seed,
    }
    return fingerprint_id, details

@dataclass(slots=True)
class FailureFingerprint:
    """One cluster of tests sharing a reproducible failure pattern."""

    fingerprint_id: str
    signature: str
    error_type: str | None
    category: str | None
    phase: str | None
    normalized_message: str | None
    test_count: int
    attempt_count: int
    tests: list[str] = field(default_factory=list)
    runs: list[int] = field(default_factory=list)
    environments: dict[str, list[str]] = field(default_factory=dict)
    first_seen: str | None = None
    last_seen: str | None = None
    example_stacktrace: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "fingerprint_id": self.fingerprint_id,
            "signature": self.signature,
            "error_type": self.error_type,
            "category": self.category,
            "phase": self.phase,
            "normalized_message": self.normalized_message,
            "test_count": self.test_count,
            "attempt_count": self.attempt_count,
            "tests": sorted(self.tests),
            "runs": sorted(self.runs),
            "environments": self.environments,
            "first_seen": self.first_seen,
            "last_seen": self.last_seen,
            "example_stacktrace": self.example_stacktrace,
        }


def extract_fingerprints(
    tests: list[TestAnalysis],
    *,
    session_platform: str | None = None,
    session_python_version: str | None = None,
    session_source_revision: str | None = None,
    session_started_at: str | None = None,
) -> list[FailureFingerprint]:
    """Cluster failing attempts across tests into reliability fingerprints."""
    clusters: dict[str, dict[str, Any]] = {}

    for test in tests:
        for attempt in test.attempt_results:
            extracted = _attempt_fingerprint(attempt)
            if extracted is None:
                continue
            fingerprint_id, details = extracted
            cluster = clusters.get(fingerprint_id)
            if cluster is None:
                cluster = {
                    "fingerprint_id": fingerprint_id,
                    "signature": details["normalized_message"]
                    or details["error_type"]
                    or details["category"]
                    or "unknown",
                    "error_type": details["error_type"],
                    "category": details["category"],
                    "phase": details["phase"],
                    "normalized_message": details["normalized_message"],
                    "test_count": 0,
                    "attempt_count": 0,
                    "tests": set(),
                    "runs": set(),
                    "environments": {},
                    "first_seen": None,
                    "last_seen": None,
                    "example_stacktrace": None,
                }
                clusters[fingerprint_id] = cluster
            cluster["attempt_count"] += 1
            cluster["tests"].add(test.nodeid)
            cluster["runs"].add(attempt.run_index)
            if details["stacktrace"] and not cluster["example_stacktrace"]:
                cluster["example_stacktrace"] = details["stacktrace"]
            if session_started_at:
                if cluster["first_seen"] is None or session_started_at < cluster["first_seen"]:
                    cluster["first_seen"] = session_started_at
                if cluster["last_seen"] is None or session_started_at > cluster["last_seen"]:
                    cluster["last_seen"] = session_started_at
            env_key = "|".join(
                [
                    str(session_platform or ""),
                    str(session_python_version or ""),
                    str(session_source_revision or ""),
                ]
            )
            cluster.setdefault("environments", {})
            cluster["environments"].setdefault(env_key, [])
            if test.nodeid not in cluster["environments"][env_key]:
                cluster["environments"][env_key].append(test.nodeid)

    fingerprints: list[FailureFingerprint] = []
    for cluster in clusters.values():
        cluster["test_count"] = len(cluster["tests"])
        fingerprints.append(
            FailureFingerprint(
                fingerprint_id=cluster["fingerprint_id"],
                signature=cluster["signature"],
                error_type=cluster["error_type"],
                category=cluster["category"],
                phase=cluster["phase"],
                normalized_message=cluster["normalized_message"],
                test_count=cluster["test_count"],
                attempt_count=cluster["attempt_count"],
                tests=sorted(cluster["tests"]),
                runs=sorted(cluster["runs"]),
                environments=cluster["environments"],
                first_seen=cluster["first_seen"],
                last_seen=cluster["last_seen"],
                example_stacktrace=cluster["example_stacktrace"],
            )
        )
    fingerprints.sort(key=lambda item: (-item.attempt_count, -item.test_count, item.fingerprint_id))
    return fingerprints


def flake_score(
    tests: list[TestAnalysis],
    *,
    total_tests: int | None = None,
) -> float:
    """Return a 0–100 reliability score for a session.

    Lower is better: 100 means every test is stable and every run is fast and
    consistent; 0 means the suite is dominated by flaky/failing tests with
    highly variable runtimes.

    The score combines:

    - outcome instability (share of FLAKY / STABLE_FAIL tests),
    - collection gaps (tests not observed in every completed run),
    - runtime variability (median coefficient of variation).
    """
    if not tests:
        return 100.0

    total = total_tests or len(tests)
    if total <= 0:
        return 100.0

    flaky = sum(1 for t in tests if t.status.value == "FLAKY")
    stable_fail = sum(1 for t in tests if t.status.value == "STABLE_FAIL")
    gaps = sum(1 for t in tests if t.not_observed > 0)

    cv_values = [
        t.duration_cv
        for t in tests
        if t.duration_cv is not None and t.duration_cv >= 0
    ]
    median_cv = 0.0
    if cv_values:
        ordered = sorted(cv_values)
        mid = len(ordered) // 2
        median_cv = (
            ordered[mid]
            if len(ordered) % 2 == 1
            else (ordered[mid - 1] + ordered[mid]) / 2.0
        )

    outcome_penalty = (flaky + stable_fail) / total * 40.0
    gap_penalty = gaps / total * 30.0
    cv_penalty = min(median_cv * 100.0, 30.0)

    score = 100.0 - outcome_penalty - gap_penalty - cv_penalty
    return max(0.0, min(100.0, round(score, 2)))
