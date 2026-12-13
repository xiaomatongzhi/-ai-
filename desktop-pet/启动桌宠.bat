@echo off
setlocal
cd /d "%~dp0"
python -c "import PyQt6" >nul 2>nul
if errorlevel 1 (
  echo Installing PyQt6, first run may take a minute...
  python -m pip install PyQt6
)
set "PY=pythonw"
where pythonw >nul 2>nul || set "PY=python"
start "" %PY% "%~dp0desktop_pet.py"