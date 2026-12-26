# FlakeScope Public Benchmark

This directory contains a **small, synthetic regression corpus** for validating known detector behaviours. It is not a representative sample of production repositories and must not be used to advertise real-world precision or recall.

## Corpus

| Project | Behaviour | Expected classification |
|---|---|---|
| `projects/stable` | Tests always pass | `STABLE_PASS` |
| `projects/flaky` | A test alternates deterministically between pass and fail | `FLAKY` |
| `projects/order-dependent` | Shared module state makes one test depend on collection order | One `STABLE_PASS`, one `FLAKY` |
| `projects/timing-sensitive` | Deterministic run-index-dependent sleeps; outcomes remain passing | `STABLE_PASS` with elevated runtime CV |
| `projects/external-service` | A simulated service alternates availability by repetition | `FLAKY` |

`ground_truth.json` is the authoritative set of expected statuses. Fixture-local `pytest.ini` files prevent pytest from collecting the FlakeScope repository's own tests when a benchmark project is run.

## Run it

From a clean source checkout with the project dependencies installed:

```bash
python -m pip install -e ".[dev]"
python benchmark/run_benchmark.py
```

The benchmark calls the same `ExecutionRunner` implementation used by the CLI and writes the normal JSON report for each fixture. It calculates TP/FP/FN/TN only for binary flaky-versus-stable labels. `INCONCLUSIVE`, `ERROR`, missing tests, and unlabelled tests are reported separately instead of being silently counted as true negatives. It also reports Wilson 95% intervals, expected-versus-observed status summaries, normalized per-run overhead using three baseline runs, and a SHA-256 digest of the fixture corpus. The recorded CLI command is a reference; the benchmark invokes the shared `ExecutionRunner` API directly.

Results are written to `benchmark/results/`. Each fixture report is written under its own `runvariance-reports/` folder. These generated files are local artifacts; commit a benchmark result only when the exact corpus revision, environment, and invocation are intentionally being published.

## Interpreting metrics

A perfect score on this corpus would mean only that the engine matches these known synthetic cases. The benchmark currently contains very few independent labels, so the Wilson intervals are wide. It does **not** establish real-world detector accuracy, low false-positive rates in arbitrary repositories, or a security/reliability certification. Before making accuracy claims, evaluate a larger set of real repositories with maintainer-reviewed labels and publish the sampling methodology, exclusions, corpus hash, versions, and raw evidence.
