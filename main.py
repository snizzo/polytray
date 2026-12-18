"""Entry point for the polytray tray app."""

import faulthandler
import sys
from pathlib import Path

# The app modules live in src/; keep this file at the repo root as the
# single entry point. Flat imports (from config import ...) then work.
sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from PySide6.QtWidgets import QApplication, QSystemTrayIcon  # noqa: E402

from config import AppConfig  # noqa: E402
from engine_dialog import EngineFinderDialog  # noqa: E402
from engine_script import EngineScript  # noqa: E402
from tray_app import TrayApp  # noqa: E402

APP_NAME = "Polytray"


def resolve_engine_installation(config: AppConfig, tray_app: TrayApp) -> None:
    """Make sure a PolyStrata installation is configured before the tray runs.

    If the configured dir is fine, nothing happens. Otherwise ask the user:
    a found candidate or a valid manual path is saved to the config; if they
    have nothing, the existing 'Install engine' flow takes over.
    """
    if (config.engine_dir / "setup.sh").exists():
        return  # the configured location already has an installation

    dialog = EngineFinderDialog(EngineScript.candidates())
    if dialog.exec() != EngineFinderDialog.DialogCode.Accepted:
        return  # cancelled: tray still runs, status will show "script not found"

    if dialog.install_requested:
        tray_app.engine.install()  # clone into config.engine_dir
        tray_app._refresh_status()  # show the installing state right away
        return

    if dialog.selected_path is not None:
        config.engine_dir = dialog.selected_path
        config.save()
        # Point the live objects at the newly chosen installation.
        script = EngineScript(dialog.selected_path / "setup.sh")
        tray_app.engine.script = script
        tray_app.models.script = script
        tray_app._refresh_status()


def main() -> None:
    faulthandler.enable()  # print a Python stack on crashes (e.g. segfaults)
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setQuitOnLastWindowClosed(False)  # keep running when window is hidden

    if not QSystemTrayIcon.isSystemTrayAvailable():
        print(
            "WARNING: No system tray detected. On GNOME install the "
            "'AppIndicator and KStatusNotifierItem Support' extension.",
            file=sys.stderr,
        )

    config = AppConfig.load()
    tray_app = TrayApp(app, config)  # keep a reference: tray icon dies if GC'd
    resolve_engine_installation(config, tray_app)
    tray_app.run()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()