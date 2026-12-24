@echo off
setlocal
cd /d "%~dp0.."
if exist ".venv\Scripts\python.exe" goto run
set "PY="
where py >nul 2>nul
if not errorlevel 1 (
  py -3.12 --version >nul 2>nul
  if not errorlevel 1 set "PY=py -3.12"
)
if not defined PY (
  where python >nul 2>nul
  if errorlevel 1 goto nopython
  python -c "import sys; raise SystemExit(0 if sys.version_info[:2] == (3, 12) else 1)" >nul 2>nul
  if errorlevel 1 goto wrongpython
  set "PY=python"
)
echo First start: setting up PIPEMEMORY. This needs internet once.
echo Please wait. This can take a few minutes.
%PY% -m venv .venv
if errorlevel 1 goto setupfail
".venv\Scripts\python.exe" -m pip install --upgrade pip
".venv\Scripts\python.exe" -m pip install -r lab_kit\requirements-run.txt
if errorlevel 1 goto setupfail
:run
".venv\Scripts\python.exe" lab_kit\run_local.py
if errorlevel 1 pause
exit /b 0
:nopython
echo Python 3.12 is not installed.
echo Install Python 3.12 from https://www.python.org/downloads/ and run this file again.
pause
exit /b 1
:wrongpython
echo Python 3.12 is needed.
echo Install Python 3.12 from https://www.python.org/downloads/ and run this file again.
pause
exit /b 1
:setupfail
echo Setup failed. Check your internet connection and try again.
pause
exit /b 1
