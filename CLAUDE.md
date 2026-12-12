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
- **Position:** an integration plus a decision layer on top of EPA's physics, not new physics. No tool found combines wall physics, an inferred history ensemble, censored nondetects, rebound with UQ, and budgeted adaptive EIG design in open code.
- **Caveats:**
  - Several full texts returned 403.
  - WRF Project 5106 has not been examined.
  - The GitHub search was rate-limited.

## 6. Architecture

- **Stack:** Python, NumPy, SciPy, Pandas, Pytest, Streamlit + Plotly. Add a fancier frontend only once the engine works and time remains.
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

**Geometry assumption**
- ASTM D2239 SIDR inside diameters: ½" = 0.622 in, ¾" = 0.824 in; wall = ID/11.5 by default.
- Validated indirectly: our solver reproduces the paper's **published model curves** for Fig2a/2b/2d to about **1% RMS log error**.
- This is code verification, not experimental validation.
- CORRECTED: Wall thickness matters below ~0.3 cm: nominal SIDR-11.5 walls (0.137 cm 1/2", 0.182 cm 3/4") under-predict late days (Fig2b RMS log 0.35). Results stop changing once the wall reaches ~0.25-0.3 cm; validation uses an INFERRED 0.4 cm wall (reproduces published model to RMS log 0.003-0.02 for all Fig2-4 curves). PEX ID inferred 0.495 in. Fig3/4 imply a hidden day-8 changeout. Measurement+model log-residual SD from Fig1 = 0.142 (use sigma ~0.15). See results/epa_validation.md.
- **PEX Fig2c mismatches by about 8%** with a 0.622 in ID. Under investigation; CTS PEX ½" has an ID of about 0.475 in.

### Inference (planned/in progress: `src/inference/`)

- **Linear-in-concentration trick:** predictions scale linearly with the exposure concentration. So simulate each physics draw at **unit concentration** and scale over a log concentration grid. This gives tens of thousands of scenarios from a few hundred PDE solves.
- **Physics draws:** Latin hypercube over log D, K, soak/exposure duration, and the gap between exposure end and first flush.
- **Likelihood:**
  - Lognormal multiplicative error, with σ estimated from Fig1 measured-vs-model log residuals.
  - Nondetects are **censored**: P(y < DL) = Φ((ln DL − ln pred)/σ).
- **Weights:** prior × likelihood. Report the effective sample size, the retained scenario set and a non-identifiability explanation.
- **Model-mismatch flag:** if even the best scenarios' standardized residuals exceed a chi-square threshold.

### Optimizer (planned/in progress: `src/optimization/`)

- **Candidate action:** whether to send the water from a scheduled changeout or stagnation event to the lab.
  - The operational schedule happens regardless, so predictions do not depend on which events are measured.
  - The field generalization is a utility flushing schedule plus extended-stagnation tests.
- **Acquisition:**
  - Mutual information between the observation and the scenario. This is exact 1-D quadrature in log y over the discrete scenario set, with the censored mass lumped.
  - Decision-focused **expected posterior variance** of a forecast quantity of interest, e.g. the concentration after a future 72 h stagnation, or the probability of exceeding a threshold.
- **Batch selection:** greedy under a budget, with joint Monte Carlo preposterior.
- **Baselines:**
  - random
  - uniform
  - conventional (flush → 72 h stagnation → first draw, repeated weekly)
  - max-predictive-variance heuristic
  - a max-predicted-concentration strawman
- **Real-data hold-out:** early days are the initial observations; the optimizer picks additional days; error is measured on the remaining held-out measured points.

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

- Repo initialized (first commit 12ff185), EPA data downloaded and inspected.
- Three research reports written (`research/*.md`).
- **Physics solver done:** 78 pytest tests pass (`tests/test_physics.py`):
  - mass ledger
  - nonnegativity
  - zero contamination
  - equilibrium vs analytic
  - spatial convergence (observed order ≈ 2; 40 cells within 0.3% of 160)
  - exact-in-time composition
  - rebound behaviour
  - saturation
  - an independent BDF/finite-difference reference within 1%
  - sink-BC ledger and loss
  - invalid and nonfinite inputs
- **Rebound note:** after a short soak, the post-flush Cw rises to a peak and then relaxes, because mass keeps moving deeper into the clean wall. This is correct physics; the rebound is not always monotone.
- **In progress:**
  - EPA retrospective validation (`src/validation/epa_reproduction.py`, results in `results/epa_validation.*`).
  - Inference and optimizer.
- **Not started:** app, synthetic benchmark, README, submission materials, deployment, public GitHub repo (creating it is a publishing action that needs user approval).

## 19. Working conventions

- **Python:** `.venv/bin/python` (3.13; numpy, scipy, pandas, openpyxl, pytest, streamlit, plotly). Run from the repo root.
- **Tests:** `.venv/bin/python -m pytest -q`.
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
