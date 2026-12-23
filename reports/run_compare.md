# Compare a finished run with the last saved run of the same case

## Result

When a run finishes and a saved case with the same name is on this device, one plain line now sits under the answer box. It compares the shown 90% range with the latest saved run of that case and adds no new chart or panel.

## Behaviour

- **Saved case found:** the line reads `Last saved on <date>: <range> µg/L. This run is higher/lower/wider/narrower by <amount>.` The date is the saved date (`YYYY-MM-DD`). The range uses the same low and high figures and the same range wording as the answer (`fmtR`, en dash, answer unit). The line sits in one `<p id="run-compare" class="run-compare">` directly under the answer sentence.
- **Same shown range:** when both shown figures match, the line reads `This run is the same as the last saved one.` Raw differences below the shown precision do not count: the compare uses the rounded figures the answer shows.
- **No saved case:** with no saved case of that name, a blank name, a missing saved date or an incomplete range, nothing is rendered.
- **Latest same-name saved case:** records come from the saved-case list on this device; the newest `saved_at` wins, with a later stored row winning a tie (matching the All cases order). The range comes from the stored `case_text` result when present, with the summary low/high fields as fallback.
- **Higher, lower, wider, narrower:** both shown ends strictly higher gives higher; both strictly lower gives lower; otherwise a larger width gives wider and a smaller width gives narrower. Higher and lower amounts are the midpoint shift; wider and narrower amounts are the width change, using the greater shown precision.
- **Example data:** built-in Field example data, the Custom placeholder example and the sample case never show the line, even if a saved case has a matching name. The screen-only guard checks the Field example notice and the Custom sample/example flags.
- **No effect elsewhere:** reading a saved case, opening from All cases, CSV export, the report pack, `/api/report` and `/api/report-file` keep their existing words, figures and file names. The compare line is not added to any export, report pack or print report; backend export/report files are unchanged.
- **Accessibility and widths:** the line is plain text in one paragraph with no links, buttons or child elements, so a screen reader reads it in one go. At 390 px it wraps inside the answer box with zero page horizontal scroll; at 1280 px it stays in the answer box. Larger text scaling is inherited and `overflow-wrap: anywhere` prevents sideways scroll.
- **Local only:** the new module is pure JavaScript with no imports, storage, fetch or outside request. Version stays at 0.2.

## Files changed

- `web/js/run_compare.js` (new): pure helpers for the saved date, latest same-name case, stored range with summary fallback, shown-range formatting, comparison and exact line wording.
- `web/js/app.js`: imports the helper, reads the saved-case list and current case name, suppresses example data (Field example, Custom placeholder example and sample case), and renders the escaped line under the answer in `renderGlance()`.
- `web/js/sample_case.js`: clears the Custom placeholder-example flag when the sample case fills or resets the form.
- `web/css/app.css`: `.run-compare` styling with wrapping, display-text scaling and a small-screen size.
- `web/app.html`: Help paragraph beside the saved-case notes describing the line, equal case, example rule and unchanged export/report pack/print report.
- `README.md`, `docs/Using PipeMemory.md`: one short paragraph in the saved-cases area with the same user-facing rules.
- `CHANGELOG.md`: one new line in the version 0.2 entry and the updated suite count.
- `tests/test_run_compare.py` (new): no saved case shows nothing; higher, lower, wider, narrower and equal lines; shown-range-only compare; latest saved selection and tie; `case_text` range and summary fallback; date; example-data and wiring guards; Help/README/docs/changelog checks; export, report pack, print report and report file unchanged.
- `reports/run_compare.md` (this report).

## Tests and checks

- Focused tests: `16 passed` for `tests/test_run_compare.py`, `tests/test_whats_new.py` and `tests/test_offline.py`; after the final example-guard change, `23 passed` for those files plus `tests/test_example_data.py` and `tests/test_sample_case.py`.
- Full suite after the final example-guard change: `547 passed, 2 xfailed, 1 warning in 227.85s`.
- `node --input-type=module --check` passed for `web/js/app.js`.
- Node module checks passed for no saved case, all four comparison directions, equal shown range, latest saved selection, saved range fallback, dates and range formatting.
- Headless Chromium at 1280 × 900 and 390 × 844: opened **All cases**, opened `well-alpha.json`, and confirmed the line `Last saved on 2026-12-22: 3.16–5.50 µg/L. This run is the same as the last saved one.` matches the answer range `3.16–5.50 µg/L`. Changed the forecast day to 63 and ran again: the answer showed `2.93–5.34 µg/L` and the line changed to `Last saved on 2026-12-22: 3.16–5.50 µg/L. This run is lower by 0.20 µg/L.` At both widths page `scrollWidth` equalled `innerWidth`; `#run-compare` was a `P` with 0 children, 320 px wide inside the 390 px viewport and 418 px inside the 1280 px viewport, with no element overflow. No page errors. Screenshots use this same saved case and run.
- Example data browser check: loaded the 40-row Field example and ran it; zero `#run-compare` elements appeared. With the saved name `well-alpha.json` forced while the example was loaded and refreshed, zero `#run-compare` elements still appeared, confirming the Field example guard. For the Custom placeholder example, opened `well-alpha.json` (line visible), clicked **Load an example**, confirmed the line disappeared immediately and stayed absent after running; the sample case guard uses the same check on the `sample` flag.
- Export, report pack and report checks: `/api/cases/export` kept the 20-column header with the saved forecast low/high values and no compare text; `/api/report-file` and `/api/report` kept their existing report wording and no compare text; the report pack page kept the exact report body and had no compare text. Server report/export files and saved-case modules contain no compare wording.
- `~/PersonalBrain` is still missing, so no vault writes were made.

## Screenshots

- `screenshots/run_compare_same_1280.png` — answer box at 1280 px after opening `well-alpha.json`, with the same-as line under the answer.
- `screenshots/run_compare_changed_1280.png` — answer box at 1280 px after changing the forecast day to 63 and running again, with the lower-by line under the answer.
- `screenshots/run_compare_same_390.png` — the same equal-range line at 390 px, wrapped inside the answer box with no sideways scroll.
- `screenshots/run_compare_changed_390.png` — the same lower-by line at 390 px, wrapped inside the answer box with no sideways scroll.
