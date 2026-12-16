"""Remove local build and test artifacts (cross-platform)."""

from __future__ import annotations

import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TARGETS = (
    "build",
    "dist",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    "htmlcov",
    ".coverage",
    "runvariance-reports",
    ".runvariance",
)

for name in TARGETS:
    path = ROOT / name
    if path.is_dir():
        shutil.rmtree(path, ignore_errors=True)
    elif path.exists():
        path.unlink()

for path in ROOT.glob("*.egg-info"):
    if path.is_dir():
        shutil.rmtree(path, ignore_errors=True)

print("RunVariance build and test artifacts removed.")
