"""PolyStrata model catalog, detection, install and start.

Everything goes through setup.sh, PolyStrata's documented interface:
  - catalog:   parsed from `setup.sh --help` (argparse choice lists are
               a stable, machine-generated format)
  - installed: setup writes a run-<model>.sh per installed model; no
               scripts means nothing is installed
  - install:   setup.sh --setup --family F --model M --yes --no-start
               (per the help text: with --yes, explicit flags are the
               user's consent to everything else; install-only — starting
               is a separate step via Start ▸)
  - start:     run the model's run-<model>.sh, detached

Two objects:
  - Model (model.py):     one (family, name) pair — knows its run script,
                          whether it's installed, and how to launch it.
  - ModelManager:         catalog discovery, install scheduling (one at a
                          time, `busy`), and the Model objects themselves.

Long operations run in background threads; the UI polls `busy`.
"""

import re
import subprocess
import threading

from config import AppConfig
from engine import DATA_DIR
from engine_script import EngineScript
from model import Model

MODELS_LOG_FILE = DATA_DIR / "models.log"  # setup output for model installs


class ModelManager:
    """Catalog + install/start coordination for the PolyStrata install.

    Owns discovery of which models exist (catalog from setup.sh --help,
    installed ones from run-*.sh scans) and hands out Model objects.
    Installs are serialized through `busy`: one setup.sh at a time.
    """

    def __init__(self, config: AppConfig) -> None:
        self.config = config
        self.script = EngineScript.discover(config.engine_dir)
        self.busy = False  # True while an install's setup process is running
        self._catalog: dict[str, list[str]] | None = None

    @property
    def script_found(self) -> bool:
        return self.script is not None

    # -- catalog ----------------------------------------------------------

    def catalog(self) -> dict[str, list[str]]:
        """Families and sizes this setup.sh offers, parsed from --help.

        Parsed once and cached. Note: the --model list is a flat union of
        every family's sizes; setup.sh's help does not say which size
        belongs to which family. A curated family->sizes mapping can live
        in the app config later.
        """
        if self._catalog is None and self.script is not None:
            self._catalog = self._parse_help()
        return self._catalog or {"families": [], "models": []}

    def _parse_help(self) -> dict[str, list[str]]:
        text = self.script.help_output()
        return {
            "families": self._choices(text, "--family"),
            "models": self._choices(text, "--model"),
        }

    @staticmethod
    def _choices(text: str, flag: str) -> list[str]:
        match = re.search(re.escape(flag) + r"\s*\{([^}]*)\}", text, re.S)
        if not match:
            return []
        return [c.strip() for c in match.group(1).split(",") if c.strip()]

    # -- model objects ------------------------------------------------------

    def model(self, name: str, family: str | None = None) -> Model | None:
        """A Model for `name` in this install, or None if no script found."""
        if self.script is None:
            return None
        return Model(name, self.script, family)

    def installed(self) -> list[Model]:
        """Installed models, from the run-<model>.sh scripts setup writes."""
        if self.script is None:
            return []
        root = self.script.root
        models: list[Model] = []
        seen: set[str] = set()
        for pattern in ("run-*.sh", "terminal/run-*.sh"):
            for path in sorted(root.glob(pattern)):
                name = path.name[len("run-"):-len(".sh")]
                if name not in seen:
                    seen.add(name)
                    models.append(Model(name, self.script))
        return models

    def catalog_models(self) -> list[Model]:
        """Every model the catalog offers (family unknown — see catalog())."""
        if self.script is None:
            return []
        return [Model(name, self.script) for name in self.catalog()["models"]]

    # -- long operations ------------------------------------------------------

    def install(self, family: str, model: str) -> None:
        """Install a model non-interactively (install-only, no start).

        No-op if busy or no script found.
        """
        if self.busy or self.script is None:
            return
        self.busy = True
        args = self.script.install_args(family, model)
        threading.Thread(target=self._run_setup, args=(args,), daemon=True).start()

    def start(self, model: str) -> tuple[subprocess.Popen, int] | None:
        """Start an installed model; delegates the launch to the Model.

        Returns (process, log-offset) or None if nothing was launched.
        """
        m = self.model(model)
        return m.start() if m is not None else None

    def _run_setup(self, args: list[str]) -> None:
        try:
            DATA_DIR.mkdir(parents=True, exist_ok=True)
            with MODELS_LOG_FILE.open("ab") as log:
                subprocess.run(
                    [str(self.script), *args],
                    stdin=subprocess.DEVNULL,
                    stdout=log,
                    stderr=log,
                )
        finally:
            self.busy = False
