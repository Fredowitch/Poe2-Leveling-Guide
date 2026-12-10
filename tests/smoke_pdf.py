"""Smoke-Test für das PDF-Rendering (läuft in CI unter Windows, braucht PySide6)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PySide6.QtWidgets import QApplication  # noqa: E402

app = QApplication([])
from poe2guide.maps import MapPart, MapTile  # noqa: E402
from poe2guide.ui.map_view import MapWindow, PdfMapRenderer  # noqa: E402

pdf = Path(__file__).parent / "fixtures" / "sample_maps.pdf"
r = PdfMapRenderer()
assert r.open(str(pdf)), r.error
title, pages = r.info()
print("PDF:", title, pages)
assert pages == 2
tile = MapTile("Test", (MapPart(0, 50, 400, 300, 537), MapPart(1, 50, 53, 300, 120)))
img = r.render(tile)
assert img is not None
s = PdfMapRenderer.SCALE
print("Bild:", img.width(), img.height())
assert img.width() == int(250 * s)
top = img.pixelColor(10, 10)
bottom = img.pixelColor(10, img.height() - 10)
print("Farben:", top.name(), bottom.name())
assert top.red() > top.blue() and bottom.blue() > bottom.red(), "Teile falsch zusammengesetzt"
w = MapWindow(r)
w.show_tiles("Test", [tile])
print("ok")
sys.exit(0)
