from pathlib import Path

import pytest

from poe2guide.route import Progress, Route, normalize_zone

ROUTE = Path(__file__).parent.parent / "routes" / "default.yaml"


@pytest.fixture
def route():
    return Route.load(ROUTE)


def idx(route, zone, start=0):
    for s in route.steps[start:]:
        if normalize_zone(s.zone) == normalize_zone(zone):
            return s.index
    raise AssertionError(zone)


def test_default_route_loads(route):
    assert len(route.steps) > 40
    assert route.steps[0].zone == "The Riverbank"
    assert route.is_town("Clearfell Encampment")
    assert route.total_passives >= 4


def test_normalize():
    assert normalize_zone("The Grelwood") == normalize_zone("grelwood")
    assert normalize_zone("Jiquani's Sanctum") == "jiquani s sanctum"


def test_forward_jump_marks_previous_done(route):
    p = Progress(route)
    assert p.on_zone("The Riverbank") is False
    assert p.on_zone("Clearfell") is True
    assert p.step.zone == "Clearfell"
    assert {0, 1} <= p.done


def test_town_side_trip_does_not_jump(route):
    p = Progress(route)
    p.jump_to(idx(route, "The Grelwood"))
    assert p.on_zone("Clearfell Encampment") is False
    assert p.step.zone == "The Grelwood"


def test_town_jumps_when_it_is_the_next_step(route):
    p = Progress(route)
    p.on_zone("The Riverbank")
    assert p.on_zone("Clearfell Encampment") is True
    assert p.current == 1 and 0 in p.done
    assert p.on_zone("Clearfell") is True
    # Nach Red Vale per Portal in die Stadt: Stadt-Schritt ist der nächste
    p.jump_to(idx(route, "The Red Vale"))
    assert p.on_zone("Clearfell Encampment") is True
    assert "Runed Spikes" in p.step.text


def test_done_when_regex():
    from poe2guide.route import Route
    r = Route.from_dict({"acts": [{"name": "A", "steps": [
        {"zone": "X", "text": "Boss", "done_when": r"Geonor: .*Ende"},
        {"zone": "Y", "text": "weiter"},
    ]}]})
    p = Progress(r)
    assert p.on_log_line("[INFO Client 1] Count Geonor: Das ist nicht das Ende") is True
    assert p.current == 1
    assert p.on_log_line("irgendwas") is False


def test_backtracking_does_nothing(route):
    p = Progress(route)
    p.jump_to(idx(route, "The Red Vale"))
    assert p.on_zone("Clearfell") is False
    assert p.step.zone == "The Red Vale"


def test_area_id_alias():
    r = Route.from_dict({"acts": [{"name": "A", "steps": [
        {"zone": "X", "text": "a"}, {"zone": "Y", "text": "b", "aliases": ["G9_1"]}]}]})
    p = Progress(r)
    assert p.on_zone("Irgendein Name", "G9_1") is True
    assert p.step.zone == "Y"


def test_hub_zone_does_not_skip_unvisited_crypt(route):
    p = Progress(route)
    cemetery = idx(route, "Cemetery of the Eternals")
    p.jump_to(cemetery)
    p.on_zone("Cemetery of the Eternals")
    assert p.on_zone("Tomb of the Consort") is True
    # zurück zum Friedhof: Mausoleum noch nicht besucht -> kein Sprung
    assert p.on_zone("Cemetery of the Eternals") is False
    assert p.step.zone == "Tomb of the Consort"
    assert p.on_zone("Mausoleum of the Praetor") is True
    assert p.on_zone("Cemetery of the Eternals") is True
    assert p.step.boss == "Lachlann of Endless Lament"


def test_skipping_optional_zone_still_jumps(route):
    p = Progress(route)
    p.jump_to(idx(route, "Jungle Ruins"))
    assert p.on_zone("The Infested Barrens") is True


def test_advance_back_and_passives(route):
    p = Progress(route)
    hg = idx(route, "Hunting Grounds")
    p.jump_to(hg)
    assert p.quest_passives() == 0
    p.advance()
    assert p.quest_passives() == 2
    p.back()
    assert p.quest_passives() == 0
    assert p.current == hg


def test_persistence_roundtrip(route):
    p = Progress(route)
    p.jump_to(5)
    q = Progress(route)
    q.load_dict(p.to_dict())
    assert q.current == 5 and q.done == p.done


def test_grelwood_revisit_after_red_vale(route):
    p = Progress(route)
    p.jump_to(idx(route, "The Red Vale"))
    p.on_zone("The Red Vale")
    p.on_zone("Clearfell Encampment")
    assert p.on_zone("The Grelwood") is True
    assert "Tree of Souls" in p.step.text


def test_keys_unique_and_todos(route):
    keys = [s.key for s in route.steps]
    assert len(keys) == len(set(keys))
    red_vale = route.steps[idx(route, "The Red Vale")]
    assert red_vale.todos_for("caster") == []
    assert len(red_vale.todos_for("martial")) == 2
    assert len(red_vale.todos_for("alle")) == 2
    assert route.general_tips


def test_every_step_has_level_or_is_town(route):
    for s in route.steps:
        assert s.level is not None or route.is_town(s.zone), s.zone


def test_total_passives(route):
    assert route.total_passives == 18
    assert sum(s.weapon_passives for s in route.steps) == 4


def play(route, zones):
    p = Progress(route)
    for z in zones:
        p.on_zone(z)
    return p


def test_waypoint_detours_follow_speed_guide(route):
    # Akt 1: Farmlands nur für den Wegpunkt, dann Freythorn, Lager, Farmlands
    p = Progress(route)
    p.jump_to(idx(route, "Hunting Grounds"))
    for z in ["Ogham Farmlands", "Hunting Grounds", "Freythorn", "Clearfell Encampment", "Ogham Farmlands"]:
        p.on_zone(z)
    assert "Laute" in p.step.text
    # Akt 2: Bone Pits (Wegpunkt) -> Badlands -> Lightless Passage -> Bone Pits (Boss)
    p.jump_to(idx(route, "Mastodon Badlands"))
    for z in ["Mastodon Badlands", "The Bone Pits", "Mastodon Badlands", "Lightless Passage", "The Bone Pits"]:
        p.on_zone(z)
    assert p.step.boss == "Ekbab, Ancient Steed"
    # Akt 3: Molten Vault und Apex erst nur Wegpunkte
    p.jump_to(idx(route, "The Drowned City"))
    seq = ["The Drowned City", "The Molten Vault", "The Drowned City", "Apex of Filth",
           "The Molten Vault"]
    for z in seq:
        p.on_zone(z)
    assert p.step.boss == "Mektul, the Forgemaster"
    p.on_zone("The Ziggurat Encampment")
    assert p.step.boss == "Mektul, the Forgemaster"
    p.on_zone("Apex of Filth")
    assert p.step.boss == "The Queen of Filth"


def test_village_town_trip(route):
    p = Progress(route)
    p.jump_to(idx(route, "Ogham Village"))
    p.on_zone("Ogham Village")
    assert p.on_zone("Clearfell Encampment") is True
    assert p.on_zone("Ogham Village") is True
    assert p.step.boss == "The Executioner"


def test_death_respawn_in_town_does_not_advance(route):
    p = Progress(route)
    p.jump_to(idx(route, "The Red Vale"))
    p.on_zone("The Red Vale")
    p.on_death()
    assert p.on_zone("Clearfell Encampment") is False
    assert p.step.zone == "The Red Vale"
    # zurück in die Zone und danach regulär in die Stadt
    p.on_zone("The Red Vale")
    assert p.on_zone("Clearfell Encampment") is True
    assert "Runed Spikes" in p.step.text


def test_death_respawn_at_checkpoint_clears_flag(route):
    p = Progress(route)
    p.on_zone("The Riverbank")
    p.on_death()
    p.on_zone("The Riverbank")          # am Checkpoint wiederbelebt
    assert p.on_zone("Clearfell Encampment") is True


def test_merchant_trip_mid_zone_is_undone(route):
    p = Progress(route)
    vale = idx(route, "The Red Vale")
    p.jump_to(vale)
    p.on_zone("The Red Vale")
    assert p.on_zone("Clearfell Encampment") is True   # sieht wie "fertig" aus
    assert p.on_zone("The Red Vale") is True           # war nur Händler
    assert p.current == vale and p.last_change == "zurueck"
    assert vale not in p.done


def test_village_town_village_still_goes_forward(route):
    p = Progress(route)
    p.jump_to(idx(route, "Ogham Village"))
    p.on_zone("Ogham Village")
    p.on_zone("Clearfell Encampment")
    assert p.on_zone("Ogham Village") is True
    assert p.step.boss == "The Executioner"


def test_same_zone_reentry_never_changes_step(route):
    p = Progress(route)
    for i, s in enumerate(route.steps):
        if route.is_town(s.zone):
            continue
        p.jump_to(i)
        before = p.current
        p.on_death()
        p.on_zone(s.zone)
        assert p.current == before, s.zone
