"""Passivbaum-Daten (Knoten, Positionen, Verbindungen).

Die Baumdaten (``tree.json``) stammen aus dem Path-of-Building-2-Projekt.
Sie werden beim ersten Gebrauch heruntergeladen und lokal zwischengespeichert,
liegen also nicht im Repository.
"""

from __future__ import annotations

import json
import math
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

TREE_URL = (
    "https://raw.githubusercontent.com/PathOfBuildingCommunity/"
    "PathOfBuilding-PoE2/dev/src/TreeData/{version}/tree.json"
)
USER_AGENT = "poe2-leveling-guide (privates Overlay-Tool; nicht mit GGG verbunden)"


@dataclass
class Node:
    id: int
    name: str
    x: float
    y: float
    stats: list[str] = field(default_factory=list)
    is_notable: bool = False
    is_keystone: bool = False
    is_jewel: bool = False
    is_attribute: bool = False
    ascendancy: str | None = None
    is_ascendancy_start: bool = False
    class_start: tuple[str, ...] = ()

    @property
    def is_important(self) -> bool:
        return self.is_notable or self.is_keystone or self.is_jewel


class PassiveTree:
    def __init__(self, data: dict):
        self.version_data = data
        constants = data.get("constants", {})
        radii = constants.get("orbitRadii", [])
        angles = constants.get("orbitAnglesByOrbit", [])
        groups = data.get("groups", [])

        def group_pos(gid) -> tuple[float, float]:
            if isinstance(groups, list):
                g = groups[gid - 1] if 1 <= gid <= len(groups) else None  # 1-basiert (Lua)
            else:
                g = groups.get(str(gid))
            if not g:
                return 0.0, 0.0
            return float(g.get("x", 0.0)), float(g.get("y", 0.0))

        self.nodes: dict[int, Node] = {}
        self.adjacency: dict[int, set[int]] = {}
        raw_nodes = data.get("nodes", {})

        for key, raw in raw_nodes.items():
            if not str(key).isdigit() or raw.get("isOnlyImage"):
                continue
            nid = int(key)
            gx, gy = group_pos(raw.get("group", -1))
            orbit = int(raw.get("orbit", 0))
            idx = int(raw.get("orbitIndex", 0))
            r = radii[orbit] if orbit < len(radii) else 0
            if orbit < len(angles) and idx < len(angles[orbit]):
                a = angles[orbit][idx]
            else:
                a = 0.0
            self.nodes[nid] = Node(
                id=nid,
                name=raw.get("name", "?"),
                x=gx + r * math.sin(a),
                y=gy - r * math.cos(a),
                stats=list(raw.get("stats", [])),
                is_notable=bool(raw.get("isNotable")),
                is_keystone=bool(raw.get("isKeystone")),
                is_jewel=bool(raw.get("isJewelSocket")),
                is_attribute=bool(raw.get("isAttribute")),
                ascendancy=raw.get("ascendancyName"),
                is_ascendancy_start=bool(raw.get("isAscendancyStart")),
                class_start=tuple(raw.get("classesStart", ())),
            )
            self.adjacency[nid] = set()

        for key, raw in raw_nodes.items():
            if not str(key).isdigit():
                continue
            a = int(key)
            if a not in self.nodes:
                continue
            for conn in raw.get("connections", []):
                b = int(conn["id"]) if isinstance(conn, dict) else int(conn)
                if b not in self.nodes:
                    continue
                # Aszendenz und Hauptbaum sind nicht über Kanten verbunden.
                if (self.nodes[a].ascendancy is None) != (self.nodes[b].ascendancy is None):
                    continue
                self.adjacency[a].add(b)
                self.adjacency[b].add(a)

        self.classes: list[dict] = list(data.get("classes", []))

    # -- Klassen -------------------------------------------------------------

    def class_name_for(self, internal_id: int | None, class_name: str | None) -> str | None:
        if class_name:
            # PoB speichert ggf. den Aszendenznamen als className – auflösen.
            for c in self.classes:
                if c.get("name") == class_name:
                    return class_name
                if any(a.get("name") == class_name or a.get("id") == class_name for a in c.get("ascendancies", [])):
                    return c.get("name")
        if internal_id is not None:
            for c in self.classes:
                if c.get("integerId") == internal_id:
                    return c.get("name")
        return class_name

    def start_node_for(self, class_name: str | None, allocated: set[int] | None = None) -> int | None:
        starts = [n for n in self.nodes.values() if n.class_start]
        if class_name:
            for n in starts:
                if class_name in n.class_start:
                    return n.id
        # Fallback: Startknoten, der an die verteilten Punkte grenzt.
        if allocated:
            for n in starts:
                if n.id in allocated or self.adjacency[n.id] & allocated:
                    return n.id
        return None

    def ascendancy_start_for(self, ascendancy: str | None) -> int | None:
        if not ascendancy:
            return None
        for n in self.nodes.values():
            if n.is_ascendancy_start and n.ascendancy == ascendancy:
                return n.id
        return None

    # -- Laden ---------------------------------------------------------------

    @classmethod
    def load_file(cls, path: str | Path) -> "PassiveTree":
        with open(path, encoding="utf-8") as fh:
            return cls(json.load(fh))

    @classmethod
    def load_version(cls, version: str, cache_dir: Path, timeout: float = 30.0) -> "PassiveTree":
        """Lädt ``tree.json`` der passenden Version (aus dem Cache oder dem Netz)."""
        version = version or "0_5"
        cache_dir.mkdir(parents=True, exist_ok=True)
        path = cache_dir / f"tree_{version}.json"
        if not path.is_file():
            req = urllib.request.Request(
                TREE_URL.format(version=version), headers={"User-Agent": USER_AGENT}
            )
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = resp.read()
            json.loads(data)  # Plausibilitätsprüfung vor dem Speichern
            tmp = path.with_suffix(".tmp")
            tmp.write_bytes(data)
            tmp.replace(path)
        return cls.load_file(path)
