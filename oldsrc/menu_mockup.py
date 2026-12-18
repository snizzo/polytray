"""Throwaway mockup: how nested tray submenus render on GNOME.

Purely graphical — no logic, no engine interaction, nothing is clickable
except Quit. Delete this file whenever you like.
"""

import sys

from PySide6.QtGui import QAction
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from utils import Utility


def main() -> None:
    app = QApplication(sys.argv)

    tray = QSystemTrayIcon(Utility.make_icon())
    tray.setToolTip("Polytray mockup")

    menu = QMenu()

    # informational status line (disabled, like the real one)
    status = QAction("Status: 🟢 Running — qwen4-ud-iq4_xs", menu)
    status.setEnabled(False)
    menu.addAction(status)

    # --- Engine submenu (level 1) -------------------------------------
    engine_menu = menu.addMenu("Engine")

    act_install = QAction("Install", engine_menu)
    engine_menu.addAction(act_install)

    # --- Start submenu (level 2, nested) ------------------------------
    start_menu = engine_menu.addMenu("Start")
    for name in ("qwen4-ud-iq4_xs", "inkling2-iq4_nl"):
        start_menu.addAction(QAction(name, start_menu))
    start_menu.addAction(QAction("(default)", start_menu))
    start_menu.addSeparator()
    # a disabled entry, to see how greying-out renders inside a submenu
    not_installed = QAction("some-other-model", start_menu)
    not_installed.setEnabled(False)
    start_menu.addAction(not_installed)

    stop = QAction("Stop", engine_menu)
    engine_menu.addAction(stop)

    panel = QAction("Open web panel", menu)
    menu.addAction(panel)

    menu.addSeparator()

    act_quit = QAction("Quit", menu)
    act_quit.triggered.connect(app.quit)
    menu.addAction(act_quit)

    tray.setContextMenu(menu)
    tray.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()