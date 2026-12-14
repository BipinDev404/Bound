"""User configuration and download history stored under ~/.bounds."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


APP_DIR = Path.home() / ".bounds"
CONFIG_PATH = APP_DIR / "config.json"
HISTORY_PATH = APP_DIR / "history.json"

_VALID_MODES = {"video", "audio"}
_VALID_QUALITIES = {"360p", "480p", "720p", "1080p", "Best"}
_VALID_BORDERS = {"rounded", "square", "double", "ascii"}


class ConfigError(Exception):
    """Raised when a user configuration or history file cannot be read."""


@dataclass
class Config:
    download_folder: str = str(Path.home() / "Downloads")
    default_mode: str = "video"
    default_quality: str = "Best"
    border_style: str = "rounded"
    banner: bool = True
    auto_update: bool = True


def _read_json(path: Path, default: Any) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return default
    except (OSError, json.JSONDecodeError) as error:
        raise ConfigError(f"Could not read {path}: {error}") from error


def load_config() -> Config:
    """Load settings, using defaults for settings not present in the file."""
    data = _read_json(CONFIG_PATH, {})
    if not isinstance(data, dict):
        raise ConfigError(f"Settings in {CONFIG_PATH} must be a JSON object.")

    values = asdict(Config())
    unknown = set(data) - set(values)
    if unknown:
        raise ConfigError(f"Unknown setting in {CONFIG_PATH}: {', '.join(sorted(unknown))}.")
    values.update(data)
    if (
        not isinstance(values["default_mode"], str)
        or values["default_mode"] not in _VALID_MODES
        or not isinstance(values["default_quality"], str)
        or values["default_quality"] not in _VALID_QUALITIES
        or not isinstance(values["border_style"], str)
        or values["border_style"] not in _VALID_BORDERS
        or not isinstance(values["banner"], bool)
        or not isinstance(values["auto_update"], bool)
        or not isinstance(values["download_folder"], str)
        or not values["download_folder"].strip()
    ):
        raise ConfigError(f"Settings in {CONFIG_PATH} contain an invalid value.")
    return Config(**values)


def save_config(config: Config) -> None:
    """Write configuration values as readable JSON."""
    try:
        APP_DIR.mkdir(parents=True, exist_ok=True)
        CONFIG_PATH.write_text(
            json.dumps(asdict(config), indent=2) + "\n", encoding="utf-8"
        )
    except OSError as error:
        raise ConfigError(f"Could not save settings to {CONFIG_PATH}: {error}") from error


def load_history() -> list[dict[str, Any]]:
    """Return saved downloads, newest first."""
    data = _read_json(HISTORY_PATH, [])
    if not isinstance(data, list) or any(not isinstance(item, dict) for item in data):
        raise ConfigError(f"History in {HISTORY_PATH} must be a JSON list.")
    return data


def add_history(entry: dict[str, Any]) -> None:
    """Add a completed download to the history file."""
    history = load_history()
    history.insert(
        0,
        {
            **entry,
            "downloaded_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        },
    )
    try:
        APP_DIR.mkdir(parents=True, exist_ok=True)
        HISTORY_PATH.write_text(
            json.dumps(history[:100], indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
    except OSError as error:
        raise ConfigError(f"Could not save history to {HISTORY_PATH}: {error}") from error
