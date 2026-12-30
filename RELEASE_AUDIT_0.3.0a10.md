# FlakeScope 0.3.0a10 — release-candidate audit

Date: 2026-12-26  
Status: historical alpha source audit; no tagged release was published to GitHub or PyPI at the time of this audit.

## Scope

This is a historical audit of an earlier FlakeScope source archive. At the time it was prepared, no remote repository was modified. Subsequent changes are recorded in the repository's Git history; consult the current `main` branch for the authoritative package structure, import namespace and CLI.

## Main changes

### Execution lifecycle and output handling

- POSIX commands are started in isolated sessions/process groups. Remaining group members are terminated even if the group leader has already exited.
- Timeout cleanup sends a graceful termination signal followed by a hard kill after a bounded grace period.
- Windows execution uses a best-effort Job Object with kill-on-close and a `taskkill` fallback. This path still requires validation on a Windows runner.
- Default stdout/stderr capture is spooled to temporary files; only a configurable tail (256 KiB by default) is read back into memory. This avoids unbounded in-memory capture and inherited-pipe deadlocks, but does not impose a hard disk-usage quota on a noisy child process.
- `ProcessResult` reports truncation and whether descendants were terminated.

### Analysis and statistics

- Median duration is persisted and reported alongside mean, p95, standard deviation, MAD and coefficient of variation.
- Regression comparisons are median-first and include p95/CV signals, configurable thresholds, minimum observations and explicit environment differences (platform, Python, pytest version and execution source).
- JUnit retry markers are retained as evidence and can influence flaky classification.

### JUnit ingestion

- Streaming XML parsing reduces memory pressure on large test reports.
- DTD/entity declarations are rejected, including UTF-16/32 encoded input.
- Per-file size and total file-count limits are enforced.
- Common retry marker elements are recognized; details are bounded.

### Persistence and operations

- SQLite history loading batches result/attempt retrieval rather than issuing an N+1 query pattern.
- A composite history index supports the retrieval path.
- Additive schema migration stores median duration while older histories remain readable.
- `history-prune` and `reports-prune` preview removals by default. Destructive deletion requires `--execute`; SQLite vacuum additionally requires `--vacuum`.

### CLI, integrations and benchmark

- The only supported command and module entry point are `flakescope` and `python -m flakescope`.
- `run` and `import` support `--report-dir`; `repeat` keeps `--report-dir` for intermediate JUnit XML and uses `--output-dir` for final reports.
- The composite GitHub Action installs from its own checked-out action source, passes inputs through environment variables, supports explicit JUnit parent grouping and uploads report artifacts.
- The synthetic benchmark now calculates TP/FP/FN/TN, precision, recall and false-positive rate with Wilson intervals; inconclusive/error/unmatched labels are excluded from binary counts.

## Local validation results

The validated CI-equivalent grouped run completed on Linux with Python 3.13:

| Group | Result |
|---|---:|
| Unit | 76 passed (2 warnings) |
| End-to-end | 14 passed |
| Process integration | 3 passed |
| JUnit ingestion integration | 5 passed |
| Report integration | 1 passed |
| Storage integration | 3 passed |
| **Total** | **102 passed** |

Combined coverage: **77%**. The CI threshold is **75%** and the grouped run passed it. Integration groups are intentionally run separately, matching the workflow, to isolate subprocess and coverage state.

Additional checks completed:

- `compileall` for `src`, `tests` and `benchmark`.
- JSON, YAML and TOML parsing for repository configuration files.
- Wheel and source distribution built locally.
- Wheel installed into a separate virtual environment; the three CLI/module entry points reported `FlakeScope 0.3.0a10`, and the packaged HTML report template was present. Because package-index access was unavailable, the smoke test reused runtime dependencies from the validation environment rather than resolving all dependencies over the network.
- Wheel and sdist inspected to ensure they do not contain Python caches, pytest caches, bytecode, or local SQLite databases.

### Synthetic benchmark

Benchmark version 1.2.0, corpus version 1.1.0, five scenarios and eight labelled synthetic tests:

- TP: 3
- FP: 0
- FN: 0
- TN: 5
- Precision: 1.0; Wilson 95% CI: 0.439–1.000
- Recall: 1.0; Wilson 95% CI: 0.439–1.000
- False-positive rate: 0.0; Wilson 95% CI: 0.000–0.434

These results validate the expected synthetic behaviours only. The sample is too small to substantiate a real-world accuracy claim. The exact corpus hash is recorded in `FlakeScope-0.3.0a10-benchmark-summary.json` supplied alongside the archive.

## Not verified / remaining before a public release

- Ruff and mypy were not installed in the offline validation environment; their workflows are present but were not run locally.
- GitHub-hosted CI, CodeQL, Pages deployment and the composite action in an external consumer repository have not been run. The public GitHub repository has not been updated.
- Windows and macOS behaviour is not validated by this Linux-only run. In particular, Job Object lifecycle and process cleanup need real Windows runner coverage.
- Compatibility with additional real-world JUnit producers still needs sanitized fixtures from user projects.
- The benchmark is synthetic; an independently labelled external corpus and false-positive review are needed before making detection-quality claims.
- PyPI Trusted Publishing and release/tag configuration have not been exercised. This remains an alpha (`0.3.0a10`) candidate, not a stable release.

## Operational safety note

FlakeScope executes user test code with the privileges of the current account. It is an orchestrator/analyzer, **not a sandbox**. Reports can include test names, stack traces and failure messages. Temporary-file output capture limits returned in-memory logs but is not a disk quota; untrusted or hostile test suites should run inside an external sandbox/container with resource limits.
