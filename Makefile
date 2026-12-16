.PHONY: install test lint typecheck format build clean

install:
	python -m pip install -e ".[dev]"

test:
	python -m pytest

lint:
	ruff check .

typecheck:
	mypy src/runvariance

format:
	ruff format .

build:
	python -m build --sdist --wheel

clean:
	python scripts/clean.py
