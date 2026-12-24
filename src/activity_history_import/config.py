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


def update_local_config(
    section: str, values: dict[str, str], config_dir: Path = PROJECT_ROOT / "config"
) -> None:
    """Save settings of this computer. Never call it with a secret."""
    path = config_dir / "local.ini"
    local = ConfigParser(interpolation=None)
    local.read(path, encoding="utf-8")
    if not local.has_section(section):
        local.add_section(section)
    for name, value in values.items():
        local.set(section, name, value)
    with open(path, "w", encoding="utf-8") as output:
        local.write(output)
