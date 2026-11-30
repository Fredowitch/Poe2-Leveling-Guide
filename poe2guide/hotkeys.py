"""Globale Tastenkürzel.

Der Listener *hört nur mit* (``suppress=False``): Tasten werden ganz normal an
das Spiel weitergegeben, und das Tool schickt selbst keine Eingaben ans Spiel.
Die Tasten steuern ausschließlich das Overlay.
"""

from __future__ import annotations

import ctypes
import sys
import threading
from typing import Callable

try:  # pynput ist nur auf dem Spielrechner nötig
    from pynput import keyboard
except Exception:  # pragma: no cover - z. B. ohne Display in CI
    keyboard = None

GAME_WINDOW_TITLE = "Path of Exile 2"
MODIFIERS = {"ctrl", "alt", "shift"}


def game_is_foreground() -> bool:
    """True, wenn das Spielfenster aktiv ist (nur Windows; sonst immer True)."""
    if sys.platform != "win32":
        return True
    user32 = ctypes.windll.user32
    hwnd = user32.GetForegroundWindow()
    length = user32.GetWindowTextLengthW(hwnd)
    buf = ctypes.create_unicode_buffer(length + 1)
    user32.GetWindowTextW(hwnd, buf, length + 1)
    return buf.value.strip() == GAME_WINDOW_TITLE


def parse_combo(spec: str) -> tuple[frozenset[str], str]:
    parts = [p.strip().lower() for p in spec.split("+") if p.strip()]
    mods = frozenset(p for p in parts if p in MODIFIERS)
    keys = [p for p in parts if p not in MODIFIERS]
    if len(keys) != 1:
        raise ValueError(f"Ungültiges Tastenkürzel: {spec!r}")
    return mods, keys[0]


def key_name(key) -> str | None:
    """pynput-Taste -> Name wie in den Einstellungen ("f7", "p", "esc" …)."""
    if keyboard is None:
        return None
    if isinstance(key, keyboard.KeyCode):
        if key.char and key.char.isprintable():
            return key.char.lower()
        if key.vk is not None:
            if 65 <= key.vk <= 90 or 48 <= key.vk <= 57:  # Buchstaben/Ziffern bei gedrückter Strg-Taste
                return chr(key.vk).lower()
        return None
    name = getattr(key, "name", None)
    if not name:
        return None
    for mod in MODIFIERS:
        if name.startswith(mod):
            return mod
    return name


class HotkeyListener:
    """Ruft ``callback(action)`` auf, wenn ein konfiguriertes Kürzel gedrückt wird.

    ``bindings``: Aktion -> Kürzel, z. B. {"next_step": "f7", "passive_tree": "p"}.
    """

    def __init__(
        self,
        bindings: dict[str, str],
        callback: Callable[[str], None],
        only_when_game_active: bool = True,
    ):
        self.callback = callback
        self.only_when_game_active = only_when_game_active
        self._bindings: list[tuple[frozenset[str], str, str]] = []
        for action, spec in bindings.items():
            if spec:
                mods, key = parse_combo(spec)
                self._bindings.append((mods, key, action))
        self._held: set[str] = set()
        self._chat_open = False
        self._listener = None
        self._lock = threading.Lock()

    def start(self) -> bool:
        if keyboard is None:
            return False
        self._listener = keyboard.Listener(on_press=self._on_press, on_release=self._on_release, suppress=False)
        self._listener.daemon = True
        self._listener.start()
        return True

    def stop(self) -> None:
        if self._listener is not None:
            self._listener.stop()
            self._listener = None

    # -- intern ---------------------------------------------------------------

    def _on_release(self, key) -> None:
        name = key_name(key)
        if name in MODIFIERS:
            with self._lock:
                self._held.discard(name)

    def _on_press(self, key) -> None:
        name = key_name(key)
        if name is None:
            return
        if name in MODIFIERS:
            with self._lock:
                self._held.add(name)
            return
        self.handle(name)

    def handle(self, name: str) -> None:
        """Verarbeitet eine gedrückte Taste (öffentlich, damit testbar)."""
        if self.only_when_game_active and not game_is_foreground():
            return

        # Einfache Chat-Erkennung: Enter öffnet/schließt den Chat, Esc schließt.
        # Solange der Chat offen ist, lösen einzelne Buchstaben nichts aus.
        if name == "enter":
            self._chat_open = not self._chat_open
            return
        if name == "esc" and self._chat_open:
            self._chat_open = False
            return

        with self._lock:
            held = frozenset(self._held)
        for mods, key, action in self._bindings:
            if key != name or mods != held:
                continue
            if self._chat_open and len(key) == 1 and not mods:
                continue
            self.callback(action)
