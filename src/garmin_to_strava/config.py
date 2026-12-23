"""Settings: versioned defaults plus an optional per-machine override."""

from __future__ import annotations

from configparser import ConfigParser
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def load_config(config_dir: Path = PROJECT_ROOT / "config") -> ConfigParser:
    config = ConfigParser(interpolation=None)
    with open(config_dir / "settings.ini", encoding="utf-8") as defaults:
        config.read_file(defaults)
    config.read(config_dir / "local.ini", encoding="utf-8")
    return config


def resolve_path(value: str) -> Path:
    path = Path(value).expanduser()
    return path if path.is_absolute() else PROJECT_ROOT / path
