"""Locates and drives the PolyStrata setup.sh script.

setup.sh is the engine's documented interface: it installs (and later
starts) the engine and models, and prints its catalog via --help. This
module centralizes finding it and building its command lines, so no other
module has to know where it lives or how to invoke it.
"""

import os
import subprocess
from pathlib import Path

MAX_SEARCH_DEPTH = 4  # how deep under ~ to look for a PolyStrata folder
HELP_TIMEOUT_S = 60  # setup.sh --help boots Python; give it room, never hang


class EngineScript:
    """One PolyStrata setup.sh and the install it anchors."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def __repr__(self) -> str:
        return f"EngineScript({str(self.path)!r}, set_up={self.is_set_up})"

    @classmethod
    def candidates(cls) -> list["EngineScript"]:
        """Every setup.sh found: configured dir first, then ~/PolyStrata,
        then a depth-bounded walk of ~ for folders named PolyStrata.

        Already-set-up copies (terminal/.venv present) come first, so the
        copy you actually run wins over stale clones.
        """
        home = Path.home()
        found: list[Path] = []

        direct = home / "PolyStrata" / "setup.sh"
        if direct.exists():
            found.append(direct)

        for dirpath, dirnames, filenames in os.walk(home):
            depth = len(Path(dirpath).relative_to(home).parts)
            if depth >= MAX_SEARCH_DEPTH:
                dirnames.clear()  # don't go deeper
                continue
            dirnames[:] = sorted(d for d in dirnames if not d.startswith("."))
            if Path(dirpath).name.lower() == "polystrata" and "setup.sh" in filenames:
                script = Path(dirpath) / "setup.sh"
                if script not in found:
                    found.append(script)

        found.sort(key=lambda p: (not p.parent.joinpath("terminal", ".venv").exists(), str(p)))
        return [cls(p) for p in found]

    @classmethod
    def discover(cls, engine_dir: Path | None = None) -> "EngineScript | None":
        """The setup.sh to use: the configured dir if valid, else the best candidate."""
        if engine_dir is not None:
            direct = engine_dir / "setup.sh"
            if direct.exists():
                return cls(direct)
        candidates = cls.candidates()
        return candidates[0] if candidates else None

    # -- layout -------------------------------------------------------------

    @property
    def root(self) -> Path:
        """The install directory setup.sh lives in."""
        return self.path.parent

    @property
    def terminal_dir(self) -> Path:
        return self.root / "terminal"

    @property
    def is_set_up(self) -> bool:
        """True once setup has provisioned the virtualenv."""
        return (self.terminal_dir / ".venv").exists()

    # -- command lines -------------------------------------------------------

    def run_script(self, model: str) -> Path | None:
        """The run-<model>.sh script setup writes for an installed model."""
        for candidate in (
            self.root / f"run-{model}.sh",
            self.terminal_dir / f"run-{model}.sh",
        ):
            if candidate.exists():
                return candidate
        return None

    def help_output(self) -> str:
        """`setup.sh --help` output (stdout+stderr), empty on failure."""
        try:
            result = subprocess.run(
                [str(self.path), "--help"],
                capture_output=True,
                text=True,
                timeout=HELP_TIMEOUT_S,
                stdin=subprocess.DEVNULL,
            )
        except (subprocess.SubprocessError, OSError):
            return ""
        return result.stdout + result.stderr

    def install_args(self, family: str, model: str) -> list[str]:
        """Flags for a non-interactive, install-only model setup."""
        return ["--setup", "--family", family, "--model", model, "--yes", "--no-start"]

    def start_args(self) -> list[str]:
        """Flags for the default start (first run installs, later runs start)."""
        return [str(self.path), "--yes"]
