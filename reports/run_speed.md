# Run speed: 5,000-row Field case

Date: 2026-12-23. Branch: `freebuff/real-data-safety-fixes`. Before code: commit `7fda340`.

## Result

The 5,000-row Field run is faster with every number unchanged. On this machine the old code took
about 8–9.7 s per run and the new code takes about 2.7–3.0 s per run (target: under 8 s). The
5,000-row wait check went from about 3.5–4.9 s to about 1.6–2.0 s. In the browser at 390 and 1280
widths, every 5,000-row run came back in under 8 s (2.74–6.10 s of server time, including headless
browser load). The 7-row, 40-row and 5,000-row results, chart data, methods note, report HTML and
wait check answer match the before code word for word, compared by SHA-256 hashes below.

## What changed (plain Python and numpy only)

- `src/inference/ensemble.py`
  - Added `Ensemble.unit_predict_and_state(schedule)`: advances the schedule once and returns both the
    unit predictions and the end state. The long Field path uses it once for the fit and the forecasts.
  - Added an optional `precomputed_unit=(schedule, U)` input to `update()` so the fit reuses those
    unit predictions (bit-identical to `unit_predict` plus `state_after`).
  - Replaced the per-observation `test in sched` list scan (O(N²) on long records) with a set lookup.
  - On the long non-adaptive path, computes the observation log-likelihood once per scenario and
    reuses it for the chi-square term instead of calling `obs_loglik` twice; precomputed `log_norm`.
- `webapp/service.py`
  - Added per-stage timing in `field_analyze`/`_line_analyze` for `data check, fit, forecasts,
    strategies, chart data, writing the answer`. It is off by default.
  - Setting `PIPEMEMORY_DEBUG_TIMING` to `1`, `true`, `yes` or `on` adds one result string
    `debug_timing` and prints the same line to stdout:
    `Stage times (s): data check X.XXX; fit X.XXX; forecasts X.XXX; strategies X.XXX; chart data X.XXX; writing the answer X.XXX; total X.XXX.`
    A normal run has no `debug_timing` key and no extra output. The wait check never adds the line.
  - Added `_obs_fit_bands`: computes each observation-band column separately with reused flat weight
    buffers, instead of building the `(P, C, J)` tensor (about 1 GB for 5,000 rows). For long records
    (J >= 256) it splits the independent columns across up to 4 standard-library worker threads inside
    the same process; each column does the same arithmetic and writes to its own index.
- `web/js/app.js` and `web/css/app.css`
  - `renderGlance` adds `<p class="debug-timing" id="debug-timing">` only when the result has
    `debug_timing`. The CSS wraps the line (`overflow-wrap: anywhere`) and hides it in print.
  - With the setting off, the page and result are unchanged.
- `tests/test_run_speed.py`: three new tests (output hashes, timing setting on/off, helper exactness
  and wait check answer).
- `CHANGELOG.md`: newest **What is new** bullet lists this change and keeps the required older words.

No new dependency (numpy plus the Python standard library only), no new process, no outside request.
No limit was lowered, no row was skipped (the 5,000-row case still reports `n_obs = 5000` and
`obs_fit` has 5,000 points), and no rounding moved earlier (`_r` is still applied at the same output
points; every output hash matches).

## Stage timings

Measured with `PIPEMEMORY_DEBUG_TIMING=1` on the 5,000-row `make_csv(5000)` case (budget 3,
`qoi_var`, threshold 5.0, forecast day 256, geometry `"HDPE A 3/4in"`, wait 72 h).

Before (old code, same stage timers inserted; two runs):

```
Stage times (s): data check 0.017; fit 2.885; forecasts 0.523; strategies 0.114; chart data 2.972; writing the answer 0.020; total 6.531.
Stage times (s): data check 0.012; fit 2.776; forecasts 0.502; strategies 0.115; chart data 2.886; writing the answer 0.001; total 6.292.
```

After (current code, direct process; warm and cold):

```
Stage times (s): data check 0.020; fit 1.178; forecasts 0.006; strategies 0.133; chart data 1.287; writing the answer 0.001; total 2.625.
Stage times (s): data check 0.204; fit 1.147; forecasts 0.006; strategies 0.124; chart data 1.241; writing the answer 0.004; total 2.726.
```

After in the browser with the setting on (headless, same machine):

```
390 wide:  Stage times (s): data check 0.022; fit 1.289; forecasts 0.006; strategies 0.125; chart data 1.297; writing the answer 0.002; total 2.742.
1280 wide: Stage times (s): data check 0.026; fit 2.212; forecasts 0.010; strategies 0.207; chart data 3.637; writing the answer 0.006; total 6.099.
```

The largest saving is in chart data (the old code's 1 GB tensor and per-column sorting), with fit
also about 2–2.5× faster from one schedule advance and one log-likelihood pass. The 1280-wide browser
run is slower than the direct process because the headless browser rendering shares the 4 vCPUs.

## Old vs new wall time (fresh process, 3 runs each)

Run from `/tmp/old_run` (a `git archive` of `7fda340`) and from the current tree, same script,
same inputs:

| Check | Old code (s) | New code (s) |
| --- | --- | --- |
| 5,000-row Field run, 3 runs | 9.721, 7.949, 8.638 | 2.979, 2.681, 3.014 |
| 5,000-row wait check, 3 runs | 3.951, 3.496, 4.898 | 1.635, 1.589, 1.950 |

Both old and new gave the same `qoi.quantiles`:
`{"q05": 45.54, "q25": 45.59, "q50": 45.65, "q75": 45.65, "q95": 45.66}`.
Both gave the same wait rows: 72 h `45.5–45.7 µg/L`, 96 h `55.6–56.2 µg/L`, 144 h `73.9–74.9 µg/L`,
240 h `106–106 µg/L`, 2000 h `380–381 µg/L` (day 256).

The user saw about 12 s before on their machine; this VM's old code measured 7.9–9.7 s. The new
code is 2.6–3.0 s direct and 2.7–6.1 s including the headless browser at 1280 width, under the 8 s
target on this machine.

## Hashes: before and after are identical

SHA-256 of canonical JSON (`ensure_ascii=False, sort_keys=True, separators=(",",":")`) for result,
chart data and wait check; UTF-8 text for the methods note and report HTML. The result hash leaves
out `runtime_s` (and `debug_timing`); chart data covers `display, bands, prior_bands, obs_fit, qoi,
marginals, marginal_hists, histories`; methods note and report use the fixed test inputs (`data_file`,
and for 5,000 rows `rows_read=5000, read_seconds=0.8, rows_in_file=5000, truncated=False`). Each
before hash (code at `7fda340`) equals the after hash, so one value is shown for both.

| Case | Result JSON | Chart data | Methods note | Report HTML | Wait check |
| --- | --- | --- | --- | --- | --- |
| 7-row | `ef6100c67488e91a87aae673b26ea71526501428321957cf34671cb1d0f892e8` | `609dc4d8accf9ba547c7e3b85068610f9341be21346704a6c5f746bb8b7d8d1d` | `aa26c49f882aa153229e61b20f4d654f1c649194f5aa2d7aa84eae2381622916` | `9619c036d7672e84248b81f3d628b61b81b7f5c05ebfca0cbf829fb8460c036c` | `062fda4ebdc086126b72015b74934675e8d7ddde7498b2e6ab470aa465c188d6` |
| 40-row | `88db6e8a42c907bcfb5493d287dc2e838390379aac9d7f3fc736ada420e67874` | `f9e898d18b9da0c901a2c5277aaaad689fc2d96cc8956779eca900745730681c` | `3ad5f5434aa4cd2358e298bcba9313ee2aeda48ec49f99a92672c5f587aae7d2` | `a941f453b54c4fa382ab73aa24d5ad82ef886e2524c2c5dc4c0af82e9e5d5475` | `40ba8604b4628f1b3ad021f711b16aac6a4cd47c73a4cbe5f77b72d22a21526e` |
| 5,000-row | `6825d87059861ef7182c629daca4751770ff61816e3bb757c24bae247f619bff` | `62a3335254f72ef99b8d2ff96adc3061740a0d82646ae7d4c880d3fd5ceeeb12` | `c9be15e7479def11e7df5d417fbda73bfa3c2f5f3aea3d0e66196e39aebd8254` | `e25fe150bdd890d93b618b9bc2b7e7517154a0256051100b010c07b051097df0` | `9d22fd7dc7ecf9e5a8f1d05f5171f977a075548eb4e37c37167907fc9057894b` |

`tests/test_run_speed.py` asserts these exact hashes on every run, plus the same answer with
`PIPEMEMORY_DEBUG_TIMING=on` apart from `runtime_s`/`debug_timing`.

## Browser check (390 and 1280 widths)

Local uvicorn on 127.0.0.1: a normal server (8772) and one started with
`PIPEMEMORY_DEBUG_TIMING=1` (8773). Loaded the 5,000-row CSV, checked the long-file Data check and
5,000-row table, pressed Recompute, and waited for the result, wait check table and methods note.

| Server / width | Server run (s) | Request-to-response (ms) | Wait check (ms) | `scrollWidth == innerWidth` | Outside requests | Debug line |
| --- | --- | --- | --- | --- | --- | --- |
| normal, 390 | 3.49 | 3561 | 1720 | 390 = 390 | 0 | absent |
| normal, 1280 | 5.29 | 5723 | 2883 | 1280 = 1280 | 0 | absent |
| debug on, 390 | 2.74 | 2803 | 1504 | 390 = 390 | 0 | shown, inside viewport (`left 35, right 355`) |
| debug on, 1280 | 6.10 | 6394 | 2071 | 1280 = 1280 | 0 | shown, inside viewport (`left 801, right 1219`) |

In all four runs: result text showed `day-256 forecast ... 45.5–45.7 µg/L`, chart canvas drawn,
methods note showed `5,000 rows` used, wait check showed `Sample wait check: 5 waits checked.`,
`Sample wait check: 5,000 rows used.` and `Enough samples are already in hand.` with 5 rows,
Data check showed the real read time and `Data looks ready.`, limit-unit select and Detection limits
panel present, no page errors, and no outside requests. The only console messages were two 422
responses from the existing long-file `/api/field/frames` deferred-table request (same in normal and
debug runs before this change).

## Tests

- `tests/test_run_speed.py`: 3 passed (exact hashes for 7/40/5,000 rows; timing setting only with
  env on; helper exactness, worker-thread output equality and wait check answer).
- Focused regression runs during the work: `test_run_speed`, `test_long_files`, `test_waits_long`,
  `test_forecast_fast_path`, `test_inference_design`, `test_sample_wait_check` → 63 passed;
  changelog-related tests (`test_limits`, `test_display_options`, `test_report_file`,
  `test_result_chart`, `test_case_delete`, `test_saved_case_file`, `test_limit_units`,
  `test_whats_new`) → 26 passed.
- Doc guards: `tests/test_offline.py -k "lab_kit_and_readme_install_note or docs_have_no_hard_test_count_or_sha"` → 2 passed, 5 deselected.
- Full suite: .venv/bin/python -m pytest -q → 522 passed, 2 xfailed, 1 warning in 211.52 s (exit 0).

## Notes

- Turn the timing line on with `PIPEMEMORY_DEBUG_TIMING=1` (or `true`/`yes`/`on`) in the server
  environment; unset or `0`/`off`/`no`/empty leaves the normal run unchanged.
- `~/PersonalBrain` is missing in this environment, so no vault writes were made. This report is in
  the project under `reports/run_speed.md`.
- No new dependency was installed. The worker threads are from the Python standard library and run
  inside the same server process.
