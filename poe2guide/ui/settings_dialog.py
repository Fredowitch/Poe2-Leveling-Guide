"""Einstellungsdialog."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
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

from ..announce import export_csv
from ..config import Settings
from ..route import Route


class SettingsDialog(QDialog):
    def __init__(self, settings: Settings, route: Route | None = None, parent=None):
        super().__init__(parent, Qt.WindowStaysOnTopHint)
        self.setWindowTitle("PoE2 Leveling Guide – Einstellungen")
        self.settings = settings
        self.route = route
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

        self.speed_pdf = QLineEdit(settings.speed_guide_pdf)
        self.speed_pdf.setPlaceholderText("optional: 'All things POE2 – Campaign Speedrun Tips' als PDF")
        browse_pdf = QPushButton("Suchen…")
        browse_pdf.clicked.connect(self._browse_pdf)
        pdf_row = QHBoxLayout()
        pdf_row.addWidget(self.speed_pdf, 1)
        pdf_row.addWidget(browse_pdf)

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
        self.auto_advance = QCheckBox("Automatisch weiterschalten beim Zonenwechsel (sonst nur per F7/F6)")
        self.auto_advance.setChecked(settings.auto_advance)
        self.only_active = QCheckBox("Tastenkürzel nur, wenn das Spielfenster aktiv ist")
        self.only_active.setChecked(settings.only_when_game_active)

        self.build_style = QComboBox()
        self.build_style.addItem("Alle Hinweise", "alle")
        self.build_style.addItem("Waffen-/Angriffsbuild (Martial)", "martial")
        self.build_style.addItem("Zauber-/Minionbuild (Caster)", "caster")
        self.build_style.setCurrentIndex(max(0, self.build_style.findData(settings.build_style)))

        # Sprachausgabe
        self.voice_on = QCheckBox("Ansagen per Sprache")
        self.voice_on.setChecked(settings.voice_enabled)
        self.voice_dir = QLineEdit(settings.voice_dir)
        self.voice_dir.setPlaceholderText("optional: Ordner mit eigenen Sprachdateien (mp3/wav)")
        browse_voice = QPushButton("Ordner…")
        browse_voice.clicked.connect(self._browse_voice)
        export_btn = QPushButton("Sprachzeilen exportieren…")
        export_btn.clicked.connect(self._export_lines)
        voice_row = QHBoxLayout()
        voice_row.addWidget(self.voice_dir, 1)
        voice_row.addWidget(browse_voice)
        voice_row.addWidget(export_btn)
        self.voice_name = QLineEdit(settings.voice_name)
        self.voice_name.setPlaceholderText("leer = erste deutsche Windows-Stimme, z. B. 'Katja' oder 'Hedda'")
        self.voice_volume = QSlider(Qt.Horizontal)
        self.voice_volume.setRange(0, 100)
        self.voice_volume.setValue(int(settings.voice_volume * 100))
        self.voice_rate = QSlider(Qt.Horizontal)
        self.voice_rate.setRange(-10, 10)
        self.voice_rate.setValue(int(settings.voice_rate * 10))
        self.reminder = QSpinBox()
        self.reminder.setRange(0, 30)
        self.reminder.setSuffix(" min")
        self.reminder.setSpecialValueText("aus")
        self.reminder.setValue(int(settings.reminder_minutes))

        self.auto_update = QCheckBox("Beim Start nach Updates suchen")
        self.auto_update.setChecked(settings.auto_update)
        self.github_token = QLineEdit(settings.github_token)
        self.github_token.setEchoMode(QLineEdit.Password)
        self.github_token.setPlaceholderText("nur nötig, solange das GitHub-Repository privat ist")

        hk = settings.hotkeys
        self.hk_next = QLineEdit(hk.next_step)
        self.hk_prev = QLineEdit(hk.prev_step)
        self.hk_toggle = QLineEdit(hk.toggle_overlay)
        self.hk_tree = QLineEdit(hk.passive_tree)
        self.hk_close = QLineEdit(hk.close_tree)
        self.hk_repeat = QLineEdit(hk.repeat_voice)
        self.hk_map = QLineEdit(hk.show_map)
        self.hk_way = QLineEdit(hk.say_way)

        form = QFormLayout()
        form.addRow("Client.txt:", self._wrap(log_row))
        form.addRow("Route (YAML):", self._wrap(route_row))
        form.addRow("Speed-Guide-PDF:", self._wrap(pdf_row))
        form.addRow("Build (PoB):", self.build_code)
        form.addRow("", self.all_specs)
        form.addRow("Deckkraft:", self.opacity)
        form.addRow("Breite:", self.width_box)
        form.addRow("Schriftgröße:", self.font_box)
        form.addRow("", self.click_through)
        form.addRow("", self.only_active)
        form.addRow("", self.auto_advance)
        form.addRow("Build-Typ:", self.build_style)
        form.addRow(QLabel("<b>Sprachausgabe</b>"))
        form.addRow("", self.voice_on)
        form.addRow("Eigene Sprachdateien:", self._wrap(voice_row))
        form.addRow("Stimme:", self.voice_name)
        form.addRow("Lautstärke:", self.voice_volume)
        form.addRow("Sprechtempo:", self.voice_rate)
        form.addRow("Erinnerung alle:", self.reminder)
        form.addRow(QLabel("<b>Updates</b>"))
        form.addRow("", self.auto_update)
        form.addRow("GitHub-Token:", self.github_token)
        form.addRow(QLabel("<b>Tastenkürzel</b> (z. B. f7, ctrl+f7, p)"))
        form.addRow("Schritt erledigt:", self.hk_next)
        form.addRow("Schritt zurück:", self.hk_prev)
        form.addRow("Overlay ein/aus:", self.hk_toggle)
        form.addRow("Passivbaum zeigen:", self.hk_tree)
        form.addRow("Passivbaum schließen:", self.hk_close)
        form.addRow("Ansage wiederholen:", self.hk_repeat)
        form.addRow("Karte zeigen:", self.hk_map)
        form.addRow("Weg ansagen:", self.hk_way)

        reset = QPushButton("Fortschritt zurücksetzen (neuer Charakter)")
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
        self.resize(680, 860)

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

    def _browse_pdf(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Speed-Guide-PDF auswählen", "", "PDF (*.pdf)")
        if path:
            self.speed_pdf.setText(path)

    def _browse_voice(self) -> None:
        path = QFileDialog.getExistingDirectory(self, "Ordner mit Sprachdateien")
        if path:
            self.voice_dir.setText(path)

    def _export_lines(self) -> None:
        if self.route is None:
            return
        path, _ = QFileDialog.getSaveFileName(self, "Sprachzeilen speichern", "sprachzeilen.csv", "CSV (*.csv)")
        if path:
            n = export_csv(self.route, path)
            QMessageBox.information(
                self,
                "Export",
                f"{n} Zeilen gespeichert.\n\nJede Zeile als eigene Datei erzeugen (z. B. mit ElevenLabs), "
                "als <datei>.mp3 benennen und in den Sprachordner legen. Fehlende Dateien liest die "
                "Windows-Stimme vor.",
            )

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
        s.auto_advance = self.auto_advance.isChecked()
        s.hotkeys.next_step = self.hk_next.text().strip().lower()
        s.hotkeys.prev_step = self.hk_prev.text().strip().lower()
        s.hotkeys.toggle_overlay = self.hk_toggle.text().strip().lower()
        s.hotkeys.passive_tree = self.hk_tree.text().strip().lower()
        s.hotkeys.close_tree = self.hk_close.text().strip().lower()
        s.hotkeys.repeat_voice = self.hk_repeat.text().strip().lower()
        s.hotkeys.show_map = self.hk_map.text().strip().lower()
        s.hotkeys.say_way = self.hk_way.text().strip().lower()
        s.speed_guide_pdf = self.speed_pdf.text().strip()
        s.build_style = self.build_style.currentData()
        s.auto_update = self.auto_update.isChecked()
        s.github_token = self.github_token.text().strip()
        s.voice_enabled = self.voice_on.isChecked()
        s.voice_dir = self.voice_dir.text().strip()
        s.voice_name = self.voice_name.text().strip()
        s.voice_volume = self.voice_volume.value() / 100
        s.voice_rate = self.voice_rate.value() / 10
        s.reminder_minutes = self.reminder.value()
        self.accept()
