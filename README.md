<div align="center">
  <img src="assets/runvariance-banner.svg" alt="FlakeScope — Test Reliability and Runtime Variance" width="100%" />

  <h1>FlakeScope</h1>
  <p><strong>Test Reliability & Runtime Intelligence</strong></p>

  <p>
    <a href="https://github.com/danimm09/RunVariance/actions/workflows/ci.yml"><img src="https://github.com/danimm09/RunVariance/actions/workflows/ci.yml/badge.svg" alt="CI" /></a>
    <a href="LICENSE"><img src="https://img.shields.io/badge/license-Apache--2.0-blue.svg" alt="Apache 2.0" /></a>
    <img src="https://img.shields.io/badge/python-3.11%2B-3776AB.svg" alt="Python 3.11+" />
    <img src="https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux-555555.svg" alt="Windows macOS Linux" />
    <img src="https://img.shields.io/badge/status-alpha-orange.svg" alt="Alpha" />
  </p>
  <p>
    <a href="#demo"><strong>Live Demo</strong></a> ·
    <a href="docs/getting-started.md">Getting started</a> ·
    <a href="docs/cli-reference.md">CLI reference</a> ·
    <a href="docs/architecture.md">Architecture</a> ·
    <a href="docs/engineering.md">Engineering</a> ·
    <a href="docs/roadmap.md">Roadmap</a> ·
    <a href="docs/junit-ingestion.md">JUnit integrations</a> ·
    <a href="CONTRIBUTING.md">Contributing</a> ·
    <a href="CODE_OF_CONDUCT.md">Code of conduct</a>
  </p>
</div>

FlakeScope is a local-first, open-source tool for analyzing **test outcome reliability and runtime variability** across repeated test-suite executions. It helps developers and QA/engineering teams identify inconsistent results, missing tests, unstable durations, and failure patterns using evidence they can inspect.

It is designed to work on **Windows, macOS, and Linux** wherever a supported Python interpreter is available. It can analyze Python projects by running pytest directly, and it can analyze projects in other languages by importing compatible JUnit XML reports.

> **Project status: alpha.** The CLI, native pytest runner, JUnit XML importer, local history, and reports are implemented. The compatibility matrix is configured in GitHub Actions, but a green result on every operating system and Python version must be confirmed by the repository's CI after publication. Review [known limitations](#scope-and-limitations) before using it as a required production gate.

---

## Why FlakeScope?

A test suite can be green on one run and red on the next. A test may pass while its duration varies dramatically. A test may also disappear from a subset of runs because of collection or environment differences.

FlakeScope helps answer:

- Which tests produced both passing and failing outcomes?
- Which tests failed consistently, and which have too few observations to classify?
- Which tests are slow or have unusually variable runtimes?
- Are setup, test-call, or teardown phases responsible for runtime changes? *(pytest runner)*
- Which tests were not observed in every completed suite run?
- Can an order-dependent failure be reproduced from a recorded random seed?
- What evidence should a developer inspect first?

### Product principles

- **Local-first:** no account, cloud service, telemetry, or hosted dashboard is required.
- **Cross-platform:** built with Python's standard process, path, and SQLite interfaces; Windows, macOS, and Linux are covered by the CI matrix.
- **Multi-ecosystem:** native execution currently uses pytest; other runners can be analyzed when they export compatible JUnit XML.
- **Evidence, not guesses:** an inconsistent result is not automatically assigned a speculative root cause.
- **Reproducible:** randomized pytest ordering is optional and records its seed.
- **Transparent:** the JSON export preserves observations so results can be inspected or processed elsewhere.
- **Safe by default:** reports are generated locally, dynamic HTML is escaped, and JUnit DTD/entity declarations are rejected.

## Supported platforms and project types

### Operating systems

| Platform | Intended support | Notes |
|---|---|---|
| Windows 10/11 | Yes | PowerShell and Windows Python virtual environments are supported. |
| macOS | Yes | Intel and Apple Silicon depend on the Python distribution installed. |
| Linux | Yes | Common x86-64 and ARM64 Python environments should work; the configured hosted-runner matrix verifies Ubuntu x64. |
| Other Unix-like systems | Best effort | If Python 3.11+ and dependencies install, the CLI may work, but these platforms are not part of the current CI matrix. |

### Python versions

The FlakeScope CLI requires **Python 3.11 or newer**. Its native pytest plugin is loaded inside the target project's Python interpreter, which must also be Python 3.11+ for direct execution. If an older Python project cannot use that interpreter, generate JUnit XML with its own runner and use the importer instead. The project CI matrix targets CPython 3.11, 3.12, 3.13, 3.14, and 3.15 on Windows, macOS, and Ubuntu Linux. See the [Python release status](https://devguide.python.org/versions/) for supported interpreter branches.

### Project ecosystems

| Project / ecosystem | How FlakeScope analyzes it |
|---|---|
| Python + pytest | Runs the suite repeatedly and captures pytest phases directly. |
| JavaScript / TypeScript | Repeats Jest/Playwright commands through `repeat` when configured for JUnit output, or imports existing reports. |
| Java / Kotlin / JVM | Repeats Maven/Gradle commands with per-run JUnit output, or imports existing reports. |
| Go | Repeats a `gotestsum` command or imports its JUnit XML output. |
| Rust | Repeats a JUnit-enabled `cargo-nextest` command or imports existing XML. |
| PHP, Ruby, .NET, Dart/Flutter, Swift/XCTest, Scala, Elixir, Haskell, Perl, R, C/C++, mobile, embedded, and other projects | Repeats the existing runner when it can write a compatible JUnit XML report, or imports reports already generated. |
| Monorepos | Can analyze multiple project ecosystems independently and import reports from multiple runners. |

**Important distinction:** FlakeScope does not contain native adapters for Jest, Playwright, Maven, Gradle, Go, Rust, PHPUnit, .NET, or mobile test runners. Its generic `repeat` command invokes the command you supply, sets per-run report paths, and imports the resulting JUnit XML. Your existing runner still executes the tests. JUnit XML has several dialects, so validate your runner's report format before relying on it in a required CI gate.

Project detection is a convenience, not a build-system parser: `doctor` checks common marker files in the current directory across ecosystems including Python, JavaScript/TypeScript, JVM, Go, Rust, PHP, Ruby, .NET, Dart/Flutter, Swift, Scala, Elixir, Haskell, Perl, R and C/C++. For a monorepo with nested applications, run `doctor` and the relevant analysis from each package directory, or import reports from the whole workspace. You can always pass explicit test targets or report paths.

---

## Get started in a few minutes

You need [Python 3.11+](https://www.python.org/downloads/) and access to the project you want to analyze. For a Python project, install pytest in the project environment. For any other test runner, generate JUnit XML and import it.

### 1. Install FlakeScope

Once published to PyPI, install the latest release:

```bash
python -m pip install runvariance
```

Until the first stable PyPI release, install the current alpha directly from GitHub:

```bash
python -m pip install "https://github.com/danimm09/RunVariance/archive/refs/heads/main.zip"
```

You can also install with [`pipx`](https://pypa.github.io/pipx/) or [`uv tool`](https://docs.astral.sh/uv/concepts/tools/) for an isolated CLI:

```bash
pipx install runvariance
# or
uv tool install runvariance
```

## Public demo

See FlakeScope in action without installing anything:

- **Interactive demo report:** [examples/demo-report.html](examples/demo-report.html) — a self-contained HTML report with synthetic data clearly labeled as a demo. It includes search, filters, sorting, execution history, statistics, recommendations, and theme switching.
- **20–30 second walkthrough:** a suite with a flaky test, the FlakeScope analysis, and the final HTML report. (Demo video/GIF coming soon.)

The demo data is synthetic and identified as such; it is not benchmark evidence. See the [public benchmark corpus](benchmark/README.md) for reproducibility claims.

If you prefer the `runvariance run` command to use the same interpreter as the CLI, install it inside the project's virtual environment. If FlakeScope is installed separately, it will look for pytest in the project's `.venv`, `venv`, or `env` folders; you can also pass `--python` explicitly.

### 2. Open your project and check it

```bash
cd path/to/your-project
python -m runvariance doctor
```

`doctor` checks the Python environment, writable project storage, detects common ecosystem markers, and explains whether the native pytest runner or JUnit XML import is the suitable route.

### 3A. Analyze a Python + pytest project

Install pytest in the project environment if it is not already available:

```bash
python -m pip install pytest
```

Run ten repetitions:

```bash
python -m runvariance run --runs 10 --minimum-runs 5
```

The `runvariance` executable is also installed as a shortcut. `python -m runvariance` is useful when shell PATH configuration differs between machines.

### 3B. Analyze another language or test runner

Configure your runner to emit JUnit XML for each complete suite run, then import those files:

```bash
python -m runvariance import "artifacts/junit/run-*.xml" --minimum-runs 5
```

Or let RunVariance repeat the external runner and collect one JUnit report set per run. For example, once Jest is configured with `jest-junit`:

```bash
python -m runvariance repeat --runs 10 --minimum-runs 5 -- npx jest --ci --reporters=default --reporters=jest-junit
```

RunVariance automatically sets `JEST_JUNIT_OUTPUT_DIR` and `JEST_JUNIT_OUTPUT_NAME` for each repetition. It also exposes `RUNVARIANCE_REPORT_DIR`, `RUNVARIANCE_JUNIT_FILE`, and `RUNVARIANCE_RUN_INDEX` for other runners.

Each imported XML file is treated as one suite report. If a single run produces multiple XML files (for example one per test class or shard), the `repeat` command groups all reports created in that run automatically. For existing reports, put all files from each suite run in a dedicated directory and add `--group-by-parent`:

```bash
python -m runvariance import artifacts/junit --group-by-parent --minimum-runs 5
```

See [language and runner examples](#language-and-runner-examples) and the [JUnit ingestion guide](docs/junit-ingestion.md).

### 4. Open the report

By default, FlakeScope writes a self-contained HTML report and a JSON report to `runvariance-reports/`, and saves local history in `.runvariance/history.db`.

```bash
python -m runvariance history
python -m runvariance triage
python -m runvariance report --format html
```

Open the generated `report-<session-id>.html` file in any modern browser. No web server or internet connection is required.

---

## Choose the workflow that fits your project

| Your situation | Recommended workflow |
|---|---|
| You maintain a Python project using pytest | `runvariance run --runs 10` |
| You use JavaScript, Java, Go, Rust, PHP, Ruby, or .NET | Use `runvariance repeat` around your existing runner and configure its JUnit output, or import existing reports |
| You have a monorepo | Run analysis per package, or collect each runner's reports and import them together |
| You only want to inspect a report without saving local history | Add `--no-store` |
| You need a CI quality gate | First collect a baseline; later opt into `--fail-on-flaky` |
| You need a separate Python environment | Let RunVariance auto-detect `.venv`/`venv`, or pass `--python PATH` |

FlakeScope does not replace your existing test framework. Its `repeat` command launches your runner as a child process (without a shell), creates one report folder per repetition, and imports compatible JUnit XML automatically. Alternatively, `import` analyzes reports produced elsewhere. This avoids maintaining a different native adapter for every language.

---

## Installation by operating system

The package itself is platform-independent Python. The commands below create an isolated environment so dependencies do not conflict with other projects. You do not need to activate the virtual environment if you call its Python executable directly.

### Windows (PowerShell)

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install "https://github.com/danimm09/RunVariance/archive/refs/heads/main.zip" pytest
.\.venv\Scripts\python.exe -m runvariance doctor
.\.venv\Scripts\python.exe -m runvariance run --runs 10 --minimum-runs 5
```

Activation is optional. Calling `.venv\Scripts\python.exe` directly also works and avoids PowerShell execution-policy issues.

### macOS (zsh/bash)

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install "https://github.com/danimm09/RunVariance/archive/refs/heads/main.zip" pytest
python -m runvariance doctor
python -m runvariance run --runs 10 --minimum-runs 5
```

### Linux (bash/zsh)

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install "https://github.com/danimm09/RunVariance/archive/refs/heads/main.zip" pytest
python -m runvariance doctor
python -m runvariance run --runs 10 --minimum-runs 5
```

On Debian/Ubuntu, the `venv` support package may need to be installed by your system package manager if Python reports that `ensurepip` is unavailable. Use your distribution's documented Python installation method.

### Install from a local checkout

```bash
git clone https://github.com/danimm09/RunVariance.git
cd RunVariance
python -m venv .venv
# Activate .venv, or call its Python executable directly.
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
python -m pytest
```

---

## Everyday commands

| Command | What it does |
|---|---|
| `python -m runvariance doctor` | Detects the project and checks the environment. |
| `python -m runvariance init` | Creates `.runvariance.toml` with starter settings. |
| `python -m runvariance run` | Repeats pytest and analyzes outcomes and timings. |
| `python -m runvariance repeat -- COMMAND ...` | Repeats any external test command and imports JUnit XML output. |
| `python -m runvariance import REPORTS...` | Imports compatible JUnit XML from any runner. |
| `python -m runvariance history` | Lists previously stored analysis sessions. |
| `python -m runvariance analyze` | Summarizes the latest session. |
| `python -m runvariance triage` | Prioritizes tests that need investigation. |
| `python -m runvariance report` | Exports the latest session as HTML or JSON. |
| `python -m runvariance compare ID_A ID_B` | Compares two sessions. |
| `python -m runvariance config-show` | Displays effective configuration. |
| `python -m runvariance --help` | Shows command help. |

Full details: [CLI reference](docs/cli-reference.md).

## Language and runner examples

These examples show how to generate input reports. They do not make RunVariance responsible for installing, configuring, or executing the external runner. Use one output directory per **complete repeated suite run**.

### Universal external-command mode

`repeat` runs the command after `--` without invoking a shell. It creates a unique session directory with `run-001`, `run-002`, and so on. Every run receives:

| Environment variable | Purpose |
|---|---|
| `RUNVARIANCE_RUN_INDEX` | One-based repetition index. |
| `RUNVARIANCE_REPORT_DIR` | Unique directory for this repetition. |
| `RUNVARIANCE_JUNIT_FILE` | Suggested path for a single JUnit XML report (`results.xml`). |
| `JEST_JUNIT_OUTPUT_DIR` | Convenience output directory for `jest-junit`. |
| `JEST_JUNIT_OUTPUT_NAME` | `results.xml`, used with `jest-junit`. |

Command arguments may contain `{run}`, `{run_dir}`, and `{junit_file}` placeholders. Exit codes `0` and `1` are accepted by default when reports exist; use `--accept-exit-code CODE` for additional runner-specific test-failure codes. On Windows, many JavaScript package managers expose `npx`/`pnpm` as `.cmd` launchers. Because RunVariance deliberately does not invoke a shell, call those through `cmd /c` in PowerShell:

```powershell
python -m runvariance repeat --runs 10 --minimum-runs 5 -- cmd /c npx jest --ci --reporters=default --reporters=jest-junit
```

On macOS/Linux, call the executable directly:

```bash
python -m runvariance repeat --runs 10 --minimum-runs 5 -- npx jest --ci --reporters=default --reporters=jest-junit
```

For example, the Go `gotestsum` reporter accepts an output filename directly:

```bash
python -m runvariance repeat --runs 10 --minimum-runs 5 -- gotestsum --junitfile {junit_file} -- ./...
```

For a Playwright config, point its built-in JUnit reporter at `process.env.RUNVARIANCE_JUNIT_FILE`. For any other runner, configure its report destination using the environment variables or placeholders above. The command must be non-interactive; RunVariance does not use a shell, so shell pipes, redirects, and `&&` must be handled by an explicit shell command if needed. If a runner returns a non-zero code other than `1` for a test failure, add its code with `--accept-exit-code CODE` so the JUnit results can still be analyzed.

```bash
python -m runvariance repeat --runs 10 --minimum-runs 5 -- npx playwright test
```

### JavaScript / TypeScript — Jest

Install the `jest-junit` reporter and configure it in `jest.config.cjs`:

```javascript
module.exports = {
  reporters: ["default", "jest-junit"],
};
```

Run the suite through `repeat`. RunVariance supplies `JEST_JUNIT_OUTPUT_DIR` and `JEST_JUNIT_OUTPUT_NAME` automatically for each repetition:

```bash
python -m runvariance repeat --runs 10 --minimum-runs 5 -- npx jest --ci --reporters=default --reporters=jest-junit
```

See the [jest-junit configuration reference](https://github.com/jest-community/jest-junit#configuration).

### JavaScript / TypeScript — Playwright

Playwright Test includes a JUnit reporter. Point it at `RUNVARIANCE_JUNIT_FILE` in `playwright.config.ts`:

```typescript
import { defineConfig } from "@playwright/test";

export default defineConfig({
  reporter: [["junit", { outputFile: process.env.RUNVARIANCE_JUNIT_FILE ?? "results.xml" }]],
});
```

Then run:

```bash
python -m runvariance repeat --runs 10 --minimum-runs 5 -- npx playwright test
```

See [Playwright reporters](https://playwright.dev/docs/test-reporters).

### Java / Kotlin — Maven Surefire

Maven Surefire writes XML reports under `target/surefire-reports/` by default. Configure a per-run destination in your POM using the environment variable supplied by RunVariance:

```xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-surefire-plugin</artifactId>
  <configuration>
    <reportsDirectory>${env.RUNVARIANCE_REPORT_DIR}</reportsDirectory>
  </configuration>
</plugin>
```

Then run:

```bash
python -m runvariance repeat --runs 10 --minimum-runs 5 -- mvn test
```

See [Maven Surefire reports](https://maven.apache.org/surefire/maven-surefire-plugin/).

### Java / Kotlin — Gradle

Gradle test tasks generate JUnit-compatible XML, commonly under `build/test-results/<task-name>/`. In `build.gradle.kts`, configure each `Test` task to use the report directory supplied by RunVariance:

```kotlin
import org.gradle.api.tasks.testing.Test

tasks.withType<Test>().configureEach {
    reports.junitXml.outputLocation.set(
        layout.dir(provider {
            file(System.getenv("RUNVARIANCE_REPORT_DIR") ?: "$buildDir/test-results/$name")
        })
    )
}
```

Then run:

```bash
python -m runvariance repeat --runs 10 --minimum-runs 5 -- ./gradlew test
```

See [Gradle test reporting](https://docs.gradle.org/current/userguide/java_testing.html).

### Go — gotestsum

Install gotestsum using its [official instructions](https://github.com/gotestyourself/gotestsum), then let RunVariance supply a unique filename each time:

```bash
python -m runvariance repeat --runs 10 --minimum-runs 5 -- gotestsum --junitfile {junit_file} -- ./...
```

### Rust — cargo-nextest

Configure a JUnit output path in `.config/nextest.toml`:

```toml
[profile.ci.junit]
path = "target/nextest/ci/junit.xml"
```

Run the suite with `cargo nextest run --profile ci`, then copy the generated file into a unique `artifacts/junit/run-00N/` folder before the next repetition. Import the directory with `--group-by-parent` if each run contains multiple files.

See [cargo-nextest JUnit support](https://www.nexte.st/docs/machine-readable/junit/).

### pytest as an external JUnit producer

The native `run` command provides richer pytest phase information. If you prefer to use the generic wrapper, pytest can also export JUnit XML:

```bash
python -m runvariance repeat --runs 10 --minimum-runs 5 -- python -m pytest --junit-xml={junit_file}
```

See [pytest JUnit XML output](https://docs.pytest.org/en/stable/how-to/output.html#creating-junitxml-format-files).

### PHP — PHPUnit

PHPUnit can write JUnit XML directly:

```bash
python -m runvariance repeat --runs 10 --minimum-runs 5 -- vendor/bin/phpunit --log-junit {junit_file}
```

### Ruby — RSpec

Add the `rspec_junit_formatter` gem to your bundle, then use the `{junit_file}` placeholder:

```bash
bundle add rspec_junit_formatter
python -m runvariance repeat --runs 10 --minimum-runs 5 -- bundle exec rspec --format RSpecJunitFormatter --out {junit_file}
```

### .NET — dotnet test

Add the `JunitXml.TestLogger` NuGet package to the test project, then pass the output path through the logger option:

```powershell
dotnet add package JunitXml.TestLogger
python -m runvariance repeat --runs 10 --minimum-runs 5 -- dotnet test --logger:"junit;LogFilePath={junit_file}"
```

In PowerShell, quote the placeholder if the command parser requires it.

### C / C++ and other native projects

Test frameworks such as GoogleTest and Catch2 can emit XML, but their default XML is not always JUnit XML. Use a JUnit-compatible reporter or converter, validate a sanitized output sample, then import it. Do not pass GoogleTest XML directly unless the generated document uses the supported `<testsuite>` / `<testsuites>` testcase structure.

### Any other ecosystem

If your test runner can export a compatible `<testsuite>` or `<testsuites>` XML document, try importing it:

```bash
python -m runvariance import path/to/report.xml --no-store
```

If parsing fails or identities/outcomes are mapped incorrectly, open an issue and attach a sanitized minimal report. Do not upload reports containing credentials, personal data, proprietary test output, or other sensitive values.

---

## How the analysis works

### Outcome classification

| Status | Meaning |
|---|---|
| `STABLE_PASS` | Enough valid observations were collected and all passed. |
| `STABLE_FAIL` | Enough valid observations were collected and all failed. |
| `FLAKY` | Both PASS and FAIL were observed for the same stable test identity. |
| `INCONCLUSIVE` | There are too few valid observations to classify the outcome. |
| `ERROR` | The observation represents an execution error rather than a normal pass/fail result. |

A test that fails every time is not classified as flaky. A test that passes ten times is not proven to be stable forever. `FLAKY` describes observed inconsistency; it does not identify a root cause.

### Runtime analysis

RunVariance calculates descriptive statistics from observed durations, including mean, median, p95, standard deviation, median absolute deviation (MAD), and coefficient of variation (CV). pytest execution also records setup, call, and teardown phases. JUnit reports usually provide only total testcase duration, so phase-level breakdown is not inferred for imported reports.

### Randomized test order

```bash
python -m runvariance run --runs 20 --minimum-runs 10 --random-order --seed 42017
```

Randomized order is opt-in. The session records a base seed and the seed used by each repetition. Replaying a seed requires the same collected test set and compatible pytest/plugin behavior. A failure under randomized order is evidence of order sensitivity, not proof of a specific dependency.

### CI quality gate

Start with report-only use. After reviewing your suite's baseline and false positives, explicitly opt in to:

```bash
python -m runvariance run --runs 10 --minimum-runs 5 --fail-on-flaky
```

Incomplete analyses fail closed with exit code `3` by default. `--allow-partial` is an explicit opt-in when a workflow intentionally accepts remaining complete observations after one or more failed runs/reports.

---

## Configuration

Create a starter configuration:

```bash
python -m runvariance init
```

Edit `.runvariance.toml`:

```toml
[project]
name = "my-project"

[execution]
runs = 10
timeout = 120
continue_on_error = true
random_order = false
# seed = 42017

[analysis]
minimum_runs = 5

[report]
formats = ["terminal", "html", "json"]
output_dir = "runvariance-reports"

[storage]
enabled = true
database = ".runvariance/history.db"

[pytest]
# Standard pytest discovery is used when this is an empty list.
test_paths = []
```

The explicit `--runs`, `--timeout`, and `--minimum-runs` CLI options override configuration values. See [configuration reference](docs/configuration.md).

---

## GitHub Actions

The recommended integration is the official FlakeScope action (`.github/actions/flakescope-action`). It installs FlakeScope, runs the analysis, writes a GitHub Actions job summary, uploads the self-contained HTML report as an artifact, and can fail the job when flaky tests are detected:

```yaml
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

Before the first tagged release, use the action locally from the same repository:

```yaml
- uses: ./.github/actions/flakescope-action
```

For other languages, generate JUnit XML in the test job, then use `mode: import` with the action, or run `python -m runvariance import` manually. See [GitHub Actions integration](docs/github-actions.md).

The repository also includes a CI matrix for Windows, macOS, and Ubuntu, along with supported Python versions. The actual matrix results are visible in the [Actions tab](https://github.com/danimm09/RunVariance/actions) after the project is published and workflows run. The matrix is configured for Windows, macOS, and Ubuntu across CPython 3.11–3.15; this local development session has only executed on Linux, so do not treat the other hosted-runner results as verified until the workflows finish.

---

## Data, privacy, and security

- No telemetry or remote service is required.
- SQLite history and reports are stored in the project directory by default.
- FlakeScope does not import JUnit `system-out` or `system-err` by default because they may contain secrets.
- JUnit files have a 100 MiB size limit; DTD and entity declarations are rejected.
- HTML report content is escaped and assets are self-contained.
- Test execution is **not sandboxed**. Running tests can execute arbitrary code with the permissions of the current user. Do not run untrusted tests with deployment secrets or privileged credentials.
- Review reports before sharing them; failure messages and test identifiers can contain sensitive data.

See [Security policy](SECURITY.md) and [security design](docs/security.md).

## Scope and limitations

- Native pytest execution captures setup/call/teardown phases. The generic `repeat` command can launch any non-interactive runner that emits compatible JUnit XML, but does not parse runner-specific proprietary formats.
- Other runners must export a compatible JUnit XML report; XML dialects and test identity formats differ between tools.
- Retry-specific vendor extensions (for example custom flaky retry nodes) are not normalized into individual attempts yet.
- One XML file is one complete suite run by default. Use `--group-by-parent` for multi-file suite runs arranged in one folder per run.
- JUnit import durations are testcase totals; setup/call/teardown phase timing is available only through the native pytest adapter.
- Each pytest repetition is a separate process, not a fully isolated container. External databases, services, filesystem state, ports, and child processes can still be shared.
- Runtime statistics are descriptive, not a calibrated performance regression model.
- The current release is alpha; Windows/macOS CI and real-world runner dialects must be confirmed before treating the tool as a production control.

## Roadmap

- [x] Local pytest runner and phase capture.
- [x] JUnit XML import and multi-file grouping.
- [x] Outcome and runtime-variance analysis.
- [x] Local SQLite history and session comparisons.
- [x] HTML, JSON, terminal, and GitHub Actions summaries.
- [x] Reproducible randomized pytest order.
- [x] Broader JUnit dialect compatibility fixtures from real test runners.
- [x] Native adapters beyond pytest, based on user demand.
- [x] Larger cross-platform integration suite and published benchmark corpus.
- [x] Reliability Fingerprints (deterministic failure-pattern clustering).
- [x] Runtime Regression Intelligence (cross-session duration regression detection).
- [ ] Stable 1.0 API and release after real-world validation.

## Contributing

Bug reports, sanitized JUnit samples, compatibility reports, tests, and documentation improvements are welcome. Read [CONTRIBUTING.md](CONTRIBUTING.md) and [docs/contributing.md](docs/contributing.md) for the full contributor guide. Use the issue templates under [`.github/ISSUE_TEMPLATE/`](.github/ISSUE_TEMPLATE/) and the [pull request template](.github/pull_request_template.md). All contributors must follow our [Code of Conduct](CODE_OF_CONDUCT.md). Do not attach confidential reports or secrets.

## License

FlakeScope is released under the [Apache License 2.0](LICENSE).

---

<div align="center">
  <sub>Built for developers who want evidence, reproducibility, and more trustworthy test suites.</sub>
</div>
