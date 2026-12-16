# Detection and statistics model

RunVariance reports evidence observed in a finite set of executions. It does not predict whether a test will fail in the future and does not infer a certain root cause.

## Outcome classification

Only `PASSED` and `FAILED` observations contribute to the pass/failure denominator. Skips are reported separately. Timeouts, interruptions, and infrastructure/capture errors are not silently converted into test failures.

- `STABLE_PASS`: at least the configured minimum number of valid observations, all passing.
- `STABLE_FAIL`: at least the configured minimum number of valid observations, all failing.
- `FLAKY`: at least the configured minimum number of valid observations containing both pass and fail.
- `INCONCLUSIVE`: insufficient valid observations or no pass/fail conclusion.
- `ERROR`: no usable test outcome was captured because execution/capture failed.

A mixed PASS/FAIL result is a direct observation of outcome inconsistency. It is not proof of the underlying cause.

## Failure rate and Wilson interval

For `f` failed observations out of `n` valid PASS/FAIL observations:

`failure_rate = f / n`

The report includes a two-sided 95% Wilson score interval for the observed failure proportion. The interval quantifies uncertainty under a binomial model; it is not the probability that a test is flaky.

## Status transitions

Transitions count changes between consecutive valid PASS/FAIL observations ordered by run index. Skips and infrastructure errors are excluded from this sequence. A high transition count is descriptive and is not a standalone flakiness score.

## Runtime distribution

For observed attempt durations, RunVariance calculates:

- mean and median;
- nearest-rank p95;
- population standard deviation;
- median absolute deviation (MAD);
- coefficient of variation (CV = standard deviation / mean), when mean is positive.

The median and MAD are included because runtime distributions can be skewed by occasional slow runs. These metrics are descriptive and depend on the machine, load, caches, data, services, and runner configuration.

## Phase timing

The pytest adapter captures setup, call, and teardown durations from pytest reports. Phase statistics are reported separately so a slow fixture/setup phase is not conflated with a slow test body. JUnit XML usually has only total case duration; imported JUnit timing is stored as a `total` measurement and is not equivalent to native phase instrumentation.

## Observation gaps

For a session with `R` completed suite runs, each test has an observed-run count `O`. The report shows `not_observed = max(0, R - O)`. Requested runs that time out or fail before producing usable results are not counted as completed observations. This is not a failure and does not itself change the test's PASS/FAIL status. Possible explanations include conditional collection, naming drift, partial reports, or runs that stopped before collection completed.

## Evidence labels

`LOW`, `MODERATE`, and `HIGH` are descriptive bands based on valid observation counts. They are not calibrated probabilities. Do not use them as a substitute for a benchmarked model or a decision threshold validated on your own tests.

## Benchmarking changes

Changes to classification or metrics should include deterministic unit tests and a reproducible corpus with ground-truth labels. Do not claim a detection accuracy percentage from the small synthetic examples shipped in this repository. A credible evaluation should publish corpus revision, environment, commands, seeds, raw results, precision, recall, false-positive rates, runtime overhead, and uncertainty intervals.
