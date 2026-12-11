from pathlib import Path

from poe2guide import __version__
from poe2guide.updater import clean_environment, is_newer, parse_version, updater_script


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


def test_clean_environment_removes_pyinstaller_traces():
    mei = r"C:\Users\f\AppData\Local\Temp\_MEI12345"
    env = {
        "_PYI_APPLICATION_HOME_DIR": mei,
        "_PYI_ARCHIVE_FILE": r"C:\Spiele\Guide.exe",
        "_MEIPASS2": mei,
        "QT_PLUGIN_PATH": mei + r"\PySide6\plugins",
        "PATH": mei + r";C:\Windows;" + mei + r"\PySide6",
        "APPDATA": r"C:\Users\f\AppData\Roaming",
    }
    out = clean_environment(env, mei)
    assert not any(k.startswith(("_PYI_", "_MEIPASS")) for k in out)
    assert "QT_PLUGIN_PATH" not in out
    assert out["PATH"] == r"C:\Windows"
    assert out["APPDATA"] == env["APPDATA"]
    assert out["PYINSTALLER_RESET_ENVIRONMENT"] == "1"
