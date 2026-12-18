"""Tray icon and its context menu."""

from PySide6.QtCore import QObject, QUrl, QTimer
from PySide6.QtGui import QAction, QDesktopServices
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from config import AppConfig
from engine import EngineController
from models import ModelManager
from models_dialog import ModelInstallDialog
from utils import Utility

STATUS_POLL_MS = 3000  # how often the engine status is re-checked


class TrayApp(QObject):
    """Owns the tray icon and its menu."""

    def __init__(self, app: QApplication, config: AppConfig) -> None:
        super().__init__()
        self.app = app
        self.config = config
        self.engine = EngineController(config)
        self.models = ModelManager(config)
        self._model_dialog: ModelInstallDialog | None = None

        self.tray = QSystemTrayIcon(Utility.make_icon())
        self.tray.setToolTip(app.applicationName())

        self.tray.setContextMenu(self._build_menu())

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._refresh_status)
        self._timer.start(STATUS_POLL_MS)
        self._refresh_status()

    def _build_menu(self) -> QMenu:
        menu = QMenu()
        # The status poll must not touch the menu while it's on screen:
        # on Wayland that re-triggers a popup grab (and spams warnings).
        self._menu_open = False
        menu.aboutToShow.connect(lambda: setattr(self, "_menu_open", True))
        menu.aboutToHide.connect(lambda: setattr(self, "_menu_open", False))

        self.act_status = QAction("Status: …", menu)
        self.act_status.setEnabled(False)  # informational only
        menu.addAction(self.act_status)

        engine_menu = menu.addMenu("Engine")

        # Two install entries, toggled by _refresh_status: clone the engine
        # while it's missing, pick a model to install once it's there.
        self.act_install_engine = QAction("Install engine", engine_menu)
        self.act_install_engine.triggered.connect(self._on_install_engine)
        self.act_install_engine.setVisible(False)
        engine_menu.addAction(self.act_install_engine)

        self.act_install_model = QAction("Install model…", engine_menu)
        self.act_install_model.triggered.connect(self._on_install_model)
        self.act_install_model.setVisible(False)
        engine_menu.addAction(self.act_install_model)

        # Start is a submenu: one entry per installed model + the default
        # (setup.sh --yes). Entries are synced by the status poll — never
        # while the menu is being displayed (see _sync_model_entries).
        self.start_menu = engine_menu.addMenu("Start")
        # What the DBus tray menu actually enumerates is the submenu's
        # menuAction, not the QMenu widget — setVisible on the widget alone
        # leaves the entry visible. _set_start_visible handles both.
        self._start_action = self.start_menu.menuAction()
        self._start_action.setVisible(False)  # until _refresh_status decides
        self._model_separator = self.start_menu.addSeparator()
        self._model_actions: list[QAction] = []
        self._known_models: list[str] | None = None

        self.act_start = QAction("Default", self.start_menu)
        self.act_start.triggered.connect(self._on_start)
        self.start_menu.addAction(self.act_start)

        self.act_stop = QAction("Stop", engine_menu)
        self.act_stop.triggered.connect(self._on_stop)
        self.act_stop.setVisible(False)  # until _refresh_status decides
        engine_menu.addAction(self.act_stop)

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

        if getattr(self, "_menu_open", False):
            return  # user is looking at the menu; update when it closes

        if self.engine.installing:
            self.tray.setIcon(Utility.make_loading_icon())
            self.tray.setToolTip(f"{name} — installing engine")
            self.act_status.setText("Status: 🟠 Installing engine…")
            self.act_install_engine.setEnabled(False)
            self._set_engine_actions_enabled(False)
            self._set_start_visible(False)
            self.act_stop.setVisible(False)
            return

        if not self.engine.script_found:
            self.tray.setIcon(Utility.make_stopped_icon())
            self.tray.setToolTip(f"{name} — script not found")
            self.act_status.setText("Status: 🔴 Stopped (PolyStrata script not found)")
            self.act_install_engine.setEnabled(True)  # offer the clone
            self.act_install_engine.setVisible(True)
            self.act_install_model.setVisible(False)  # nothing to install into yet
            self._set_engine_actions_enabled(False)
            self._set_start_visible(False)
            self.act_stop.setVisible(False)
            return

        # Engine present: offer the model installer instead of the clone.
        self.act_install_engine.setVisible(False)
        self.act_install_model.setVisible(True)
        # If this app cloned the engine, ModelManager needs to see it too.
        if self.models.script is None:
            self.models.script = self.engine.script

        if self.models.busy and not self.engine.is_running():
            # Model install running, server not up yet. Once it is, the
            # normal running state below takes over (setup may still be
            # working in the background — that's fine).
            self.tray.setIcon(Utility.make_loading_icon())
            self.tray.setToolTip(f"{name} — installing model")
            self.act_status.setText("Status: 🟠 Installing model…")
            self._set_engine_actions_enabled(False)
            self.act_install_model.setEnabled(False)
            self._set_start_visible(False)
            self.act_stop.setVisible(False)
            return

        if self.engine.starting:
            self._show_loading()
            return

        running = self.engine.is_running()
        self.tray.setIcon(Utility.make_icon() if running else Utility.make_stopped_icon())
        self.tray.setToolTip(f"{name} — {'running' if running else 'stopped'}")
        self.act_status.setText(f"Status: {'🟢 Running' if running else '🔴 Stopped'}")
        # Start only makes sense while nothing is up; Stop only while
        # something is. Swap them instead of greying entries out.
        self._set_start_visible(not running)
        self.act_stop.setVisible(running)
        self.act_start.setEnabled(not running)
        self.act_stop.setEnabled(running)
        self.act_panel.setEnabled(running)  # panel only reachable while up
        self.act_install_model.setEnabled(True)
        self._sync_model_entries()

    def _set_engine_actions_enabled(self, enabled: bool) -> None:
        """Enable/disable the actions that act on the engine (status line aside)."""
        self.act_start.setEnabled(enabled)
        self.act_stop.setEnabled(enabled)
        self.act_panel.setEnabled(enabled)

    def _set_start_visible(self, visible: bool) -> None:
        """Show/hide the Start submenu (widget *and* its menuAction)."""
        self.start_menu.setVisible(visible)
        self._start_action.setVisible(visible)

    def _sync_model_entries(self) -> None:
        """Keep the Start ▸ entries in step with the installed models.

        Called from the status poll, but the menu tree is only rebuilt when
        the list actually changes — modifying an exported tray menu while
        the user is looking at it is asking for trouble. (And aboutToShow
        never fires for a DBus-exported tray menu, so the poll is the only
        reliable hook.)
        """
        names = [m.name for m in self.models.installed()]
        if names == self._known_models:
            return
        self._known_models = names

        for act in self._model_actions:
            self.start_menu.removeAction(act)
        self._model_actions.clear()

        for name in names:
            act = QAction(name, self.start_menu)
            act.triggered.connect(
                lambda _checked=False, n=name: self._on_start_model(n)
            )
            self.start_menu.insertAction(self._model_separator, act)
            self._model_actions.append(act)
        if not names:
            hint = QAction("No models installed", self.start_menu)
            hint.setEnabled(False)
            self.start_menu.insertAction(self._model_separator, hint)
            self._model_actions.append(hint)
        self._model_separator.setVisible(bool(names))

    def _show_loading(self) -> None:
        """Orange 'loading' icon + menu state. Called synchronously on Start."""
        name = self.app.applicationName()
        self.tray.setIcon(Utility.make_loading_icon())
        self.tray.setToolTip(f"{name} — loading")
        self.act_status.setText("Status: 🟠 Loading…")
        self._set_start_visible(False)  # nothing to start while loading
        self.act_start.setEnabled(False)
        self.act_stop.setVisible(True)
        self.act_stop.setEnabled(True)  # Stop can cancel a load
        self.act_panel.setEnabled(False)  # not serving yet

    def _on_install_engine(self) -> None:
        self.engine.install()
        self._refresh_status()  # show the installing state right away

    def _on_install_model(self) -> None:
        # No QWidget parent to hand the dialog (the tray icon isn't one),
        # so keep our own reference or it gets garbage-collected mid-use.
        dlg = self._model_dialog
        if dlg is not None and dlg.isVisible():
            dlg.raise_()
            dlg.activateWindow()
            return
        dlg = self._model_dialog = ModelInstallDialog(self.models)
        dlg.show()
        dlg.raise_()  # no main window to anchor to — force front + focus
        dlg.activateWindow()

    def _on_start_model(self, model: str) -> None:
        if self.engine.starting or self.engine.is_running():
            return  # one engine at a time — Stop first to switch models
        result = self.models.start(model)
        if result is None:
            return
        proc, offset = result
        self._show_loading()  # orange icon first, before anything else
        self.engine.track_start(proc, offset)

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