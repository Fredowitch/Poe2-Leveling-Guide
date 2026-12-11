"""Leveling-Route laden und Fortschritt verfolgen."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml


def normalize_zone(name: str) -> str:
    """Vergleichsform eines Zonennamens: klein, ohne führendes "The"."""
    n = name.strip().lower()
    n = re.sub(r"^(the|der|die|das)\s+", "", n)
    n = re.sub(r"[^\w]+", " ", n)
    return n.strip()


BUILD_STYLES = ("alle", "martial", "caster")


def slug(text: str) -> str:
    s = normalize_zone(text)
    for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")):
        s = s.replace(a, b)
    return re.sub(r"[^a-z0-9]+", "_", s).strip("_")


@dataclass(frozen=True)
class Todo:
    """Eine Zusatzaufgabe im Schritt (Crafting, Händler, Gem …).

    ``style``: "alle", "martial" (Waffen-/Angriffsbuilds) oder "caster"
    (Zauber/Minions). So sieht ein Caster keine Armbrust-Crafting-Schritte.
    """

    text: str
    style: str = "alle"

    def applies_to(self, build_style: str) -> bool:
        return self.style == "alle" or build_style == "alle" or self.style == build_style


@dataclass(frozen=True)
class Step:
    index: int
    act: str
    zone: str
    text: str
    boss: str | None = None
    level: int | None = None
    passives: int = 0
    weapon_passives: int = 0
    optional: bool = False
    tip: str | None = None
    aliases: tuple[str, ...] = ()
    way: str | None = None          # Wegbeschreibung in der Zone
    todo: tuple[Todo, ...] = ()     # Zusatzaufgaben
    say: str | None = None          # eigener Ansagetext (sonst automatisch)
    key: str = ""                   # stabiler Schlüssel, z. B. für Sprachdateien
    done_when: tuple[str, ...] = () # Regex auf Logzeilen: passt eine, gilt der Schritt als erledigt

    def todos_for(self, build_style: str) -> list[Todo]:
        return [t for t in self.todo if t.applies_to(build_style)]

    def matches_zone(self, zone_name: str, area_id: str | None = None) -> bool:
        target = normalize_zone(zone_name)
        names = (self.zone, *self.aliases)
        if any(normalize_zone(n) == target for n in names):
            return True
        return area_id is not None and area_id in self.aliases


@dataclass
class Route:
    name: str
    steps: list[Step]
    towns: set[str] = field(default_factory=set)
    version: str = ""
    general_tips: list[str] = field(default_factory=list)

    def is_town(self, zone_name: str) -> bool:
        return normalize_zone(zone_name) in self.towns

    @property
    def total_passives(self) -> int:
        return sum(s.passives for s in self.steps)

    @classmethod
    def load(cls, path: str | Path) -> "Route":
        with open(path, encoding="utf-8") as fh:
            data = yaml.safe_load(fh)
        return cls.from_dict(data)

    @classmethod
    def from_dict(cls, data: dict) -> "Route":
        steps: list[Step] = []
        for act in data.get("acts", []):
            act_name = act["name"]
            for n, raw in enumerate(act.get("steps", []), start=1):
                aliases = raw.get("aliases") or []
                if isinstance(aliases, str):
                    aliases = [aliases]
                todos = []
                for t in raw.get("todo") or []:
                    if isinstance(t, str):
                        todos.append(Todo(t))
                    else:
                        style = t.get("for", "alle")
                        if style not in BUILD_STYLES:
                            raise ValueError(f"Unbekannter Build-Typ {style!r} in {raw['zone']}")
                        todos.append(Todo(t["text"], style))
                steps.append(
                    Step(
                        index=len(steps),
                        act=act_name,
                        zone=raw["zone"],
                        text=raw["text"],
                        boss=raw.get("boss"),
                        level=raw.get("level"),
                        passives=int(raw.get("passives", 0)),
                        weapon_passives=int(raw.get("weapon_passives", 0)),
                        optional=bool(raw.get("optional", False)),
                        tip=raw.get("tip"),
                        aliases=tuple(aliases),
                        way=raw.get("way"),
                        todo=tuple(todos),
                        say=raw.get("say"),
                        done_when=tuple(
                            [raw["done_when"]] if isinstance(raw.get("done_when"), str) else raw.get("done_when") or []
                        ),
                        key=raw.get("key") or f"{slug(act_name)}_{n:02d}_{slug(raw['zone'])}",
                    )
                )
        towns = {normalize_zone(t) for t in data.get("towns", [])}
        return cls(
            name=data.get("name", "Route"),
            steps=steps,
            towns=towns,
            version=str(data.get("version", "")),
            general_tips=list(data.get("general_tips", [])),
        )


@dataclass
class Progress:
    """Aktueller Schritt und erledigte Schritte für einen Charakter.

    Regeln für das automatische Abhaken:

    * Betritt man eine Zone, die zu einem *späteren* Schritt gehört (innerhalb
      von ``lookahead`` Schritten), springt der Guide dorthin. Alle Schritte
      davor gelten als erledigt.
    * Eine Stadt löst nur dann einen Sprung aus, wenn der Stadt-Schritt der
      direkt nächste Pflichtschritt ist (z. B. nach dem ersten Boss ins Lager).
      Ein Abstecher zum Händler mitten in einer Zone ändert nichts.
    * Zurückgehen in frühere Zonen ändert nichts.
    * Innerhalb einer Zone wird per Hotkey weitergeschaltet.
    """

    route: Route
    current: int = 0
    done: set[int] = field(default_factory=set)
    lookahead: int = 12
    visited: set[str] = field(default_factory=set)  # in dieser Sitzung betretene Zonen
    died: bool = False                 # gerade gestorben: nächste Stadt ist Wiederbelebung
    town_jump_from: int | None = None  # Schritt vor einem automatischen Stadt-Sprung
    last_change: str = ""              # "vor" oder "zurueck" (für die Ansage)

    # -- Abfragen ------------------------------------------------------------

    @property
    def step(self) -> Step | None:
        if 0 <= self.current < len(self.route.steps):
            return self.route.steps[self.current]
        return None

    def upcoming(self, count: int = 3) -> list[Step]:
        return self.route.steps[self.current + 1 : self.current + 1 + count]

    @property
    def finished(self) -> bool:
        return self.current >= len(self.route.steps)

    def quest_passives(self) -> int:
        return sum(self.route.steps[i].passives for i in self.done)

    def quest_weapon_passives(self) -> int:
        return sum(self.route.steps[i].weapon_passives for i in self.done)

    # -- Aktionen ------------------------------------------------------------

    def on_zone(self, zone_name: str, area_id: str | None = None) -> bool:
        """Verarbeitet einen Zonenwechsel. Gibt True zurück, wenn sich der
        aktuelle Schritt geändert hat."""
        steps = self.route.steps
        self.visited.add(normalize_zone(zone_name))
        is_town = self.route.is_town(zone_name)
        died, self.died = self.died, False
        town_from, self.town_jump_from = self.town_jump_from, None
        self.last_change = ""
        if self.finished:
            return False
        step = self.step
        if step is not None and step.matches_zone(zone_name, area_id):
            return False

        if is_town:
            # Nach dem Tod in der Stadt wiederbelebt: kein Fortschritt.
            if died:
                return False
            # Nur zum nächsten Pflichtschritt springen, wenn genau das die Stadt ist.
            for i in range(self.current + 1, len(steps)):
                if steps[i].matches_zone(zone_name, area_id):
                    self.town_jump_from = self.current
                    self.jump_to(i)
                    self.last_change = "vor"
                    return True
                if not steps[i].optional:
                    return False
            return False

        # Nach einem automatischen Stadt-Sprung zurück in die alte Zone und nicht
        # weiter auf der Route: Das war nur ein Händler-Abstecher – zurücknehmen.
        if (
            town_from is not None
            and steps[town_from].matches_zone(zone_name, area_id)
            and not any(s.matches_zone(zone_name, area_id) for s in steps[self.current + 1 : self.current + 3])
        ):
            self.jump_to(town_from)
            self.last_change = "zurueck"
            return True

        # Kommt die Zone schon früher in der Route vor, ist sie ein Knotenpunkt
        # (z. B. der Friedhof in Akt 1, von dem zwei Gruften abgehen). Dann nur
        # springen, wenn alle Pflichtschritte dazwischen schon besucht wurden –
        # sonst würde die Rückkehr zum Knotenpunkt eine Gruft überspringen.
        is_hub = any(s.matches_zone(zone_name, area_id) for s in steps[: self.current + 1])

        end = min(len(steps), self.current + 1 + self.lookahead)
        for i in range(self.current + 1, end):
            if not steps[i].matches_zone(zone_name, area_id):
                continue
            if is_hub and not all(
                s.optional or self.route.is_town(s.zone) or normalize_zone(s.zone) in self.visited
                for s in steps[self.current + 1 : i]
            ):
                return False
            self.jump_to(i)
            self.last_change = "vor"
            return True
        return False

    def on_death(self) -> None:
        self.died = True

    def on_log_line(self, line: str) -> bool:
        """Prüft eine Logzeile gegen ``done_when`` des aktuellen Schritts
        (z. B. eine NPC-Zeile nach einem Boss-Kill)."""
        step = self.step
        if step is None or not step.done_when:
            return False
        if any(re.search(p, line) for p in step.done_when):
            self.advance()
            return True
        return False

    def jump_to(self, index: int) -> None:
        index = max(0, min(index, len(self.route.steps)))
        for i in range(0, index):
            self.done.add(i)
        for i in list(self.done):
            if i >= index:
                self.done.discard(i)
        self.current = index

    def advance(self) -> None:
        """Aktuellen Schritt abhaken (Hotkey)."""
        if not self.finished:
            self.done.add(self.current)
            self.current += 1

    def back(self) -> None:
        """Einen Schritt zurück (Hotkey)."""
        if self.current > 0:
            self.current -= 1
            self.done.discard(self.current)

    def reset(self) -> None:
        self.current = 0
        self.done.clear()

    # -- Speichern -----------------------------------------------------------

    def to_dict(self) -> dict:
        return {"current": self.current, "done": sorted(self.done)}

    def load_dict(self, data: dict) -> None:
        n = len(self.route.steps)
        self.current = max(0, min(int(data.get("current", 0)), n))
        self.done = {i for i in data.get("done", []) if 0 <= i < n}
