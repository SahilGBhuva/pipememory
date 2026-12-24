# Start files

- Added `START PipeMemory.command` (Mac) and `START PipeMemory.bat` (Windows) at the project top.
- Checked on this Linux machine: removed `.venv`, ran the Mac file, and it created `.venv`, installed from `requirements.txt`, installed `uvicorn`, started the server, and the `/app` page returned HTTP 200. The ready line `PipeMemory is running. Close this window to stop it.` printed. A second run skipped the install and started in about 2 s.
- The Windows `.bat` was checked by reading it: every command used exists on Windows (`cd`, `python`, `python3`, `venv`, `pip`, `socket`, `start`, `del`, `pause`, `echo`).
- Full suite: 574 passed, 2 xfailed, 1 warning.

Steps a person must check by hand:
- Double-click `START PipeMemory.command` on a Mac and `START PipeMemory.bat` on Windows.
- Confirm the browser opens at the right page.
- Confirm the install-failure and missing-Python messages show and the window stays open.
- Confirm a busy port moves to the next free port and prints `Using port <n>.`