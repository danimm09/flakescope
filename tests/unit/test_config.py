from pathlib import Path

import pytest
from pydantic import ValidationError

from runvariance.config import RunVarianceConfig, load_config, write_default_config
from runvariance.core.exceptions import ConfigurationError


def test_defaults_load_without_file(tmp_path: Path) -> None:
    config = load_config(tmp_path)
    assert config.execution.runs == 10
    assert config.analysis.minimum_runs == 5


def test_init_writes_configuration(tmp_path: Path) -> None:
    path = write_default_config(tmp_path, "sample")
    assert path.exists()
    assert load_config(tmp_path).project.name == "sample"


def test_init_refuses_overwrite(tmp_path: Path) -> None:
    write_default_config(tmp_path, "sample")
    with pytest.raises(ConfigurationError):
        write_default_config(tmp_path, "sample")


def test_unknown_keys_are_rejected() -> None:
    with pytest.raises(ValidationError):
        RunVarianceConfig.model_validate({"execution": {"mystery": True}})


def test_invalid_report_format_is_rejected() -> None:
    with pytest.raises(ValidationError):
        RunVarianceConfig.model_validate({"report": {"formats": ["pdf"]}})


def test_random_order_settings_are_configurable(tmp_path: Path) -> None:
    path = write_default_config(tmp_path, "sample")
    text = path.read_text(encoding="utf-8").replace("random_order = false", "random_order = true").replace(
        "# seed = 20261215", "seed = 42"
    )
    path.write_text(text, encoding="utf-8")
    config = load_config(tmp_path)
    assert config.execution.random_order is True
    assert config.execution.seed == 42


def test_seed_must_fit_unsigned_32_bit_range() -> None:
    with pytest.raises(ValidationError):
        RunVarianceConfig.model_validate({"execution": {"seed": 2**32}})
