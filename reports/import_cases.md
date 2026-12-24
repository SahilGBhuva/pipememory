# Import cases

## What changed

- Added an **Import cases** button in the header right beside **Export all cases**, with a hidden single-file picker (`#cases-import-file`, accepts `.csv,text/csv`) and an accessible name **Choose a case CSV file to import**.
- The button opens the CSV picker. The browser reads the chosen file and posts its text plus the saved-case names and times on this device to the local endpoint `POST /api/cases/import`. No outside network call was made and no new dependency was added.
- `webapp/casefile.py` reads the CSV that **Export all cases** writes. The 19 export columns and their names are unchanged: `case_name`, `pipe_material`, `inner_radius_cm`, `wall_thickness_cm`, `detection_limit`, `unit`, `sample_days_count`, `budget`, `forecast_day`, `sample_wait_hours`, `fit_q05`, `fit_q25`, `fit_q50`, `fit_q75`, `fit_q95`, `forecast_low`, `forecast_high`, `status`, `saved_at`. An exported file always imports.
- Each data row is checked as one whole saved case with the same input limits as a typed Custom case: pipe material `HDPE` or `PEX`; inner radius 0.3–3 cm; wall 0.1–1 cm; forecast day whole 1–365; sample wait whole 1–2000 hours; budget whole 0–10; sample days count whole 1–40; detection limit positive and within the benzene range for the unit (or empty); fit values numbers when present; status `pass`, `warning` or `unknown`; saved time at most 64 characters. A bad row is skipped with its reason; good rows stay; no half case is added.
- A row with the same `case_name` and `saved_at` as a saved case already on this device (or an earlier row in the same file) is skipped with the reason **already saved**. Pressing Import twice therefore does not double the saved-case list.
- If the CSV is missing one or more of the 19 columns (for example a hand-edited file), each missing column gets a safe default and the panel names it: `case_name` = Case row number, `pipe_material` = HDPE, `inner_radius_cm` = 1.028, `wall_thickness_cm` = 0.308, `detection_limit` = empty, `unit` = µg/L, `sample_days_count` = 1, `budget` = 0, `forecast_day` = 57, `sample_wait_hours` = 72, `fit_q05` to `fit_q95`, `forecast_low`, `forecast_high` = empty, `status` = unknown, `saved_at` = empty. Empty fit values and empty saved time never invent a result or date.
- Valid rows are stored in the browser's local saved-case list (`pm-saved-cases`, up to 500 records). The import panel shows one short line such as **“3 cases imported, 1 skipped”**, the filled-column note when a column was missing, one line per skipped row (`Row 3 (beta-line.json): Inner radius must be from 0.3 to 3 cm; got '9.0'.`), and the saved cases on this device with all 19 values.
- The panel is a labelled dialog (`aria-labelledby="cases-import-h"`) with a polite live summary (`role="status" aria-live="polite"`). After a file is read, focus moves into the panel; **Close**, Escape or a backdrop click closes it and returns focus to **Import cases**. The button stays in the Tab order with the name **Import cases**.
- Header spacing was adjusted so all controls stay inside the window: the mode tabs wrap to a second header row below 1360 px, and the long mode label stays hidden up to 1920 px. **Import cases** stays right beside **Export all cases** in the wrapped header.
- The single-case **Report** and its print layout were not changed. The import dialog is hidden in print CSS.
- No calculation, forecast wording, `/selfcheck`, saved-case file format, export CSV columns, or print report change.
- Files changed: `webapp/casefile.py`, `app.py`, `web/js/cases_import.js` (new), `web/js/app.js`, `web/app.html`, `web/css/app.css`, `CHANGELOG.md`, `tests/test_import_cases.py` (new), `tests/test_keyboard_and_screen_reader.py`, `reports/import_cases.md`, `screenshots/import_cases_1280.png`, `screenshots/import_cases_390.png`.

## Test result

- New test file: `tests/test_import_cases.py` — 4 tests:
  1. Exports three cases, imports the same CSV into an empty list and gets the same three cases with the same 19 values; imports it again with those cases saved and gets **already saved** for all three; imports a CSV with one bad inner radius and gets **“2 cases imported, 1 skipped”** with the row reason.
  2. Missing `saved_at` and `status` columns get safe defaults and are named in the filled note; a CSV with no export column is refused.
  3. Rows with bad typed-case inputs (wall, budget, sample wait, pipe material, detection limit, fit value, sample days count) are all skipped with plain reasons and no half case; a duplicate inside one file is skipped as **already saved**.
  4. Static wiring, keyboard/dialog/saved-list checks in a fake DOM, and the print report has no import controls.
- Focused run: **12 passed, 1 warning** (import, keyboard, what's new, export tests) and **2 passed, 5 deselected** for the doc-guard tests.
- Full suite: **457 passed, 2 xfailed, 1 warning in 226.82s**, exit 0.
- Browser check in headless Chromium at **1280** and **390** px with the local app and a mixed CSV (4 rows: 3 good, 1 bad radius):
  - The header is inside the viewport at both widths (`Import cases` sits beside `Export all cases`), page `scrollWidth` equals the viewport width, and the header height equals `--top`.
  - The button has the accessible name **Import cases**, is focusable and in the Tab order; Enter opens the CSV picker. After choosing the file, focus moves into the named dialog.
  - First import shows **“3 cases imported, 1 skipped”**, the skip line `Row 3 (beta-line.json): Inner radius must be from 0.3 to 3 cm; got '9.0'.`, and three saved-case cards with the exported values. No sideways scroll in the page, dialog or dialog body.
  - Second import of the same file shows **“0 cases imported, 4 skipped”** with three **already saved** lines and the bad row reason; the saved list stays at 3 records (no doubling).
  - A CSV with `saved_at` and `status` removed imports 4 cases with defaults and shows **“Filled in missing columns: status = unknown, saved_at = (empty).”** with no sideways scroll.
  - Escape and the **Close** button close the panel and return focus to **Import cases**. Zero outside requests, zero page errors, zero console errors.

## Pictures

- `screenshots/import_cases_1280.png` — the Import cases panel at 1280 px with **“3 cases imported, 1 skipped”**, the skipped row reason, and the three saved cases on this device.
- `screenshots/import_cases_390.png` — the same result panel at 390 px, fitted inside the phone viewport with no sideways scroll.

## Notes

- The imported saved-case records hold the 19 export summary columns; a CSV does not contain the full observations, so imported records are saved summaries on this device and do not replace the original `.json` case files used by **Open case**.
- `~/PersonalBrain` is still missing, so no vault writes were made.
