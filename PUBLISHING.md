# Publishing FlakeScope

Current source version: `0.3.0a9` (alpha). This version has not been published to PyPI yet.

## Publish the source repository to GitHub

1. Create a **public** repository named `RunVariance` under `danimm09`.
2. Create it empty: do not pre-create a README, license, or `.gitignore`, because those files are already included here.
3. Extract the source archive, open PowerShell in the extracted `RunVariance` folder, and run:

```powershell
git init
git branch -M main
git add .
git commit -m "Initial release: FlakeScope 0.3.0a9"
git remote add origin https://github.com/danimm09/RunVariance.git
git push -u origin main
```

If you already configured a remote, inspect it with `git remote -v` and update it with `git remote set-url origin https://github.com/danimm09/RunVariance.git` rather than adding a second `origin`.

Suggested GitHub repository description:

> Local-first test reliability and runtime-variance analysis across pytest and compatible JUnit XML reports.

Suggested topics: `python`, `pytest`, `flaky-tests`, `test-reliability`, `junit-xml`, `runtime-analysis`, `quality-engineering`, `developer-tools`, `github-actions`, `testing`.

## Before the first public release

1. Confirm the repository URL and package name are correct.
2. Wait for the GitHub Actions CI matrix to pass on Linux, Windows, and macOS; inspect CodeQL results.
3. Validate installation from both wheel and source distribution in clean environments.
4. Test supported JUnit XML dialects using fixtures exported by real runners. See `tests/fixtures/junit/` and `tests/unit/test_junit_compatibility.py`.
5. Run the public benchmark corpus and commit a result file: `python benchmark/run_benchmark.py`. See `benchmark/README.md`.
6. Run the new analysis test suites: `tests/unit/test_fingerprints.py` and `tests/unit/test_regressions.py`.
7. Review the Apache-2.0 license, README, changelog, security policy, and release notes.
8. Enable private vulnerability reporting in **Settings → Security** and ensure the CodeQL workflow is active.
9. Configure a PyPI project and GitHub Trusted Publishing for `danimm09/RunVariance` and the `pypi` environment.
10. Verify package-name availability and project metadata directly on PyPI immediately before the first upload.

## Build locally

```bash
python -m pip install --upgrade build
python -m build --sdist --wheel
```

Artifacts are written to `dist/`.

## Publish through GitHub Actions

The repository contains `.github/workflows/publish.yml`. It publishes on `v*` tags using PyPI Trusted Publishing. Configure the matching PyPI trusted publisher before creating a tag.

Only tag a release after the full validation checklist is complete, for example:

```bash
git tag v0.3.0a9
git push origin v0.3.0a9
```

Do not publish an alpha merely because the package builds. The JUnit importer, Windows/macOS CI matrix, and benchmark corpus need real-world validation first.

## Install after publication

Once published on PyPI:

```bash
python -m pip install runvariance
# or, for an isolated CLI:
pipx install runvariance
uv tool install runvariance
# or use the FlakeScope CLI entry point:
flakescope --help
```

