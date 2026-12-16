# RunVariance Public Benchmark

This directory contains a **reproducible, public benchmark corpus** for evaluating
RunVariance's test-reliability detection. It is the artifact described in
[docs/benchmarks.md](../docs/benchmarks.md) and
[docs/detection-engine.md](../docs/detection-engine.md).

## Purpose

A credible evaluation must not claim a single accuracy percentage from small toy
examples. This benchmark publishes:

- A **versioned corpus** with stable, flaky, order-dependent, timing-sensitive,
  and externally dependent tests.
- **Ground-truth labels** reviewed by maintainers.
- Exact **seeds, commands, environment metadata, corpus revision, and raw results**.
- **Precision, recall, false-positive rate, run-time overhead, and memory usage**
  with uncertainty intervals.
- Machine-readable results so claims can be independently reproduced.

## Corpus structure

| Project | Behaviour | Expected classification |
|---------|-----------|-------------------------|
| `projects/stable` | Tests that always pass | `STABLE_PASS` |
| `projects/flaky` | Test that alternates pass/fail by run index | `FLAKY` |
| `projects/order-dependent` | Tests sharing module-level state | order-sensitive |
| `projects/timing-sensitive` | Tests with variable sleeps (high CV) | `STABLE_PASS` + high runtime CV |
| `projects/external-service` | Tests that fail when a simulated service is down | `FLAKY` / `STABLE_FAIL` |

## Ground truth

`ground_truth.json` is the authoritative label set. Each test identity maps to
the expected `TestStatus` value (`STABLE_PASS`, `STABLE_FAIL`, `FLAKY`,
`INCONCLUSIVE`, `ERROR`) under the documented command.

## Running the benchmark

```bash
# From the repository root, with RunVariance installed editable:
python -m pip install -e ".[dev]"

# Run the full benchmark
python benchmark/run_benchmark.py
```

The script:
1. Runs RunVariance against every corpus project.
2. Reads the generated JSON report.
3. Compares observed classification against `ground_truth.json`.
4. Measures wall-clock time and peak child-process memory (`resource` on Unix;
   best-effort on Windows).
5. Writes a machine-readable result file to `benchmark/results/`.

## Reproducibility

Every result file records:

- `corpus_version`
- `python_version`, `pytest_version`, `platform`
- `runvariance_version`
- exact CLI commands and seeds
- per-test observed vs expected status
- aggregate precision, recall, false-positive rate
- execution overhead vs a baseline run without RunVariance
- peak memory usage

Commit the `results/` file together with the corpus revision so a reviewer can
re-run `python benchmark/run_benchmark.py` and diff against it.

## Separation from real-world data

These fixtures are **synthetic and deliberately flawed**. They validate the
detector's logic paths, not real-world accuracy. Before publishing any accuracy
claim, evaluate against real repositories with maintainer-reviewed labels, as
described in `docs/benchmarks.md`.
