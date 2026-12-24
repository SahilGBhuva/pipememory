# PIPEMEMORY L19 summary: all seven cases and six app settings

> **Start here for users:** [What to turn on: a short guide](README.md). **All-five misses by cause:**
> [all_five_misses.md](all_five_misses.md) (noise 11, flowing use 6, sealed outer 2, wall 0, batch exposure 0;
> 6 of the 19 were missed by no one-change run, so those labels are best guesses). **Signed-error bias and
> cause test:** [bias_study.md](bias_study.md) (all 4,200 rows: median -4.7% low, 60.4% of runs low; all five
> -10.2% low, 69.3% low; upper 95% bound holds truth 82.9% overall, 81% on all five with all options on).

**All truths, observations and results in this report are simulated [SYN].** They are not lab or field evidence.
Seed 20261212, 100 in-prior truths per case, the same six tests, observations, noise stream, detection limit
(0.5 ug/L, censored non-detects) and day-57 72-h target as the L19 mismatch study (`results/mismatch_coverage.md`).
No default changed, no new setting added, and no PR merged.

> **Safety-fix note (2026-12-20):** the Custom app clamps the opt-in `wall_uncertain` option to **0.8-1.25x**
> the entered wall (before: 0.25-3x), keeps MODEL MISMATCH checked at the starting noise level when
> `adaptive_sigma` is on, and warns on back-to-back lab-like protocols when a flow option is ticked. The
> matrix below was rerun on 2026-12-20 with the new clamp in every structure of the all-options mixture
> (4,200 simulated fits; all rows simulated [SYN]). The dedicated wall-option study was rerun with the same
> clamp: `results/wall_uncertainty_option_0.80-1.25.md` (coverage is now close to the fixed-wall baseline,
> because walls far outside 0.8-1.25x cannot be reached). The app now says plainly that the wall estimate
> stays close to the entered wall and that the switch mostly helps only when the wall you entered is close
> to the real wall. When the wall option is on, the app runs three quick fixed-wall forecasts (wall at 0.8x,
> 1.0x and 1.25x the entered wall) and shows the three answers and their spread as a percent in step 3
> Diagnostics and the export. There is no cut-off, no warning and no banner. Real lab spreads: EPA Fig2b
> 3.09%, Huang 2018 0.78%. See `results/wall_sensitivity_study.md` and `results/real_data_check.md`
> for the numbers. All defaults are unchanged.

- Matrix run: `scripts/summary_matrix.py`, 4,200 fits, 239 s. Raw rows: `results/summary_matrix_rows.csv`;
  numbers: `results/summary_matrix.json`.
- Speed run: `scripts/summary_speed.py`, single process, same example rows; numbers: `results/summary_speed.json`.
- Checkbox browser check: `screenshots/custom-sigma-checkbox.png` (viewed at 500 px width).

## 1. Full matrix (one table, one block per setting)

Columns: 90% coverage (empirical share of truths inside the 90% forecast interval), 90% width (mean log width
of the interval above QOI_FLOOR = 0.05 ug/L), absolute error (mean absolute log error of the forecast median).
Lower width and lower absolute error are better; coverage closer to 0.90 is better. Setting definitions:

- **all options off (defaults):** one stagnant structure, 300x90 (27,000 scenarios), fixed sigma 0.15.
- **Estimate the lab noise level:** adds leave-one-out `adaptive_sigma` on the default 300x90 ensemble.
- **Use a larger history ensemble:** one stagnant structure, 900x270 (243,000 scenarios), fixed sigma 0.15.
- **Flow may ramp up steadily between tests:** four-structure flow-ramp mixture, 300x90, fixed sigma 0.15.
- **Flow may ramp up + larger ensemble:** same ramp mixture, 900x270, fixed sigma 0.15.
- **All options on:** all five app checkboxes on (`wall_uncertain`, `adaptive_sigma`, `large_ensemble`,
  `flow_uncertain`, `flow_ramp`). `flow_ramp` takes precedence over `flow_uncertain`, so this is the
  four-structure ramp mixture with wall span 0.8-1.25x inside every structure (the current app clamp),
  900x270, and leave-one-out adaptive sigma.

**All rows in this matrix are simulated [SYN].**

| Setting | Case | 90% coverage | 90% width (log) | Abs error (log) |
|---|---|---:|---:|---:|
| **all options off (300x90, fixed sigma 0.15)** | | | | |
| | well specified (control) | 0.88 | 0.354 | 0.090 |
| | thicker wall (0.5 cm) | 0.83 | 0.354 | 0.099 |
| | sealed outer wall | 0.80 | 0.351 | 0.116 |
| | batch exposure | 0.86 | 0.355 | 0.091 |
| | flowing use between tests | 0.27 | 0.225 | 0.204 |
| | 2x lab noise | 0.63 | 0.348 | 0.164 |
| | all five changes | 0.37 | 0.276 | 0.230 |
| **Estimate the lab noise level (leave-one-out adaptive sigma)** | | | | |
| | well specified (control) | 0.90 | 0.420 | 0.089 |
| | thicker wall (0.5 cm) | 0.88 | 0.420 | 0.099 |
| | sealed outer wall | 0.83 | 0.419 | 0.116 |
| | batch exposure | 0.88 | 0.421 | 0.091 |
| | flowing use between tests | 0.76 | 0.641 | 0.221 |
| | 2x lab noise | 0.85 | 0.677 | 0.158 |
| | all five changes | 0.78 | 0.806 | 0.230 |
| **Use a larger history ensemble (900x270)** | | | | |
| | well specified (control) | 0.91 | 0.359 | 0.092 |
| | thicker wall (0.5 cm) | 0.86 | 0.358 | 0.099 |
| | sealed outer wall | 0.81 | 0.357 | 0.116 |
| | batch exposure | 0.90 | 0.360 | 0.090 |
| | flowing use between tests | 0.38 | 0.256 | 0.192 |
| | 2x lab noise | 0.63 | 0.356 | 0.163 |
| | all five changes | 0.38 | 0.300 | 0.227 |
| **Flow may ramp up steadily between tests (300x90)** | | | | |
| | well specified (control) | 0.91 | 0.413 | 0.107 |
| | thicker wall (0.5 cm) | 0.85 | 0.411 | 0.113 |
| | sealed outer wall | 0.81 | 0.411 | 0.128 |
| | batch exposure | 0.90 | 0.416 | 0.102 |
| | flowing use between tests | 0.87 | 0.472 | 0.127 |
| | 2x lab noise | 0.63 | 0.426 | 0.196 |
| | all five changes | 0.64 | 0.469 | 0.205 |
| **Flow may ramp up + larger ensemble (900x270)** | | | | |
| | well specified (control) | 0.92 | 0.423 | 0.103 |
| | thicker wall (0.5 cm) | 0.88 | 0.420 | 0.112 |
| | sealed outer wall | 0.82 | 0.421 | 0.128 |
| | batch exposure | 0.88 | 0.429 | 0.105 |
| | flowing use between tests | 0.90 | 0.493 | 0.123 |
| | 2x lab noise | 0.65 | 0.441 | 0.191 |
| | all five changes | 0.67 | 0.505 | 0.206 |
| **All options on (wall uncertain + adaptive sigma + large ensemble + flow + ramp; 900x270)** | | | | |
| | well specified (control) | 0.93 | 0.534 | 0.107 |
| | thicker wall (0.5 cm) | 0.92 | 0.532 | 0.116 |
| | sealed outer wall | 0.84 | 0.532 | 0.133 |
| | batch exposure | 0.93 | 0.538 | 0.107 |
| | flowing use between tests | 0.90 | 0.586 | 0.127 |
| | 2x lab noise | 0.89 | 0.826 | 0.191 |
| | all five changes | 0.81 | 0.810 | 0.217 |

The default block reproduces the L19 default numbers exactly (0.88, 0.86, 0.83, 0.80, 0.27, 0.63, 0.37).
The 2026-12-20 rerun used the same seeds and data. All rows are simulated [SYN]. Only the all-options rows
and the adaptive-sigma mismatch flags changed. Adaptive sigma now keeps MODEL MISMATCH checked at the
starting noise level, so its mismatch rate is 0.55 for flowing use, 0.26 for 2x noise and 0.59 for all five
(0 before; coverage, width and absolute error are unchanged). All-options mismatch is now 0.19 for 2x noise
and 0.11 for all five (0 before).

**Headline:** no setting reaches 0.90 coverage on all seven cases. With options off, 90% coverage is 0.88 on
the clean control and falls to 0.27 with flowing use, 0.63 with 2x noise and 0.37 with all five changes.
Adaptive sigma fixes most of the noise case (0.63 -> 0.85) and lifts all-five to 0.78, but is still below 0.90.
The larger ensemble lifts the control to 0.91 and flowing use to 0.38, but does not help 2x noise (0.63).
The flow-ramp mixture lifts flowing use to 0.87 (300x90) and 0.90 with the larger ensemble; 2x noise stays
at 0.63-0.65. All options on gives the highest (or tied) coverage in every case (control 0.93, wall 0.92,
sealed 0.84, batch 0.93, flow 0.90, noise 0.89, all five 0.81), with wider intervals (width 0.53-0.83) and
absolute errors 0.107-0.217. The thicker-wall row is 0.5 cm, which is 1.62x the assumed 0.308 cm wall and
lies outside the 0.8-1.25x clamp; the wall option cannot cover it, so the 0.88 -> 0.92 change from
flow-ramp + large is not wall recovery. All-five remains below 0.90 even with everything on.

### Signed-error bias and upper 95% bound (all rows simulated [SYN])

Across all 4,200 matrix rows the median signed error is -0.0479 log (median -4.7%) and 60.4% of runs are low.
By case: clean -2.9% (55.8% low), noise -4.4% (58.3%), flowing -4.7% (58.3%), sealed -5.6% (63.2%), batch
-2.4% (56.0%), all five -10.2% (69.3%), thicker wall -4.6% (61.5%). Direct tests support the model
under-predicting when the physics is wrong as the main cause: clean -2.9% vs wrong-physics cases -4.4% to
-10.2%; all five is -10.2% with 69.3% low, and all 19 all-options all-five misses are above their upper 95%
bound. A smaller high-tail shortfall exists even in clean runs (upper misses 17.1% vs lower misses 4.5%
overall), but the median is not below the interval mean (log median is 0.25% above the log midpoint; raw
midpoint and weighted mean still under-predict). Reporting the upper 95% bound does not reach 95% coverage:
the truth sits under it 82.9% overall, 69.2% on all five and 81.0% on all five with all options on (the
bound sits 21.2% above the median overall, 46.8% in that setting). No default interval or correction factor
was changed. Full tables: [bias_study.md](bias_study.md).

## 2. Each option: problem, case, gain, speed, default

| Option (checkbox) | What problem it fixes | Which case it fixes | Measured gain (90% coverage unless noted) | Speed cost on the example | Default |
|---|---|---|---|---|---|
| `wall_uncertain` — **My wall thickness is uncertain** | Wall thickness is not the nominal value (thin or thick wall, L17). The app clamps draws to 0.8-1.25x the entered wall, so it only helps small wall errors near the entered value; it cannot fix a wrong wall far outside that band (see safety-fix note). | No tested case gives a real gain under the clamp (table below); wrong-wall truths at x0.35, x0.5 and x2.5 get no real gain. | Rerun with the 0.8-1.25x clamp: half wall 0.50 -> 0.53, third wall (0.35x) 0.40 -> 0.40, 2.5x wall 0.90 -> 0.87, nominal control 0.90 -> 0.90; intervals essentially unchanged (mean log width 0.347 -> 0.358 at half wall). In the rerun all-options matrix with the new clamp, `wall_thicker` (true wall x1.62) is 0.92 (0.88 with flow-ramp + large; all options adds wall uncertainty and adaptive sigma to that row). The true wall is outside the clamp, so this is not wall recovery. Plain wall check: shows three answers and the spread as a percent, with no cut-off or banner (below). | Box off: no extra cost. Box on: three quick fixed-wall forecasts add 665 ms cold forecast-only (243 -> 908 ms), 482 ms cold with plan (1190 -> 1672 ms) in the timing run; warm cached about 0 ms (repeat-run noise -26 to 0 ms). | Off |
| `adaptive_sigma` — **Estimate the lab noise level from my results** | Lab noise is higher than the assumed sigma 0.15. Now estimates sigma from leave-one-out residuals and refits; never lowers it. | `noise_2x`; also helps `flow_between` and `mismatch_all`. | Matrix: noise 0.63 -> **0.85** (width 0.348 -> 0.677, abs error 0.164 -> 0.158), all-five 0.37 -> 0.78, flow 0.27 -> 0.76, control 0.88 -> 0.90 (width 0.354 -> 0.420, abs error 0.090 -> 0.089); noise paired 22 gained / 0 lost in the noise study. MODEL MISMATCH is still checked at the starting noise level, so mismatch now shows in 0.26 of 2x-noise, 0.55 of flowing-use and 0.59 of all-five paired truths (0 before; coverage unchanged). Still below 0.90. | 64.0 vs 58.6 ms forecast-only warm (+5 ms, about 9%); 1.26 vs 1.13 s with plan (+0.13 s). | Off |
| `large_ensemble` — **Use a larger history ensemble (900x270 instead of 300x90)** | Fixed 300x90 prior loses resolution as the posterior narrows; also the main cause of the control drop after the plan. | `well_specified` (control and after-plan control); mild gain on wall, sealed, batch and flow. | Matrix: control 0.88 -> 0.91, batch 0.86 -> 0.90, wall 0.83 -> 0.86, sealed 0.80 -> 0.81, flow 0.27 -> 0.38, noise unchanged 0.63, all-five 0.37 -> 0.38. Control width 0.354 -> 0.359 (+1.4%), abs error 0.090 -> 0.092. After-plan control (500 truths, off otherwise) 0.856 -> 0.874. | 487.4 vs 58.6 ms forecast-only warm (about 8x); 1.51 vs 1.13 s with plan; cold 1.06 vs 0.26 s. | Off |
| `flow_uncertain` — **Water may have flowed between tests (normal use)** | Clean water flows between tests; the default stagnant-gap profile is the wrong shape. Three equal-weight structures. | `flow_between` (steady flow and start/stop flow). Not a separate block in the 6-setting matrix because `flow_ramp` overrides it; figures are from the flow study. | Flow 0.27 -> 0.90 at 300x90 (0.38 -> 0.91 at 900x270); control 0.88 -> 0.90 (0.91 -> 0.91 at 900x270); control width +6% at 300x90; final matrix `adaptive_sigma` alone on flow 0.27 -> 0.76; flow study with the earlier in-sample adaptive sigma 0.70 -> 0.90; start/stop flow 0.86 / 0.93. A rising ramp still fails (0.46). | 96.5 vs 58.6 ms forecast-only warm (+38 ms); 1.10 vs 1.13 s with plan (similar); cold 287 vs 264 ms. | Off |
| `flow_ramp` — **Flow may ramp up steadily between tests** | Flow between tests, including a flowing fraction that rises over time. Adds a fourth ramp structure with prior weight 1/2; overrides and disables `flow_uncertain` when ticked. | `flow_between`; shallow, medium and steep rising ramps; helps `mismatch_all`. | Matrix: flow 0.27 -> **0.87** (300x90) and 0.38 -> **0.90** (900x270); all-five 0.37 -> 0.64 / 0.67; control 0.88 -> 0.91 / 0.92; abs error flow 0.204 -> 0.127 / 0.123; width flow 0.225 -> 0.472 / 0.493; width control 0.354 -> 0.413 / 0.423, abs error control 0.090 -> 0.107 / 0.103. Ramp study: shallow 0.55 -> 0.92, medium 0.34 -> 0.86, steep 0.33 -> 0.89 at 300x90 (0.95 / 0.85 / 0.93 at 900x270); noise stays 0.63 (0.65 with large). | 110.5 vs 58.6 ms forecast-only warm (+52 ms); 1.20 vs 1.13 s with plan; cold 297 vs 264 ms. With large ensemble: 674 ms forecast-only, 1.85 s with plan. | Off |

All five options are off by default. `flow_ramp` replaces `flow_uncertain` when both are on. `wall_uncertain`
and `flow_ramp` combine with adaptive sigma and the larger ensemble (the all-options block above).

### Measured gain from `wall_uncertain` under the clamp (all rows simulated [SYN])

No tested case gets a real gain from `wall_uncertain` under the 0.8-1.25x clamp. A real gain means more than
one extra covered truth in 30.

| Case (true wall vs entered wall) | 90% coverage, fixed -> `wall_uncertain` | Real gain? |
|---|---|---|
| Nominal control, x1.0 (inside clamp) | 0.900 -> 0.900 | Nothing: baseline kept |
| Half wall, x0.5 | 0.500 -> 0.533 (+1 truth of 30) | Nothing: within noise |
| Third wall, x0.35 | 0.400 -> 0.400 | Nothing |
| Thick wall, x2.5 | 0.900 -> 0.867 (-1 truth of 30) | Nothing: slightly worse |
| Small wall error inside 0.8-1.25x but not x1.0 | Not tested separately | No measured gain; only possible small help |
| Thicker-wall all-options matrix row, true x1.62 (0.5 cm) | All options 0.92 vs 0.88 for flow-ramp + large | Nothing from the wall option: true wall is outside the clamp; all options also adds adaptive sigma |

Under this clamp the wall option gives no measured gain in any tested case. The data barely narrow the wall,
so the option stays near the fixed-wall baseline. The wall check reports the spreads as plain numbers; silence
or a small spread is not proof the entered wall is right.

### Wall check (all 120 study rows simulated [SYN])

Only when the wall option is on, the app fits quickly at wall 0.8x, 1.0x and 1.25x the entered wall and
reports the three answers and their spread, `(highest - lowest) / median at 1.0x`, as a percent of the
entered answer in one line in step 3 Diagnostics and one field in the export. There is no cut-off, no warning
and no banner; the old wall-interval-position warning and the 5% sensitivity banner are removed. If the
check is slow, Diagnostics first shows `WALL CHECK: checking the three wall answers...` and then fills in the
line. The check and ensembles are cached and it runs only when the wall switch is on. Full report:
`results/wall_sensitivity_study.md`.

| Case | n | Median spread | Spread range (min-max) |
|---|---:|---:|---:|
| Nominal wall (1.0x, simulated) | 30 | 3.50% | 0.07%-19.78% |
| Half wall (0.5x, simulated) | 30 | 0.69% | 0.11%-16.41% |
| Third wall (0.35x, simulated) | 30 | 0.76% | 0.12%-7.52% |
| 2.5 times wall (2.5x, simulated) | 30 | 4.06% | 0.17%-17.15% |
| EPA Fig2b (real lab) | 1 | 3.09% | - |
| Huang 2018 HDPE (real lab) | 1 | 0.78% | - |

- **Real lab answers:** EPA Fig2b 2565 / 2573 / 2494 ug/L at 0.8x / entered / 1.25x; Huang 2018 0.849 /
  0.846 / 0.842 ug/L.
- **Cost (custom example):** wall box off adds nothing. Box on adds 665 ms cold forecast-only (243 -> 908 ms)
  and 482 ms cold with plan (1190 -> 1672 ms) in the timing run; warm cached adds 0.0 ms forecast-only and
  -26.3 ms with plan (repeat-run noise). The three quick fits use the quick 300x90 setting and no sampling
  plan.
- **Exact line words:** `WALL CHECK: with the wall 20% thinner the answer is X ug/L, as entered it is Y ug/L,
  25% thicker it is Z ug/L. The spread is N% of the entered answer.` X, Y and Z are the answers at 0.8x,
  entered and 1.25x; N is the spread as a percent of the entered answer. The wall at 0.8x is 20% thinner
  than entered (the example words said 25% thinner, which would be 0.75x). Example (EPA Fig2b):
  `WALL CHECK: with the wall 20% thinner the answer is 2565 ug/L, as entered it is 2573 ug/L, 25% thicker it
  is 2494 ug/L. The spread is 3.09% of the entered answer.` Example (Huang 2018): `... 0.849 ug/L ... 0.846
  ug/L ... 0.842 ug/L ... 0.78% ...`

### Speed measured on the same custom example

The default forecast for these four rows (HDPE A 3/4in, inner radius 1.028 cm, wall 0.308 cm, forecast day 57,
budget 3) is **median 4.259 ug/L, 90% interval 3.164-5.500 ug/L**, with no model mismatch and three warnings:
two prior-edge warnings (D and T_exp) and the general MODEL LIMIT line. The app shows 3.16-5.50 ug/L and ranks
day 50 with a 72-h stagnation as the next test. These rows are placeholders, not real data; the same worked answer is in the top README.

Note: the `wall_uncertain` and all options on rows below were timed before the wall check; the measured
extra cost of the three quick forecasts is in the wall-check section above. Other rows are unchanged.

Single process, four example rows (three detected values and one unsampled flush), day-57 forecast. **Cold**
clears the ensemble cache and includes building the ensemble; **warm** is the median of 5 calls after one
warm-up. Budget 0 is forecast only; budget 3 adds the sampling plan. Timings vary by a few percent between
runs, and the plan dominates the budget-3 column.

| Setting | Forecast cold (ms) | Forecast warm (ms) | Plan cold (ms) | Plan warm (ms) |
|---|---:|---:|---:|---:|
| defaults | 264.0 | 58.6 | 1250.8 | 1128.7 |
| `wall_uncertain` | 254.4 | 59.1 | 1260.8 | 1138.3 |
| `adaptive_sigma` | 215.4 | 64.0 | 1387.0 | 1260.4 |
| `large_ensemble` | 1058.4 | 487.4 | 1952.2 | 1510.1 |
| `flow_uncertain` | 286.7 | 96.5 | 1218.0 | 1102.3 |
| `flow_ramp` | 296.9 | 110.5 | 1321.9 | 1195.0 |
| `flow_ramp` + `large_ensemble` | 1214.5 | 674.4 | 2264.1 | 1845.7 |
| all options on | 1299.2 | 737.1 | 4051.8 | 3534.4 |

## 3. What to turn on

- **Clean lab run** (stagnant line, wall and lab noise near the validated range): leave all boxes off. It gives
  control coverage 0.88, width 0.354 and abs error 0.090. If runtime is not a concern and you want control
  closer to 0.90, tick **Use a larger history ensemble** only (0.91; forecast-only refit about 8x slower, plan
  1.51 s vs 1.13 s).
- **A site where water may flow**: tick **Water may have flowed between tests (normal use)** for steady or
  unknown flow (0.90 in the flow study). If the flow may ramp up over time, tick **Flow may ramp up steadily
  between tests** instead (0.87 at 300x90; it disables the flowing-use box). Add **Use a larger history
  ensemble** for the best flow coverage (0.90 with ramp + large; plan 1.85 s).
- **A lab with high noise**: tick **Estimate the lab noise level from my results** (2x noise 0.63 -> 0.85;
  control 0.90; width 0.677 in noise, still below 0.90). If flow or wall problems may also be present, all
  options on reaches 0.89 in noise (width 0.826, plan 3.53 s).
- **A test set that changed a lot** (several things wrong together): tick **all five** boxes (wall uncertain,
  noise, larger ensemble, flowing use, flow ramp). All options on gives wall 0.92, sealed 0.84, batch 0.93,
  flow 0.90, noise 0.89, all five 0.81, control 0.93, at width 0.53-0.83 and plan 3.53 s. The thicker-wall
  truth (0.5 cm, x1.62) is outside the wall clamp, so the wall option does not recover it. All-five is still
  below 0.90. If only one cause is known, tick its single box instead.

## 4. Pull request chain

Thirteen open PRs, in chain order from the bottom (base `main`) to the top. All are open, none merged. For every
row the branch below is an ancestor of the branch above (0 commits behind) and `git merge-tree --write-tree`
returns exit 0 (clean, fast-forward merge). PR #2's base `main` is also an ancestor of its head; merge-tree is
clean. No branch is stale and none conflicts. Checked against the local branch tips and the PR pages.

**Head of the stack:** PR #14 (`freebuff/real-data-safety-fixes`). It sits on top of PR #13 and the rest of
the chain. A scratch-copy merge test (clone in a temporary folder, `git merge --no-ff --no-commit`, no push)
merged PR #14's head onto `main` and onto its immediate base `freebuff/noise-case-study`. Both merges were
clean with no conflicts.
The scratch copy was removed after the test; no GitHub merge or base-branch push was done.

| PR | Base branch | Head branch | Merge check |
|---|---|---|---|
| [#2](https://github.com/SahilGBhuva/pipememory/pull/2) | `main` | `freebuff/3e93332fb9d982d05d4f2a18` | Open; clean (fast-forward) |
| [#3](https://github.com/SahilGBhuva/pipememory/pull/3) | `freebuff/3e93332fb9d982d05d4f2a18` | `freebuff/custom-wall-uncertainty` | Open; clean (fast-forward) |
| [#4](https://github.com/SahilGBhuva/pipememory/pull/4) | `freebuff/custom-wall-uncertainty` | `freebuff/l19-mismatch-coverage` | Open; clean (fast-forward) |
| [#5](https://github.com/SahilGBhuva/pipememory/pull/5) | `freebuff/l19-mismatch-coverage` | `freebuff/l19-noise-scale` | Open; clean (fast-forward) |
| [#6](https://github.com/SahilGBhuva/pipememory/pull/6) | `freebuff/l19-noise-scale` | `freebuff/adaptive-sigma-option` | Open; clean (fast-forward) |
| [#7](https://github.com/SahilGBhuva/pipememory/pull/7) | `freebuff/adaptive-sigma-option` | `freebuff/adaptive-sigma-plan` | Open; clean (fast-forward) |
| [#8](https://github.com/SahilGBhuva/pipememory/pull/8) | `freebuff/adaptive-sigma-plan` | `freebuff/plan-control-drop` | Open; clean (fast-forward) |
| [#9](https://github.com/SahilGBhuva/pipememory/pull/9) | `freebuff/plan-control-drop` | `freebuff/big-ensemble-option` | Open; clean (fast-forward) |
| [#10](https://github.com/SahilGBhuva/pipememory/pull/10) | `freebuff/big-ensemble-option` | `freebuff/flow-profile-fix` | Open; clean (fast-forward) |
| [#11](https://github.com/SahilGBhuva/pipememory/pull/11) | `freebuff/flow-profile-fix` | `freebuff/flow-ramp` | Open; clean (fast-forward) |
| [#12](https://github.com/SahilGBhuva/pipememory/pull/12) | `freebuff/flow-ramp` | `freebuff/flow-ramp-browser-qa` | Open; clean (fast-forward) |
| [#13](https://github.com/SahilGBhuva/pipememory/pull/13) | `freebuff/flow-ramp-browser-qa` | `freebuff/noise-case-study` | Open; clean (fast-forward) |
| [#14](https://github.com/SahilGBhuva/pipememory/pull/14) | `freebuff/noise-case-study` | `freebuff/real-data-safety-fixes` | Open; clean (fast-forward); head of stack; scratch merge onto `main` and onto its base clean |

## 5. Checkbox wording check

The changed checkbox is **Estimate the lab noise level from my results**. I opened Custom investigation in a
browser at 500 px width and read the full expanded text (screenshot below; checkbox off by default).

![Changed checkbox text](../screenshots/custom-sigma-checkbox.png)

The words are clear: the text first explains what leave-one-out means in plain words ("compare each detected
result with a fit that leaves that result out"), then names it, states the time cost (64 ms vs 59 ms in the
forecast-only test) and the limits (never lowered, 3 detections needed, rough estimate, off by default). The
paragraph is long (five lines at this width), but each sentence has one idea and no unexplained term.

## 6. Checks, limits and decisions

- **Tests:** the full test suite passes (`.venv/bin/python -m pytest -q`), with expected failures (xfailed)
  documenting limitations; see `CHANGELOG.md` for the current count. The JS syntax check
  (`node --check web/js/*.js`) passes. No default or setting changed. An earlier update added the top-level
  `README.md`, fixed report wording to match the final matrix (guide width line; `noise_case_study.md`
  all-on setting label; earlier-estimator notes in `adaptive_sigma_option.md`, `flow_case_study.md`,
  `flow_ramp_study.md`, `large_ensemble_option.md` and `noise_scale_study.md`; historical labels in
  `FINDINGS.md` and `fix_verification.md`), and checked the PR chain and scratch merge. Before that, the
  signed-error bias study (`results/bias_study.md`, direct cause tests and upper 95% bound check) and one
  bias line in the user guide (`results/README.md`) were added; the all-five miss split
  (`results/all_five_misses.md`; noise 11, flowing use 6, sealed outer 2, wall 0, batch exposure 0) and the
  plain guide were added just before. Earlier updates removed the wall warning banner and 5% cut-off and
  replaced them with a plain wall check.
- **No defaults changed; no new settings; no PR merged.**
- **Limits:** all matrix numbers are simulated [SYN]. The matrix tests the six named combinations only; it does
  not isolate `wall_uncertain` or `flow_uncertain` alone (those use their dedicated studies). "All options on"
  has wider intervals and higher absolute errors than the default in several cases even when coverage is high.
  The noise case remains below 0.90 because six results leave the scale uncertain; all-five remains below
  0.90 even with all options on (0.81). The wall clamp only covers walls within 0.8-1.25x of the entered value;
  true walls at x0.35, x0.5, x1.62 and x2.5 are outside it. The bias study is simulated [SYN]; its sign-test
  p-values reuse the same truths across settings and are descriptive; the upper 95% bound check is not a
  calibrated interval.
- **Decision needed:** (1) keep every option off by default, or make any option a default (recommendations
  above are situation-based, not a default change); (2) whether the wall clamp tradeoff is acceptable: wrong
  walls outside 0.8-1.25x get no real gain, the data barely narrow the wall inside the clamp, and the wall check
  shows three answers and a spread with no threshold or banner; whether to keep the clamp option and the plain
  wall check is your call; (3) whether
  the remaining under-coverage (noise 0.85-0.89, all-five 0.81, flow below 0.90 without ramp+large) is
  acceptable or needs more lab results or wider intervals; (4) whether to merge any PR in the chain or keep
  them open. `flow_uncertain` and `flow_ramp` both exist and ramp overrides flow; whether to keep both visible
  is your call; (5) whether to show the upper 95% bound beside the median answer in the app or report (it
  under-covers: truth sits under it 82.9% overall and 81% on all five with all options on), and whether the
  one-line guide note is enough. No default interval or correction factor was changed.

## Sources

- This matrix: `results/summary_matrix.json`, `results/summary_matrix_rows.csv`, `scripts/summary_matrix.py`.
- Speed: `results/summary_speed.json`, `scripts/summary_speed.py`.
- Earlier studies: `results/mismatch_coverage.md` (L19), `results/noise_case_study.md`,
  `results/adaptive_sigma_option.md`, `results/noise_scale_study.md`,
  `results/large_ensemble_option.md`, `results/plan_control_drop.md`,
  `results/flow_case_study.md`, `results/flow_ramp_study.md`,
  `results/wall_uncertainty_option_0.80-1.25.md`, `results/wall_sensitivity_study.md`,
  `scripts/wall_sensitivity_study.py`. Earlier studies whose adaptive-sigma rows use the in-sample
  estimator are labelled at the top of each file; final adaptive numbers are in
  `results/summary_matrix.json` and `results/summary.md`.
- Checkbox screenshot: `screenshots/custom-sigma-checkbox.png`.
- User guide, all-five miss split and bias study: `results/README.md`, `results/all_five_misses.md`,
  `results/all_five_misses_rows.csv`, `scripts/all_five_misses.py`, `results/bias_study.md`,
  `results/bias_study_rows.csv`, `results/bias_study.json`, `scripts/bias_study.py`.
