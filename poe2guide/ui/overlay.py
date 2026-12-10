"""Das kleine Guide-Fenster, das über dem Spiel liegt."""

from __future__ import annotations

from html import escape

from PySide6.QtCore import QPoint, Qt, Signal
from PySide6.QtGui import QColor, QMouseEvent, QPainter, QPainterPath
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from ..route import Progress, Step

BG = QColor(18, 16, 14, 235)
BORDER = QColor(150, 120, 70)


def overlay_flags(click_through: bool) -> Qt.WindowType:
    flags = Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
    if click_through:
        flags |= Qt.WindowTransparentForInput
    return flags


class GuideOverlay(QWidget):
    next_clicked = Signal()
    prev_clicked = Signal()
    settings_clicked = Signal()
    map_clicked = Signal()
    moved = Signal(int, int)

    def __init__(self, width: int, font_size: int, opacity: float, click_through: bool):
        super().__init__(None, overlay_flags(click_through))
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setWindowOpacity(opacity)
        self.setFixedWidth(width)
        self._drag_from: QPoint | None = None
        self._click_through = click_through
        self.font_size = font_size

        self.header = QLabel()
        self.body = QLabel()
        self.body.setWordWrap(True)
        self.body.setTextFormat(Qt.RichText)
        self.upcoming = QLabel()
        self.upcoming.setWordWrap(True)
        self.upcoming.setTextFormat(Qt.RichText)
        for lbl in (self.header, self.body, self.upcoming):
            lbl.setAttribute(Qt.WA_TransparentForMouseEvents)

        self.btn_prev = QPushButton("◀")
        self.btn_next = QPushButton("✓ erledigt")
        self.btn_settings = QPushButton("⚙")
        self.btn_map = QPushButton("🗺 Karte")
        self.btn_map.setToolTip("Karte aus dem Speed-Guide zur aktuellen Zone")
        self.btn_map.clicked.connect(self.map_clicked)
        for b in (self.btn_prev, self.btn_next, self.btn_settings, self.btn_map):
            b.setCursor(Qt.PointingHandCursor)
            b.setFocusPolicy(Qt.NoFocus)
        self.btn_prev.clicked.connect(self.prev_clicked)
        self.btn_next.clicked.connect(self.next_clicked)
        self.btn_settings.clicked.connect(self.settings_clicked)

        buttons = QHBoxLayout()
        buttons.addWidget(self.btn_prev)
        buttons.addWidget(self.btn_next, 1)
        buttons.addWidget(self.btn_map)
        buttons.addWidget(self.btn_settings)
        self.button_row = QWidget()
        self.button_row.setLayout(buttons)
        buttons.setContentsMargins(0, 0, 0, 0)
        self.button_row.setVisible(not click_through)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(6)
        layout.addWidget(self.header)
        layout.addWidget(self.body)
        layout.addWidget(self.upcoming)
        layout.addWidget(self.button_row)
        self._apply_style()

    def _apply_style(self) -> None:
        fs = self.font_size
        self.setStyleSheet(
            f"""
            QLabel {{ color: #e8dcc0; font-family: 'Segoe UI', sans-serif; font-size: {fs}pt; }}
            QPushButton {{ background: #2b251d; color: #e8dcc0; border: 1px solid #6b5636;
                           border-radius: 4px; padding: 3px 8px; font-size: {fs - 1}pt; }}
            QPushButton:hover {{ background: #3d3326; }}
            """
        )

    # -- Inhalt ----------------------------------------------------------------

    def show_progress(
        self,
        progress: Progress,
        char_level: int | None,
        character: str | None,
        hint_keys: str,
        warning: str | None = None,
        build_style: str = "alle",
    ) -> None:
        route = progress.route
        total = len(route.steps)
        step = progress.step
        fs = self.font_size

        lvl = f"Lvl {char_level}" if char_level else "Lvl ?"
        name = f"{escape(character)} · " if character else ""
        act = escape(step.act) if step else "Fertig"
        self.header.setText(
            f"<span style='color:#c8a96a; font-size:{fs - 1}pt'>{act} · Schritt "
            f"{min(progress.current + 1, total)}/{total} · {name}{lvl}</span>"
        )

        if step is None:
            self.body.setText("<b>Kampagne abgeschlossen.</b> Viel Spaß im Endgame!")
            self.upcoming.setText("")
            return

        parts = [f"<div style='font-size:{fs + 2}pt; color:#ffe7a8'><b>{escape(step.zone)}</b></div>"]
        if step.boss:
            parts.append(f"<div style='color:#ff7b6b'>☠ {escape(step.boss)}</div>")
        parts.append(f"<div>{escape(step.text)}</div>")
        if step.way:
            parts.append(f"<div style='color:#8fc7ff'>🧭 {escape(step.way)}</div>")
        todos = step.todos_for(build_style)
        if todos:
            items = "".join(f"<div>☐ {escape(t.text)}</div>" for t in todos)
            parts.append(f"<div style='color:#f0d080; font-size:{fs - 1}pt'>{items}</div>")
        extras = []
        if step.passives:
            extras.append(f"+{step.passives} Passivpunkte")
        if step.weapon_passives:
            extras.append(f"+{step.weapon_passives} Waffenset-Punkte")
        if step.optional:
            extras.append("optional")
        if step.level:
            extras.append(f"empf. Lvl {step.level}")
        if extras:
            parts.append(f"<div style='color:#9fd18b; font-size:{fs - 1}pt'>{' · '.join(extras)}</div>")
        if step.tip:
            parts.append(f"<div style='color:#a09a8c; font-size:{fs - 1}pt'><i>{escape(step.tip)}</i></div>")
        if warning:
            parts.append(f"<div style='color:#ffb347; font-size:{fs - 1}pt'>⚠ {escape(warning)}</div>")
        self.body.setText("".join(parts))

        nxt = progress.upcoming(2)
        if nxt:
            items = "<br>".join(f"› {escape(s.zone)}: {escape(_short(s.text))}" for s in nxt)
            self.upcoming.setText(
                f"<div style='color:#8a8476; font-size:{fs - 2}pt'>Danach:<br>{items}<br><br>{escape(hint_keys)}</div>"
            )
        else:
            self.upcoming.setText(f"<div style='color:#8a8476; font-size:{fs - 2}pt'>{escape(hint_keys)}</div>")
        self.adjustSize()

    # -- Zeichnen & Verschieben ---------------------------------------------------

    def paintEvent(self, event) -> None:  # noqa: N802 (Qt-Name)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        path = QPainterPath()
        path.addRoundedRect(self.rect().adjusted(1, 1, -1, -1), 8, 8)
        p.fillPath(path, BG)
        p.setPen(BORDER)
        p.drawPath(path)

    def mousePressEvent(self, e: QMouseEvent) -> None:  # noqa: N802
        if e.button() == Qt.LeftButton:
            self._drag_from = e.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, e: QMouseEvent) -> None:  # noqa: N802
        if self._drag_from is not None and e.buttons() & Qt.LeftButton:
            self.move(e.globalPosition().toPoint() - self._drag_from)

    def mouseReleaseEvent(self, e: QMouseEvent) -> None:  # noqa: N802
        if self._drag_from is not None:
            self._drag_from = None
            self.moved.emit(self.x(), self.y())


def _short(text: str, n: int = 70) -> str:
    return text if len(text) <= n else text[: n - 1] + "…"


def step_level_warning(step: Step | None, char_level: int | None) -> str | None:
    if step is None or step.level is None or char_level is None:
        return None
    diff = char_level - step.level
    if diff <= -3:
        return f"Du bist {-diff} Level unter der Empfehlung – etwas mehr Monster mitnehmen."
    if diff >= 5:
        return f"Du bist {diff} Level über der Empfehlung – Monster überspringen, weiterlaufen."
    return None
