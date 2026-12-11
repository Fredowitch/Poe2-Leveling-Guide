from pathlib import Path

from poe2guide import __version__
from poe2guide.updater import is_newer, parse_version, updater_script


def test_versions():
    assert parse_version("v0.10.2") == (0, 10, 2)
    assert is_newer("0.10.0", "0.9.9")
    assert not is_newer("0.3.0", "0.3.0")
    assert not is_newer(__version__)


def test_script_waits_retries_swaps_and_restarts():
    s = updater_script(Path(r"C:\Temp\neu.exe"), Path(r"C:\Spiele\Guide.exe"), 1234, Path(r"C:\L\update.log"))
    assert 'PID eq 1234' in s
    assert r'move /Y "C:\Temp\neu.exe" "C:\Spiele\Guide.exe"' in s
    assert "goto retry" in s and "if not errorlevel 1 goto ok" in s
    assert r'start "" "C:\Spiele\Guide.exe"' in s
    assert r'start "" "C:\Spiele\Guide.exe" --update-failed' in s
    assert "timeout" not in s          # geht ohne Konsole nicht
    assert "\r\n" in s
