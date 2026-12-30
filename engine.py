"""Controls the PolyStrata inference engine: install, start, stop, status."""

import os
from pathlib import Path

from Model import Model
from config import AppConfig, READY_MARKER
from PSEngine import PSEngine
from TermLauncher import TermLauncher
from Log import Log

# Engine output (when started from the tray app) lands in the user's data dir,
# so it also works when the app is installed system-wide (e.g. /opt, read-only).
DATA_DIR = Path.home() / ".local" / "share" / "polytray"
LOG_FILE = DATA_DIR / "engine.log"
INSTALL_LOG_FILE = DATA_DIR / "install.log"  # git clone output
MAX_SEARCH_DEPTH = 4  # how deep under ~ to look for a PolyStrata folder
# Folder names the engine may live in (compared case-insensitively).
ENGINE_NAMES = ("polystrata", "strata")


class EngineController:
    """Starts/stops the PolyStrata engine and reports whether it is running."""

    def find_script(self, engine_dir: Path | None = None, lookHome=True) -> Path | None:
        home = Path.home()

        if engine_dir is not None:
            engine_dir = Path(engine_dir)
            if (engine_dir / "setup.sh").exists():          # dir IS the engine
                return engine_dir / "setup.sh"
            # One level down: <engine_dir>/{PolyStrata,Strata}/setup.sh
            for child in sorted(engine_dir.iterdir()) if engine_dir.is_dir() else ():
                if child.name.lower() in ENGINE_NAMES and (child / "setup.sh").exists():
                    return child / "setup.sh"

        if lookHome:
            for name in ENGINE_NAMES:
                direct = home / name / "setup.sh"
                if direct.exists():
                    return direct

        root = home if lookHome and engine_dir is None else Path(engine_dir)
        candidates: list[Path] = []
        for dirpath, dirnames, filenames in os.walk(root):
            depth = len(Path(dirpath).relative_to(root).parts)   # relative to the walk root
            if depth >= MAX_SEARCH_DEPTH:
                dirnames.clear()
                continue
            dirnames[:] = sorted(d for d in dirnames if not d.startswith("."))
            if Path(dirpath).name.lower() in ENGINE_NAMES and "setup.sh" in filenames:
                candidates.append(Path(dirpath))

        if not candidates:
            return None
        candidates.sort(key=lambda p: (not (p / "terminal" / ".venv").exists(), str(p)))
        return candidates[0] / "setup.sh"

    def __init__(self) -> None:
        self.script = None

        # changes also self.script
        self.current_folder = AppConfig.engine_dir

        self.starting = False  # True from Start until "ready:" appears (or the script dies)
        self.installing = False  # True while the engine repo is being cloned
        self.install_progress: int | None = None  # clone percentage, if git reports one
        self._stream = None  # live clone stream, kept alive until it finishes
        self._install_log = None  # its log handle, closed when the clone ends

        print("Models found:")
        for m in self.models:
            print(m)

        if AppConfig.get_testing():
            TermLauncher.run_test()

    @property
    def models(self) -> list:
        """Models the engine currently reports."""
        return self._models

    @models.setter
    def models(self, value: list) -> None:
        self._models = value

    @property
    def current_folder(self) -> Path:
        """Folder the engine repo lives in / is cloned into."""
        return self._current_folder

    @current_folder.setter
    def current_folder(self, path: Path | str) -> None:
        self._current_folder = Path(path)

        # persist the choice so it survives a restart (skip the no-op write
        # done at startup, where __init__ just read the value from config)
        if self._current_folder != Path(AppConfig.engine_dir):
            AppConfig.engine_dir = self._current_folder
            AppConfig.save()

        self.script = self.find_script(self.current_folder, False)

        print("Engine path:", path)
        print("Script path:", self.script)

        self.reload_models()

    def reload_models(self) -> None:
        """Re-scan the engine folder and refresh the cached model list.

        Needed after anything that changes what is installed on disk (e.g.
        deleting a model), otherwise the menus keep showing the old list.
        """
        self.models = Model.find_models(
            self.script.parent if self.script is not None else None
        )
        
    def set_script(self, path):
        self.script = path

    def get_script(self) -> bool:
        return self.script is not None

    def is_running(self) -> bool:
        return PSEngine.isRunning()

    def start(self) -> None:
        """Runs setup.sh --yes (first run installs, later runs just start).

        Output is captured live via PSEngine.stream() and appended to the
        engine log; `starting` clears when the "ready:" marker appears or
        the script exits, so the status can't hang orange.
        """
        if self.script is None or self.is_running() or self.starting:
            return
        DATA_DIR.mkdir(parents=True, exist_ok=True)

        stream = PSEngine.stream(
            [str(self.script), "--yes"], track_progress=False, start_new_session=True
        )
        self._start_stream = stream  # keep the QObject alive until it finishes

        log = LOG_FILE.open("ab")
        self._start_log = log
        stream.output.connect(self._on_start_output)
        stream.finished.connect(self._on_start_finished)
        self.starting = True

    def update(self) -> None:
        """Runs setup.sh --update in the user's terminal (pulls a new engine
        version, then restarts).

        Unlike start() this needs a real TTY (the update may prompt for a
        sudo password), so it goes through TermLauncher like the test runner.
        """
        if self.script is None:
            return
        launched = TermLauncher.run_script(
            self.script, ["--update"], keep_open=True, title="PolyStrata Update"
        )
        if not launched:
            Log.debug("engine.update(): no terminal emulator available")

    def setup(self) -> None:
        """Runs setup.sh --setup in the user's terminal (re-runs engine setup).

        Like update(), this needs a real TTY, so it goes through TermLauncher.
        """
        if self.script is None:
            return
        launched = TermLauncher.run_script(
            self.script, ["--setup"], keep_open=True, title="PolyStrata Setup"
        )
        if not launched:
            Log.debug("engine.setup(): no terminal emulator available")


    def _on_start_output(self, line: str) -> None:
        """Runs on the GUI thread (queued signal): log output, watch for ready."""
        if self._start_log is not None:
            self._start_log.write(line.encode() + b"\n")
            self._start_log.flush()
        if READY_MARKER in line:
            self.starting = False

    def _on_start_finished(self, code: int) -> None:
        """Runs on the GUI thread (queued signal): clean up after setup.sh."""
        if self._start_stream is not None:
            self._start_stream.output.disconnect()
            self._start_stream.finished.disconnect()
            self._start_stream = None
        if self._start_log is not None:
            self._start_log.close()
            self._start_log = None
        self.starting = False

    def install(self) -> None:
        """Clone the engine repo into the configured folder (non-blocking).

        No-op if already installing or if an engine script is already found.
        The clone runs in its own reader thread (see ProcessStream); the GUI
        thread is only touched again when `finished` fires.
        """
        if self.installing or self.script is not None:
            return
        self.installing = True
        self.install_progress = None

        dest = self.current_folder
        dest.parent.mkdir(parents=True, exist_ok=True)
        DATA_DIR.mkdir(parents=True, exist_ok=True)

        # --progress makes git print percentages without a TTY; the stream
        # reads them live instead of waiting for the clone to end.
        stream = PSEngine.stream(
            ["git", "clone", "--progress", AppConfig.engine_repo_url, str(dest / "PolyStrata")]
        )
        self._stream = stream  # keep the QObject alive until it finishes

        log = INSTALL_LOG_FILE.open("ab")
        self._install_log = log
        stream.output.connect(lambda line: log.write(line.encode() + b"\n"))
        stream.progress.connect(self._on_install_progress)
        stream.finished.connect(self._on_install_finished)

    def _on_install_progress(self, pct: int, _line: str) -> None:
        self.install_progress = pct

    def _on_install_finished(self, code: int) -> None:
        """Runs on the GUI thread (queued signal): reset state and re-scan."""
        if self._stream is not None:
            self._stream.output.disconnect()
            self._stream.progress.disconnect()
            self._stream.finished.disconnect()
            self._stream = None
        if self._install_log is not None:
            self._install_log.close()
            self._install_log = None
        self.installing = False
        self.install_progress = None
        # Re-scan now that the clone may have provided setup.sh.
        self.current_folder = self.current_folder

    def stop(self) -> None:
        PSEngine.stop()

    def shutdown(self) -> None:
        """Stops output monitoring at app exit; started processes keep running."""
        for attr in ("_start_stream", "_stream", "_test_stream"):
            stream = getattr(self, attr, None)
            if stream is not None:
                stream.shutdown()
        for model in self.models:
            model.shutdown()

    def testrunner(self) -> None:
        """Runs testrunner.sh (situated next to setup.sh) via PSEngine.stream."""
        if self.script is None:
            return

        script = Path(__file__).resolve().parent / "testrunner.sh"
        if not script.exists():
            Log.debug("engine.testrunner(): test script not found")
            Log.debug(script)
            return

        stream = PSEngine.stream([str(script)])
        self._test_stream = stream  # keep the QObject alive until it finishes

        log = (DATA_DIR / "testrunner.log").open("ab")
        self._testrunner_log = log
        stream.output.connect(self._on_testrunner_connect)
        stream.finished.connect(self._on_testrunner_finished)

    def _on_testrunner_connect(self, line):
        print(line, "\n")

    def _on_testrunner_finished(self, code: int) -> None:
        Log.debug("testrunner script finished")
        """Runs on the GUI thread (queued signal): clean up after the test run."""
        if self._test_stream is not None:
            self._test_stream.output.disconnect()
            self._test_stream.finished.disconnect()
            self._test_stream = None
        if self._testrunner_log is not None:
            self._testrunner_log.close()
            self._testrunner_log = None