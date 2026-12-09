"""Controls the PolyStrata inference engine: start, stop, status."""

import os
import subprocess
import threading
import time
from pathlib import Path

# Engine output (when started from the tray app) lands in the user's data dir,
# so it also works when the app is installed system-wide (e.g. /opt, read-only).
DATA_DIR = Path.home() / ".local" / "share" / "polymanager"
LOG_FILE = DATA_DIR / "engine.log"
MAX_SEARCH_DEPTH = 4  # how deep under ~ to look for a PolyStrata folder

# setup.sh output grows this line when the engine is fully loaded:
#   ready: http://127.0.0.1:8080/v1  (OpenAI: /v1/chat/completions, ...)
READY_MARKER = "ready: http://"


def find_engine_script() -> Path | None:
    """Look for a folder named PolyStrata under ~ that contains setup.sh.

    Prefers a copy that is already set up (has terminal/.venv), so the
    copy you actually run wins over stale clones.
    """
    home = Path.home()
    direct = home / "PolyStrata" / "setup.sh"
    if direct.exists():
        return direct

    candidates: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(home):
        depth = len(Path(dirpath).relative_to(home).parts)
        if depth >= MAX_SEARCH_DEPTH:
            dirnames.clear()  # don't go deeper
            continue
        dirnames[:] = sorted(d for d in dirnames if not d.startswith("."))
        if Path(dirpath).name.lower() == "polystrata" and "setup.sh" in filenames:
            candidates.append(Path(dirpath))

    if not candidates:
        return None
    candidates.sort(key=lambda p: (not (p / "terminal" / ".venv").exists(), str(p)))
    return candidates[0] / "setup.sh"


class EngineController:
    """Starts/stops the PolyStrata engine and reports whether it is running."""

    # Process name that means "engine is up", and what Stop kills.
    RUN_PATTERN = "strata-poly"
    STOP_PATTERNS = ("strata-poly", "serve/server.py")

    def __init__(self) -> None:
        self.script = find_engine_script()
        self.starting = False  # True from Start until "ready:" appears (or the script dies)

    @property
    def script_found(self) -> bool:
        return self.script is not None

    def is_running(self) -> bool:
        result = subprocess.run(
            ["pgrep", "-f", self.RUN_PATTERN], capture_output=True
        )
        return result.returncode == 0

    def start(self) -> None:
        """Runs setup.sh --yes detached (first run installs, later runs just start)."""
        if self.script is None or self.is_running() or self.starting:
            return
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        # Only watch output produced by THIS run (the log is append-only).
        offset = LOG_FILE.stat().st_size if LOG_FILE.exists() else 0
        with LOG_FILE.open("ab") as log:
            proc = subprocess.Popen(
                [str(self.script), "--yes"],
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=log,
                start_new_session=True,
            )
        self.starting = True
        watcher = threading.Thread(
            target=self._watch_for_ready, args=(proc, offset), daemon=True
        )
        watcher.start()

    def _watch_for_ready(self, proc: subprocess.Popen, offset: int) -> None:
        """Watches this run's engine output; clears `starting` when ready.

        Also clears it if setup.sh exits without ever printing the marker,
        so the status can fall back to "stopped" instead of hanging orange.
        """
        try:
            with LOG_FILE.open("rb") as log:
                log.seek(offset)
                buffer = b""
                while proc.poll() is None:
                    chunk = log.read(4096)
                    if not chunk:
                        time.sleep(0.5)
                        continue
                    buffer = (buffer + chunk)[-8192:]  # keep the tail, bounded
                    if READY_MARKER.encode() in buffer:
                        break
        finally:
            self.starting = False

    def stop(self) -> None:
        for pattern in self.STOP_PATTERNS:
            subprocess.run(["pkill", "-f", pattern], capture_output=True)