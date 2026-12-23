"""Start PIPEMEMORY on this computer and open it in the browser.

The first free port is used: 8000 when free, otherwise 8010, 8011, and so on.
Set PIPEMEMORY_PORT to ask for a port, or PIPEMEMORY_NO_BROWSER=1 to skip
opening the browser. If it is run with system Python before setup, it creates
the private .venv folder and installs the needed packages first.
"""
from __future__ import annotations

import os
import socket
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def port_is_free(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind(("127.0.0.1", port))
            return True
        except OSError:
            return False


def _requested_port(warn: bool = True) -> int:
    raw = os.environ.get("PIPEMEMORY_PORT", "8000")
    try:
        return int(raw)
    except (TypeError, ValueError):
        if warn:
            print(
                "PIPEMEMORY_PORT must be a whole number from 1024 to 65535. "
                "Using the default port 8000.",
                flush=True,
            )
        return 8000


def choose_port() -> int:
    first = _requested_port()
    candidates = [first] + [8010 + i for i in range(90)] + [8000 + i for i in range(1, 10)]
    for port in dict.fromkeys(candidates):
        if 1024 <= port <= 65535 and port_is_free(port):
            return port
    raise SystemExit("No free port was found. Close some programs and try again.")


def open_browser_when_ready(port: int, url: str) -> None:
    for _ in range(120):
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.3):
                pass
            break
        except OSError:
            time.sleep(0.25)
    try:
        webbrowser.open(url)
    except Exception:
        pass


def _has_runtime() -> bool:
    try:
        import fastapi  # noqa: F401
        import numpy  # noqa: F401
        import scipy  # noqa: F401
        import uvicorn  # noqa: F401
    except ImportError:
        return False
    return True


def _venv_python() -> Path:
    if os.name == "nt":
        return ROOT / ".venv" / "Scripts" / "python.exe"
    return ROOT / ".venv" / "bin" / "python"


def _bootstrap() -> None:
    if os.environ.get("PIPEMEMORY_BOOTSTRAPPED") == "1":
        raise SystemExit("PIPEMEMORY setup did not finish. Check your internet connection and run the Start file again.")
    print("First start: setting up PIPEMEMORY. This needs internet once.")
    print("Please wait. This can take a few minutes.", flush=True)
    venv_python = _venv_python()
    try:
        if not venv_python.exists():
            subprocess.run([sys.executable, "-m", "venv", str(ROOT / ".venv")], check=True)
        subprocess.run(
            [str(venv_python), "-m", "pip", "install", "--disable-pip-version-check",
             "-r", str(ROOT / "lab_kit" / "requirements-run.txt")],
            check=True,
        )
    except (subprocess.CalledProcessError, OSError):
        raise SystemExit("PIPEMEMORY setup failed. Check your internet connection and run the Start file again.")
    env = dict(os.environ)
    env["PIPEMEMORY_BOOTSTRAPPED"] = "1"
    os.execve(str(venv_python), [str(venv_python), str(Path(__file__).resolve()), *sys.argv[1:]], env)


def main() -> int:
    if not _has_runtime():
        _bootstrap()
    import uvicorn
    requested_port = _requested_port(warn=False)
    port = choose_port()
    url = f"http://127.0.0.1:{port}/app"
    print("=" * 60)
    print("PIPEMEMORY is starting. Keep this window open while you use it.")
    print(f"Open this address in your browser: {url}")
    if port != 8000:
        if requested_port == 8000:
            print(f"Port 8000 is busy, so this copy uses port {port}.")
        else:
            print(f"Using port {port}.")
    print("To stop PIPEMEMORY, close this window.")
    print("=" * 60, flush=True)
    if os.environ.get("PIPEMEMORY_NO_BROWSER") != "1":
        threading.Thread(target=open_browser_when_ready, args=(port, url), daemon=True).start()
    os.chdir(ROOT)
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    uvicorn.run("app:app", host="127.0.0.1", port=port, log_level="warning")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
