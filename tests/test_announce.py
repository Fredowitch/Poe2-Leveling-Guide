import csv
from pathlib import Path

from poe2guide.announce import all_lines, export_csv, find_audio, reminder_lines, speakable, step_lines
from poe2guide.route import Route

ROUTE = Path(__file__).parent.parent / "routes" / "default.yaml"


def test_speakable():
    assert speakable("Candlemass → Geonor · +2 Punkte ☠") == "Candlemass, danach Geonor und plus 2 Punkte"


def test_step_lines_include_way_and_filtered_todos():
    r = Route.load(ROUTE)
    red_vale = next(s for s in r.steps if s.zone == "The Red Vale")
    ordered = step_lines(red_vale, "martial")
    lines = dict(ordered)
    # Zuerst Zone und schnellster Weg, dann die Aufgabe
    assert ordered[0][0] == f"{red_vale.key}_weg"
    assert ordered[0][1].startswith("The Red Vale. Schnellster Weg:")
    assert lines[red_vale.key].startswith("Aufgabe:")
    assert f"{red_vale.key}_aufgaben_martial" in lines
    caster = dict(step_lines(red_vale, "caster"))
    assert not any(k.startswith(f"{red_vale.key}_aufgaben") for k in caster)


def test_custom_say_is_used():
    r = Route.load(ROUTE)
    village = [s for s in r.steps if s.zone == "Ogham Village"][1]
    assert step_lines(village)[0][1].startswith("Zurück ins Dorf")
    assert reminder_lines(village)[0][0] == "_erinnerung"


def test_export_and_find_audio(tmp_path):
    r = Route.load(ROUTE)
    out = tmp_path / "zeilen.csv"
    n = export_csv(r, out)
    rows = list(csv.reader(open(out, encoding="utf-8-sig"), delimiter=";"))
    assert rows[0] == ["datei", "text"]
    assert len(rows) - 1 == n == len(all_lines(r))
    key = rows[5][0]
    assert find_audio(tmp_path, key) is None
    (tmp_path / f"{key}.mp3").write_bytes(b"x")
    assert find_audio(tmp_path, key) == tmp_path / f"{key}.mp3"
    assert find_audio(None, key) is None


def test_next_zone_is_announced_unless_mentioned():
    r = Route.load(ROUTE)
    town = r.steps[1]          # Lager: Text nennt Clearfell schon
    keys = [k for k, _ in step_lines(town, "alle", r.steps[2])]
    assert f"{town.key}_danach" not in keys
    vale = next(i for i, s in enumerate(r.steps) if s.zone == "The Red Vale")
    lines = dict(step_lines(r.steps[vale], "alle", r.steps[vale + 1], True))
    assert lines[f"{r.steps[vale].key}_danach"] == "Danach in die Stadt, Clearfell Encampment."


def test_speakable_abbreviations():
    assert speakable("Esc → Respawn, 70 % Sand, Lvl-9-Gem, T4, z. B. x") == (
        "Escape, dann Respawn, 70 Prozent Sand, Level 9-Gem, Tier 4, zum Beispiel x"
    )


def test_way_only_and_reminder_contain_way():
    from poe2guide.announce import way_only_lines
    r = Route.load(ROUTE)
    keth = next(s for s in r.steps if s.zone == "Keth")
    assert way_only_lines(keth)[0][1].startswith("Keth. Schnellster Weg:")
    assert way_only_lines(r.steps[1])[0][0] == "_kein_weg"   # Lager: kein Weg
    assert way_only_lines(None)[0][0] == "_kein_weg"
    assert any("Schnellster Weg" in t for _, t in reminder_lines(keth))


def test_every_speed_guide_zone_has_spoken_way_on_first_visit():
    from poe2guide.maps import MapIndex
    r = Route.load(ROUTE)
    idx = MapIndex.load(ROUTE.parent / "speed_guide_maps.yaml")
    seen, missing = set(), []
    for s in r.steps:
        if s.zone in seen or not idx.tiles_for(s):
            continue
        seen.add(s.zone)
        if not s.way and not s.say:
            missing.append(s.zone)
    assert missing == [], missing
