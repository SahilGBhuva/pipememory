# Long Field data files

## What changed

- **5,000-row Field limit and honest cut.** `webapp/service.py` now has `FIELD_FILE_MAX_ROWS = 5000` and `FIELD_FILE_MAX_CHARS = 900_000`. `parse_field_csv` reads only the first 5,000 data rows, measures the read time with `perf_counter`, and returns `rows_in_file`, `truncated` and `read_seconds` at the top level. The existing `data_check` dict for small files is unchanged. `field_analyze` accepts up to 5,000 observations (`FIELD_MAX_OBS = S.FIELD_FILE_MAX_ROWS` in `app.py`), and `CsvReq.text` accepts up to 900 kB; Custom CSV keeps its 40-row and 50 kB limits.
- **Same small numbers.** `src/inference/ensemble.py` has a streamed observation `update` branch for more than 40 observations so 5,000 rows do not build a giant `(P,C,N)` tensor; the 40-or-fewer path is untouched. All other analysis code is unchanged.
- **Time line under the Data check.** `web/js/field_file.js` adds `Read N rows in X s.` under the Data check summary for every accepted field file, using the real row count and measured `read_seconds` (for example `Read 5,000 rows in 0.04 s.`). `formatRowCount` and `formatSeconds` keep the wording readable; the line is `.data-check-time`.
- **Cut line above 5,000 rows.** A 6,000-row file is still accepted. `fieldFileHtml` shows the exact line `This file is long. The tool reads the first 5,000 rows.` below the time line (`#data-check-cut`), and only the first 5,000 rows are stored, previewed and available to Recompute. The pending Data-check storage record keeps the same row count, time and cut flag, so a refresh restores the line too. The file is never partly read without the line.
- **Methods note and print report.** `methods_note_text` accepts optional `rows_read`, `read_seconds`, `rows_in_file` and `truncated` and adds one sentence after the data source:
  - `File check: 5,000 rows read in 0.8 s; 5,000 rows used.`
  - `File check: file has 6,000 rows; the tool reads the first 5,000 rows in 0.8 s; 5,000 rows used.`
  `app.py`, `webapp/report.py`, `web/js/methods_note.js` and `web/js/report_file.js` pass these optional fields through to the note and print report. Old callers that omit them get the exact prior wording. The last-run storage schema is unchanged.
- **Keyboard and screen reader.** The existing live region announces the read once (`Data check: 5000 rows read from …`) and adds one separate cut announcement after it (`This file is long. The tool reads the first 5,000 rows.`) only when `truncated` is true. A 5,000-row file announces only the read; a 6,000-row file announces read then cut.
- **Keeping the page quick.** Parsing and analysis already run in local API endpoints, so the page-thread cost was drawing the Field table. For a long record the Data check now paints first with an empty body; the table body is filled on the next frame with one deferred read-only row list (no 5,000 editable inputs, no repeated table reflow). Long records show the explicit line `Long record: all 5,000 rows are shown read-only so the page stays quick. Press Recompute to run all rows.` Files with 200 rows or fewer keep the existing editable table, row edits and delete buttons. All 5,000 observations stay in `S.field.obs`, so Recompute uses every row. The 3D pipe animation now shows `Pipe animation is not available for a long Field record.` instead of failing, and the rest of the result, chart, methods note, wait check section and last-run storage continue as before.
- **Docs and test.** Added `tests/test_long_files.py`, a new first `CHANGELOG.md` entry (keeping the prior feature words required by existing changelog tests), and a README note that long Field records show all rows read-only while small files stay editable.
- No new dependency and no outside request. Changed files: `app.py`, `src/inference/ensemble.py`, `webapp/service.py`, `webapp/report.py`, `web/js/field_file.js`, `web/js/app.js`, `web/js/methods_note.js`, `web/js/report_file.js`, `web/css/app.css`, `CHANGELOG.md`, `README.md`, `tests/test_long_files.py`, `reports/long_files.md`, `screenshots/long_files_1280.png`, `screenshots/long_files_390.png`.

## Small case before and after

Before editing, I ran the 7-row Field file (`day,value`: `0,1.5` through `24,7.5`, budget 3, 72 h, forecast day 57) and saved `/tmp/small_before.json`. After the change, the same request gives the same numbers; `tests/test_long_files.py` embeds the before values in `SMALL_BEFORE` and asserts equality for:

- `qoi.quantiles`: q05 `1.536`, q25 `1.792`, q50 `1.842`, q75 `2.042`, q95 `2.045`; `prior_quantiles` q05 `0.0005079`, q25 `0.01492`, q50 `0.8755`, q75 `51.64`, q95 `1547.0`; `p_exceed` `7.338e-62`; `t_start` `57.0`, `tau` `3.0`, `threshold` `5.0`.
- Plan: `(48,3,0.003517,0.006839,0.3187)`, `(51,2,0.002027,0.004514,0.3109)`, `(39,3,0.001067,0.003572,0.193)`.
- Strategies, forecast bands, prior bands, `obs_fit.q50` and diagnostics (`n_obs=7`, `ess=2.233`, `best_chi2=270.3`, `mismatch=True`, `n_scenarios=27000`, `sigma=0.15`, `dl=0.5`) all match exactly.
- Default one-point Field analysis still has `n_obs == 1`, and the print report still contains **Methods note**.

## Test result

- New `tests/test_long_files.py` — 3 tests, all passing:
  1. Made-up 5,000-row and 6,000-row files (the 6,000-row file has an invalid row at index 5001 to prove it is past the cut and ignored): checks `rows_in_file`, `truncated`, `read_seconds > 0`, `rows_read`, first/last day, exactly 5,000 observations/rows used, no cut line for 5,000, cut fields for 6,000, identical observations for the first 5,000 rows, and forecast day 256. Runs the 5,000 parsed rows through `/api/field/analyze` with budget 0 and checks `n_obs == 5000`, 5,000 observation curves/obs-fit points, and `qoi.t_start == 256`. Checks the methods note and print report for `0.8 s`, `5,000 rows used` and the cut sentence, and that old callers still get the prior note wording. Also checks Custom CSV keeps its 40-row limit.
  2. Node UI test of `field_file.js`: real time string formatting (including exact `Read 5,000 rows in 0.8 s.`), order under the Data check, 5,000-row vs 6,000-row cut line, read and cut announcements, pending storage and refresh restore, no raw file text stored, static checks that the Field handler no longer uses the 50 kB limit, deferred read-only row rendering and CSS styles exist. Static checks also cover no outside URL/import in the module.
  3. Exact `SMALL_BEFORE` comparison for the 7-row case, default Field analysis and print report.
- Focused related run (`test_long_files.py`, `test_data_check.py`, `test_data_warnings.py`, `test_methods_note.py`, `test_report_file.py`, `test_custom_mode.py`, and the newer changelog cases): the latest combined focused run of touched changelog/feature files was **20 passed, 1 warning in 21.69s**, exit 0; `test_long_files.py` itself passed all 3 tests.
- Full suite: `.venv/bin/python -m pytest -q` — **493 passed, 2 xfailed, 1 warning in 274.47s (0:04:34)**, exit 0.
- Doc-guard (`tests/test_offline.py -k 'lab_kit_and_readme_install_note or docs_have_no_hard_test_count_or_sha'`): **2 passed, 5 deselected, 1 warning in 1.14s**, exit 0.
- `node --check` passed on `web/js/field_file.js`, `web/js/app.js`, `web/js/methods_note.js` and `web/js/report_file.js`; `git diff --check` is clean; `/selfcheck` returns HTTP 200 on the local server.

## Measured times

- Server parse of the made-up 5,000-row file via local `TestClient`: wall **0.199 s**, response `read_seconds` **0.089019**, `rows_in_file=5000`, `truncated=false`, `n_used=5000`.
- Server parse of the 6,000-row file with the invalid row after the cut: wall **0.260 s**, response `read_seconds` **0.074362**, `rows_in_file=6000`, `truncated=true`, `n_used=5000`.
- Browser Data check lines in headless Chromium displayed `Read 5,000 rows in 0.04 s.` (6,000-row load at 1280), `0.04 s`/`0.06 s` (390/1280 runs), `0.05 s` (fresh screenshot run) and `0.10 s` for the 5,000-row Recompute run. The saved 0.8 s wording is covered by the test with a fixed 0.8 value.
- Browser 6,000-row load at 1280: Change to Data check **1.33 s** (headless, includes local 3D renderer contention), Data check to 5,000 table rows **0.33 s**; at 390: **1.10 s** and **0.25 s**. At both widths `rowsAtDc = 0`, and the script scrolled to the Data check while the table was still empty (`scrollYAtDc` 1892 at 1280, 2597 at 390). Headless main-thread heartbeat max gap during the load was **0.75 s** at 1280 and **0.51 s** at 390, including local WebGL render stalls.
- 5,000-row Recompute: earlier server analysis wall **~12.2 s** (540,539-byte response); headless browser round trip **19.4 s**, with a result and chart drawn. Browser heartbeat max gap during the run **0.84 s**; the 3D pipe showed its graceful long-record message. The methods note read `File check: 5,000 rows read in 0.10 s; 5,000 rows used.`

## Browser check

Headless Chromium against the local app at `/app` with `localStorage` intro/tour flags set, at 1280×900 and 390×1125:

- **6,000-row file (`field6000.csv`):** The Data check showed `Field data file: field6000.csv`, `Rows read: 5000`, `Data looks ready.`, the real time line, the exact cut line and the first 5 rows. The table then showed 5,000 rows (read-only). Stored pending Data check kept 5,000 observations and the cut metadata. Live-region announcements were exactly `Data check: 5000 rows read from field6000.csv. Data looks ready.` and `This file is long. The tool reads the first 5,000 rows.` (no duplicate cut announcement).
- **5,000-row file (`field5000.csv`) at 1280:** Data check showed `Read 5,000 rows in 0.10 s.` and no cut line; exactly one read announcement; table showed 5,000 rows. Pressing **Recompute** used all 5,000 rows: result day-256 forecast `45.5–45.7 µg/L`, chart drawn, methods note contains `File check: 5,000 rows read in 0.10 s; 5,000 rows used.`, last-run record stored, pipe message `Pipe animation is not available for a long Field record.` shown. The existing sample wait check reported its existing 40-row limit message for this long case; small cases are unchanged.
- **Layout and network:** At 1280 document width and inner width are both 1280; at 390 both are 390; the Data check and Field table stayed inside the page and the table uses its own horizontal scroll container. Zero outside requests and zero page errors at both widths. `/selfcheck` still returns 200.
- **Limit:** Headless Chromium was used for measurements and pictures; the operating system print dialog and a real screen reader were not driven in this check.

## Pictures

- `screenshots/long_files_1280.png` — the 6,000-row Field file at 1280 px with the Data check, `Read 5,000 rows in 0.06 s.`, the cut line, the first 5 rows and the start of the read-only 5,000-row table, no sideways scroll.
- `screenshots/long_files_390.png` — the same 6,000-row file at 390 px with both lines, the first 5 rows and the read-only table, no sideways scroll.

## Notes

- `~/PersonalBrain` is missing in this environment, so no vault writes were made. No PersonalBrain recall tool was available.
- The long-field table is intentionally read-only (all 5,000 rows are still shown and used by Recompute); small files keep editable rows. This avoids thousands of inputs and repeated table reflow on the page thread.
- Committed on `freebuff/real-data-safety-fixes` with a short line added to PR #14; not merged.
