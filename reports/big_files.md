# Big Field files: 20,000-row limit

The Field file limit is raised from 5,000 to 20,000 rows for CSV, TXT and `.xlsx` files. Small-file messages, figures and file names do not change. A file longer than 20,000 rows is still accepted, still cut, and still says so with the new count:

`This file is long. The tool reads the first 20,000 rows.`

## Speed: before and after

Same machine, same data generator (`day,value,stagnation_hours`, day step 0.015, stagnation 0.2 h, budget 3, HDPE A 3/4in, forecast day 306 for 20,000 rows and 256 for the 5,000-row file), direct Python call, fresh process. `Total` is CSV parse plus the first (cold) analyze; `warm` is the second analyze in the same process. Memory is peak RSS of the process. The 20,000-row "before" speed was measured with the old code and its row cap lifted in-process only for the measurement, so the same 20,000 rows ran through the old solver.

| Run | Parse | Analyze cold | Analyze warm | Total cold | Peak RSS |
|---|---:|---:|---:|---:|---:|
| 5,000 rows, before | 0.023 s | 3.436 s | 3.125 s | 3.46 s | 149.5 MB |
| 5,000 rows, after | 0.024 s | 2.594 s | 2.399 s | 2.62 s | 150.2 MB |
| 20,000 rows, before (cap lifted) | 0.137 s | 12.158 s | 10.337 s | 12.30 s | 245.0 MB |
| 20,000 rows, after | 0.149 s | 9.831 s | 9.743 s | 9.98 s | 240.1 MB |

The 5,000-row run is faster than before (about 2.6 s cold and 2.4 s warm, against 3.4 s and 3.1 s). The 20,000-row run is about 10.0 s cold and 9.9 s warm, under the 12 s target; one repeat while the shared VM was busy took 12.6 s total (0.126 s parse + 12.468 s cold). The speedwork is in `src/inference/ensemble.py` (cached propagation factors, fewer temporary arrays in the long update path) and `webapp/service.py` (radix sort for band quantiles above 5,000 rows). The 20,000-row result JSON is identical to the cap-lifted baseline apart from `runtime_s`.

## Answers: what matches and what cannot

- Small files: unchanged. The exact-output hashes in `tests/test_run_speed.py` still pass, as do the existing small-file tests.
- Same data, 20,000 rows compared with a 5,000-row cut of the same time span (every 4th row, same target day 306): the settings, target day, display choices and ensemble constants match. The posterior forecasts, prior forecasts, bands, history curves and `n_obs` cannot match, because the 5,000-row cut has one quarter of the rows and therefore a different fitted state and different uncertainty. The same-answers test checks both sides of that statement.
- A literal "first 5,000 rows" cut cannot match the 20,000-row result at all: the first 5,000 rows of this file cover days 0–74.985, so the old cut picked target day 81, while the full file ends at day 299.985 and picks target day 306. The new limit removes that early cut for files up to 20,000 rows; it does not change the calculation itself.
- A 20,000-row file run with the new code gives the same numbers as the same 20,000 rows run with the old code and no cap (baseline comparison above, only `runtime_s` differs).
- Files above 20,000 rows are still cut at the limit and still show the cut warning; rows past the cut are not read.

## Memory on a 20,000-row file

Peak RSS is 240.1 MB (about 142 MB above the roughly 98 MB Python baseline), down from 245.0 MB in the cap-lifted baseline. This is below 400 MB, so no memory workaround is needed. If a future change pushed it above 400 MB, the next step would be to avoid keeping the full per-row `obs_fit` and band arrays in memory at once (stream or subsample chart arrays, or compute them in blocks), not to lower the row limit. The existing working line, CANCEL and one-run-at-a-time behaviour are unchanged.

## Browser behaviour and progress

Checked in the browser at 1280 × 900 and 390 × 844 with a 20,000-row CSV:

- Upload reports `Read 20,000 rows in 0.1 s.` and `Data looks ready.`; no cut line appears. The table has 20,000 rows, all read-only (0 editable inputs), with the line `Long record: all 20,000 rows are shown read-only so the page stays quick. Press Recompute to run all rows.`
- The Data check paints first (about 4.1 s after file selection, including upload/read); the read-only row list then fills in chunks of 2,000 rows and finishes about 7–8 s after selection at 390 px. Chunking avoids a single long freeze while rows arrive.
- Pressing **Recompute** shows `Working. 1 s.` after about 1.5 s, then `Working. 2 s.` and so on once per second up to `Working. 12 s.`, with the **CANCEL** button visible. The working line hides when the result arrives. The result is the day-306 forecast `193–209 µg/L (90% interval, simulated)` and the methods note includes the 20,000-row File check.
- The page heartbeat measured a maximum gap of about 0.5–1.3 s during load and result drawing on this shared VM; the page stays responsive and there is no sideways page scroll at either width (`scrollWidth` equals `innerWidth`: 1280 and 390). The working line, CANCEL, blocked second press and one-run-at-a-time behaviour are unchanged.

Screenshots:

- 1280: [result](../screenshots/big_files_1280.png), [20,000-row table/Data check](../screenshots/big_files_1280_data.png), [working line and CANCEL](../screenshots/big_files_1280_working.png)
- 390: [result](../screenshots/big_files_390.png), [20,000-row table/Data check](../screenshots/big_files_390_data.png), [working line and CANCEL](../screenshots/big_files_390_working.png)

## Tests and docs

- New `tests/test_big_files.py`: 20,000-row run and shape, 20,000 vs 5,000 same-time-span answers (matching and intentionally different fields), new cut warning constants and parse cut, plus a fast smoke speed check (one 20,000-row run under 20 s, not a timing loop).
- Updated `tests/test_long_files.py`, `tests/test_xlsx_field.py`, `tests/test_waits_long.py`, `tests/test_data_problems.py`, `tests/test_add_row.py`, `tests/test_edit_row.py` for the 20,000-row cut and messages.
- Focused run: `28 passed, 1 warning in 30.74s` for `test_big_files.py`, `test_long_files.py`, `test_data_problems.py`, `test_edit_row.py`, `test_add_row.py`, `test_offline.py`, `test_whats_new.py` (including the doc guards).
- Full suite: `572 passed, 2 xfailed, 1 warning in 216.08s` (includes the doc-guard tests; the focused doc-guard run was `14 passed, 1 warning`).
- Docs updated: `README.md`, `docs/Using PipeMemory.md`, Help (`web/app.html`) and one new bullet in the version 0.2 changelog (`CHANGELOG.md`); version stays 0.2.

## Not done

`~/PersonalBrain` is still missing, so there were no vault writes.
