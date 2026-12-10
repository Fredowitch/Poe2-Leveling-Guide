from pathlib import Path

from poe2guide.maps import MapIndex
from poe2guide.route import Route, normalize_zone

ROOT = Path(__file__).parent.parent
MAPS = ROOT / "routes" / "speed_guide_maps.yaml"
ROUTE = ROOT / "routes" / "default.yaml"


def test_every_mapped_zone_exists_in_route():
    idx = MapIndex.load(MAPS)
    route = Route.load(ROUTE)
    zones = {normalize_zone(s.zone) for s in route.steps}
    assert set(idx.zones) <= zones, set(idx.zones) - zones


def test_acts_1_to_4_have_maps():
    idx = MapIndex.load(MAPS)
    route = Route.load(ROUTE)
    without = {
        s.zone for s in route.steps
        if s.act in ("Akt 1", "Akt 2", "Akt 3", "Akt 4") and not route.is_town(s.zone) and not idx.tiles_for(s)
    }
    assert without <= {"The Riverbank", "Mud Burrow", "Trial of the Sekhemas", "The Temple of Chaos",
                       "The Dreadnought's Wake", "Library of Kamasa", "Trial of the Ancestors", "Isle of Decay"}, without


def test_manor_has_three_floors_and_parts_are_sane():
    idx = MapIndex.load(MAPS)
    route = Route.load(ROUTE)
    manor = next(s for s in route.steps if s.zone == "Ogham Manor")
    assert len(idx.tiles_for(manor)) == 3
    for tiles in idx.zones.values():
        for t in tiles:
            for p in t.parts:
                assert 0 <= p.page < idx.pages
                assert 0 <= p.x0 < p.x1 <= 842 and 0 <= p.y0 < p.y1 <= 595


def test_document_check():
    idx = MapIndex.load(MAPS)
    assert idx.check_document("All things POE2", 14) is None
    assert idx.check_document("Irgendwas", 3) is not None
