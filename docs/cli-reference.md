# CLI reference

Run `runvariance --help` for the installed command list and `<command> --help` for exact options.

| Command | Purpose |
|---|---|
| `init` | Create `.runvariance.toml`. |
| `doctor` | Check Python, project, configuration, and local write access. pytest is optional for JUnit imports. |
| `run [TARGET...]` | Repeat pytest in separate processes and analyze outcomes/timings. |
| `repeat [OPTIONS] -- COMMAND [ARG...]` | Repeat any external command and automatically import compatible JUnit XML. |
| `import REPORTS...` / `ingest-junit REPORTS...` | Import JUnit XML from an external test runner. |
| `history` | List stored sessions. |
| `analyze [SESSION_ID]` | Summarize a stored session. |
| `triage [SESSION_ID]` | Prioritize outcome instability, collection gaps, and runtime variability. |
| `report [SESSION_ID]` | Generate an HTML or JSON report. |
| `compare SESSION_A SESSION_B` | Compare outcomes, failure rates, mean durations, and observation counts. |
| `config-show` | Show effective configuration. |
| `version` | Print version. |

## `run`

```bash
runvariance run [TARGET...] --runs 10 --minimum-runs 5 --timeout 120
```

Important options:

- `--runs`: requested suite repetitions.
- `--minimum-runs`: valid PASS/FAIL observations required for a classification.
- `--random-order`: shuffle collected test order per repetition.
- `--seed`: unsigned 32-bit base seed; implies randomized order.
- `--source-revision`: commit SHA or source revision to associate with the session; falls back to `GITHUB_SHA` or `RUNVARIANCE_SOURCE_REVISION`.
- `--python`: explicit Python executable for pytest. By default RunVariance checks `RUNVARIANCE_PYTHON`, then project-local `.venv`, `venv`, and `env`, then the interpreter running RunVariance.
- `--no-store`: do not save session history to SQLite.
- `--fail-on-flaky`: exit with code 1 if any `FLAKY` tests are observed.
- `--allow-partial`: return success when at least some useful results were captured but one or more repetitions ended with a timeout or execution/collection error. Without this option, a partial session exits with code 3 so CI does not silently pass incomplete analysis.

## `import` / `ingest-junit`

```bash
python -m runvariance import "reports/run-*.xml" --minimum-runs 5
```

- `--minimum-runs`: minimum valid observations for a classification.
- `--project-name`: report label; defaults to config or current directory.
- `--source-revision`: source revision shared by the imported reports. `GITHUB_SHA` and `RUNVARIANCE_SOURCE_REVISION` are used as fallbacks.
- `--group-by-parent`: combine all XML files in each immediate parent directory into one suite run.
- JUnit `<failure>` maps to `FAILED`; `<error>` maps to `ERROR`; imported total duration is not phase-level timing.
- `--no-store`: do not persist the session.
- `--fail-on-flaky`: exit with code 1 when flaky tests are observed.
- `--allow-partial`: return success when some complete report runs were imported but one or more input reports/groups were invalid. In grouped mode, every XML file in a directory must parse successfully for that directory to count as a complete suite run; partial shards from an invalid group are discarded.

By default, one XML file is one complete suite run. See [JUnit XML ingestion](junit-ingestion.md) before importing multi-file or sharded reports.

## Exit codes

- `0`: analysis completed and no enabled failure policy was triggered.
- `1`: explicit quality gate triggered (for example `--fail-on-flaky`).
- `2`: invalid command or configuration.
- `3`: execution/import was incomplete or no usable result could be produced. `--allow-partial` opts into accepting a partial session when usable data remains.
- `4`: RunVariance internal/application error.

## `triage`

`--min-duration-cv` controls which otherwise stable tests are included for runtime variability. The default `0.5` means population standard deviation is at least half the observed mean duration. This is a review heuristic, not a performance regression verdict or predictive risk score. Lower it to broaden the list. Flaky tests and stable failures remain included regardless of this threshold.

## `repeat`

```bash
python -m runvariance repeat --runs 10 --minimum-runs 5 -- npx jest --ci --reporters=default --reporters=jest-junit
```

The command after `--` is executed directly (no shell) from the current project directory. A separate folder is created for every repetition below `--report-dir` (default `.runvariance/junit-runs`). Each process receives `RUNVARIANCE_RUN_INDEX`, `RUNVARIANCE_REPORT_DIR`, `RUNVARIANCE_JUNIT_FILE`, `JEST_JUNIT_OUTPUT_DIR`, and `JEST_JUNIT_OUTPUT_NAME`. Use `{run}`, `{run_dir}`, or `{junit_file}` placeholders in command arguments when the runner accepts an output path on its command line. All XML files found within one repetition folder are treated as one complete suite run.

Options:

- `--runs`: number of command repetitions (defaults to project configuration).
- `--timeout`: seconds allowed for each command execution.
- `--minimum-runs`: valid observations required for a classification.
- `--report-dir`: base directory for per-run JUnit reports. A unique session subfolder is created; existing files are not overwritten.
- `--accept-exit-code`: additional exit codes accepted when JUnit reports exist. Exit codes `0` and `1` are accepted by default because many test runners return `1` for assertion failures. Repeat this option for multiple additional codes (for example a runner-specific non-zero test-failure code).
- `--no-store`, `--fail-on-flaky`, `--allow-partial`, `--github-summary`, and `--source-revision` behave like the corresponding `run` options.

Exit codes `0` and `1` from the external command are treated as normal test outcomes if JUnit reports are present (many runners return `1` when tests fail). Other exit codes, timeouts, missing reports, and invalid XML make the session partial or failed. The command must be non-interactive. To use shell syntax, explicitly invoke a shell (for example `bash -lc` or `powershell -NoProfile -Command`) and consider the platform-specific command differences.

The built-in environment variables are conveniences, not automatic runner plugins. Configure the selected runner to write JUnit XML to `RUNVARIANCE_JUNIT_FILE`, `RUNVARIANCE_REPORT_DIR`, or its own supported environment variable.


## Report output directories

- `flakescope run --report-dir PATH` overrides the final HTML/JSON report directory for a native pytest analysis.
- `flakescope import ... --report-dir PATH` overrides the final HTML/JSON report directory for imported JUnit runs.
- `flakescope repeat --report-dir PATH` remains the location for per-repetition JUnit XML files; use `--output-dir PATH` for the final HTML/JSON reports. The two paths are intentionally separate.
