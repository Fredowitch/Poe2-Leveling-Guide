"""Passivbaum-Fenster: zeigt den Build und markiert den nächsten Punkt."""

from __future__ import annotations

import math
from html import escape

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QFont, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from ..planner import PlanEntry
from ..tree import PassiveTree

C_BG = QColor(12, 11, 10, 240)
C_EDGE = QColor(70, 66, 60)
C_EDGE_BUILD = QColor(70, 120, 190)
C_EDGE_DONE = QColor(200, 160, 70)
C_NODE = QColor(95, 90, 82)
C_PLANNED = QColor(90, 150, 230)
C_DONE = QColor(230, 185, 80)
C_NEXT = QColor(255, 45, 45)
C_START = QColor(240, 240, 240)


class TreeCanvas(QWidget):
    """Zeichnet den Baum. Mausrad = Zoom, Ziehen = Verschieben."""

    def __init__(self):
        super().__init__()
        self.tree: PassiveTree | None = None
        self.planned: set[int] = set()
        self.done: set[int] = set()
        self.next_nodes: list[int] = []  # [0] = nächster Punkt, danach Vorschau
        self.refunds: set[int] = set()
        self.start: int | None = None
        self.zoom = 0.12
        self.center = QPointF(0, 0)
        self._drag: QPointF | None = None
        self.setMinimumSize(300, 220)
        self.setMouseTracking(True)

    def focus_next(self) -> None:
        target = None
        if self.tree and self.next_nodes:
            target = self.tree.nodes.get(self.next_nodes[0])
        elif self.tree and self.start is not None:
            target = self.tree.nodes.get(self.start)
        if target:
            self.center = QPointF(target.x, target.y)
        self.update()

    # Koordinaten Baum <-> Bildschirm
    def to_screen(self, x: float, y: float) -> QPointF:
        return QPointF(
            (x - self.center.x()) * self.zoom + self.width() / 2,
            (y - self.center.y()) * self.zoom + self.height() / 2,
        )

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor(8, 8, 8, 200))
        if not self.tree:
            p.setPen(QColor(200, 200, 200))
            p.drawText(self.rect(), Qt.AlignCenter, "Kein Build geladen.\nIn den Einstellungen (⚙) einen PoB-Code einfügen.")
            return

        t = self.tree
        view = QRectF(self.rect()).adjusted(-40, -40, 40, 40)
        nodes = t.nodes
        pos = {}
        for nid, n in nodes.items():
            sp = self.to_screen(n.x, n.y)
            if view.contains(sp):
                pos[nid] = sp

        # Kanten
        for a, sp_a in pos.items():
            for b in t.adjacency[a]:
                if b < a and b in pos:
                    continue
                sp_b = pos.get(b) or self.to_screen(nodes[b].x, nodes[b].y)
                in_build = (a in self.planned or a == self.start) and (b in self.planned or b == self.start)
                both_done = (a in self.done or a == self.start) and (b in self.done or b == self.start)
                if both_done:
                    p.setPen(QPen(C_EDGE_DONE, 3))
                elif in_build:
                    p.setPen(QPen(C_EDGE_BUILD, 2))
                else:
                    p.setPen(QPen(C_EDGE, 1))
                p.drawLine(sp_a, sp_b)

        # Knoten
        base = max(2.0, 18 * self.zoom)
        for nid, sp in pos.items():
            n = nodes[nid]
            r = base * (1.9 if n.is_keystone else 1.5 if (n.is_notable or n.is_jewel) else 1.0)
            if nid == self.start:
                color = C_START
            elif nid in self.done:
                color = C_DONE
            elif nid in self.planned:
                color = C_PLANNED
            else:
                color = C_NODE
            p.setPen(Qt.NoPen)
            p.setBrush(QBrush(color))
            p.drawEllipse(sp, r, r)
            if nid in self.refunds:
                p.setPen(QPen(QColor(255, 140, 0), 2))
                p.drawLine(sp + QPointF(-r, -r), sp + QPointF(r, r))
                p.drawLine(sp + QPointF(-r, r), sp + QPointF(r, -r))

        # Vorschau-Nummern für die nächsten Punkte
        font = QFont("Segoe UI", 9, QFont.Bold)
        p.setFont(font)
        for i, nid in enumerate(self.next_nodes[1:], start=2):
            if nid in nodes:
                sp = self.to_screen(nodes[nid].x, nodes[nid].y)
                p.setPen(QPen(QColor(255, 120, 120), 2))
                p.setBrush(Qt.NoBrush)
                p.drawEllipse(sp, base * 2, base * 2)
                p.setPen(QColor(255, 200, 200))
                p.drawText(sp + QPointF(base * 2 + 2, -base * 2), str(i))

        # Nächster Punkt: roter Kreis + Pfeil
        if self.next_nodes and self.next_nodes[0] in nodes:
            n = nodes[self.next_nodes[0]]
            sp = self.to_screen(n.x, n.y)
            ring = max(14.0, base * 3.2)
            p.setPen(QPen(C_NEXT, 4))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(sp, ring, ring)
            self._draw_arrow(p, sp, ring)

    def _draw_arrow(self, p: QPainter, target: QPointF, ring: float) -> None:
        # Pfeil kommt von oben links, außer der Knoten liegt am Rand
        dx, dy = (-1, -1)
        if target.x() < 120:
            dx = 1
        if target.y() < 120:
            dy = 1
        length = 80
        ang = math.atan2(dy, dx)
        tip = target + QPointF(math.cos(ang) * (ring + 4), math.sin(ang) * (ring + 4))
        tail = target + QPointF(math.cos(ang) * (ring + length), math.sin(ang) * (ring + length))
        p.setPen(QPen(C_NEXT, 6, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(tail, tip)
        head = 18
        left = tip + QPointF(math.cos(ang + 0.5) * head, math.sin(ang + 0.5) * head)
        right = tip + QPointF(math.cos(ang - 0.5) * head, math.sin(ang - 0.5) * head)
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(C_NEXT))
        p.drawPolygon(QPolygonF([tip, left, right]))

    # Bedienung
    def wheelEvent(self, e) -> None:  # noqa: N802
        factor = 1.25 if e.angleDelta().y() > 0 else 0.8
        self.zoom = max(0.02, min(1.5, self.zoom * factor))
        self.update()

    def mousePressEvent(self, e) -> None:  # noqa: N802
        if e.button() == Qt.LeftButton:
            self._drag = e.position()

    def mouseMoveEvent(self, e) -> None:  # noqa: N802
        if self._drag is not None and e.buttons() & Qt.LeftButton:
            d = e.position() - self._drag
            self._drag = e.position()
            self.center -= QPointF(d.x() / self.zoom, d.y() / self.zoom)
            self.update()
        elif self.tree:
            self.setToolTip(self._tooltip_at(e.position()))

    def mouseReleaseEvent(self, e) -> None:  # noqa: N802
        self._drag = None

    def _tooltip_at(self, pt: QPointF) -> str:
        best, best_d = None, 14.0
        for nid in self.planned | {self.start} - {None}:
            n = self.tree.nodes.get(nid)
            if not n:
                continue
            sp = self.to_screen(n.x, n.y)
            d = math.hypot(sp.x() - pt.x(), sp.y() - pt.y())
            if d < best_d:
                best, best_d = n, d
        if not best:
            return ""
        return f"<b>{escape(best.name)}</b><br>" + "<br>".join(escape(s) for s in best.stats)


class TreeWindow(QWidget):
    """Fenster mit Infozeile, Baum und Knöpfen zum Korrigieren."""

    offset_changed = Signal(int)  # +1 / -1
    closed = Signal()
    geometry_changed = Signal(int, int, int, int)

    def __init__(self):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.canvas = TreeCanvas()
        self.info = QLabel()
        self.info.setWordWrap(True)
        self.info.setTextFormat(Qt.RichText)

        minus = QPushButton("− Punkt")
        plus = QPushButton("+ Punkt gesetzt")
        center = QPushButton("Zentrieren")
        close = QPushButton("✕")
        minus.clicked.connect(lambda: self.offset_changed.emit(-1))
        plus.clicked.connect(lambda: self.offset_changed.emit(+1))
        center.clicked.connect(self.canvas.focus_next)
        close.clicked.connect(self.hide)
        for b in (minus, plus, center, close):
            b.setFocusPolicy(Qt.NoFocus)
            b.setCursor(Qt.PointingHandCursor)

        top = QHBoxLayout()
        top.addWidget(self.info, 1)
        top.addWidget(close, 0, Qt.AlignTop)
        bottom = QHBoxLayout()
        bottom.addWidget(minus)
        bottom.addWidget(plus)
        bottom.addStretch(1)
        bottom.addWidget(center)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.addLayout(top)
        layout.addWidget(self.canvas, 1)
        layout.addLayout(bottom)
        self.setStyleSheet(
            """
            QLabel { color: #e8dcc0; font-family: 'Segoe UI', sans-serif; font-size: 10pt; }
            QPushButton { background: #2b251d; color: #e8dcc0; border: 1px solid #6b5636;
                          border-radius: 4px; padding: 3px 10px; }
            QPushButton:hover { background: #3d3326; }
            """
        )
        self._drag = None

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        path = QPainterPath()
        path.addRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), 8, 8)
        p.fillPath(path, C_BG)
        p.setPen(QColor(150, 120, 70))
        p.drawPath(path)

    def hideEvent(self, e) -> None:  # noqa: N802
        self.closed.emit()
        super().hideEvent(e)

    # Fenster am Rand (außerhalb des Baums) verschieben
    def mousePressEvent(self, e) -> None:  # noqa: N802
        if e.button() == Qt.LeftButton:
            self._drag = e.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, e) -> None:  # noqa: N802
        if self._drag is not None and e.buttons() & Qt.LeftButton:
            self.move(e.globalPosition().toPoint() - self._drag)

    def mouseReleaseEvent(self, e) -> None:  # noqa: N802
        if self._drag is not None:
            self._drag = None
            g = self.geometry()
            self.geometry_changed.emit(g.x(), g.y(), g.width(), g.height())

    # -- Daten -------------------------------------------------------------------

    def update_plan(
        self,
        tree: PassiveTree | None,
        plan: list[PlanEntry],
        start: int | None,
        position: int,
        points_available: int,
        attribute_choice: dict[int, str],
        notes: dict[int, str],
        weapon_sets: dict[int, int],
        asc_order: list[int],
        level_source: str,
    ) -> None:
        c = self.canvas
        c.tree = tree
        c.start = start
        if not tree:
            self.info.setText("Kein Build geladen.")
            c.update()
            return

        allocated: set[int] = set()
        for e in plan[:position]:
            if e.refund:
                allocated.discard(e.node)
            else:
                allocated.add(e.node)
        final: set[int] = set()
        for e in plan:
            if e.refund:
                final.discard(e.node)
            else:
                final.add(e.node)
        c.done = allocated
        c.planned = final | allocated

        upcoming = [e for e in plan[position:] if not e.refund][:4]
        refunds = []
        for e in plan[position:]:
            if not e.refund:
                break
            refunds.append(e.node)
        c.refunds = set(refunds)
        c.next_nodes = [e.node for e in upcoming]

        parts = []
        if refunds:
            names = ", ".join(escape(tree.nodes[n].name) for n in refunds if n in tree.nodes)
            parts.append(f"<span style='color:#ffa040'><b>Respec:</b> zurücknehmen: {names}</span>")
        if upcoming:
            n = tree.nodes[upcoming[0].node]
            label = escape(n.name)
            if upcoming[0].node in attribute_choice:
                label += f" → <b>{attribute_choice[upcoming[0].node]}</b> wählen"
            if upcoming[0].node in weapon_sets:
                label += f" <span style='color:#9fd18b'>(Waffenset {weapon_sets[upcoming[0].node]})</span>"
            stats = escape("; ".join(n.stats)) if n.stats else ""
            parts.append(
                f"<span style='color:#ff6b6b; font-size:12pt'><b>Nächster Punkt:</b> {label}</span>"
                f"<br><span style='color:#b0a890'>{stats}</span>"
            )
            if upcoming[0].node in notes:
                parts.append(f"<span style='color:#c8a96a'>Notiz: {escape(notes[upcoming[0].node])}</span>")
            if len(upcoming) > 1:
                rest = ", ".join(f"{i}. {escape(tree.nodes[e.node].name)}" for i, e in enumerate(upcoming[1:], 2))
                parts.append(f"<span style='color:#8a8476'>Danach: {rest}</span>")
        else:
            parts.append("<b>Alle Punkte des Builds sind verteilt.</b>")
        parts.append(
            f"<span style='color:#8a8476'>{points_available} Punkte angenommen ({escape(level_source)}). "
            f"Stimmt nicht? Mit −/+ korrigieren.</span>"
        )
        if asc_order:
            asc_names = ", ".join(escape(tree.nodes[n].name) for n in asc_order if n in tree.nodes)
            parts.append(f"<span style='color:#b48ce6'>Aszendenz-Reihenfolge: {asc_names}</span>")
        self.info.setText("<br>".join(parts))
        c.focus_next()
