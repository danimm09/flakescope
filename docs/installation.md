# Installation

RunVariance is a Python CLI and is designed for Windows, macOS, and Linux. It requires Python 3.11 or newer. The native pytest runner also needs pytest installed in the target project's Python environment. JUnit XML import does not require pytest.

## Recommended: install in the project virtual environment

### Windows (PowerShell)

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install "https://github.com/danimm09/RunVariance/archive/refs/heads/main.zip" pytest
.\.venv\Scripts\python.exe -m runvariance doctor
```

### macOS and Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install "https://github.com/danimm09/RunVariance/archive/refs/heads/main.zip" pytest
python -m runvariance doctor
```

A stable PyPI release has not yet been published. The command above installs the current GitHub alpha. RunVariance itself requires Python 3.11+. For native pytest execution, the selected project interpreter must also be Python 3.11+; for older project interpreters, export JUnit XML and use the importer.

## Use RunVariance from a separate Python environment

When the CLI is installed outside the project environment, RunVariance looks for pytest in `.venv`, `venv`, or `env` at the project root. On Windows it checks the standard `Scripts\python.exe` path; on macOS and Linux it checks `bin/python` and `bin/python3`. If your environment is elsewhere, specify it explicitly:

```bash
python -m runvariance run --python /absolute/path/to/python --runs 10
```

PowerShell example:

```powershell
python -m runvariance run --python .\.venv\Scripts\python.exe --runs 10
```

You can also set `RUNVARIANCE_PYTHON` to an interpreter path. The command-line `--python` option has the highest priority.

## JUnit-only installation

For projects using a non-Python test runner, install RunVariance without pytest and import compatible JUnit XML:

```bash
python -m pip install "https://github.com/danimm09/RunVariance/archive/refs/heads/main.zip"
python -m runvariance import reports/run-001.xml --no-store
```

## Install from source (contributors)

```bash
git clone https://github.com/danimm09/RunVariance.git
cd RunVariance
python -m venv .venv
# Activate the virtual environment, then:
python -m pip install -e ".[dev]"
python -m pytest
```

## Verify installation

```bash
python -m runvariance version
python -m runvariance --help
```
