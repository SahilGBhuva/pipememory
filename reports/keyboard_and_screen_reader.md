# Keyboard and screen reader

## What changed

- **Skip link:** the first Tab stop on every page is **Skip to main form**, visible only when focused. Enter focuses the main form (`#ch-2`) and the next Tab enters the form. The page uses scroll padding so focused controls are not hidden under the fixed header.
- **Tab order and names:** every control is a normal focusable element in DOM order; no positive `tabindex`, no mouse-only control. Every field has a connected `<label>` or `aria-labelledby`; table fields point at their column header plus a row label (`Row N`). Icon-only remove buttons have names (`Remove row N`), hidden file inputs have names, and the track slider exposes its value to assistive technology. The decorative play SVG is hidden from screen readers.
- **Groups with headings:** the result panel is a named region with the heading **Analysis result**; the sample note is a named region with the heading **SAMPLE CASE**. The result panel and sample note stay in that order.
- **One result announcement:** `#live-status` is the only result live region (`#glance` is no longer a second live region). A finished run writes one line with the day forecast and plan count, for example `Run finished. Day-57 forecast 3.16–5.50 µg/L. 3 tests in the plan.` (EPA uses day 27 and `mg/L`). Repeated screen updates with the same result are ignored, and typing does not announce.
- **Enter and Escape:** Enter in any Custom field, select or checkbox runs the normal Custom submit path when the form is valid; when it is not valid it announces and shows the reason instead of submitting. Escape closes **Help**, **What is new** and **Check this copy** and returns focus to the button that opened each panel. **Help** also closes on backdrop click, and its `cancel` event is handled.
- No calculation, `/selfcheck` output, saved-case, export or print-layout change, and no new dependency.

## Files

- `web/js/a11y.js` — new pure helpers `nextLiveLine` (trim, normalize, dedupe) and `runFinishedLine` (day forecast, unit, plan count, mismatch suffix).
- `web/js/app.js` — result/sample region markup, table labels, skip-link handler, Enter submit handler, Help close/Escape/focus handling, track slider ARIA values, live-region wiring.
- `web/js/sample_case.js` — sample note is a region with an `<h3>` heading.
- `web/app.html` — skip link, `#ch-2` focus target, file input names, play icon hidden from screen readers, track slider ARIA values, `#glance` live attribute removed.
- `web/css/app.css` — skip-link styles, scroll offset for the fixed header, sample tag heading reset.
- `CHANGELOG.md` — newest **What is new** entry.
- `tests/test_keyboard_and_screen_reader.py` — new test file.
- `tests/test_sample_case.py` — updated sample note and result panel assertions.
- `reports/keyboard_and_screen_reader.md` — this report.
- `screenshots/keyboard_focus_1280.png`, `screenshots/keyboard_focus_390.png` — focus ring on the **Lab budget** field at each width.

## Test result

- New test file: `.venv/bin/python -m pytest -q tests/test_keyboard_and_screen_reader.py` — 4 passed. The tests walk the served start page with a tab-order parser, check every focus stop has an accessible name, check connected labels for custom, field and EPA controls, check the two named groups, check one live line after a real `/api/custom/analyze` sample run, and check the Enter/Escape wiring in the app and panel modules.
- Related focused tests: `.venv/bin/python -m pytest -q tests/test_sample_case.py tests/test_whats_new.py tests/test_check_copy.py tests/test_saved_setup.py tests/test_live_region.py tests/test_history_filter.py` — pass.
- Full suite: `.venv/bin/python -m pytest -q` — 449 passed, 2 xfailed, 1 warning (exit 0).
- Doc guard (`tests/test_offline.py` install-note and no-hard-count checks) — 2 passed, 5 deselected, 1 warning (exit 0).
- `node --check web/js/a11y.js web/js/app.js web/js/sample_case.js` — pass.

## Browser check

Checked on the local app (`lab_kit/run_local.py`, port 8043) at 390 × 900 and 1280 × 900 with headless Chromium:

- **First-visit panel:** Tab stays on its three buttons in a cycle; every stop has a name and a solid 2 px focus outline; Escape closes it; no outside request, error or download.
- **EPA start page:** Tab walk starts at **Skip to main form** and visits all 64 stops in DOM order (header, mode buttons, panel buttons, pipe controls, history list, budget, chart controls and summaries, export buttons, slow-path). Every stop has a non-empty name and a solid 2 px teal outline; no field is without a connected label; focused controls stay inside the viewport and below the fixed header. The live region reads `Run finished. Day-27 forecast 1.64–5.58 mg/L. 3 tests in the plan.`
- **Custom empty state:** Tab walk starts at the skip link and visits all 59 stops in order. Enter on the skip link focuses `#ch-2`; the next Tab enters the main form. Every field has a label, every button or link has a clear name, and every stop has a visible ring.
- **Help / What is new / Check this copy:** Escape closes each panel and focus returns to `#btn-help`, `#btn-whats-new` and `#btn-check-copy`; Help stays open under the nested panels and closes to `#btn-help`.
- **Sample run with keyboard only:** Enter on **Try a sample case** fills and runs the sample. The live region reads `Run finished. Day-57 forecast 3.16–5.50 µg/L. 3 tests in the plan.` The sample note is a region with heading `SAMPLE CASE` and a Reset button, the result panel is a region with heading `Analysis result`, and the sample note sits above the result. Table fields are named from their column header plus `Row N`.
- **Sample Tab walk:** all 99 stops in DOM order from the skip link have a name and a solid 2 px ring.
- **Enter and edits:** budget `11` disables **Run analysis**, typing does not change the live region, and Enter announces `Lab budget must be a whole number from 0 to 10.` Budget `2` and Enter then runs the analysis: live region `Run finished. Day-57 forecast 3.16–5.50 µg/L. 2 tests in the plan.`, with 2 plan steps.
- **Layout and requests:** at both widths the document and body scroll widths equal the viewport width, no element extends outside the viewport, all requests go to the local app (zero outside requests), and there are zero page or console errors or downloads.
- **Pictures:** `screenshots/keyboard_focus_1280.png` (focus ring on **Lab budget** at 1280 px) and `screenshots/keyboard_focus_390.png` (focus ring on **Lab budget** at 390 px).

## Vault

`~/PersonalBrain` is not available in this environment, so no vault notes were written.
