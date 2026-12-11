"""Hauptprogramm: verbindet Logdatei, Route, Overlay, Passivbaum und Tastenkürzel."""

from __future__ import annotations

import logging
import os
import sys
import threading
import traceback

from PySide6.QtCore import QObject, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QApplication, QMenu, QMessageBox, QSystemTrayIcon

from .announce import GENERIC_LINES, reminder_lines, step_lines, way_only_lines
from .config import Settings, app_dir, resource_path
from .hotkeys import HotkeyListener
from .logwatch import Died, LevelUp, LogLine, LogTailer, ZoneEntered, find_client_log
from .planner import plan_build, position_in_plan
from .pob import PobImportError, import_build
from .route import Progress, Route, normalize_zone
from .tree import PassiveTree
from .ui.overlay import GuideOverlay, step_level_warning
from .ui.settings_dialog import SettingsDialog
from .ui.tree_view import TreeWindow
from .ui.map_view import MapWindow, PdfMapRenderer
from .maps import MapIndex
from .voice import Announcer
from . import __version__, updater

log = logging.getLogger("poe2guide")
DEFAULT_CHARACTER = "Standard"


def xp_status(char_level: int | None, area_level: int | None) -> tuple[str | None, str | None]:
    """Einordnung nach der PoE-Erfahrungsformel.

    Sicherer Bereich: 3 Level, +1 je 16 Charakterlevel. Liegt man darüber,
    gibt es weniger Erfahrung. Rückgabe: (Art, Text) mit Art "ueber",
    "unter" oder None.
    """
    if not char_level or not area_level:
        return None, None
    safe = 3 + char_level // 16
    diff = char_level - area_level
    if diff > safe:
        return "ueber", f"Du bist {diff} Level über dem Gebiet (Lvl {area_level}) – weniger Erfahrung. Monster auslassen, zügig weiter."
    if -diff > safe:
        return "unter", f"Gebiet ist Lvl {area_level}, du bist {-diff} Level darunter – weniger Erfahrung. Magische Packs mitnehmen."
    return None, None


def xp_warning(char_level: int | None, area_level: int | None) -> str | None:
    return xp_status(char_level, area_level)[1]


def make_icon() -> QIcon:
    pm = QPixmap(64, 64)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setBrush(QColor(200, 150, 60))
    p.setPen(QColor(60, 40, 10))
    p.drawEllipse(4, 4, 56, 56)
    p.setPen(QColor(30, 20, 5))
    f = p.font()
    f.setPixelSize(34)
    f.setBold(True)
    p.setFont(f)
    p.drawText(pm.rect(), Qt.AlignCenter, "G")
    p.end()
    return QIcon(pm)


class Controller(QObject):
    hotkey_pressed = Signal(str)
    build_ready = Signal(object)
    update_result = Signal(object, bool)   # Release | UpdateError | None, manuell?
    update_downloaded = Signal(object)     # Path | UpdateError

    def __init__(self, app: QApplication):
        super().__init__()
        self.app = app
        self.settings = Settings.load()

        if not self.settings.client_log:
            found = find_client_log()
            if found:
                self.settings.client_log = str(found)

        self.route = self._load_route()
        self.character = self.settings.last_character or DEFAULT_CHARACTER
        self.char_level: int | None = None
        self.area_level: int | None = None
        self.progress = self._progress_for(self.character)

        # Passivbaum
        self.tree: PassiveTree | None = None
        self.build = None
        self.plan = []
        self.asc_order = []
        self.start_node = None
        self.build_error: str | None = None

        # Fenster
        s = self.settings
        self.overlay = GuideOverlay(s.overlay_width, s.font_size, s.overlay_opacity, s.click_through)
        self.overlay.move(s.overlay_x, s.overlay_y)
        self.overlay.next_clicked.connect(lambda: self.on_hotkey("next_step"))
        self.overlay.prev_clicked.connect(lambda: self.on_hotkey("prev_step"))
        self.overlay.settings_clicked.connect(self.open_settings)
        self.overlay.map_clicked.connect(lambda: self.on_hotkey("show_map"))
        self.overlay.moved.connect(self._overlay_moved)

        self.tree_window = TreeWindow()
        self.tree_window.setGeometry(s.tree_x, s.tree_y, s.tree_width, s.tree_height)
        self.tree_window.offset_changed.connect(self._change_offset)
        self.tree_window.geometry_changed.connect(self._tree_moved)

        # Karten aus dem Speed-Guide
        try:
            self.map_index = MapIndex.load(resource_path("routes", "speed_guide_maps.yaml"))
        except Exception:  # noqa: BLE001
            log.exception("Kartenzuordnung nicht ladbar")
            self.map_index = None
        self.map_renderer = PdfMapRenderer()
        self.map_window = MapWindow(self.map_renderer)
        self.map_window.setGeometry(s.map_x, s.map_y, s.map_width, s.map_height)
        self.map_window.geometry_changed.connect(self._map_moved)

        # Logdatei
        self.tailer = LogTailer(s.client_log) if s.client_log else None
        self.log_timer = QTimer(self)
        self.log_timer.timeout.connect(self.poll_log)
        self.log_timer.start(250)

        # Speichern (gebündelt)
        self.save_timer = QTimer(self)
        self.save_timer.setSingleShot(True)
        self.save_timer.timeout.connect(self.save)

        # Tastenkürzel
        self.hotkey_pressed.connect(self.on_hotkey)
        self.hotkeys: HotkeyListener | None = None
        self._start_hotkeys()

        self.build_ready.connect(self._on_build_ready)
        self._setup_tray()

        # Sprachausgabe
        self.announcer: Announcer | None = None
        self._create_announcer()
        self._last_announced: int | None = None
        self._last_xp_kind: str | None = None
        self.reminder_timer = QTimer(self)
        self.reminder_timer.timeout.connect(self._remind)
        self._restart_reminder()

        self.overlay.show()
        self._startup = True
        self.poll_log()
        self._startup = False
        self.refresh()
        QTimer.singleShot(1500, self.announce_step)

        # Updates
        self.update_result.connect(self._on_update_result)
        self.update_downloaded.connect(self._on_update_downloaded)
        if self.settings.auto_update:
            QTimer.singleShot(5000, lambda: self.check_updates(manual=False))
        if s.build_code:
            self.load_build_async()

    # -- Laden -----------------------------------------------------------------

    def _load_route(self) -> Route:
        path = self.settings.route_file or str(resource_path("routes", "default.yaml"))
        try:
            return Route.load(path)
        except Exception as exc:  # noqa: BLE001
            log.exception("Route konnte nicht geladen werden")
            QMessageBox.warning(None, "Route", f"Route konnte nicht geladen werden:\n{exc}\n\nNutze Standardroute.")
            return Route.load(resource_path("routes", "default.yaml"))

    def _progress_for(self, character: str) -> Progress:
        p = Progress(self.route)
        saved = self.settings.progress.get(character)
        if saved:
            p.load_dict(saved)
        return p

    def _start_hotkeys(self) -> None:
        if self.hotkeys:
            self.hotkeys.stop()
        hk = self.settings.hotkeys
        bindings = {
            "next_step": hk.next_step,
            "prev_step": hk.prev_step,
            "toggle_overlay": hk.toggle_overlay,
            "passive_tree": hk.passive_tree,
            "close_tree": hk.close_tree,
            "repeat_voice": hk.repeat_voice,
            "show_map": hk.show_map,
            "say_way": hk.say_way,
        }
        try:
            self.hotkeys = HotkeyListener(
                bindings, self.hotkey_pressed.emit, self.settings.only_when_game_active
            )
            if not self.hotkeys.start():
                log.warning("pynput nicht verfügbar – keine globalen Tastenkürzel")
        except ValueError as exc:
            QMessageBox.warning(None, "Tastenkürzel", str(exc))

    def load_build_async(self) -> None:
        code = self.settings.build_code
        use_all = self.settings.use_all_specs
        cache = app_dir() / "cache"

        def work():
            try:
                build = import_build(code)
                version = build.specs[-1].tree_version
                tree = PassiveTree.load_version(version, cache)
                plan, asc, start = plan_build(tree, build, use_all)
                self.build_ready.emit((tree, build, plan, asc, start))
            except PobImportError as exc:
                self.build_ready.emit(str(exc))
            except Exception as exc:  # noqa: BLE001
                log.error("Build-Import fehlgeschlagen:\n%s", traceback.format_exc())
                self.build_ready.emit(f"Build konnte nicht geladen werden: {exc}")

        threading.Thread(target=work, daemon=True).start()

    def _on_build_ready(self, result) -> None:
        if isinstance(result, str):
            self.build_error = result
            self.tree, self.plan, self.asc_order = None, [], []
            self.tree_window.info.setText(result)
            return
        self.build_error = None
        self.tree, self.build, self.plan, self.asc_order, self.start_node = result
        log.info("Build geladen: %d Planschritte", len(self.plan))
        self.refresh_tree()

    # -- Log -------------------------------------------------------------------

    def poll_log(self) -> None:
        if not self.tailer:
            return
        changed = False
        for ev in self.tailer.poll():
            if isinstance(ev, LevelUp):
                if ev.character != self.character:
                    self._switch_character(ev.character)
                self.char_level = ev.level
                changed = True
            elif isinstance(ev, ZoneEntered):
                log.info("Zone: %s (%s, Lvl %s)%s", ev.name, ev.area_id, ev.area_level, " [alt]" if ev.historic else "")
                if not self.route.is_town(ev.name):
                    self.area_level = ev.area_level
                changed = True
                # Alte Zeilen aus der Zeit vor dem Start verschieben den Fortschritt nicht –
                # sie können von einem anderen Charakter oder einer alten Sitzung stammen.
                if ev.historic:
                    continue
                self._detect_new_character(ev.name, ev.area_id)
                if self.progress.on_zone(ev.name, ev.area_id):
                    self.schedule_save()
                    log.info("Schritt %s: %s", self.progress.last_change, self.progress.current)
                    if self.progress.last_change == "zurueck":
                        # Du bist ja schon dort – keine erneute Ansage.
                        self._last_announced = self.progress.current
            elif isinstance(ev, Died) and not ev.historic:
                if self.character in (DEFAULT_CHARACTER, ev.character):
                    log.info("Tod erkannt: %s", ev.character)
                    self.progress.on_death()
            elif isinstance(ev, LogLine) and not ev.historic:
                if self.progress.on_log_line(ev.text):
                    log.info("Schritt per Logzeile erledigt: %s", ev.text)
                    self.schedule_save()
                    changed = True
        if changed:
            self.refresh()
            if not self._startup:
                self.announce_step()
                self._check_xp_announcement()

    def _detect_new_character(self, zone: str, area_id: str | None) -> None:
        """Wer am Flussufer landet, obwohl der Guide schon weiter ist, hat einen
        neuen Charakter angefangen. Den Namen erfahren wir erst beim ersten
        Level-up; bis dahin läuft der Fortschritt unter "Standard"."""
        first = self.route.steps[0] if self.route.steps else None
        if first is None or not first.matches_zone(zone, area_id) or self.progress.current <= 2:
            return
        log.info("Neuer Charakter erkannt (Start am Flussufer)")
        self.settings.progress[self.character] = self.progress.to_dict()
        self.character = DEFAULT_CHARACTER
        self.settings.progress.pop(DEFAULT_CHARACTER, None)
        self.progress = Progress(self.route)
        self.char_level = 1
        self._last_announced = None

    def _switch_character(self, name: str) -> None:
        if self.character == DEFAULT_CHARACTER and name not in self.settings.progress:
            # Neuer Charakter bekommt seinen Namen: Fortschritt übernehmen.
            self.settings.progress.pop(DEFAULT_CHARACTER, None)
            self.character = name
            self.settings.last_character = name
            self.schedule_save()
            return
        self.settings.progress[self.character] = self.progress.to_dict()
        self.character = name
        self.settings.last_character = name
        self.progress = self._progress_for(name)
        self._last_announced = None
        self.schedule_save()

    # -- Aktionen --------------------------------------------------------------

    def on_hotkey(self, action: str) -> None:
        if action == "next_step":
            self.progress.advance()
        elif action == "prev_step":
            self.progress.back()
        elif action == "toggle_overlay":
            self.overlay.setVisible(not self.overlay.isVisible())
            return
        elif action == "passive_tree":
            if self.tree_window.isVisible():
                self.tree_window.hide()
            else:
                self.refresh_tree()
                self.tree_window.show()
                self.tree_window.raise_()
            return
        elif action == "close_tree":
            self.tree_window.hide()
            self.map_window.hide()
            return
        elif action == "show_map":
            if self.map_window.isVisible():
                self.map_window.hide()
            else:
                self.refresh_map()
                self.map_window.show()
                self.map_window.raise_()
            return
        elif action == "repeat_voice":
            self.announce_step(force=True)
            return
        elif action == "say_way":
            if self.announcer is not None:
                self.announcer.say(way_only_lines(self.progress.step), interrupt=True)
                self._restart_reminder()
            return
        self.schedule_save()
        self.refresh()
        self.announce_step()

    def _change_offset(self, delta: int) -> None:
        off = self.settings.passive_offset
        off[self.character] = int(off.get(self.character, 0)) + delta
        self.schedule_save()
        self.refresh_tree()

    def points_available(self) -> tuple[int, str]:
        level = self.char_level or 1
        quest = self.progress.quest_passives()
        off = int(self.settings.passive_offset.get(self.character, 0))
        total = max(0, (level - 1) + quest + off)
        src = f"Level {level}: {level - 1} + {quest} aus Quests"
        if off:
            src += f" {'+' if off > 0 else '−'} {abs(off)} Korrektur"
        if not self.char_level:
            src += "; Level noch unbekannt"
        return total, src

    # -- Sprachausgabe ----------------------------------------------------------

    def _create_announcer(self) -> None:
        s = self.settings
        if self.announcer is not None:
            self.announcer.stop()
            self.announcer.deleteLater()
        try:
            self.announcer = Announcer(s.voice_dir or None, s.voice_volume, s.voice_rate, s.voice_name)
            self.announcer.enabled = s.voice_enabled
        except Exception:  # noqa: BLE001
            log.exception("Sprachausgabe konnte nicht gestartet werden")
            self.announcer = None

    def announce_step(self, force: bool = False) -> None:
        """Sagt den aktuellen Schritt an (nur wenn er sich geändert hat)."""
        if self.announcer is None:
            return
        if not force and self._last_announced == self.progress.current:
            return
        self._last_announced = self.progress.current
        step = self.progress.step
        if step is None:
            self.announcer.say([("_kampagne_fertig", GENERIC_LINES["_kampagne_fertig"])], interrupt=True)
        else:
            nxt = self.progress.upcoming(1)
            self.announcer.say(
                step_lines(
                    step,
                    self.settings.build_style,
                    nxt[0] if nxt else None,
                    bool(nxt and self.route.is_town(nxt[0].zone)),
                ),
                interrupt=True,
            )
        self._restart_reminder()

    def _restart_reminder(self) -> None:
        minutes = int(self.settings.reminder_minutes or 0)
        if minutes > 0 and self.settings.voice_enabled:
            self.reminder_timer.start(minutes * 60_000)
        else:
            self.reminder_timer.stop()

    def _remind(self) -> None:
        step = self.progress.step
        if self.announcer is None or step is None:
            return
        self.announcer.say(reminder_lines(step))

    def _check_xp_announcement(self) -> None:
        kind, _ = xp_status(self.char_level, self.area_level)
        if kind != self._last_xp_kind and kind is not None and self.announcer is not None:
            key = "_ueberlevelt" if kind == "ueber" else "_unterlevelt"
            self.announcer.say([(key, GENERIC_LINES[key])])
        self._last_xp_kind = kind

    # -- Anzeige ---------------------------------------------------------------

    def refresh(self) -> None:
        hk = self.settings.hotkeys
        keys = (
            f"{hk.next_step.upper()} erledigt · {hk.prev_step.upper()} zurück · "
            f"{hk.repeat_voice.upper()} Ansage · {hk.say_way.upper()} Weg · {hk.show_map.upper()} Karte · "
            f"{hk.passive_tree.upper()} Passivbaum"
        )
        warning = None
        if not self.tailer or not self.tailer.path.is_file():
            warning = "Client.txt nicht gefunden – bitte in den Einstellungen (⚙) angeben."
        else:
            warning = xp_warning(self.char_level, self.area_level) or step_level_warning(
                self.progress.step, self.char_level
            )
        name = None if self.character == DEFAULT_CHARACTER else self.character
        self.overlay.show_progress(
            self.progress, self.char_level, name, keys, warning, self.settings.build_style
        )
        if self.tree_window.isVisible():
            self.refresh_tree()
        if self.map_window.isVisible():
            self.refresh_map()
        self.overlay.btn_map.setEnabled(bool(self.map_index and self.map_index.tiles_for(self.progress.step)))

    def refresh_map(self) -> None:
        step = self.progress.step
        zone = step.zone if step else "Kampagne beendet"
        tiles = self.map_index.tiles_for(step) if self.map_index else []
        key = (zone, tuple(t.title for t in tiles))
        if getattr(self, "_map_key", None) == key and self.map_window.tiles:
            return
        self._map_key = key
        pdf = self.settings.speed_guide_pdf
        message = None
        if tiles and not pdf:
            tiles, message = [], "Unter ⚙ die PDF 'All things POE2 – Campaign Speedrun Tips' angeben, dann erscheinen hier die Karten."
        elif tiles and not self.map_renderer.open(pdf):
            tiles, message = [], self.map_renderer.error
        elif tiles:
            title, pages = self.map_renderer.info()
            message = self.map_index.check_document(title, pages)
        self.map_window.show_tiles(zone, tiles, message)

    def refresh_tree(self) -> None:
        if not self.tree or not self.build:
            self.tree_window.update_plan(None, [], None, 0, 0, {}, {}, {}, [], "")
            if self.build_error:
                self.tree_window.info.setText(self.build_error)
            return
        points, src = self.points_available()
        pos = position_in_plan(self.plan, points)
        attr, notes, ws = {}, {}, {}
        for sp in self.build.specs:
            attr.update(sp.attribute_choice)
            notes.update(sp.notes)
            ws.update(sp.weapon_set_nodes)
        self.tree_window.update_plan(
            self.tree, self.plan, self.start_node, pos, points, attr, notes, ws, self.asc_order, src
        )

    # -- Einstellungen & Speichern ------------------------------------------------

    def open_settings(self) -> None:
        old_code = (self.settings.build_code, self.settings.use_all_specs)
        old_log = self.settings.client_log
        old_route = self.settings.route_file
        dlg = SettingsDialog(self.settings, self.route)
        if dlg.exec() != SettingsDialog.Accepted:
            return
        s = self.settings
        if dlg.reset_requested:
            self.progress.reset()
            s.passive_offset.pop(self.character, None)
        if s.route_file != old_route:
            self.route = self._load_route()
            self.progress = self._progress_for(self.character)
        if s.client_log != old_log:
            self.tailer = LogTailer(s.client_log) if s.client_log else None
        # Overlay neu aufbauen (Fensterflags lassen sich nur so sicher ändern)
        self.overlay.hide()
        self.overlay.deleteLater()
        self.overlay = GuideOverlay(s.overlay_width, s.font_size, s.overlay_opacity, s.click_through)
        self.overlay.move(s.overlay_x, s.overlay_y)
        self.overlay.next_clicked.connect(lambda: self.on_hotkey("next_step"))
        self.overlay.prev_clicked.connect(lambda: self.on_hotkey("prev_step"))
        self.overlay.settings_clicked.connect(self.open_settings)
        self.overlay.map_clicked.connect(lambda: self.on_hotkey("show_map"))
        self.overlay.moved.connect(self._overlay_moved)
        self.overlay.show()
        self._start_hotkeys()
        self._create_announcer()
        self._restart_reminder()
        self._map_key = None
        if (s.build_code, s.use_all_specs) != old_code:
            if s.build_code:
                self.tree_window.info.setText("Build wird geladen …")
                self.load_build_async()
            else:
                self.tree, self.build, self.plan = None, None, []
        self.save()
        self.refresh()

    def _overlay_moved(self, x: int, y: int) -> None:
        self.settings.overlay_x, self.settings.overlay_y = x, y
        self.schedule_save()

    def _map_moved(self, x: int, y: int, w: int, h: int) -> None:
        s = self.settings
        s.map_x, s.map_y, s.map_width, s.map_height = x, y, w, h
        self.schedule_save()

    def _tree_moved(self, x: int, y: int, w: int, h: int) -> None:
        s = self.settings
        s.tree_x, s.tree_y, s.tree_width, s.tree_height = x, y, w, h
        self.schedule_save()

    def schedule_save(self) -> None:
        self.save_timer.start(1500)

    def save(self) -> None:
        self.settings.progress[self.character] = self.progress.to_dict()
        self.settings.last_character = self.character
        try:
            self.settings.save()
        except OSError:
            log.exception("Speichern fehlgeschlagen")

    # -- Updates ------------------------------------------------------------------

    def check_updates(self, manual: bool = True) -> None:
        token = self.settings.github_token.strip() or None

        def work():
            try:
                self.update_result.emit(updater.fetch_latest(token), manual)
            except updater.UpdateError as exc:
                self.update_result.emit(exc, manual)

        threading.Thread(target=work, daemon=True).start()

    def _on_update_result(self, result, manual: bool) -> None:
        if isinstance(result, updater.UpdateError):
            log.warning("Update-Prüfung: %s", result)
            if manual:
                QMessageBox.warning(None, "Update", str(result))
            return
        if result is None or not updater.is_newer(result.version):
            if manual:
                QMessageBox.information(None, "Update", f"Du hast die neueste Version ({__version__}).")
            return
        if not manual and result.version == self.settings.skipped_version:
            return
        notes = result.notes[:800] + ("…" if len(result.notes) > 800 else "")
        box = QMessageBox()
        box.setWindowFlag(Qt.WindowStaysOnTopHint)
        box.setWindowTitle("Update verfügbar")
        box.setText(f"Version {result.version} ist verfügbar (installiert: {__version__}).")
        box.setInformativeText(notes or "Jetzt aktualisieren?")
        yes = box.addButton("Jetzt aktualisieren", QMessageBox.AcceptRole)
        skip = box.addButton("Diese Version überspringen", QMessageBox.RejectRole)
        box.addButton("Später", QMessageBox.RejectRole)
        box.exec()
        if box.clickedButton() is skip:
            self.settings.skipped_version = result.version
            self.schedule_save()
            return
        if box.clickedButton() is not yes:
            return
        if not updater.can_self_update():
            QMessageBox.information(None, "Update", "Aus dem Quellcode gestartet: bitte 'git pull' ausführen.")
            return
        token = self.settings.github_token.strip() or None
        self.tray.showMessage("PoE2 Leveling Guide", f"Lade Version {result.version} …")

        def work():
            try:
                self.update_downloaded.emit(updater.download(result, token))
            except updater.UpdateError as exc:
                self.update_downloaded.emit(exc)

        threading.Thread(target=work, daemon=True).start()

    def _on_update_downloaded(self, result) -> None:
        if isinstance(result, updater.UpdateError):
            QMessageBox.warning(None, "Update", str(result))
            return
        try:
            updater.apply_update(result)
        except (updater.UpdateError, OSError) as exc:
            QMessageBox.warning(None, "Update", str(exc))
            return
        log.info("Update wird installiert, Neustart …")
        self.quit()

    # -- Tray -------------------------------------------------------------------

    def _setup_tray(self) -> None:
        self.tray = QSystemTrayIcon(make_icon(), self)
        menu = QMenu()
        for text, fn in (
            ("Overlay ein/aus", lambda: self.on_hotkey("toggle_overlay")),
            ("Passivbaum", lambda: self.on_hotkey("passive_tree")),
            ("Ansage wiederholen", lambda: self.on_hotkey("repeat_voice")),
            ("Weg durch die Zone ansagen", lambda: self.on_hotkey("say_way")),
            ("Karte zeigen", lambda: self.on_hotkey("show_map")),
            ("Einstellungen…", self.open_settings),
            ("Nach Updates suchen", lambda: self.check_updates(manual=True)),
            ("Beenden", self.quit),
        ):
            act = QAction(text, menu)
            act.triggered.connect(fn)
            menu.addAction(act)
        self.tray.setContextMenu(menu)
        self.tray.setToolTip(f"PoE2 Leveling Guide {__version__}")
        self.tray.show()
        self._tray_menu = menu

    def quit(self) -> None:
        self.save()
        if self.hotkeys:
            self.hotkeys.stop()
        self.app.quit()


def main() -> int:
    # Testmodus für CI: Austausch der EXE ausführen, ohne Fenster
    if len(sys.argv) >= 3 and sys.argv[1] == "--selftest-apply-update":
        updater.apply_update(sys.argv[2])
        return 0

    try:  # Startmarke (für den Update-Test in CI und zur Fehlersuche)
        (app_dir() / "last_start.txt").write_text(f"{__version__} {os.getpid()}\n", encoding="utf-8")
    except OSError:
        pass
    logging.basicConfig(
        filename=str(app_dir() / "log.txt"),
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        encoding="utf-8",
    )
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    app.setApplicationName("PoE2 Leveling Guide")
    app.setWindowIcon(make_icon())
    controller = Controller(app)
    app.aboutToQuit.connect(controller.save)
    log.info("Version %s gestartet", __version__)
    if "--update-failed" in sys.argv:
        QMessageBox.warning(
            None,
            "Update fehlgeschlagen",
            "Die neue Version konnte nicht installiert werden – Windows hat die EXE gesperrt.\n\n"
            f"{updater.last_update_result() or ''}\n\n"
            "Liegt die EXE unter 'C:\\Programme', bitte in einen eigenen Ordner verschieben "
            "(z. B. Dokumente\\PoE2Guide). Sonst die neue EXE von der GitHub-Release-Seite laden.",
        )
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
