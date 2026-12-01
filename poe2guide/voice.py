"""Sprachausgabe: eigene Sprachdateien, sonst die Windows-Stimme (über Qt)."""

from __future__ import annotations

import logging
from pathlib import Path

from PySide6.QtCore import QLocale, QObject, QUrl

from .announce import find_audio

log = logging.getLogger("poe2guide.voice")

try:
    from PySide6.QtTextToSpeech import QTextToSpeech
except Exception:  # pragma: no cover - Modul fehlt in manchen Installationen
    QTextToSpeech = None

try:
    from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
except Exception:  # pragma: no cover
    QMediaPlayer = None
    QAudioOutput = None


class Announcer(QObject):
    """Spielt Ansagen nacheinander ab.

    Für jeden Teil (Schlüssel, Text) wird zuerst im Sprachordner nach einer
    Datei ``<Schlüssel>.mp3/.wav/.ogg`` gesucht. Fehlt sie, liest die
    eingebaute Stimme den Text vor.
    """

    def __init__(self, voice_dir: str | None, volume: float = 0.9, rate: float = 0.0, voice_name: str = ""):
        super().__init__()
        self.voice_dir = voice_dir
        self.enabled = True
        self._queue: list[tuple[str, str]] = []
        self._busy = False
        self._tts_started = False

        self.tts = None
        if QTextToSpeech is not None:
            try:
                self.tts = QTextToSpeech(self)
                self._pick_voice(voice_name)
                self.tts.setVolume(volume)
                self.tts.setRate(rate)
                self.tts.stateChanged.connect(self._tts_state)
            except Exception:  # noqa: BLE001
                log.exception("Sprachausgabe nicht verfügbar")
                self.tts = None

        self.player = None
        if QMediaPlayer is not None:
            self.player = QMediaPlayer(self)
            self.audio = QAudioOutput(self)
            self.audio.setVolume(volume)
            self.player.setAudioOutput(self.audio)
            self.player.mediaStatusChanged.connect(self._media_status)

    def _pick_voice(self, voice_name: str) -> None:
        de = [v for v in self.tts.availableVoices() if v.locale().language() == QLocale.German]
        if not de:
            for loc in self.tts.availableLocales():
                if loc.language() == QLocale.German:
                    self.tts.setLocale(loc)
                    de = list(self.tts.availableVoices())
                    break
        candidates = de or list(self.tts.availableVoices())
        if voice_name:
            for v in candidates:
                if voice_name.lower() in v.name().lower():
                    self.tts.setVoice(v)
                    return
        if de:
            self.tts.setVoice(de[0])

    def voice_names(self) -> list[str]:
        return [v.name() for v in self.tts.availableVoices()] if self.tts else []

    # -- Abspielen -------------------------------------------------------------

    def say(self, lines: list[tuple[str, str]], interrupt: bool = False) -> None:
        if not self.enabled or not lines:
            return
        if interrupt:
            self.stop()
        self._queue.extend(lines)
        if not self._busy:
            self._next()

    def stop(self) -> None:
        self._queue.clear()
        self._busy = False
        if self.tts is not None:
            self.tts.stop()
        if self.player is not None:
            self.player.stop()

    def _next(self) -> None:
        if not self._queue:
            self._busy = False
            return
        key, text = self._queue.pop(0)
        self._busy = True
        path = find_audio(self.voice_dir, key)
        if path is not None and self.player is not None:
            self.player.setSource(QUrl.fromLocalFile(str(Path(path).resolve())))
            self.player.play()
        elif self.tts is not None:
            self._tts_started = False
            self.tts.say(text)
        else:
            self._busy = False
            self._next()

    def _tts_state(self, state) -> None:
        # Ein "Ready" nach stop() darf die neue Ansage nicht überspringen:
        # weiter geht es erst, wenn die aktuelle Zeile wirklich gesprochen wurde.
        if state == QTextToSpeech.State.Speaking:
            self._tts_started = True
        elif self._busy and state == QTextToSpeech.State.Ready and self._tts_started:
            self._tts_started = False
            self._next()

    def _media_status(self, status) -> None:
        if self._busy and status in (QMediaPlayer.MediaStatus.EndOfMedia, QMediaPlayer.MediaStatus.InvalidMedia):
            self._next()
