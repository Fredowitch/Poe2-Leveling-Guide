"""Mitlesen der PoE2-Logdatei ``Client.txt``.

Das Tool liest ausschließlich diese Textdatei, die das Spiel selbst schreibt.
Es greift weder auf den Arbeitsspeicher noch auf andere Spieldateien zu und
schickt keine Eingaben an das Spiel.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterator

# --- Ereignisse -------------------------------------------------------------


@dataclass(frozen=True)
class ZoneEntered:
    """Der Spieler hat eine Zone betreten."""

    name: str
    area_id: str | None = None
    area_level: int | None = None
    historic: bool = False


@dataclass(frozen=True)
class LevelUp:
    """Ein Charakter hat ein Level erreicht."""

    character: str
    char_class: str
    level: int
    historic: bool = False


@dataclass(frozen=True)
class Died:
    """Ein Charakter ist gestorben."""

    character: str
    historic: bool = False


@dataclass(frozen=True)
class LogLine:
    """Sonstige Logzeile (z. B. NPC-Dialog) – für ``done_when`` in der Route."""

    text: str
    historic: bool = False


Event = ZoneEntered | LevelUp | Died | LogLine

# --- Parser -----------------------------------------------------------------

# 2025/01/02 18:00:00 123 abc [DEBUG Client 1] Generating level 2 area "G1_2" with seed 5
_RE_GENERATING = re.compile(r'Generating level (\d+) area "([^"]+)"')
# ... [INFO Client 1] [SCENE] Set Source [Clearfell]
_RE_SCENE = re.compile(r"\[SCENE\] Set Source \[(.+?)\]\s*$")
# ... [INFO Client 1] : Fredo (Mercenary) is now level 3
# Der Text zwischen Klasse und Zahl ist sprachabhängig, daher bewusst offen.
_RE_LEVEL = re.compile(r"\] : (\S+) \(([^()]+)\) [^\d:]{3,40}? (\d{1,3})\s*$")

# ... [INFO Client 1] : Fredo has been slain.
_RE_DIED = re.compile(r"\] : (\S+) (?:has been slain|wurde getötet|wurde erschlagen|ist gestorben)")

_IGNORED_SCENES = {"(null)", "(unknown)", ""}


@dataclass
class LogParser:
    """Wandelt einzelne Logzeilen in Ereignisse um.

    ``Generating level …``-Zeilen kommen kurz vor ``[SCENE] Set Source``.
    Der Parser merkt sich deshalb die zuletzt erzeugte Area und hängt deren
    interne ID und Level an das folgende Zonen-Ereignis.
    """

    _pending_area: tuple[int, str] | None = field(default=None, repr=False)

    def feed(self, line: str, historic: bool = False) -> Event | None:
        line = line.rstrip("\r\n")

        m = _RE_GENERATING.search(line)
        if m:
            self._pending_area = (int(m.group(1)), m.group(2))
            return None

        m = _RE_SCENE.search(line)
        if m:
            name = m.group(1).strip()
            if name in _IGNORED_SCENES:
                return None
            level, area_id = self._pending_area or (None, None)
            self._pending_area = None
            return ZoneEntered(name=name, area_id=area_id, area_level=level, historic=historic)

        m = _RE_LEVEL.search(line)
        if m:
            level = int(m.group(3))
            if 1 <= level <= 100:
                return LevelUp(
                    character=m.group(1),
                    char_class=m.group(2),
                    level=level,
                    historic=historic,
                )
        m = _RE_DIED.search(line)
        if m:
            return Died(m.group(1), historic=historic)
        if "[INFO Client" in line:
            return LogLine(line, historic=historic)
        return None


# --- Datei mitlesen ---------------------------------------------------------

DEFAULT_LOG_CANDIDATES = [
    r"C:\Program Files (x86)\Steam\steamapps\common\Path of Exile 2\logs\Client.txt",
    r"C:\Program Files\Steam\steamapps\common\Path of Exile 2\logs\Client.txt",
    r"D:\SteamLibrary\steamapps\common\Path of Exile 2\logs\Client.txt",
    r"E:\SteamLibrary\steamapps\common\Path of Exile 2\logs\Client.txt",
    r"C:\Program Files (x86)\Grinding Gear Games\Path of Exile 2\logs\Client.txt",
    r"C:\Program Files\Grinding Gear Games\Path of Exile 2\logs\Client.txt",
]


def find_client_log() -> Path | None:
    """Sucht die Logdatei an den üblichen Installationsorten."""
    for candidate in DEFAULT_LOG_CANDIDATES:
        p = Path(candidate)
        if p.is_file():
            return p
    return None


class LogTailer:
    """Liest neue Zeilen aus ``Client.txt``, ähnlich wie ``tail -f``.

    ``poll()`` wird regelmäßig (z. B. per Timer) aufgerufen und liefert die
    seit dem letzten Aufruf neu geschriebenen Ereignisse. Beim ersten Aufruf
    werden die letzten ``history_bytes`` gelesen, um Level und aktuelle Zone
    nach einem Neustart des Tools wiederherzustellen. Diese Ereignisse sind
    mit ``historic=True`` markiert.
    """

    def __init__(self, path: str | os.PathLike, history_bytes: int = 512 * 1024):
        self.path = Path(path)
        self.history_bytes = history_bytes
        self.parser = LogParser()
        self._pos: int | None = None
        self._buffer = b""

    def poll(self) -> list[Event]:
        try:
            size = self.path.stat().st_size
        except OSError:
            return []

        historic = False
        if self._pos is None:
            self._pos = max(0, size - self.history_bytes)
            historic = True
            skip_partial_first_line = self._pos > 0
        else:
            skip_partial_first_line = False
            if size < self._pos:  # Datei wurde geleert oder ersetzt
                self._pos = 0
                self._buffer = b""

        if size == self._pos:
            return []

        with open(self.path, "rb") as fh:
            fh.seek(self._pos)
            chunk = fh.read(size - self._pos)
        self._pos += len(chunk)

        data = self._buffer + chunk
        lines = data.split(b"\n")
        self._buffer = lines.pop()  # unvollständige letzte Zeile aufheben
        if skip_partial_first_line and lines:
            lines = lines[1:]

        return list(self._parse(lines, historic))

    def _parse(self, lines: list[bytes], historic: bool) -> Iterator[Event]:
        for raw in lines:
            event = self.parser.feed(raw.decode("utf-8", errors="replace"), historic=historic)
            if event is not None:
                yield event
