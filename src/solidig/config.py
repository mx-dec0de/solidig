from __future__ import annotations

import copy
import os
import tomllib
from importlib.resources import files
from pathlib import Path
from typing import Any

from .errors import ConfigurationError


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    result = copy.deepcopy(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = _deep_merge(result[key], value)
        else:
            result[key] = copy.deepcopy(value)
    return result


def default_config_text() -> str:
    return files("solidig").joinpath("defaults.toml").read_text(encoding="utf-8")


def default_config() -> dict[str, Any]:
    return tomllib.loads(default_config_text())


def load_config(path: str | os.PathLike[str] | None = None) -> dict[str, Any]:
    config = default_config()
    resolved = Path(path).expanduser().resolve() if path else None
    if resolved:
        if not resolved.is_file():
            raise ConfigurationError(f"Configuration file does not exist: {resolved}")
        try:
            custom = tomllib.loads(resolved.read_text(encoding="utf-8"))
        except tomllib.TOMLDecodeError as exc:
            raise ConfigurationError(f"Invalid TOML in {resolved}: {exc}") from exc
        config = _deep_merge(config, custom)

    _validate(config)
    return config


def _validate(config: dict[str, Any]) -> None:
    estimation = config.get("estimation", {})
    points_per_day = estimation.get("points_per_auditor_day")
    if not isinstance(points_per_day, (int, float)) or points_per_day <= 0:
        raise ConfigurationError("estimation.points_per_auditor_day must be positive")

    team_size = estimation.get("team_size")
    if not isinstance(team_size, int) or team_size < 1:
        raise ConfigurationError("estimation.team_size must be an integer >= 1")

    weights = config.get("weights")
    if not isinstance(weights, dict) or not weights:
        raise ConfigurationError("At least one [weights.<dimension>] table is required")
    for dimension, entries in weights.items():
        if not isinstance(entries, dict):
            raise ConfigurationError(f"weights.{dimension} must be a table")
        for metric, weight in entries.items():
            if not isinstance(weight, (int, float)) or weight < 0:
                raise ConfigurationError(
                    f"weights.{dimension}.{metric} must be a non-negative number"
                )


def write_default_config(path: str | os.PathLike[str], force: bool = False) -> Path:
    output = Path(path).expanduser().resolve()
    if output.exists() and not force:
        raise ConfigurationError(f"Refusing to overwrite existing file: {output}")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(default_config_text(), encoding="utf-8")
    return output


def flatten_weights(config: dict[str, Any]) -> tuple[dict[str, float], dict[str, str]]:
    weights: dict[str, float] = {}
    dimensions: dict[str, str] = {}
    for dimension, metrics in config["weights"].items():
        for metric, weight in metrics.items():
            if metric in weights:
                raise ConfigurationError(f"Metric appears in multiple dimensions: {metric}")
            weights[metric] = float(weight)
            dimensions[metric] = dimension
    return weights, dimensions


def _toml_scalar(value: Any) -> str:
    import json

    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, (int, float)):
        return str(value)
    if isinstance(value, list):
        return "[" + ", ".join(_toml_scalar(item) for item in value) + "]"
    raise ConfigurationError(f"Unsupported TOML value: {type(value).__name__}")


def config_to_toml(config: dict[str, Any]) -> str:
    lines: list[str] = []

    def emit_table(prefix: str, table: dict[str, Any]) -> None:
        scalar_items = [(key, value) for key, value in table.items() if not isinstance(value, dict)]
        nested_items = [(key, value) for key, value in table.items() if isinstance(value, dict)]
        if prefix:
            lines.append(f"[{prefix}]")
        for key, value in scalar_items:
            lines.append(f"{key} = {_toml_scalar(value)}")
        if scalar_items:
            lines.append("")
        for key, value in nested_items:
            emit_table(f"{prefix}.{key}" if prefix else key, value)

    for key, value in config.items():
        if isinstance(value, dict):
            emit_table(key, value)
    return "\n".join(lines).rstrip() + "\n"


def get_config_value(config: dict[str, Any], dotted_key: str) -> Any:
    current: Any = config
    for part in dotted_key.split("."):
        if not isinstance(current, dict) or part not in current:
            raise ConfigurationError(f"Unknown configuration key: {dotted_key}")
        current = current[part]
    return current


def set_config_value(
    path: str | os.PathLike[str], dotted_key: str, value: Any
) -> Path:
    output = Path(path).expanduser().resolve()
    config = load_config(output if output.exists() else None)
    parts = dotted_key.split(".")
    current: Any = config
    for part in parts[:-1]:
        if not isinstance(current, dict) or part not in current or not isinstance(current[part], dict):
            raise ConfigurationError(f"Unknown configuration key: {dotted_key}")
        current = current[part]
    leaf = parts[-1]
    if not isinstance(current, dict) or leaf not in current:
        raise ConfigurationError(f"Unknown configuration key: {dotted_key}")
    expected = current[leaf]
    if isinstance(expected, bool) and not isinstance(value, bool):
        raise ConfigurationError(f"{dotted_key} expects a boolean")
    if isinstance(expected, list) and not isinstance(value, list):
        raise ConfigurationError(f"{dotted_key} expects a list")
    if isinstance(expected, (int, float)) and not isinstance(value, (int, float)):
        raise ConfigurationError(f"{dotted_key} expects a number")
    current[leaf] = value
    _validate(config)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(config_to_toml(config), encoding="utf-8")
    return output
