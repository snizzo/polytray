"""Entry point for the polytray tray app."""

import argparse
import sys

from PySide6.QtWidgets import QApplication, QSystemTrayIcon

from config import AppConfig
from tray_app import TrayApp



APP_NAME = "Polytray"

def handle_args() -> argparse.Namespace:
    """Parse command-line arguments. Returns a namespace of parsed args."""
    parser = argparse.ArgumentParser(
        prog=APP_NAME,
        description="Polytray - Simple inference engine manager",
    )
    
    # arguments, add them here as needed

    # run this in development environment
    parser.add_argument(
        "--test",
        action="store_true",
        default=False,
        help="Run in test mode.",
    )

    parser.add_argument(
        "--verbose",
        action="store_true",
        default=False,
        help="Enable verbose output.",
    )

    return parser.parse_args()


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

    # handling command line arguments
    args = handle_args()

    AppConfig.load()
    AppConfig.set_verbose(args.verbose)
    AppConfig.set_testing(args.test)
    tray_app = TrayApp(app)  # keep a reference: tray icon dies if GC'd
    tray_app.run()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()