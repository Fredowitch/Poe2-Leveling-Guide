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


def updater_script(new_exe: Path, current_exe: Path, pid: int) -> str:
    """Batch-Skript: wartet, bis das Tool beendet ist, tauscht die EXE, startet neu."""
    return (
        "@echo off\r\n"
        ":wait\r\n"
        f'tasklist /FI "PID eq {pid}" 2>nul | find "{pid}" >nul && (timeout /t 1 /nobreak >nul & goto wait)\r\n'
        f'move /Y "{new_exe}" "{current_exe}" >nul\r\n'
        f'start "" "{current_exe}"\r\n'
        '(goto) 2>nul & del "%~f0"\r\n'
    )


def apply_update(new_exe: Path) -> None:
    """Startet den Austausch. Danach muss sich das Programm beenden."""
    if not can_self_update():
        raise UpdateError("Selbst-Update geht nur mit der EXE. Aus dem Quellcode: 'git pull'.")
    current = Path(sys.executable).resolve()
    script = Path(tempfile.gettempdir()) / "poe2guide_update.bat"
    # cmd liest .bat-Dateien in der OEM-Codepage (wichtig bei Umlauten im Pfad)
    script.write_text(updater_script(new_exe, current, os.getpid()), encoding="oem", errors="replace")
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "DETACHED_PROCESS", 0)
    subprocess.Popen(["cmd", "/c", str(script)], creationflags=flags, close_fds=True)
