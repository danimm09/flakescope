# Troubleshooting

## No Python interpreter with pytest was found

Install pytest into the project's virtual environment:

- Windows: `.venv\Scripts\python.exe -m pip install pytest`
- macOS/Linux: `.venv/bin/python -m pip install pytest`

FlakeScope automatically checks `.venv`, `venv`, and `env` at the project root. For a custom environment, pass `--python PATH` or set `FLAKESCOPE_PYTHON`.

## `No module named pytest`

Install pytest in the interpreter selected by FlakeScope, not just in an unrelated global Python environment. Use `flakescope doctor` to see which interpreter is selected.

## No tests were collected

Check `.flakescope.toml` `[pytest].test_paths` or pass an explicit test path to `flakescope run`.

## Tests are all INCONCLUSIVE

The default minimum is five valid PASS/FAIL observations. Increase `--runs` or lower `--minimum-runs` when appropriate. Do not lower it solely to force a classification.

## A report is missing

Check write permissions for the configured report directory and inspect the CLI execution warnings.

## Tests behave differently under FlakeScope

Each repetition is a separate pytest process and may change process-level state, timing, or fixture lifecycle. Compare a normal pytest run with the captured execution environment before drawing conclusions.
