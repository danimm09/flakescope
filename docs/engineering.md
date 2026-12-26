# Engineering overview

RunVariance is a local-first, open-source tool for analyzing test outcome
reliability and runtime variance across repeated test-suite executions. This
document explains the engineering behind the product: the problem it solves,
its architecture, key technical decisions, how it is validated, its security
model, and the results that matter for adoption.

## Problem

Unreliable test suites hurt engineering teams in concrete ways:

- **Flaky tests erode trust.** When a suite is green on one run and red on the
  next, teams waste time investigating failures that may not be real. CI
  becomes a source of noise instead of signal.
- **Consistent failures are confused with flakiness.** A test that fails every
  time is not "flaky"; it is broken. Treating it as flaky hides real bugs.
- **Runtime variance hides performance regressions.** A test that passes but
  takes 10× longer than before is a reliability and performance problem that
  outcome-only tools miss.
- **Tests disappear between runs.** Collection drift, conditional discovery,
  and partial runner reports mean tests are not always observed in every suite
  run, which can mask regressions.
- **Existing tools are cloud-first.** BuildPulse, Trunk, and pytest plugins
  exist, but they either require uploading results to a third-party platform
  or only address a narrow slice of the problem.

RunVariance takes a different position: **local-first, open source, and
interoperable**. Analysis happens on the developer's machine or in their own CI.
No account, cloud service, or telemetry is required. pytest is supported
natively; any other runner that exports JUnit XML can be analyzed through the
generic importer.

## Architecture

RunVariance is organized into separated layers, each with a clear contract:

| Layer | Responsibility |
|-------|----------------|
| `core` | Framework-independent models, enums, exceptions, and protocols |
| `execution` | Running test suites repeatedly, managing timeouts, capturing output |
| `adapters` | Translating pytest events or JUnit XML into framework-neutral attempts |
| `analysis` | Classifying outcomes, computing statistics, fingerprints, regressions |
| `storage` | Versioned local session history in SQLite |
| `reporting` | Terminal, HTML, JSON, and GitHub Actions reports |
| `application` | Orchestrating runs, repeats, and JUnit ingestion |
| `cli` | Typer-based command-line interface |

The analysis engine never invokes a test runner or reads SQLite directly.
Framework-specific details remain inside adapters. New runners can be added by
implementing the `TestFrameworkAdapter` protocol without touching execution,
analysis, or reporting.

### Data flow

```
pytest / external runner  ──►  JSONL events or JUnit XML
                                │
                                ▼
### Deterministic, explainable analysis

Classification is rule-based, not model-based:

- `STABLE_PASS`: enough valid observations, all passing
- `STABLE_FAIL`: enough valid observations, all failing
- `FLAKY`: both PASS and FAIL observed, enough valid observations
- `INCONCLUSIVE`: too few valid observations
- `ERROR`: no usable outcome captured

Failure rate includes a 95% Wilson score interval to quantify uncertainty.
Runtime statistics include mean, median, p95, standard deviation, MAD, and
coefficient of variation, with phase-level breakdown for pytest.

Reliability Fingerprints use deterministic normalization (addresses, timestamps,
paths, and numbers replaced with placeholders) so equivalent failures cluster
together across runs and machines — no AI, no model training.

Runtime Regression Intelligence compares two sessions and reports environment
equivalence (platform + Python version) so a slower machine is not mistaken for
a software regression.

### Safe subprocess handling

All user-facing subprocess execution runs through
`runvariance.execution.process.run_process_with_timeout`, which starts each
child in its own process group (POSIX) / process tree (Windows) and terminates
the whole tree on timeout, preventing orphaned processes.

### Security-conscious XML parsing

JUnit files are limited to 100 MiB. DTD and entity declarations are rejected.
`system-out` and `system-err` are not imported by default. Test execution is
not sandboxed — tests run with the current user's permissions.

## Validation

### Test suite

The project maintains three test groups run separately in CI:

- **Unit tests** (47): classification, parsing, fingerprinting, regression
  detection, JUnit compatibility, CLI behavior
- **End-to-end tests** (9): full CLI workflows, init, doctor, import, repeat
- **Integration tests** (12): pytest execution runner, JUnit ingestion, reports,
  storage round-trips

Coverage is enforced at 80% across the combined run. Distributions are built and
smoke-tested in CI before publishing.

### Public benchmark corpus

A versioned benchmark corpus (`benchmark/`) with maintainer-reviewed ground
truth labels covers stable, flaky, order-dependent, timing-sensitive, and
externally dependent tests. `benchmark/run_benchmark.py` measures precision,
recall, false-positive rate, execution overhead, and memory usage. Results are
machine-readable and keyed by corpus revision so accuracy claims can be
independently reproduced. These fixtures are synthetic; real-world validation
against external repositories is required before publishing accuracy
percentages.

### Cross-platform CI

The CI matrix targets Windows, macOS, and Ubuntu on CPython 3.11–3.15. CodeQL
security analysis and Dependabot are enabled. Distributions are retained as
artifacts for inspection.

## Security

RunVariance executes test code and parses user-supplied JUnit XML. Both inputs
can be sensitive:

- Test execution is **not sandboxed**. Tests run with the current user's
  permissions. Do not run untrusted tests with deployment credentials.
- JUnit files are limited to 100 MiB; DTD/entity declarations are rejected.
- `system-out` and `system-err` are not imported by default.
- Report content can include test names and failure messages; review reports
  before sharing.

See `SECURITY.md` and `docs/security.md` for the full policy.

## Results that matter

For adoption and for companies evaluating the project, the following signals
matter more than feature counts:

- **Real users:** teams installing and running RunVariance in their own CI
  without maintainer assistance
- **External contributions:** bug reports, JUnit compatibility samples, tests,
  and documentation from outside the original author
- **Resolved issues:** issues filed by users and fixed in releases
- **Releases:** regular versioned releases with changelog entries
- **Benchmark reproducibility:** anyone can re-run `benchmark/run_benchmark.py`
  and diff against committed results

A company evaluating RunVariance should look for these signals, not just the
feature list. A tool with real users, justified technical decisions, a
validated test suite, and external contributions is a safer bet than a
feature-rich repository with no adoption.

## Getting started

```bash
python -m pip install runvariance
# or, for an isolated CLI:
pipx install runvariance
uv tool install runvariance

cd path/to/your-project
python -m runvariance doctor
python -m runvariance run --runs 10 --minimum-runs 5
```

See the [README](README.md) for full installation and usage instructions,
`docs/github-actions.md` for CI integration, and `docs/roadmap.md` for the
public roadmap.

              adapter.parse_events / parse_junit_file
                                │
                                ▼
              analysis.analyze_attempts (classification + stats)
                                │
                                ▼
              AnalysisSession  ──►  SQLite storage
                                │
                                ▼
              reporting (HTML / JSON / terminal / GitHub summary)
```

## Technical decisions

### Local-first by default

No account, cloud service, telemetry, or hosted dashboard. SQLite history and
reports are stored in the project directory. Reports are self-contained HTML
files that open in any browser without a web server or internet connection. This
is a deliberate differentiator from cloud-first flakiness tools.

### JUnit XML as the common interchange format

Native pytest execution captures setup/call/teardown phases. Other runners
(Jest, Playwright, Maven, Gradle, Go, Rust, .NET, etc.) are supported by
importing compatible JUnit XML reports. This avoids maintaining a native adapter
for every ecosystem. The `repeat` command can drive an external runner and
collect one JUnit report per repetition.

### SQLite for local history

Sessions and test results are stored in a versioned SQLite database (schema v5,
WAL mode). Additive, forward-only migrations keep existing local history usable.
This enables session-to-session comparisons, history views, and triage without
an external service.
