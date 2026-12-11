"""Auto-Update über GitHub-Releases.

Beim Start (und über das Tray-Menü) fragt das Tool die neueste Release-Version
ab. Ist sie neuer, wird die EXE heruntergeladen. Ein kleines Hilfsskript
ersetzt danach die laufende EXE und startet sie neu, denn Windows erlaubt
nicht, eine laufende Datei zu überschreiben.

Ist das Repository privat, braucht die Abfrage ein GitHub-Token mit Lesezugriff
(Einstellungen → Update-Token). Bei einem öffentlichen Repository geht es ohne.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path

from . import __version__

REPO = "Fredowitch/Poe2-Leveling-Guide"
ASSET_NAME = "PoE2LevelingGuide.exe"
API = "https://api.github.com"
USER_AGENT = f"poe2-leveling-guide/{__version__}"


class UpdateError(RuntimeError):
    pass


@dataclass
class Release:
    version: str
    tag: str
    notes: str
    asset_api_url: str | None
    asset_size: int = 0


def parse_version(text: str) -> tuple[int, ...]:
    nums = re.findall(r"\d+", text or "")
    return tuple(int(n) for n in nums[:4]) or (0,)


def is_newer(remote: str, local: str = __version__) -> bool:
    return parse_version(remote) > parse_version(local)


def _request(url: str, token: str | None, accept: str = "application/vnd.github+json") -> urllib.request.Request:
    headers = {"User-Agent": USER_AGENT, "Accept": accept, "X-GitHub-Api-Version": "2022-11-28"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return urllib.request.Request(url, headers=headers)


def fetch_latest(token: str | None = None, repo: str = REPO, timeout: float = 10.0) -> Release | None:
    """Neueste Release holen. ``None`` = noch keine Release vorhanden."""
    url = f"{API}/repos/{repo}/releases/latest"
    try:
        with urllib.request.urlopen(_request(url, token), timeout=timeout) as resp:
            data = json.load(resp)
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            if not token:
                raise UpdateError(
                    "Keine Release gefunden. Ist das Repository privat, unter ⚙ ein GitHub-Token eintragen."
                ) from exc
            return None
        if exc.code in (401, 403):
            raise UpdateError("GitHub hat den Zugriff abgelehnt – Token prüfen.") from exc
        raise UpdateError(f"GitHub-Fehler {exc.code}") from exc
    except (urllib.error.URLError, TimeoutError) as exc:
        raise UpdateError("GitHub nicht erreichbar.") from exc

    asset = next((a for a in data.get("assets", []) if a.get("name") == ASSET_NAME), None)
    tag = data.get("tag_name", "")
    return Release(
        version=tag.lstrip("vV"),
        tag=tag,
        notes=(data.get("body") or "").strip(),
        asset_api_url=asset.get("url") if asset else None,
        asset_size=int(asset.get("size", 0)) if asset else 0,
    )


def download(release: Release, token: str | None = None, timeout: float = 120.0) -> Path:
    """Lädt die neue EXE in einen Temp-Ordner und gibt den Pfad zurück."""
    if not release.asset_api_url:
        raise UpdateError("Die Release enthält keine EXE.")
    target = Path(tempfile.gettempdir()) / f"PoE2LevelingGuide-{release.version}.exe"
    req = _request(release.asset_api_url, token, accept="application/octet-stream")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp, open(target, "wb") as fh:
            while chunk := resp.read(1 << 16):
                fh.write(chunk)
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise UpdateError(f"Download fehlgeschlagen: {exc}") from exc
    size = target.stat().st_size
    if size < 1_000_000 or (release.asset_size and size != release.asset_size):
        raise UpdateError("Download unvollständig.")
    return target


def can_self_update() -> bool:
    """Nur die gepackte EXE kann sich selbst ersetzen."""
    return sys.platform == "win32" and bool(getattr(sys, "frozen", False))


def update_log_path() -> Path:
    from .config import app_dir

    return app_dir() / "update.log"


def updater_script(new_exe: Path, current_exe: Path, pid: int, log: Path, tries: int = 90) -> str:
    """Batch-Skript für den Austausch der laufenden EXE.

    Ablauf: warten, bis das Tool beendet ist (höchstens 30 s), dann die EXE
    ersetzen. Solange Windows die Datei noch sperrt, wird der Austausch jede
    Sekunde wiederholt. Danach startet die neue Version. Geht es nach
    ``tries`` Versuchen nicht, startet die alte Version mit ``--update-failed``.
    Gewartet wird mit ``ping``, weil ``timeout`` ohne Konsolenfenster nicht geht.
    """
    return (
        "@echo off\r\n"
        "setlocal\r\n"
        f'set "LOG={log}"\r\n'
        'echo [%date% %time%] Update gestartet >> "%LOG%"\r\n'
        "set /a w=0\r\n"
        ":wait\r\n"
        f'tasklist /FI "PID eq {pid}" /NH 2>nul | find " {pid} " >nul || goto swap\r\n'
        "set /a w+=1\r\n"
        "if %w% geq 30 goto swap\r\n"
        "ping -n 2 127.0.0.1 >nul\r\n"
        "goto wait\r\n"
        ":swap\r\n"
        "set /a n=0\r\n"
        ":retry\r\n"
        f'move /Y "{new_exe}" "{current_exe}" >nul 2>&1\r\n'
        "if not errorlevel 1 goto ok\r\n"
        "set /a n+=1\r\n"
        f"if %n% geq {tries} goto fail\r\n"
        "ping -n 2 127.0.0.1 >nul\r\n"
        "goto retry\r\n"
        ":ok\r\n"
        'echo [%date% %time%] OK: EXE ersetzt nach %n% Wiederholungen >> "%LOG%"\r\n'
        f'start "" "{current_exe}"\r\n'
        "goto end\r\n"
        ":fail\r\n"
        'echo [%date% %time%] FEHLER: EXE konnte nicht ersetzt werden >> "%LOG%"\r\n'
        f'start "" "{current_exe}" --update-failed\r\n'
        ":end\r\n"
        '(goto) 2>nul & del "%~f0"\r\n'
    )


CREATE_NO_WINDOW = 0x08000000
CREATE_NEW_PROCESS_GROUP = 0x00000200
CREATE_BREAKAWAY_FROM_JOB = 0x01000000


def clean_environment(environ: dict[str, str] | None = None, meipass: str | None = None) -> dict[str, str]:
    """Umgebung für den Neustart ohne Spuren der laufenden EXE.

    Eine PyInstaller-EXE gibt Variablen wie ``_PYI_APPLICATION_HOME_DIR`` an
    Kindprozesse weiter. Startet daraus die neue EXE, sucht sie ihre Python-DLL
    im Temp-Ordner der alten – der beim Beenden gelöscht wird
    ("Failed to load Python DLL").
    """
    env = dict(os.environ if environ is None else environ)
    mei = (meipass if meipass is not None else getattr(sys, "_MEIPASS", "")) or ""
    mei_l = mei.lower().rstrip("\\/")
    for key in list(env):
        if key.startswith("_PYI_") or key.startswith("_MEIPASS"):
            del env[key]
        elif mei_l and key.upper() != "PATH" and mei_l in env[key].lower():
            del env[key]
    if mei_l:
        for key in [k for k in env if k.upper() == "PATH"]:
            sep = ";" if (sys.platform == "win32" or ";" in env[key]) else os.pathsep
            env[key] = sep.join(
                p for p in env[key].split(sep) if p and not p.lower().rstrip("\\/").startswith(mei_l)
            )
    env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    return env


def apply_update(new_exe: Path) -> None:
    """Startet den Austausch. Danach muss sich das Programm beenden."""
    if not can_self_update():
        raise UpdateError("Selbst-Update geht nur mit der EXE. Aus dem Quellcode: 'git pull'.")
    current = Path(sys.executable).resolve()
    script = Path(tempfile.gettempdir()) / "poe2guide_update.bat"
    # cmd liest .bat-Dateien in der OEM-Codepage (wichtig bei Umlauten im Pfad)
    script.write_text(
        updater_script(Path(new_exe), current, os.getpid(), update_log_path()), encoding="oem", errors="replace"
    )
    # Unsichtbares Konsolenfenster (kein Aufblitzen) und eigener Prozess, der das
    # Beenden des Tools überlebt – auch wenn Windows es in einen Job gesteckt hat.
    base = CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP
    cmd = [os.environ.get("COMSPEC", "cmd.exe"), "/c", str(script)]
    env = clean_environment()
    try:
        subprocess.Popen(cmd, creationflags=base | CREATE_BREAKAWAY_FROM_JOB, close_fds=True, env=env)
    except OSError:
        subprocess.Popen(cmd, creationflags=base, close_fds=True, env=env)


def last_update_result() -> str | None:
    """Letzte Zeile aus update.log (für die Meldung nach dem Neustart)."""
    try:
        lines = update_log_path().read_text(encoding="oem", errors="replace").strip().splitlines()
    except OSError:
        return None
    return lines[-1] if lines else None
