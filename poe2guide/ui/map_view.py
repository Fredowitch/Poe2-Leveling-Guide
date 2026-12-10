"""Kartenfenster: zeigt den Ausschnitt aus dem Speed-Guide-PDF zur aktuellen Zone."""

from __future__ import annotations

import logging
from collections import OrderedDict

from PySide6.QtCore import QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath, QPixmap
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QSizeGrip, QVBoxLayout, QWidget

from ..maps import MapTile

log = logging.getLogger("poe2guide.maps")

try:
    from PySide6.QtPdf import QPdfDocument
except Exception:  # pragma: no cover
    QPdfDocument = None


class PdfMapRenderer:
    """Lädt die PDF einmal und rendert Ausschnitte. Seiten werden zwischengespeichert."""

    SCALE = 3.5  # Pixel pro PDF-Punkt (die Bilder im Guide sind sehr hoch aufgelöst)

    def __init__(self):
        self.doc = None
        self.path: str | None = None
        self.error: str | None = None
        self._cache: OrderedDict[int, QImage] = OrderedDict()

    @property
    def available(self) -> bool:
        return QPdfDocument is not None

    def open(self, path: str) -> bool:
        if path == self.path and self.doc is not None:
            return self.error is None
        self.close()
        self.path = path
        if QPdfDocument is None:
            self.error = "PDF-Anzeige ist in dieser Version nicht verfügbar (QtPdf fehlt)."
            return False
        self.doc = QPdfDocument()
        status = self.doc.load(path)
        if status != QPdfDocument.Error.None_:
            self.error = f"PDF konnte nicht geladen werden ({status.name})."
            return False
        self.error = None
        return True

    def close(self) -> None:
        self._cache.clear()
        if self.doc is not None:
            self.doc.close()
        self.doc = None
        self.path = None

    def info(self) -> tuple[str, int]:
        if self.doc is None:
            return "", 0
        title = self.doc.metaData(QPdfDocument.MetaDataField.Title) or ""
        return str(title), self.doc.pageCount()

    def _page(self, index: int) -> QImage:
        if index in self._cache:
            self._cache.move_to_end(index)
            return self._cache[index]
        size = self.doc.pagePointSize(index)
        img = self.doc.render(index, QSize(int(size.width() * self.SCALE), int(size.height() * self.SCALE)))
        self._cache[index] = img
        while len(self._cache) > 3:
            self._cache.popitem(last=False)
        return img

    def render(self, tile: MapTile) -> QImage | None:
        if self.doc is None or self.error:
            return None
        s = self.SCALE
        crops = []
        for p in tile.parts:
            if not 0 <= p.page < self.doc.pageCount():
                return None
            page = self._page(p.page)
            crops.append(page.copy(int(p.x0 * s), int(p.y0 * s), int(p.width * s), int(p.height * s)))
        width = max(c.width() for c in crops)
        height = sum(c.height() for c in crops)
        out = QImage(width, height, QImage.Format_ARGB32)
        out.fill(QColor(20, 20, 20))
        painter = QPainter(out)
        y = 0
        for c in crops:
            painter.drawImage(0, y, c)
            y += c.height()
        painter.end()
        return out


class MapWindow(QWidget):
    """Rahmenloses Fenster über dem Spiel. ◀ ▶ blättern bei mehreren Karten."""

    geometry_changed = Signal(int, int, int, int)

    def __init__(self, renderer: PdfMapRenderer):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.renderer = renderer
        self.tiles: list[MapTile] = []
        self.index = 0
        self._image: QImage | None = None
        self._drag = None

        self.title = QLabel()
        self.prev_btn = QPushButton("◀")
        self.next_btn = QPushButton("▶")
        close = QPushButton("✕")
        self.prev_btn.clicked.connect(lambda: self.flip(-1))
        self.next_btn.clicked.connect(lambda: self.flip(+1))
        close.clicked.connect(self.hide)
        for b in (self.prev_btn, self.next_btn, close):
            b.setFocusPolicy(Qt.NoFocus)
            b.setCursor(Qt.PointingHandCursor)

        self.picture = QLabel()
        self.picture.setAlignment(Qt.AlignCenter)
        self.picture.setMinimumSize(200, 120)
        self.picture.setWordWrap(True)

        top = QHBoxLayout()
        top.addWidget(self.title, 1)
        top.addWidget(self.prev_btn)
        top.addWidget(self.next_btn)
        top.addWidget(close)
        bottom = QHBoxLayout()
        bottom.addWidget(QLabel("<small>Quelle: Community-Dokument 'All things POE2' (deine lokale PDF)</small>"), 1)
        bottom.addWidget(QSizeGrip(self), 0, Qt.AlignBottom | Qt.AlignRight)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 6)
        layout.addLayout(top)
        layout.addWidget(self.picture, 1)
        layout.addLayout(bottom)
        self.setStyleSheet(
            """
            QLabel { color: #e8dcc0; font-family: 'Segoe UI', sans-serif; font-size: 10pt; }
            QPushButton { background: #2b251d; color: #e8dcc0; border: 1px solid #6b5636;
                          border-radius: 4px; padding: 2px 8px; }
            QPushButton:hover { background: #3d3326; }
            """
        )

    def show_tiles(self, zone: str, tiles: list[MapTile], message: str | None = None) -> None:
        self.tiles = tiles
        self.index = 0
        self._zone = zone
        self._message = message
        self._update()

    def flip(self, delta: int) -> None:
        if self.tiles:
            self.index = (self.index + delta) % len(self.tiles)
            self._update()

    def _update(self) -> None:
        multi = len(self.tiles) > 1
        self.prev_btn.setVisible(multi)
        self.next_btn.setVisible(multi)
        if not self.tiles:
            self._image = None
            self.title.setText(f"<b>{self._zone}</b>")
            self.picture.setText(self._message or "Für diese Zone gibt es keine Karte im Speed-Guide.")
            return
        tile = self.tiles[self.index]
        count = f" ({self.index + 1}/{len(self.tiles)})" if multi else ""
        self.title.setText(f"<b>{tile.title}</b>{count}")
        self._image = self.renderer.render(tile)
        if self._image is None:
            self.picture.setText(self.renderer.error or "Karte konnte nicht gerendert werden.")
        else:
            self._rescale()
        if self._message and self._image is not None:
            self.title.setText(self.title.text() + f"<br><span style='color:#ffb347'>{self._message}</span>")

    def _rescale(self) -> None:
        if self._image is None:
            return
        pm = QPixmap.fromImage(self._image)
        self.picture.setPixmap(pm.scaled(self.picture.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation))

    def resizeEvent(self, e) -> None:  # noqa: N802
        super().resizeEvent(e)
        self._rescale()
        g = self.geometry()
        self.geometry_changed.emit(g.x(), g.y(), g.width(), g.height())

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        path = QPainterPath()
        path.addRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), 8, 8)
        p.fillPath(path, QColor(12, 11, 10, 240))
        p.setPen(QColor(150, 120, 70))
        p.drawPath(path)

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
