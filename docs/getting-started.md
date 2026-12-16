# Getting started

## 1. Install

Python 3.11 or newer is required. RunVariance works on Windows, macOS, and Linux. Create a virtual environment and install the CLI from GitHub (the PyPI release is not published yet).

Windows PowerShell:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install "https://github.com/danimm09/RunVariance/archive/refs/heads/main.zip" pytest
```

macOS/Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install "https://github.com/danimm09/RunVariance/archive/refs/heads/main.zip" pytest
```

## 2. Detect your project

From the repository root:

```bash
python -m runvariance doctor
```

RunVariance detects common project markers. It runs pytest directly for Python projects. For other languages or runners, it imports compatible JUnit XML reports.

## 3A. Analyze a Python/pytest project

```bash
python -m runvariance run --runs 10 --minimum-runs 5
```

RunVariance uses pytest discovery settings from the project when no explicit target paths are passed. If the CLI is installed separately, it searches project-local `.venv`, `venv`, and `env` folders for a Python interpreter with pytest. You can override this with `--python PATH`.

## 3B. Analyze another project type

Configure the project's test runner to write JUnit XML reports. For an automated repeated run, wrap the command with `repeat` and use the `{junit_file}` placeholder or the environment variable `RUNVARIANCE_JUNIT_FILE` in the runner configuration. For existing reports, each XML file is one complete suite run by default:

```bash
python -m runvariance import "artifacts/junit/run-*.xml" --minimum-runs 5
```

When one run produces multiple XML files, put those files in a folder named for that run and use `--group-by-parent`:

```bash
python -m runvariance import artifacts/junit --group-by-parent --minimum-runs 5
```

Example: `python -m runvariance repeat --runs 10 --minimum-runs 5 -- gotestsum --junitfile {junit_file} -- ./...`. See [JUnit XML ingestion](junit-ingestion.md) for runner configuration and grouping rules.

## 4. Inspect the results

```bash
python -m runvariance history
python -m runvariance triage
python -m runvariance report --format html
```

Open the generated HTML file in a browser. Reports are local and self-contained. Read [classification semantics](detection-engine.md) before turning findings into a required CI policy.

## 5. Works with more than one project language

RunVariance is a Python command-line application, but the project being analyzed does not have to be written in Python. Native execution currently uses pytest. For other languages, keep using your existing test runner and configure it to export JUnit XML. See [JUnit XML ingestion](junit-ingestion.md) for examples covering Jest, Playwright, Maven Surefire, Gradle, Go, Rust, and pytest. For PHP, Ruby, .NET, mobile, and embedded projects, use a runner or reporter that emits a compatible JUnit XML report.

## 6. Windows, macOS, and Linux

Use the platform-specific installation commands in the [installation guide](installation.md). The CLI uses Python's cross-platform path and process APIs; CI is configured for Windows, macOS, and Ubuntu. Always check the repository's [latest CI runs](https://github.com/danimm09/RunVariance/actions) for the actual platform/version results before relying on a given combination in production.
