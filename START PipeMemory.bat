@echo off
cd /d "%~dp0"

python --version >nul 2>&1
if errorlevel 1 (
  python3 --version >nul 2>&1
  if errorlevel 1 (
    echo Python 3 is not installed. Install it from python.org, then run this file again.
    pause
    exit /b 1
  )
  set "PY=python3"
) else (
  set "PY=python"
)

if not exist .venv (
  %PY% -m venv .venv
  if errorlevel 1 (
    echo Could not install the needed packages. Check your internet connection and try again.
    pause
    exit /b 1
  )
)

if not exist .venv\.installed (
  .venv\Scripts\python -m pip install -r requirements.txt
  if errorlevel 1 (
    echo Could not install the needed packages. Check your internet connection and try again.
    pause
    exit /b 1
  )
  .venv\Scripts\python -m pip install uvicorn
  if errorlevel 1 (
    echo Could not install the needed packages. Check your internet connection and try again.
    pause
    exit /b 1
  )
  echo. > .venv\.installed
)

.venv\Scripts\python -c "import socket; p=8000
while True:
    try:
        s=socket.socket(); s.bind(('127.0.0.1', p)); s.close(); break
    except OSError:
        p += 1
print(p)" > .port.tmp
set /p PORT=<.port.tmp
del .port.tmp
if not "%PORT%"=="8000" echo Using port %PORT%.

start "" /b .venv\Scripts\python -c "import time,webbrowser; time.sleep(2); webbrowser.open('http://127.0.0.1:%PORT%/app')"

echo PipeMemory is running. Close this window to stop it.
.venv\Scripts\python -m uvicorn app:app --host 127.0.0.1 --port %PORT%
pause