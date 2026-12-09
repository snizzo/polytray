"""Entry point for the polymanager tray app."""

import sys

from PySide6.QtWidgets import QApplication, QSystemTrayIcon

from tray_app import TrayApp

APP_NAME = "Polymanager"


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

    tray_app = TrayApp(app)  # keep a reference: tray icon dies if GC'd
    tray_app.run()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()