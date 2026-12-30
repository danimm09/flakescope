# Changelog
# Changelog

## [Unreleased]

### Fixed
- Preserve virtual-environment interpreter symlink paths during pytest discovery; resolving a venv's Python symlink can otherwise drop its environment and make installed pytest invisible.


### Fixed
- Accept Node.js `node:test` JUnit reports where testcase elements are direct children of the root `testsuites` element, preserving identities and durations.
- Resolve Windows-only process cleanup APIs dynamically so static type checking remains portable on Linux/macOS.
- Enforce equality between `pyproject.toml` package metadata and `runvariance.__version__` in CI and the PyPI release workflow.

### Changed
- Remove the premature PyPI-version badge while the package is still an unpublished alpha and keep the README heading hierarchy valid.
- Gate PyPI publishing on Ruff, mypy, and the synthetic regression benchmark.
- Clarify that PR #6 is a focused compatibility patch and not a complete 0.3.0a12 source snapshot.

## [0.3.0-alpha.10] - 2026-12-26

### Fixed
- Process execution now starts isolated POSIX process groups and assigns Windows children to a kill-on-close Job Object immediately after launch where supported; descendants are cleaned up when the command leader exits early as well as on timeout. Output is spooled to temporary files and only a bounded tail is returned to the caller, avoiding unbounded in-memory capture.
- JUnit XML DTD/entity scanning detects UTF-16/32 encodings; the parser streams and removes processed testcases, enforces per-file and total-file limits, and preserves common retry markers.
- Regression phase thresholds now honour their configured duration ratio. Runtime comparison is median-first, with p95 and coefficient-of-variation signals and explicit environment differences.
- SQLite history loading uses a single indexed query for results and attempts, backed by a composite session/node/run index; the schema adds median duration while retry details remain stored with each attempt.

### Added
- Privacy-conscious environment fingerprints, retry evidence in analysis and reports, median-first regression analysis, configurable regression thresholds, and JSON regression exports.
- `history-prune` and `reports-prune` with read-only previews by default; destructive cleanup requires `--execute`, and SQLite compaction additionally requires `--vacuum`.
- `flakescope run --report-dir` and `flakescope import --report-dir` to direct generated reports to a chosen location without rewriting project configuration.
- A safer composite GitHub Action with explicit JUnit parent grouping, consistent report-directory handling, source-ref-local installation, shell-safe input passing, and automatic artifact upload.
- A functioning public benchmark confusion matrix (TP/FP/FN/TN), status accuracy, Wilson intervals, missing/unexpected-test checks, and explicit handling of inconclusive/error outcomes.
- Regressions for descendant cleanup after parent exit and timeout, bounded output, JUnit retries/encodings, SQLite migration and retention, robust median comparisons, and benchmark scoring.

### Documentation and operations
- Clarified FlakeScope branding versus the compatibility distribution/import namespace `runvariance` and preferred CLI `flakescope`.
- Reworked publishing instructions for the existing GitHub repository; no duplicate repository creation is suggested.
- Documented JUnit retry-marker semantics, privacy boundaries, and process-execution limitations.

### Validation status
- Local verification is recorded in the accompanying release audit. Windows/macOS hosted CI, Ruff/mypy, external JUnit runner exports, and PyPI publication must still be confirmed before a stable release.


## [0.3.0-alpha.9] - 2026-12-16

### Added
- Brand standardization: product is now **FlakeScope** (Test Reliability & Runtime Intelligence) across README, docs, and packaging. The Python package remains `runvariance`; a `flakescope` CLI entry point is also installed.
- `flakescope = "runvariance.cli:app"` entry point in `pyproject.toml`.
- `.pre-commit-config.yaml` with ruff, mypy, and pytest hooks for contributor convenience.
- `.github/workflows/pages.yml` to deploy the public demo report via GitHub Pages.
- `FlakeScore` reliability metric (0–100) in `src/runvariance/analysis/fingerprints.py` for suite-level health reporting.
- Expanded unit tests for fingerprints and regressions covering edge cases.

### Changed
- All `mypy` errors resolved in code touched by this release (`prioritization.py`, `recommendations.py`, `junit_xml.py`, `cli.py`, `fingerprints.py`, `regressions.py`).
- `ruff check src tests` passes clean.
- README roadmap and docs updated to reference FlakeScope branding.
- `PUBLISHING.md` and `CHANGELOG.md` updated to version `0.3.0a9`.

### Removed
- Unused `capture_output` variable in `execution/process.py`.

## [0.3.0-alpha.8] - 2026-12-16

## [0.3.0-alpha.7] - 2026-12-16

### Added
- `src/runvariance/analysis/fingerprints.py`: Reliability Fingerprints — deterministic, explainable clustering of tests that share failure signatures (same error type, category, phase, and normalized error message). Normalizes addresses, timestamps, paths, and numbers so equivalent failures across runs/machines cluster together.
- `src/runvariance/analysis/regressions.py`: Runtime Regression Intelligence — compares two AnalysisSession snapshots (before/after) and flags tests whose median duration, p95, or coefficient of variation deteriorated beyond configurable thresholds. Reports environment equivalence so a slower machine is not mistaken for a software regression.
- CLI commands `runvariance fingerprints` and `runvariance regressions SESSION_A SESSION_B`, both reading from local SQLite history.
- HTML report section "Reliability fingerprints" showing clusters of tests with shared failure signatures.
- `tests/unit/test_fingerprints.py` and `tests/unit/test_regressions.py` covering normalization, clustering, environment tagging, regression detection, improvement detection, and non-equivalent-environment handling.

### Changed
- `html_report.py` now computes and passes fingerprints to the report template.
- README roadmap marks Reliability Fingerprints and Runtime Regression Intelligence as complete.

## [0.3.0-alpha.6] - 2026-12-16

### Added
- `benchmark/ground_truth.json`: versioned public benchmark corpus with maintainer-reviewed ground-truth labels for stable, flaky, order-dependent, timing-sensitive, and externally dependent tests.
- `benchmark/run_benchmark.py`: executable benchmark that runs RunVariance against every corpus project, compares observed classification against ground truth, and reports precision, recall, false-positive rate, execution overhead, and peak memory usage.
- `benchmark/results/`: directory for machine-readable result files keyed by corpus revision, Python/pytest version, platform, and command.
- JUnit XML compatibility fixtures exported by real runners: pytest, jest-junit (Jest), Maven Surefire, Gradle, gotestsum (Go), cargo-nextest (Rust), and dotnet test (.NET) under `tests/fixtures/junit/`.
- `tests/unit/test_junit_compatibility.py`: validates identity, outcome, and duration for every real-runner JUnit dialect.

### Changed
- All user-facing subprocess execution (pytest repetitions, external `repeat` commands, interpreter probes) now runs through `runvariance.execution.process.run_process_with_timeout`, which starts each child in its own process group (POSIX) / process tree (Windows) and terminates the whole tree on timeout, preventing orphaned processes.
- `pytest_plugin.py`: under `pytest-xdist` each worker writes to its own `events.<worker-id>.jsonl` file; the parent combines all worker files after every repetition, fixing event integrity under parallel execution.
- `.github/workflows/publish.yml`: now runs the same grouped test strategy as `ci.yml` (unit → e2e → execution → JUnit → reports → storage, plus a combined coverage gate) instead of a single monolithic suite invocation.
- README roadmap marks the JUnit compatibility fixtures and published benchmark corpus as complete.

### Validation
- `tests/unit/test_process.py`: verifies normal completion with output capture, timeout enforcement with tree termination, and `OSError` for a missing command.
- The 68-test suite passes in isolated groups: 47 unit, 9 end-to-end, 12 integration.

## [0.3.0-alpha.5] - 2026-12-15

### Changed
- Clarified Windows PowerShell invocation for `.cmd`-based test runners: use an explicit `cmd /c` wrapper because external commands are intentionally launched without a shell.
- Kept the cross-platform support claim precise: the CLI targets Windows, macOS, and Linux; native execution is pytest-based, while other ecosystems require JUnit-compatible output.
- Advanced the package version to `0.3.0a5`.

### Validation
- The 68-test suite was executed in isolated groups: 47 unit, 9 end-to-end, and 12 integration tests passed. A single combined local invocation exceeded the environment time limit, so no claim is made that the full suite completed in one process.
- Cross-platform CI is configured for Windows, macOS, and Ubuntu on CPython 3.11–3.15; hosted results must be confirmed after push.

## [0.3.0-alpha.4] - Unreleased

### Added
- Generic external-runner support through `runvariance repeat`, including per-run JUnit output paths and automatic report grouping.
- Project-local pytest interpreter discovery and explicit interpreter overrides.
- Expanded ecosystem detection and setup guidance for common languages and build systems.
- Coverage-environment isolation for external test commands so RunVariance instrumentation does not distort the analyzed test process.

### Changed
- Reworked the README into a cross-platform installation, quick-start, runner integration, CLI, configuration, CI, privacy, and troubleshooting guide.
- CI now runs unit, end-to-end, and integration groups separately while accumulating one overall coverage result.
- Clarified that native execution is pytest-based and other ecosystems require JUnit-compatible output.
- Version advanced to `0.3.0a4`.

### Compatibility notes
- Windows, macOS, and Linux are targeted by the hosted CI matrix; only Linux was executed in the current development environment.
- RunVariance can analyze any project whose runner produces compatible JUnit XML, but does not provide a native adapter for every framework.

## [0.3.0-alpha.3] - Unreleased

### Added
- Cross-platform usage guidance for Windows, macOS, and Linux.
- Project ecosystem discovery for Python, JavaScript/TypeScript, JVM, Go, Rust, PHP, Ruby, .NET, Dart/Flutter, Swift, Scala, Elixir, Haskell, Perl, R, and C/C++ markers.
- Automatic selection of pytest from project-local virtual environments, with `--python` and `RUNVARIANCE_PYTHON` overrides.
- Generic `runvariance repeat` command for repeating external runners and importing their JUnit XML output automatically.
- JUnit XML import/repeat examples for Jest, Playwright, Maven, Gradle, Go, Rust, PHPUnit, RSpec, and .NET test logging.
- Expanded onboarding and troubleshooting documentation for native pytest and JUnit-only projects.

### Changed
- CI matrix now targets Windows, macOS, and Ubuntu on CPython 3.11–3.15.
- Version advanced to `0.3.0a4`.

### Notes
- Native test execution remains pytest-only. Other ecosystems are supported through compatible JUnit XML imports.
- Cross-platform CI is configured; platform results must be confirmed by GitHub Actions after publication.

All notable changes to RunVariance are documented here.

## [0.3.0-alpha.2] - Unreleased

### Added
- Cross-platform CI matrix covering Windows, macOS, and Ubuntu on CPython 3.11–3.15.
- Project ecosystem discovery in `runvariance doctor` for Python, JavaScript/TypeScript, JVM, Go, Rust, PHP, Ruby, and .NET marker files.
- Automatic pytest interpreter selection from `RUNVARIANCE_PYTHON`, project `.venv`/`venv`/`env`, or the active interpreter.
- `runvariance run --python PATH` for explicit project-interpreter selection.
- `runvariance import` as a shorter alias for `ingest-junit`.
- README installation instructions for PowerShell, macOS, and Linux, plus concrete JUnit integration paths for common ecosystems.
- Empty default pytest target list so pytest applies the project's own standard discovery configuration.

### Changed
- First-run guidance now explains native pytest execution versus cross-language JUnit XML ingestion.
- Documentation consistently recommends `python -m runvariance` for shell/PATH portability.
- JUnit workflows include JavaScript/TypeScript, Maven/Gradle, Go, and Rust examples.
- Development version advanced to `0.3.0a2`.

### Compatibility notes
- Native execution remains pytest-only; other runners must export compatible JUnit XML.
- Windows/macOS compatibility is configured in CI but must be confirmed by actual GitHub Actions runs after publication.

## [0.3.0-alpha.1] - Unreleased

### Added
- CodeQL security analysis workflow and distribution-install smoke tests in CI.
- Sample self-contained HTML report with an explicit synthetic-data disclosure.
- Explicit `--allow-partial` opt-in; incomplete execution or JUnit imports now return exit code 3 by default to avoid silently green CI runs.
- CI coverage is isolated from end-to-end subprocess tests; end-to-end behavior is validated in a separate uninstrumented step.
- Python 3.15 is included in the Ubuntu compatibility matrix.
- JUnit XML ingestion for common `<testsuite>` and `<testsuites>` report structures.
- Optional `--group-by-parent` mode for multi-file suite runs such as sharded or per-class reports.
- Source revision and execution-input metadata in sessions and reports.
- Per-test runtime statistics: median, nearest-rank p95, MAD, coefficient of variation, and phase-level distributions.
- Detection/reporting of tests absent from completed suite runs.
- Session comparisons now include mean-duration and observation-count deltas and warn when recorded source revisions differ.
- Triage now includes partially observed tests and configurable runtime-variability thresholds.
- Versioned JSON report schema v2 and additive SQLite schema v5 migration.
- Additional JUnit, phase timing, collection-gap, and storage round-trip tests.

### Changed
- PyPI publishing now runs the full coverage-gated test suite and validates that the Git tag matches the package version before publishing.
- CI retains the built wheel and source distribution for inspection; the wheel is installed and smoke-tested in a clean CI step.
- GitHub Actions artifact examples use the current upload-artifact v7 interface.
- Invalid JUnit shards now invalidate their entire grouped suite run, preventing partial report data from being counted as a complete statistical observation.
- Corrupt JSONL event records are skipped individually so later valid pytest events remain available.
- Historical session lookup addresses IDs directly instead of searching only the latest 1,000 sessions.
- Target pytest processes no longer inherit parent coverage instrumentation markers, avoiding measurement contamination and shared coverage-file interference.
- Project identity is now RunVariance, a test outcome and runtime-variance analysis tool.
- JUnit `<failure>` and `<error>` elements are distinguished; imported testcase time is labelled as total duration rather than pytest phase timing.
- Terminal test identifiers use ellipsis instead of wrapping long IDs across table rows.
- README, docs, CI examples, and report design now emphasize runtime variability and phase attribution alongside flaky outcomes.
- `doctor` no longer requires pytest, allowing JUnit XML import on projects using other languages/runners.
- Alpha package version advanced to `0.3.0a1`.

### Limitations
- Native execution still runs pytest only.
- JUnit XML support targets common report structures; the ecosystem has dialect differences and retry-specific extensions are not yet normalized.
- JUnit files are treated as one complete run each unless `--group-by-parent` is used.
- Collection gaps are observations, not proof of missing-test defects.
- Runtime statistics are descriptive and not a calibrated performance model.

## [0.2.0-alpha.1] - Unreleased

### Added
- Reproducible randomized pytest collection order with a recorded base seed and per-run seeds.
- GitHub Actions job-summary output, automatically enabled in GitHub Actions when the summary path is available.
- `runvariance triage` for evidence-based prioritization of flaky and consistently failing tests.
- Improved self-contained HTML report with responsive metrics, execution metadata, filtering, and per-attempt inspection.
- Additive SQLite migration for randomized-order metadata.

## [0.1.0] - Initial alpha

### Added
- Local pytest repetition runner and per-phase event capture.
- Basic PASS/FAIL/FLAKY/INCONCLUSIVE/ERROR classification.
- Wilson interval and evidence-level reporting.
- SQLite session history.
- Terminal, JSON, and static HTML reports.
- Initial CLI, configuration, docs, examples, and CI workflow.
