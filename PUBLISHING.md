# Publishing FlakeScope

Current source version: `0.3.0a10` (alpha). This is a source candidate; it is **not** a published PyPI release until the release workflow and project page confirm it.

## Existing GitHub repository

The public repository already exists at <https://github.com/danimm09/flakescope>. Do not create a second repository or run `git init` when applying this source archive.

1. Clone the existing repository (or make a backup of your current working tree).
2. Create a review branch, for example `git switch -c quality/flakescope-0.3.0a10`.
3. Extract the source archive over the working tree, preserving the existing `.git` directory.
4. Review `git status` and `git diff` before staging. Keep any unrelated local work.
5. Run the full validation commands below and inspect the resulting GitHub Actions checks after pushing the branch.

Suggested repository description:

> Local-first test reliability and runtime-regression intelligence for pytest and compatible JUnit XML reports.

Suggested topics: `python`, `pytest`, `flaky-tests`, `test-reliability`, `junit-xml`, `runtime-analysis`, `quality-engineering`, `developer-tools`, `github-actions`, `testing`.

## Validate before release

Run in a clean Python 3.11+ environment:

```bash
uv sync --locked --extra dev
uv run python -m compileall -q src tests benchmark

# Run the same isolated groups used by CI. Keep integration groups separate:
uv run python -m pytest --cov=runvariance --cov-report= -q tests/unit
uv run python -m pytest --cov=runvariance --cov-append --cov-report= -q tests/e2e
uv run python -m pytest --cov=runvariance --cov-append --cov-report= -q tests/integration/test_execution.py
uv run python -m pytest --cov=runvariance --cov-append --cov-report= -q tests/integration/test_junit_ingest.py
uv run python -m pytest --cov=runvariance --cov-append --cov-report= -q tests/integration/test_reports.py
uv run python -m pytest --cov=runvariance --cov-append --cov-report= -q tests/integration/test_storage.py
uv run python -m coverage report --fail-under=75

uv run ruff check .
uv run mypy src/runvariance
uv build --sdist --wheel
uv run python benchmark/run_benchmark.py
```

Then install the built wheel in a separate clean environment and check both CLI entry points:

```bash
flakescope version
runvariance version
flakescope --help
```

Before announcing a release, also:

- Confirm the GitHub Actions matrix passes on Ubuntu, Windows, and macOS for every supported Python version.
- Inspect CodeQL and dependency-review results; do not treat a green unit suite as a security certification.
- Validate JUnit fixtures and add sanitized exports from additional real runners when compatibility is claimed.
- Run `uv run python benchmark/run_benchmark.py`; publish the output only with its corpus revision, machine/runtime metadata, and exact invocation.
- Test the official GitHub Action in a separate consumer repository, not only inside this repository.
- Review the security policy, changelog, report schema, license, and release notes.
- Enable private vulnerability reporting in the repository's Security settings.

## Package and CLI names

Development and release dependencies are pinned in the committed `uv.lock`; CI and the tagged workflow enforce `uv sync --locked --extra dev`.

The product is **FlakeScope**. The Python distribution/import namespace remains `runvariance` for compatibility, so the package installation name is currently `runvariance`. The preferred CLI is `flakescope`; `runvariance` and `python -m runvariance` remain compatibility entry points.

Verify the `runvariance` distribution name and metadata directly on PyPI immediately before the first upload. Do not assume the package name is available or that an upload has already occurred.

## Build locally

```bash
python -m pip install --upgrade build
uv build --sdist --wheel
```

Artifacts are written to `dist/`.

## Publish through GitHub Actions

The repository contains `.github/workflows/publish.yml`. It publishes on `v*` tags using PyPI Trusted Publishing. Configure the matching PyPI trusted publisher for the `danimm09/flakescope` repository and the `pypi` GitHub environment before creating a tag.

The tag must match the version in `pyproject.toml`. For this candidate, that would be `v0.3.0a10` **only after** the complete release checklist passes. Do not publish an alpha merely because the package builds.

## Install after publication

Once the release is visible on PyPI:

```bash
python -m pip install runvariance
flakescope --help
# Compatibility:
runvariance --help
python -m runvariance --help
```

For isolated CLI installs, use `pipx install runvariance` or `uv tool install runvariance`.

## Current branch and candidate boundary

The public default branch currently declares `0.3.0a10`. The open compatibility PR [#6](https://github.com/danimm09/flakescope/pull/6) is a focused hardening patch: it improves Windows type portability, accepts Node.js `node:test` JUnit reports with direct `testcase` children, and adds a regression test. Its passing CI validates that patch on the PR branch; it does **not** mean a separate, complete `0.3.0a12` source archive has been synchronized into GitHub.

Do not create a `v0.3.0a12` tag from this PR branch unless the complete candidate tree is first synchronized and the exact tagged commit passes the release checks. The release workflow now also verifies that the installed module version matches the package metadata, runs lint/type checking, and executes the synthetic regression benchmark.
