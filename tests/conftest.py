from pathlib import Path

import pytest


@pytest.fixture
def temporary_project(tmp_path: Path) -> Path:
    return tmp_path
