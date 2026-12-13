@echo off
setlocal
cd /d "%~dp0"
set PYTHONUTF8=1
if not exist ".venv\Scripts\python.exe" goto failed
".venv\Scripts\python.exe" voice_design.py --open
if not errorlevel 1 exit /b 0
:failed
start "" "docs\startup.html"
exit /b 1
