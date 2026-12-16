# Troubleshooting

## No Python interpreter with pytest was found

Install pytest into the project's virtual environment:

- Windows: `.venv\Scripts\python.exe -m pip install pytest`
- macOS/Linux: `.venv/bin/python -m pip install pytest`

RunVariance automatically checks `.venv`, `venv`, and `env` at the project root. For a custom environment, pass `--python PATH` or set `RUNVARIANCE_PYTHON`.

## `No module named pytest`

Install pytest in the interpreter selected by RunVariance, not just in an unrelated global Python environment. Use `runvariance doctor` to see which interpreter is selected.

## No tests were collected

Check `.runvariance.toml` `[pytest].test_paths` or pass an explicit test path to `runvariance run`.

## Tests are all INCONCLUSIVE

The default minimum is five valid PASS/FAIL observations. Increase `--runs` or lower `--minimum-runs` when appropriate. Do not lower it solely to force a classification.

## A report is missing

Check write permissions for the configured report directory and inspect the CLI execution warnings.

## Tests behave differently under RunVariance

Each repetition is a separate pytest process and may change process-level state, timing, or fixture lifecycle. Compare a normal pytest run with the captured execution environment before drawing conclusions.
