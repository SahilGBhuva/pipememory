#!/bin/bash
cd "$(dirname "$0")"

if ! command -v python3 >/dev/null 2>&1; then
  echo "Python 3 is not installed. Install it from python.org, then run this file again."
  read -r -p "Press Enter to close..."
  exit 1
fi

if [ ! -d .venv ]; then
  python3 -m venv .venv
  if [ $? -ne 0 ]; then
    echo "Could not install the needed packages. Check your internet connection and try again."
    read -r -p "Press Enter to close..."
    exit 1
  fi
fi

if [ ! -f .venv/.installed ]; then
  .venv/bin/python -m pip install -r requirements.txt
  if [ $? -ne 0 ]; then
    echo "Could not install the needed packages. Check your internet connection and try again."
    read -r -p "Press Enter to close..."
    exit 1
  fi
  .venv/bin/python -m pip install uvicorn
  if [ $? -ne 0 ]; then
    echo "Could not install the needed packages. Check your internet connection and try again."
    read -r -p "Press Enter to close..."
    exit 1
  fi
  touch .venv/.installed
fi

PORT=8000
while ! .venv/bin/python -c "import socket,sys; s=socket.socket(); s.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
try:
    s.bind(('127.0.0.1',$PORT)); s.close()
except OSError:
    sys.exit(1)"; do
  PORT=$((PORT + 1))
done
if [ "$PORT" -ne 8000 ]; then
  echo "Using port $PORT."
fi

.venv/bin/python -m uvicorn app:app --host 127.0.0.1 --port "$PORT" &
SERVER_PID=$!

for _ in $(seq 1 50); do
  if .venv/bin/python -c "import urllib.request,sys; urllib.request.urlopen('http://127.0.0.1:$PORT/app')" >/dev/null 2>&1; then
    break
  fi
  sleep 0.2
done

if command -v open >/dev/null 2>&1; then
  open "http://127.0.0.1:$PORT/app"
elif command -v xdg-open >/dev/null 2>&1; then
  xdg-open "http://127.0.0.1:$PORT/app" >/dev/null 2>&1
fi

echo "PipeMemory is running. Close this window to stop it."

wait "$SERVER_PID"