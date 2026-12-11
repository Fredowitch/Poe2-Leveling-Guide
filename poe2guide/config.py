"""Einstellungen und Speicherorte."""

from __future__ import annotations

import json
import os
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path

APP_NAME = "PoE2LevelingGuide"


def app_dir() -> Path:
    """Ordner für Einstellungen, Fortschritt und Cache."""
    if sys.platform == "win32":
        base = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    d = base / APP_NAME
    d.mkdir(parents=True, exist_ok=True)
    return d


def resource_path(*parts: str) -> Path:
    """Pfad zu mitgelieferten Dateien – auch innerhalb der gepackten .exe."""
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
    return base.joinpath(*parts)


@dataclass
class Hotkeys:
    next_step: str = "f7"
    prev_step: str = "f6"
    toggle_overlay: str = "f8"
    passive_tree: str = "p"        # gleiche Taste wie im Spiel
    close_tree: str = "esc"
    repeat_voice: str = "f9"
    show_map: str = "f10"
    say_way: str = "f11"


@dataclass
class Settings:
    client_log: str | None = None
    route_file: str | None = None
    language_note: str = ""

    overlay_x: int = 40
    overlay_y: int = 120
    overlay_width: int = 380
    overlay_opacity: float = 0.88
    font_size: int = 11
    click_through: bool = False
    only_when_game_active: bool = True

    tree_x: int = 200
    tree_y: int = 120
    tree_width: int = 720
    tree_height: int = 560

    # Karten aus dem Speed-Guide-PDF
    speed_guide_pdf: str = ""
    map_x: int = 980
    map_y: int = 120
    map_width: int = 620
    map_height: int = 420

    hotkeys: Hotkeys = field(default_factory=Hotkeys)

    # Fortschritt: False = nur per Taste (F7/F6), True = automatisch beim Zonenwechsel
    auto_advance: bool = False

    # Build-Typ für Zusatzaufgaben: "alle", "martial" (Waffen) oder "caster"
    build_style: str = "alle"

    # Sprachausgabe
    voice_enabled: bool = True
    voice_dir: str = ""            # Ordner mit eigenen Sprachdateien (z. B. ElevenLabs)
    voice_name: str = ""           # Teil des Stimmennamens, leer = erste deutsche Stimme
    voice_volume: float = 0.9
    voice_rate: float = 0.0        # -1 langsam … 1 schnell
    reminder_minutes: int = 4      # 0 = keine Erinnerungen

    build_code: str = ""
    use_all_specs: bool = True

    # Updates
    auto_update: bool = True       # beim Start nach neuer Version suchen
    github_token: str = ""         # nur nötig, solange das Repository privat ist
    skipped_version: str = ""      # "Diese Version überspringen"

    last_character: str | None = None
    progress: dict = field(default_factory=dict)        # Charakter -> {"current", "done"}
    passive_offset: dict = field(default_factory=dict)  # Charakter -> int (manuelle Korrektur)

    @property
    def path(self) -> Path:
        return app_dir() / "settings.json"

    @classmethod
    def load(cls) -> "Settings":
        p = app_dir() / "settings.json"
        s = cls()
        if p.is_file():
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                return s
            hk = data.pop("hotkeys", {}) or {}
            for k, v in data.items():
                if hasattr(s, k):
                    setattr(s, k, v)
            for k, v in hk.items():
                if hasattr(s.hotkeys, k):
                    setattr(s.hotkeys, k, v)
        return s

    def save(self) -> None:
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(asdict(self), indent=2, ensure_ascii=False), encoding="utf-8")
        tmp.replace(self.path)
