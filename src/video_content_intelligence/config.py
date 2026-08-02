"""Configuration loading with explicit, predictable precedence."""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

import yaml  # type: ignore[import-untyped]


@dataclass(frozen=True)
class AppConfig:
    """Non-secret settings used by the local pipeline."""

    output_dir: Path = Path("video-content-output")
    whisper_model: str = "base"
    host_name: str = "local"
    live_network: bool = False


_FIELDS = frozenset({"output_dir", "whisper_model", "host_name", "live_network"})


def load_config(
    path: Path | str | None = None,
    *,
    cli_overrides: Mapping[str, object | None] | None = None,
    environ: Mapping[str, str] | None = None,
) -> AppConfig:
    """Load defaults < YAML < ``VCI_`` environment < non-None CLI values."""
    values: dict[str, object] = {
        "output_dir": AppConfig.output_dir,
        "whisper_model": AppConfig.whisper_model,
        "host_name": AppConfig.host_name,
        "live_network": AppConfig.live_network,
    }
    if path is not None:
        values.update(_load_yaml(Path(path)))
    environment = os.environ if environ is None else environ
    for field in _FIELDS:
        env_name = f"VCI_{field.upper()}"
        if env_name in environment:
            values[field] = environment[env_name]
    if cli_overrides:
        unknown = set(cli_overrides) - _FIELDS
        if unknown:
            raise ValueError(f"Unknown CLI configuration fields: {sorted(unknown)}")
        values.update(
            {key: value for key, value in cli_overrides.items() if value is not None}
        )
    return AppConfig(
        output_dir=Path(str(values["output_dir"])),
        whisper_model=_nonempty(values["whisper_model"], "whisper_model"),
        host_name=_nonempty(values["host_name"], "host_name"),
        live_network=_boolean(values["live_network"]),
    )


def _load_yaml(path: Path) -> dict[str, object]:
    try:
        loaded = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise ValueError(f"Unable to read configuration: {path}") from exc
    if loaded is None:
        return {}
    if not isinstance(loaded, dict):
        raise ValueError("Configuration must be a YAML object.")
    unknown = set(loaded) - _FIELDS
    if unknown:
        raise ValueError(f"Unknown configuration fields: {sorted(unknown)}")
    return dict(loaded)


def _nonempty(value: object, name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a non-empty string")
    return value.strip()


def _boolean(value: object) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        normalized = value.strip().lower()
        if normalized in {"1", "true", "yes", "on"}:
            return True
        if normalized in {"0", "false", "no", "off"}:
            return False
    raise ValueError("live_network must be a boolean")
