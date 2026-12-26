# GitHub Actions integration

FlakeScope can write a concise Markdown summary to `GITHUB_STEP_SUMMARY` and generate self-contained HTML and JSON reports. By default, the reports are written under `runvariance-reports/`; the `--report-dir` option can override the destination for native pytest and JUnit-import workflows.

## Official composite action (recommended)

The repository includes `.github/actions/flakescope-action`. It installs the version of FlakeScope shipped with that action reference (not an unrelated moving `main` branch), runs the analysis, writes a job summary, and uploads the report directory as an artifact.

```yaml
name: Test reliability

on:
  push:
    branches: [main]
  pull_request:
    branches: [main]

permissions:
  contents: read

jobs:
  reliability:
    runs-on: ubuntu-latest
    timeout-minutes: 20
    steps:
      - uses: actions/checkout@v7
      - name: Analyze with FlakeScope
        uses: danimm09/flakescope/.github/actions/flakescope-action@v1
        with:
          mode: native
          runs: 10
          minimum-runs: 5
          random-order: true
          seed: ${{ github.run_id }}
          source-revision: ${{ github.sha }}
          report-dir: flakescope-reports
          # Add only after reviewing a baseline:
          # fail-on-flaky: true
```

The action uploads `flakescope-reports/` as the `flakescope-reports` artifact automatically. Do not add a second artifact-upload step unless you intentionally want a differently named or separately retained copy.

For development within this repository before tagging an action release, use the local action path:

```yaml
- uses: ./.github/actions/flakescope-action
```

For a non-Python project that already emits JUnit XML:

```yaml
- name: Analyze existing JUnit XML
  uses: danimm09/flakescope/.github/actions/flakescope-action@v1
  with:
    mode: import
    junit-path: artifacts/junit/run-*.xml
    minimum-runs: 5
    report-dir: flakescope-reports
    # Set only when each immediate parent directory is one complete suite run:
    # group-by-parent: true
```

The action does not infer that several XML files belong to one run. Each XML file is one observation by default; `group-by-parent` must be explicitly enabled when every immediate parent folder represents one complete suite run.

## Manual installation and invocation

After the package is published to PyPI, install the distribution and run it directly:

```yaml
- uses: actions/checkout@v7
- uses: actions/setup-python@v7
  with:
    python-version: "3.12"
- run: python -m pip install pytest runvariance
- name: Profile test reliability
  run: >-
    flakescope run --runs 10 --minimum-runs 5
    --random-order --seed "$((GITHUB_RUN_ID % 4294967296))"
    --source-revision "$GITHUB_SHA"
    --report-dir flakescope-reports
- name: Upload report
  if: always()
  uses: actions/upload-artifact@v7
  with:
    name: flakescope-reports
    path: flakescope-reports/
    if-no-files-found: ignore
    retention-days: 7
```

Before the first PyPI release, install from a reviewed, immutable Git tag or use the local composite action; do not install an unpinned moving branch in a reproducible CI workflow.

## Importing JUnit XML from other test runners

For Jest, Playwright, Maven, Gradle, Go tooling, .NET, or another runner, configure a JUnit-compatible XML reporter and then use either the action's `mode: import` or the CLI:

```bash
flakescope import "artifacts/junit/run-*.xml" \
  --minimum-runs 5 \
  --report-dir flakescope-reports \
  --source-revision "$GITHUB_SHA"
```

Each XML file represents a complete suite run unless `--group-by-parent` is supplied. When a suite is split across several files, use a dedicated directory for each run and group by parent. A single CI invocation normally provides only one observation; repeated runs or imported artifacts from equivalent executions are needed to build a multi-run history.

## Quality gates and security

Start in report-only mode. Review false positives and test-runner compatibility before enabling `fail-on-flaky: true` or `--fail-on-flaky`. Use least-privilege workflow permissions. The native runner executes project test code with the current runner user's permissions; FlakeScope is an orchestrator and analyzer, **not a sandbox**. Reports may contain test names, failure messages, and stack traces, so review them before sharing.
