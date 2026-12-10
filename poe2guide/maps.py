"""Zuordnung Zone → Kartenausschnitte im Speed-Guide-PDF (ohne Qt, testbar).

Im Repository liegen nur Koordinaten. Die Bilder werden zur Laufzeit aus der
PDF-Datei des Nutzers gerendert, damit fremde Inhalte nicht weiterverteilt
werden.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml

from .route import Step, normalize_zone


@dataclass(frozen=True)
class MapPart:
    page: int
    x0: float
    y0: float
    x1: float
    y1: float

    @property
    def width(self) -> float:
        return self.x1 - self.x0

    @property
    def height(self) -> float:
        return self.y1 - self.y0


@dataclass(frozen=True)
class MapTile:
    title: str
    parts: tuple[MapPart, ...]


@dataclass
class MapIndex:
    title: str
    pages: int
    zones: dict[str, list[MapTile]]

    @classmethod
    def load(cls, path: str | Path) -> "MapIndex":
        with open(path, encoding="utf-8") as fh:
            data = yaml.safe_load(fh)
        zones: dict[str, list[MapTile]] = {}
        for zone, tiles in (data.get("zones") or {}).items():
            zones[normalize_zone(zone)] = [
                MapTile(t["title"], tuple(MapPart(int(p[0]), *map(float, p[1:5])) for p in t["parts"]))
                for t in tiles
            ]
        doc = data.get("document") or {}
        return cls(title=str(doc.get("title", "")), pages=int(doc.get("pages", 0)), zones=zones)

    def tiles_for(self, step: Step | None) -> list[MapTile]:
        if step is None:
            return []
        for name in (step.zone, *step.aliases):
            tiles = self.zones.get(normalize_zone(name))
            if tiles:
                return tiles
        return []

    def check_document(self, title: str, pages: int) -> str | None:
        """Warnung, wenn die geladene PDF nicht zur Zuordnung passt."""
        if pages != self.pages or (self.title and self.title.lower() not in (title or "").lower()):
            return (
                f"Die PDF passt nicht zur Kartenzuordnung (erwartet: '{self.title}', {self.pages} Seiten; "
                f"geladen: '{title}', {pages} Seiten). Ausschnitte können verrutscht sein."
            )
        return None
