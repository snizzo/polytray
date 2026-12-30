"""App configuration: a small JSON file abstracted behind AppConfig.

The file lives at ~/.config/polytray/config.json. It is created with the
defaults on first run, so it's easy to find and edit. Missing, unknown or
invalid entries simply fall back to the built-in defaults — a corrupt or
partial file never crashes the app.
"""

import json
from pathlib import Path

CONFIG_DIR = Path.home() / ".config" / "polytray"
CONFIG_FILE = CONFIG_DIR / "config.json"

DEFAULT_ENGINE_REPO_URL = "https://github.com/simplexai-labs/PolyStrata.git"

# setup.sh output grows this line when the engine is fully loaded:
#   ready: http://127.0.0.1:8080/v1  (OpenAI: /v1/chat/completions, ...)
READY_MARKER = "ready: http://"


class AppConfig:
    """User-facing settings. Defaults live here; the JSON stores values."""

    # only these are going to be saved in config file
    _fields = ("engine_repo_url",
               "engine_dir",
               "panel_url"
               )

    # Class-level settings, used directly (AppConfig.panel_url etc.).
    engine_repo_url: str = DEFAULT_ENGINE_REPO_URL
    engine_dir: Path = Path.home() / "PolyStrata"
    panel_url: str = "http://localhost:8080"

    # runtime only flags
    verbose: bool = False  
    testing: bool = False

    @staticmethod
    def set_verbose(value: bool) -> None:
        """Set the verbose flag (in-memory only, not saved to disk)."""
        AppConfig.verbose = value

    @staticmethod
    def get_verbose() -> bool:
        """Return the current verbose flag."""
        return AppConfig.verbose

    @staticmethod
    def set_testing(value: bool) -> None:
        """Set the testing flag (in-memory only, not saved to disk)."""
        AppConfig.testing = value

    @staticmethod
    def get_testing() -> bool:
        """Return the current testing flag."""
        return AppConfig.testing

    @staticmethod
    def load() -> None:
        """Load config from disk into class attributes, keeping defaults."""

        # if doens't exists, create it
        if not CONFIG_FILE.exists():
            AppConfig.save()  # first run: write defaults so they're discoverable
            return

        # try loading
        try:
            data = json.loads(CONFIG_FILE.read_text())
        except (OSError, json.JSONDecodeError):
            return

        # if not dictionry, return
        if not isinstance(data, dict):
            return

        # load data
        for name in AppConfig._fields:
            if name not in data:
                continue
            value = data[name]
            if name == "engine_dir":
                value = Path(value).expanduser()
            setattr(AppConfig, name, value)

    @staticmethod
    def save() -> None:
        """Write all settings to the JSON file."""
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        data = {}
        for name in AppConfig._fields:
            value = getattr(AppConfig, name)
            data[name] = str(value) if isinstance(value, Path) else value
        CONFIG_FILE.write_text(json.dumps(data, indent=2) + "\n")