from pathlib import Path

from poe2guide.logwatch import Died, LevelUp, LogLine, LogParser, LogTailer, ZoneEntered

FIXTURE = Path(__file__).parent / "fixtures" / "Client.txt"


def test_parser_zone_with_area_id():
    p = LogParser()
    assert p.feed('2026/11/30 x [DEBUG Client 1] Generating level 3 area "G1_2" with seed 9') is None
    ev = p.feed("2026/11/30 x [INFO Client 1] [SCENE] Set Source [Clearfell]")
    assert ev == ZoneEntered("Clearfell", "G1_2", 3)


def test_parser_ignores_null_scene_and_chat():
    p = LogParser()
    assert p.feed("x [INFO Client 1] [SCENE] Set Source [(null)]") is None
    assert isinstance(p.feed("x [INFO Client 1] Fredo: hallo 5"), LogLine)
    assert isinstance(p.feed("x [INFO Client 1] #Someone (Witch) is now level 99"), LogLine)
    assert p.feed("x [DEBUG Client 1] irgendwas") is None


def test_parser_level_up_english_and_german():
    p = LogParser()
    assert p.feed("x [INFO Client 1] : Fredo (Mercenary) is now level 12") == LevelUp("Fredo", "Mercenary", 12)
    assert p.feed("x [INFO Client 1] : Fredo (Söldner) ist jetzt Stufe 13") == LevelUp("Fredo", "Söldner", 13)


def test_tailer_reads_history_then_new_lines(tmp_path):
    log = tmp_path / "Client.txt"
    log.write_bytes(FIXTURE.read_bytes())
    t = LogTailer(log)
    events = [e for e in t.poll() if not isinstance(e, LogLine)]
    assert [type(e) for e in events] == [ZoneEntered, LevelUp, ZoneEntered]
    assert all(e.historic for e in events)
    assert events[0].area_id == "G1_1"
    assert events[2].name == "Clearfell Encampment"

    assert t.poll() == []
    with open(log, "a", encoding="utf-8") as fh:
        fh.write("2026/11/30 y [INFO Client 1] : Fredo (Mercenary) is now")  # halbe Zeile
    assert t.poll() == []
    with open(log, "a", encoding="utf-8") as fh:
        fh.write(" level 3\n")
    ev = t.poll()
    assert ev == [LevelUp("Fredo", "Mercenary", 3)]


def test_tailer_handles_truncation(tmp_path):
    log = tmp_path / "Client.txt"
    log.write_text("x [INFO Client 1] [SCENE] Set Source [Clearfell]\n" * 3, encoding="utf-8")
    t = LogTailer(log)
    t.poll()
    log.write_text("x [INFO Client 1] [SCENE] Set Source [Mud Burrow]\n", encoding="utf-8")
    ev = t.poll()
    assert ev and ev[0].name == "Mud Burrow"


def test_tailer_missing_file(tmp_path):
    assert LogTailer(tmp_path / "nope.txt").poll() == []


def test_death_line():
    p = LogParser()
    assert p.feed("2026/12/11 x [INFO Client 1] : Fredo has been slain.") == Died("Fredo")
    assert p.feed("2026/12/11 x [INFO Client 1] : Fredo wurde getötet.") == Died("Fredo")
