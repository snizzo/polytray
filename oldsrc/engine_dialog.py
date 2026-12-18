"""Startup dialog: find (or install) the PolyStrata installation.

Shown when the configured engine dir has no setup.sh. Offers the
installations found by the automatic lookout plus a manual path; if the
user has neither, they can fall through to cloning the engine.
"""

from pathlib import Path

from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
)

from engine_script import EngineScript


class EngineFinderDialog(QDialog):
    """Asks where the PolyStrata installation lives.

    Outcomes, read after exec():
      - selected_path: set when the user picked a candidate or a valid
        manual path (the dir containing setup.sh)
      - install_requested: True when the user chose to install the engine
      - both None: cancelled
    """

    def __init__(self, candidates: list[EngineScript], parent=None) -> None:
        super().__init__(parent)
        self.selected_path: Path | None = None
        self.install_requested = False

        self.setWindowTitle("Find PolyStrata installation")
        self.setMinimumWidth(420)
        layout = QVBoxLayout(self)

        layout.addWidget(QLabel(
            "No PolyStrata installation was found at the configured location.\n"
            "Pick one of the installations found, or point to a folder "
            "containing setup.sh:"
        ))

        self.candidate_box = QComboBox()
        self.candidate_box.addItem("(none found)")
        for script in candidates:
            self.candidate_box.addItem(str(script.path), script.path.parent)
        layout.addWidget(self.candidate_box)

        row = QHBoxLayout()
        self.path_edit = QLineEdit()
        self.path_edit.setPlaceholderText("…or type / browse a path")
        browse = QPushButton("Browse…")
        browse.clicked.connect(self._on_browse)
        row.addWidget(self.path_edit)
        row.addWidget(browse)
        layout.addLayout(row)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Use selection")
        install = buttons.addButton(
            "Install engine", QDialogButtonBox.ButtonRole.ActionRole
        )
        install.setToolTip("Clone the PolyStrata repository into the configured folder")
        install.clicked.connect(self._on_install)
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _on_browse(self) -> None:
        start = self.path_edit.text() or str(Path.home())
        chosen = QFileDialog.getExistingDirectory(
            self, "PolyStrata installation folder", start
        )
        if chosen:
            self.path_edit.setText(chosen)

    def _on_accept(self) -> None:
        manual = self.path_edit.text().strip()
        if manual:
            if not (Path(manual).expanduser() / "setup.sh").exists():
                self.path_edit.setText("")  # signal: no setup.sh there
                return
            self.selected_path = Path(manual).expanduser()
        else:
            data = self.candidate_box.currentData()
            if data is None:
                return  # nothing selected: do nothing (keep dialog open)
            self.selected_path = Path(data)
        self.accept()

    def _on_install(self) -> None:
        self.install_requested = True
        self.accept()
