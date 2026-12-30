"""Tray icon and its context menu."""

from PySide6.QtCore import QObject, QUrl, QTimer
from PySide6.QtGui import QAction, QDesktopServices
from PySide6.QtWidgets import QApplication, QFileDialog, QMenu, QMessageBox, QSystemTrayIcon


from config import AppConfig
from engine import EngineController
from utils import Utility

STATUS_POLL_MS = 3000  # how often the engine status is re-checked


class TrayApp(QObject):
    """Owns the tray icon and its menu."""

    def __init__(self, app: QApplication) -> None:
        super().__init__()
        self.app = app
        self.engine = EngineController()

        self.tray = QSystemTrayIcon(Utility.make_icon())
        self.tray.setToolTip(app.applicationName())

        self.tray.setContextMenu(self._build_menu())

        # autostart monitoring
        if not AppConfig.get_testing():
            self.start_monitoring()
        else:
            # forcing no script for now
            #self._refresh_status()
            print("Testing...")
            
            pass

    def start_monitoring(self):
        # start the timer monitoring the process
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._refresh_status)
        self._timer.start(STATUS_POLL_MS)
        self._refresh_status()

    
    # graphically builds the menu
    def _build_menu(self) -> QMenu:
        menu = QMenu()

        self.act_status = QAction("Status: …", menu)
        self.act_status.setEnabled(False)  # informational only
        menu.addAction(self.act_status)

        menu.addSeparator()

        self.act_start = QAction("Start", menu)
        self.act_start.triggered.connect(self._on_start)
        menu.addAction(self.act_start)

        self.act_stop = QAction("Stop", menu)
        self.act_stop.triggered.connect(self._on_stop)
        menu.addAction(self.act_stop)

        menu.addSeparator()

        # available models or empty disabled item showing "No models available"
        self.models_menu = QMenu("Models", menu)
        menu.addMenu(self.models_menu)
        self._rebuild_models_menu()

        engine_menu = menu.addMenu("Engine")
        self.act_install = QAction("Install", engine_menu)
        self.act_install.triggered.connect(self._on_install)
        engine_menu.addAction(self.act_install)

        self.act_setup = QAction("Setup", engine_menu)
        self.act_setup.triggered.connect(self._on_setup)
        engine_menu.addAction(self.act_setup)

        self.act_update = QAction("Update", engine_menu)
        self.act_update.triggered.connect(self._on_update)
        engine_menu.addAction(self.act_update)

        settings_menu = menu.addMenu("Settings")

        self.act_panel = QAction("Open web panel", settings_menu)
        self.act_panel.triggered.connect(self._on_open_panel)
        settings_menu.addAction(self.act_panel)

        self.act_set_path = QAction("Set Engine Path", settings_menu)
        self.act_set_path.triggered.connect(self._on_set_engine_path)
        settings_menu.addAction(self.act_set_path)
        act_about = QAction("About", settings_menu)
        act_about.triggered.connect(self._on_about)
        settings_menu.addAction(act_about)

        act_quit = QAction("Quit", menu)
        act_quit.triggered.connect(self.quit)
        menu.addAction(act_quit)
        return menu

    # called to refresh process
    def _refresh_status(self) -> None:
        name = self.app.applicationName()

        if self.engine.installing:
            self.tray.setIcon(Utility.make_loading_icon())
            self.tray.setToolTip(f"{name} — installing engine")
            self.act_status.setText("Status: 🟠 Installing…")
            self.act_install.setEnabled(False)
            self.act_start.setEnabled(False)
            self.act_stop.setEnabled(False)
            self.act_setup.setEnabled(False)
            self.act_update.setEnabled(False)
            self.act_panel.setEnabled(False)
            self.act_set_path.setEnabled(False)
            return

        if not self.engine.get_script():
            self.tray.setIcon(Utility.make_stopped_icon())
            self.tray.setToolTip(f"{name} — script not found")
            self.act_status.setText("Status: 🔴 Not Installed")
            self.act_install.setEnabled(True)  # offer the clone
            self.act_start.setEnabled(False)
            self.act_stop.setEnabled(False)
            self.act_setup.setEnabled(False)  # nothing to set up yet
            self.act_update.setEnabled(False)
            self.act_panel.setEnabled(False)
            self.act_set_path.setEnabled(True)
            return

        self.act_install.setEnabled(False)  # engine already present

        if self.engine.starting or any(m.starting for m in self.engine.models):
            self._show_loading()
            return

        running = self.engine.is_running()
        self.tray.setIcon(Utility.make_icon() if running else Utility.make_stopped_icon())
        self.tray.setToolTip(f"{name} — {'running' if running else 'stopped'}")
        self.act_status.setText(f"Status: {'🟢 Running' if running else '🔴 Stopped'}")
        self.act_start.setEnabled(not running)
        self.act_stop.setEnabled(running)
        self.act_setup.setEnabled(not running)  # setup/update need the engine stopped
        self.act_update.setEnabled(not running)
        self.act_panel.setEnabled(running)  # panel only reachable while up
        self.act_set_path.setEnabled(not running)
        self._update_model_start_state()

    # loading phase
    def _show_loading(self) -> None:
        """Orange 'loading' icon + menu state. Called synchronously on Start."""
        name = self.app.applicationName()
        self.tray.setIcon(Utility.make_loading_icon())
        self.tray.setToolTip(f"{name} — loading")
        self.act_status.setText("Status: 🟠 Loading…")
        self.act_start.setEnabled(False)
        self.act_stop.setEnabled(True)  # Stop can cancel a load
        self.act_setup.setEnabled(False)
        self.act_update.setEnabled(False)
        self.act_panel.setEnabled(False)  # not serving yet
        self.act_set_path.setEnabled(False)

    def _on_install(self) -> None:
        self.engine.install()
        self._refresh_status()  # show the installing state right away

    def _on_start(self) -> None:
        self._show_loading()  # orange icon first, before anything else
        self.engine.start()
        self._refresh_status()  # revert if start() decided not to launch

    def _on_stop(self) -> None:
        self.engine.stop()

    def _on_update(self) -> None:
        self.engine.update()

    def _on_setup(self) -> None:
        self.engine.setup()


    def _rebuild_models_menu(self) -> None:
        """(Re)fill the models menu: one submenu per model, or a disabled note."""
        self.models_menu.clear()
        self._model_start_actions = []
        models = self.engine.models
        if not models:
            act = QAction("No models available", self.models_menu)
            act.setEnabled(False)
            self.models_menu.addAction(act)
            return
        for model in models:
            model_menu = self.models_menu.addMenu(model.name)
            act_start = QAction("Start", model_menu)
            act_start.triggered.connect(lambda _c=False, m=model: self._on_model_start(m))
            self._model_start_actions.append((model, act_start))
            model_menu.addAction(act_start)
            act_configure = QAction("Configure", model_menu)
            act_configure.triggered.connect(
                lambda _c=False, m=model: self._on_model_configure(m)
            )
            model_menu.addAction(act_configure)
            act_delete = QAction("Delete", model_menu)
            act_delete.triggered.connect(
                lambda _c=False, m=model: self._on_model_delete(m)
            )
            model_menu.addAction(act_delete)
        self._update_model_start_state()

    def _update_model_start_state(self) -> None:
        """Model Start is only active while the engine is not running/loading."""
        busy = self.engine.is_running() or self.engine.starting \
            or any(m.starting for m in self.engine.models)
        for _model, act in getattr(self, "_model_start_actions", []):
            act.setEnabled(not busy)

    def _on_model_start(self, model) -> None:
        self._show_loading()
        model.start()
        self._update_model_start_state()

    def _on_model_configure(self, model) -> None:
        if not model.configure():
            QMessageBox.warning(
                None, "Configure",
                "No text editor found. Config file:\n" + str(model.config_path),
            )

    def _on_model_delete(self, model) -> None:
        answer = QMessageBox.question(
            None,
            "Delete model",
            f"Delete model '{model.name}' and its data folders?",
        )
        if answer == QMessageBox.StandardButton.Yes:
            model.delete()
            self.engine.reload_models()  # drop it from the cached list
            self._rebuild_models_menu()

    def _on_set_engine_path(self) -> None:
        path = QFileDialog.getExistingDirectory(
            None, "Select engine folder"
        )
        if path:
            self.engine.current_folder = path
            self._rebuild_models_menu()
            self._refresh_status()

    def _on_about(self) -> None:
        QMessageBox.about(
            None,
            "About",
            f"<h3>{self.app.applicationName()}</h3>"
            "<p>Tray manager for the PolyStrata engine.</p>"
            f"<p>https://github.com/snizzo/polytray</p>",
        )

    def _on_open_panel(self) -> None:
        QDesktopServices.openUrl(QUrl(AppConfig.panel_url))

    def run(self) -> None:
        self.tray.show()

    def quit(self, _checked: bool = False) -> None:
        self.engine.shutdown()  # stop output watchers; engine keeps running
        self.tray.hide()
        self.app.quit()