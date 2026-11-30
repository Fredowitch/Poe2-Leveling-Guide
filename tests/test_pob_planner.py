import base64
import zlib
from pathlib import Path

import pytest

from poe2guide.planner import order_nodes, plan_build, position_in_plan
from poe2guide.pob import PobImportError, decode_code, import_build, parse_xml
from poe2guide.tree import PassiveTree

TREE = Path(__file__).parent / "fixtures" / "mini_tree.json"


def make_code(xml: str, raw_deflate: bool = False) -> str:
    if raw_deflate:
        c = zlib.compressobj(9, zlib.DEFLATED, -15)
        data = c.compress(xml.encode()) + c.flush()
    else:
        data = zlib.compress(xml.encode())
    return base64.urlsafe_b64encode(data).decode().rstrip("=")


def build_xml(specs: str) -> str:
    return (
        '<PathOfBuilding2><Build level="40" className="Mercenary" ascendClassName="Tactician"/>'
        f'<Tree activeSpec="1">{specs}</Tree></PathOfBuilding2>'
    )


SPEC_FULL = (
    '<Spec title="Endgame" treeVersion="0_5" classInternalId="9" ascendancyInternalId="Mercenary1" '
    'nodes="2,3,4,5,6,9,7,8,100,101,102">'
    '<WeaponSet1 nodes="9"/>'
    '<Overrides><AttributeOverride strNodes="8" dexNodes="" intNodes=""/></Overrides>'
    '<Notes><Note nodeId="4">Früh holen!</Note></Notes></Spec>'
)


@pytest.fixture
def tree():
    return PassiveTree.load_file(TREE)


def test_decode_both_zlib_variants():
    xml = build_xml(SPEC_FULL)
    assert decode_code(make_code(xml)) == xml
    assert decode_code(make_code(xml, raw_deflate=True)) == xml


def test_invalid_code():
    with pytest.raises(PobImportError):
        decode_code("das ist kein code!!!")


def test_parse_spec_details():
    b = import_build(make_code(build_xml(SPEC_FULL)))
    s = b.specs[0]
    assert b.class_name == "Mercenary"
    assert s.class_internal_id == 9
    assert s.weapon_set_nodes == {9: 1}
    assert s.attribute_choice == {8: "Str"}
    assert s.notes == {4: "Früh holen!"}


def test_tree_positions_and_start(tree):
    assert tree.nodes[2].x == pytest.approx(100)
    assert tree.start_node_for("Mercenary") == 1
    assert tree.class_name_for(9, None) == "Mercenary"
    assert tree.class_name_for(None, "Tactician") == "Mercenary"
    assert 1 in tree.adjacency[2]  # Verbindungen sind ungerichtet


def test_order_goes_to_nearest_notable_first(tree):
    order = order_nodes(tree, {2, 3, 4, 5, 6, 9, 7, 8}, {1})
    assert order[:3] == [2, 3, 4]
    assert order.index(9) > order.index(4)
    # jeder Schritt hängt am bereits verteilten Bereich
    allocated = {1}
    for n in order:
        assert tree.adjacency[n] & allocated
        allocated.add(n)


def test_plan_build_with_ascendancy(tree):
    b = parse_xml(build_xml(SPEC_FULL))
    plan, asc, start = plan_build(tree, b)
    assert start == 1
    assert [e.node for e in plan][:3] == [2, 3, 4]
    assert asc == [101, 102]
    assert all(tree.nodes[e.node].ascendancy is None for e in plan)


def test_multiple_specs_and_respec(tree):
    specs = (
        '<Spec title="Lvl 10" treeVersion="0_5" classInternalId="9" nodes="7,8"/>'
        '<Spec title="Lvl 30" treeVersion="0_5" classInternalId="9" nodes="2,3,4"/>'
    )
    plan, _, _ = plan_build(tree, parse_xml(build_xml(specs)))
    assert [(e.node, e.refund) for e in plan] == [
        (7, False), (8, False),
        (7, True), (8, True),
        (2, False), (3, False), (4, False),
    ]
    # 2 Punkte: Lvl-10-Baum fertig -> als Nächstes kommt der Respec-Block
    assert position_in_plan(plan, 2) == 2
    # Nach dem Respec sind 0 Punkte netto gesetzt + 1 neuer
    assert position_in_plan(plan, 0) == 0


def test_position_in_plan_simple(tree):
    b = parse_xml(build_xml(SPEC_FULL))
    plan, _, _ = plan_build(tree, b)
    assert position_in_plan(plan, 0) == 0
    assert position_in_plan(plan, 3) == 3
    assert position_in_plan(plan, 999) == len(plan)
