# Check this copy panel

## What changed

- Added a **Check this copy** button in the **Help** panel header, beside **What is new** and **Close**. The existing header link and `/selfcheck` page are unchanged. Help steps, Report, Export all cases and the print layout are unchanged.
- Added a plain **Check this copy** panel in the same style as **What is new**. Pressing the button opens it over Help and runs the same four fixed cases as `/selfcheck`, one after another, with local requests only. No outside request is made and no new dependency was added.
- `webapp/selfcheck.py` now has `run_case(key)` for one fixed case. `run_selfcheck()` calls it for the four cases in order, so `GET /api/selfcheck` returns exactly the same object as before. A local endpoint `GET /api/selfcheck/case/{key}` returns one case result (unknown key: 404). The check runs through this endpoint.
- Each finished case shows as a row with its name, a short line (answer, expected range, gap) and a **PASS** or **FAIL** badge. While the cases run, the panel shows `Checking...`. When all four finish, the last line shows `4 of 4 passed`, or on a failure `3 of 4 passed. FAIL: one or more cases did not pass.`
- The panel opens with focus on itself, closes with **Close**, Escape or a click outside, and returns focus to the **Check this copy** button. Help stays open behind it. The last line is announced once in the existing `#live-status` live region. The result stays on screen until the panel closes; closing during a run stops the rows and the announcement, and reopening starts a fresh run.
- A failed local read or a case that cannot be computed shows a **FAIL** row and the FAIL last line.
- Added the newest changelog entry so **What is new** shows this change.

## Files

- `webapp/selfcheck.py` — `run_case(key)` shared by `run_selfcheck()` and the panel endpoint.
- `app.py` — `GET /api/selfcheck/case/{key}` local endpoint.
- `web/app.html` — **Check this copy** button in the Help header and the `#check-copy-dlg` dialog.
- `web/js/check_copy.js` — row rendering, summary line, sequential run, open/close, focus and announcement wiring.
- `web/js/app.js` — wires the panel to the local case endpoint and the live region.
- `web/css/app.css` — panel width, row and badge styles, summary line, phone sizing, and Help header wrapping for the third button.
- `CHANGELOG.md` — newest entry for the panel.
- `tests/test_check_copy.py` — new tests.
- `reports/check_this_copy.md` — this report.
- `screenshots/check_this_copy_1280.png`, `screenshots/check_this_copy_390.png` — panel open with results at each width.

## Test result

- New test file: `.venv/bin/python -m pytest -q tests/test_check_copy.py` — 4 passed. Together with the existing panel and live-region tests: `tests/test_check_copy.py tests/test_whats_new.py tests/test_live_region.py` — 8 passed.
- The tests check the Help header button order and local-only panel, that the per-case endpoint returns the same entries as `/api/selfcheck` and leaves the `/api/selfcheck` keys unchanged, the FAIL entry when a case cannot be computed, and (in Node with a small fake DOM) that the panel shows `Checking...` during a run, runs one case at a time, shows four rows with names, short lines and PASS, shows `4 of 4 passed`, announces the last line once, returns focus on Escape and Close, stops updating after close, and shows a clear FAIL row and FAIL line when one case is made to fail.
- Full suite: `.venv/bin/python -m pytest -q` — 442 passed, 2 xfailed, 1 warning (exit 0).
- Doc guard (`tests/test_offline.py` install-note and no-hard-count checks) — 2 passed, 5 deselected, 1 warning (exit 0).
- `node --check web/js/check_copy.js` and `node --check web/js/app.js` — pass.

## Browser check

Checked on the local app at 390 × 900 and 1280 × 900 with headless Chromium:

- Help opens with **Check this copy**, **What is new** and **Close** inside the header at both widths (at 390 the buttons sit on a second header row).
- **Check this copy** opens `#check-copy-dlg`, focus moves to the dialog, `Checking...` shows while the cases run, and Help stays open behind it.
- Four rows appear, each with a name, short line and **PASS** badge; the last line reads `4 of 4 passed`.
- The live region changes once to `4 of 4 passed`; no line is announced while running or after closing.
- Escape closes the panel, Help stays open, focus returns to `#btn-check-copy`, and the result stays until close; **Close** also returns focus. Reopening shows `Checking...` with no old rows, and closing during the run stops further rows and announcements.
- `document.documentElement.scrollWidth` equals the viewport width (390 / 1280); no panel content overflows the dialog or rows.
- Requests go only to the local app (four `/api/selfcheck/case/` calls per full run); zero requests outside `http://127.0.0.1:8043/`; zero page errors or console errors.

## Pictures

- `screenshots/check_this_copy_1280.png` — Check this copy panel open over Help at 1280 px with four PASS rows and `4 of 4 passed`.
- `screenshots/check_this_copy_390.png` — Check this copy panel open over Help at 390 px with four PASS rows and `4 of 4 passed`.

## Vault

`~/PersonalBrain` is not available in this environment, so no vault notes were written.
