# Result help

## What changed

- **Five small "What does this mean?" buttons** sit on the result parts:
  - **Day forecast range**: in the Custom result panel, in the forecast line of **What this answer rests on**, and under the Chapter 04 forecast range.
  - **Test plan count**: under the plan summary (`N of B tests recommended`).
  - **Sample wait**: in the Custom result panel and under the Chapter 04 intro (Custom and Field modes).
  - **Wall check line**: beside the wall check line, when the uncertain-wall option is on.
  - **Fit quality**: under the **What this means** fit line in Chapter 03.
- Each button opens a short inline panel with two or three plain sentences on what the number means and what changes it. The text avoids unexplained statistics words: "90% range" is explained as "about 9 out of 10 forecasts like this contain the true value", and "model mismatch" is explained as "none does, so do not rely on the forecast".
- **How to read this** sits at the top of the Custom result panel (and at the top of the Chapter 03 result block in EPA and Field modes). It opens the first explanation, the day forecast range.
- **Keyboard and screen reader:** each help button is a normal `<button>` with a clear name ("What does this mean?: Day forecast range"), `aria-expanded` and `aria-controls`. The open panel is a named region (`role="region"`, `aria-labelledby` the button) with focus on the panel. Escape closes it and returns focus to the button. Only one explanation is open at a time. Escape inside an open dialog belongs to the dialog.
- **Print page:** the one-page print report is built from its own HTML and has no help buttons. The app stylesheet also hides every help control in `@media print`.
- No calculation, forecast wording, `/selfcheck`, saved-case, export or print-layout change, and no new dependency.

## Files

- `web/js/result_help.js` — new local module: `RESULT_HELP` (five plain-English texts), `resultHelp` (button + hidden region with unique IDs), `howToRead` and `howToReadLine`, and `wireResultHelp` (one open panel at a time, Escape closes and returns focus, "How to read this" opens the first forecast explanation in its result group).
- `web/js/app.js` — imports the module and places the buttons on the Custom result panel, `What this answer rests on`, Chapter 03 fit line and wall check line, Chapter 04 intro, and plan summary; wires the controller once.
- `web/css/app.css` — styles for the small pill button, the labeled help rows, the open panel, the "How to read this" line, and the `@media print` hide rule.
- `CHANGELOG.md` — newest **What is new** entry.
- `tests/test_result_help.py` — new test file.
- `reports/result_help.md` — this report.
- `screenshots/result_help_1280.png`, `screenshots/result_help_390.png` — the day forecast range explanation open at each width.

## Test result

- New test file: `.venv/bin/python -m pytest -q tests/test_result_help.py` — 4 passed. The tests check the wiring on all five result parts and the **How to read this** line, the two-or-three-sentence plain text, a Node DOM check where every help button opens its non-empty text, only one opens at a time, Escape closes and returns focus, and **How to read this** opens the first explanation. They also check that the print report from `print_report_html` and `/api/report` contains no help buttons, and that `@media print` hides them.
- Related focused tests: `.venv/bin/python -m pytest -q tests/test_result_help.py tests/test_whats_new.py tests/test_keyboard_and_screen_reader.py tests/test_sample_case.py` — 14 passed.
- Full suite: `.venv/bin/python -m pytest -q` — 453 passed, 2 xfailed, 1 warning (exit 0).
- Doc guard (`tests/test_offline.py` install-note and no-hard-count checks) — 2 passed, 5 deselected, 1 warning (exit 0).
- `node --check web/js/result_help.js web/js/app.js` — pass.

## Browser check

Checked on the local app (`lab_kit/run_local.py`, port 8043) at 390 × 844 and 1280 × 900 with headless Chromium:

- **Custom sample run:** the live region reads `Run finished. Day-57 forecast 3.16–5.50 µg/L. 3 tests in the plan.`
- **Help buttons:** before the wall option, 7 help buttons are shown (forecast ×3, wait ×2, fit ×1, plan ×1); after ticking the uncertain-wall option and rerunning, the wall check line adds the wall button (8 buttons). Every button opened its panel with non-empty text, focused the panel (solid 2 px teal focus ring), kept only one panel open, and closed on Escape with focus back on the button that opened it.
- **How to read this:** Enter on the line opened the first forecast explanation in the result panel, focused its panel, and Escape returned focus to the forecast button.
- **Layout:** with the result, wait, wall, fit and plan explanations open in turn (and with all closed), document and body scroll widths equal the viewport width at both 390 and 1280; no visible element extends outside the viewport. All requests go to the local app (zero outside requests), with zero page or console errors and zero downloads.
- **Pictures:** `screenshots/result_help_1280.png` (day forecast range explanation open at 1280 px) and `screenshots/result_help_390.png` (the same explanation open at 390 px).

## Vault

`~/PersonalBrain` is not available in this environment, so no vault notes were written.
