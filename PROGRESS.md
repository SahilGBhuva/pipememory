# PROGRESS

Last updated: Sun Dec 20 2026. Repo: https://github.com/SahilGBhuva/pipememory (branch `main`, clean).

Evidence labels used everywhere:
- **[REPRO]** numerical reproduction of the paper's *published model curves*. This is code verification, not physics validation.
- **[EXP]** retrospective validation against *measured* EPA lab data (stagnant lab pipes; not field validation).
- **[SYN]** synthetic benchmark with simulated hidden truths (not measurements).

## Competition status

- Non-Trivial Blind Spot Hackathon: **submitted** (hard deadline Sun Dec 13, 10:00 AM PT).
- Public repo: https://github.com/SahilGBhuva/pipememory
- Public app: https://pipememory.vercel.app (FastAPI on one Vercel Python function, free tier).
- Demo video: https://youtu.be/3LYf3KbB3Dw (1:59).
- Submission package: `submission/FINAL_SUBMISSION.md`, indexed by `submission/SUBMISSION.md`.

## Done

- Physics solver (`src/physics/pipe_wall.py`): conservative finite volume, exact in time (symmetric
  eigendecomposition), outer sink as in the paper, exact mass ledger.
- Inference (`src/inference/ensemble.py`): exact schedule-aware forward model, censored lognormal
  likelihood, mismatch / prior-edge / low-ESS diagnostics, 6-structure structural ensemble.
- Optimizer (`src/optimization/design.py`): greedy budgeted design on common random numbers, 4 objectives,
  8 baselines, receding-horizon adaptive variant, information-only scoring.
- EPA retrospective validation with the measured SI Table S1 geometry.
- Synthetic benchmark v2 (`results/benchmark_v2_analysis.md`, `results/benchmark_rows.csv`).
- Independent cross-lab check: Huang 2018 crude-oil data (`results/independent_huang2018.md`).
- App: `app.py` (FastAPI) + `webapp/service.py` + static front end in `web/`, three modes
  (EPA lab evidence, field scenario, custom investigation), CSV template, export.
- README, limitations register (L1–L21), neglectedness audit, judge Q&A, submission materials, video.
- App custom mode: optional wall-thickness uncertainty (wall drawn log-uniformly 0.8–1.25× the entered value;
  off by default, so the fixed nominal wall is unchanged), with service, API and export tests.

## Verified results

- **[REPRO]** All 10 published model curves (Fig2–4) reproduced to RMS log 0.0004–0.026, with measured
  geometry and no tuning (`results/table_s1_geometry_check.md`).
- **[EXP] Hold-out, Fig2a–d:** fit D and C0 on days 0–3, predict later days. Leak-free RMS log error
  **0.163** (about 18%) vs 0.420 for a decay fit (`results/epa_validation_audit.md`).
- **[EXP] Intervals on lab data:** plug-in 80/95% cover 0.73/0.92; with parameter uncertainty 0.94/0.97.
- **[EXP] Independent lab data (Huang 2018):** **not reproduced**, 11 of 12 points missed; the mismatch
  warning fires from the 3rd sample.
- **[SYN] Benchmark v2** (300 simulated pipes, 12 settings, 2 decision windows):
  - vs back-to-back 72-h practice: **12 wins / 0 ties / 0 losses**.
  - vs the best fixed schedule chosen in hindsight: **1 win / 8 ties / 3 losses**; adaptive variant 0 / 4 / 8.
  - 90% coverage under model mismatch: **0.00–0.23** per strategy averaged over settings
    (0.84–0.92 when the model is right). L19.
- **[SYN] History ambiguity:** the same first result gives 1.7–2.6× different day-57 rebound across the
  published parameter sets; exposure duration explains 75% of the forecast log-variance.
- **[SYN] Structural ensemble:** mismatch-regime coverage 0.34 → 0.64.
- **[SYN] Continuous wall thickness (L17, 2026-12-14):** adding one member with a log-uniform wall 0.25–3.0 ×
  nominal raises 90% coverage at a day-57 72-h test, same truths and data, 30 truths per wall:
  wall ×0.35 0.43 → 0.77, ×0.50 0.67 → 0.90, ×2.5 0.90 → 0.90, with intervals about 20% wider
  (`results/continuous_wall_0.25-3.00.md`, `scripts/continuous_wall.py`). A narrower span (0.4–2.0) reached only
  0.80 at ×0.5. It is an opt-in set (`CONTINUOUS_WALL_STRUCTURES`); the default keeps point walls so old results
  stay comparable.
- **[SYN] Uncertain-wall option in the app (L17 follow-up, rerun 2026-12-20):** the single-ensemble option of
  Custom investigation ("My wall thickness is uncertain", wall log-uniform 0.8–1.25× the entered value, opt-in),
  same method as the L17 study (seed 20261214, 30 truths per wall, app ensemble n_phys=300). The earlier run
  used 0.25–3×; the clamp was narrowed so draws stay close to the entered wall. Forecast 90% coverage, option
  off → on: wall ×0.5 0.50 → 0.53, ×0.35 0.40 → 0.40, ×2.5 0.90 → 0.87, control ×1.0 0.90 → 0.90; intervals
  essentially unchanged (mean log width 0.347 → 0.358 at ×0.5); mismatch flags equal fixed nominal. The wall
  posterior stays near the entered wall (90% wall interval averages 0.82–1.22, median 0.99 at ×1.0; 0 covered
  at true walls outside the clamp). The earlier large gains at ×0.5 (0.50 → 1.00) and ×0.35 (0.40 → 0.93) are
  gone by design. This is the single-ensemble option, **not** the structural mixture result above
  (`results/wall_uncertainty_option_0.80-1.25.md`, `scripts/wall_uncertainty_option.py`).
- **[SYN] Where the intervals under-cover when the model is wrong (L19, 2026-12-19):** one mismatch change at a
  time on the same in-prior truths, data and seed as the structural study (`scripts/mismatch_coverage.py`, 100
  truths per scenario; default ensemble = what the app uses). 90% coverage: well specified 0.88; batch exposure
  0.86; thicker wall 0.83; sealed outer wall 0.80; **2× lab noise 0.63**; **flowing use between tests 0.27**;
  all five together 0.37. At the stated 50% level the intervals cover 0.09 (flowing) and 0.08 (all five) instead
  of 0.50. The 7-structure mixture (engine option, not the app default) gives well specified 0.90 (width +19%),
  flowing use 0.88, thicker wall 0.89, sealed 0.86, batch 0.92, but not 2× noise (0.63) and still only 0.60 for
  all five (`results/mismatch_coverage.md`).
- **[SYN] Noise-scale options (L19 option 2, 2026-12-19):** new opt-in flags in `update` (`adaptive_sigma=True`: sigma
  from the residuals of a first fit; `likelihood="student_t"`, df 4; both default off). Same cases, truths and data
  as the L19 study (100 truths per case), default ensemble. 90% coverage, default → residual sigma → Student-t → both:
  control 0.88 → 0.89 / 0.89 / 0.89; 2× noise 0.63 → 0.78 / 0.77 / 0.83; flowing use 0.27 → 0.70 / 0.52 / 0.75.
  Widths: control 0.354 → 0.377 / 0.408 / 0.427, noise 0.348 → 0.565 / 0.500 / 0.661. Fit time per analysis 12.2 ms →
  19.0 / 25.0 / 45.5 ms (reference: fixed sigma ×2 gives 0.99 / 0.90 / 0.81 with control width 0.654). Mean sigma in
  the noise case 0.259 vs true 0.30 (`results/noise_scale_study.md`, `scripts/noise_scale_study.py`).
- **[SYN] Noise-scale checkbox in Custom investigation (2026-12-19):** `adaptive_sigma` wired through the web API
  (default false), `custom_analyze`, the result note, the export and the Custom investigation checkbox "Estimate the
  lab noise level from my results"; Student-t stays engine-only. Same method as L19, run through the app's own
  `custom_analyze` (budget 0 for the forecast; the day-51 evaluation flush passed as an unsampled row), 100 truths
  per case. 90% coverage, off → on: control 0.88 → 0.89 (1 gained, 0 lost; width 0.354 → 0.377, mean sigma 0.161),
  2× noise 0.63 → 0.78 (15 gained, 0 lost; width 0.348 → 0.565, sigma 0.259, raised in 83% of truths), flowing use
  0.27 → 0.70 (43 gained, 0 lost; width 0.225 → 0.610, sigma 0.364, raised in 97%), all five 0.37 → 0.77. No truth
  lost coverage in any scenario. Clean time per forecast-only call 33.7 → 42.0 ms; with the budget-3 plan
  337 → 354 ms (`results/adaptive_sigma_option.md`, `scripts/adaptive_sigma_option.py`).
- **[SYN] Plan uses the estimated sigma with the same flag (2026-12-19):** with `adaptive_sigma` on, the Designer
  scores candidate tests with the fitted sigma (`diagnostics["plan_sigma"]`); off stays 0.15. Same method, budget 3
  on the six L19 tests (candidates day 48/51, 8–72 h): the picked plan is identical to off in 93% of control truths,
  57% of 2× noise and 27% of flowing use (28% all five). With raised sigma plans shift from the day-48 72-h test to
  shorter 8-h tests (day 51 8-h: noise 0.38 → 0.59; flowing 0.27 → 0.57) and use more budget (flowing 1.73 → 1.94
  tests; all five 1.58 → 1.92). Expected forecast variance before new tests 0.010 → 0.029 (noise), 0.006 → 0.037
  (flowing); expected reduction 0.004 → 0.012 and 0.002 → 0.011. After carrying out the plan (simulated results on
  the same truths): control 90% coverage 0.84 (off) / 0.85 (on) vs stated 0.90 (flushes only: 0.90 / 0.90), gained 1,
  lost 0; 2× noise 0.56 → 0.76; flowing 0.37 → 0.74; all five 0.28 → 0.73
  (`results/adaptive_sigma_option.md`, `scripts/adaptive_sigma_option.py`).
- **[SYN] Why the control coverage drops after the plan (2026-12-19):** control case, flag off, 500 truths
  (seed 20261212): 90% coverage 0.886 with six tests, 0.890 with the planned flushes only, 0.895 with one
  planned test only, 0.856 with the two planned results (app 300x90; paired 45 lost, 28 gained, z 1.99), 0.860
  with a fixed extra test pair not chosen by the plan. The app path and a direct engine refit on the same data
  and target agree (0 of 500 coverage differences). Cause: the fixed 300x90 ensemble loses resolution as the
  posterior narrows (ESS 72.7 → 43.6; interval 6.4% narrower than the realised errors justify); 900x270 /
  1800x540 on the same data give 0.874 / 0.872 (width/implied 0.98 / 0.97). Not the target, the
  expected-variance objective, one-test plans or the 8-h tests (8 h second test 0.855 vs 24 h 0.831, 48 h 0.900,
  72 h 0.818). The safe fix (larger ensemble for the forecast) is now an opt-in checkbox in Custom investigation,
  off by default (`results/large_ensemble_option.md`).
- **[SYN] Larger-ensemble option in Custom investigation (2026-12-19):** `large_ensemble` wired through the web API
  (default false), `custom_analyze`, the result note, the export and the checkbox "Use a larger history ensemble
  (900×270 instead of 300×90)". When on, the forecast, the plan and the diagnostics all use the same 900×270
  ensemble (243,000 scenarios); diagnostics report `n_phys`, `n_conc`, `n_scenarios` and `ensemble`. Default stays
  300×90 (27,000 scenarios); all old numeric fields are unchanged when off. 7 L19 cases, 100 truths per case, seed
  20261212, 90% coverage base → large: control 0.88 → 0.91, batch 0.86 → 0.90, wall 0.83 → 0.86, sealed 0.80 → 0.81,
  2× noise 0.63 → 0.63, flowing 0.27 → 0.38, all five 0.37 → 0.38 (32 gained, 9 lost overall); intervals 1.3–13.9%
  wider. With `adaptive_sigma` also on: sigma → both 0.89 → 0.91 (control), 0.78 → 0.79 (2× noise), 0.70 → 0.72
  (flowing), 0.77 → 0.77 (all five), 11 gained and 2 lost overall; the sigma estimate runs on the same 900×270
  ensemble and the plan uses the fitted sigma with it. Time per 2× noise call: forecast only 32.8 → 243.2 ms,
  budget-3 285 → 510 ms (`results/large_ensemble_option.md`, `scripts/large_ensemble_option.py`).
- **[SYN] Flowing-use case: cause and opt-in fix (L19 flow follow-up, 2026-12-19):** on the L19 flowing-use truth
  (`flow_between`: clean water flows in every gap between tests; tests themselves stagnant 72-h draws), the
  default model's 90% coverage is 0.27 (300×90; 0.38 with 900×270) with width 0.225 vs 0.80 implied, abs error
  0.204, mismatch flag 55%. Cause: wrong profile shape (stagnant gaps assumed). Errors are both off-centre
  (re-centred coverage 0.23) and too narrow (width-only coverage 0.28), misses on both sides. A full-gap flow oracle
  restores coverage 0.91, width 0.435, abs error 0.091, mismatch 0%. Shape variants: default covers 0.54 when flow
  stops part-way through each gap, 0.45 when it starts part-way and 0.34 for a rising ramp. Four candidate fixes
  (100 truths, seed 20261212, option off/on; order small off, small on, large off, large on): flow_mix
  (stagnant+full flow) flow 0.90/0.90/0.91/0.91, control 0.85/0.87/0.90/0.90; flow_frac_only (uniform f, no
  stagnant point) flow 0.86/0.86/0.89/0.89, control 0.69/0.71/0.75/0.76; flow_stag_frac (stagnant+fraction) flow
  0.80/0.81/0.87/0.87, control 0.86/0.88/0.89/0.90; flow_mix3 (stagnant+full flow+unknown fraction f~U(0,1) of each
  gap) flow 0.90/0.90/0.91/0.91, control 0.90/0.90/0.91/0.91. Kept flow_mix3: flow stop/start 0.86/0.93; a ramp
  still fails (0.46 vs 0.34 default; best candidate 0.51) because the flow fraction is constant across gaps. Wired
  as opt-in `flow_uncertain` (default false; checkbox "Water may have flowed between tests (normal use)"; API
  field, assumption text, status/detail notes, export, diagnostics `structures` and `mean_flow_fraction`). Engine
  support is opt-in (`build_ensemble(..., flow_fraction_range=(lo,hi), flow_order='first'|'last')`; default None
  unchanged, f=0 equals stagnant and f=1 equals full-gap flow). Old numeric fields unchanged when off; combines with
  `adaptive_sigma`, `large_ensemble` and `wall_uncertain` (wall span inside each structure).
  (`results/flow_case_study.md`, `scripts/flow_case_study.py`; 700 jobs, 100 truths, 7,700 rows, 382 s).
- **[SYN] Steady flow ramp: fourth structure and opt-in `flow_ramp` (L19 ramp follow-up, 2026-12-19):** the
  L19 ramp truth (flowing fraction of each gap rises 0.20, 0.35, 0.50, 0.65, 0.80, 0.95; flow first in each
  gap) under-covered with the default (90% coverage 0.34 at 300×90, 0.37 at 900×270) and the current flow
  option (0.46/0.46). A ramp-only ensemble covered it (0.89 at 300×90), but an equal-weight four-structure
  mixture (stagnant + full flow + unknown fraction + rising ramp) reached only 0.82/0.84: the other structures
  held about 45% of the posterior weight and pulled the median too high (bias +0.13 log, all misses on the
  high side). Keeping the ramp as the fourth structure with prior weight 1/2 (other three 1/6 each) fixed it.
  Full study: 7 L19 cases plus shallow (0.10 + 0.08i), medium (existing) and steep (0.05 + 0.25i) ramps, 100
  truths, seed 20261212, 300×90 and 900×270, adaptive sigma off/on, 12,000 rows, 512 s. 90% coverage default →
  ramp option, adaptive sigma off (small/large): shallow 0.55 → 0.92 / 0.56 → 0.95; medium 0.34 → 0.86 /
  0.37 → 0.85 (current flow option 0.46 / 0.46); steep 0.33 → 0.89 / 0.36 → 0.93. Ramp option widths 0.59–0.62,
  abs errors 0.12–0.16, mismatch 0% on all three ramp truths; adaptive sigma on gives ramp coverage 0.86–0.95.
  Stagnant control default → flow → ramp: 0.88 → 0.90 → 0.91 (300×90) and 0.91 → 0.91 → 0.92 (900×270),
  0.92–0.93 with adaptive sigma on; ramp control width 0.41–0.44 and abs error 0.10–0.11 (slightly wider/higher
  error than the 3-structure flow mix). Other L19 cases (ramp option, small/large, sigma off): wall 0.85/0.88,
  sealed 0.81/0.82, batch 0.90/0.88, flowing use 0.87/0.90 (current flow 0.90/0.91), 2× noise 0.63/0.65
  (0.82/0.81 with adaptive sigma on vs 0.78/0.78 for flow), all five 0.64/0.67 (current flow 0.66/0.69).
  Wired as new opt-in `flow_ramp` (default false; checkbox "Flow may ramp up steadily between tests"; overrides
  `flow_uncertain` when both are on; default and 3-structure flow path unchanged). Engine additions opt-in:
  `flow_slope_range`, mixed fractional flow order per structure, and optional `structure_weights`; diagnostics
  add `structures`, `mean_flow_fraction` and `mean_flow_slope`; assumption text, status/detail and export
  updated. (`results/flow_ramp_study.md`, `scripts/flow_ramp_study.py`).
- **[SYN] 2x-noise error split and leave-one-out scale fix (L19, 2026-12-20):** on the same 100 truths, seed 20261212 (`scripts/noise_case_study.py`, 109 s, 3 scenarios x 3 ensembles): raw log errors are Gaussian (excess kurtosis 0.076, max |z| 3.30, |z|>3 in 4/600) and the test-to-test SD does not differ significantly (Levene p 0.371, Bartlett p 0.072); bias is small (-0.024 log). The problem is the scale estimate: old in-sample adaptive sigma averages 0.259 vs true 0.30, 67% of truths below 0.30, 17% at the 0.15 floor; misses have sigma 0.196 vs 0.277 covered and are mostly above the interval (16/22); coverage by sigma quartile is 0.56, 0.72, 0.88, 0.96. Candidates (noise / control 90% coverage, 90% width, abs error) with other options off and on (on = flow_ramp 300x90 + large_ensemble 900x270 + old adaptive): C1a raw per-test LOO scales 0.78/0.92 off, 0.80/0.95 on (noise paired 4 gained/5 lost on; too noisy); C1b shrunk per-test LOO scales (nu=4) 0.83/0.90 off (width 0.674/0.425, abs 0.164/0.090), 0.85/0.93 on (width 0.813/0.541, abs 0.197/0.108; noise paired 6/2); C2 8-point sigma grid around adaptive estimate 0.82/0.89 off (0.628/0.407, 0.159/0.090), 0.83/0.93 on (0.731/0.484, 0.184/0.104; noise paired 2/0); C3 Student-t df=3 0.77/0.89 off (0.523/0.419, 0.175/0.092), 0.85/0.93 on (0.786/0.520, 0.187/0.104; noise paired 4/0); C3 + improved scale all-on 0.88/0.93 at width 0.914/0.598. **Kept:** fix the existing opt-in `adaptive_sigma` estimator to use leave-one-out residuals (each detected result predicted by a fit leaving it out; RMS x sqrt((n-1)/n)); default off unchanged. Results off -> on: base noise 0.63 -> 0.85 (22 gained/0 lost; width 0.348 -> 0.677, abs 0.164 -> 0.158), control 0.88 -> 0.90 (2 gained/0 lost; width 0.354 -> 0.420, abs 0.090 -> 0.089); flow_ramp 300x90 adaptive old -> new noise 0.82 -> 0.88, control 0.92 -> 0.93 (width 0.646 -> 0.828, 0.436 -> 0.531; all-five 0.76 -> 0.80, default all-five 0.37 -> 0.78); all options on (ramp 900x270 + large + adaptive) noise 0.81 -> 0.87 (6 gained/0 lost; width 0.648 -> 0.812, abs 0.183 -> 0.191), control 0.93 -> 0.93 (width 0.444 -> 0.535, abs 0.104 -> 0.107). Engine sigma matches the study row exactly on truth 0 (0.266199). Still below 0.90: with six results (~five residual df) the scale sampling uncertainty remains; oracle true sigma 0.30 gives 0.90; heavier tails, a sigma grid and per-test scales do not beat the simpler fix without more width. (`results/noise_case_study.md`, `.json`, `_rows.csv`, `_split_rows.csv`, `_split_data.json`; `scripts/noise_case_study.py`.)
- Tests: **the full test suite passes**, with expected failures (xfailed) documenting limitations (`.venv/bin/python -m pytest -q`; see `CHANGELOG.md` for the current count).

## Open issues (documented, not fixed)

- **L17 (partly fixed):** with fixed wall members a truth at wall ×0.5 is under-covered (0.67) and mostly
  unflagged.   The new continuous wall member reaches 0.90 at ×0.5 and 0.77 at ×0.35, but very thin walls are
  still under-covered. The app exposes it as an opt-in in Custom investigation ("My wall thickness is uncertain");
  the default structure set does not include the continuous member yet. Measured with the current 0.8–1.25× clamp:
  forecast coverage 0.50 → 0.53 at ×0.5, 0.40 → 0.40 at ×0.35, 0.90 → 0.87 at ×2.5, control 0.90 → 0.90;
  intervals essentially unchanged; walls far outside the entered value are not covered
  (`results/wall_uncertainty_option_0.80-1.25.md`). The older 0.25–3× run gave 0.50 → 1.00 at ×0.5 and 0.40 → 0.93
  at ×0.35, but drew walls far outside the entered value.
- **L14:** EPA physics and parameters do not transfer to the independent Huang 2018 dataset.
- **L18:** the planner does not beat the best fixed schedule chosen in hindsight.
- **L19:** all strategies under-cover when the model is wrong; the mismatch warning is an imperfect safeguard.
  Decomposed (`results/mismatch_coverage.md`): flowing use between tests is the dominant single cause (90% coverage
  0.88 → 0.27), then 2× lab noise (→ 0.63); batch, sealed outer wall and a thicker wall cost 0.02–0.08. The warning
  fires in 59% of the all-five case; coverage is 0.39 when it fires and 0.32 when it does not. Options that need a
  decision (not implemented, defaults unchanged): (a) use the existing 7-structure mixture (app default or
  opt-in): control 0.88 → 0.90, flowing use 0.27 → 0.88, all five 0.37 → 0.60; costs 7× draws and +19% interval
  width, part of the gain is in-set, and it does not fix 2× noise (0.63); (b) noise scale, now an opt-in checkbox in
  Custom investigation (off by default; `results/adaptive_sigma_option.md`, `results/noise_scale_study.md`): the
  improved leave-one-out residual-sigma estimate raises 90% coverage 0.63 → 0.85 at 2× noise (0.82 → 0.88 with flow_ramp,
  0.81 → 0.87 all options on) and all-five 0.37 → 0.78 while the control stays 0.90 (was 0.88; width +19%);
  no truth lost coverage in noise (22 gained/0 lost off; 6/0 all on). The old in-sample estimate gave 0.78 at 2× noise;
  per-test scales, a sigma grid and Student-t df=3 did not beat the kept fix without extra width (`results/noise_case_study.md`). Student-t (df 4) alone gives 0.77 / 0.52 and the combined
  version 0.83 / 0.75 at 2.4× the fit time; Student-t stays engine-only. With the flag on the plan scores candidate
  tests with the fitted sigma; off keeps 0.15. A decision is needed on whether the checkbox stays an experiment or
  becomes the default. A second opt-in checkbox (larger history ensemble 900×270, off by default;
  `results/large_ensemble_option.md`) raises control 0.88 → 0.91 and flowing 0.27 → 0.38, and with the noise
  option on adds 11 gained / 2 lost across the 7 cases; a decision is also needed on whether it stays opt-in. A
  third opt-in checkbox (flowing use between tests, off by default; `results/flow_case_study.md`) mixes stagnant
  gaps, full-gap flow and an unknown flowing fraction f~U(0,1) estimated from the data: flow 0.27 → 0.90 and
  control 0.88 → 0.90 at 300×90 (0.38 → 0.91 and 0.91 → 0.91 at 900×270), unchanged with adaptive sigma on; flow
  stop/start 0.86/0.93, but a flow that ramps over time still under-covers (0.46) and needs a time-varying flow
  model; decision needed on whether it stays opt-in. The
  small control drop after the plan is mostly the resolution of the fixed 300x90 ensemble, not the plan
  (`results/plan_control_drop.md`); (c) widen
  intervals or switch model when the mismatch flag fires: the flag is raised too rarely (55% flowing, 26% noise)
  to be a reliable guard.
- Two strict xfails in `tests/test_adversarial_engine.py`: the D-10×-below-prior case (L6-adjacent
  non-identifiability) and the thin-wall under-coverage case (L17).

## Next actions (post-competition, not started)

- Decide the direction: engine (L18 design quality, L19 mismatch under-coverage), or write-up and release.
- Consider making the continuous wall the app default (decided against for now by the owner; old results stay comparable).
- L19 fix: owner decision among the options listed under L19 above (structural mixture default/opt-in, noise-scale model, flag-triggered widening). The residual-sigma option, the larger-ensemble option and the flowing-use option are implemented as opt-in checkboxes in Custom investigation (off by default); decision: keep them as experiments or make them the default, and whether to add a time-varying flow model for ramps.
