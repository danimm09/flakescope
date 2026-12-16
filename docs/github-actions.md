# GitHub Actions integration

RunVariance can add a concise Markdown report to the GitHub Actions job summary through `GITHUB_STEP_SUMMARY`. The full self-contained HTML and JSON reports are written under `runvariance-reports/` by default.

## Official GitHub Action (recommended)

The simplest integration is the official FlakeScope action. It installs RunVariance, runs the analysis, writes the job summary, uploads the HTML report as an artifact, and can fail the job when flaky tests are detected:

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

      - name: Analyze test reliability with FlakeScope
        uses: danimm09/RunVariance/.github/actions/flakescope-action@v1
        with:
          mode: native
          runs: 10
          minimum-runs: 5
          random-order: true
          seed: ${{ github.run_id }}
          source-revision: ${{ github.sha }}
          # Opt in to a blocking quality gate only after establishing a baseline:
          # fail-on-flaky: true
          report-dir: runvariance-reports

      - name: Upload RunVariance reports
        if: always()
        uses: actions/upload-artifact@v7
        with:
          name: runvariance-reports
          path: runvariance-reports/
          if-no-files-found: ignore
          retention-days: 7
```

The action is also available locally at `.github/actions/flakescope-action/` via `uses: ./.github/actions/flakescope-action` before the first tagged release.

The first adoption stage should be report-only. After reviewing findings and false positives on your own test suite, add `fail-on-flaky: true` if inconsistent outcomes should fail the job. Do not start with a blocking check before establishing a baseline.

## Native pytest projects (manual steps)

If you prefer explicit steps instead of the action:

```yaml
name: Test reliability

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  reliability:
    runs-on: ubuntu-latest
    timeout-minutes: 20
    steps:
      - uses: actions/checkout@v7
      - uses: actions/setup-python@v7
        with:
          python-version: "3.12"
      - run: python -m pip install pytest
      - run: python -m pip install "https://github.com/danimm09/RunVariance/archive/refs/heads/main.zip"
      - name: Profile test reliability
        run: >-
          python -m runvariance run --runs 10 --minimum-runs 5
          --random-order --seed "$((GITHUB_RUN_ID % 4294967296))"
          --source-revision "$GITHUB_SHA"
      - name: Upload RunVariance reports
        if: always()
        uses: actions/upload-artifact@v7
        with:
          name: runvariance-reports
          path: runvariance-reports/
          if-no-files-found: ignore
          retention-days: 7
```

The first adoption stage should be report-only. After reviewing findings and false positives on your own test suite, add `--fail-on-flaky` if inconsistent outcomes should fail the job. Do not start with a blocking check before establishing a baseline.

## Any runner that exports JUnit XML

For projects using Jest, Playwright, JUnit, Maven, Gradle, Go tooling, or another runner, configure that runner to generate a JUnit-compatible XML report. RunVariance does not execute those frameworks; it imports their reports. Each XML file is one complete suite run by default. If a single suite run is split into multiple files, place those files inside a dedicated directory and use `--group-by-parent`.

```yaml
- name: Generate JUnit XML
  run: ./your-test-command-with-junit-reporter

- name: Import suite history
  if: always() && hashFiles('artifacts/junit/**/*.xml') != ''
  run: >-
    python -m runvariance import "artifacts/junit/run-*.xml"
    --minimum-runs 5 --source-revision "$GITHUB_SHA"
```

If you intentionally want the step to succeed when some report files are invalid but other complete runs remain, add `--allow-partial`. Without it, incomplete imports fail with exit code 3 to prevent a false-green CI result.

For actual history-based flakiness analysis, import multiple comparable suite runs for the same source revision and execution context. A single CI invocation normally produces only one observation; repeated runs or persisted artifacts are needed to build a multi-run history. If reports are generated per shard, prefer a layout such as `artifacts/junit/run-001/*.xml`, `run-002/*.xml`, and use `--group-by-parent`.

## Job summary and artifacts

When `GITHUB_STEP_SUMMARY` exists, RunVariance writes a Markdown summary automatically. `--github-summary` can request this explicitly, but it requires that environment variable. Upload reports as artifacts when the team needs the complete HTML result. Reports can include test names and captured failure messages; review them before sharing when suites process secrets or sensitive data.

## Security and policy

Use least-privilege workflow permissions. Treat test code as executable code: the native runner invokes pytest in child processes and is not a sandbox. Avoid running untrusted pull-request tests with access to deployment credentials.
