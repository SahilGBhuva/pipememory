# Independent verification of the engine fixes F2–F7 (main `fadb669`, merged as `b93e4e6`)

> **Historical report.** This checks engine fixes at commit `fadb669` (test count then 155). It is not part of the current seven-case matrix. Final coverage figures are in `results/summary.md` and `results/summary_matrix.json`.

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

---

# Re-verification of main `812160e` (merged as `f606efe`) and attack on the structural ensemble

## Method and results
- **Starting point:** after the merge the suite stood at 4 failed, 166 passed, 2 xfailed. Three of the failures were strict xfails that now XPASS. The fourth was `test_info_vs_raw_scoring_realized`, which fails for a real reason (fix 3 below).
- **Changes to the tests:**
  - I removed xfail markers only where the defect is genuinely fixed.
  - I rewrote two probes whose original assertion had become trivially true. The sub-detection share is now measured on the designer's own per-future objective. Inverse crime is now measured on the same clipped scale as the designer.
  - Probes for the structural ensemble and for Huang 2018 are in section 9 of `tests/test_adversarial_engine.py`.
- **Result:**
  - Full suite: **175 passed, 6 xfailed (strict)**.
  - Adversarial file: 37 passed, 6 xfailed.
- **Data provenance:** every number below comes from `MEASURE verify-…` lines, except where labelled as an exploratory run. Everything is simulated, apart from Huang 2018, which is real cross-lab data.

## Verdicts on the owner's claimed fixes

| # | Claim | Verdict | Evidence |
|---|---|---|---|
| 1 | Log QoI floored at min(DL, threshold)/10 | **VERIFIED** | See fix 1. |
| 2 | Designer applies max(σ, 0.142) | **VERIFIED** | See fix 2. |
| 3 | `expected_objective` clipped ≥ 0 | **NOT VERIFIED: hides the sign bug and causes a regression** | See fix 3. |
| 4 | Tests with EIG < 1e-3 bits are never bought; `stop_reason` text clarified | **VERIFIED** for the cutoff; **PARTIAL** for the "stops after 2 steps" claim | See fix 4. |

**Fix 1: log QoI floored at min(DL, threshold)/10.**
- The floor is 0.05 µg/L.
- The share of E[Var log QoI] coming from all-nondetect futures fell from 0.95 to **0.15**, while P(all-nondetect future) stays at 0.32.
- Inverse crime on the clipped scale: designer 0.0435 vs realised 0.0473 (ratio **1.09**). On detectable futures the ratio is 1.14.
- The owner's figure of 1.02 at 150 truths is consistent with this.

**Fix 2: the Designer floors σ.**
- `Designer(σ=0.05).sigma` is now 0.142.
- Expected 0.0357 vs realised 0.0234 (ratio **0.66**; previously 1.85). The designer is now conservative when the truth noise is below the floor.
- Residual: `update()` lets the user switch the floor off (`sigma_floor=0`), but `Designer` has no such option. The two stay consistent only if the user does not opt out.

**Fix 3: `expected_objective` clipped at 0 (this hides the sign bug and introduces a regression).**
- On the conditioned fixture the reported values are J = 0.0229 then 0.0. That is a **100% "uncertainty reduction"**.
- The plan's real posterior variance is still 0.0199. The ratio form `nodata({})·E[obj|y_A]/nodata(A)` gives 0.0163.
- The additive correction still overshoots; the clip only hides it.
- **The clip causes a new failure, premature stopping** (`test_greedy_does_not_stop_while_informative_tests_remain`):
  - With budget 21 (one unit per candidate), greedy buys (10,7) and (21,7), then stops with "no remaining feasible test is expected to reduce uncertainty", leaving 19 units unspent.
  - The best remaining test, (42,1), still has a **true information-only gain of 0.0183**, i.e. 18.9% of the prior objective, under the same flush chain.
- **Effect on realised error** (`test_info_vs_raw_scoring_realized`, now a strict xfail): with budget 3, information-only greedy buys only **one** test.

  | prior floor | information-only plan (1 test) | raw plan (3 tests) | no plan |
  |---|---|---|---|
  | 10 | (7,3): 0.0463 | 0.0151 | 0.0801 |
  | 0.01 | (7,7): 0.0244 | 0.0250 | 0.0843 |

  The regression is about **3×** with the floor-10 prior.
- **Fix:** replace the additive score with the per-candidate conditional gain under a common flush chain:
  `gain(c | chosen) = E[obj | y_chosen, flush(chosen+c)] − E[obj | y_chosen+c, flush(chosen+c)]`.
  This is exact, ≥ 0 in expectation, and reduces to today's single-test value. The test helper `_subset_objective` implements it with designer internals. Alternatively, report the ratio form, which stays positive and does not saturate at 0. Either way, remove the clip.

**Fix 4: the EIG cutoff and the stop text.**
- The zero-information test (50, 1e-9 d) is now never scored or bought.
- Is the 1e-3-bit cutoff robust?
  - Tests with EIG < 1e-3 had a true information gain of exactly 0: τ from 1e-6 to 3e-5 d at days 50–56 all gave EIG 0.
  - The shortest tests with real information are genuinely informative: τ = 1e-4 d gave EIG 0.08–0.20 bits and a gain of 0.004–0.007; τ ≥ 3e-4 d gave about 1.5–1.9 bits. These reflect real detections at high C, not junk.
  - In sets, the credited reduction exceeds the true information gain by at most 4%: step 2 was credited 0.0229 against a true 0.0220 (exploratory run).
  - So no cheap junk test slipped through in these probes.
- "Stops after 2 steps" is true, but the cause is the clip (fix 3), not running out of informative tests.

## Structural ensemble (`build_structural_ensemble`, `structure_posterior`, STRUCTURE warning)

| Question | Verdict | Evidence |
|---|---|---|
| Is the flowing-use propagator consistent with an independent simulation? | **VERIFIED** | See below. |
| Does the structure posterior identify the true structure? | **Only for flowing use; otherwise it follows the prior** | See below. |
| Can sampling noise alone trigger the STRUCTURE warning? | **No** | See below. |
| Does mixing make intervals honest under model mismatch? | **PARTIAL: only for mismatch near a member structure** | See below. |

**Propagator consistency.**
- Compared against an independent `PipeState` chain (where a flowing gap is `expose(0, gap)`, an independent `expm` path), all six structures agree to **1.4e-13** in log on the same grid.
- Against a finer 40-cell reference, the maximum log error is 0.02–0.06 at the ensemble's 20 cells (flow structure: 0.049). That is discretisation error, not a propagator error.
- The "within 3%" claim holds for the engine's default of 30 cells; at 20 cells the error reaches 5–6%.

**Identification.** 12 truths per structure, five 72 h tests, σ 0.15:
- **Flowing use:** mean P(true) = 0.635 (prior 0.167), top-1 in 10/12 runs, STRUCTURE warning in 7/12.
- **The five stagnant variants** (sealed outer wall, batch exposure, wall ×1.6, and combinations): mean P(true) only 0.194–0.207, and **0/12 STRUCTURE warnings** for each.
- Reading `structure_posterior` as identifying the outer-wall condition or exposure mode would be over-claiming.

**False-alarm control.** With six identical copies of the default structure, the STRUCTURE warning fired 0/40 times. The maximum structure posterior had median 0.198 and maximum 0.269, so Monte Carlo noise between per-structure draws does not trigger the warning.

**Honesty under mismatch.** Truths from outside the structure set, 30 each; 90% coverage, interval width and warnings:

| truth | default ensemble (360 draws) | structural ensemble (6×60) |
|---|---|---|
| flowing use + batch exposure | coverage **0.00**, width 0.301, flagged 19/30 | coverage **0.70**, width 0.854, flagged 23/30 |
| wall ×0.5 (thinner than any structure) | coverage 0.50, width 0.382, flagged 6/30 | coverage **0.57**, width 0.519, flagged **11/30** |

- The mixture helps only when the mismatch is close to a member structure.
- For a wall thinner than any structure (e.g. a user entering a nominal SIDR wall) the intervals are wider but not honest, and mostly unflagged. This is the new strict xfail `test_structural_mixture_honest_for_thin_wall`.
- Additional exploratory runs, 30 truths each:
  - Sealed wall ×2.5, batch exposure: default coverage 0.87, structural 0.90.
  - Flowing use + sealed wall ×1.6: default 0.00, structural 0.87.
  - In-set default truth: structural coverage 0.90 with a 20% wider interval (0.513 vs 0.426); default coverage was 0.93.
- **Fix:** add a thin-wall member (e.g. ×0.5–0.6) and a thick-wall member (×2.5) so the set brackets plausible field walls. Also report coverage as conditional on the set; mixing over a finite set cannot cover model forms outside it.

**Claims in `results/structural_uncertainty.md` (main working tree, c33ef94) do not match the code.**
- The document says the mixture is over 5 structures, and that the mismatch regime's flowing use is "no structure represents".
- But the script calls `build_structural_ensemble` with its default list, which includes "flowing use between tests" as the 6th structure.
- So the mismatch-regime gain (coverage 0.34 → 0.64) is partly an **in-set** result. The document should be corrected.
- Its own section E agrees with my thin/thick-wall finding: a 0.5 cm sealed-wall batch truth with a long history is not covered and not flagged by either ensemble (241 vs 154–241, structural).

## Huang 2018 (real data from a different lab; `data/external/huang2018_benzene.csv`)
**Calibrating on days 3 and 6 (0.05% condition):**
- Both ensembles produce **no warnings and cover 0/3 forecasts**, for both HDPE and PEX-B.
- The structural ensemble does not change the silent 2-sample failure. This is a strict xfail labelled LIMITATION, `test_huang2018_two_samples_not_silent`; the top structure posterior is only 0.17.

**With the 3rd sample (day 9):**
- Both ensembles flag MODEL MISMATCH:
  - HDPE: χ² 16.8 (default) and 16.9 (structural), against a threshold of 16.3.
  - PEX-B: χ² 18.8 in both.
- Coverage is unchanged: HDPE 0/2, PEX-B 1/2.
- So the structural ensemble neither improves nor worsens the Huang outcome.

**New risk: an omitted flush can be absorbed by the flowing structure.** (`test_huang2018_omitted_flushes_absorbed_by_flow_structure`, passes as a guard.)
- **What happens:** if the unsampled changeouts on days 9 and 12 are not passed as `executed=` (calibrating on days 3, 6, 9, 15), the "flowing use" structure explains the missing flushes with 0.99 posterior.
- **Effect on the mismatch flag:** the structural ensemble then clears MODEL MISMATCH (χ² 17.0, below the 18.5 threshold). On the same input the default ensemble flags it (χ² 25.6).
- **Mitigation:** the STRUCTURE warning still fires. With the executed changeouts entered, the structural ensemble flags the mismatch (χ² 19.0).
- **Fix:** the UI must require the full flush/changeout log, and the STRUCTURE warning for the flow structure should say "or flushes are missing from the schedule".

## Strict xfails now in the suite
1. **`test_D_outside_prior_is_flagged`:** the owner's LIMITATION wording is unchanged.
2. **`test_info_vs_raw_scoring_realized`:** 812160e regression; the clip stops greedy after one test, giving about 3× the realised error.
3. **`test_reported_expected_objective_is_valid`:** J is clipped to 0, i.e. a 100% reduction, while the real posterior variance is 0.0199.
4. **`test_greedy_does_not_stop_while_informative_tests_remain`:** greedy stops with a test still offering an 18.9% true gain.
5. **`test_structural_mixture_honest_for_thin_wall`:** coverage 0.57, flagged 11/30.
6. **`test_huang2018_two_samples_not_silent`:** LIMITATION; 0/3 covered and no warning.

**Removed** (genuinely fixed in 812160e):
- `test_designer_uses_same_sigma_as_update`
- `test_qoi_var_objective_not_dominated_by_subdetection_futures` (rewritten)
- `test_greedy_never_buys_zero_information_test`

---

# Re-verification of main `5df94c9` (conditional same-chain greedy) and `16b65be` (wall ×0.6 member)

## Method and results
- **Merges:** origin/main into `validation-review` (7c6c316, then e6ae655, which includes the owner's 8e15d59 test edits).
- **Merge conflict:** the only conflict was the flowing-structure index in `test_structure_posterior_identification`. I kept the name-based lookup (`FLOW_IDX`, found by `between == "flow"`), which does not depend on member order.
- **Result:** full suite **181 passed, 2 xfailed (strict)** on the final merged state (e6ae655 plus this doc).
- Numbers come from the `MEASURE` lines.

## Verdicts

| Item | Verdict | Evidence |
|---|---|---|
| Clip removed: `PlanStep.expected_objective` is the raw posterior objective | **VERIFIED** | See item 1. |
| Premature stop | **VERIFIED fixed** | See item 2. |
| Realised error, full plan vs raw plan (budget 3) | **VERIFIED** (matches or beats) | See item 3. |
| No junk test bought with a large budget; EIG < 1e-3 rule kept | **VERIFIED** | See item 4. |
| Inverse-crime calibration on the new objective | **VERIFIED** | See item 5. |
| Thin wall: ×0.6 member added | **PARTIAL** | See item 6. |

**1. The clip is gone.**
- `test_reported_expected_objective_is_valid` passes for the right reason: the steps report 0.0361, 0.0162 and 0.0099, which are genuine posterior Var(log QoI) values. The prior objective is 0.0969, so the cumulative reduction is 0.0870, i.e. 90%, not 100%.
- `expected_posterior_objective` for the same plan gives 0.0099, identical to the last step.

**2. Premature stop is fixed.**
- `test_greedy_does_not_stop_while_informative_tests_remain`: greedy now buys 6 tests: (10,7), (42,1), (35,7), (28,7), (21,7) and (7,1).
- Each credited gain equals my independently computed same-chain information gain exactly: 0.07397, 0.02902, 0.00778, 0.00233, 0.00110 and 0.00032.
- It stops only when **no feasible test remains** (0 feasible), leaving 15 of 21 units unspent. The stop text, "no remaining informative test can be scheduled (all overlap…)", is accurate.

**3. Realised error, budget 3** (`test_info_vs_raw_scoring_realized`, 150 off-particle truths each, clipped log-QoI MSE):

| prior floor | information-only plan | raw plan (3 tests) | no plan |
|---|---|---|---|
| 10 | (42,1), (35,7): **0.0147** | 0.0151 | 0.0801 |
| 0.01 | (7,7), (42,1): **0.0232** | 0.0250 | 0.0843 |

- At 812160e this test failed with 0.0463 vs 0.0151 in the floor-10 case. The marker removal is justified.
- **Observation (not a defect):** with budget 3 the plan still buys only **2** tests. The stop rule (gain ≤ 1e-3 × prior objective) is scaled to the prior objective, which is large on a prior-only designer (7.79 and 15.9 here).
  - The forgone best third test would have removed 32% (floor 10) or 15% (floor 0.01) of the **current** expected posterior variance (0.0168 and 0.0404).
  - Adding it did not improve realised error on the same 150 truths (exploratory run): 0.0147 → 0.0168 and 0.0232 → 0.0250, within Monte Carlo noise.
  - So the early stop cost nothing measurable here. The "plans spend the full budget" claim is nonetheless not true in general.
  - **Suggestion:** scale `min_gain_frac` to the current posterior objective, or report `unspent` prominently in the UI.

**4. EIG cutoff and junk tests** (`test_eig_cutoff_holds_for_near_threshold_tests`, new; `test_greedy_never_buys_zero_information_test`). Four near-detection-limit candidates were added to 21 real ones, with a large budget:

| candidate | EIG (bits) | outcome |
|---|---|---|
| (50, 7e-5 d) | 4e-5 | excluded, not scored |
| (51, 8e-5 d) | 1.1e-4 | excluded, not scored |
| (55, 1e-9 d) | 0 | excluded, not scored |
| (53, 1e-4 d) | 0.148 | scored 0.0054, **not bought** |

- The plan has 6 steps; the smallest bought gain was 0.00032.
- The zero-information test (50, 1e-9 d) is neither scored nor bought.
- The EIG < 1e-3 rule is respected under conditional-gain greedy.

**5. Inverse-crime calibration on the new objective.**
- Designer expectation 0.0435 vs realised 0.0446 over 150 off-particle truths, clipped scale: **ratio 1.02** (`test_inverse_crime_expected_vs_realized`).
- Split by detectability, 300 truths: 0.0435 vs 0.0473 (**1.09**); 1.14 on futures with a detect.
- The σ-floor designer is conservative: 0.66 at a user σ of 0.05.

**6. Thin wall: the ×0.6 member helps but does not fix it.**
- `test_structural_mixture_honest_for_thin_wall` (strict xfail kept, reason updated). The truth has a wall ×0.5, which is still outside the set (30 truths).

  | | before (6 structures) | after (7 structures) |
  |---|---|---|
  | coverage | 0.57 | **0.77** |
  | interval width | 0.519 | 0.743 |
  | flagged | 11/30 | 11/30 |

  The default ensemble is unchanged at coverage 0.50, width 0.382, 6/30 flagged.
- The +0.20 coverage gain is meaningful, but coverage is still below 0.8 against a nominal 0.9 and mostly unflagged. A ×0.5 or ×0.4 member, or a continuous wall-factor prior, would close the gap.
- **Structure identification with 7 structures:**
  - Flowing use: P(true) 0.774, top-1 in 12/12 runs, STRUCTURE warning in 9/12.
  - The six stagnant variants: P(true) 0.160–0.205 against a prior of 0.143, 0–1/12 warnings.
  - The ×0.6 member itself: P(true) 0.173, top-1 in 5/12.
- **Flowing use + batch truth** (out of set): coverage improves from 0.70 to **0.80** (width 0.879, 24/30 flagged).

## Strict xfails now in the suite (2)
1. `test_D_outside_prior_is_flagged`: LIMITATION, unchanged.
2. `test_structural_mixture_honest_for_thin_wall`: coverage 0.77 at ×0.5, 11/30 flagged.

**Removed in this round, each verified fixed:**
- `test_info_vs_raw_scoring_realized`
- `test_reported_expected_objective_is_valid`
- `test_greedy_does_not_stop_while_informative_tests_remain`

The Huang 2-sample probe was converted on main (19f50be) to check the new provisional-forecast warning, and it passes.
