# PIPEMEMORY: permanent project context

**The wildfire is gone, but the pipes remember.**
A physics-informed, uncertainty-aware sampling optimization engine for post-wildfire drinking-water investigations.

Repo: `/Users/Sahil/code/pipememory`. Read this file first in every session.

---

## 1. Competition context

- **Event:** Non-Trivial Blind Spot Hackathon, Dec 12–13, 2026. More than 230 participants from 26 countries. The top 3 teams win prize money and guaranteed admission to Non-Trivial's Research Foundations Program.
- **Theme:** *After the headlines*: build for a problem that left the news but never got solved.
- **Deadlines (Pacific time):**
  - **Feature freeze:** Sat Dec 12, 10:30 PM.
  - **Target submission:** Sun Dec 13, 9:15 AM.
  - **Hard deadline:** Sun Dec 13, 10:00 AM (1:00 PM ET).
  - Reserve Sunday morning for final testing, recording the demo and submitting. **Never submit automatically.**
- **Judging, in order:**
  1. **Importance:** is the world meaningfully better if this works and is widely adopted? Weighted most heavily.
  2. **Neglectedness:** who else works on this exact problem, and what capability is missing?
  3. **Build:** does the software actually work?
  4. **Honesty:** do our claims match our evidence?
  5. **Tiebreak:** would this exist without us?
- **Aspirational targets (not earned scores):** Importance 9–10, Neglectedness 9, Functionality 9–10, Demo 9–10, Honesty 10.
- **Submission requirements:**
  - A fresh public GitHub repo created after kickoff, with complete, authentic Git history.
  - A public demo video of 2 minutes or less.
  - A project description of 2,000 characters or less.
  - A theme connection of 2 sentences or less.
  - Research sources and an AI-usage disclosure.
  - A public working app is strongly preferred; judges may test it themselves.
- **Constraints:**
  - No hardware, no physical experiments, no expert contact, no private datasets, no institutional permissions.
  - No paid infrastructure without approval.
  - AI-assisted development is allowed.
- Do not restart idea discovery; PIPEMEMORY is the chosen project. Rejected earlier ideas: compliance auditing, disaster housing, refugee sanitation, accessible communication, wildfire report verification.

## 2. Problem

- After wildfires, distribution systems can be contaminated with VOCs, including **benzene**, a known human carcinogen.
- Polyethylene (HDPE/PEX) pipe walls **absorb** benzene and slowly **diffuse it back** into the water after the contaminated water is flushed.
- So a sample taken right after flushing can miss contamination that reappears after stagnation.
- The exposure history is usually unknown: concentration, duration, penetration depth, flushing details, stagnation times.
- Different histories can match today's measurements yet predict different future rebound.
- Engineers have limited time, money and lab capacity.
- PIPEMEMORY decides **which additional measurements are most informative**.
- **Beneficiaries:** utilities, environmental engineers, wildfire-affected communities.
- **Potential impact (never claim it as achieved):** better investigation of persistent contamination, more efficient lab spending, less uncertainty during recovery.

## 3. What the software does (real computation, not an LLM wrapper)

**Inputs**
- Benzene measurements, with timestamps and detection limits.
- Pipe material and geometry.
- Known or uncertain flushing history.
- Plausible exposure histories.
- Lab budget.
- Feasible sampling times and locations.

**Computation**
1. Simulate wall diffusion and partitioning.
2. Generate plausible historical scenarios.
3. Test them for consistency with the data.
4. Predict rebound.
5. Quantify uncertainty.
6. Find the measurements that best discriminate between scenarios.
7. Optimize under the budget.
8. Recompute when new data arrives.

**Outputs**
- Plausible histories.
- Predicted curves with uncertainty intervals.
- Prioritized sampling times and locations, each with an explanation of why it is informative.
- A comparison against baselines.
- A downloadable investigation plan.
- Transparent assumptions and limitations.

**Core contribution:** adaptive, uncertainty-aware experimental design for post-wildfire contamination investigation. It produces an actionable investigation artifact, not just a visualization.

## 4. Scientific foundation (sources)

- **Haupert et al. 2023**, *Benzene Diffusion and Partitioning in Contaminated Drinking Water Pipes under Stagnant Conditions*, ACS ES&T Water.
  - Full text: https://pmc.ncbi.nlm.nih.gov/articles/PMC10569255/
  - DOI: https://doi.org/10.1021/acsestwater.3c00040
  - License: EPA author manuscript under ACS copyright, no CC license. Cite it; do not redistribute its text or figures.
- **EPA dataset** (public domain, 17 USC §105):
  - Catalog: https://catalog.data.gov/dataset/sorption-modeling-data-for-benzene-in-polyethylene-pipe
  - File: https://pasteur.epa.gov/uploads/10.23719/1528322/bz_pipe_data.xlsx
  - DOI: https://doi.org/10.23719/1528322
  - Local copy: `data/raw/bz_pipe_data.xlsx`
- **EPA 2021 wildfire VOC guidance (EPA 817-F-21-011):** https://www.epa.gov/system/files/documents/2021-09/addressing-contamination-of-drinking-water-distribution-systems-from-volatile-organic-compounds-after-wildfires_508.pdf
- **Related:** https://pmc.ncbi.nlm.nih.gov/articles/PMC9135032/
- **ASCE 2021 response-team article:** https://www.asce.org/publications-and-news/civil-engineering-source/civil-engineering-magazine/issues/magazine-issue/article/2021/01/response-team-investigates-wildfire-damage-to-buried-drinking-water-infrastructure/
- The 2023 paper names "uncertain contamination history" as future work.
- **Its model is for STAGNANT conditions.** Never silently extend it to flowing networks or damaged pipe.
- Detailed notes are in `research/paper_parameters.md`, `research/field_context_and_protocols.md` and `research/competitor_matrix.md`.
- Never invent missing measurements.

## 5. Neglectedness requirements

- A diffusion simulator alone is **not** our innovation. EPA already studies diffusion, partitioning, decontamination, sampling and modelling; academia studies optimal experimental design, Bayesian inference and source identification.
- We must document the gap in the specific combination of:
  - unknown history
  - a hidden wall reservoir
  - inference from sparse lab data
  - adaptive choice of sampling times
  - decision-relevant uncertainty reduction
  - an explicit lab budget
  - open, usable post-wildfire software
- Keep a capability-by-capability competitor matrix (`research/competitor_matrix.md`).
- Never claim that no one works on this. If substantial overlap is found, strengthen the computational contribution.
- Spend about 15% of effort here.

**Findings so far** (`research/competitor_matrix.md`):
- **The physics is EPA's** (Haupert et al.). Their script is only "available upon request".
- **EPA 2021** lists 8/24/48/72 h stagnation with no quantitative rule for choosing.
- **Solomon 2021 (Paradise)** substituted PQL/√2 for nondetects, with no uncertainty quantification.
- **KWR pipepermcalc** covers soil-to-pipe permeation with a fixed 8 h stagnation; it has no history inference.
- **WNTR, EPANET-MSX, Chama/TEVA-SPOT and CANARY** have no wall reservoir and no adaptive temporal design.
- **Wang & Harrison 2013** is the closest methodological analogue: value-of-information adaptive sampling for network source identification, with no wall physics.
- **Generic BOED tools** (Pyro oed, Deep Adaptive Design) have no water application.
- **EPA ORD slide deck** (Magnuson & Haupert, about 2021–22, cfpub.epa.gov/si p_download_id=543905) already uses
  one post-flush stagnation sample with the forward model to predict flushing time and 72-h exceedance for a
  wildfire HDPE service line. It is deterministic: known contact duration, no likelihood, no nondetects, no UQ,
  no budgeted test choice. **So do NOT imply the physics-to-decision link is ours.** Claim the uncertain-history
  ensemble, the censored likelihood and the budgeted, adaptive test design. See
  `research/competitor_update_2026-12-12.md` on the validation branch.
- **Position:** an integration plus a decision layer on top of EPA's physics, not new physics. No tool found combines wall physics, an inferred history ensemble, censored nondetects, rebound with UQ, and budgeted adaptive EIG design in open code.
- **Caveats:**
  - Several full texts returned 403.
  - WRF Project 5106 has not been examined.
  - The GitHub search was rate-limited.

## 6. Architecture

- **Stack (as built):** Python, NumPy, SciPy, Pandas, Pytest, FastAPI, and a static front end in `web/` (three.js, d3). Streamlit was the original plan and was not used.
- **Repo layout:**
  - `CLAUDE.md` — this file
  - `PROGRESS.md`
  - `README.md`
  - `data/raw/` — original public data
  - `data/processed/` — documented derived data
  - `src/physics/`
  - `src/inference/`
  - `src/optimization/`
  - `src/validation/`
  - `tests/`
  - `app.py`
  - `research/`
  - `results/` — only real executed outputs
  - `submission/` — description, references, video script
- Preserve valid work; do not overwrite working files unnecessarily.

## 7. Physics spec

- **Governing equation:** ∂Cp/∂t = D (1/r) ∂/∂r (r ∂Cp/∂r).
- **Inner wall:** water–polymer partitioning, coupled to a water-phase mass balance, with boundary conditions consistent with the paper.
- **Flushing:** documented water replacement; the wall inventory is retained.
- **Discretization:** conservative finite volume, or another method shown to be correct.
- **Verify:** dimensional consistency, nonnegativity, mass balance including external losses and flushing, convergence, stability, equilibrium, the zero-contamination case and plausible rebound.
- Never fabricate D or K; take them from the paper.

## 8. Inverse problem spec

- The history is generally **not identifiable**. Never present one best fit as the truth.
- Build an ensemble over:
  - exposure concentration
  - exposure duration
  - time since exposure
  - D
  - K
  - flushing history
- Sample it with grids or Latin hypercube sampling.
- Use a transparent likelihood or error model.
- Treat **nondetects as censored**, never as zero.
- Retain multiple compatible scenarios and communicate non-identifiability.
- If every scenario fits badly, **report model mismatch** instead of forcing a prediction.

## 9. Optimization spec (central innovation)

- Choose the next or additional measurement from feasible sampling times. Add other independently modelled pipes only once the single-pipe case works.
- Use at least one rigorous acquisition function: EIG, expected posterior-variance reduction, expected reduction in rebound-forecast uncertainty, or a decision-relevant variant.
- **Never optimize for the highest predicted concentration alone.**
- **Baselines**, all with identical initial info, actions and budget:
  1. Random.
  2. Uniform / fixed interval.
  3. A documented conventional stagnation schedule.
  4. A simple uncertainty heuristic.
- **Metrics:**
  - held-out prediction error
  - uncertainty reduction
  - interval coverage
  - scenario discrimination
  - missed modelled threshold exceedances
  - runtime
- Keep it mathematically transparent. Start with one pipe and time-only design. A full hydraulic network is **not** required.

## 10. Validation requirements

**A. Real data**
- Import the EPA data and identify the experimental conditions.
- Reproduce the measured curves.
- Split calibration from hold-out.
- Report the actual errors.
- Distinguish **retrospective lab validation** from field validation.

**B. Synthetic experiments**
- Use many hidden-truth histories and sparse initial observations, with the same budget for every strategy.
- Include:
  - noise
  - censoring
  - model mismatch
  - out-of-grid histories
  - unfavourable cases
- Use fixed seeds and reproducible scripts. Start small and scale up if runtime allows.
- **No cherry-picking.** Report cases where the conventional approach wins.
- No fabricated results or test counts.

## 11. Product design

- **Look:** a professional environmental-engineering tool, not a generic AI dashboard.
- **Palette and type:** deep navy, clean neutral surfaces, restrained teal accents, **amber for uncertainty**, clear typography, thoughtful spacing.
- **Motion and graphics:** animations only where purposeful; scientifically meaningful graphics.

**Flow (A–I):**
- **A. Setup:** load the EPA example or upload data; configure the pipe, history and budget.
- **B. Hidden contamination:** pipe cross-section rendered **from computed profiles**.
- **C. Competing histories:** explain why one dataset does not determine one history.
- **D. Rebound:** curves with bands; inspect individual scenarios.
- **E. Optimizer:** next measurement, its expected information value and why; change the budget and recompute.
- **F. Adaptive investigation:** enter a new measurement or reveal a held-out one, then update the weights, predictions and next test.
- **G. Benchmark:** measured performance against the baselines.
- **H. Export:** downloadable plan with assumptions, measurements, actions, uncertainty and limitations.
- **I. Transparency:** citations and an explanation of the model.

**Rules:**
- Every button must work.
- No chatbot, auth, billing, social features or unnecessary database.

## 12. Two-minute demo script

| Time | Content |
|---|---|
| 0–15 s | Persistent post-wildfire contamination. |
| 15–30 s | Plastic walls retain chemicals after flushing. |
| 30–50 s | Load the real EPA example and its sparse initial observations. |
| 50–75 s | Multiple plausible histories with different rebound predictions. |
| 75–95 s | Run the optimizer: the most discriminating next measurement. |
| 95–110 s | Reveal a real held-out observation, update, show the benchmark. |
| 110–120 s | Neglected capability, limitations, theme. |

- **Climax:** a real computation changes the plan.
- No invented numbers.

## 13. Safety and honesty: PIPEMEMORY must NEVER

- certify water as safe
- recommend lifting advisories
- replace required regulatory sampling
- guarantee that contamination has been eliminated
- claim benzene represents all wildfire contaminants
- treat a nondetect as proof of absence
- present simulated values as measurements
- claim unmeasured clinical or public-health outcomes
- suggest an optimized supplemental plan replaces mandatory testing

Also:
- State the limited contaminant and pipe-material scope.
- Real decisions require qualified engineers, labs and regulators.
- It is a research prototype and decision-support tool.

## 14. Time management and scope

| Phase | Work |
|---|---|
| First 20 min | Setup and data. |
| Next 60–90 min | Physics, plus reproduce one real curve. |
| Next 60–90 min | Inference, optimizer, baselines. |
| Next 60–90 min | App. |
| After that | Validation, neglectedness, bugs, polish, deploy, submission materials. |

- **Cut in this order:**
  1. Network modelling.
  2. Multi-pipe optimization.
  3. Complex frontend.
  4. Nonessential animation.
  5. Secondary features.
- **Never cut** the optimizer, validation or honesty.

## 15. Mandatory acceptance tests (before declaring ready)

- The app starts and the real data loads.
- The solver passes mass-balance and convergence tests.
- The model predicts plausible rebound.
- Multiple histories fit sparse data.
- The optimizer picks a feasible measurement and respects the budget.
- New observations update the scenarios.
- Baselines run under identical conditions.
- Results are reproducible.
- Invalid inputs are handled.
- Unsupported scenarios warn.
- The export works.
- The public app is accessible.
- The Git history is authentic.

## 16. Execution behaviour

- Work autonomously and scientifically: create, run, test, debug, commit.
- Use parallel agents without conflicting edits.
- Maintain a short `PROGRESS.md`: done, tests, verified results, blockers, next actions, time-sensitive tasks.
- **If blocked:** take a practical alternative. If the data is unavailable, use labelled synthetic data and claim no experimental validation.

---

## 17. Scientific methodology as implemented

### Physics: `src/physics/pipe_wall.py` (stable)

- **Model:** Haupert et al. 2023.
  - Wall diffusion with constant D.
  - Inner-wall local equilibrium Cp(r_a) = K·Cw, with K = C_polymer/C_water (dimensionless).
  - Well-mixed water mass balance.
  - **Outer wall `outer_bc="sink"` (Cp = 0)**, the paper's default. `"noflux"` is available.
  - Optional first-order loss `k_loss_per_day`.
- **Numerics:**
  - Conservative cell-centred finite volume in the annulus; `grid_stretch` refines near the inner wall; half-cell conductances at the boundaries.
  - The semi-discrete linear system is advanced **exactly** in time with `scipy.linalg.expm`: no time step, no stability limit.
  - Propagators are cached by (model, duration).
- **Mass ledger:** an accumulator state integrates mass leaving through the outer sink and loss term, so `mass_added − mass_removed − mass_lost = total_mass()` to round-off (`ledger_error()`).
- **Operations:**
  - `expose_batch(C0, days)`: the paper's soak, where the water depletes.
  - `expose(C, days)`: water held at a constant concentration; a field option, not in the paper.
  - `fill`/`flush`: changeout; the wall inventory is retained.
  - `stagnate`.
  - `stagnation_curve`.
  - `simulate_history(model, ops)`.
  - `extraction_history(C0, soak_days, extract_days)`.
- **Units:** cm, days, D in cm²/day (`cm2s_to_cm2day`). Everything is per unit length.
- **Validation:** inputs must be finite and nonnegative, otherwise `ValueError`.
- **Performance:** about 0.7 ms per extraction-curve run (40 cells).

### Parameters (`research/paper_parameters.md`)

**Table 1** (mean ± SD, n = 3; D in 10⁻⁹ cm²/s):

| Row | Pipe | K | Soak | C0 (mg/L) | D |
|---|---|---|---|---|---|
| 1 | HDPE A ½" | 23 | 8 wk | 268 | 1.48 |
| 2 | HDPE A ½" | 23 | 4 wk | 317 | 1.73 |
| 3 | HDPE A ½" | 23 | 2 wk | 268 | 1.59 |
| 4 | HDPE A ¾" | 26 | 2 wk | 272 | 2.35 |
| 5 | HDPE A 1" | 24 | 2 wk | 274 | 3.70 |
| 6 | HDPE B ½" | 23 | 2 wk | 325 | 2.57 |
| 7 | HDPE C ½" | 23 | 2 wk | 284 | 3.77 |
| 8 | HDPE field | 23 | 2 wk | 296 | 3.26 |
| 9 | PEX-b ½" | 25 | 2 wk | 233 | 1.84 |
| 10 | PEX-b 1" | 24 | 2 wk | 249 | 0.84 |

- **Pooled 95% prediction intervals:** K = 24 ± 3; D = (2.31 ± 1.98)×10⁻⁹ cm²/s.
- **Fitting:** K comes from batch tests; D and C0 were fitted with K fixed.
- **Conditions:** 19–22 °C; pipe segments 63.5 cm long.

**Protocol**
- Soak 2, 4 or 8 weeks (batch).
- **Day 0 = the soak water sampled at the end of the soak.**
- Then changeouts (empty, rinse, refill with ultrapure water) daily except weekends and holidays. That gives 3-day stagnations before days 6, 13, 20 and 27 (and a 4-day gap in Fig2b/2c).
- Analysis by GC-FID with purge-and-trap.

**Sheet mapping**
- Fig2a = ¾" HDPE A (row 4)
- Fig2b = ½" HDPE A 8 wk (row 1)
- Fig2c = ½" PEX-b (row 9)
- Fig2d = field HDPE (row 8)
- Fig3a = K 21 vs 27
- Fig3b = D 0.33 vs 4.29 ×10⁻⁹
- Fig4 = ¾" vs ½"
- Fig1 = 575 measured/model points in mg/L, inferred to be 30 series (10 experiments × 3 replicates). The row order is not documented.

**Unknowns (in the inaccessible SI)**
- Pipe ID and wall thickness.
- Node count.
- Detection limit. The metal-control extracts were below 0.24 mg/L.

**Geometry: MEASURED** (Haupert et al. 2023 SI Table S1, PMC10569255 supplementary PDF p.9).
- Values are inner radius / wall, in cm:
  - HDPE A ½": 0.794 / 0.239
  - HDPE A ¾": 1.028 / 0.308
  - HDPE A 1": 1.300 / 0.239
  - HDPE B ½": 0.794 / 0.160
  - HDPE C ½" (SDR-13.5): 0.913 / 0.218
  - field HDPE: 1.072 / 0.318
  - PEX-b ½" (CTS): 0.603 / 0.190
  - PEX-b 1" (CTS): 1.082 / 0.337
- With these values and no tuning, our solver reproduces all 10 published model curves (Fig2–4) to RMS log
  0.0004–0.026. This is code verification, not experimental validation.
- The earlier inferred 0.4 cm wall and 0.495 in PEX ID are retired.
- Fig3/4 imply a hidden day-8 changeout.
- Fig1 log-residual SD is 0.142, so use σ ≈ 0.15.
- See `results/table_s1_geometry_check.md` and `results/epa_validation.md`. The measured-geometry version of
  `epa_reproduction` lives on the `validation-review` branch until merged.

### Inference (implemented: `src/inference/ensemble.py`)

- **Scenario** = (C_exp, T_exp, D, K). Investigation clock t = 0 is the first flush after exposure.
- **Forward model is exact and schedule-aware.** The line is stagnant between flushes (the paper's validated
  condition). A `StagnationTest(t_start, tau)` = flush at t_start, stagnate tau days, first draw (small volume,
  does not change state). Each flush changes every later prediction, so predictions are always computed for the
  whole executed schedule: `Ensemble.unit_predict(schedule)`.
  - An earlier version treated tests as independent perturbations of a *flowing* baseline. The first benchmark
    run exposed it (0.51 predicted vs 2.70 true for back-to-back tests); it was replaced. Flowing use between
    tests survives only as a mismatch stress test in the benchmark.
- **Speed:** per physics draw, M·A is symmetric (M = diag(K·V_w, cell volumes)), so `scipy.linalg.eigh(S, M)`
  gives exp(At) = W e^{λt} WᵀM. Verified against expm to 1e-12; 300 draws × 5 tests in 0.5 ms.
- **Linear-in-concentration trick:** unit-concentration physics × log concentration grid (default 300 LHS draws
  × 60 levels = 18,000 scenarios, built in about 0.1 s).
- **Prior (`Prior`):** D log-uniform 0.2–6e-9 cm²/s; K uniform 21–27; T_exp log-uniform 1–60 d; C_exp log-uniform
  10–1e5 (user units); exposure "held" (renewed contaminated supply) or "batch" (lab soak).
- **Lab protocol:** `lab_chain_tests(days)` + `SOAK` sentinel for the day-0 soak sample.
- **Likelihood:** lognormal, σ ≈ 0.15 (Fig1 log SD 0.142). Non-detects censored via log Φ. Values reported below
  the DL become censored.
- **`update(ens, [(test|SOAK, value|None, DL)], sigma, executed=...)`** returns `FitDiagnostics`: ESS, best χ²,
  a mismatch flag (99.9% χ² threshold), a prior-edge warning, a low-ESS warning, and an all-non-detect warning
  ("not proof of absence").
- **Summaries:** `forecast`, `predictive_summary` (quantiles, P(exceed)), `parameter_marginals`, `scenario_table`.
- **Adversarial fixes (validation session findings, verified):**
  - The C_exp prior floor is 0.01, so a clean pipe is not reported as a mismatch.
  - Edge checks cover D, K and T_exp (`FitDiagnostics.edges`).
  - `.ess` counts physics draws.
  - σ is floored at 0.142 (`sigma_used` reported, with a warning).
- **Limitation:** history parameters are often NOT identifiable. A D 10× below the prior is explained by
  in-prior histories, with the forecast still covered but C_exp biased (strict xfail kept).
- **Structural uncertainty:** `build_structural_ensemble` mixes 7 default structures:
  - held or batch exposure
  - sink or sealed outer wall
  - wall ×0.6, ×1.0 or ×1.6 (point values)
  - **flowing use between tests** (outside the paper's validated conditions; exact wall propagator with the
    water held at 0)
  - `CONTINUOUS_WALL_STRUCTURES` adds an 8th member whose wall is log-uniform 0.25–3.0 × nominal
    (`build_ensemble(..., wall_factor_range=...)`); opt-in, default set unchanged (L17).
- **Structure diagnostics:** `structure_posterior()` and a `STRUCTURE:` warning.
- **Measured on identical benchmark truths** (`results/structural_uncertainty.md`):
  - Mismatch-regime coverage rises from 0.34 to 0.64.
  - In-prior coverage rises from 0.88 to 0.91 at about 10% more width.
- **History ambiguity** (`results/history_ambiguity.md`):
  - The same first result gives a 1.7–2.6× different day-57 rebound across all published parameter sets.
  - Exposure duration explains 75% of the forecast log-variance.

### Optimizer (implemented: `src/optimization/design.py`)

- **`Designer(ens, query_test, sigma, dl, past=..., fixed_schedule=...)`:**
  - Resamples the posterior to N particles and simulates M futures (true particle + lognormal noise + censoring).
  - Noise streams are keyed per test, so every plan is scored on common random numbers.
  - Each candidate plan is evaluated with the exact schedule-aware model.
- **Objectives:**
  - `qoi_var`: E[Var(log QoI | y)], with log QoI floored at min(DL, threshold)/10.
  - `exceed`: E[binary entropy of P(QoI > threshold)].
  - `eig`: −EIG about the whole scenario.
  - `history_var`: E[Var log C_exp + Var log T_exp].
  - Per-test EIG in bits is reported for explanation.
- **Information-only scoring:** a plan is scored against the same flush schedule with no lab analysis, so flushing
  alone earns no credit. Tests with < 1e-3 bits are never bought. Greedy stops early and reports `unspent` and
  `stop_reason`. The designer also floors σ at 0.142. The inverse-crime expected/realized ratio is 1.02.
- **UI wording:** treat objective values as a RELATIVE ranking, not a calibrated "uncertainty after testing".
- **`greedy(cands, budget, now, costs)`:** benefit per cost, until the budget is spent. Feasibility: start ≥ now,
  no overlapping stagnation windows (including past tests), each candidate used once.
- **Baselines** (same candidates, budget and feasibility):
  - `baseline_conventional`: back-to-back 72-h cycles.
  - `baseline_uniform`
  - `baseline_random`
  - `baseline_max_variance`
  - `baseline_max_concentration`
  - `baseline_weekly` (72 h weekly), `baseline_late` (72 h packed before the window end), `baseline_epa_durations`
    (8/24/48/72 h)
- **Benchmark** (`src/validation/benchmark.py`, `scripts/run_benchmark.py` → `results/benchmark.*`):
  - Independent continuous truths simulated by a separate solver through the exact chosen chain.
  - Regimes: in_prior, mismatch (0.5 cm wall, sealed outer wall, batch exposure, flowing use between tests,
    2σ noise) and out_of_prior.
  - Decision windows ending day 48 or day 24.
  - Budgets 3 and 5.
  - Planned and receding-horizon adaptive optimizer (5-day lab turnaround).
  - Paired bootstrap comparisons, plus a table of cases where conventional wins.
- **Measured geometry (SI Table S1, recovered by the validation session):**

  | Pipe | r_a (cm) | wall (cm) |
  |---|---|---|
  | HDPE A ½" | 0.794 | 0.239 |
  | HDPE A ¾" | 1.028 | 0.308 |
  | HDPE A 1" | 1.300 | 0.239 |
  | HDPE B ½" | 0.794 | 0.160 |
  | HDPE C ½" SDR-13.5 | 0.913 | 0.218 |
  | HDPE field | 1.072 | 0.318 |
  | PEX-b ½" CTS | 0.603 | 0.190 |
  | PEX-b 1" CTS | 1.082 | 0.337 |

  These supersede the inferred 0.4 cm wall and 0.495 in PEX ID. Default app/benchmark pipe: ¾" HDPE A.

### Field context (`research/field_context_and_protocols.md`)

- **Thresholds:**
  - Federal benzene MCL: 5 µg/L (MCLG 0). California MCL: 1 µg/L.
  - EPA child 1-day/10-day HA: 200 µg/L. Secondary-source only.
  - The 26 µg/L OEHHA value is secondary-only.
- **Methods:**
  - Lab method: EPA 524.2 (or 502.2).
  - No source states a reporting limit; 0.5 µg/L would be an **assumption**.
  - Lab turnaround 3–14 days; 14-day holding time; no wildfire source gives a cost per sample.
- **Conventional schedule (baseline):**
  - Unidirectional flush, **72 h stagnation**, first-draw sample, EPA 524.2.
  - Repeat until one stagnated sample is below the threshold.
  - Sources: Oregon OHA 2020 ("72 h optimal"), ASCE 2021 (Santa Rosa/Paradise), Purdue 2025.
  - EPA 2021 lists 8/24/48/72 h.
  - The weekly cadence and clearance rule are our modelling assumptions.
- **Field concentrations:**
  - Tubbs: 40,000 µg/L (copper line).
  - Camp: up to 2,217 µg/L; 2,200 µg/L in HDPE about 11 weeks out.
  - Oregon 2020: max 271 µg/L.
  - East Boulder: 5.1 µg/L detected only with stagnation.
- **Scale:** "at least 8 wildfires" have contaminated US systems.

## 18. Current implementation status (update as you go)

- Public repo: https://github.com/SahilGBhuva/pipememory (branch main). **Submitted** to the hackathon on
  Dec 13, 2026; the deadline has passed.
- Implemented: physics, inference, optimizer, baselines, EPA retrospective validation, synthetic benchmark v2,
  the independent Huang 2018 cross-lab check, the FastAPI service (`app.py`, `webapp/`), the static front end
  (`web/`), tests, README and the full submission package.
- **The full test suite passes** (`.venv/bin/python -m pytest -q`), with expected failures (xfailed) documenting limitations; see `CHANGELOG.md` for the current count.
- Continuous wall thickness (L17) added 2026-12-14: `build_ensemble(..., wall_factor_range=...)` draws the wall as a
  fourth LHS dimension; `CONTINUOUS_WALL_STRUCTURES` adds a log-uniform 0.25–3.0 × nominal member. Measured:
  coverage at wall ×0.5 0.67 → 0.90 (`results/continuous_wall_0.25-3.00.md`). Opt-in; the default set is unchanged.
- Uncertain-wall option in the app (rerun 2026-12-20 with the 0.8–1.25× clamp): single-ensemble opt-in in
  Custom investigation. Same method as L17 (seed 20261214, 30 truths per wall, n_phys=300): forecast 90% coverage
  off → on at wall ×0.5 0.50 → 0.53, ×0.35 0.40 → 0.40, ×2.5 0.90 → 0.87, control ×1.0 0.90 → 0.90; intervals
  essentially unchanged. The wall posterior stays near the entered wall (90% interval at ×1.0 averages 0.82–1.22,
  median 0.99); true walls far outside the clamp are not covered. The older 0.25–3× run gave 0.50 → 1.00 at ×0.5
  and 0.40 → 0.93 at ×0.35, but drew walls far outside the entered value. Not the structural mixture result.
  `results/wall_uncertainty_option_0.80-1.25.md`.
- L19 decomposition (2026-12-19): one mismatch change at a time, default ensemble, 100 truths per scenario:
  90% coverage well specified 0.88, batch 0.86, thicker wall 0.83, sealed outer 0.80, 2× noise 0.63, flowing use
  0.27, all five 0.37. The 7-structure mixture gives 0.90 control, 0.88 flowing and 0.60 all five, but not the
  noise case (0.63). No fix applied; the options need a decision (`results/mismatch_coverage.md`,
  `scripts/mismatch_coverage.py`).
- L19 option 2 experiment (2026-12-19): opt-in flags in `update` (`adaptive_sigma=True` estimates sigma from the
  residuals of a first fit; `likelihood="student_t"`, df=4; both default off). 90% coverage default → residual
  sigma → Student-t → both: control 0.88 → 0.89 / 0.89 / 0.89; 2× noise 0.63 → 0.78 / 0.77 / 0.83; flowing use
  0.27 → 0.70 / 0.52 / 0.75. Recommendation: residual-sigma flag as candidate; default unchanged
  (`results/noise_scale_study.md`, `scripts/noise_scale_study.py`).
- Noise-scale option wired (2026-12-19): `adaptive_sigma` in the Custom API (default false), `custom_analyze`, the
  result note and the export; checkbox "Estimate the lab noise level from my results" in Custom investigation.
  Student-t stays engine-only. Same method as L19, run through `custom_analyze` (budget 0; day-51 evaluation flush
  passed as an unsampled row): 90% coverage off → on: control 0.88 → 0.89, 2× noise 0.63 → 0.78, flowing 0.27 → 0.70,
  all five 0.37 → 0.77; no truth lost coverage; forecast-only call 33.7 → 42.0 ms, budget-3 call 337 → 354 ms.
  With the option on, the plan scores candidate tests with the fitted sigma (`diagnostics.plan_sigma`; off = 0.15):
  same plan as off in 93% of control truths, 57% of 2× noise, 27% of flowing use; plans shift to shorter 8-h tests;
  after carrying out the plan, control 90% coverage 0.84 (off) / 0.85 (on) vs stated 0.90, 2× noise 0.56 → 0.76,
  flowing 0.37 → 0.74 (`results/adaptive_sigma_option.md`, `scripts/adaptive_sigma_option.py`).
- Control after-plan drop explained (2026-12-19): control case, flag off, 500 truths: 90% coverage 0.890 with
  planned flushes only → 0.856 with the planned results (one planned test only 0.895; fixed extra test pair
  0.860; app path and engine agree, 0/500). Cause: fixed 300x90 ensemble resolution as the posterior narrows
  (ESS 72.7 → 43.6; interval 6.4% narrower than the realised errors justify); 900x270 / 1800x540 on the same data
  give 0.874 / 0.872. Not the target, the expected-variance objective, one-test plans or the 8-h tests. The
  larger ensemble is now an opt-in checkbox, default unchanged (`results/plan_control_drop.md`,
  `results/large_ensemble_option.md`).
- Larger-ensemble option in Custom investigation (2026-12-19): `large_ensemble` in the Custom API (default false),
  `custom_analyze`, the result note, the export and the checkbox "Use a larger history ensemble (900×270 instead of
  300×90)". When on, the forecast, the plan and the diagnostics use the same 900×270 ensemble (243,000 scenarios);
  diagnostics report `n_phys`, `n_conc`, `n_scenarios` and `ensemble`; the status note and assumption text say so.
  Default stays 300×90 (27,000 scenarios), old numeric fields unchanged when off. 7 L19 cases, 100 truths per
  case: 90% coverage base → large control 0.88 → 0.91, batch 0.86 → 0.90, wall 0.83 → 0.86, sealed 0.80 → 0.81,
  2× noise 0.63 → 0.63, flowing 0.27 → 0.38, all five 0.37 → 0.38 (32 gained, 9 lost overall; intervals 1.3–13.9%
  wider). With `adaptive_sigma` also on (sigma → both): control 0.89 → 0.91, 2× noise 0.78 → 0.79, flowing
  0.70 → 0.72, all five 0.77 → 0.77 (11 gained, 2 lost); sigma is estimated on the 900×270 ensemble and the plan
  uses it with that ensemble. Forecast only 32.8 → 243.2 ms, budget-3 285 → 510 ms
  (`results/large_ensemble_option.md`, `scripts/large_ensemble_option.py`).
- Flowing-use case fixed in the study path and as an opt-in (L19 flow follow-up, 2026-12-19): default model fails
  on `flow_between` (90% coverage 0.27, width 0.225, abs error 0.204, mismatch flag 55%) because the assumed
  profile is wrong (stagnant gaps while the truth flows between tests); errors are both off-centre and too narrow.
  The correct-shape oracle gives 0.91 coverage (width 0.435). Candidates (100 truths, options off/on): 2-structure
  stagnant+full-flow mixture, uniform flow fraction without a stagnant point (control 0.69), stagnant + uniform
  fraction, and the kept 3-structure mixture (stagnant gaps, full-gap flow, unknown fraction f~U(0,1) of each gap).
  Kept mixture: flow 0.90/0.91 and control 0.90/0.91 at 300x90/900x270, unchanged with adaptive sigma on; flow
  stop/start 0.86/0.93; a flow ramp still fails (0.46). Wired as opt-in `flow_uncertain` (default false; checkbox
  "Water may have flowed between tests (normal use)") with engine fractional-flow support
  (`build_ensemble(..., flow_fraction_range=..., flow_order=...)`, default None unchanged) and diagnostics
  `structures`/`mean_flow_fraction` (`results/flow_case_study.md`, `scripts/flow_case_study.py`).
- Steady-ramp follow-up fixed in the study path and as a new opt-in (L19 flow follow-up, 2026-12-19): the
  existing ramp truth (flowing fraction 0.20 + 0.15 per gap, flow first) under-covers with default (0.34/0.37)
  and flow option (0.46/0.46). A ramp-only ensemble reaches 0.89, but an equal-weight fourth structure gives
  only 0.82/0.84 (other structures hold ~45% posterior weight, median too high). Kept four-structure mixture
  with the ramp weighted 1/2 and the other three 1/6 each; 100 truths, 7 L19 cases + shallow/medium/steep
  ramps, both sizes, adaptive sigma off/on (12,000 rows, 512 s): ramp option 90% coverage shallow 0.92/0.95,
  medium 0.86/0.85, steep 0.89/0.93 (sigma off, 300x90/900x270; 0.86–0.95 with adaptive sigma on), mismatch
  0% on ramps, width 0.59–0.62, abs error 0.12–0.16; control 0.91/0.92 (flow option 0.90/0.91), 0.92–0.93 with
  adaptive sigma on; flowing use 0.87/0.90, all-five 0.64/0.67 (flow option 0.66/0.69), 2× noise 0.62–0.65
  (0.81–0.82 with adaptive sigma on). Wired as new opt-in `flow_ramp` (default false; checkbox "Flow may ramp
  up steadily between tests"; uses the four-structure mixture and overrides `flow_uncertain` if both true).
  Engine additions opt-in (`flow_slope_range`, mixed per-structure flow order, `structure_weights`); diagnostics
  `structures`, `mean_flow_fraction`, `mean_flow_slope`; assumption/status/detail/export updated
  (`results/flow_ramp_study.md`, `scripts/flow_ramp_study.py`).
- 2x-noise follow-up and leave-one-out scale fix (L19, 2026-12-20): error split on the same 100 truths (seed
  20261212) shows raw log errors are Gaussian (excess kurtosis 0.08, max |z| 3.30, |z|>3 4/600) and test-to-test
  SD is equal (Levene p 0.371, Bartlett p 0.072); bias is small (-0.024 log). The old in-sample adaptive sigma
  averages 0.259 vs true 0.30 (67% below, 17% at the 0.15 floor; misses sigma 0.196 vs 0.277 covered, 16/22 above
  the interval; coverage by sigma quartile 0.56/0.72/0.88/0.96). Candidates (noise/control 90% coverage) with
  other options off and on (on = flow_ramp 300x90 + large_ensemble 900x270 + old adaptive): C1a raw per-test LOO
  scales 0.78/0.92 off, 0.80/0.95 on (noise paired 4 gained/5 lost on; too noisy); C1b shrunk per-test LOO scales
  (nu=4) 0.83/0.90 off, 0.85/0.93 on; C2 8-point sigma grid around adaptive estimate 0.82/0.89 off, 0.83/0.93 on;
  C3 Student-t df=3 0.77/0.89 off, 0.85/0.93 on; C3 + improved scale all-on 0.88/0.93 (width 0.914/0.598).
  **Kept:** fix the existing opt-in `adaptive_sigma` estimator to use leave-one-out residuals (each detected result
  predicted by a fit leaving it out; RMS x sqrt((n-1)/n)); default off unchanged. Results: flags off noise
  0.63 -> 0.85 (22 gained/0 lost; width 0.348 -> 0.677, abs 0.164 -> 0.158), control 0.88 -> 0.90 (width 0.354 ->
  0.420, abs 0.090 -> 0.089); flow_ramp 300x90 adaptive old -> new noise 0.82 -> 0.88, control 0.92 -> 0.93
  (width 0.646 -> 0.828, 0.436 -> 0.531; all-five 0.76 -> 0.80); all options on noise 0.81 -> 0.87 (6 gained/
  0 lost; width 0.648 -> 0.812, abs 0.183 -> 0.191), control 0.93 -> 0.93 (width 0.444 -> 0.535). Engine sigma
  matches the study row exactly on truth 0 (0.266199). Still below 0.90: no candidate gets there without much
  wider intervals; with six results (~5 residual df) the scale sampling uncertainty remains (oracle true sigma
  0.30 gives 0.90). (`results/noise_case_study.md`, `scripts/noise_case_study.py`).
- Deployed: https://pipememory.vercel.app (one Vercel Python function, free tier).
- Open issues: L14 (cross-lab transfer), L17 (thin-wall under-coverage; continuous wall set built and exposed
  as an opt-in in the custom mode), L18 (no advantage over the best fixed schedule), L19 (under-coverage under
  mismatch; decomposed; the noise-scale option (now with leave-one-out residuals: noise 0.85 flags off, 0.82 ->
  0.88 with flow_ramp adaptive at 300x90, 0.81 -> 0.87 all options on; control 0.90-0.93; still below 0.90 from
  scale uncertainty with six results), the larger-ensemble option and the flowing-use/ramp options are opt-in
  checkboxes in Custom investigation, default off; whether to change any default still needs a decision; a steady
  rising ramp has a new opt-in four-structure option (`flow_ramp`, ramp prior weight 1/2, ramp coverage 0.85–0.95,
  control 0.91–0.93, but falling ramps, within-gap ramps and other time-varying flow shapes still under-cover and
  the solver has no flow-rate parameter).
- See `PROGRESS.md` for the latest verified results and next actions.

## 19. Working conventions

- **Python:** `.venv/bin/python` (3.13; numpy, scipy, pandas, openpyxl, pytest, streamlit, plotly). Run from the repo root.
- **Tests:** `.venv/bin/python -m pytest -q` (pytest.ini pins discovery to `tests/`; worktrees under `.claude/` are ignored).
- **Parallel worktree sessions — ownership; never edit the same file concurrently:**
  - `src/physics/`: stable. Change it only with tests, and tell others.
  - `src/inference/`, `src/optimization/`: main session.
  - `src/validation/epa_reproduction.py`, `results/epa_validation.*`, `data/processed/`, `tests/test_epa_validation.py`: validation work stream.
  - `app.py`: later, once the inference/optimizer API is fixed.
  - `research/`, `submission/`: docs streams.
- **Numbers:** never fabricate numbers, results or test counts. Everything in `results/` comes from executed scripts with fixed seeds.
- **Labelling:** keep simulated, retrospective-lab and field claims clearly labelled.
- **Commits:** small and meaningful, ending with the Co-Authored-By line required by the harness.
- **GateGuard hook:** a local "Fact-Forcing Gate" hook asks you to state facts (callers, no duplicate file, data shape, user instruction) before the first Bash command and before creating or editing a file. Answer it and retry.
- **Shell:** avoid `cat > file` without a heredoc (it blocks on stdin). The `timeout` command is not available on macOS.
