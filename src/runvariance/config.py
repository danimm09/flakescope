from __future__ import annotations

import json
import tomllib
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from runvariance.core.exceptions import ConfigurationError

CONFIG_FILENAME = ".runvariance.toml"


class ProjectSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = ""


class ExecutionSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")
    runs: int = Field(default=10, ge=1, le=1000)
    timeout: int = Field(default=120, ge=1, le=86400)
    continue_on_error: bool = True
    random_order: bool = False
    seed: int | None = Field(default=None, ge=0, le=4294967295)


class AnalysisSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")
    minimum_runs: int = Field(default=5, ge=2, le=1000)


class ReportSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")
    formats: list[str] = Field(default_factory=lambda: ["terminal", "html", "json"])
    output_dir: str = "runvariance-reports"

    @field_validator("formats")
    @classmethod
    def validate_formats(cls, value: list[str]) -> list[str]:
        allowed = {"terminal", "html", "json"}
        if not value or len(value) != len(set(value)) or any(item not in allowed for item in value):
            raise ValueError("formats must contain unique values from: terminal, html, json")
        return value


class StorageSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")
    enabled: bool = True
    database: str = ".runvariance/history.db"


class PytestSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")
    test_paths: list[str] = Field(default_factory=list)


class RunVarianceConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")
    project: ProjectSettings = ProjectSettings()
    execution: ExecutionSettings = ExecutionSettings()
    analysis: AnalysisSettings = AnalysisSettings()
    report: ReportSettings = ReportSettings()
    storage: StorageSettings = StorageSettings()
    pytest: PytestSettings = PytestSettings()


def load_config(project_root: Path) -> RunVarianceConfig:
    path = project_root / CONFIG_FILENAME
    if not path.exists():
        return RunVarianceConfig()
    try:
        raw: dict[str, Any] = tomllib.loads(path.read_text(encoding="utf-8"))
        return RunVarianceConfig.model_validate(raw)
    except (OSError, tomllib.TOMLDecodeError, ValidationError) as exc:
        raise ConfigurationError(f"Invalid configuration at {path}: {exc}") from exc


def write_default_config(project_root: Path, project_name: str) -> Path:
    path = project_root / CONFIG_FILENAME
    if path.exists():
        raise ConfigurationError(f"Configuration already exists: {path}")
    content = "\n".join([
        "[project]", f"name = {json.dumps(project_name)}", "", "[execution]", "runs = 10", "timeout = 120",
        "continue_on_error = true", "random_order = false", "# Optional deterministic base seed (0–4294967295)", "# seed = 20261215", "", "[analysis]", "minimum_runs = 5", "", "[report]",
        'formats = ["terminal", "html", "json"]', 'output_dir = "runvariance-reports"', "",
        "[storage]", "enabled = true", 'database = ".runvariance/history.db"', "", "[pytest]",
        'test_paths = []', "",
    ])
    path.write_text(content, encoding="utf-8")
    return path
