# Benchmark result policy

`run_benchmark.py` writes machine-specific JSON reports under `benchmark/results/` and per-scenario reports under each fixture. Generated reports are intentionally not committed in the source archive because they include run timestamps, host metadata, and machine-specific timings.

The 2026-12-26 validation run used benchmark version 1.2.0 and corpus version 1.1.0 (SHA-256 recorded in the accompanying release audit). It classified 3 true positives, 5 true negatives, 0 false positives, and 0 false negatives across eight labelled synthetic tests. Precision and recall were 1.0, with Wilson 95% intervals of approximately [0.439, 1.000]. This is a regression check against synthetic fixtures, not a real-world accuracy claim.
