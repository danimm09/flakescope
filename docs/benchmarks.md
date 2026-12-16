# Reproducible examples and benchmark discipline

RunVariance includes small projects with known behaviours so changes to the detector can be tested against examples with known ground truth.

## Stable project

`examples/stable-project` contains tests expected to pass on every execution.

## Outcome-flaky project

`examples/flaky-project` uses the RunVariance run index to alternate a test outcome. It is intentionally deterministic and validates the basic mixed-outcome path; it is not intended to represent a natural race condition.

```bash
runvariance run --runs 10 --minimum-runs 5 examples/flaky-project
```

## Order-dependent project

`examples/order-dependent-project` contains two tests that share module-level state. It passes in the default collection order, but one test can fail when the consumer is scheduled first.

```bash
runvariance run --runs 10 --minimum-runs 5 --random-order --seed 10 examples/order-dependent-project
```

The fixture is deliberately flawed. It exists to test whether randomized collection order can expose a hidden ordering assumption.

## Benchmark requirements before claiming detection quality

Do not publish one accuracy percentage from these toy examples. A credible evaluation should include:

- A versioned corpus with a mix of stable, consistently failing, order-dependent, timing-sensitive, and externally dependent tests.
- Ground-truth labels reviewed by maintainers.
- Repeated experiments across operating systems and Python/pytest versions.
- Precision, recall, false-positive rate, and run-time overhead with confidence intervals.
- Exact seeds, commands, environment metadata, corpus revision, and raw results.
- A clear separation between synthetic fixtures and real-world repositories.

The project should publish benchmark scripts and raw machine-readable results so claims can be independently reproduced.

## Public benchmark corpus

The versioned benchmark corpus lives in `benchmark/` and is the reproducible
evidence behind any detection-quality claim:

- `benchmark/README.md` — purpose, corpus structure, and how to run it.
- `benchmark/ground_truth.json` — maintainer-reviewed ground-truth labels for
  stable, flaky, order-dependent, timing-sensitive, and externally dependent
  tests.
- `benchmark/run_benchmark.py` — executable benchmark that runs RunVariance
  against every corpus project, compares observed classification against ground
  truth, and measures precision, recall, false-positive rate, execution
  overhead, and memory usage.
- `benchmark/results/` — machine-readable result files, one per benchmark run,
  keyed by corpus revision, Python/pytest version, platform, and command.

Run it from the repository root:

```bash
python -m pip install -e ".[dev]"
python benchmark/run_benchmark.py
```

Each result file records `corpus_version`, environment metadata, exact CLI
commands, per-test observed-vs-expected status, aggregate precision/recall/FPR,
execution overhead vs a plain-pytest baseline, and peak memory usage. Commit a
result file together with the corpus revision so a reviewer can re-run the
script and diff against it.

These fixtures are **synthetic and deliberately flawed**: they validate the
detector's logic paths, not real-world accuracy. Before publishing any accuracy
claim, evaluate against real repositories with maintainer-reviewed labels, as
described above.
