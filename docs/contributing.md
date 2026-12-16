# Contributing

1. Open an issue describing the problem or proposed change.
2. Create a focused branch.
3. Add or update tests.
4. Run `python -m pytest --cov=runvariance --cov-fail-under=80`, `ruff check .`, and `mypy`.
5. Update documentation for user-visible changes.
6. Open a pull request with motivation, implementation notes, and test evidence.

Keep framework-specific behavior inside adapters. Keep the analysis engine deterministic and independent of I/O. Do not silently change classification semantics; discuss and document such changes.
