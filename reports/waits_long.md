# Sample wait check on long files

## What changed

- **5,000-row wait check limit and honest cut.** `webapp/casefile.py` now lets validation and `sample_wait_check` use up to `FIELD_FILE_MAX_ROWS` (5,000) rows for Field, while Custom keeps its 40-row limit and saved-case opening keeps its existing 40-row limit. The parser stores only the first 5,000 rows and the wait check never receives or reads rows past those 5,000: a 6,000-row file with a bad row at index 5001 still parses and checks against the same first 5,000 rows. A 5,001-observation wait check request is refused. For long or cut files the app sends `rows_in_file` and `truncated` with the wait check request (`web/js/app.js:waitCheckSource`, `app.py:SampleWaitCheckReq`); `sample_wait_check` also falls back to metadata carried in `inputs`.
- **Fast worker path.** `webapp/service.py:sample_wait_quantiles` fits the case's ensemble once with the original inputs/options and predicts all five waits (own wait, +24, +72, +168 hours and the 2,000-hour cap) from that one fit. It keeps the same `_sample_wait_qoi` plus weights/quantile path as the old answer, so small responses stay exact. The wait check stays a local API endpoint (`def sample_wait_check`), so the fit/prediction runs in the FastAPI worker threadpool, not on the page.
- **Rows line and plain sample answer.** Long responses (more than 40 rows) add `rows_used`, `rows_in_file`, `truncated`, `rows_line` and `samples_line`; responses for 40 rows or fewer keep the exact old keys and values. The lines are:
  - `Sample wait check: 5,000 rows used.` for a 5,000-row file.
  - `Sample wait check: the first 5,000 rows used; the file has 6,000 rows.` for a cut file.
  - `The data cannot say yet.` when the rows are too sparse (a gap over the existing 60-day data-check gap rule).
  - `N more samples are needed.` (or `1 more sample is needed.`) when the gap rule passes but fewer than the existing 6 sampled points are present, with N = 6 minus the sampled count.
  - `Enough samples are already in hand.` when at least 6 sampled points are in hand. No number is invented for sparse rows.
- **Working line and CANCEL.** `web/js/wait_check.js` shows `Checking longer waits...` at first, then after 1 second reveals the same delayed `Working. N s.` timer line and a Tab-reachable `CANCEL` button as a run (`role="timer"`, button text `CANCEL`, `aria-label="Cancel sample wait check"`). CANCEL aborts the fetch with an abort signal and restores the last good wait check answer, table rows and CSV, with the `Run cancelled.` line; the main result is untouched. Focus returns to the old download button if it had focus, otherwise to the run button; if there was no old answer the section shows the cancelled line with no table. The long answer announcement joins the summary, rows line and samples line.
- **Methods note and print report.** `methods_note_text` adds `Sample wait check: N rows used.` for Field cases, and for a cut long file adds `Sample wait check: the first 5,000 rows used; the file has 6,000 rows.` The print report uses the same methods note, so both say how many rows the wait check used. Custom note and print wording stays unchanged (the existing Custom report has no wait check wording).
- **Tests and docs.** Added `tests/test_waits_long.py` with 4 tests, updated the newest `CHANGELOG.md` entry, and added this report and two screenshots. No new dependency and no outside request.
- Files changed: `webapp/service.py`, `webapp/casefile.py`, `app.py`, `web/js/wait_check.js`, `web/js/app.js`, `web/css/app.css`, `CHANGELOG.md`, `tests/test_waits_long.py`, `reports/waits_long.md`, `screenshots/waits_long_1280.png`, `screenshots/waits_long_390.png`.

## Small cases: exact same wait check answer

I saved the 7-row and 40-row responses before this change (`/tmp/wait_before_7.json`, `/tmp/wait_before_40.json`). `tests/test_waits_long.py` embeds both before responses as `BEFORE_7` and `BEFORE_40` and asserts `got7 == BEFORE_7` with equal top-level key order, `got40 == BEFORE_40` with equal top-level key order, and that none of `rows_used`, `rows_in_file`, `rows_line`, `samples_line` appears in either small response. Both tests pass.

**7-row case** (days 0–6, `tau=1`, budget 3, 72 h, forecast day 57):

- `title`: `Sample wait check`; `base_wait_hours`: `72`; `unit`: `µg/L`; `summary`: `Sample wait check: 5 waits checked.`; `no_real_difference`: `false`.
- `rows`:
  - `72` | `Day 57: 1.15–1.47 µg/L` | `0.00 / 0.00 µg/L` | own wait
  - `96` | `Day 57: 1.18–1.52 µg/L` | `+0.03 / +0.05 µg/L`
  - `144` | `Day 57: 1.21–1.57 µg/L` | `+0.06 / +0.11 µg/L`
  - `240` | `Day 57: 1.21–1.60 µg/L` | `+0.06 / +0.13 µg/L`
  - `2000` | `Day 57: 0.514–0.872 µg/L` | `-0.63 / -0.59 µg/L`
- `help`: `The change column shows how far the low and high ends of the day forecast range move from the case's own wait, in µg/L. A shift under 0.05 µg/L at both ends makes no real difference to these numbers.`
- The full `csv` text, including the exact header and five data lines, is also equal to the saved before value.

**40-row case** (days 0–39, `tau=1`, budget 0, 72 h, forecast day 57):

- `title`: `Sample wait check`; `base_wait_hours`: `72`; `unit`: `µg/L`; `summary`: `Sample wait check: 5 waits checked.`; `no_real_difference`: `false`.
- `rows`:
  - `72` | `Day 57: 2.26–3.32 µg/L` | `0.00 / 0.00 µg/L` | own wait
  - `96` | `Day 57: 2.41–3.64 µg/L` | `+0.15 / +0.32 µg/L`
  - `144` | `Day 57: 2.62–4.13 µg/L` | `+0.36 / +0.81 µg/L`
  - `240` | `Day 57: 2.86–4.80 µg/L` | `+0.60 / +1.48 µg/L`
  - `2000` | `Day 57: 2.40–6.47 µg/L` | `+0.14 / +3.16 µg/L`
- `help` is the same exact sentence as the 7-row case, and the full `csv` text equals the saved before value line for line.

## Timings

- 5,000-row wait check: **6.124 s** through the local API (old naive wait check was about 60 s); 6,000-row file cut to the same first 5,000 rows: **6.103 s**.
- 7-row case: **0.226 s** (was 3.805 s); 40-row case: **0.045 s** (was 0.509 s).
- In the browser at 390 px the 5,000-row wait check request returned in **6.16 s**; at 1280 px request spans were **6.9 s** and up to **9.4 s** under the headless software-WebGL browser. During the check the working line advanced through `Working. 1 s.` to `Working. 6 s.` and CANCEL was present and usable. The 5,000-row fit and prediction run in the local API worker, not in page JavaScript.

## Browser checks and pictures

Checked with the local app and headless Chromium at 1280×900 and 390×1125 using made-up Field CSVs (5,000 rows and a 6,000-row file with the same first 5,000 rows plus 1,000 more). No outside requests were made and there were no page errors. The only console messages were the expected caught 422 responses from the existing `/api/field/frames` request for a long Field record, which the existing fallback turns into `Pipe animation is not available for a long Field record.`

- **5,000-row run at both widths:** after Recompute the wait check showed `Sample wait check: 5 waits checked.`, `Sample wait check: 5,000 rows used.`, `Enough samples are already in hand.`, five table rows, the marked own-wait row `72 | Day 256: 45.5–45.7 µg/L | 0.00 / 0.00 µg/L`, the help line and `Download table (CSV)`. The methods note included `Sample wait check: 5,000 rows used.`.
- **Working line and CANCEL at both widths:** after the 1 s delay the wait check showed `Working. 1 s.`, then `Working. 2 s.`, with a visible `CANCEL` button (`BUTTON`, `type=button`, `aria-label="Cancel sample wait check"`). The working line had `role="timer"` and `aria-label="Sample wait check working time"`.
- **6,000-row cut at 1280 px:** the Data check showed `This file is long. The tool reads the first 5,000 rows.`, and after the wait check finished the section showed `Sample wait check: the first 5,000 rows used; the file has 6,000 rows.` and `Enough samples are already in hand.`, with the same five rows and CSV. The methods note contained the same cut sentence. The API test also proves the 6,000-row wait check rows/CSV equal the 5,000-row rows/CSV and that the bad row at index 5001 is never read.
- **CANCEL at both widths:** canceled a running 6,000-row wait check after its working line appeared. The fetch was aborted. The main result stayed the same before and after (same day-256 quantiles, `n_obs=5000`), the old 5,000-row wait check answer and its five rows came back, `Run cancelled.` was shown and announced once, and after a further 900 ms the restored section was still unchanged with no late update.
- **Width:** document width equaled window width at both 1280 (`1280 == 1280`) and 390 (`390 == 390`); the wait check section and table right edges stayed inside the viewport. No sideways scroll.
- **Pictures:**
  - `screenshots/waits_long_1280.png` — the finished 5,000-row wait check at 1280 px with the rows line, samples line, table and CSV button.
  - `screenshots/waits_long_390.png` — the same finished 5,000-row wait check at 390 px, wrapped inside the card with no sideways scroll.

## Test result

- New `tests/test_waits_long.py` — 4 tests, all passing:
  1. 7-row and 40-row exact word-for-word match with the saved before responses, no added long-only keys, and saved Field cases keep the 40-row limit.
  2. 5,000-row parse and API wait check use 5,000 rows, return the right rows line/sample line/own row and 5-row CSV, and 5,001 observations are refused; 6,000-row parse/cut gives identical observations, wait rows and CSV, the cut rows line, and the methods note and print report state the cut and used rows.
  3. Sparse 42-row gap gives `The data cannot say yet.`; 50 rows with 2 sampled gives `4 more samples are needed.`; enough sampled rows gives `Enough samples are already in hand.`; the CSV and lines are honest.
  4. Node fake-DOM check of `wait_check.js` covers delayed working line, `CANCEL`, abort, restored previous answer/rows/CSV and focus, no-answer cancel, long announcement text, and working line naming/roles.
- Focused run (`test_methods_note.py`, `test_long_files.py`, `test_waits_long.py`, `test_whats_new.py`, `test_case_delete.py`, `test_report_file.py`, `test_limits.py`): **22 passed**, 1 warning, exit 0.
- Full suite (`.venv/bin/python -m pytest -q`): **504 passed, 2 xfailed, 1 warning in 243.63s**, exit 0.
- Doc-guard tests (`tests/test_offline.py -k "lab_kit_and_readme_install_note or docs_have_no_hard_test_count_or_sha"`): **2 passed, 5 deselected, 1 warning in 1.12s**, exit 0.
- `node --check web/js/wait_check.js`, `node --check web/js/app.js` and `git diff --check` passed.

## Notes

- `~/PersonalBrain` is still missing, so no vault writes were made.
- Existing features left unchanged: data check/read line/cut line, long-file read-only table, run working line/CANCEL, charts, methods note, print report, limits, display options, saved cases with delete and undo, export, run all, data warnings, accessibility names/roles and `/selfcheck`. No new dependency and no outside request.
