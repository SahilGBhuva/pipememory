# Independent verification of the engine fixes F2–F7 (main `fadb669`, merged as `b93e4e6`)

## Method
- I read the diff of `src/inference/ensemble.py` and `src/optimization/design.py` since `873d598`.
- I checked every xfail marker the owner removed from `tests/test_adversarial_engine.py`. The owner did not change any test body, except that `test_inverse_crime_expected_vs_realized` now calls `expected_posterior_objective`. That is appropriate, because `expected_objective` is now a relative score.
- I added new probes in section 8 of that file. All numbers below are printed as `MEASURE verify-…` lines by `pytest -s tests/test_adversarial_engine.py`.

**Results:**
- Adversarial suite: 31 passed, 5 xfailed (strict).
- Full repository suite: 155 passed, 5 xfailed. That count includes files other sessions added concurrently.
- Everything is simulated. No number here is a measurement.

**Setup:**
- Geometry: 3/4" HDPE A, measured (SI Table S1), r = 1.028 cm, wall 0.308 cm.
- 20 wall cells; σ = 0.15 unless stated otherwise.

## Verdicts

| Fix | Claim | Verdict |
|---|---|---|
| F2 | C_exp floor 0.01, so clean-pipe nondetects are no longer reported as a mismatch | **VERIFIED** (no regression found; residual prior sensitivity) |
| F3 | Edge checks on D, K and T_exp (`FitDiagnostics.edges`) | **VERIFIED** for T_exp; **PARTIAL** overall (D trade-off, see below) |
| F4 | Greedy stops when no test helps (`unspent`, `stop_reason`) | **PARTIAL**: it still buys a zero-information test; the stop rule never triggered in the probe |
| F4b | Information-only scoring against the same flush schedule | **PARTIAL**: exact for a single test and picks are sensible, but it is not exact for sets and the reported score can be negative |
| F5 | `.ess` counts physics draws, `.ess_grid` is kept | **VERIFIED** |
| F6 | σ floored at 0.142 (`.sigma_used`) | **PARTIAL**: coverage is restored by policy, not by the ensemble; the Designer does not apply the floor |
| D-10× | Reworded as a "LIMITATION" | **FAIR**, but a non-identifiability warning is still missing |

### F2: C_exp floor 0.01 (VERIFIED)
- **Clean pipe** (`test_default_prior_handles_clean_pipe_nondetects`): five nondetects at DL 0.5 now give `mismatch=False`, χ² 0.0, ESS 79.6. Before the fix this was mismatch, χ² 40.9. It passes for the right reason: the prior now contains low-exposure histories.
- **No regression for moderate contamination** (`test_c_floor_no_bias_for_moderate_contamination`): the truth was 200 µg/L with 3 detects, over 100 trials.

  | prior floor | QoI 90% coverage | median log bias, QoI | C_exp coverage | median log bias, C_exp |
  |---|---|---|---|---|
  | 10 (`n_conc=60`) | 0.85 | −0.011 | 0.90 | +0.033 |
  | 0.01 (`n_conc=90`) | 0.85 | −0.024 | 0.92 | +0.030 |

  The 7-decade prior does not pull a detectable history low.
- **Clean-pipe P(exceed 5 µg/L)** (`test_clean_pipe_exceedance_plausible`): after five nondetects at DL 0.5, P(a 72 h test at day 33 exceeds 5 µg/L) = 0 for floors of 0.001, 0.01 and 1. The q95 moves from 0.042 to 0.051 to 0.086, i.e. 2× across 3 decades of floor. The nondetect warning is always present.
  - This is plausible: the DL is 10× below the MCL, and the model's rebound decays.
  - The forecast's **tail** (q95) is mildly prior-driven, but the decision is not.
- **Residual risks:**
  1. **High-DL nondetects stay prior-dominated.** At DL = 50, P(the next 7-day test exceeds 5) still varies 8.5× with the floor (0.041 → 0.350, probe3c).
  2. **Probabilities are printed as hard numbers.** P(exceed) is shown as exactly 0, or about 1e-78 after a single nondetect. These are statements conditional on the model; the UI should show something like "< 0.1 % (model-conditional)".
  3. **The grid got coarser.** The default grid is now 90 levels over 7 decades, a log spacing of 0.181 against 0.156 before. Tests that pass `n_conc=60` explicitly now get a spacing of 0.273: probe2a's median log error of the median rose from 0.055 to 0.074. This is harmless at σ ≥ 0.142.

### F3: edge checks on D/K/T_exp (VERIFIED for T_exp; PARTIAL overall)
**T_exp = 2000 d** (`test_T_exp_outside_prior_is_flagged`, passes):
- The warning now reads "upper edge of the T_exp range (56% of weight in the outer 10%)… forecasts may be biased".
- The forecast still misses: the 90% interval is 227–337 against a truth of 393. The miss is now **disclosed** rather than silent.

**D 10× below the prior** (`test_D_outside_prior_is_flagged`, still a strict xfail, reworded as a "LIMITATION"):
- The χ² claim is confirmed: best χ² is 0.25.
- The D posterior is not at the edge (90% interval 2.2e-10–2.4e-9).
- The forecast is covered: 90% interval 6.76–9.69 against a truth of 7.1.
- C_exp is biased low: 90% interval 407–954 against a truth of 2000.
- The only warning is the generic "~19 effective physics scenarios".

Calling it a limitation rather than a bug is **fair**: the data really are explained by an in-prior history, and the forecast, which is the decision quantity, is correct. However, the UI still presents C_exp/D marginals as if they were estimates.

**Recommendation:** always attach the text "exposure-history parameters are conditional on the modelled ranges and are not identifiable from these data; use forecasts, not history estimates, for decisions" to `parameter_marginals` output. Even better, warn when the posterior C_exp interval moves more than 2× after the D range is widened one decade. This is cheap to compute, because predictions are linear in C.

### F4: greedy stops when no test helps (PARTIAL)
- `Plan.unspent` and `Plan.stop_reason` exist and are consistent (`test_f4_unspent_and_stop_reason_reported`): with budget 22 the plan has 7 steps and 15 units unspent.
- **But the stop came from feasibility, not from the gain rule.** `stop_reason` reads "no feasible test fits the remaining budget", which is misleading when 15 units remain. It should say "no feasible (non-overlapping) test remains".
- **New strict xfail `test_greedy_never_buys_zero_information_test`:** greedy still buys `StagnationTest(50, 1e-9)` as step 6. That test always returns a nondetect (EIG = 0 bits), yet it was credited with a reduction of **0.0078**, which is 8% of the prior objective (0.0969).
  - Its first-step score was 0, so the correction works for a single test but not for a set.
- **The owner's un-xfailed `test_greedy_never_buys_zero_value_tests` passes for the wrong reason.** The zero-information test is still bought; it simply gets a reduction above the tolerance.

**Fix:** score only what the measurement adds given the same flushes. That means comparing `E[obj | y_A]` with `E[obj | y_{A∖{a}}, flushes(A)]`, not with `nodata(A)`. Concretely, in `greedy`, define a candidate's gain as `E[obj | y_chosen, flush(chosen+c)] − E[obj | y_chosen+c, flush(chosen+c)]`. Both terms use the same forward chain, so a test whose observation carries no information gets exactly 0. Also gate on `eig_bits(c) > 1e-3`.

### F4b: information-only scoring (PARTIAL)
- **Single test:** exact. A zero-information flush at (57, 1e-9 d) is now credited with 0, down from 4.7% of the prior objective (`test_zero_information_flush_gets_no_credit` passes).
- **The first pick changes, and the new picks are sensible** (`test_info_vs_raw_scoring_realized`). Realised MSE of log QoI over 150 off-particle truths, with log QoI clipped at 0.05:

  | prior floor | plan | tests chosen | realised MSE (clipped) |
  |---|---|---|---|
  | 10 | information-only | (42,1), (14,7), (28,3) | 0.0150 |
  | 10 | raw | (42,1), (35,7), (28,7) | 0.0151 |
  | 10 | no plan | — | 0.0801 |
  | 0.01 | information-only | (7,7), (42,1), (21,7) | 0.0270 |
  | 0.01 | raw | (7,7), (14,7), (21,3) | 0.0300 |
  | 0.01 | no plan | — | 0.0843 |

  On the conditioned fixture, the information-only greedy(3) chooses (10,7), (21,7), (7,1), which are earlier and longer stagnations; the raw objective chose (42,1), (35,7), (28,7). The new picks are equal or better on realised error.
- **New strict xfail `test_reported_expected_objective_is_valid`:** `PlanStep.expected_objective` now holds J(A), which can be **negative**.
  - On the fixture the steps are 0.0229, −0.0014 and −0.0216, against a prior objective of 0.0969. The cumulative "reduction" of 0.1185 is **122% of the prior uncertainty**.
  - On a prior-ensemble designer, J was −0.11 to −0.34 against a prior objective of 7.79.
  - Any UI that shows "expected remaining uncertainty" or "% reduction" from these fields will display nonsense.

  **Fix:** report a ratio-form score, `J(A) = nodata({}) · E[obj | y_A] / nodata(A)`, which is ≥ 0 and keeps the information-only meaning. Alternatively, report `expected_posterior_objective` and `nodata_objective` separately and compute "% reduction" as `1 − E[obj|y_A] / nodata(A)`.

### F5: ESS over physics draws (VERIFIED)
- `test_ess_is_resolution_invariant` passes: ESS is 17.5 at `n_conc=60` and 21.4 at 240. Before the fix, ESS was 32.1 versus 132.0. The forecast is the same at both resolutions (133–221 versus 132–216).
- `ess_grid` is retained.
- **Residual risk:** the "~N effective physics scenarios" warning still flips at the threshold of 20 between these two grids (it fires at 60 and not at 240). That is now a genuine ensemble-size effect, not a grid artefact.

### F6: σ floor of 0.142 (PARTIAL)
**Coverage is restored only by the floor** (`test_f6_coverage_fix_comes_from_sigma_floor_only`). Truth noise σ = 0.05, `n_phys=60`, `n_conc=60`, 200 trials:

| | 90% coverage | median log width | σ used | warned |
|---|---|---|---|---|
| floor ON | 0.955 | 0.430 | 0.142 | 200/200 |
| floor OFF | **0.570** | 0.156 | 0.05 | — |

- The ensemble itself got slightly worse with the floor off: 0.570 against 0.645 before the fix, because the default grid is coarser.
- With `n_phys=300`, `n_conc=90` and the floor off, coverage was 0.825 (exploratory run, same seeds). So ensemble size, not the likelihood, is what limits precise-data inference.

**Is the floor defensible?** Yes, for real data. The Fig1 residual SD (0.142) is measured-versus-model scatter that includes model-structure error, which lab precision cannot remove. In this synthetic probe the truth is the model itself, so the floor produces intervals 2.8× wider than the truth noise warrants. That is conservative, not wrong.
- **Disclosure:** `FitDiagnostics.sigma_used` is set, and a warning ("Log-error SD raised from 0.05 to the model-error floor 0.142…") is emitted on every fit. There is no `app.py` in the repository yet, so UI disclosure cannot be verified. The app must show `sigma_used`.

**New strict xfail `test_designer_uses_same_sigma_as_update`:** `Designer` does **not** apply the floor.
- With a user σ of 0.05, the designer's expected posterior Var(log QoI) is 0.0126.
- The realised MSE is 0.0234 (ratio **1.85**), because `update()` silently uses 0.142.
- The designer therefore overstates the value of every test whenever the user enters σ < 0.142.

**Fix:** in `Designer.__init__`, set `sigma = max(sigma, SIGMA_FLOOR)` (with the same opt-out argument), and store `self.sigma_used`.

### Inverse crime: the ratio of about 1.47
- **Measured** (`test_inverse_crime_split_by_detectability`, 300 truths from the default 0.01-floor prior): designer raw expectation 0.888, realised 1.185, ratio **1.33**. The 150-truth version in `test_inverse_crime_expected_vs_realized` gives 1.47.
- **Split by detectability:**

  | futures | designer expectation | realised | ratio |
  |---|---|---|---|
  | with at least one detect (designer 68%, truths 62%) | 0.0594 | 0.0655 | **1.10** |
  | all-nondetect | 2.649 | 2.986 | — |

- The headline 1.3–1.5 is driven by all-nondetect futures, which exist only because of the new 0.01 floor. On detectable cases the designer is essentially calibrated.
- For comparison, the information-only J for the same plan is 0.569. It is a relative score and must not be compared with a realised variance.

**New strict xfail `test_qoi_var_objective_not_dominated_by_subdetection_futures` (major):**
- 95% of the default `qoi_var` objective comes from all-nondetect futures.
- 27% of prior futures have a true QoI below 0.05 µg/L (100× below the MCL).
- Prior Var(log QoI) is 22.75, falling to 12.65 when restricted to QoI ≥ 0.05.
- The designer therefore spends most of its effort resolving whether a clean pipe holds 1e-4 or 1e-6 µg/L.
- **Consequence:** with the 0.01 floor, no plan reduced the realised **unclipped** log-QoI MSE (information 1.19, raw 1.16, none 1.18). Every plan's benefit shows up only on the decision-relevant clipped scale (0.027 versus 0.084).
- The benchmark (`src/validation/benchmark.py`) should be checked for the same effect if it scores unclipped log error.

**Fix:** in `Designer.__init__`, after computing the QoI particles, use `q = log(max(QoI, q_floor))` with `q_floor = min(dl, threshold or dl) / 10`. Use the same clipping in benchmark error metrics. Alternatively, default to the `exceed` objective whenever a threshold is supplied.

## New strict xfails added (real defects, all in `tests/test_adversarial_engine.py`)
1. **`test_designer_uses_same_sigma_as_update`:** the Designer ignores the σ floor, so its expectations are 1.85× optimistic at σ = 0.05.
2. **`test_qoi_var_objective_not_dominated_by_subdetection_futures`:** 95% of the objective comes from sub-detection futures.
3. **`test_reported_expected_objective_is_valid`:** J(A) goes negative, i.e. 122% "reduction".
4. **`test_greedy_never_buys_zero_information_test`:** a test with EIG = 0 is bought, credited with 8% of the prior objective.
5. **`test_D_outside_prior_is_flagged`:** the owner's "LIMITATION" wording is kept; recommendation above.

**Not touched:** `src/`, the demo-scenario files, and the other untracked files from concurrent sessions.
