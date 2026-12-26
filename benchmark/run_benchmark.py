"""Run the reproducible FlakeScope public benchmark corpus.

The corpus is synthetic and validates known detector behaviours. It is not a
substitute for independently labelled real-world repositories.
"""

from __future__ import annotations

import hashlib
import json
import os
import platform
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
GROUND_TRUTH = ROOT / "benchmark" / "ground_truth.json"
RESULTS_DIR = ROOT / "benchmark" / "results"

# Allow running the script from a source checkout without requiring an editable
# install; the project package itself still uses the same source tree.
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))
from runvariance import __version__  # noqa: E402
from runvariance.execution.process import run_process_with_timeout  # noqa: E402
from runvariance.execution.runner import ExecutionRunner  # noqa: E402
from runvariance.reporting.json_report import write_json_report  # noqa: E402
from benchmark.evaluation import evaluate_binary_labels  # noqa: E402


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _corpus_sha256() -> str:
    digest = hashlib.sha256()
    corpus_root = ROOT / "benchmark" / "projects"
    for path in sorted(p for p in corpus_root.rglob("*") if p.is_file()):
        relative = path.relative_to(ROOT).as_posix().encode("utf-8")
        digest.update(len(relative).to_bytes(4, "big"))
        digest.update(relative)
        data = path.read_bytes()
        digest.update(len(data).to_bytes(8, "big"))
        digest.update(data)
    truth = GROUND_TRUTH.read_bytes()
    digest.update(b"ground_truth.json")
    digest.update(truth)
    return digest.hexdigest()


def _run_command(
    command: list[str], *, cwd: Path, env: dict[str, str], timeout: float = 300.0
) -> tuple[int, float, str, bool]:
    started = time.monotonic()
    try:
        result = run_process_with_timeout(
            command,
            cwd=cwd,
            env=env,
            timeout=timeout,
            max_output_bytes=12_000,
        )
    except OSError as exc:
        return -1, time.monotonic() - started, str(exc), False
    return result.returncode, time.monotonic() - started, result.stderr or result.stdout, result.timed_out


def _load_report(report_path: Path) -> tuple[dict[str, str], dict[str, float | None], dict[str, int]]:
    try:
        data = json.loads(report_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}, {}, {}
    observed: dict[str, str] = {}
    cv: dict[str, float | None] = {}
    summary: dict[str, int] = {}
    for row in data.get("tests", []):
        nodeid = row.get("nodeid")
        status = row.get("status")
        if not nodeid or not status:
            continue
        path_part, separator, test_part = str(nodeid).rpartition("::")
        filename = path_part.replace("\\", "/").rsplit("/", 1)[-1]
        short_id = f"{filename}::{test_part}" if separator else str(nodeid)
        observed[short_id] = str(status)
        cv[short_id] = row.get("duration_cv")
    raw_summary = data.get("summary", {})
    for key, value in raw_summary.items():
        try:
            summary[str(key)] = int(value)
        except (TypeError, ValueError):
            continue
    return observed, cv, summary


def _baseline_seconds(project_dir: Path, runs: int, env: dict[str, str]) -> tuple[float, list[str]]:
    command = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"]
    total = 0.0
    errors: list[str] = []
    for index in range(1, runs + 1):
        run_env = dict(env)
        run_env["RUNVARIANCE_RUN_INDEX"] = str(index)
        code, elapsed, output, timed_out = _run_command(command, cwd=project_dir, env=run_env)
        total += elapsed
        if timed_out or code not in {0, 1}:
            errors.append(f"baseline run {index}: exit={code}, timeout={timed_out}, {output[-1500:]}")
    return total, errors


def _evaluate_project(name: str, spec: dict[str, Any]) -> dict[str, Any]:
    project_dir = ROOT / "benchmark" / spec["directory"]
    runs = int(spec["runs"])
    minimum_runs = int(spec.get("minimum_runs", 2))
    report_dir = project_dir / "runvariance-reports"
    report_dir.mkdir(exist_ok=True)
    for old in report_dir.glob("report-*.json"):
        old.unlink()
    for old in report_dir.glob("report-*.html"):
        old.unlink()

    base_seed = int(spec.get("seed", 42))
    random_order = bool(spec.get("random_order", False))
    test_environment = {str(key): str(value) for key, value in spec.get("env", {}).items()}
    old_environment = {key: os.environ.get(key) for key in test_environment}
    started = time.monotonic()
    try:
        os.environ.update(test_environment)
        runner = ExecutionRunner(
            project_root=project_dir,
            timeout=int(spec.get("timeout", 120)),
            random_order=random_order,
            seed=base_seed if random_order else None,
        )
        session = runner.run(
            [],
            runs=runs,
            minimum_runs=minimum_runs,
            project_name=name,
        )
    finally:
        for key, previous in old_environment.items():
            if previous is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = previous
    runner_seconds = time.monotonic() - started

    report_path = report_dir / f"report-{session.session_id}.json"
    write_json_report(session, report_path)
    observed = {item.nodeid.split("::", 1)[0].replace("\\", "/").rsplit("/", 1)[-1] + "::" + item.nodeid.split("::", 1)[1]: item.status.value for item in session.test_analyses}
    duration_cv = {key: item.duration_cv for key, item in zip(observed, session.test_analyses, strict=True)}
    observed_summary = session.summary()
    returncode = 0 if session.status == "completed" else 3

    expected: dict[str, str] = {str(k): str(v) for k, v in spec.get("tests", {}).items()}
    evaluation = evaluate_binary_labels(expected, observed)
    expected_summary = {str(k): int(v) for k, v in spec.get("expected_summary", {}).items()}
    summary_match = all(observed_summary.get(key, 0) == value for key, value in expected_summary.items())
    high_cv_threshold = float(spec.get("minimum_duration_cv", 0.15))
    high_cv_observed = any(value is not None and value >= high_cv_threshold for value in duration_cv.values())

    baseline_runs = int(spec.get("baseline_runs", 1))
    baseline_env = os.environ.copy()
    baseline_env.update(test_environment)
    baseline_seconds, baseline_errors = _baseline_seconds(project_dir, baseline_runs, baseline_env)
    runner_per_run = runner_seconds / runs if runs else None
    baseline_per_run = baseline_seconds / baseline_runs if baseline_runs else None
    overhead = runner_per_run / baseline_per_run if baseline_per_run and baseline_per_run > 0 else None

    problems: list[str] = []
    if session.status != "completed":
        problems.append(f"FlakeScope engine returned session status {session.status!r}: {[e.kind for e in session.run_errors]}")
    if not summary_match:
        problems.append(f"Observed summary {observed_summary!r} differs from expected {expected_summary!r}")
    if spec.get("assert_high_cv") and not high_cv_observed:
        problems.append(f"No test exceeded minimum duration CV {high_cv_threshold}")
    if baseline_errors:
        problems.extend(baseline_errors)

    evaluation.update(
        {
            "name": name,
            "project_directory": str(spec["directory"]),
            "reference_cli_command": list(spec["command"]),
            "runner_entrypoint": spec.get("runner_entrypoint", "runvariance.execution.runner.ExecutionRunner.run"),
            "runs": runs,
            "minimum_runs": minimum_runs,
            "returncode": returncode,
            "timed_out": bool(session.run_errors and any(error.kind == "TIMEOUT" for error in session.run_errors)),
            "runvariance_wall_seconds": round(runner_seconds, 4),
            "baseline_wall_seconds": round(baseline_seconds, 4),
            "baseline_runs": baseline_runs,
            "runvariance_seconds_per_run": round(runner_per_run, 4) if runner_per_run is not None else None,
            "baseline_seconds_per_run": round(baseline_per_run, 4) if baseline_per_run is not None else None,
            "execution_overhead": round(overhead, 4) if overhead is not None else None,
            "expected_summary": expected_summary,
            "observed_summary": observed_summary,
            "summary_match": summary_match,
            "duration_cv": duration_cv,
            "minimum_duration_cv": high_cv_threshold,
            "high_cv_observed": high_cv_observed,
            "report_path": report_path.relative_to(ROOT).as_posix(),
            "baseline_errors": baseline_errors,
            "problems": problems,
        }
    )
    return evaluation


def _aggregate(projects: list[dict[str, Any]]) -> dict[str, Any]:
    counts = {key: sum(int(project["counts"][key]) for project in projects) for key in ("tp", "fp", "fn", "tn", "excluded")}
    tp, fp, fn, tn = counts["tp"], counts["fp"], counts["fn"], counts["tn"]
    precision_denominator, recall_denominator, fpr_denominator = tp + fp, tp + fn, fp + tn
    from benchmark.evaluation import wilson_interval
    return {
        "counts": counts,
        "precision": tp / precision_denominator if precision_denominator else None,
        "precision_wilson_95": wilson_interval(tp, precision_denominator),
        "recall": tp / recall_denominator if recall_denominator else None,
        "recall_wilson_95": wilson_interval(tp, recall_denominator),
        "false_positive_rate": fp / fpr_denominator if fpr_denominator else None,
        "false_positive_rate_wilson_95": wilson_interval(fp, fpr_denominator),
    }


def main() -> int:
    try:
        corpus = json.loads(GROUND_TRUTH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"Cannot load benchmark ground truth: {exc}", file=sys.stderr)
        return 2

    project_results: list[dict[str, Any]] = []
    for name, spec in corpus.get("projects", {}).items():
        print(f"[benchmark] {name}: {spec['runs']} repetitions", flush=True)
        result = _evaluate_project(name, spec)
        project_results.append(result)
        counts = result["counts"]
        print(
            f"[benchmark] {name}: TP={counts['tp']} FP={counts['fp']} "
            f"FN={counts['fn']} TN={counts['tn']} excluded={counts['excluded']} "
            f"summary_match={result['summary_match']} overhead={result['execution_overhead']}",
            flush=True,
        )

    aggregate = _aggregate(project_results)
    result_document = {
        "benchmark_version": "1.2.0",
        "corpus_version": corpus.get("corpus_version"),
        "corpus_sha256": _corpus_sha256(),
        "generated_at": _now_iso(),
        "run_id": uuid.uuid4().hex[:12],
        "environment": {
            "python_version": platform.python_version(),
            "pytest_version": __import__("pytest").__version__,
            "platform": platform.platform(),
            "machine": platform.machine(),
            "runvariance_version": __version__,
        },
        "metrics_note": "Synthetic regression corpus only; not a real-world accuracy estimate. The benchmark calls the same ExecutionRunner API used by the CLI, records the equivalent CLI command as a reference, and writes JSON reports directly. Wilson intervals are included because sample sizes are small; timing overhead is descriptive and host-noise sensitive.",
        "aggregate": aggregate,
        "projects": project_results,
        "problems": [f"{item['name']}: {problem}" for item in project_results for problem in item["problems"]],
    }
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    out_path = RESULTS_DIR / f"result-{result_document['run_id']}.json"
    out_path.write_text(json.dumps(result_document, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"[benchmark] aggregate: {aggregate}", flush=True)
    print(f"[benchmark] result: {out_path.relative_to(ROOT)}", flush=True)
    return 0 if not result_document["problems"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
