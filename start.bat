@echo off
REM Startet den Guide aus dem Quellcode (Python 3.11+ nötig).
cd /d "%~dp0"
if not exist .venv (
  py -3 -m venv .venv
  .venv\Scripts\python -m pip install -r requirements.txt
)
start "" .venv\Scripts\pythonw.exe run.py
