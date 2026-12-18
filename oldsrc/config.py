"""App configuration: a small JSON file abstracted behind AppConfig.

The file lives at ~/.config/polytray/config.json. It is created with the
defaults on first run, so it's easy to find and edit. Missing, unknown or
invalid entries simply fall back to the dataclass defaults — a corrupt or
partial file never crashes the app.
"""

import json
from dataclasses import dataclass, fields
from pathlib import Path

CONFIG_DIR = Path.home() / ".config" / "polytray"
CONFIG_FILE = CONFIG_DIR / "config.json"

DEFAULT_ENGINE_REPO_URL = "https://github.com/simplexai-labs/PolyStrata.git"


@dataclass
class AppConfig:
    """User-facing settings. Defaults live here; the JSON stores values."""

    engine_repo_url: str = DEFAULT_ENGINE_REPO_URL
    engine_dir: Path = Path.home() / "PolyStrata"
    panel_url: str = "http://localhost:8080"

    @classmethod
    def load(cls) -> "AppConfig":
        """Load config from disk, falling back to defaults."""

        # if file doesn't exist then save default to disk
        cfg = cls()
        if not CONFIG_FILE.exists():
            cfg.save()  # first run: write defaults so they're discoverable
            return cfg

        # if can't load the json file, returns default
        try:
            data = json.loads(CONFIG_FILE.read_text())
        except (OSError, json.JSONDecodeError):
            return cfg

        # if is not a dictionary return default
        if not isinstance(data, dict):
            return cfg

        # if it's valid then set values directly with setattr
        for f in fields(cls):
            if f.name not in data:
                continue
            value = data[f.name]
            if f.name == "engine_dir":
                value = Path(value).expanduser()
            setattr(cfg, f.name, value)
        return cfg

    def save(self) -> None:
        """Write all settings to the JSON file."""
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        data = {}
        for f in fields(self):
            value = getattr(self, f.name)
            data[f.name] = str(value) if isinstance(value, Path) else value
        CONFIG_FILE.write_text(json.dumps(data, indent=2) + "\n")