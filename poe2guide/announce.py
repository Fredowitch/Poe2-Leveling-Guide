"""Texte für die Sprachansagen (ohne Qt, damit testbar) und Export für eigene
Sprachdateien (z. B. mit ElevenLabs erzeugt)."""

from __future__ import annotations

import csv
import re
import sys
from pathlib import Path

from .route import Route, Step, normalize_zone

AUDIO_EXTENSIONS = (".mp3", ".wav", ".ogg", ".m4a")

# Allgemeine Ansagen: Schlüssel -> Text
GENERIC_LINES = {
    "_erinnerung": "Kurze Erinnerung.",
    "_unterlevelt": "Du bist unterlevelt. Nimm ein paar magische Packs mit, bevor du weiterläufst.",
    "_ueberlevelt": "Du bist überlevelt und bekommst weniger Erfahrung. Monster auslassen und zügig weiter.",
    "_kampagne_fertig": "Kampagne abgeschlossen. Ab ins Endgame!",
    "_kein_weg": "Für diese Zone gibt es keinen Weg-Hinweis.",
}

# Schreibweisen, die die Sprachausgabe sonst falsch oder holprig vorliest
_SPOKEN = [
    (r"Esc\s*→\s*", "Escape, dann "),
    (r"\s*→\s*", ", danach "),
    (r"\s*·\s*", " und "),
    ("☠", ""),
    (r"\bz\.\s?B\.", "zum Beispiel"),
    (r"\bu\.\s?a\.", "unter anderem"),
    (r"\bca\.", "circa"),
    (r"\bggf\.", "gegebenenfalls"),
    (r"\bLvl[- ]?(\d+)", r"Level \1"),
    (r"\bLvl\b", "Level"),
    (r"\bT(\d)\b", r"Tier \1"),
    (r"(\d+)\s?%", r"\1 Prozent"),
    (r"\b50/50\b", "fifty-fifty"),
    (r"\+(\d)", r"plus \1"),
    (r"['\"„“]", ""),
]


def speakable(text: str) -> str:
    """Macht Text für die Sprachausgabe flüssiger."""
    t = text
    for pattern, repl in _SPOKEN:
        t = re.sub(pattern, repl, t)
    t = re.sub(r"\s+", " ", t)
    return t.strip()


def way_line(step: Step, with_zone: bool = True) -> tuple[str, str] | None:
    """Der schnellste Weg durch die Zone (aus dem Speed-Guide)."""
    if not step.way:
        return None
    prefix = f"{step.zone}. " if with_zone else ""
    return (f"{step.key}_weg", speakable(f"{prefix}Schnellster Weg: {_sentence(step.way)}"))


def step_lines(
    step: Step, build_style: str = "alle", next_step: Step | None = None, next_is_town: bool = False
) -> list[tuple[str, str]]:
    """Ansage für einen Schritt als Liste (Schlüssel, Text).

    Reihenfolge: Zone mit schnellstem Weg, Aufgabe, Zusatzaufgaben, Weiterweg.
    Jedes Teil kann durch eine eigene Sprachdatei mit demselben Schlüssel
    ersetzt werden.
    """
    lines = []
    way = way_line(step)
    if way and not step.say:
        lines.append(way)
        lines.append((step.key, speakable(f"Aufgabe: {_sentence(step.text)}")))
    else:
        lines.append((step.key, speakable(step.say or f"{step.zone}. {step.text}")))
        if way:
            lines.append(way)
    todos = step.todos_for(build_style)
    if todos:
        # Hängt der Text vom Build-Typ ab, bekommt jede Variante eine eigene Datei.
        styled = any(t.style != "alle" for t in step.todo)
        key = f"{step.key}_aufgaben_{build_style}" if styled else f"{step.key}_aufgaben"
        lines.append((key, speakable("Außerdem: " + " ".join(_sentence(t.text) for t in todos))))
    # Was das Tool nicht erkennen kann (Gem abholen, NPC ansprechen), wird
    # gleich mit dem Weiterweg angesagt: "… danach weiter nach Clearfell."
    if next_step is not None and next_step.zone != step.zone and not _mentions(step, next_step.zone):
        text = f"Danach in die Stadt, {next_step.zone}." if next_is_town else f"Danach weiter nach {next_step.zone}."
        lines.append((f"{step.key}_danach", speakable(text)))
    return lines


def _mentions(step: Step, zone: str) -> bool:
    z = normalize_zone(zone)
    return z in normalize_zone(step.say or step.text)


def reminder_lines(step: Step) -> list[tuple[str, str]]:
    main = step.say or f"{step.zone}. {step.text}"
    lines = [("_erinnerung", GENERIC_LINES["_erinnerung"]), (step.key + "_kurz", speakable(main))]
    way = way_line(step, with_zone=False)
    if way:
        lines.append(way)
    return lines


def way_only_lines(step: Step | None) -> list[tuple[str, str]]:
    """Für die Taste 'Weg ansagen'."""
    way = way_line(step) if step else None
    return [way] if way else [("_kein_weg", GENERIC_LINES["_kein_weg"])]


def _sentence(text: str) -> str:
    text = text.strip()
    return text if text.endswith((".", "!", "?")) else text + "."


def all_lines(route: Route) -> list[tuple[str, str]]:
    """Alle Sprachzeilen der Route (für den Export)."""
    out = list(GENERIC_LINES.items())
    for i, step in enumerate(route.steps):
        nxt = route.steps[i + 1] if i + 1 < len(route.steps) else None
        for style in ("alle", "martial", "caster"):
            out.extend(step_lines(step, style, nxt, bool(nxt and route.is_town(nxt.zone))))
        out.extend(reminder_lines(step))
    # Doppelte Schlüssel entfernen, Reihenfolge behalten
    seen: set[str] = set()
    unique = []
    for key, text in out:
        if key not in seen:
            seen.add(key)
            unique.append((key, text))
    return unique


def export_csv(route: Route, path: str | Path) -> int:
    """Schreibt ``Dateiname;Text`` – jede Zeile als eigene Sprachdatei erzeugen
    und als ``<Dateiname>.mp3`` in den Sprachordner legen."""
    lines = all_lines(route)
    with open(path, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh, delimiter=";")
        w.writerow(["datei", "text"])
        for key, text in lines:
            w.writerow([key, text])
    return len(lines)


def find_audio(voice_dir: str | Path | None, key: str) -> Path | None:
    if not voice_dir:
        return None
    base = Path(voice_dir)
    for ext in AUDIO_EXTENSIONS:
        p = base / f"{key}{ext}"
        if p.is_file():
            return p
    return None


def main(argv: list[str] | None = None) -> int:
    from .config import resource_path

    argv = argv if argv is not None else sys.argv[1:]
    route_path = argv[0] if argv else str(resource_path("routes", "default.yaml"))
    out = argv[1] if len(argv) > 1 else "sprachzeilen.csv"
    n = export_csv(Route.load(route_path), out)
    print(f"{n} Sprachzeilen nach {out} geschrieben.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
