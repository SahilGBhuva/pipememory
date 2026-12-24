# Run all saved cases

## What changed

- Added a **Run all saved cases** button in the header beside **Import cases** and **Export plan**, with a hidden multi-file picker (`#cases-run-files`, accepts `.json,.txt,application/json,text/plain`, accessible name **Choose saved case files to run**).
- The button opens the saved case file picker. The browser reads the chosen files and posts up to the first 20 of them to the local endpoint `POST /api/cases/run-all`. The server checks and reruns each case with the same `casefile.parse_case_text()` and `casefile.run_case()` path used by **Open case**, one after another. No outside network call was made and no new dependency was added.
- The server returns one row per case and the panel shows a real table with a caption (`Saved cases: one row per case`), five real column headings with `scope="col"`, and these values:
  - **Case name** — the saved file name, or `Case N` if it has none.
  - **Day forecast range** — for example `Day 57: 3.16–5.50 µg/L`, using the same range rounding and unit wording as the single-case screen (`mg/L` for EPA mode, `µg/L` for Field and Custom).
  - **Test plan count** — the number of tests in the rerun plan, for example `1` (or `0` when the budget gives no plan).
  - **Sample wait (hours)** — for example `72`, taken from the case input or rerun result.
  - **Result** — `PASS`, or a short plain reason when the case cannot run, for example `Field inputs.inner_radius_cm must be from 0.3 to 3 cm; got 9.` A failed case becomes one row with empty result values and never stops the other cases.
- Runs are capped at **20 cases**. With more files, the server reruns only the first 20 and the summary line says `Ran 20 of N` in the same line, for example `Ran 20 of 25. 2 cases run, 18 skipped`. With no cap the line is `3 cases run, 1 skipped` (and `1 case run, 0 skipped` for one case).
- Added a **Download table (CSV)** button in the panel. It saves one file, `pipememory_run_all_cases.csv`, with the same five column names and exactly the same row values shown on the screen. The file holds only the table rows: no cap or limit note and no extra columns.
- The panel is a labelled dialog (`aria-labelledby="cases-run-h"`, `tabindex="-1"`). After a run ends, focus moves into the panel and the run-end summary is announced once in the one screen-reader live region. **Close**, Escape or a backdrop click closes the panel and returns focus to **Run all saved cases**. The download button stays disabled until a run has rows.
- Header spacing was adjusted so all controls still fit: the wrapped header now applies up to 1500 px with `--top: 122px`, and phones use `--top: 156px`. Spot checks at 390, 480, 760, 761, 900, 1024, 1280, 1360, 1361, 1440, 1500, 1501, 1550, 1601 and 1920 px show every header control inside the header and no sideways page scroll.
- No single-case calculation or forecast wording, `/selfcheck`, the export of saved cases (`/api/cases/export` and the 19 columns), or the print report layout was changed. The run panel is hidden in print CSS.
- Files changed: `webapp/casefile.py`, `app.py`, `web/js/cases_run.js` (new), `web/js/app.js`, `web/app.html`, `web/css/app.css`, `CHANGELOG.md`, `tests/test_run_all_cases.py` (new), `tests/test_keyboard_and_screen_reader.py`, `reports/run_all_cases.md`, `screenshots/run_all_cases_1280.png`, `screenshots/run_all_cases_390.png`.

## Test result

- New test file: `tests/test_run_all_cases.py` — 3 tests:
  1. Saves three Custom cases and makes one bad copy with an inner radius of `9.0`. Runs all four through `/api/cases/run-all`: gets three `PASS` rows whose test plan counts, sample waits and day forecast ranges match the normal rerun from `/api/case/open`; gets one skip row with the inner-radius reason and empty result values; gets the summary `3 cases run, 1 skipped`; parses the returned CSV and finds the same header and the same four rows and values as the screen, with no limit line.
  2. Sends 25 files: only the first 20 are run, the last row is case 20, the summary is `Ran 20 of 25. 2 cases run, 18 skipped`, and the CSV has 21 lines (header plus 20 rows) with no `Ran 20 of 25` text.
  3. Checks the button, hidden picker, dialog, caption, real column headings, local-only code with no dependency, print report has no run-all controls, and a fake-DOM walk: Enter opens the picker, three files produce three rows, skip row styling, one announcement `2 cases run, 1 skipped`, CSV download matches the returned CSV, Escape closes and returns focus, and `pickRunCases` takes the first 20 of 25 files.
- Focused run: **15 passed, 1 warning** (`tests/test_run_all_cases.py`, `tests/test_keyboard_and_screen_reader.py`, `tests/test_whats_new.py`, `tests/test_import_cases.py`, `tests/test_export_cases.py`).
- Doc-guard tests: **2 passed, 5 deselected**.
- Full suite: **460 passed, 2 xfailed, 1 warning in 212.83s**, exit 0.
- Browser check in headless Chromium at **1280** and **390** px with the local app and four chosen files (three valid cases and one bad radius):
  - The header is inside the viewport at both widths, page `scrollWidth` equals the viewport width, and the header height equals `--top`.
  - **Run all saved cases** has the accessible name, is in the Tab order, and Enter opens the file picker. After choosing the four files, focus moves to the named dialog.
  - The table shows four rows: `alpha-line.json` (`Day 57: 3.16–5.50 µg/L`, `0`, `72`, `PASS`), `bad-radius.json` (empty result cells and the plain radius reason), `beta-line.json` (`Day 57: 1.33–5.70 µg/L`, `1`, `120`, `PASS`) and `gamma-line.json` (`Day 57: 2.24–7.06 µg/L`, `2`, `336`, `PASS`).
  - The summary and screen-reader live region both read `3 cases run, 1 skipped` once. The table caption is present and all five headings have `scope="col"`.
  - **Download table (CSV)** downloads `pipememory_run_all_cases.csv` with five lines (header plus four rows) whose values match the screen table.
  - No sideways scroll in the page, dialog, dialog body or table: at 1280 the table is 774 px wide in a 774 px box and the dialog is 818 px in 818 px; at 390 the table is 340 px in 340 px and the dialog is 368 px in 368 px.
  - Escape closes the dialog and returns focus to **Run all saved cases**. Zero outside requests, zero page errors, zero console errors.

## Pictures

- `screenshots/run_all_cases_1280.png` — the Run all saved cases panel at 1280 px with `3 cases run, 1 skipped`, the skipped row reason, the three PASS rows and the **Download table (CSV)** button.
- `screenshots/run_all_cases_390.png` — the same finished table at 390 px, fitted inside the phone viewport with no sideways scroll.

## Notes

- **Run all saved cases** opens saved `.json` case files, the same kind of file used by **Export all cases** and **Open case**. The saved-case list on this device holds only the 19 export summary columns from **Import cases** and has no observation rows, so those CSV summaries alone cannot be rerun and are not included in this table.
- `~/PersonalBrain` is still missing, so no vault writes were made.
