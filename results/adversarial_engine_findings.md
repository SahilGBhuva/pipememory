# Adversarial review of the inference engine and designer

**Test file:** `tests/test_adversarial_engine.py`. Run it with `pytest -q -s` to see the `MEASURE` lines.

**Current status, against the schedule-aware rewrite merged from main `7eff051`:**
- The adversarial suite gives 19 passed and 7 xfailed (strict).
- The full repository suite gives 139 passed and 7 xfailed in about 7 s.
- Every xfail is `strict=True`. Once the owners fix a defect, its test turns red and should be converted into a normal test.

**Two engine versions were measured:**

| Version | Forward model | API |
|---|---|---|
| **pre-rewrite (`ab873e7`)** | Field tests treated as independent perturbations of a flowing baseline | `update(ens, [(spec_index, v, DL)], σ)` |
| **post-rewrite (`7eff051`)** | Exact chained schedule: stagnant between flushes, and every flush changes later tests | `update(ens, [(StagnationTest, v, DL)], σ)`, `Designer(ens, query, …).greedy(cands, budget, now)` |

The pre-rewrite numbers come from the same probes and the same geometry, run before the merge (commit `2298055`). The physical QoI changed between versions, so absolute concentrations are not comparable across versions. Coverage, ESS and flag behaviour are comparable.

**Setup:**
- Geometry: 3/4" HDPE A, measured (Haupert SI Table S1), inner radius 1.028 cm, wall 0.308 cm.
- 20 wall cells, σ = 0.15.
- Observations: tests at t_start 0, 4, 8, 15 and 29 d, each with a 3-day stagnation.
- QoI: a 3-day stagnation test at day 60. "Next test" means a 7-day stagnation starting on day 33.
- Hidden truths come from an independent `PipeState` chain, not from the ensemble's propagator.
- **Everything is simulated. No number here is a measurement.**

Tests already covered by `tests/test_inference_design.py` are not duplicated: argument validation, overlap rejection, basic budget checks and censoring basics.

## Status summary

| # | Finding | Severity | Pre-rewrite | Post-rewrite |
|---|---|---|---|---|
| F1 | All-nondetect data give a prior-dominated P(exceed) | major → minor | no warning; 16× prior sensitivity | **warning added (partly fixed)**; still 8.5× |
| F2 | The default prior turns clean-pipe nondetects into MODEL MISMATCH | major | present | **still present** |
| F3 | Edge warnings only check C_exp; histories outside the D or T_exp prior pass silently | major | present, forecast missed | **still present, forecast missed** |
| F4 | Greedy buys tests with zero or negative value | minor | present | **still present** (now buys a negative-value test) |
| F5 | ESS depends on the concentration-grid resolution | minor | present | **still present** |
| F6 | Precise data with a small ensemble under-cover | minor | 0.655 coverage | **still present**, 0.645 |
| F7 | The design objective credits a flush that carries no information | minor | n/a (no chaining) | **new in the rewrite** |
| — | σ = 0.01 on noise-free data triggers MODEL MISMATCH | obs. | mismatch=True (χ² 34.7) | **fixed** (χ² 15.3, no mismatch) |

## Findings

### F1: all-nondetect data give a prior-dominated answer (major pre-rewrite, minor now)
**Test:** `test_all_nondetect_prior_sensitivity_measured` (measurement)

**Setup:** five nondetects at DL = 50 µg/L (10× the federal MCL). The output is P(the next 7-day stagnation exceeds 5 µg/L) as the prior's lower bound on C_exp changes:

| C_exp lower bound | pre-rewrite P | post-rewrite P | post edge_mass |
|---|---|---|---|
| 0.01 | 0.0029 | 0.041 | 0.056 |
| 1 | 0.0060 | 0.079 | 0.075 |
| 10 (default) | 0.0089 | 0.138 | 0.110 |
| 100 | 0.047 | 0.350 | 0.380 |
| **max/min** | **16.0×** | **8.5×** | |

- **Pre-rewrite:** the run emitted no warning in the first three rows, so the tool reported a probability below 1% of exceeding the MCL from data whose DL is 10× the MCL.
- **Post-rewrite:** `update()` now always warns that "All results are non-detects… NOT proof of absence". The test asserts that this warning is present. The number is still mostly determined by the prior.
- **Correct behaviour, post-rewrite** (passing tests):
  - `test_high_dl_nondetects_do_not_claim_absence`: P(exceed) is 0.041 at DL 50 versus 0 at DL 0.5.
  - `test_censoring_differs_from_dl_half_substitution`: censored median 1.64 and q95 8.16, versus DL/2 substitution median 15 and q95 15.6.
- **Remaining fix:** report P(exceed) with the C_exp floor moved one decade each way. Predictions are linear in C, so this only means reweighting over `ens.conc` with a shifted prior. Show it as a range, e.g. "4%–35% depending on the assumed minimum exposure".

### F2 (major): the default prior cannot explain a clean pipe
**Test:** `test_default_prior_handles_clean_pipe_nondetects` (xfail)

- **Measured** with the default `Prior()` (C_exp ≥ 10) and five nondetects at DL = 0.5 µg/L. Results are identical pre and post rewrite:
  - `mismatch=True`
  - best χ² 40.9 > threshold 20.5
  - edge_mass 1.000
  - ESS 1.00
- **Effect:** the most common real field outcome is labelled "MODEL MISMATCH: predictions are not reliable".

**Fix:**
- In `build_ensemble`/`update`, extend the concentration grid below the smallest DL, e.g. `lo = min(prior.C_exp[0], 1e-2 * min_dl)`. Alternatively, add a "below modelled range" component whose predictions are 0; `log_ndtr` then gives log 1 for nondetects.
- In `update`, when every observation is censored and the weight piles at the lower C edge, emit "consistent with concentrations below the modelled range" instead of MISMATCH.

### F3 (major): edge detection only checks C_exp
**Tests:** `test_D_outside_prior_is_flagged`, `test_T_exp_outside_prior_is_flagged` (xfail)

**Case 1: D = 2e-11 cm²/s, 10× below the prior's lower bound of 2e-10.**

| | pre-rewrite | post-rewrite |
|---|---|---|
| mismatch | False | False |
| best χ² | 1.12 | 0.09 |
| warnings | none | none |
| C_exp 90% interval (truth 2000) | 241–694 | 411–907 |
| QoI 90% interval | 1.42–4.51 (truth 3.35) | 6.92–9.79 (truth 7.1) |

The C_exp interval excludes the true 2000 in both versions, so the reported exposure is biased low by about 2–8×. The QoI forecast is still covered.

**Case 2: T_exp = 2000 d, against a prior maximum of 60 d.**

| | pre-rewrite | post-rewrite |
|---|---|---|
| T_exp 90% interval | 34.6–59.1 | 17.5–58.0 |
| mass at T > 45 d | 0.811 | 0.369 |
| QoI 90% interval | **37.1–53.3** (truth 58.5) | **211–347** (truth 393) |
| mismatch | False | False (χ² 1.38) |
| warnings | ESS "coarse" only | ESS "coarse" only |

**The forecast interval misses the truth in both versions, and there is no range warning.**

**Fix:** in `update()`, run the edge test on every sampled dimension using `wp = w.sum(axis=1)`:
```python
for k, (name, (lo, hi), log) in enumerate([("D", ens.prior.D_cm2_s, True), ("K", ens.prior.K, False),
                                            ("T_exp", ens.prior.T_exp_days, True)]):
    x = np.log(ens.phys[:, k]) if log else ens.phys[:, k]
    a, b = (np.log(lo), np.log(hi)) if log else (lo, hi)
    u = (x - a) / max(b - a, 1e-300)
    for side, m in (("lower", u < 0.1), ("upper", u > 0.9)):
        if wp[m].sum() > 0.3:   # prior mass in each 10% band is 0.1
            warns.append(f"Posterior piles up at the {side} edge of the {name} range; the true history may "
                         f"lie outside the modelled range.")
```
- Return a per-parameter `edge_mass` dict.
- Caveat for D: in Case 1 the weight does not pile at the D edge (D 90% interval 2.3e-10–2.3e-9). Out-of-range D is partly hidden by a compensating bias in C_exp, so the edge test alone is not enough.
- Also recommend a widened-prior refit check: rebuild with every range doubled in log space and compare the QoI intervals. If they shift by more than half the interval width, warn that the forecast depends on the prior range.

### F4 (minor): greedy spends budget on tests with zero or negative value
**Test:** `test_greedy_never_buys_zero_value_tests` (xfail)

- **Post-rewrite:** with budget 22, the plan has 7 steps. One of them is `StagnationTest(50, 1e-9)`, whose maximum prediction is about 2.5e-4, far below DL; its EIG is 0 bits. Its expected reduction is **−0.00042**: it makes the objective worse, and greedy still buys it.
- **Pre-rewrite:** the same probe bought a test with reduction 0.0.

**Fix:** in `Designer.greedy`, right after the candidate loop:
```python
if best is None or best[0] <= 1e-3 * max(plan.prior_objective, 1e-12) / min(costs):
    break
```
Expose `plan.unspent = budget - spent` and the message "additional samples are not expected to reduce uncertainty".

### F5 (minor): ESS depends on grid resolution
**Test:** `test_ess_is_resolution_invariant` (xfail)

**Post-rewrite,** with `n_phys=60` and the same data:

| n_conc | ESS | ESS_phys | QoI 90% interval |
|---|---|---|---|
| 60 | 32.1 | 21.5 | 133.3–213.0 |
| 240 | 132.0 | 21.4 | 130.4–214.8 |

- The forecast is the same at both resolutions. The physics-draw ESS, `1/Σ(w.sum(axis=1))²`, is resolution-invariant, but the reported ESS is not.
- Pre-rewrite: ESS 27.1 versus 115.1.

**Fix:** report `ess_phys`, and use it for the `< 20` "coarse" warning.

### F6 (minor): precise data with a small ensemble produce over-confident intervals
**Test:** `test_precise_data_small_ensemble_undercoverage` (xfail)

- **Setup:** σ = 0.05, `n_phys=60`, `n_conc=60`, 200 trials.
- **Coverage of the 90% interval:**
  - post-rewrite: 0.645 (median ESS 3.26)
  - pre-rewrite: 0.655 (median ESS 3.04)

**Fix:**
- Floor σ at the Fig1 residual SD (0.142) unless the user overrides it explicitly.
- When `ess_phys < 30`, refine automatically: add LHS draws inside the posterior 5–95% box of (log D, K, log T_exp), then recompute.

### F7 (minor, new in the rewrite): the design objective credits a flush that carries no information
**Test:** `test_zero_information_flush_gets_no_credit` (xfail)

- **Probe:** a test `StagnationTest(57, 1e-9)`, whose result is always a nondetect (EIG = 0 bits).
- **Measured:** it is credited with an expected reduction of **0.00411, or 4.7% of the prior objective** (0.0880). The best real candidate's reduction is 0.0655, so this phantom value is about 6% of a genuine one.
- **Cause:** `Designer._forward` puts the planned tests into the chain before the query. A planned flush therefore changes the physical QoI, and the change in Var(log QoI) is counted as learning.
- **Effect:** with real tests, part of each test's score comes from altering the forecast target rather than from information.

**Fix:** score information against a fixed target, i.e. compute q for the query with `past + [query]` only, or with the operational schedule that will actually precede the query, never with the candidate set. Concretely: in `_forward`, return `q` from `self.ens.unit_predict(self.past + [self.query], draws=self.ud)` and keep the planned tests out of the QoI chain. If the plan really will be executed before the QoI, then compare plans against a baseline with the same flushes but no analysis. The credited reduction is then `obj(flushes, no data) - obj(flushes, data)`.

## Suspicions tested and not confirmed (passing tests, post-rewrite numbers)

- **Concentration-grid coarseness at σ = 0.15** (the suspected bug) was **not confirmed**.
  - **Physics pinned to the truth, only C unknown** (`test_conc_grid_isolated_discretisation`, 400 trials):

    | n_conc | grid spacing | per-draw ESS | coverage |
    |---|---|---|---|
    | 60 | 0.156 | 1.55 | 0.983 |
    | 240 | 0.039 | 6.17 | 0.912 |

    The posterior collapses onto 1–2 levels, but the interval is conservative rather than over-confident. Pre-rewrite: 0.993 and 0.900.
  - **Realistic case** (`test_conc_grid_with_physics_spread_sigma015`, 100 trials): coverage 0.84 at `n_conc=60` versus 0.88 at 240, with median log widths 0.433 versus 0.440. Pre-rewrite: 0.87 versus 0.89.
  - The grid's effect shows up in ESS (F5) and in precise data (F6).
- **Hidden-truth coverage** (`test_hidden_truth_qoi_coverage`, 20 trials): 0.95 at nominal 90%, median ESS 43.1. Pre-rewrite: 1.00.
- **Inverse crime** (`test_inverse_crime_expected_vs_realized`):
  - Expected E[Var log QoI] was 0.0379; the realised MSE was 0.0490 over 150 off-particle truths drawn from the continuous prior.
  - **The ratio is 1.29**, so the design objective is mildly optimistic by about 30%. That is inside the test's 1.5 tolerance, and it was 0.88 pre-rewrite.
  - It is worth tracking. Using more physics draws in the designer than particles would reduce it.
- **Optimizer:**
  - It is not the max-concentration strawman: greedy(3) chose (42,1), (35,7) and (28,7); max-concentration chose (7,7), (14,7) and (21,7). The objective fell from 0.0880 to 0.0099.
  - A plan with a large budget respects `now` and has no overlap with past tests.
- **Mismatch detection works:**
  - A 1000× outlier: χ² 1668.5.
  - A zig-zag series: χ² 2200.6.
  - C = 1e7: flagged, edge_mass 1.000.
  - Clean data are not flagged: χ² 0.07.
- **Numerics:**
  - Weights stay finite and normalised for 1e-30, 1e30 and 1e300 with σ = 0.01.
  - A stagnation of 1e-9 d with a detected value gives finite weights and a mismatch flag.
  - Noise-free data with σ = 0.01 give ESS 1.000 and χ² 15.3 without a mismatch flag; pre-rewrite this was flagged (χ² 34.7).
- **Weights track χ²:** ESS 46.0 (ESS_phys 29.8) against 10 scenarios within Δχ² < 1 and 47 within Δχ² < 4, out of 4800 scenarios. There is no artificial piling onto one scenario.
