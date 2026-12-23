# Data problems

## What changed

- Added a **Data problems** panel that opens under the Field table whenever the data check finds row problems. When the data is fine the host is empty and no panel is shown.
- New local module `web/js/data_problems.js` scans the chosen CSV text once, with no imports, no fetch, no dependency and no outside request. The backend `/api/field/parse_csv` and the existing Data check lines and words are unchanged.
- The panel lists one row per problem in file order with four columns: row number, time, value, what is wrong. A row with two problems gets two listed problem rows; the count line counts rows that need a fix.
- Problem words match the check meaning:
  - `Empty cell.` for a blank required time cell.
  - `Time is not a number.`
  - `Value is not a number.` (including bad `<DL` text; blank value stays a valid non-detect).
  - `Negative value.`
  - `Time is not later than the one above.` (equal or earlier time, compared with the row directly above).
  - `File is too short to use.` for a header-only, comment-only or empty file, listed once at row 1 with no fix button because there is no table row.
- Count line above the table: `N rows need a fix.` or `1 row needs a fix.` Up to 200 problem rows are shown; beyond that the table shows the first 200 and the line `Showing the first 200 of N problem rows.`
- Small files (200 rows or fewer) give every listed row with a table row a `FIX THIS ROW` button. Pressing it calls the existing `startFieldValueEdit` and puts the keyboard on that row's value box in the Field table, with the existing validation and edit behaviour. Long files (over 200 rows, where the table is read-only) show `Long files are read-only. To fix a value, use a smaller file.` instead and no fix button.
- `EXPORT PROBLEM ROWS` downloads `pipememory-problems-<date>.csv` with the same four columns (`row,time,value,problem`), using the same plain comma and doubled-quote CSV rules as the other CSV exports. It writes every problem row, including rows beyond the 200-row display cap.
- For a rejected small file that still has data rows (for example a non-number value, bad time, or empty time cell), the scan builds draft Field rows so those rows and their `FIX THIS ROW` buttons exist in the table. Loading a file never changes a value. Editing a value or undoing the edit rebuilds the problem list from the raw file rows. Loading a new file replaces the list from that file only; valid clean files close the panel.
- The panel never disables or gates a run. A file the app allows (for example a negative-value file whose Data check passes with a warning) still sends and finishes its Field run with the panel open. Loading a bad file keeps the old result like before.
- CSS adds the panel styles, wrapping table cells and buttons, fixed table layout, 390 px rules, display text scaling, high-contrast borders, a print rule hiding `#data-problems-host`, and normal-flow layout only (no fixed or absolute positioning) so the page has no sideways scroll at 390 or 1280 px.
- `CHANGELOG.md` first bullet records the new panel and keeps all older words.
- Files changed: `web/js/data_problems.js` (new), `web/js/app.js`, `web/css/app.css`, `CHANGELOG.md`, `tests/test_data_problems.py` (new), `reports/data_problems.md`, `screenshots/data-problems-1280.png`, `screenshots/data-problems-390.png`.

## Tests

- New `tests/test_data_problems.py`:
  1. Node checks of the pure helpers and panel markup: exact title, button words, long-file line, column names, all six problem words, count lines for 1 and 5, cap line at 200/250; every problem type with its row number, time, value and problem in file order; one row with two problems counted once; header-only, empty and comment-only files give one too-short problem with no fix button; missing-column file gives no problems; clean and null/undefined states show nothing; small file has a fix button for every listed row pointing at the right table index; normal parsed files map problems to sorted table rows by day; editing a value and undoing rebuilds the list; long-file line with no fix button and export still present; 250 problem rows show 200, count all 250 and print the cap line; CSV name, field escaping, exact CSV rows, all 250 exported rows and HTML escaping.
  2. Markup, wiring, CSS, changelog and unchanged-data-check guards: local-only module (no imports, fetch, URL or outside call), existing Data check constants unchanged, panel host after the Field table, scan and draft wiring, keyboard fix target, CSV download, edit/undo problem rebuild, Recompute untouched, wrapping/mobile/print/display CSS rules, and changelog first-bullet words including all older glossary/first-run/All cases/SPEED words.
- Focused regression runs (`test_data_problems`, `test_data_check`, `test_data_warnings`, `test_add_row`, `test_edit_row`, `test_long_files`, `test_first_run`, `test_glossary`): **20 passed, 1 warning**.
- Full suite: **534 passed, 2 xfailed, 1 warning in 158.44s**, exit 0.
- Doc-guard tests (`lab_kit_and_readme_install_note` and `docs_have_no_hard_test_count_or_sha`): **2 passed, 5 deselected**.

## Browser check

Headless Chromium against the local server on port 8775 at **1280 × 900** and **390 × 900**, fresh contexts per width. The hidden file input was set with Playwright's file picker; every app control action used keyboard focus plus Enter/Escape only (no mouse clicks).

- Fresh Field: no Data problems panel; no sideways scroll at either width.
- Loaded a 7-row CSV with an empty time cell, a non-number value, a non-number time, a negative value and an out-of-order time. No Field run started on load. Panel opened under the Field table with count `5 rows need a fix.` and these rows in file order: `3 / – / 3.0 / Empty cell.`, `4 / 8 / abc / Value is not a number.`, `5 / bad / 4.5 / Time is not a number.`, `6 / 12 / -2 / Negative value.`, `7 / 8 / 5.0 / Time is not later than the one above.` Five `FIX THIS ROW` buttons were present. Existing Data check words (`Data check`, `This file cannot be used.`, `The file could not be read.`) stayed in place.
- Keyboard `FIX THIS ROW` on row 3 put focus on the row 3 value input in the Field table; row 4's button put focus on the `abc` value input. Typing `2.0` and pressing Enter used the existing edit: the table showed `2`, the count changed to `4 rows need a fix.` and row 4 left the list.
- `EXPORT PROBLEM ROWS` downloaded `pipememory-problems-2026-12-23.csv` with exact contents `row,time,value,problem` plus the four remaining problem rows.
- Loading a clean valid file closed the panel and showed `Data looks ready.` again. Loading a negative-only file showed `1 row needs a fix.`; keyboard `Recompute` sent exactly one `/api/field/analyze` request, finished with 200, and the panel stayed open.
- A header-only file showed one row `1 / – / – / File is too short to use.`, `1 row needs a fix.`, no fix button, no long-file line, and the existing Data check words. A new clean file closed it.
- At 1280 only: a 250-row negative file showed `250 rows need a fix.`, `Long files are read-only. To fix a value, use a smaller file.`, `Showing the first 200 of 250 problem rows.`, exactly 200 problem table rows, no `FIX THIS ROW` button, the existing read-only note, all 250 read-only Field rows, and exported all 250 problem rows.
- No sideways scroll at any tested state: page `scrollWidth` matched the viewport (1280/1280 and 390/390), and the panel and problem table fit their columns (for example 350/350 and 330/330 at 390).
- Zero outside requests, zero page errors, and no console errors except the expected local 422 resource messages for the two deliberately rejected files.

## Pictures

- `screenshots/data-problems-1280.png` — 1280 px with the 7-row file with five problems: panel under the Field table with the count line, five wrapped rows and one `FIX THIS ROW` button per row.
- `screenshots/data-problems-390.png` — 390 px with the same file: the panel fits the narrow column with wrapped problem text and buttons, no sideways scroll.

## Notes

- The uploaded file text is still never stored in local storage; pending Data check restore is unchanged.
- `~/PersonalBrain` is still missing (`$HOME/PersonalBrain/06-System/System-Map.md` absent), so no vault writes were made.
