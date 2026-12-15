@echo off
setlocal
cd /d "%~dp0"
set PYTHONUTF8=1
set "VDS_TARGET=gfx1151"
if /i "%~1"=="gfx1152" (
  set "VDS_TARGET=gfx1152"
  shift
)
if not "%~1"=="" if /i not "%~1"=="--check" (
  echo Usage: setup.bat [gfx1152] [--check]
  exit /b 1
)
echo Voice Design Studio - Windows x64 / %VDS_TARGET%
echo This installs Python packages in .venv. No model or driver will be downloaded.
where uv >nul 2>&1
if errorlevel 1 goto failed
if not exist ".venv\Scripts\python.exe" (
  uv venv --python 3.12 .venv
  if errorlevel 1 goto failed
)
".venv\Scripts\python.exe" -c "import sys; sys.exit(sys.version_info[:2] != (3,12))"
if errorlevel 1 goto failed
uv pip install --python .venv\Scripts\python.exe --index https://stable.repo.amd.com/rocm/whl-next/ -r requirements\windows-%VDS_TARGET%.txt
if errorlevel 1 goto failed
uv pip check --python .venv\Scripts\python.exe
if errorlevel 1 goto failed
echo Checking AMD GPU and bundled QTT acceleration ^(default: auto^)
".venv\Scripts\python.exe" -m studio.doctor
if errorlevel 1 goto failed
if /i "%~1"=="--check" exit /b 0
call voice_design.bat
exit /b %errorlevel%
:failed
echo Setup did not complete. See docs\startup.html for recovery steps.
if /i "%~1"=="--check" exit /b 1
start "" "docs\startup.html"
pause
exit /b 1
