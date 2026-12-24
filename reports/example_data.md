# Example data

## What changed

- Added `TRY AN EXAMPLE` as the first button in step 1 of **Your first run**, before `LOAD A FILE`. It loads a built-in 40-row teaching data set from the local module `web/js/example_data.js` (no imports, no fetch, no outside request, no dependency).
- The example is made up: flush days start close together (3-day gaps) and spread out (up to 14-day gaps), every row has one stagnation time (72 h), one detection limit (0.5 µg/L), 24 detected values above 0.5 and 16 non-detects (`<0.5`, shown as ND in the app). Row numbers are made up to teach the workflow, not real measurements.
  - File name shown everywhere: `Example data (40 made-up rows)`.
  - Flush days: `0, 3, 6, 9, 12, 15, 18, 21, 24, 27, 30, 33, 37, 41, 45, 49, 53, 57, 61, 65, 70, 75, 80, 85, 90, 96, 102, 108, 114, 120, 128, 136, 144, 152, 160, 170, 180, 190, 200, 214`.
  - Values: `13.23, 8.75, 7.37, 4.96, 3.98, 3.1, 2.69, 2.4, 2.29, 1.48, 1.52, 1.51, 1.4, 1.56, 1.05, 1.23, 0.89, 0.93, 0.89, 0.74, 0.57, 0.77, 0.57, 0.62, <0.5` from day 90 onward (16 rows).
- Loading the example runs the normal local `POST /api/field/parse_csv` check, then sets the fixed example setup: geometry `HDPE A 3/4in`, budget 3, objective `qoi_var`, threshold 5 µg/L, sample wait 72 hours, limit unit µg/L, flush log unconfirmed, and forecast day 300 so the run has a non-empty plan. The read-time number is removed from the example's Data check so its note and report do not vary with machine speed.
- While the example is loaded:
  - Above the Field table, the exact line `This is example data. It is not your own data.` is shown with `LOAD YOUR OWN FILE` beside it. `LOAD YOUR OWN FILE` opens the same local file picker as the existing load button. Table source cells also say `example`.
  - `SAVE CASE` is disabled, with screen-reader name and title `Save case is off while example data is loaded.`
  - The All cases report pack button is disabled, stays labelled `SAVE REPORT PACK`, with screen-reader name `Save report pack is off while example data is loaded.` The guard also holds if an old example result is still on screen, and the pack action refuses again if called directly.
  - Exporting results as CSV (wait-check table CSV, Data problems CSV when present) and plan/state exports are not blocked. Wait check, methods note, print report, saved report file, result chart, add/edit rows, data check and all other features work normally.
- The methods note, print report and saved report file say `Example data` because the example's Data check / methods-note file name is `Example data (40 made-up rows)`. No backend wording was changed: replacing that name with a real file name gives identical output text, and no read-time sentence is added.
- A real file replaces the example through the normal file load path: the banner/line disappears, the Data check block shows the real file name, the old example result is cleared, the example rows are replaced by the real rows, and the `SAVE CASE` / pack blocks are removed. A failed real file after the example resets the rows to the usual default row instead of leaving unlabeled example rows.
- `CLEAR FILE` on the example resets to the usual default row and clears the example result, so an example result cannot be saved afterwards. Reloading the page with no real file does not restore the example: the example is never written to pending Data check or last-run storage, and the Field tab starts with the usual default one row. The example row data is not restored from local storage.
- The example is deterministic: repeated runs give the same numbers, plan, warnings, methods note and fixed wait answer. The only differing backend field is the wall-clock diagnostic `runtime_s`, which is not shown in the app.
- Files changed: `web/js/example_data.js` (new), `web/js/app.js`, `web/js/first_run.js`, `web/js/cases_all.js`, `web/app.html`, `web/css/app.css`, `CHANGELOG.md`, `tests/test_example_data.py` (new), `reports/example_data.md`, `screenshots/example_data_1280.png`, `screenshots/example_data_390.png`.

## Fixed example numbers (for checking)

Parse check: 40 rows read / 40 used, no data warnings.

Forecast day 300, 72 h sample wait, `HDPE A 3/4in`, budget 3, objective `qoi_var`, threshold 5 µg/L:

| Quantity | Value (µg/L unless noted) |
|---|---|
| q05 | 0.02665 |
| q25 | 0.04729 |
| q50 (median) | 0.05748 |
| q75 | 0.06455 |
| q95 | 0.2876 |
| p_exceed | 0.0 |
| Model mismatch | false |
| Plan | rank 1 day 294, 3 d stagnation; rank 2 day 291, 3 d; rank 3 day 288, 3 d |
| Answer warnings | `Only ~6 effective physics scenarios remain; results are coarse.` and the model-limit warning about batch exposure / sealed outer wall |

Displayed result line: `day-300 forecast ... 0.027–0.288 µg/L (90% interval, simulated) · next test: flush on day 294, 3 d stagnation`.

Fixed sample wait check (5 waits, base wait 72 h; summary `Sample wait check: 5 waits checked.`, `no_real_difference = false`):

| Wait (hours) | Day forecast range | Change from own wait (low / high) |
|---|---|---|
| 72 | Day 300: 0.027–0.288 µg/L | 0.00 / 0.00 µg/L (own wait) |
| 96 | Day 300: 0.028–0.309 µg/L | 0.00 / +0.02 µg/L |
| 144 | Day 300: 0.029–0.338 µg/L | 0.00 / +0.05 µg/L |
| 240 | Day 300: 0.030–0.371 µg/L | 0.00 / +0.08 µg/L |
| 2000 | Day 300: 0.018–0.414 µg/L | -0.01 / +0.13 µg/L |

Exact wait-check CSV (also downloadable from the wait-check table):

```csv
Sample wait (hours),Day forecast range,Change from own wait (low / high)
72,Day 300: 0.027–0.288 µg/L,0.00 / 0.00 µg/L
96,Day 300: 0.028–0.309 µg/L,0.00 / +0.02 µg/L
144,Day 300: 0.029–0.338 µg/L,0.00 / +0.05 µg/L
240,Day 300: 0.030–0.371 µg/L,0.00 / +0.08 µg/L
2000,Day 300: 0.018–0.414 µg/L,-0.01 / +0.13 µg/L
```

Methods note example sentence: `Data source: Field scenario; field data file Example data (40 made-up rows) (values not verified). Number of points: 40. File check: 40 rows read; 40 rows used. Sample wait check: 40 rows used. Sample wait: 72 hours. Forecast day: day 300. ... Day-300 forecast range: 0.0267–0.29 µg/L (90% range, simulated model output).`

## Tests

- New `tests/test_example_data.py` (4 tests):
  1. Module data and keyboard-ready step 1: local-only module (no imports, fetch, storage, `/api/`, outside URL); 40 data rows with close early days and spreading later gaps, one 72 h stagnation, one 0.5 µg/L limit, values above and below the limit, 16 non-detects; `TRY AN EXAMPLE` first in step 1 as a native enabled button; Node harness checks both step 1 buttons call `onGo` with the right action and the old single-button fallback still binds.
  2. Fixed analysis and wait check: parse 40 rows; repeated analyze results equal excluding `runtime_s`; exact quantiles, p_exceed 0, mismatch false, plan days 294/291/288, coarse-scenario and model-limit warnings; exact 5 wait-check rows, summary, CSV, no-difference flag and help text.
  3. Methods note, print report and saved report file say `Example data`; replacing the name with a real file name gives identical note/report text (nothing else changed); no read clock sentence; export/wait-check CSV paths are not blocked.
  4. Notice line/button above the table, loader local-only and never stores pending/last-run storage, clear pending check, real-file replacement and failed-file reset, `CLEAR FILE` reset, save/pack guards and pure pack button state, CSS wrapping/scaling/high-contrast/390/print rules, changelog words and unchanged older words.
- Focused existing regression run (first run, data check, add row, methods note, report file, All cases, report pack, glossary, Data problems): **22 passed, 1 warning**.
- New example tests: **4 passed, 1 warning**.
- Full suite: **538 passed, 2 xfailed, 1 warning in 175.08s**, exit 0.
- Doc-guard tests (`lab_kit_and_readme_install_note` and `docs_have_no_hard_test_count_or_sha`): **2 passed, 5 deselected**.

## Browser check

Headless Chromium against the local server on `127.0.0.1:8775` at **1280 × 900** and **390 × 844**, fresh contexts per width. The intro and `TRY AN EXAMPLE` were reached using real Tab / Enter keyboard navigation only; the hidden Field file input was set with Playwright's file selection to simulate a user picking a real file. 63 checks passed.

- At 1280: keyboard Tab reached `TRY AN EXAMPLE` in step 1; Enter loaded 40 rows. Exact line and `LOAD YOUR OWN FILE` appeared above the Field table. `SAVE CASE` was disabled with screen-reader name and title `Save case is off while example data is loaded.`; `#all-cases-pack` was disabled with screen-reader name `Save report pack is off while example data is loaded.` and text `SAVE REPORT PACK`.
- Keyboard Recompute gave the fixed answer, fixed 5-row wait check, methods note saying `Example data`, wait-check CSV download with the exact table rows, print report popup saying `Example data` (source line `Data came from: Example data (40 made-up rows)`), and saved report file download saying `Example data` (suggested name `pipememory-report-Example-data-40-made-up-rows.html`). A second Recompute produced the same displayed result and wait table.
- Reload with no real file: usual default one row, no banner/line, `SAVE CASE` back on, pack button aria-label `SAVE REPORT PACK`, no pending Data check, and the saved last run was the normal default (no `Example data` / `data_file` null).
- Loading a real 6-row file after the example: banner/line removed, 6 rows with no `example` source, Data check block showed `real_example_check.csv`, `SAVE CASE` enabled and pack block removed; the old example methods note was cleared and the page showed the usual `The data changed. Run again.` state.
- At 390: steps were collapsed first; keyboard opened `SHOW STEPS`, then Tab reached `TRY AN EXAMPLE`; loading gave 40 rows, exact line/button, both off buttons with reasons. Banner bounds `18–372` inside 390 px, first-run panel `18–372`, table `18–372`; no sideways scroll (`scrollWidth = 390`).
- At 1280 no sideways scroll (`scrollWidth = 1280`) before and after the run and after reload/real file. Zero outside requests, zero page errors, zero console errors.

## Pictures

- `screenshots/example_data_1280.png` — 1280 px with the example loaded: notice line `This is example data. It is not your own data.` above the Field table with `LOAD YOUR OWN FILE`, example rows, and disabled `Save case`.
- `screenshots/example_data_390.png` — 390 px with the example loaded: wrapped notice line and `LOAD YOUR OWN FILE`, 40-row table in the narrow column, no sideways scroll, and the toast `Example data loaded: 40 made-up rows.`

## Notes

- No new dependency; no outside request; backend Python files were not changed.
- `~/PersonalBrain` is still missing, so no vault writes were made.
