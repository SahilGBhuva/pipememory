# Bug fixes — PR #14

Base branch: `freebuff/noise-case-study` at `0ea968e`. Working branch: `freebuff/real-data-safety-fixes`.
App version stays 0.2. No tool figure, limit, default or file format was changed. No figure printed by the app was changed.

`~/PersonalBrain` is missing (`~/PersonalBrain/06-System/System-Map.md` does not exist), so no vault notes were read or written.

## Fixes and tests

1. **Old saved case name survives starting fresh or loading new data (`web/js/app.js`).**
   Set `S.caseFileName = null` in the fresh/new-data paths: `startFreshCustom()`, `trySampleCase()`, `resetSampleCase()`, `loadEpaFig2bExample()`, `importCsvText()` (used by the custom CSV and custom example), the successful Field file load, and the Field reset-to-defaults action. A later run can no longer show the compare line or report name from an older saved case.
   - Test: `tests/test_bug_fixes.py::test_fresh_and_new_data_loaders_clear_old_saved_case_name`.

2. **Failed saved-case storage write looked like a save (`web/js/cases_import.js`, `web/js/app.js`).**
   `persistSaved()` now returns the `writeSavedCases()` result. Add, note edit and import paths keep the case in memory, show the clear error line and do not report success. The line says: `Browser storage failed. The case is still in memory and can be saved as a case file. Try again.` The case card and its `SAVE CASE FILE` button stay available. The header Save case path no longer shows `Case saved: <name>` or closes as a success when the saved-case list write fails.
   - Test: `tests/test_bug_fixes.py::test_failed_saved_case_storage_shows_memory_and_case_file_message`.

3. **Self-check failure line asked for a version it then hid (`web/js/selfcheck.js`, `web/selfcheck.html`, `app.py`).**
   The `/selfcheck` page now carries the app version from the single server-side source (`S.APP_VERSION`) as `data-version`. If `/api/selfcheck` cannot run, the failure line shows that version (`Send back the app version 0.2...`) and the footer shows `PIPEMEMORY version 0.2` instead of dropping it.
   - Test: `tests/test_bug_fixes.py::test_selfcheck_failure_line_shows_app_version`.

4. **Non-numeric `PIPEMEMORY_PORT` crashed the start script (`lab_kit/run_local.py`).**
   `_requested_port()` catches `TypeError`/`ValueError`, prints `PIPEMEMORY_PORT must be a whole number from 1024 to 65535. Using the default port 8000.` and returns 8000. Both `choose_port()` and `main()` use it, so the script continues normally with the default port (or the existing next-free-port fallback).
   - Test: `tests/test_bug_fixes.py::test_bad_port_env_prints_clear_line_and_uses_default`.

5. **Stale test counts and JS scope in the real-data result (`scripts/real_data_check.py`, `results/real_data_check.md`, `results/real_data_check.json`).**
   Removed the hardcoded `322 passed ...` and `app.js and cinema.js` values. `run_test_check()` runs the full suite and writes the parsed real counts and time, or `Not run` if pytest could not run. `run_js_check()` runs `node --check` on every `web/js/*.js` file and writes the real file scope, or `Not run` if Node or the JS files are unavailable. The report fields now hold the measured result: `557 passed, 2 xfailed, 1 warning (226.90 s)` and all 30 JS files. Other report figures were left unchanged (the report's existing update note records the later flow-blocking change).
   - Test: `tests/test_bug_fixes.py::test_real_data_check_writes_real_test_counts_and_js_scope_or_not_run`.

## Checks

- Full suite: `.venv/bin/python -m pytest -q` -> **557 passed, 2 xfailed, 1 warning**.
- Doc guard tests: `.venv/bin/python -m pytest tests/test_offline.py tests/test_whats_new.py -q` -> **14 passed, 1 warning**.
