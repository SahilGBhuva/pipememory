# Export all saved cases

## What changed

- Added a small **Export all cases** button in the header beside **Save case** and **Open case**, plus a hidden multi-file picker (`#cases-files`) and a short status line under the button (`#cases-export-status`).
- The button opens a file picker that accepts several saved `.json` case files. The browser reads the selected files and posts them to the local app endpoint `POST /api/cases/export`. No outside network call is made and no new dependency was added.
- The endpoint validates every selected case with the same `casefile.parse_case_text()` rules used by **Open case** and **Compare**. Invalid files are left out and counted. The response is a CSV download named `pipememory_saved_cases.csv`; the page shows a line such as **“3 cases exported, 1 skipped”** under the button and repeats it in a toast.
- New saved case files now include a UTC ISO timestamp in `saved_at`. For older saved files without that field, the exporter uses the browser file timestamp as the saved date.
- The CSV has one header row and one row per valid saved case. Columns:
  `case_name`, `pipe_material`, `inner_radius_cm`, `wall_thickness_cm`, `detection_limit`, `unit`, `sample_days_count`, `budget`, `forecast_day`, `sample_wait_hours`, `fit_q05`, `fit_q25`, `fit_q50`, `fit_q75`, `fit_q95`, `forecast_low`, `forecast_high`, `status`, `saved_at`.
  - The five `fit_*` columns are the saved quantile fit values; `forecast_low` and `forecast_high` repeat the q05 and q95 ends of that fit.
  - `status` is `warning` when the saved result has a model mismatch, a blocked flow answer, or an option that was not used; otherwise it is `pass`. Advisory warnings and the fixed `MODEL LIMIT` note stay in the case file and do not by themselves mark a case as warning.
- Header spacing was tightened at laptop widths and phone buttons were reduced slightly so the extra button fits in the existing header rows with no sideways scroll.
- The single-case **Report** and its print layout were not changed.
- Files changed: `webapp/casefile.py`, `app.py`, `web/app.html`, `web/js/app.js`, `web/css/app.css`, `tests/test_export_cases.py`, `reports/export_cases.md`, `screenshots/export_cases_1280.png`.

## Test result

- New test: `tests/test_export_cases.py` builds three valid cases (two pass, one warning with a blocked flow answer and mismatch), adds one invalid case with an out-of-range inner radius, exports all four, reads the CSV back, and checks the header, row count, values, saved dates, `status` values, and the skipped count. Focused run: **1 passed, 1 warning in 5.38s**.
- Full suite: **435 passed, 2 xfailed, 1 warning in 193.91s**.
- Doc-guard tests: **2 passed, 5 deselected, 1 warning in 1.12s**.

## Browser check

- Checked at **390 px** and **1280 px** widths in Chromium with the local app and four selected files (three valid, one invalid):
  - Page `scrollWidth` equals the viewport width at both widths (390 and 1280): no sideways scroll.
  - All header buttons stay inside the viewport; the header is 134 px tall at 390 and 64 px at 1280.
  - The download is `pipememory_saved_cases.csv` with 3 rows and 19 columns, and the status line reads **“3 cases exported, 1 skipped”** under the button.
  - All export requests go only to the local app; zero off-site requests were recorded and there were no page errors.
- The status line sits under the export button area at both widths without overlapping the header text.

## Picture

- `screenshots/export_cases_1280.png` — the app after exporting four selected files on the left (header **Export all cases**, status line **3 cases exported, 1 skipped**), and the downloaded `pipememory_saved_cases.csv` open in a spreadsheet-style table on the right with the three valid rows and the skipped invalid file note.

## Notes

- `~/PersonalBrain` is still missing, so no vault writes were made.
