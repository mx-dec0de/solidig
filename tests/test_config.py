from pathlib import Path

import pytest

from solidig.config import load_config, write_default_config
from solidig.errors import ConfigurationError


def test_init_writes_editable_defaults(tmp_path: Path) -> None:
    path = write_default_config(tmp_path / "solidig.toml")
    config = load_config(path)
    assert config["profile"]["name"] == "balanced"
    assert config["weights"]["control_flow"]["if"] == 10


def test_init_refuses_overwrite(tmp_path: Path) -> None:
    path = tmp_path / "solidig.toml"
    path.write_text("x = 1\n")
    with pytest.raises(ConfigurationError):
        write_default_config(path)


def test_config_set_updates_a_known_default(tmp_path: Path) -> None:
    from solidig.config import get_config_value, set_config_value

    path = tmp_path / "solidig.toml"
    set_config_value(path, "estimation.daily_rate", 2200.0)
    assert get_config_value(load_config(path), "estimation.daily_rate") == 2200.0
