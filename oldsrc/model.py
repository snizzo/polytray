"""The Model class: a single PolyStrata model and how to launch it."""

import subprocess

from engine import DATA_DIR, LOG_FILE
from engine_script import EngineScript


class Model:
    """A single PolyStrata model, known by name and (optionally) family.

    `family` is None when the origin is a scan of installed run scripts —
    setup.sh's help lists sizes as a flat union, so an installed model's
    family isn't recoverable without extra bookkeeping.
    """

    def __init__(self, name: str, script: EngineScript, family: str | None = None) -> None:
        self.name = name
        self.script = script
        self.family = family

    def __repr__(self) -> str:
        return f"Model({self.name!r}, installed={self.installed})"

    @property
    def run_script(self):
        """The run-<name>.sh script setup.sh writes, or None if not installed."""
        return self.script.run_script(self.name)

    @property
    def installed(self) -> bool:
        return self.run_script is not None

    def start(self) -> tuple[subprocess.Popen, int] | None:
        """Launch this model detached (no wait).

        Returns (process, log-offset) so the caller can watch for the
        "ready: http://" marker, or None if the model isn't installed.
        """
        path = self.run_script
        if path is None:
            return None
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        # Only watch output produced by THIS run (the log is append-only).
        offset = LOG_FILE.stat().st_size if LOG_FILE.exists() else 0
        # Output joins engine.log so the ready-marker logic in engine.py applies.
        with LOG_FILE.open("ab") as log:
            proc = subprocess.Popen(
                [str(path)],
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=log,
                start_new_session=True,
            )
        return proc, offset
