"""A single PolyStrata model: its config JSON plus the script that runs it."""

import shutil
import subprocess
from pathlib import Path

from Log import Log
from PSEngine import PSEngine
from config import READY_MARKER

# Inside the engine folder, the models live in `terminal`.
TERMINAL_DIR = "terminal"
# Model files: strata-<name>.json / run-<name>.sh
MODEL_CONFIG_PREFIX = "strata-"
MODEL_RUN_PREFIX = "run-"
# Model files live in a sibling data folder: <Engine>-data/{models,packs}
DATA_DIR_SUFFIX = "-data"
# How many parent levels to search for that folder before giving up.
DATA_DIR_SEARCH_DEPTH = 3
MODELS_SUBDIR = "models"
PACKS_SUBDIR = "packs"


class Model:
    """One installed model, as found in the engine's `terminal` folder.

    Each model is described by two files living next to each other:
      strata-<name>.json  — model configuration
      run-<name>.sh       — script that starts the model

    Its files live outside the repo, in a sibling `<Engine>-data` folder:
      PolyStrata-data/models/<name>  (or Strata-data)
      PolyStrata-data/packs/<name>
    """

    def __init__(
        self,
        config_path: Path,
        runscript_path: Path,
        models_dir: Path | None = None,
        packs_dir: Path | None = None,
        data_dir: Path | None = None,
    ) -> None:
        self.config_path = Path(config_path)
        self.runscript_path = Path(runscript_path)
        self.models_dir = Path(models_dir) if models_dir is not None else None
        self.packs_dir = Path(packs_dir) if packs_dir is not None else None
        self.data_dir = Path(data_dir) if data_dir is not None else None

        self.starting = False  # True from start() until "ready:" appears (or the script dies)
        self._start_stream = None  # live run-script stream, kept alive until it finishes
        self._start_log = None  # its log handle, closed when the script ends

    @property
    def name(self) -> str:
        """Model name, taken from the config file (`strata-<name>.json`)."""
        return _strip_prefix(self.config_path.name, "strata-") or self.config_path.stem

    def __repr__(self) -> str:
        return (f"Model({self.name!r}, config={str(self.config_path)!r}, "
                f"run={str(self.runscript_path)!r}, models={str(self.models_dir)!r}, "
                f"packs={str(self.packs_dir)!r})")

    def __str__(self) -> str:
        """Human-readable, one line: name plus where its files live."""
        return (f"{self.name}\n"
                f"  config: {self.config_path}\n"
                f"  run:    {self.runscript_path}\n"
                f"  models: {self.models_dir or '-'}\n"
                f"  packs:  {self.packs_dir or '-'}")

    

    def start(self) -> None:
        """Runs the model's run script, same modalities as EngineController.start().

        Output is captured live via PSEngine.stream() and appended to the
        model's log; `starting` clears when the "ready:" marker appears or
        the script exits. The script runs in its own session, so it survives
        the app quitting.
        """
        from engine import DATA_DIR  # local: engine imports Model

        if self.starting or not self.runscript_path.is_file():
            return
        DATA_DIR.mkdir(parents=True, exist_ok=True)

        stream = PSEngine.stream(
            [str(self.runscript_path)], track_progress=False, start_new_session=True
        )
        self._start_stream = stream  # keep the QObject alive until it finishes

        log = (DATA_DIR / f"model-{self.name}.log").open("ab")
        self._start_log = log
        stream.output.connect(self._on_start_output)
        stream.finished.connect(self._on_start_finished)
        self.starting = True

    def _on_start_output(self, line: str) -> None:
        """Runs on the GUI thread (queued signal): log output, watch for ready."""

        if self._start_log is not None:
            self._start_log.write(line.encode() + b"\n")
            self._start_log.flush()
        if READY_MARKER in line:
            self.starting = False

    def _on_start_finished(self, code: int) -> None:
        """Runs on the GUI thread (queued signal): clean up after the script."""
        if self._start_stream is not None:
            self._start_stream.output.disconnect()
            self._start_stream.finished.disconnect()
            self._start_stream = None
        if self._start_log is not None:
            self._start_log.close()
            self._start_log = None
        self.starting = False

    def shutdown(self) -> None:
        """Stops output monitoring at app exit; the script keeps running."""
        if self._start_stream is not None:
            self._start_stream.shutdown()
            self._start_stream = None
        if self._start_log is not None:
            self._start_log.close()
            self._start_log = None

    def configure(self) -> bool:
        """Open the model's config JSON in a text editor.

        Tries `xdg-open` first (the desktop's default handler for the file),
        then a GUI editor, and finally a terminal running nano.
        Returns False when no editor could be found.
        """
        config = str(self.config_path)
        if shutil.which("xdg-open"):
            try:
                subprocess.Popen(["xdg-open", config], start_new_session=True)
                return True
            except OSError:
                pass
        for editor in ("gedit", "kate", "mousepad", "pluma"):
            if shutil.which(editor):
                subprocess.Popen([editor, config], start_new_session=True)
                return True
        for term in ("x-terminal-emulator", "gnome-terminal", "konsole", "xterm"):
            if shutil.which(term):
                subprocess.Popen([term, "-e", "nano", config], start_new_session=True)
                return True
        return False

    def delete(self) -> None:
        """Delete the model's config, run script, models and packs folders.

        Only the model's own entries are removed; the parent data folder and
        any other model are left untouched. Missing pieces are ignored, so
        deleting an already broken/partial model still succeeds.
        """
        for path in (self.config_path, self.runscript_path):
            if path.is_file() or path.is_symlink():
                path.unlink()
        for folder in (self.models_dir, self.packs_dir):
            if folder is not None and folder.is_dir():
                shutil.rmtree(folder)

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Model):
            return NotImplemented
        return (self.config_path, self.runscript_path) == (other.config_path, other.runscript_path)

    def __hash__(self) -> int:
        return hash((self.config_path, self.runscript_path))

    @staticmethod
    def _find_data_root(engine_dir: Path) -> Path | None:
        """The `<Engine>-data` folder, e.g. PolyStrata-data next to PolyStrata.

        Searches the engine folder's ancestors, from the nearest upwards, up to
        `DATA_DIR_SEARCH_DEPTH` levels: at each level a folder named after the
        engine wins over any other `*-data` folder.
        """
        for parent in engine_dir.parents[:DATA_DIR_SEARCH_DEPTH]:
            for candidate in sorted(parent.glob(f"*{DATA_DIR_SUFFIX}")):
                if candidate.is_dir() and candidate.name.lower().startswith(engine_dir.name.lower()):
                    return candidate
            for candidate in sorted(parent.glob(f"*{DATA_DIR_SUFFIX}")):
                if candidate.is_dir():
                    return candidate
        return None

    @staticmethod
    def _index_by_name(root: Path) -> dict[str, Path]:
        """Map lowercased subfolder names to their paths (casing may differ)."""
        return {p.name.lower(): p for p in root.iterdir() if p.is_dir()} if root.is_dir() else {}

    @staticmethod
    def find_models(engine_dir: Path | None = None) -> list["Model"]:
        """List the models installed in the engine's `terminal` folder.

        A model is a `strata-<name>.json` config; its `run-<name>.sh` script
        is matched by name. Only configs with a matching run script are
        returned, since a config alone can't be started.

        Each model also carries its paths in an `<Engine>-data` folder, searched
        for in the engine folder and its ancestors (`models/<name>` and
        `packs/<name>`), matched case-insensitively.
        """
        if engine_dir is None:
            Log.debug("Model.find_models(): no engine dir, cannot look for models")
            return []
        engine_dir = Path(engine_dir)

        terminal = engine_dir / TERMINAL_DIR
        if not terminal.is_dir():
            Log.debug(f"Model.find_models(): no {terminal} folder")
            return []

        runs = {
            f.stem[len(MODEL_RUN_PREFIX):].lower(): f
            for f in terminal.iterdir()
            if f.is_file() and f.name.lower().startswith(MODEL_RUN_PREFIX)
            and f.suffix.lower() == ".sh"
        }

        data_root = Model._find_data_root(engine_dir)
        models_root = data_root / MODELS_SUBDIR if data_root else None
        packs_root = data_root / PACKS_SUBDIR if data_root else None
        models_index = Model._index_by_name(models_root) if models_root else {}
        packs_index = Model._index_by_name(packs_root) if packs_root else {}

        models: list[Model] = []
        for config in sorted(terminal.iterdir()):
            if not (config.is_file() and config.name.lower().startswith(MODEL_CONFIG_PREFIX)
                    and config.suffix.lower() == ".json"):
                continue
            name = config.name[len(MODEL_CONFIG_PREFIX):-len(config.suffix)]
            run = runs.get(name.lower())
            if run is None:
                Log.debug(f"Model.find_models(): no run script for {config.name}")
                continue
            # No data folders means the model isn't really installed: skip it.
            key = name.lower()
            models_dir = models_index.get(key)
            packs_dir = packs_index.get(key)
            if models_dir is None or packs_dir is None:
                Log.debug(f"Model.find_models(): no data for {config.name}, skipping")
                continue
            models.append(Model(
                config,
                run,
                models_dir,
                packs_dir,
                data_root,
            ))

        return models


def _strip_prefix(filename: str, prefix: str) -> str:
    """`strata-qwen.json` -> `qwen` for the given prefix, else ''."""
    if filename.lower().startswith(prefix.lower()) and len(filename) > len(prefix):
        stem = filename[: -len(Path(filename).suffix)]
        return stem[len(prefix):]
    return ""