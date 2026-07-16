@echo off
REM TabScribe launcher for Windows.
setlocal
cd /d "%~dp0"

set "PY="
where py >nul 2>nul && (py -3 -c "import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)" >nul 2>nul && set "PY=py -3")
if not defined PY (
  where python >nul 2>nul && (python -c "import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)" >nul 2>nul && set "PY=python")
)
if not defined PY (
  echo [TabScribe] Python 3.10+ not found.
  echo   Download it from https://www.python.org/downloads/windows/
  echo   IMPORTANT: tick "Add python.exe to PATH" in the installer.
  echo.
  echo   Opening the download page for you...
  start https://www.python.org/downloads/windows/
  pause
  exit /b 1
)

%PY% bootstrap.py %*
if errorlevel 1 pause
endlocal
