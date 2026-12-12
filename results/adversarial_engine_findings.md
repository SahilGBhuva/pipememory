# Adversarial review of the inference engine and designer

- **Code under test:** commit `ab873e7` (branch `validation-review`), meaning `src/inference/ensemble.py` and `src/optimization/design.py` **before the schedule-aware rewrite**. All numbers below come from that API version. Port the tests through the helpers in the test file: `truth_pred`, `noisy_obs`, `coverage_trials` and `qoi_interval`.
- **Test file:** `tests/test_adversarial_engine.py`. Run it with `pytest -q -s` to see the `MEASURE` lines. It ran in about 6 s: **36 passed, 7 xfailed**. Every xfail is `strict=True`, so fixing a defect turns its test red until the marker is removed.
- **Setup:**
  - Geometry: 3/4" HDPE A, measured (Haupert SI Table S1), inner radius 1.028 cm, wall 0.308 cm.
  - 20 wall cells, σ = 0.15.
  - Field mode with `StagnationTest` specs: observations at t_start 0/4/8/15/29 d, each with a 3-day stagnation.
  - Two forecast QoIs: a 72 h stagnation at day 60, and a 7-day stagnation starting on day 33 ("next test").
- **All truths are simulated.** No result here is a measurement.

## Findings (defects)

### F1 (major): all-nondetect data give an answer driven by the prior, with no warning
**Test:** `test_all_nondetect_answer_is_prior_dominated_without_warning`

**Setup:** five nondetects at DL = 50 µg/L (10× the federal MCL). The output is P(the next 7-day stagnation exceeds 5 µg/L) as the prior's lower bound on C_exp changes:

| C_exp lower bound | P(exceed) | edge_mass | warnings |
|---|---|---|---|
| 0.01 | 0.0029 | 0.056 | 0 |
| 1 | 0.0060 | 0.075 | 0 |
| 10 (default) | 0.0089 | 0.110 | 0 |
| 100 | 0.047 | 0.380 | 1 |

- The exceedance probability changes **16×** depending only on the prior bound.
- With the default prior, the tool reports a probability below 1% of exceeding the MCL, from data whose detection limit is 10× the MCL, and gives no caveat. That comes close to the forbidden pattern of treating a nondetect as proof of absence (CLAUDE.md §13).

**What works:** censoring itself behaves correctly.
- `test_censoring_differs_from_dl_half_substitution`: censored median 0.459, q95 3.03, versus DL/2 substitution median 12.5, q95 14.6.
- `test_high_dl_nondetects_do_not_claim_absence`: P(exceed) is 0.0029 at DL 50 versus 0 at DL 0.5.

**Fix:** in `update()`, after the loop:
```python
n_det = sum(v is not None for _, v, _ in obs)
if obs and n_det == 0:
    warns.append("All observations are non-detects: the forecast is driven by the prior on exposure "
                 "concentration, not by data. A non-detect is not proof of absence.")
```
- Also report the prior sensitivity: refit with the C_exp lower bound moved one decade each way. This costs only a reweighting, because the predictions are linear in C.
- Show the resulting range of P(exceed) alongside the point estimate.

### F2 (major): the default prior cannot explain a clean pipe, so the most common real outcome is reported as MODEL MISMATCH
**Test:** `test_default_prior_handles_clean_pipe_nondetects`

- **Measured:** with the default `Prior()` (C_exp ≥ 10) and five nondetects at DL = 0.5 µg/L: `mismatch=True`, best χ² 40.9 > 20.5, edge_mass 1.000, ESS 1.00.
- **Cause:** every modelled history still predicts concentrations above 0.5 µg/L on early tests.

**Fix:**
- Add a low/no-contamination component. Either:
  - make the C_exp lower bound data-driven, e.g. `min(prior.C_exp[0], 0.01 * min(DL))`; or
  - add an explicit "below modelled range" mixture component, with predictions of 0, which is handled exactly by `log_ndtr` → log 1.
- In `update()`, separate "all weight at the lower C edge with censored data" from a genuine mismatch. Warn with "concentrations below the modelled range" instead.

### F3 (major): edge detection only checks C_exp, so histories outside the D or T_exp prior fit silently
**Tests:** `test_D_outside_prior_is_flagged`, `test_T_exp_outside_prior_is_flagged`

**Case 1: D = 2e-11 cm²/s, 10× below the prior's 2e-10 lower bound.**
- The fit raises no flag: `mismatch=False`, best χ² 1.12, `warnings=[]`.
- The C_exp 90% interval is 241–694, which excludes the truth of 2000. A user reading `parameter_marginals` would under-estimate the exposure by about 3–8×.
- The day-60 QoI is still covered: 90% interval 1.42–4.51, truth 3.35.

**Case 2: T_exp = 2000 d, against a prior maximum of 60 d.**
- The T_exp 90% interval is 34.6–59.1 d, with 81% of the weight above 45 d.
- The only warning is the generic ESS "coarse" message.
- **The 90% forecast interval for the day-60 QoI, 37.1–53.3, excludes the truth of 58.5.** This is a silent forecast miss.

**Fix:** apply the edge test to every sampled dimension, using the per-physics-draw marginal `wp = w.sum(axis=1)`:
```python
for k, (name, (lo, hi), log) in enumerate([("D", prior.D_cm2_s, True), ("K", prior.K, False),
                                            ("T_exp", prior.T_exp_days, True)]):
    x = np.log(ens.phys[:, k]) if log else ens.phys[:, k]
    a, b = (np.log(lo), np.log(hi)) if log else (lo, hi)
    u = (x - a) / (b - a)
    for side, m in (("lower", u < 0.1), ("upper", u > 0.9)):
        if wp[m].sum() > 0.4:          # prior mass there is 0.1
            warns.append(f"Posterior piles up at the {side} edge of the {name} range; the true history "
                         f"may lie outside the modelled range.")
```
Return a per-parameter `edge_mass` dict in `FitDiagnostics`.

### F4 (minor): greedy spends budget on tests with zero expected value
**Test:** `test_greedy_never_buys_zero_value_tests`

- **Measured:** with budget 22, the plan has 7 steps. One of them is the uninformative candidate `StagnationTest(50, 1e-4)`, with reduction 0.0 and EIG of about 0 bits; its first-step score was 0.
- **Cause:** `Designer.greedy` takes the best candidate even when its gain is ≤ 0.
- **Effect:** with a generous budget the plan recommends lab spending that changes nothing.

**Fix:** in `greedy`, after picking `best`:
```python
if best is None or best[0] * costs[best[1]] <= 1e-3 * max(plan.prior_objective, 1e-12):
    break   # remaining budget is reported as unspent: no feasible test is expected to help
```
Expose `plan.unspent = budget - spent`, so the UI can say "additional samples are not expected to reduce uncertainty".

### F5 (minor): ESS and the "only ~N effective scenarios" warning depend on the concentration-grid resolution
**Test:** `test_ess_is_resolution_invariant`

- **Measured:** same data, `n_phys=60`.

  | n_conc | ESS | QoI 90% interval |
  |---|---|---|
  | 60 | 27.1 | 8.27–24.03 |
  | 240 | 115.1 | 8.69–24.21 |

- ESS grows about 4× while the forecast is essentially unchanged.
- **Cause:** neighbouring concentration levels within one physics draw are near-duplicates, so ESS counts grid density rather than independent histories.
- **Effect:** the `ess < 20` warning fires or not depending on `n_conc`.

**Fix:** report and threshold on `ess_phys = 1 / sum(w.sum(axis=1)**2)`, i.e. the ESS over physics draws. Optionally also report ESS over distinct QoI predictions. Keep the full-grid ESS only as a debug value.

### F6 (minor): precise data with a small ensemble produce over-confident forecasts
**Test:** `test_precise_data_small_ensemble_undercoverage`

- **Measured:** σ = 0.05, `n_phys=60`, `n_conc=60`, 200 trials. 90%-interval coverage of the true day-60 QoI was **0.655**, with median ESS 3.04.
- The only signal is the generic "coarse" warning.
- **Fix:**
  - Floor σ at the Fig1 residual SD (0.142) unless the user overrides it explicitly.
  - When `ess_phys` < 30, refine automatically: draw extra LHS physics samples inside the 5–95% posterior box of (log D, K, log T_exp) and re-run `update`.

**Related observation (no separate test):** on noise-free model data with σ = 0.01, `update` reports `mismatch=True` (best χ² 34.7). The mismatch flag can therefore fire from ensemble discretisation rather than real model error. Including a discretisation term in the χ² threshold, or applying the same σ floor, would avoid this.

## Suspicions tested and not confirmed (passing tests)

- **Concentration-grid discretisation at σ = 0.15** (the suspected bug) was not confirmed.
  - **Physics fixed to the truth, only C unknown** (`test_conc_grid_isolated_discretisation`, 400 trials):

    | n_conc | ESS | coverage |
    |---|---|---|
    | 60 | 1.53 | 0.993 |
    | 240 | 6.17 | 0.900 |

    The posterior does collapse onto 1–2 levels, but the interval is conservative rather than over-confident. The median log error is the same at both resolutions (0.046 and 0.047).
  - **Realistic case** (`test_conc_grid_with_physics_spread_sigma015`, 100 trials): coverage 0.87 at `n_conc=60` versus 0.89 at 240, with median log widths 0.631 versus 0.656. The spread of the physics draws fills the gaps in the grid.
  - The resolution effect only matters for ESS (F5), and for precise data (F6).
- **Hidden-truth coverage** (`test_hidden_truth_qoi_coverage`): 20/20 = 1.00 at nominal 90%, with `n_phys=80` and median ESS 31.7. The intervals are conservative.
- **Inverse crime in the designer** (`test_inverse_crime_expected_vs_realized`):
  - The expected E[Var log QoI] was 0.0705.
  - The realised MSE of log QoI was 0.0623 (ratio 0.88), over 150 off-particle truths drawn from the continuous prior.
  - So the design objective is not optimistic in this configuration.
- **Optimizer:**
  - Budget, costs, no tests before `now` and no overlapping stagnations all hold (budgets 0/1/3/5). Budget 0 gives an empty plan.
  - The optimizer is not the max-concentration strawman: greedy(3) chose (42,7), (35,7) and (28,1); max-concentration chose (7,7), (14,7) and (21,7).
- **Mismatch detection works:**
  - A single 1000× outlier: χ² 1672.2.
  - A zig-zag series: χ² 2197.2.
  - C = 1e7: flagged, edge_mass 1.000.
  - Clean data are not flagged: χ² 0.15.
- **Numerics:**
  - Weights stay finite and normalised for values of 1e-30, 1e30 and 1e300 with σ = 0.01, and when every prediction is below `PRED_FLOOR`.
  - Invalid DL, values or σ raise `ValueError`.
  - A value exactly at DL counts as a detect.
  - Weights track χ²: ESS 37.3 against 11 scenarios within Δχ² < 1, out of 4800 scenarios.

## Out of scope / not ported
API-level argument checks are not recorded as findings, because the rewrite changes the observation tuple. For example, a negative spec index wraps silently in `ab873e7`. Re-check index validation against the new `update(ens, [(StagnationTest|SOAK, value|None, DL)], ...)` signature.
