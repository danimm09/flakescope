"""Run the RunVariance public benchmark corpus.

Executes RunVariance against every project in ``benchmark/ground_truth.json``,
compares the observed classification against ground-truth labels, and writes a
machine-readable result file to ``benchmark/results/``.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

try:  # Unix-only peak-RSS accounting; unavailable on Windows.
    import resource  # type: ignore[import-not-found]
except Exception:  # pragma: no cover - Windows / non-Unix
    resource = None  # type: ignore[assignment]

ROOT = Path(__file__).resolve().parents[1]
GROUND_TRUTH = ROOT / "benchmark" / "ground_truth.json"
RESULTS_DIR = ROOT / "benchmark" / "results"
REPORTS_DIR = ROOT / "runvariance-reports"


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _peak_rss_kb() -> int | None:
    """Best-effort peak resident set size of child processes (Unix only)."""
    if resource is None:
        return None
    try:
        return resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
    except Exception:
        return None


def _run_command(
    command: list[str],
    *,
    cwd: Path,
    env: dict[str, str] | None = None,
    timeout: float = 300.0,
) -> tuple[int, float, int | None]:
    """Run a command and return (returncode, seconds, peak_rss_kb)."""
    merged_env = os.environ.copy()
    if env:
        merged_env.update(env)

    rss_before = _peak_rss_kb()
    started = time.monotonic()
    try:
        completed = subprocess.run(
            command,
            cwd=os.fsdecode(cwd),
            env=merged_env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=timeout,
        )
    except (subprocess.TimeoutExpired, OSError) as exc:
        if isinstance(exc, subprocess.TimeoutExpired):
            return -1, time.monotonic() - started, _peak_rss_kb()
        # OSError (e.g. invalid cwd on Windows) — treat as a failed run.
        return -1, time.monotonic() - started, _peak_rss_kb()
    elapsed = time.monotonic() - started
    rss_after = _peak_rss_kb()
    peak = None
    if rss_after is not None and rss_before is not None:
        peak = max(0, rss_after - rss_before)
    return completed.returncode, elapsed, peak


def _baseline_pytest(
    project_dir: Path,
    *,
    test_paths: list[str] | None = None,
    runs: int = 5,
) -> float:
    """Wall-clock seconds to run pytest directly ``runs`` times (baseline)."""
    command = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"]
    if test_paths:
        command.extend(test_paths)
    else:
        command.append(str(project_dir))

    total = 0.0
    for _ in range(runs):
        _, elapsed, _ = _run_command(command, cwd=project_dir, timeout=300.0)
        total += elapsed
    return total


def _latest_json_report() -> Path | None:
    if not REPORTS_DIR.is_dir():
        return None
    reports = sorted(REPORTS_DIR.glob("report-*.json"), key=lambda p: p.stat().st_mtime)
    return reports[-1] if reports else None


def _nodeid_short(nodeid: str) -> str:
    """Return the filename::test_name portion of a pytest nodeid.

    RunVariance reports full paths (tests/test_stable.py::test_addition) while
    ground truth uses short forms (test_stable.py::test_addition). Normalize so
    matching works across environments.
    """
    if "::" in nodeid:
        path_part, test_part = nodeid.rsplit("::", 1)
        filename = path_part.split("\\")[-1].split("/")[-1]
        return f"{filename}::{test_part}"
    return nodeid


def _load_report_tests(report_path: Path) -> dict[str, str]:
    """Return {nodeid: status} from a RunVariance JSON report."""
    try:
        data = json.loads(report_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    observed: dict[str, str] = {}
    for row in data.get("tests", []):
        nodeid = row.get("nodeid")
        status = row.get("status")
        if nodeid and status:
            observed[_nodeid_short(str(nodeid))] = str(status)
    return observed

def _evaluate_project(
    name: str,
    spec: dict[str, Any],
    runvariance_version: str,
) -> dict[str, Any]:
    project_dir = ROOT / spec["directory"]
    command = list(spec["command"])
    env = spec.get("env", {})
    runs = int(spec.get("runs", 5))

    # --- Run with RunVariance -------------------------------------------------
    rv_start = time.monotonic()
    # Clean previous reports so _latest_json_report() returns this project's report.
    if REPORTS_DIR.is_dir():
        for old_report in REPORTS_DIR.glob("report-*.json"):
            old_report.unlink()
    for old_report in REPORTS_DIR.glob("report-*.html"):
        old_report.unlink()
    # Run from the project directory so pytest node IDs match ground truth.
    # Pass "--report-dir" so the JSON report lands in ROOT/runvariance-reports/
    # regardless of the project cwd.
    rv_command = list(command) + ["."]
    report_dir_arg = ["--report-dir", str(REPORTS_DIR)]
    # Insert report-dir before the target "." so argument order is preserved.
    insert_pos = len(rv_command)
    rv_command = rv_command[:insert_pos] + report_dir_arg + rv_command[insert_pos:]
    returncode, elapsed, peak_rss = _run_command(
        rv_command,
        cwd=project_dir,
        env=env or None,
    )
    rv_elapsed = time.monotonic() - rv_start

    report_path = _latest_json_report()
    observed = _load_report_tests(report_path) if report_path else {}

    # --- Baseline: plain pytest without RunVariance ---------------------------
    test_paths = [str(p) for p in project_dir.rglob("test_*.py")]
    baseline_elapsed = _baseline_pytest(project_dir, test_paths=test_paths, runs=runs)
    overhead = (rv_elapsed / baseline_elapsed) if baseline_elapsed > 0 else None

    # --- Compare against ground truth ----------------------------------------
    expected: dict[str, str] = spec.get("tests", {})
    tp = fp = fn = tn = 0
    per_test: dict[str, dict[str, str]] = {}

    flaky_expected = {n for n, s in expected.items() if s == "FLAKY"}
    not_flaky_expected = {n for n, s in expected.items() if s != "FLAKY"}

    for nodeid in sorted(set(expected) | set(observed)):
        exp = expected.get(nodeid)
        obs = observed.get(nodeid)
        exp_flaky = exp == "FLAKY"
        obs_flaky = obs == "FLAKY"
        if exp_flaky and obs_flaky:
            tp += 1
            bucket = "tp"
        elif exp_flaky and not obs_flaky:
            fn += 1
            bucket = "fn"
        elif not exp_flaky and obs_flaky:
            fp += 1
            bucket = "fp"
        else:
            tn += 1
            bucket = "tn"
        per_test[nodeid] = {
            "expected": exp,
            "observed": obs,
            "match": exp == obs,
            "bucket": bucket,
        }

    precision = tp / (tp + fp) if (tp + fp) > 0 else None
    recall = tp / (tp + fn) if (tp + fn) > 0 else None
    fpr = fp / (fp + tn) if (fp + tn) > 0 else None

    return {
        "name": name,
        "project_directory": str(spec["directory"]),
        "command": command,
        "env": env,
        "runs": runs,
        "minimum_runs": spec.get("minimum_runs"),
        "returncode": returncode,
        "runvariance_wall_seconds": round(rv_elapsed, 4),
        "baseline_pytest_wall_seconds": round(baseline_elapsed, 4),
        "execution_overhead": round(overhead, 4) if overhead is not None else None,
        "peak_rss_kb": peak_rss,
        "report_path": str(report_path) if report_path else None,
        "expected_summary": spec.get("expected_summary", {}),
        "per_test": per_test,
        "counts": {"tp": tp, "fp": fp, "fn": fn, "tn": tn},
        "precision": round(precision, 4) if precision is not None else None,
        "recall": round(recall, 4) if recall is not None else None,
        "false_positive_rate": round(fpr, 4) if fpr is not None else None,
    }

def main() -> int:
    if not GROUND_TRUTH.is_file():
        print(f"ground truth not found: {GROUND_TRUTH}", file=sys.stderr)
        return 1

    corpus = json.loads(GROUND_TRUTH.read_text(encoding="utf-8"))
    runvariance_version = "unknown"
    try:
        result = subprocess.run(
            [sys.executable, "-m", "runvariance", "version"],
            capture_output=True,
            text=True,
            timeout=30,
        )
        if result.returncode == 0:
            runvariance_version = result.stdout.strip()
    except Exception:
        pass

    python_version = sys.version
    pytest_version = "unknown"
    try:
        import importlib.metadata

        pytest_version = importlib.metadata.version("pytest")
    except Exception:
        pass

    platform_name = sys.platform

    project_results: list[dict[str, Any]] = []
    aggregate_tp = aggregate_fp = aggregate_fn = aggregate_tn = 0

    for name, spec in corpus.get("projects", {}).items():
        print(f"[benchmark] {name}: running {spec['runs']} repetitions ...")
        result = _evaluate_project(name, spec, runvariance_version)
        project_results.append(result)
        aggregate_tp += result["counts"]["tp"]
        aggregate_fp += result["counts"]["fp"]
        aggregate_fn += result["counts"]["fn"]
        aggregate_tn += result["counts"]["tn"]
        print(
            f"[benchmark] {name}: "
            f"tp={result['counts']['tp']} fp={result['counts']['fp']} "
            f"fn={result['counts']['fn']} tn={result['counts']['tn']} "
            f"precision={result['precision']} recall={result['recall']} "
            f"fpr={result['false_positive_rate']} "
            f"overhead={result['execution_overhead']}x "
            f"rss_kb={result['peak_rss_kb']}"
        )

    aggregate_precision = (
        aggregate_tp / (aggregate_tp + aggregate_fp) if (aggregate_tp + aggregate_fp) > 0 else None
    )
    aggregate_recall = (
        aggregate_tp / (aggregate_tp + aggregate_fn) if (aggregate_tp + aggregate_fn) > 0 else None
    )
    aggregate_fpr = (
        aggregate_fp / (aggregate_fp + aggregate_tn) if (aggregate_fp + aggregate_tn) > 0 else None
    )
    result_document: dict[str, Any] = {
        "benchmark_version": "1.0.0",
        "corpus_version": corpus.get("corpus_version"),
        "generated_at": _now_iso(),
        "run_id": uuid.uuid4().hex[:12],
        "environment": {
            "python_version": python_version,
            "pytest_version": pytest_version,
            "platform": platform_name,
            "runvariance_version": runvariance_version,
        },
        "aggregate": {
            "tp": aggregate_tp,
            "fp": aggregate_fp,
            "fn": aggregate_fn,
            "tn": aggregate_tn,
            "precision": round(aggregate_precision, 4) if aggregate_precision is not None else None,
            "recall": round(aggregate_recall, 4) if aggregate_recall is not None else None,
            "false_positive_rate": round(aggregate_fpr, 4) if aggregate_fpr is not None else None,
        },
        "projects": project_results,
    }

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    out_path = RESULTS_DIR / f"result-{result_document['run_id']}.json"
    out_path.write_text(json.dumps(result_document, indent=2) + "\n", encoding="utf-8")

    print("\n=== Benchmark aggregate ===")
    print(f"precision : {result_document['aggregate']['precision']}")
    print(f"recall    : {result_document['aggregate']['recall']}")
    print(f"FPR       : {result_document['aggregate']['false_positive_rate']}")
    print(f"results   : {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


