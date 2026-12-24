# Data check

## What changed

- Added a read-only **Data check** block above the Field table after a Field data file is chosen. It shows the file name, the number of rows read, the first and last day, and a small table of the first 5 rows with the two columns the tool uses (`day` and `value (µg/L)`) under plain headings. A good file says `Data looks ready.` in one line.
- The table has a short caption naming the columns: `First 5 rows: day and value columns`. Rows are the raw file rows in file order (up to 5), the count is the number of data rows read, and the first/last day are the first and last data day in the file. The block uses a normal `type="button"` button labelled `CLEAR FILE`, outside the table and reachable by Tab.
- Added `CLEAR FILE` to remove the chosen file and the block. It clears the chosen-file state and the pending preview, leaves the current result, settings and Field rows as they are, puts focus back on **Load field data file**, and announces `File cleared.` once.
- Invalid files show `This file cannot be used.` and one short line in the block: `Missing column: value.` or `Missing column: day.` (or `Missing columns: day, value.` when both are missing). File read/size failures show the same status with a short line (`The file could not be read.` or `The file is too large.`). The existing parse error line and the existing run error messages are unchanged; the new block is separate.
- Choosing or checking a file starts no run, changes no form setting and leaves the result untouched. The file is read once (`f.text()`); the local header check and one local `/api/field/parse_csv` call reuse that same text. A clean file only loads its preview/rows/warnings; the worker presses **Recompute** to run it (the existing Field data warnings and all calculations are unchanged once run).
- Screen reader and keyboard: a good file, a bad file and a restored check each make one live-region announcement (for a warning file the warning line is included in the same single line), and clear makes one announcement. No extra live region was added. The block has no focus stop except the clear button; the table is not focusable.
- Refresh restore: the chosen file's preview and parsed rows are kept in local browser storage under `pm-data-check` next to the last-run record (`pm-last-run`); the raw uploaded file text is never stored. On reload a pending check is restored before the default run, so the same block appears with the same rows, count and days, in Field mode, with no run started. When a run finishes, the pending check is cleared, so a reload restores the normal last result and shows no Data check block. A finished last run with no pending check restores exactly as before.
- Added the additive `data_check` preview to the `parse_field_csv` result; existing keys, observations, warnings, forecast day and results are unchanged. No new dependency and no outside request. `web/js/field_file.js` remains local only with no imports.
- Files changed: `webapp/service.py`, `web/js/field_file.js`, `web/js/app.js`, `web/css/app.css`, `CHANGELOG.md`, `tests/test_data_check.py` (new), `reports/data_check.md`, `screenshots/data_check_1280.png`, `screenshots/data_check_390.png`.

## Test result

- New test file `tests/test_data_check.py` — 2 tests, both passing:
  1. Loads a 7-row good file (`day,value`: 0/1.5, 4/2.5, 8/3.5, 12/4.5, 16/5.5, 20/6.5, 24/7.5) through `/api/field/parse_csv` and checks the preview rows (first 5 only), row count 7 and first/last day 0/24; checks the existing missing-column run error text is unchanged; checks a missing-column file gives `This file cannot be used.` plus `Missing column: value.` with no table; checks `fieldFileHtml(null)` removes the block; checks the two column headings, caption, `CLEAR FILE` button, no extra live region, one-line announcements; checks the pending check survives storage, stores no raw upload text, reads back the same data and clears; checks damaged/blocked storage is silent.
  2. Checks the UI wiring is local only and no outside URL, the file is read once, the file check handler calls no run (`refresh`/`runCustom` absent), changes no settings or result, clear removes the file state and pending check and announces once, the block restore announces once and starts no run, a finished run clears the pending check, and the CSS and print hiding are present.
- Focused run (`test_data_check.py`, `test_data_warnings.py`, `test_last_run.py`, `test_result_chart.py`, `test_keyboard_and_screen_reader.py`, `test_whats_new.py`, `test_offline.py`): **23 passed, 1 warning**, exit 0.
- Full suite: **478 passed, 2 xfailed, 1 warning in 210.30s (0:03:30)**, exit 0.
- Doc-guard tests (`tests/test_offline.py -k 'lab_kit_and_readme_install_note or docs_have_no_hard_test_count_or_sha'`): **2 passed, 5 deselected, 1 warning in 1.27s**, exit 0.
- `node --check` passed on `web/js/app.js` and `web/js/field_file.js`; `git diff --check` clean.

## Browser check

Headless Chromium at **1280** and **390** px with the local app and `good-check.csv` (the same 7 rows) and `bad-check.csv` (`day,reading`):

- At both widths the block showed `Data check`, `Field data file: good-check.csv`, `Data looks ready.`, `Rows read: 7 · First day: 0 · Last day: 24`, caption `First 5 rows: day and value columns`, headings `day` / `value (µg/L)`, five rows `0/1.5` through `16/5.5`, and `CLEAR FILE`.
- Tab from `Load field data file` moved focus to `data-check-clear`; the table has no focusable element.
- Choosing the good file made **0** `/api/field/analyze` requests, left the Field result numbers unchanged (`q05` 2.214, `q95` 6.262, plan 3), and added one live line: `Data check: 7 rows read from good-check.csv. Data looks ready.` `CLEAR FILE` removed the block and host text, cleared `S.field.file` and `pm-data-check`, kept the result unchanged, started no run and made one live line: `File cleared.`
- The missing-column file showed `This file cannot be used.` and `Missing column: value.` with no table, kept the old parse error line `Field data file not loaded: Line 1: the header must include value (optional: stagnation_hours, detection_limit).`, started no run, left the result unchanged and made one live line: `Data check: bad-check.csv. This file cannot be used. Missing column: value.`
- Reload with the good file chosen restored Field mode with the same block text, no result shown, one live line from the restored block, and **0** analyze calls; `pm-data-check` was 872 bytes and contained no raw `day,value` text. After Recompute ran, `pm-data-check` was cleared, the last run was stored, and a later reload restored the Field last result (`q05` 1.536, `q95` 2.045, last-run banner shown) with no Data check block and no analyze calls.
- No sideways scroll: at 1280 page 1280/1280, body 1280/1280, block 450/450, table 426/426, clear right edge 1223; at 390 page 390/390, body 390/390, block 352/352, table 332/332, clear right edge 361. The block was fully visible in the viewport for both pictures.
- Zero outside requests, zero page errors, zero console errors.

## Pictures

- `screenshots/data_check_1280.png` — the **Data check** block at 1280 px with the file name, `Data looks ready.`, rows/days summary, the 5-row table and `CLEAR FILE`.
- `screenshots/data_check_390.png` — the same block at 390 px, fitted inside the phone viewport with no sideways scroll.

## Notes

- The pending check is a separate local key (`pm-data-check`) next to the last-run key (`pm-last-run`), so the finished last-run record format and restore path are untouched. It stores only the preview, warnings and parsed rows needed to show the block and run the same file after Recompute; the raw uploaded text is never stored.
- `~/PersonalBrain` is still missing, so no vault writes were made.
