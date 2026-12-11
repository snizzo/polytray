"""Entry point for the polytray tray app."""

import sys

from PySide6.QtWidgets import QApplication, QSystemTrayIcon

from config import AppConfig
from tray_app import TrayApp

APP_NAME = "Polytray"


def main() -> None:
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
    tray_app.run()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()