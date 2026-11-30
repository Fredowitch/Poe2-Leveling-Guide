import pytest

from poe2guide.hotkeys import HotkeyListener, parse_combo


def test_parse_combo():
    assert parse_combo("ctrl+F7") == (frozenset({"ctrl"}), "f7")
    assert parse_combo("p") == (frozenset(), "p")
    with pytest.raises(ValueError):
        parse_combo("ctrl+alt")


def make(bindings):
    fired = []
    hl = HotkeyListener(bindings, fired.append, only_when_game_active=False)
    return hl, fired


def test_single_key_and_modifiers():
    hl, fired = make({"next_step": "f7", "passive_tree": "p", "toggle_overlay": "ctrl+f8"})
    hl.handle("f7")
    hl.handle("p")
    hl.handle("f8")  # ohne Strg: nichts
    hl._held.add("ctrl")
    hl.handle("f8")
    assert fired == ["next_step", "passive_tree", "toggle_overlay"]


def test_chat_blocks_letters_but_not_function_keys():
    hl, fired = make({"next_step": "f7", "passive_tree": "p"})
    hl.handle("enter")      # Chat öffnen
    hl.handle("p")          # tippt nur
    hl.handle("f7")
    hl.handle("enter")      # Nachricht senden
    hl.handle("p")
    assert fired == ["next_step", "passive_tree"]


def test_esc_closes_chat():
    hl, fired = make({"passive_tree": "p", "close_tree": "esc"})
    hl.handle("enter")
    hl.handle("esc")        # schließt nur den Chat
    hl.handle("p")
    hl.handle("esc")
    assert fired == ["passive_tree", "close_tree"]
