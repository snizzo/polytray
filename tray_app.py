"""Tray icon and its context menu."""

from PySide6.QtCore import QObject, QUrl, QTimer
from PySide6.QtGui import QAction, QDesktopServices
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from config import AppConfig
from engine import EngineController
from utils import Utility

STATUS_POLL_MS = 3000  # how often the engine status is re-checked


class TrayApp(QObject):
    """Owns the tray icon and its menu."""

    def __init__(self, app: QApplication, config: AppConfig) -> None:
        super().__init__()
        self.app = app
        self.config = config
        self.engine = EngineController(config)

        self.tray = QSystemTrayIcon(Utility.make_icon())
        self.tray.setToolTip(app.applicationName())

        self.tray.setContextMenu(self._build_menu())

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._refresh_status)
        self._timer.start(STATUS_POLL_MS)
        self._refresh_status()

    def _build_menu(self) -> QMenu:
        menu = QMenu()

        self.act_status = QAction("Status: …", menu)
        self.act_status.setEnabled(False)  # informational only
        menu.addAction(self.act_status)

        self.act_install = QAction("Install engine", menu)
        self.act_install.triggered.connect(self._on_install)
        menu.addAction(self.act_install)

        self.act_start = QAction("Start Engine", menu)
        self.act_start.triggered.connect(self._on_start)
        menu.addAction(self.act_start)

        self.act_stop = QAction("Stop Engine", menu)
        self.act_stop.triggered.connect(self._on_stop)
        menu.addAction(self.act_stop)

        self.act_panel = QAction("Open web panel", menu)
        self.act_panel.triggered.connect(self._on_open_panel)
        menu.addAction(self.act_panel)

        menu.addSeparator()

        act_quit = QAction("Quit", menu)
        act_quit.triggered.connect(self.quit)
        menu.addAction(act_quit)
        return menu

    def _refresh_status(self) -> None:
        name = self.app.applicationName()

        if self.engine.installing:
            self.tray.setIcon(Utility.make_loading_icon())
            self.tray.setToolTip(f"{name} — installing engine")
            self.act_status.setText("Status: 🟠 Installing engine…")
            self.act_install.setEnabled(False)
            self.act_start.setEnabled(False)
            self.act_stop.setEnabled(False)
            self.act_panel.setEnabled(False)
            return

        if not self.engine.script_found:
            self.tray.setIcon(Utility.make_stopped_icon())
            self.tray.setToolTip(f"{name} — script not found")
            self.act_status.setText("Status: 🔴 Stopped (PolyStrata script not found)")
            self.act_install.setEnabled(True)  # offer the clone
            self.act_start.setEnabled(False)
            self.act_stop.setEnabled(False)
            self.act_panel.setEnabled(False)
            return

        self.act_install.setEnabled(False)  # engine already present

        if self.engine.starting:
            self._show_loading()
            return

        running = self.engine.is_running()
        self.tray.setIcon(Utility.make_icon() if running else Utility.make_stopped_icon())
        self.tray.setToolTip(f"{name} — {'running' if running else 'stopped'}")
        self.act_status.setText(f"Status: {'🟢 Running' if running else '🔴 Stopped'}")
        self.act_start.setEnabled(not running)
        self.act_stop.setEnabled(running)
        self.act_panel.setEnabled(running)  # panel only reachable while up

    def _show_loading(self) -> None:
        """Orange 'loading' icon + menu state. Called synchronously on Start."""
        name = self.app.applicationName()
        self.tray.setIcon(Utility.make_loading_icon())
        self.tray.setToolTip(f"{name} — loading")
        self.act_status.setText("Status: 🟠 Loading…")
        self.act_start.setEnabled(False)
        self.act_stop.setEnabled(True)  # Stop can cancel a load
        self.act_panel.setEnabled(False)  # not serving yet

    def _on_install(self) -> None:
        self.engine.install()
        self._refresh_status()  # show the installing state right away

    def _on_start(self) -> None:
        self._show_loading()  # orange icon first, before anything else
        self.engine.start()
        self._refresh_status()  # revert if start() decided not to launch

    def _on_stop(self) -> None:
        self.engine.stop()

    def _on_open_panel(self) -> None:
        QDesktopServices.openUrl(QUrl(self.config.panel_url))

    def run(self) -> None:
        self.tray.show()

    def quit(self, _checked: bool = False) -> None:
        self.tray.hide()
        self.app.quit()