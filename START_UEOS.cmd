@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\ueos.exe" (
  echo Install UEOS first: python -m venv .venv ^& .venv\Scripts\python -m pip install -e .[dev]
  exit /b 2
)
echo Open http://127.0.0.1:8765 in your browser.
".venv\Scripts\ueos.exe" serve
