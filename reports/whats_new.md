# What is new panel

## What changed

- Added a small **What is new** button in the **Help** panel header, beside **Close**. Help steps, Report, Export all cases and the print layout are unchanged.
- Added a plain **What is new** panel in the same style as the Help steps. It reads the top section of the app's own local `CHANGELOG.md` through `GET /api/whats-new` (`webapp/whats_new.py`); no outside request is made. Markdown markers are removed and each part is added as plain text.
- The panel opens with focus on itself, announces `What is new panel opened.` once in the existing `#live-status` live region, closes with **Close** or Escape (or a click outside), and returns focus to the **What is new** button. Help stays open behind it.
- A missing, empty or unreadable changelog, or a failed local read, shows one short line: `No change list in this copy.` No error or toast appears.
- Added the newest changelog section (`## In-app change list`) at the top of `CHANGELOG.md` so the panel shows this change.
- No new dependency; the panel script (`web/js/whats_new.js`) is local.

## Files

- `webapp/whats_new.py` — reads the first `##` section of `CHANGELOG.md` and returns plain text blocks.
- `app.py` — `GET /api/whats-new` local endpoint.
- `web/app.html` — **What is new** button in the Help header and the `#whats-new-dlg` dialog.
- `web/js/whats_new.js` — panel model, rendering, open/close, focus and announcement wiring.
- `web/js/app.js` — wires the panel to the local endpoint and the live region.
- `web/css/app.css` — panel width and Help-steps-style list/heading styles, with phone sizing.
- `CHANGELOG.md` — newest section for the panel.
- `tests/test_whats_new.py` — new test.
- `screenshots/whats_new_1280.png`, `screenshots/whats_new_390.png` — panel open at each width.

## Test result

- New test: `.venv/bin/python -m pytest -q tests/test_whats_new.py` — 3 passed.
- Full suite: `.venv/bin/python -m pytest -q` — 438 passed, 2 xfailed, 1 warning (exit 0).
- Doc guard (`tests/test_offline.py` install-note and no-hard-count checks) — 2 passed, 5 deselected (exit 0).
- `node --check web/js/whats_new.js` and `node --check web/js/app.js` — pass.

The test checks that the endpoint returns the newest heading and first entry of `CHANGELOG.md`, that a missing, empty or title-only file returns `available: false` with status 200, and (in Node with a small fake DOM) that the panel shows the heading, announces once, closes on Escape and on Close, returns focus to the button, and shows exactly `No change list in this copy.` for empty data or a failed read.

## Browser check

Checked on the local app at 390 × 900 and 1280 × 900 with headless Chromium:

- Help opens, **What is new** opens the panel, heading `In-app change list` and its entry show in the Help list style.
- Focus moves to `#whats-new-dlg` on open; the live region holds `What is new panel opened.` once.
- Escape closes the panel, Help stays open, focus returns to `#btn-whats-new`; Close does the same.
- `document.scrollWidth` equals the viewport width (390 / 1280); no panel content overflows the dialog.
- Zero requests outside `http://127.0.0.1:8040/`; zero page errors or console errors.
- With `/api/whats-new` stubbed to the empty answer, the panel shows one line, `No change list in this copy.`, with no toast and no error.

## Pictures

- `screenshots/whats_new_1280.png` — What is new panel open over Help at 1280 px.
- `screenshots/whats_new_390.png` — What is new panel open over Help at 390 px.

## Vault

`~/PersonalBrain` is not available in this environment, so no vault notes were written.
