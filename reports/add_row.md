# Add a sample row by hand

## What changed

- **`ADD A ROW` beside the Field Data check.** `web/js/field_file.js` now renders an `ADD A ROW` button in the Data check header beside `CLEAR FILE`, plus a small hidden inline form named `Add a sample row` (`aria-labelledby="field-add-row-h"`). The form has one time field and one value field. Their labels use the column names the chosen file actually has (for example `flush_day` and `result` for an alias file, `day` and `value` for a plain file). The file handler in `web/js/app.js` captures those column names with `fieldColumnNames(text)` and stores them with the pending check, so a refresh keeps the same labels.
- **Same rules and words as the data check.** `validateAddRow` refuses a row until it passes, with one plain line under the field:
  - time going backwards: `Row 7 starts on day 10, before row 6 on day 20. Enter rows in time order, earliest flush first.`
  - time already in the file: `Day 20 is listed twice.`
  - missing value: `Row 7: enter the lab result, or ND for a non-detect.`
  - value not a number: `Row 7: the result must be a number, ND or <DL.`
  - also blank/out-of-range day, negative value and values above the solubility limit, all in the existing data-check/Custom wording.
  `ND`, `<DL` and ordinary numbers pass; the added row takes the last observation's stagnation time and detection limit unless `<DL` overrides the limit.
- **Add updates the table, count, read line, data check and warnings.** On pass, the row goes into the table in time order (`t_start`), `dataCheckAfterAdd` re-runs the preview with the new real row count, first/last day and kept measured read time (`Read 7 rows in 0.000 s.`), and `fieldDataWarnings` re-runs the data warnings in the same words as the backend. The pending record is written with the new observation list and column names.
- **Old result and chart clear.** `clearFieldResultForDataChange` aborts any active run, sets `S.field.res = null`, clears the last run and last-run bar, clears the chart, evidence chart, diagnostics, plan, strategies, benchmark, methods note, sample wait check, history list, readouts and timeline, and shows one plain line: `The data changed. Run again.` It marks the data changed so switching back to Field does not silently reuse an old result.
- **`UNDO` for 10 seconds.** The added row gets an `UNDO` line immediately under it with the same `case-delete-line case-delete-undo-line` look as case delete undo. The timer is `ROW_UNDO_MS = 10000`; clicking `UNDO` removes that row, restores the previous check, warnings and forecast day, writes the pending check again, re-renders the table and announces `Row undone.`. When the 10 seconds run out, the undo line disappears and the row stays.
- **5,000-row full and cut files refuse plainly.** A file with 5,000 rows shows `This file is full at 5,000 rows.` and does not open the form. A file cut at 5,000 rows shows `A row cannot be added because this file was cut at 5,000 rows.` In both cases no row is added. Invalid files have no `ADD A ROW` button.
- **Saved case, export, wait check and run.** A hand-added row is kept in the observations saved by a saved case, written in the saved cases CSV (`sample_days_count: 7`), used by the sample wait check and the Field run, and comes back when the saved case is opened/rerun. The browser check added day 24 / 7.2 µg/L to the 6-row test file, reran, saved the case, reopened it through the UI file picker, and saw 7 rows including `24 · 7.2` in the table with `n_obs=7`. The saved-case API test also checks export, wait check and run-all `PASS`.
- **Keyboard and screen reader.** The form is native controls reachable by Tab (focus starts on the day field, then value, submit, cancel), has the accessible name `Add a sample row`, submits with Enter, cancels with Escape (focus returns to `ADD A ROW`), and gives one live-region announcement on add (`Row added.`) and one on undo (`Row undone.`). Errors are tied to their inputs with `aria-describedby`.
- Files changed: `web/js/field_file.js`, `web/js/app.js`, `web/css/app.css`, `CHANGELOG.md`, `tests/test_add_row.py`, `reports/add_row.md`, `screenshots/add_row_1280.png`, `screenshots/add_row_390.png`.
- No new dependency and no outside request. Existing data check, read/cut lines, long-file table, working line and `CANCEL`, wait check, charts, methods note, print report, limits, display options, saved cases with delete/undo, export, run all, data warnings, accessibility names and `/selfcheck` were left as they were.

## Browser checks and pictures

Checked with the local app and headless Chromium at 1280 px and 390 px wide using made-up CSVs (`add_row_small.csv` with 6 rows, alias-column version `flush_day,result`, 5,000-row file and 6,000-row cut file).

- **Form flow at both widths:** clicking `ADD A ROW` opened the named form and focused the day field; Tab moved through value → submit → cancel; Escape hid the form and returned focus to `ADD A ROW`. A backwards day showed the exact data-check line under the day field and left the count at 6. Adding day 24 / 7.2 changed the table to 7 rows, `Rows read: 7 · First day: 0 · Last day: 24`, `Read 7 rows in 0.000 s.`, and `The data changed. Run again.`, cleared the old result/chart, showed `UNDO`, and announced `Row added.` once. Clicking `UNDO` returned to 6 rows and `Rows read: 6 · First day: 0 · Last day: 20`, removed the undo line and announced `Row undone.` once.
- **Undo timer:** the undo line was present right after adding and disappeared after **9,963 ms**; the added row stayed (count 7, `Rows read: 7`).
- **Full and cut files at 390 px:** `This file is full at 5,000 rows.` and `A row cannot be added because this file was cut at 5,000 rows.` appeared beside the check, the form stayed hidden and the row count stayed 5,000.
- **Width:** document scroll width equaled window width at both 1280 (`1280 == 1280`) and 390 (`390 == 390`), including with the form open, an error line shown, the added row and its `UNDO` line. No sideways page scroll. There were **0 outside requests** and no page errors.
- **Pictures:**
  - `screenshots/add_row_1280.png` — the 1280 px view with the inline form open, updated 7-row Data check and read line, and the added day-24 row with `Row added. UNDO` in the table.
  - `screenshots/add_row_390.png` — the same finished state at 390 px, wrapped inside the card with the form, updated count/read line, added row and `UNDO` visible and no sideways scroll.

## Test result

- New `tests/test_add_row.py` — **3 passed**:
  1. Node helper test for alias column labels, named hidden form, good/ND/`<DL` rows, every bad-row refusal and exact wording, time-order add and count/read-line/data-check update, warning re-run matching the backend words, full/cut refusal lines, undo removal/count restore, 10-second undo constants, and pending storage reload with the row and columns.
  2. Static wiring test for the app form handlers (open, Enter, Escape, errors, add, result clearing, undo line and timer, focus return, single announcements), CSS responsive/hidden/print rules, and no outside request in `field_file.js`.
  3. Saved-case API test: added row used by `/api/field/analyze` (`n_obs=7`), saved case contains row, `/api/case/open` reloads and reruns with it, `/api/sample-wait-check` own row matches the 7-row run, `/api/cases/export` CSV has `sample_days_count=7`, and `/api/cases/run-all` returns `PASS`.
- Focused related tests (`test_add_row`, `test_whats_new`, `test_data_check`, `test_long_files`, `test_waits_long`, `test_display_options`, `test_report_file`, `test_limits`, `test_case_delete`, `test_result_chart`, `test_keyboard_and_screen_reader`, `test_a11y_audit`): **37 passed**, 1 warning, exit 0.
- Full suite (`.venv/bin/python -m pytest -q`): **507 passed, 2 xfailed, 1 warning in 252.74s**, exit 0.
- Doc-guard tests (`tests/test_offline.py -k "lab_kit_and_readme_install_note or docs_have_no_hard_test_count_or_sha"`): **2 passed, 5 deselected, 1 warning in 1.14s**, exit 0.
- `node --check web/js/field_file.js`, `node --check web/js/app.js` and `git diff --check` passed.

## Notes

- `~/PersonalBrain` was still missing, so no vault writes were made.
- Existing features and numbers were left unchanged: Data check, read and cut lines, long-file table, working line and `CANCEL`, wait check, charts, Result chart, methods note, print report, Limits, display options, saved cases with delete and undo, export, run all, data warnings, accessibility names and `/selfcheck`.
