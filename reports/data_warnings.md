# Data warnings

## What changed

- Added a **Load field data file** button and hidden CSV file picker to Field chapter 2, with the file name and warning list shown above the Field table (`#field-file-host`). The local endpoint `POST /api/field/parse_csv` reads the file; no outside request is made. Accepted columns are a day column (`day`, `sample_day`, `sample_day_days`, `flush_day`, `t_start_days`, `t_start`) and a value column in µg/L (`value`, `result`, `measured_value`, `benzene_ug_l`, `value_ug_l`, `value_ug_per_l`), with optional `stagnation_hours` (default 72) and `detection_limit` (default 0.5); `#` comments are allowed; limit 40 rows and 50 kB.
- When a file is loaded, the server checks the raw rows and returns a plain warning line for each finding. The app shows the file name, a **Data warnings** card under it, a small count line such as `4 data warnings`, and a plain bullet-free list with one line per warning. There is no table, no `tabindex`, and no focusable element in the list. The card uses the existing warning callout style.
- Checks, in this order:
  1. Fewer than 6 measurement points — for example `Fewer than 6 measurement points: 4 found.`
  2. Gap of more than 60 days between neighbouring points — for example `Gap of 84 days between day 12 and day 96.`
  3. Same day listed twice — for example `Day 12 is listed twice.`
  4. Value of zero or below zero — for example `Value 0 µg/L on day 8 is zero or below zero.` A negative value adds `; the run uses 0 µg/L.` and the run uses 0, not a stopped run.
  5. Every value the same to the last digit — for example `Every value is the same: 1.23456789 µg/L on all 6 points.` Values that differ only beyond the stored digits are not flagged.
  6. First sample day after the last sample day — for example `First sample day (day 30) is after the last sample day (day 20).`
- Warnings never stop the run. Duplicate days keep the first row for the solver; zero values run unchanged; negative values run as 0 µg/L. A loaded file with later days also sets the Field forecast day to leave room after the loaded data (`min(365, max(57, ceil(last sample end + 6)))`), defaulting to day 57 as before; the Field solver, saved-case validation, open-case, run-all and sample wait check carry this optional `forecast_day` without changing default day-57 behavior. The test file uses days 8, 12 and 96, giving forecast day 105.
- Warnings are not part of the result object. They never change the forecast numbers, the plan, diagnostics, the report words, the markdown export, the print report, `/selfcheck`, saved-case export, run all saved cases or the sample wait check. The file bar and warning host are hidden in print CSS.
- Screen reader and keyboard: the warning list gets one announcement when it appears, such as `Data warnings: 4 data warnings in field_warn_case.csv.` For a warning file this line replaces the normal `Run started` line, then the finished-run line follows as usual; a clean file shows `No data warnings.` and keeps the normal run lines. The list takes no focus and has no focusable children. File read or parse errors show a plain warning line under the file name with `role="alert"` and leave the current case in place.
- No new dependency; `web/js/field_file.js` is local only and has no imports.
- Files changed: `webapp/service.py`, `webapp/casefile.py`, `app.py`, `web/js/field_file.js` (new), `web/js/app.js`, `web/css/app.css`, `CHANGELOG.md`, `tests/test_data_warnings.py` (new), `reports/data_warnings.md`, `screenshots/data_warnings_1280.png`, `screenshots/data_warnings_390.png`.

## Test result

- New test file `tests/test_data_warnings.py` — 3 tests:
  1. Loads a CSV with fewer than 6 points, an 84-day gap, a duplicate day and a zero value (`day,value`: 8/0, 12/2.4, 96/4.2, 12/5.5). Gets exactly the four expected warnings, keeps 3 observations (day 8 = 0, day 12 = 2.4, day 96 = 4.2), sets forecast day 105, and runs the case through `/api/field/analyze`. Compares the result with the same run without the file check: forecast, plan, diagnostics, answer rests on, bands, strategies and histories are identical, and no warning text appears in the result, report HTML or markdown export. Also checks saved-case save/open, run all saved cases (`PASS`, `Day 105:` range) and the sample wait check (5 rows, own-wait row matches the main forecast range).
  2. Checks each warning rule separately, negative values parsing and running as 0, a clean file giving no warnings, near-equal values not flagged as all the same, and the first-after-last line.
  3. Checks the UI module is local only with no dependency, shows the escaped file name, warnings under it, title, count line above the plain list, one line per warning, no table or focusable elements, and print hiding; also checks the single announcement helper and the app start-line wiring.
- Focused run: **75 passed, 2 deselected, 1 warning** (`tests/test_data_warnings.py`, `tests/test_app_api.py`, `tests/test_case_file.py`, `tests/test_sample_wait_check.py`, `tests/test_whats_new.py`, `tests/test_keyboard_and_screen_reader.py`, `tests/test_offline.py`).
- Doc-guard tests: **2 passed, 5 deselected, 1 warning**.
- Full suite: **467 passed, 2 xfailed, 1 warning in 220.64s (0:03:40)**, exit 0.
- Browser check in headless Chromium at **1280** and **390** px with the local app and the 4-row file above:
  - File name `Field data file: field_warn_case.csv` sits above the **Data warnings** card; count line `4 data warnings` sits above four plain list lines: `Fewer than 6 measurement points: 4 found.`, `Gap of 84 days between day 12 and day 96.`, `Day 12 is listed twice.`, `Value 0 µg/L on day 8 is zero or below zero.`
  - The list has no table, no `tabindex`, zero focusable elements, and the active element is not inside it.
  - Live region changes at 1280: `Data warnings: 4 data warnings in field_warn_case.csv.` once, then `Run finished. Day-105 forecast 0.649–0.998 µg/L. 1 test in the plan. Model mismatch.`; at 390 the same warning line once and the same finished line. No `Run started` line replaced the warning line.
  - The loaded case still runs: Field table shows 3 kept rows (day 8 / 0, day 12 / 2.4, day 96 / 4.2), forecast is `day-105 forecast ... 0.649–0.998 µg/L`, and the sample wait check host is present.
  - No sideways scroll: at 1280 page 1280/1280, body 1280/1280, host 452/452, bar 452/452, warning card 450/450, narrative 540/540; at 390 page 390/390, body 390/390, host 354/354, bar 354/354, warning card 352/352, narrative 390/390.
  - Zero outside requests, zero page errors, zero console errors.

## Pictures

- `screenshots/data_warnings_1280.png` — the loaded file name and the **Data warnings** card with the count line and four plain warning lines at 1280 px.
- `screenshots/data_warnings_390.png` — the same list at 390 px, fitted inside the phone viewport with no sideways scroll.

## Notes

- The browser check caught that the warning live line was initially overwritten by `Run started` before a screen reader could pick it up; the warning line now replaces the start line for a warning file, and the browser check confirms it is announced once at both widths.
- `~/PersonalBrain` is still missing, so no vault writes were made.
