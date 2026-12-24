# Your first run

## What changed

- Added a **Your first run** panel at the top of chapter 02, above the Field table body (`#first-run`, before `#ch2-body`), with four steps in order:
  1. Load a data file — `LOAD A FILE` moves focus to the existing `Load field data file` button.
  2. Check the data — `CHECK THE DATA` moves focus to the existing Data check block (`#data-check`, or the data check host before a file is chosen).
  3. Set the detection limit — `SET THE LIMIT` moves focus to the first existing Field `DL` box and selects its value (or to the existing unit select for a long read-only record).
  4. Run the check — `RUN THE CHECK` moves focus to the existing `Recompute` button.
- The buttons only move focus. They never press the existing control, never reorder work, never tick a step and never start a run.
- Each step has a tick (`✓`) and a screen-reader state line (`Done` / `Not done`) driven by real state:
  - Step 1: a field data file is loaded, its check passed, `rows_read` is greater than 0, file error is clear and rows exist.
  - Step 2: the Data check passed (`check.ok === true`).
  - Step 3: at least one row exists and every row's detection limit is a finite positive number inside the benzene limit range (`dl_range_ugL`, fallback `1e-6` to `1.79e6`).
  - Step 4: a Field run finished for the current inputs and is not pending or stale. Loading a new file, editing a row or changing the detection limit makes the old run stale until `Recompute` finishes again.
- A count line shows `N of 4 done` (for example `3 of 4 done`). When all four are done the panel shows `Your first run is done.` and the `HIDE THIS` button.
- `HIDE THIS` hides the panel, moves focus out to `Load field data file`, stores `{ "hidden": true }` under its own local key `pm-first-run`, and announces `Your first run hidden. Use Help to show it again.`.
- The hidden choice is separate from display options: `RESET DISPLAY`, larger text and high contrast never change it or bring the panel back; `pm-display` stays untouched. The setting stays on reload; the panel comes back only from the `SHOW YOUR FIRST RUN` link in Help, which closes Help, focuses the panel heading and stores `{ "hidden": false }`. If Help is used outside Field mode, the link switches to Field first.
- A user with saved cases in `pm-saved-cases` sees the panel hidden by default (no stored preference is written until they choose hide or show). A user without saved cases sees it when Field mode opens.
- At 390 px the panel collapses to the title, the two-line count area and a `SHOW STEPS` button (`aria-expanded="false"`); `SHOW STEPS` opens the four steps and changes to `HIDE STEPS`. The panel stays in normal flow; the Field table stays visible and the page has no sideways scroll at 390 or 1280.
- Added a `SHOW YOUR FIRST RUN` link in Help after `Limits` and before `Close`, keeping existing Help control order.
- Added print hiding (`#first-run { display: none !important; }`), display text scaling, wrapping, high-contrast variable support and focus outlines in `web/css/app.css`.
- New local module `web/js/first_run.js` has no import, no dependency, no fetch and no outside request. `web/js/app.js` wires it to real state and syncs on render, file load, limit edit, data change, run start/finish/error/cancel, mode change and opened cases.
- Files changed: `web/js/first_run.js` (new), `web/js/app.js`, `web/app.html`, `web/css/app.css`, `CHANGELOG.md`, `tests/test_first_run.py` (new), `reports/first_run.md`, `screenshots/first-run-1280-before.png`, `screenshots/first-run-1280-all-done.png`, `screenshots/first-run-390-before.png`, `screenshots/first-run-390-all-done.png`.
- Existing features are unchanged: data check lines, add and edit rows, long files, working line and CANCEL, wait check, limit units, All cases with sort, filter, export and report pack, charts, methods note, print report and report file, display options, accessibility names and `/selfcheck`.

## Tests

- New `tests/test_first_run.py`:
  1. Node checks of the pure helpers and a fake-DOM wire walk covering: each step stays off for false or incomplete real state and ticks only for the real condition (file/rows, passing check, valid limits in range, fresh finished run); count lines `2 of 4 done`, `3 of 4 done`, `4 of 4 done`; all-done line and `HIDE THIS`; step buttons call only the focus targets and do not tick or run; invalid/blocked/damaged storage; separate `pm-first-run` key while `pm-display` stays untouched; hide stores hidden, survives reload, clears focus out of the hidden panel; `SHOW YOUR FIRST RUN` closes Help, reveals the panel, focuses its heading and stores shown; a user with saved cases is hidden by default with no stored choice, then shown from Help; `SHOW STEPS` / `HIDE STEPS` and `aria-expanded`; panel hides outside Field mode and returns in Field mode.
  2. Markup, CSS, wiring and changelog checks: panel position above `#ch2-body`, exact step order, labels, button words, count line, all-done line, hide/toggle/link markup, Help link order and local-only module guards, app wiring to real state and existing focus targets, CSS mobile collapse/print/scale/wrapping rules, and changelog first-bullet words.
- Full suite: **530 passed, 2 xfailed, 1 warning in 166.93s**, exit 0.
- Doc-guard tests (`lab_kit_and_readme_install_note` and `docs_have_no_hard_test_count_or_sha`): **2 passed**.

## Browser check

Headless Chromium against the local server on port 8775, keyboard only, at **1280 × 900** and **390 × 900**. Four contexts: fresh 1280, fresh 390, saved-case default, and reload checks. File loading used the keyboard-activated `Load field data file` button and file chooser.

- 1280 fresh Field: panel visible above the Field table; four step buttons in order; `LOAD A FILE` focused `#field-file-load`, `SET THE LIMIT` focused the existing DL input (selected), `RUN THE CHECK` focused `#rerun`, and `CHECK THE DATA` focused the data check host; none of these presses ticked or sent a Field analysis request.
- Loaded a valid 6-row CSV: step 1 and step 2 ticked, step 4 unticked until rerun (old auto-run was stale for the new file), count `3 of 4 done`, no analysis run started by the file load. `CHECK THE DATA` then focused `#data-check`. Keyboard typing `0.75` in the limit box kept step 3 ticked and step 4 unticked, with no analysis run.
- Activated the existing `Recompute` button with the keyboard: one Field analysis request, step 4 ticked, count `4 of 4 done`, `Your first run is done.` shown and `HIDE THIS` shown.
- `HIDE THIS` hid the panel, stored `pm-first-run` hidden, moved focus to `#field-file-load`; toggling `LARGER TEXT` and `RESET DISPLAY` changed only `pm-display`, never reshowed the panel. Reload stayed hidden in Field. Help showed `SHOW YOUR FIRST RUN`; pressing it closed Help, showed the panel, focused `#first-run-h`, stored shown, and sent no extra Field run.
- 390 fresh Field: title and count stacked two lines, `SHOW STEPS` visible with `aria-expanded="false"`, step list hidden, Field table still visible; `SHOW STEPS` opened the four steps and kept the table visible; after a real file load (steps 1/2 ticked, step 4 off) and `Recompute` (all four ticked), all-done line and `HIDE THIS` showed; `HIDE STEPS` collapsed again with the table still visible.
- Saved-case context: panel hidden by default in Field with no `pm-first-run` written; Help `SHOW YOUR FIRST RUN` showed it, focused the heading, stored shown and started no run; reload stayed visible.
- No sideways scroll at any tested state: page `scrollWidth` = viewport width = 1280/1280 and 390/390, and `body.scrollWidth` matched.
- Zero outside requests, zero page errors, zero console errors.

## Pictures

- `screenshots/first-run-1280-before.png` — 1280 px before any user step: panel above the Field content with its four steps and count line. The simulated default table already has a valid limit and a finished default run, so steps 3 and 4 are honestly ticked (`2 of 4 done`).
- `screenshots/first-run-1280-all-done.png` — 1280 px after a real file load, valid limit edit and `Recompute`: all four ticks, `4 of 4 done`, `Your first run is done.`, and `HIDE THIS`.
- `screenshots/first-run-390-before.png` — 390 px collapsed state before any user step: title/count and `SHOW STEPS`, with the Field table still present below.
- `screenshots/first-run-390-all-done.png` — 390 px after all four steps are done with steps opened to show the ticks, all-done line and `HIDE THIS`.

## Notes

- The fresh simulated Field table starts with `0.5 µg/L` on its default row and the existing mode switch auto-runs the default simulated result. The guide reports those real conditions (`2 of 4 done`) rather than hiding them; after a data file is loaded the old run becomes stale and step 4 waits for `Recompute`.
- `~/PersonalBrain` is still missing (`$HOME/PersonalBrain/06-System/System-Map.md` absent), so no vault writes were made.
