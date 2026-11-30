"""Import von Path-of-Building-2-Builds (Export-Code oder pobb.in-Link)."""

from __future__ import annotations

import base64
import re
import urllib.request
import xml.etree.ElementTree as ET
import zlib
from dataclasses import dataclass, field

USER_AGENT = "poe2-leveling-guide (privates Overlay-Tool; nicht mit GGG verbunden)"


class PobImportError(ValueError):
    pass


@dataclass
class TreeSpec:
    """Ein Passivbaum aus dem Build (PoB kann mehrere pro Build speichern,
    z. B. "Level 20", "Level 45" …)."""

    title: str
    tree_version: str
    class_internal_id: int | None
    class_id: int | None
    ascendancy_internal_id: str | None
    nodes: list[int]
    weapon_set_nodes: dict[int, int] = field(default_factory=dict)  # Knoten -> Waffenset
    attribute_choice: dict[int, str] = field(default_factory=dict)  # Knoten -> "Str"/"Dex"/"Int"
    notes: dict[int, str] = field(default_factory=dict)

    @property
    def level_hint(self) -> int | None:
        """Liest eine Levelangabe aus dem Titel, z. B. "Lvl 30" -> 30."""
        m = re.search(r"(\d{1,3})", self.title or "")
        return int(m.group(1)) if m else None


@dataclass
class PobBuild:
    class_name: str | None
    ascendancy_name: str | None
    level: int | None
    specs: list[TreeSpec]
    active_spec: int = 0  # Index in specs


def decode_code(code: str) -> str:
    """PoB-Exportcode (URL-sicheres Base64 + zlib) in XML umwandeln."""
    cleaned = re.sub(r"\s+", "", code)
    cleaned = cleaned.replace("-", "+").replace("_", "/")
    cleaned += "=" * (-len(cleaned) % 4)
    try:
        raw = base64.b64decode(cleaned)
    except (ValueError, base64.binascii.Error) as exc:
        raise PobImportError("Das ist kein gültiger Path-of-Building-Code.") from exc
    for wbits in (zlib.MAX_WBITS, -zlib.MAX_WBITS):
        try:
            return zlib.decompress(raw, wbits).decode("utf-8")
        except zlib.error:
            continue
    raise PobImportError("Der Code ließ sich nicht entpacken.")


def fetch_code(text: str, timeout: float = 15.0) -> str:
    """Akzeptiert einen Exportcode oder einen pobb.in-Link und gibt den Code zurück."""
    text = text.strip()
    m = re.match(r"^(?:https?://)?pobb\.in/([A-Za-z0-9_-]+)", text)
    if m:
        url = f"https://pobb.in/{m.group(1)}/raw"
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.read().decode("utf-8").strip()
    return text


def _int_list(value: str | None) -> list[int]:
    return [int(x) for x in re.findall(r"\d+", value or "")]


def parse_xml(xml_text: str) -> PobBuild:
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as exc:
        raise PobImportError("Das Build-XML ist beschädigt.") from exc

    build = root.find("Build")
    class_name = build.get("className") if build is not None else None
    asc_name = build.get("ascendClassName") if build is not None else None
    level = None
    if build is not None and (build.get("level") or "").isdigit():
        level = int(build.get("level"))

    tree = root.find("Tree")
    if tree is None:
        raise PobImportError("Im Build ist kein Passivbaum enthalten.")

    specs: list[TreeSpec] = []
    for spec in tree.findall("Spec"):
        weapon_sets: dict[int, int] = {}
        attr_choice: dict[int, str] = {}
        notes: dict[int, str] = {}
        for child in spec:
            ws = re.match(r"^WeaponSet(\d)$", child.tag)
            if ws:
                for nid in _int_list(child.get("nodes")):
                    weapon_sets[nid] = int(ws.group(1))
            elif child.tag == "Overrides":
                ao = child.find("AttributeOverride")
                if ao is not None:
                    for attr, label in (("strNodes", "Str"), ("dexNodes", "Dex"), ("intNodes", "Int")):
                        for nid in _int_list(ao.get(attr)):
                            attr_choice[nid] = label
            elif child.tag == "Notes":
                for note in child.findall("Note"):
                    nid = note.get("nodeId")
                    text = (note.text or note.get("text") or "").strip()
                    if nid and nid.isdigit() and text:
                        notes[int(nid)] = text

        def _opt_int(name: str) -> int | None:
            v = spec.get(name)
            return int(v) if v not in (None, "") and v.lstrip("-").isdigit() else None

        specs.append(
            TreeSpec(
                title=spec.get("title") or f"Baum {len(specs) + 1}",
                tree_version=spec.get("treeVersion") or "",
                class_internal_id=_opt_int("classInternalId"),
                class_id=_opt_int("classId"),
                ascendancy_internal_id=spec.get("ascendancyInternalId") or None,
                nodes=_int_list(spec.get("nodes")),
                weapon_set_nodes=weapon_sets,
                attribute_choice=attr_choice,
                notes=notes,
            )
        )

    if not specs:
        raise PobImportError("Im Build ist kein Passivbaum enthalten.")

    active = 0
    if (tree.get("activeSpec") or "").isdigit():
        active = max(0, min(int(tree.get("activeSpec")) - 1, len(specs) - 1))

    return PobBuild(
        class_name=class_name,
        ascendancy_name=asc_name,
        level=level,
        specs=specs,
        active_spec=active,
    )


def import_build(text: str) -> PobBuild:
    """Code oder pobb.in-Link -> PobBuild."""
    return parse_xml(decode_code(fetch_code(text)))
