"""Einstellungsdialog."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSlider,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from ..config import Settings


class SettingsDialog(QDialog):
    def __init__(self, settings: Settings, parent=None):
        super().__init__(parent, Qt.WindowStaysOnTopHint)
        self.setWindowTitle("PoE2 Leveling Guide – Einstellungen")
        self.settings = settings
        self.reset_requested = False

        self.log_path = QLineEdit(settings.client_log or "")
        browse = QPushButton("Suchen…")
        browse.clicked.connect(self._browse_log)
        log_row = QHBoxLayout()
        log_row.addWidget(self.log_path, 1)
        log_row.addWidget(browse)

        self.route_path = QLineEdit(settings.route_file or "")
        self.route_path.setPlaceholderText("leer = mitgelieferte Route")
        browse_route = QPushButton("Suchen…")
        browse_route.clicked.connect(self._browse_route)
        route_row = QHBoxLayout()
        route_row.addWidget(self.route_path, 1)
        route_row.addWidget(browse_route)

        self.build_code = QPlainTextEdit(settings.build_code)
        self.build_code.setPlaceholderText(
            "Path-of-Building-2-Exportcode oder pobb.in-Link einfügen\n"
            "(in PoB: Import/Export Build → Generate → Copy)"
        )
        self.build_code.setFixedHeight(80)
        self.all_specs = QCheckBox("Alle Bäume des Builds nacheinander nutzen (z. B. 'Lvl 30', 'Lvl 60')")
        self.all_specs.setChecked(settings.use_all_specs)

        self.opacity = QSlider(Qt.Horizontal)
        self.opacity.setRange(30, 100)
        self.opacity.setValue(int(settings.overlay_opacity * 100))
        self.width_box = QSpinBox()
        self.width_box.setRange(240, 900)
        self.width_box.setValue(settings.overlay_width)
        self.font_box = QSpinBox()
        self.font_box.setRange(8, 20)
        self.font_box.setValue(settings.font_size)
        self.click_through = QCheckBox("Klicks gehen durch das Overlay hindurch (Knöpfe ausgeblendet)")
        self.click_through.setChecked(settings.click_through)
        self.only_active = QCheckBox("Tastenkürzel nur, wenn das Spielfenster aktiv ist")
        self.only_active.setChecked(settings.only_when_game_active)

        hk = settings.hotkeys
        self.hk_next = QLineEdit(hk.next_step)
        self.hk_prev = QLineEdit(hk.prev_step)
        self.hk_toggle = QLineEdit(hk.toggle_overlay)
        self.hk_tree = QLineEdit(hk.passive_tree)
        self.hk_close = QLineEdit(hk.close_tree)

        form = QFormLayout()
        form.addRow("Client.txt:", self._wrap(log_row))
        form.addRow("Route (YAML):", self._wrap(route_row))
        form.addRow("Build (PoB):", self.build_code)
        form.addRow("", self.all_specs)
        form.addRow("Deckkraft:", self.opacity)
        form.addRow("Breite:", self.width_box)
        form.addRow("Schriftgröße:", self.font_box)
        form.addRow("", self.click_through)
        form.addRow("", self.only_active)
        form.addRow(QLabel("<b>Tastenkürzel</b> (z. B. f7, ctrl+f7, p)"))
        form.addRow("Schritt erledigt:", self.hk_next)
        form.addRow("Schritt zurück:", self.hk_prev)
        form.addRow("Overlay ein/aus:", self.hk_toggle)
        form.addRow("Passivbaum zeigen:", self.hk_tree)
        form.addRow("Passivbaum schließen:", self.hk_close)

        reset = QPushButton("Fortschritt des aktuellen Charakters zurücksetzen")
        reset.clicked.connect(self._reset)

        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)

        disclaimer = QLabel(
            "<small>Dieses Tool liest nur die Logdatei des Spiels und zeigt Hinweise an. "
            "Es ist nicht mit Grinding Gear Games verbunden oder von GGG unterstützt.</small>"
        )
        disclaimer.setWordWrap(True)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(reset)
        layout.addWidget(disclaimer)
        layout.addWidget(buttons)
        self.resize(620, 640)

    @staticmethod
    def _wrap(inner) -> QWidget:
        w = QWidget()
        inner.setContentsMargins(0, 0, 0, 0)
        w.setLayout(inner)
        return w

    def _browse_log(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Client.txt auswählen", "", "Client.txt (Client.txt);;Textdateien (*.txt)")
        if path:
            self.log_path.setText(path)

    def _browse_route(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Route auswählen", "", "YAML (*.yaml *.yml)")
        if path:
            self.route_path.setText(path)

    def _reset(self) -> None:
        if QMessageBox.question(self, "Zurücksetzen", "Fortschritt wirklich auf Schritt 1 setzen?") == QMessageBox.Yes:
            self.reset_requested = True

    def _save(self) -> None:
        s = self.settings
        s.client_log = self.log_path.text().strip() or None
        s.route_file = self.route_path.text().strip() or None
        s.build_code = self.build_code.toPlainText().strip()
        s.use_all_specs = self.all_specs.isChecked()
        s.overlay_opacity = self.opacity.value() / 100
        s.overlay_width = self.width_box.value()
        s.font_size = self.font_box.value()
        s.click_through = self.click_through.isChecked()
        s.only_when_game_active = self.only_active.isChecked()
        s.hotkeys.next_step = self.hk_next.text().strip().lower()
        s.hotkeys.prev_step = self.hk_prev.text().strip().lower()
        s.hotkeys.toggle_overlay = self.hk_toggle.text().strip().lower()
        s.hotkeys.passive_tree = self.hk_tree.text().strip().lower()
        s.hotkeys.close_tree = self.hk_close.text().strip().lower()
        self.accept()
