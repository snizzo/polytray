"""Small dialog to install a PolyStrata model non-interactively."""

import threading

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLabel,
    QVBoxLayout,
)

from models import ModelManager


class ModelInstallDialog(QDialog):
    """Family/size picker for `setup.sh --setup --no-start`.

    The catalog comes from `setup.sh --help`, which takes a second or two,
    so it is parsed on a worker thread and delivered back to the GUI thread
    via a signal (never touching widgets off-thread).
    """

    _catalog_ready = Signal(dict)

    def __init__(self, manager: ModelManager, parent=None) -> None:
        super().__init__(parent)
        self.manager = manager
        self.setWindowTitle("Install model")
        self.setMinimumWidth(360)

        layout = QVBoxLayout(self)

        form = QFormLayout()
        self.family_box = QComboBox()
        self.model_box = QComboBox()
        form.addRow("Family:", self.family_box)
        form.addRow("Model size:", self.model_box)
        layout.addLayout(form)

        self.note = QLabel("Loading model list…")
        self.note.setWordWrap(True)
        layout.addWidget(self.note)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok
            | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Install")
        buttons.accepted.connect(self._on_install)
        buttons.rejected.connect(self.reject)
        self.install_button = buttons.button(QDialogButtonBox.StandardButton.Ok)
        self.install_button.setEnabled(False)  # until the catalog arrives
        layout.addWidget(buttons)

        self._catalog_ready.connect(self._populate)
        threading.Thread(target=self._load_catalog, daemon=True).start()

    def _load_catalog(self) -> None:
        self._catalog_ready.emit(self.manager.catalog())

    def _populate(self, catalog: dict) -> None:
        families = catalog.get("families", [])
        models = catalog.get("models", [])
        if not families or not models:
            self.note.setText("Could not read the model list from setup.sh --help.")
            return
        self.family_box.addItems(families)
        self.model_box.addItems(models)
        self.note.setText(
            "Sizes are the full catalogue; setup.sh rejects a size its "
            "family doesn't offer."
        )
        self.install_button.setEnabled(True)

    def _on_install(self) -> None:
        family = self.family_box.currentText()
        model = self.model_box.currentText()
        if family and model:
            self.manager.install(family, model)
            self.accept()
