# Edit a typed value in an existing Field row

## What changed

- **Value cell is selectable.** In an editable Field row (small files and simulated default rows, at most 200 rows), the value cell is a Tab-reachable button named through its row label and column header, plus the current value (for example `Row 3 µg/L 3.1`). Clicking it or pressing Enter turns it into a text field with the current value and focus, with the text selected. Enter or Tab away (blur) saves the change.
- **Time cell is not editable.** The flush-day cell is a named, focusable text control, not an input. Clicking it or pressing Enter shows one plain line under the cell and announces the same line: `The time cannot be edited. To use a different time, add a row and undo the wrong one.`
- **Same rules and words as the data check.** `validateRowValue` in `web/js/field_file.js` uses the same value rules and wording as the add-row/data check validation, with the row number of the edited row:
  - missing value: `Row 3: enter the lab result, or ND for a non-detect.`
  - not a number: `Row 3: the result must be a number, ND or <DL.`
  - negative value: `Row 3: measured value must be a non-negative number (blank or 'ND' for a non-detect).`
  - above solubility: `Row 3: value 2000000 µg/L is above the solubility of benzene in water (at most 1.79e+06 µg/L). Check the units.`
  A refused value shows one plain line under the value cell, marks the input `aria-invalid`, keeps the old value in the model, and gives no announcement. `ND`, `n.d.`, `bdl`, `<DL` and ordinary numbers pass; `<DL` also sets the detection limit. Escape cancels the edit, clears any error, keeps the old value and returns focus to the value button.
- **Data check and result update.** On a passing change, `applyEditedValue` changes the row in place (row count stays the same). `dataCheckAfterValueChange` re-runs the preview rows, first/last day, row count and warnings while keeping the same measured read time, so the `Rows read: 6` summary and `Read 6 rows in 0.000 s.` line stay the same and a preview row shows the new value. The pending Data check record is rewritten with the new observations, column names and check. `clearFieldResultForDataChange` clears the last result, evidence chart, Result chart, methods note, wait check and last-run storage, and shows the exact line `The data changed. Run again.`
- **`UNDO` for 10 seconds.** The changed row gets the same `case-delete-line case-delete-undo-line` line used by case delete undo, with `Row changed.` and an `UNDO` button (`id="field-edit-undo"`) directly under that row. The timer is `ROW_UNDO_MS = 10000`. Clicking `UNDO` restores the old value, detection limit, source, data check, warnings and forecast day with `restoreEditedRow`, clears the old result state, re-renders, returns focus to the value cell and gives one announcement: `Value change undone.` A saved change gives one announcement: `Value changed.` When the 10 seconds run out, the undo line disappears and the new value stays.
- **Long files are read-only.** Files with more than 200 rows keep the deferred read-only row table with no inputs, selects or buttons. `dataCheckHtml` shows the exact line `Long files are read-only. To fix a value, use a smaller file.` once in the Data check area, after the existing time and cut lines and before the preview table; smaller files show no such line.
- **Saved case, export, wait check and run.** A changed value is kept in the observations saved by a saved case, written to the saved-case record, used by the wait check and Field run, and comes back when the saved case is opened/rerun. The saved cases CSV row carries the same 6-day count and the forecast values from the edited run. The browser check reran with the new values, saved the case, reopened it through `/api/case/open` and the UI open-case path, and saw the new value in the table.
- **Keyboard and screen reader.** The value button and edit input are Tab-reachable, the button name includes the row (`Row 3 µg/L 9.4`), Enter opens and saves, Escape cancels, Tab/blur saves and returns focus to the next control, errors are tied to the input with `aria-describedby`, and there is one live-region announcement for a saved change and one for undo. The undo line is removed in print.
- Files changed: `web/js/field_file.js`, `web/js/app.js`, `web/css/app.css`, `CHANGELOG.md`, `tests/test_edit_row.py`, `reports/edit_row.md`, `screenshots/edit_row_1280.png`, `screenshots/edit_row_390.png`.
- No new dependency and no outside request. Existing add a row, Data check and its lines, read and cut lines, long-file table, working line and `CANCEL`, wait check, charts, Result chart, methods note, print report, Limits, display options, saved cases with delete and undo, export, run all saved cases, data warnings, accessibility names and `/selfcheck` were left as they were.

## Browser checks and pictures

Checked with the local app and headless Chromium at 1280 px and 390 px wide using a made-up 6-row CSV (`day,value` with days 0–20) and the 5,000-row made-up file.

- **Value edit at both widths:** clicking row 3 (`3.1` µg/L) opened the text field with `3.1` focused; filling `9.4` and pressing Enter saved it, showed the preview row `8 · 9.4`, kept `Rows read: 6 · First day: 0 · Last day: 20` and `Read 6 rows in 0.000 s.`, showed `Row changed.` with `UNDO` directly under the row using `case-delete-line case-delete-undo-line`, returned focus to the value cell, and announced `Value changed.` once.
- **Bad values:** blank, `abc`, `-2` and `2000000` each showed one plain line under the value cell with the exact wording above, kept the old value `3.1`, kept the row count at 6, and made no announcement. Escape cancelled, cleared the error, kept `3.1` and returned focus to the value button.
- **Time cell:** clicking the flush-day cell showed the exact one-line time message under the cell, made no edit input, and announced the same line once.
- **Tab away and undo:** opening row 2 (`2.4` µg/L), typing `4.8` and pressing Tab saved `4.8`, moved focus to that row's DL input, and announced `Value changed.` once. Clicking `UNDO` restored `2.4` in the table and Data check preview, removed the undo line, and announced `Value change undone.` once.
- **Clearing an old result:** after a finished Recompute (`S.field.res` set, Result chart drawn, evidence chart drawn, last run stored), editing row 3 to `9.4` set `S.field.res = null`, cleared the Result chart and evidence chart, removed `pm-last-run`, and showed the exact line `The data changed. Run again.`; the row count and read line stayed the same.
- **Undo timer:** the undo line was present after the edit and disappeared after **10,122 ms**; the changed value stayed and the row count stayed 6.
- **Saved case, wait check, export and run:** after editing row 3 to `9.4` (and another row to `6.1`), Recompute used `9.4` in its observations; `/api/case/save` and `/api/case/open` kept `9.4`; applying the opened case in the UI showed `9.4` in the table; the wait check API test's own-wait range matched the edited run and differed from the old-value run; `/api/cases/export` returned the edited case CSV row with `sample_days_count = 6` and the edited-run forecast values; `/api/cases/run-all` returned `PASS`.
- **Long file:** the 5,000-row file showed `Long files are read-only. To fix a value, use a smaller file.` exactly once in the Data check area, had **0** inputs, selects or buttons in the deferred table, showed no value-edit buttons, and kept `Read 5,000 rows in 0.08 s.`.
- **Width and network:** document scroll width equaled window width at 1280 (`1280 == 1280`) and at 390 (`390 == 390`) in fresh pages with the edited row and `UNDO` visible, and at 390 for the 5,000-row read-only page. There were **0 outside requests** and no page errors.
- **Pictures:**
  - `screenshots/edit_row_1280.png` — the 1280 px view with the Data check preview showing `8 · 9.4`, the `9.4` value in the table, and `Row changed. UNDO` under row 3.
  - `screenshots/edit_row_390.png` — the same edited state at 390 px, wrapped inside the card with the `9.4` value, `Row changed. UNDO`, updated preview and no sideways scroll.

## Test result

- New `tests/test_edit_row.py` — **3 passed**:
  1. Node helper test for the exact constants, good/ND/`<DL` values, every bad value wording, apply/restore undo snapshot (value, DL, source), Data check re-run with the same count and read time, warnings matching the backend, the read-only line once for 201+ rows and none for 200 or fewer, and pending storage reload with the new value.
  2. Static wiring test for the named selectable value cell, non-editable named time cell, click/Enter/Escape/Tab handlers, validation before mutation, result clearing, edit undo row and timer, single announcements, read-only long rows and the Data check line, CSS and no outside request.
  3. Saved-case API test: edited value used by `/api/field/analyze`, saved case and `/api/case/open` keep it, `/api/sample-wait-check` own row matches the edited run, `/api/cases/export` carries the edited case row and forecast, and `/api/cases/run-all` returns `PASS`.
- Focused related tests (`test_edit_row`, `test_whats_new`, `test_add_row`, `test_keyboard_and_screen_reader`, `test_long_files`, `test_data_check`, `test_a11y_audit`): **22 passed**, 1 warning, exit 0.
- Full suite (`.venv/bin/python -m pytest -q`): **510 passed, 2 xfailed, 1 warning in 251.91s**, exit 0.
- Doc-guard tests (`tests/test_offline.py -k "lab_kit_and_readme_install_note or docs_have_no_hard_test_count_or_sha"`): **2 passed, 5 deselected, 1 warning in 1.16s**, exit 0.
- `node --check web/js/field_file.js`, `node --check web/js/app.js` and `git diff --check` passed.

## Notes

- `~/PersonalBrain` was still missing, so no vault writes were made.
- Existing features and numbers were left unchanged: add a row, Data check and its lines, read and cut lines, long-file table, working line and `CANCEL`, wait check, charts, Result chart, methods note, print report, Limits, display options, saved cases with delete and undo, export, run all saved cases, data warnings, accessibility names and `/selfcheck`.
