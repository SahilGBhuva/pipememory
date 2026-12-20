#!/bin/bash
cd "$(dirname "$0")/.." || exit 1
if [ ! -x ".venv/bin/python" ]; then
  if command -v python3.12 >/dev/null 2>&1; then
    PYBIN="python3.12"
  elif command -v python3 >/dev/null 2>&1; then
    PYBIN="python3"
  else
    PYBIN=""
  fi
  if [ -z "$PYBIN" ] || ! "$PYBIN" -c 'import sys; raise SystemExit(0 if sys.version_info[:2] == (3, 12) else 1)' >/dev/null 2>&1; then
    MSG="Python 3.12 is needed.\n\nInstall Python 3.12 from https://www.python.org/downloads/\nthen open Start PIPEMEMORY again."
    osascript -e "display alert \"PIPEMEMORY\" message \"$MSG\"" >/dev/null 2>&1 || printf "%b\n" "$MSG"
    exit 1
  fi
  echo "First start: setting up PIPEMEMORY. This needs internet once."
  echo "Please wait. This can take a few minutes."
  "$PYBIN" -m venv .venv || { echo "Setup failed. Check your internet connection and try again."; read -r -p "Press Return to close." _; exit 1; }
  ".venv/bin/python" -m pip install --upgrade pip
  ".venv/bin/python" -m pip install -r lab_kit/requirements-run.txt || { echo "Setup failed. Check your internet connection and try again."; read -r -p "Press Return to close." _; exit 1; }
fi
".venv/bin/python" lab_kit/run_local.py
status=$?
if [ $status -ne 0 ]; then read -r -p "Press Return to close." _; fi
exit $status
