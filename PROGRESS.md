# PROGRESS

Last updated: Sat Dec 19 2026. Repo: https://github.com/SahilGBhuva/pipememory (branch `main`, clean).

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
- App custom mode: optional wall-thickness uncertainty (wall drawn log-uniformly 0.25–3× the entered value; off by
  default, so the fixed nominal wall is unchanged), with service, API and export tests.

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
- **[SYN] Uncertain-wall option in the app (L17 follow-up, 2026-12-19):** the single-ensemble option of Custom
  investigation ("My wall thickness is uncertain", wall log-uniform 0.25–3×, opt-in), same method as the L17 study
  (seed 20261214, 30 truths per wall, app ensemble n_phys=300). Forecast 90% coverage, option off → on:
  wall ×0.5 0.50 → 1.00, ×0.35 0.40 → 0.93, ×2.5 0.90 → 0.87, control ×1.0 0.90 → 0.93; intervals 1.5–1.8× wider.
  The posterior does **not** pin down the wall: at ×0.5 the 90% wall interval averages 0.32–2.01 (median 0.61).
  This is the single-ensemble option, **not** the structural mixture result above
  (`results/wall_uncertainty_option_0.25-3.00.md`, `scripts/wall_uncertainty_option.py`).
- Tests: **284 passed, 2 xfailed** (`.venv/bin/python -m pytest -q`, run 2026-12-19).

## Open issues (documented, not fixed)

- **L17 (partly fixed):** with fixed wall members a truth at wall ×0.5 is under-covered (0.67) and mostly
  unflagged.   The new continuous wall member reaches 0.90 at ×0.5 and 0.77 at ×0.35, but very thin walls are
  still under-covered. The app exposes it as an opt-in in Custom investigation ("My wall thickness is uncertain");
  the default structure set does not include the continuous member yet. Measured for that single-ensemble option:
  forecast coverage 0.50 → 1.00 at ×0.5 and 0.40 → 0.93 at ×0.35, 0.90 → 0.87 at ×2.5, intervals 1.5–1.8× wider;
  the wall itself is not recovered (`results/wall_uncertainty_option_0.25-3.00.md`).
- **L14:** EPA physics and parameters do not transfer to the independent Huang 2018 dataset.
- **L18:** the planner does not beat the best fixed schedule chosen in hindsight.
- **L19:** all strategies under-cover when the model is wrong; the mismatch warning is an imperfect safeguard.
- Two strict xfails in `tests/test_adversarial_engine.py`: the D-10×-below-prior case (L6-adjacent
  non-identifiability) and the thin-wall under-coverage case (L17).

## Next actions (post-competition, not started)

- Decide the direction: engine (L18 design quality, L19 mismatch under-coverage), or write-up and release.
- Consider making the continuous wall the app default (decided against for now by the owner; old results stay comparable).
