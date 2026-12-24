# Cleanup pass — PR #14

Base branch: `freebuff/noise-case-study` at `0ea968e`. Working branch: `freebuff/real-data-safety-fixes`.
App version stays 0.2. No feature, limit, default or file format was changed. No figure printed by the app was changed.

`~/PersonalBrain` is missing (`~/PersonalBrain/06-System/System-Map.md` does not exist), so no vault notes were read or written.

## Files touched

- Docs: `CHANGELOG.md`, `README.md`, `lab_kit/INSTALL.md`, `results/sensitivity_band_study.md`, `reports/cleanup_pass.md` (new).
- Web UI: `web/js/app.js`, `web/js/cases_all.js`, `web/js/cases_import.js`, `web/js/cases_run.js`, `web/js/display_options.js`, `web/js/example_data.js`, `web/js/first_run.js`, `web/js/methods_note.js`, `web/js/report_file.js`, `web/js/result_chart.js`, `web/js/wait_check.js`.
- Server: `webapp/casefile.py`, `webapp/service.py`.
- Scripts: `scripts/all_five_misses.py`, `scripts/bias_study.py`, `scripts/long_wait_median_study.py`, `scripts/option_not_used_check.py`, `scripts/real_data_check.py`, `scripts/sensitivity_band_study.py`, `scripts/stagnant_flow_check.py`.
- Tests: `tests/test_a11y_audit.py`, `tests/test_all_cases.py`, `tests/test_case_rename.py`, `tests/test_case_search.py`, `tests/test_check_copy.py`, `tests/test_custom_mode.py`, `tests/test_example_data.py`, `tests/test_first_run.py`, `tests/test_limits.py`, `tests/test_long_files.py`, `tests/test_result_chart.py`, `tests/test_run_all_cases.py`, `tests/test_run_compare.py`, `tests/test_run_speed.py`, `tests/test_sample_wait_check.py`, `tests/test_whats_new.py`.

## On-screen messages changed

The same verb now applies to the same action everywhere: `EXPORT` for exported files and `SAVE` or `OPEN` where those are the action words. Error lines that had no next step now end in `Try again.` A final period in the reason is removed before that suffix so the result has one period.

| File | Old | New |
|---|---|---|
| `web/js/app.js` | `Problem rows downloaded: <filename>` | `Problem rows exported: <filename>` |
| `web/js/app.js` | `Investigation plan downloaded` | `Investigation plan exported` |
| `web/js/cases_all.js` | `All cases downloaded: <filename>` | `All cases exported: <filename>` |
| `web/js/wait_check.js` | `Reruns this case with the case's own wait, then +24, +72 and +168 hours, and the 2000-hour cap. Every wait stops at 2000 hours.` | `Reruns this case with the case's own wait, then +24, +72 and +168 hours. Every wait stops at 2000 hours.` |
| `web/js/cases_import.js` | `The case file could not be saved.` | `The case file could not be saved. Try again.` |
| `web/js/cases_import.js` | `The case file could not be opened.` | `The case file could not be opened. Try again.` |
| `web/js/cases_import.js` | `The case could not be added to the saved list.` | `The case could not be added to the saved list. Try again.` |
| `web/js/cases_import.js` | `The case file could not be read.` | `The case file could not be read. Try again.` |
| `web/js/cases_import.js` | `The case could not be restored.` | `The case could not be restored. Try again.` |
| `web/js/cases_import.js` | `Import failed: the file could not be read.` | `Import failed: the file could not be read. Try again.` |
| `web/js/cases_import.js` | `Import failed: <reason>` | `Import failed: <reason>. Try again.` |
| `web/js/cases_run.js` | `Run failed: <reason>` | `Run failed: <reason>. Try again.` |
| `web/js/methods_note.js` | `Methods note could not be built: <reason>` | `Methods note could not be built: <reason>. Try again.` |
| `web/js/report_file.js` | `Report file could not be built: <reason>` | `Report file could not be built: <reason>. Try again.` |
| `web/js/report_file.js` | `Report file could not be built: the app gave an unexpected answer.` | `Report file could not be built: the app gave an unexpected answer. Try again.` |
| `web/js/wait_check.js` | `Sample wait check could not run: <reason>` | `Sample wait check could not run: <reason>. Try again.` |
| `web/js/app.js` | `Case failed to open: <reason>` | `Case failed to open: <reason>. Try again.` |
| `web/js/cases_all.js` | `Case failed to open: <reason>` | `Case failed to open: <reason>. Try again.` |
| `web/js/app.js` | `Report failed: <reason>` | `Report failed: <reason>. Try again.` |
| `web/js/app.js` | `Limits print failed: <reason>` | `Limits print failed: <reason>. Try again.` |
| `web/js/app.js` | `Export failed: <reason>` (Export plan) | `Export failed: <reason>. Try again.` |
| `web/js/app.js` | `Export failed: <reason>` (Export all cases) | `Export failed: <reason>. Try again.` |
| `web/js/app.js` | `Compare failed: <reason>` | `Compare failed: <reason>. Try again.` |
| `web/js/app.js` | `Case not opened. The file could not be read.` | `Case not opened. The file could not be read. Try again.` |
| `web/js/cases_all.js` | `Report pack failed: <reason>` | `Report pack failed: <reason>. Try again.` |

Pinned messages quoted in the docs and tests (for example `The case could not be deleted.`, `The case could not be renamed.`, `That name is already used.` and `This is not a PipeMemory case file.`) were left unchanged.

## Docs, labels and comments fixed to match the app

- `README.md`: footer switch label `**Use old slow path (comparison only)**` -> `**Use old slow path (comparison only; off by default)**` (the exact label in `web/app.html`); removed the wrong `(next to **Save case**)` parenthetical on the Report button.
- `lab_kit/INSTALL.md`: `http://localhost:8000/app` -> `http://127.0.0.1:8000/app` to match the address printed by `run_local.py`; removed the same wrong Report button parenthetical.
- `web/js/result_chart.js`: comment `formatRange in app.js` -> `fmtR in app.js`.
- `scripts/sensitivity_band_study.py` and `results/sensitivity_band_study.md`: missing reference `results/summary_matrix.md` -> existing `results/summary_matrix.json`.

## Small code and test cleanups

- Removed unused exports and helpers: `ALL_CASES_TITLE`, `ALL_CASES_SELECT_ALL`, `DISPLAY_TITLE`, unused `prefs` parameter of `displayClasses`, `EXAMPLE_ROW_COUNT`, six unused `FIRST_RUN_*` label constants, JS `WAIT_CHECK_KEYS`, unused `html as _html` import, unused `clear_option_sensitivity_cache()`, unused `build_commit` import in `webapp/casefile.py`, unused `SAMPLE_WAIT_CAP`.
- Scripts: removed unused `sys`, `top`, `top_text`, `CASE_LABEL`, `_share`, `base_by_wait`, `soak_target`, `aad`; removed debug `print(md)`; replaced the dead `if False else` branch in `scripts/option_not_used_check.py`.
- `web/js/first_run.js`: hidden state now sets and removes the `hidden` attribute cleanly instead of writing `hidden="null"`.
- Tests: removed dead `_export_csv`, unused `APP_HTML`, unused `pytest` imports in two files, the `test_run_speed.py` `__main__` block and its unused `pytest` import; removed the placeholder `'headers.join'` skip in `test_all_cases.py`; tightened weak `or` assertions in `test_case_search.py` and `test_example_data.py`; corrected the ramp prior-weight docstring in `test_custom_mode.py`; updated the removed duplicate-label check in `test_first_run.py`; removed the stale `in this step` comment in `test_result_chart.py`; updated `test_all_cases.py` for `All cases exported`.

## Tests added

- `tests/test_run_compare.py::test_compare_line_uses_mg_per_litre_and_ignores_saved_record_without_valid_range`: covers the `mg/L` unit and a saved record with no valid range (shows no line).
- `tests/test_check_copy.py::test_check_copy_short_line_fallbacks_and_failure_summary`: covers `shortLine` missing-answer and missing-range wording and the failing `summaryLine`.
- `tests/test_limits.py::test_limits_plain_text_falls_back_when_dialog_is_missing_or_broken`: covers `limitsPlainText(null)` and a dialog that throws.
- `tests/test_run_all_cases.py::test_run_all_running_line_singular_and_limit_fallback`: covers `runningLine(1)` / `runningLine(2)` and an invalid run limit falling back to the default cap.
- `tests/test_whats_new.py::test_whats_new_blocks_keep_paragraphs_and_subheadings`: covers `_blocks()` for paragraphs, subheadings, list items and markdown cleanup.

## Checks

- Full suite: `.venv/bin/python -m pytest -q` -> **552 passed, 2 xfailed, 1 warning in 164.79s**.
- Doc guard tests: `.venv/bin/python -m pytest tests/test_offline.py tests/test_whats_new.py -q` -> **14 passed, 1 warning in 2.96s** (run after this report).
- JavaScript syntax check: `node --check` on the changed JS files -> passed.
- Python compile check on changed backend and script files -> passed.

## Bugs found but left alone

1. **Old saved case name survives starting fresh or loading new data** (`web/js/app.js`).
   `startFreshCustom()` (line 337), `resetSampleCase()` and the custom example/CSV/EPA loaders reset fields but do not clear `S.caseFileName`. After opening a saved case, a later fresh or new-data run can show the compare line against the old saved case and the report file can use the old file name. Smallest fix: set `S.caseFileName = null` in each fresh/new-data loader.
2. **Saved-case writes fail without telling the user** (`web/js/cases_import.js`, lines 369-370 and `runImport`).
   `persistSaved()` calls `writeSavedCases()` and ignores its false return, and `runImport` does the same, so add, edit-note and import paths can report success when browser storage refused the write. Smallest fix: return the boolean from `writeSavedCases()` through `persistSaved()` and the callers, and show a `Try again.` error line when it is false.
3. **Self-check failure asks for a version it then hides** (`web/js/selfcheck.js`, lines 30-31).
   The failure text says `Send back the app version`, but the catch block replaces `#sc-version` with `PIPEMEMORY` and throws the version and build away. Smallest fix: keep the version line if it was already rendered, or change the failure text to ask for the build another way.
4. **Non-numeric `PIPEMEMORY_PORT` crashes the start script** (`lab_kit/run_local.py`, lines 33 and 97).
   `int(os.environ.get("PIPEMEMORY_PORT", "8000"))` raises an uncaught `ValueError` for text input. Smallest fix: catch `ValueError` and exit with `PIPEMEMORY_PORT must be a whole number from 1024 to 65535.`
5. **Stale test counts and JS scope in the real-data result** (`scripts/real_data_check.py`, lines 46-47; `results/real_data_check.md`, lines 96-97).
   The script writes hardcoded `322 passed ... (87.32 s)` and `node --check ... (app.js and cinema.js)` into the result file. Those numbers and files are out of date and do not match the current suite (now 552 passed) or full JS check. Smallest fix: remove the hardcoded constants and regenerate the result, or write the measured result for the current run.

The unused vendor duplicate `web/vendor/d3/d3_7.9.0_esm.js`, vendor source-map comments without map files, and unreferenced screenshots were also left alone as vendor/generated assets, outside this pass.
