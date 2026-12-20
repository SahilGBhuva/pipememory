<div align="center">

# PIPEMEMORY

### The wildfire is gone, but the pipes remember.

**Open decision-support code for one question after a wildfire:<br>which water samples should the lab analyse next?**

[**Live app →** pipememory.vercel.app](https://pipememory.vercel.app) &nbsp;·&nbsp; [**Demo video →** youtu.be/3LYf3KbB3Dw](https://youtu.be/3LYf3KbB3Dw) (1:59) &nbsp;·&nbsp; [Submission package](submission/SUBMISSION.md)

<sub>Non-Trivial Blind Spot Hackathon 2026 · theme: <i>After the headlines</i> · research prototype · does <b>not</b> certify water as safe</sub>

</div>

<br>

<a href="https://pipememory.vercel.app/app"><img src="docs/media/app-optimizer.jpg" alt="The PIPEMEMORY app on EPA's ¾-inch HDPE experiment: a 3D pipe wall coloured by solver-computed benzene, the measured extraction series with a simulated forecast band, and the optimizer recommending which archived extractions to analyse next." width="100%"></a>

<sub>The live app on EPA's real ¾″ HDPE experiment. Green dots are EPA measurements; the band and the pipe colours are simulated. The right panel ranks which analyses would most narrow the day-27 forecast (currently 1.64–5.58 mg/L).</sub>

---

## In 30 seconds

| | |
|---|---|
| **Importance** | After wildfires, benzene (a known human carcinogen) can soak into plastic service lines and **leak back after flushing**. About 11 weeks after the 2018 Camp Fire, water from one HDPE service line measured **2,200 µg/L** ([Draper et al. 2022](https://pmc.ncbi.nlm.nih.gov/articles/PMC9135032/)). The federal limit is 5 µg/L; California's is 1 µg/L. California's 2025 Safe Drinking Water Plan expects this contamination "to occur routinely". |
| **Neglectedness** | Guidance lists 8, 24, 48 and 72-hour stagnation tests but gives **no rule for choosing them**, and a line's exposure history is unknown. We found no implementation that combines unknown-history inference, censored lab data, pipe-wall diffusion, probabilistic rebound forecasts and budgeted test design ([audit](submission/neglectedness_audit.md)). |
| **Tractability** | It runs today in a browser on EPA's public lab data. Our solver matches all 10 of EPA's published model curves (code verification). Fitted on days 0–3, it predicts EPA's held-out lab measurements at RMS log error 0.163, versus 0.420 for a decay fit (real lab data, retrospective). |
| **What it is not** | Not new physics (the physics is EPA's), not field-validated, and not better than the best fixed schedule in our own benchmark. Every number below says whether it comes from real lab data, simulation or code verification. |

---

## The problem

<table><tr><td width="56%" valign="top">

**Flushing replaces the water, not the wall.** Polyethylene (HDPE, PEX) pipe walls absorb benzene and slowly release it back into water that stands still ([Haupert et al. 2023](https://pmc.ncbi.nlm.nih.gov/articles/PMC10569255/)). In EPA's own lab data, a weekend of stagnation raised the measured concentration up to **2.7×**. A clean sample right after flushing can miss contamination that returns.

**The history is unknown.** Nobody measured how much contaminated water entered a line, or for how long. Histories that match the same first result predict **1.7–2.6× different** rebound weeks later across EPA's published parameter sets (simulated).

**Lab capacity is the constraint.** Recovery takes "weeks to several months" with repeated testing (CA 2025 plan). At least eight US wildfires have contaminated public drinking-water systems ([APM Reports 2025](https://www.apmreports.org/story/2025/08/26/wildfires-drinking-water-utilities-lean-on-andrew-whelton); a lower bound on fires).

</td><td width="44%" valign="top">

| Benzene limit | Value |
|---|---|
| Federal MCL ([40 CFR 141.61](https://www.law.cornell.edu/cfr/text/40/141.61)) | **5 µg/L** |
| Federal MCLG ([40 CFR 141.50](https://www.law.cornell.edu/cfr/text/40/141.50)) | 0 |
| California MCL ([22 CCR 64444](https://www.law.cornell.edu/regulations/california/22-CCR-64444)) | **1 µg/L** |

</td></tr></table>

## Contribution and closest existing work

The physics is EPA's. PIPEMEMORY adds the **statistical and decision layer** on top of it, as open, runnable code:

1. An **ensemble of possible exposure histories** (concentration, duration, diffusivity D, partition coefficient K), weighted by how well each explains the lab results.
2. A likelihood that treats **non-detects as censored**, never as zero.
3. **Rebound forecasts with intervals** and the probability of exceeding a limit, plus a warning when no modelled history fits.
4. **Budgeted test selection**: which stagnation test (when, and for how long) is worth a lab analysis, recomputed as results arrive.

| Closest existing work | What it does | What it does not do |
|---|---|---|
| EPA diffusion model and ORD decision slides (Haupert et al. 2023) | Wall physics; deterministic flushing and 72-h predictions from one sample | Deterministic, for a given contact duration; no alternative histories, censoring, uncertainty or test choice |
| [EPA Water-APT](https://pmc.ncbi.nlm.nih.gov/articles/PMC10581403/) (Haupert et al. 2021) | Ranks remediation technologies | No concentrations, physics or sampling design |
| [Wildfire Vulnerability Explorer](https://wildfirevulnerability.eemsonline.org/) (Schmidt et al. 2022) | Maps the probability of exceeding the benzene limit in Paradise and Santa Rosa | Static map; no pipe physics, time forecast or lab-result updates |
| [Rodriguez et al. 2021](https://pmc.ncbi.nlm.nih.gov/articles/PMC9628260/) | Budgeted Bayesian sampling-*location* design in flowing networks | Binary detections; no pipe wall, rebound or stagnation timing |
| EPA 2021 guidance, Oregon OHA, WRF 5106 / Purdue playbook | 8–72-h stagnation options; fixed 72-h practice | No quantitative rule for choosing tests (in public descriptions) |

These tools are complementary: the map suggests **which** lines to investigate, PIPEMEMORY suggests **when** to sample them and what the results imply, and Water-APT helps choose the fix. The source-linked matrix, counterarguments and limits of our search (the WRF 5106 full report is unread) are in [`submission/neglectedness_audit.md`](submission/neglectedness_audit.md).

## How the engine works

```mermaid
flowchart LR
  A["Lab results<br/>(with detection limits)"] --> C
  B["Pipe material<br/>and geometry"] --> P
  P["Wall physics<br/>EPA diffusion + partitioning"] --> E
  E["Ensemble of histories<br/>C, duration, D, K"] --> C
  C["Censored likelihood<br/>re-weights histories"] --> F
  F["Rebound forecast<br/>intervals, P(exceed)"] --> O
  O["Optimizer<br/>expected information per test,<br/>under the lab budget"] --> N["Next test<br/>and why"]
  N -. "new result" .-> C
```

| Step | Method | Code |
|---|---|---|
| Physics | Radial diffusion ∂Cp/∂t = D (1/r) ∂/∂r (r ∂Cp/∂r) in the wall, equilibrium Cp = K·Cw at the inner wall, well-mixed water, outer-wall sink. Conservative finite volume, advanced **exactly** in time (matrix exponential via a symmetric eigendecomposition); the mass ledger closes to round-off. | [`src/physics/pipe_wall.py`](src/physics/pipe_wall.py) |
| Histories | Latin-hypercube draws of diffusivity, partition coefficient and exposure duration, each scaled across a grid of exposure concentrations (27,000 scenarios in the default view). The forward model is schedule-aware, because every flush changes later results. | [`src/inference/ensemble.py`](src/inference/ensemble.py) |
| Likelihood | Log-normal error, σ floored at 0.142 (EPA's measured-vs-model scatter); non-detects enter as censored terms. Flags model mismatch (χ², 99.9%), prior-edge hits and low effective sample size. | same |
| Optimizer | Simulates each candidate test's possible results under every plausible history, scores the expected reduction in forecast variance (or exceedance uncertainty, or expected information gain), picks greedily per unit cost, never buys a test worth < 0.001 bits, and reports unspent budget. | [`src/optimization/design.py`](src/optimization/design.py) |

Parameter ranges (K 21–27, D 0.2–6 × 10⁻⁹ cm²/s) and measured pipe geometry (the paper's SI Table S1) come from Haupert et al. 2023; see [`research/paper_parameters.md`](research/paper_parameters.md).

## Results, favourable and unfavourable

| Claim | Result | Evidence type |
|---|---|---|
| Physics implemented correctly | Matches all 10 published EPA model curves, RMS log 0.0004–0.026 | Code verification |
| Predicts held-out lab data | Fitted on days 0–3: RMS log **0.163** vs 0.420 for a decay fit (62 points) | Real lab data, retrospective |
| Live update (default example) | Revealing EPA's measured day 20 (5.05 mg/L) narrows the day-27 forecast from 1.64–5.58 to 2.97–5.01 mg/L | Real measurement, simulated forecast |
| vs back-to-back 72-h sampling | **12 wins, 0 ties, 0 losses** (12 settings, 300 simulated pipes, each scored under 2 decision windows) | Simulated |
| **vs the best fixed schedule, chosen in hindsight** | **1 win, 8 ties, 3 losses**; the adaptive variant does worse (0 / 4 / 8) | Simulated |
| **Independent lab data** (Huang 2018, crude-oil experiment) | **Not reproduced**: 11 of 12 points missed. The tool flags the mismatch from the 3rd sample. | Real lab data, independent |
| **Coverage when the model is wrong** | 90% intervals cover **0.00–0.23** per strategy averaged over settings (at most 0.44 in any one setting), versus 0.84–0.92 when the model is right | Simulated |
| **Where coverage goes when the model is wrong** (one change at a time, default ensemble) | 90% coverage falls from 0.88 (well specified) to **0.27** with flowing use between tests, **0.63** with 2× lab noise, 0.80 with a sealed outer wall, 0.83 with a thicker wall, 0.86 with batch exposure; all five together 0.37. At the stated 50% level the intervals cover 0.09 (flowing) and 0.08 (all five). A 7-structure mixture (engine option, not the app default) gives 0.90 (well specified), 0.88 (flowing) and 0.60 (all five), but does not fix the noise case (0.63). | Simulated |
| **Noise-scale option** (L19; checkbox in Custom investigation, off by default) | 90% coverage, option off → on with the updated leave-one-out estimator: control 0.88 → 0.90 (width 0.354 → 0.420), 2× lab noise 0.63 → **0.85** (width 0.348 → 0.677; 22 gained, 0 lost), all five changes 0.37 → 0.78; with the flow-ramp mixture also on: all five changes 0.76 → 0.80, and 300×90 flow-ramp + adaptive noise 0.82 → 0.88, control 0.92 → 0.93. With all noise-relevant options on (ramp 900×270 + larger ensemble + adaptive): noise 0.81 → 0.87, control 0.93 → 0.93 (6 gained, 0 lost noise; width 0.648 → 0.812 noise, 0.444 → 0.535 control; abs error 0.183 → 0.191). The old in-sample residual SD averaged 0.259 against true 0.30 and 67% of truths were below 0.30; the leave-one-out correction removes that downward bias, but with six results and about five residual degrees of freedom the noise case is still below 0.90 and intervals are 20–28% wider in noise / 11–22% wider in control. When on, the same sigma scores the next-test plan: the plan changes in 7% of control truths, 43% of 2× noise truths and 73% of flowing-use truths, shifts to shorter 8-h tests and uses more of the budget. After carrying out the plan the control 90% interval covers 0.84 (off) / 0.85 (on) vs the stated 0.90 (2× noise 0.56 → 0.76; flowing 0.37 → 0.74); the option does not lower the control case. A follow-up with 500 control truths (flag off) gives 0.890 with the planned flushes only → 0.856 with their results; the drop is mostly the resolution of the fixed 300×90 ensemble (900×270 on the same data: 0.874), not the target, the expected-variance objective, one-test-only plans (0.895) or the 8-h tests ([details](results/plan_control_drop.md)). The noise follow-up split the error (raw errors Gaussian, no per-test scale change; the scale estimate was the problem) and tested per-test scales, a sigma grid and Student-t df=3; the last two and per-test scales did not beat the kept leave-one-out scale without extra width ([details](results/noise_case_study.md)). The experimental Student-t flag stays engine-only. | Simulated |
| **Larger-ensemble option** (Custom investigation checkbox, off by default) | Uses a 900×270 history ensemble (243,000 scenarios) instead of 300×90 (27,000) for the forecast, plan and diagnostics. 90% coverage, option off → on (100 truths per case, simulated): control 0.88 → 0.91, batch exposure 0.86 → 0.90, thicker wall 0.83 → 0.86, sealed outer wall 0.80 → 0.81, 2× lab noise 0.63 → 0.63, flowing use 0.27 → 0.38, all five changes 0.37 → 0.38; intervals 1.3–13.9% wider (32 gained, 9 lost overall). With the noise-scale option also on (on → both): control 0.89 → 0.91, 2× noise 0.78 → 0.79, flowing use 0.70 → 0.72, all five 0.77 → 0.77 (11 gained, 2 lost overall). Forecast-only call 32.8 → 243.2 ms; with the plan 285 → 510 ms. | Simulated |
| **Flowing-use option** (Custom investigation checkbox, off by default) | The flowing-use truth has clean water flowing between tests while the default model assumes stagnant gaps. Cause: wrong profile shape. 90% coverage 0.27 (300×90; 0.38 with 900×270), width 0.225 vs 0.80 implied by the errors, abs error 0.204; errors are both off-centre (re-centred coverage 0.23) and too narrow (width-only coverage 0.28), mismatch flag 55%. With the correct shape assumed (oracle), coverage is 0.91 and width 0.435. The kept fix is an equal-weight three-structure mixture (stagnant gaps, full-gap flow, unknown flowing fraction f~U(0,1) of each gap, estimated from data). 90% coverage, option off → on (flowing use / stagnant control): 300×90 0.27 → 0.90 / 0.88 → 0.90; 900×270 0.38 → 0.91 / 0.91 → 0.91; with adaptive sigma on: 0.70 → 0.90 (300×90), 0.72 → 0.91 (900×270); control width +6% (300×90). Flow that stops or starts part-way through each gap: 0.86 / 0.93; a flow that ramps up over time still fails (0.46 vs 0.34 default). | Simulated |
| **Flow-ramp option** (Custom investigation checkbox, off by default) | Adds a steady rising ramp as a fourth structure to the flow mixture (new opt-in setting `flow_ramp`, default false; if both flow options are ticked the four-structure mixture is used). The ramp structure gets prior weight 1/2 and the other three 1/6 each; an equal-weight four-structure mixture under-covered the medium ramp (0.82/0.84). 90% coverage, default → ramp option (100 truths, seed 20261212, adaptive sigma off): shallow ramp 0.55 → 0.92 (300×90), 0.56 → 0.95 (900×270); medium ramp (the previous `flow_ramp`) 0.34 → 0.86, 0.37 → 0.85; steep ramp 0.33 → 0.89, 0.36 → 0.93. Stagnant control 0.88 → 0.91 (flow option 0.90) and 0.91 → 0.92 (flow option 0.91); adaptive sigma on gives 0.86–0.95 on ramps and control 0.92–0.93. Width and absolute error rise with the four-way split (control width 0.35 → 0.41 at 300×90; abs error 0.09 → 0.11); steady flow 0.27 → 0.87 (300×90) / 0.38 → 0.90 (900×270), slightly below the current flow option (0.90 / 0.91); all-five mismatch 0.37 → 0.64 / 0.38 → 0.67 (flow option 0.66 / 0.69). Ramp means the flowing fraction of each gap rises by a constant step across gaps; a falling ramp or a ramp outside start 0–0.3, step 0.05–0.28 is not covered. | Simulated |
| **Thin or thick pipe wall** (outside the fixed model set) | A continuous wall-thickness member raises 90% coverage from 0.67 to 0.90 at half the measured wall, and from 0.43 to 0.77 at a third of it; unchanged at 0.90 for 2.5× the wall, with intervals ~20% wider | Simulated |
| **Uncertain-wall option** (Custom investigation, one ensemble) | Option on vs off: 90% coverage 0.50 → 1.00 at half the measured wall, 0.40 → 0.93 at a third, 0.90 → 0.87 at 2.5× (control at the nominal wall 0.90 → 0.93); intervals 1.5–1.8× wider. The wall thickness itself is **not** identified: for example at half the wall the 90% wall interval averages 0.32–2.01. This is a different ensemble from the row above. | Simulated |

**In short:** the physics is implemented correctly and predicts EPA's own lab data well. It does not transfer to an independent lab's crude-oil experiment. The optimizer picks a competitive schedule without knowing in advance which fixed schedule is best, but it **does not beat the best fixed schedule**. When the physics is wrong, intervals under-cover, most of all when water flows between tests, and the mismatch warning is an imperfect safeguard. Details: [`results/benchmark_v2_analysis.md`](results/benchmark_v2_analysis.md), [`results/mismatch_coverage.md`](results/mismatch_coverage.md), [`results/noise_case_study.md`](results/noise_case_study.md), [`results/noise_scale_study.md`](results/noise_scale_study.md), [`results/epa_validation_audit.md`](results/epa_validation_audit.md), [`results/independent_huang2018.md`](results/independent_huang2018.md), [`submission/limitations_register.md`](submission/limitations_register.md).

<a href="https://pipememory.vercel.app/app"><img src="docs/media/reveal-update.jpg" alt="Revealing EPA's measured day-20 value (5.05 mg/L) narrows the day-27 forecast from 1.64–5.58 to 2.97–5.01 mg/L and moves the top-ranked next analysis from day 20 to day 24." width="100%"></a>

<sub>A real measurement changes the plan: after EPA's measured day-20 value is revealed, the histories are re-weighted and the top-ranked next analysis moves from day 20 to day 24, computed live by the backend.</sub>

## Use it with your own laboratory data

The app has three modes: **EPA lab evidence** (real public lab data), **Field scenario** (a labelled simulated site) and **Custom investigation**, where you enter your own pipe and lab results.

- **Inputs:** HDPE or PEX pipe dimensions (inner radius and wall, in cm), one row per flush (day, stagnation hours, result, detection limit, sampled or not) typed in or imported from a CSV ([template](https://pipememory.vercel.app/api/custom/template.csv)), units µg/L or mg/L, a forecast day and a lab budget. A checkbox can treat the wall thickness as uncertain: it is then drawn log-uniformly from 0.8× to 1.25× the entered value (off by default). In a simulated check with this clamp, 90% forecast coverage stayed close to the fixed-wall baseline (half wall 0.50 → 0.53, third wall 0.40 → 0.40, 2.5× wall 0.90 → 0.87, nominal control 0.90 → 0.90) with essentially unchanged intervals; walls outside 0.8–1.25× of the entered value are not covered ([details](results/wall_uncertainty_option_0.80-1.25.md)). A second checkbox can estimate the lab noise level from the results (off by default, experimental): the fit compares each detected result with a prediction that leaves that result out (leave-one-out residuals), raises sigma when those residuals are larger than the assumed 0.15 and fits again; the same sigma is used to plan the next tests. In a simulated check this raised 90% coverage at 2× lab noise from 0.63 to 0.85 (0.82 → 0.88 with the flow-ramp mixture on) and at all five changes from 0.37 to 0.78 (0.76 → 0.80 with the flow-ramp mixture on); the control case rose from 0.88 to 0.90 with 19% wider intervals ([details](results/noise_case_study.md); earlier in-sample version: [details](results/adaptive_sigma_option.md)). A third checkbox uses a larger history ensemble (900×270 instead of 300×90; off by default): slower (about 0.6 s to build and 66 ms per refit) and better calibrated; in the simulated check 90% coverage rose from 0.88 to 0.91 in the control case and from 0.27 to 0.38 with flowing use, with intervals 1.3–13.9% wider ([details](results/large_ensemble_option.md)). A fourth checkbox allows flowing use between tests (off by default, experimental): an equal-weight mixture of stagnant gaps, clean-water flow for the whole gap, and an unknown flowing fraction of each gap estimated from your results. In the simulated check this raised 90% coverage for flowing use from 0.27 to 0.90 (control 0.88 → 0.90) at 300×90, with the control interval about 6% wider; a flow that ramps over time still fails (0.46) ([details](results/flow_case_study.md)).
- **Outputs:** competing histories, a rebound forecast with an interval for a 72-h stagnation starting on your forecast day, a budgeted plan of next tests, and a downloadable plan. Your values are labelled as your measurements; everything computed from them is simulated model output.
- **Guardrails:** the analysis runs only after you confirm the complete flush and sampling history. It rejects non-polyethylene pipe, impossible dimensions, overlapping tests, missing detection limits and concentrations above benzene's solubility; non-detects are censored, never zero. It warns when the pipe is outside the measured lab range, when no modelled history fits (model mismatch) and when the horizon is long.
- **Not validated in the field.** The diffusivity and partition coefficient are drawn from EPA's lab pipes, not measured for your line, and the physics assumes stagnant water between flushes unless the flowing-use option is ticked (which is outside the validated conditions and still under-covers a flow that ramps over time). Under model mismatch our simulated benchmark's intervals usually miss the truth (see above). Results from your data are a model-based aid to choosing tests, not an assessment of your water.

## Run it yourself

```bash
git clone https://github.com/SahilGBhuva/pipememory.git && cd pipememory
python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m uvicorn app:app --port 8010      # open http://localhost:8010
.venv/bin/python -m pytest -q                        # 308 passed, 2 xfailed
```

- **Try:** the landing page at `/`, the instrument at `/app` (three modes, including Custom investigation), the guided tour at `/app?tour`, the 115-second walkthrough at `/app?cinema`.
- **Reproduce the evidence** (deterministic, fixed seeds): `scripts/table_s1_geometry_check.py`, `scripts/audit_epa_validation.py`, `scripts/history_ambiguity.py`, `scripts/independent_huang2018.py`, `scripts/continuous_wall.py`, `scripts/wall_uncertainty_option.py`, `scripts/mismatch_coverage.py`, `scripts/noise_scale_study.py`, `scripts/adaptive_sigma_option.py`, `scripts/plan_control_drop.py`, `scripts/large_ensemble_option.py`, `scripts/flow_case_study.py`, and `scripts/run_benchmark.py` followed by `scripts/analyze_benchmark_v2.py`.
- **Tests** cover physics (mass balance, convergence, equilibrium, zero contamination), inference, optimizer feasibility and budget, EPA validation, API input validation, and the custom mode (CSV parsing, units, geometry, non-detects, forecast day, rejected inputs, export). The 2 strict xfails document known limitations.

```
src/physics/        wall diffusion and partitioning solver (exact in time)
src/inference/      history ensemble, censored likelihood, diagnostics
src/optimization/   budgeted test design and the baselines
src/validation/     EPA reproduction and the simulation benchmark
webapp/service.py   API logic over the engine;  app.py: FastAPI routes and input limits
web/                static front end (landing page, instrument, walkthrough; three.js, d3)
scripts/ results/ research/ submission/ tests/ data/raw/ (EPA dataset, public domain)
```

The public app runs on Vercel's free tier as one Python function. Inputs are bounded and validated; there is no login, database or tracking.

## Limitations and safety

> **PIPEMEMORY does not certify water as safe, does not recommend lifting advisories, and does not replace required regulatory sampling. A non-detect is not proof of absence.** It is a research prototype and decision-support aid; real decisions require qualified engineers, laboratories and regulators.

- **Scope:** benzene only (not all wildfire contaminants), polyethylene pipe only, **stagnant** water between flushes (the condition the physics was validated for; the opt-in flowing-use option is outside it); no flowing networks or damaged pipe.
- **Evidence:** lab-scale and simulated only; **no field validation**, including for results computed from data entered in Custom investigation. The physics did not transfer to an independent lab dataset.
- **Identifiability:** exposure history is generally not identifiable, so the app shows competing histories rather than one answer.
- **Benchmark:** the same model generates the simulated truths and does the inference, mitigated but not removed by the model-mismatch regimes.
- Full register (L1–L21): [`submission/limitations_register.md`](submission/limitations_register.md).

## Sources

- **Haupert et al. 2023**, *Benzene Diffusion and Partitioning in Contaminated Drinking Water Pipes under Stagnant Conditions*, ACS ES&T Water. [doi:10.1021/acsestwater.3c00040](https://doi.org/10.1021/acsestwater.3c00040) · [full text (PMC10569255)](https://pmc.ncbi.nlm.nih.gov/articles/PMC10569255/). Cited, not redistributed.
- **US EPA dataset**, *Sorption modeling data for benzene in polyethylene pipe* (public domain). [doi:10.23719/1528322](https://doi.org/10.23719/1528322) · [catalog](https://catalog.data.gov/dataset/sorption-modeling-data-for-benzene-in-polyethylene-pipe)
- **Draper et al. 2022**, *Organic chemical contaminants in water system infrastructure following wildfire*, ACS ES&T Water. [doi:10.1021/acsestwater.1c00401](https://doi.org/10.1021/acsestwater.1c00401) · [PMC9135032](https://pmc.ncbi.nlm.nih.gov/articles/PMC9135032/)
- **US EPA 2021**, *Addressing contamination of drinking water distribution systems from volatile organic compounds after wildfires* (EPA 817-F-21-011). [PDF](https://www.epa.gov/system/files/documents/2021-09/addressing-contamination-of-drinking-water-distribution-systems-from-volatile-organic-compounds-after-wildfires_508.pdf)
- **California State Water Resources Control Board 2025**, *Safe Drinking Water Plan*. [PDF](https://www.waterboards.ca.gov/drinking_water/safedrinkingwaterplan/docs/final-2025-sdwp.pdf)
- **ASCE 2021**, *Response team investigates wildfire damage to buried drinking water infrastructure*. [article](https://www.asce.org/publications-and-news/civil-engineering-source/civil-engineering-magazine/issues/magazine-issue/article/2021/01/response-team-investigates-wildfire-damage-to-buried-drinking-water-infrastructure/)
- Prior art: [Water-APT (PMC10581403)](https://pmc.ncbi.nlm.nih.gov/articles/PMC10581403/) · [Schmidt et al. 2022](https://consbio.org/publications/predicting-conditional-maximum-contaminant-level-exceedance-probabilities-for-drinking-water-after-wildfires-with-bayesian-regularized-network-ensembles/) · [Rodriguez et al. 2021 (PMC9628260)](https://pmc.ncbi.nlm.nih.gov/articles/PMC9628260/)
- Complete reference list: [`submission/references.md`](submission/references.md)

## Authorship, AI assistance and credits

**Project lead (Sahil):** chose the problem from several candidate ideas; set the research direction and the scientific and safety rules the project follows (no fabricated numbers, labelled evidence, non-detects as censored, no safety certification); reviewed the validation and benchmark results, including the unfavourable ones; made the product and design decisions; directed the website, demo and submission materials; and approved every merge and deployment.

**AI assistance:** Claude Code (Anthropic) did the implementation under the lead's direction: code, simulations, literature searches (including recovering the measured pipe geometry from the paper's supplementary Table S1) and production.

Every reported number comes from a committed, deterministic script, and many commits record Claude as co-author.

**Credits:** website photograph [*Paradise after the Camp Fire, July 2019*](https://commons.wikimedia.org/wiki/File:Paradise_after_the_Camp_Fire,_July_2019-7436.jpg) by Frank Schulenburg, [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/), resized and cropped ([`web/img/CREDITS.md`](web/img/CREDITS.md)); README images are screenshots of the app. Built with NumPy, SciPy, FastAPI, Pydantic, three.js and d3; fonts Newsreader, Geist and Geist Mono.

**Video credits** ([demo video](https://youtu.be/3LYf3KbB3Dw); full register: [`video/footage/REGISTER.md`](video/footage/REGISTER.md)):
- Aerial footage and helicopter audio: *Camp Fire aerial footage, Nov. 16, 2018*, Senior Airman Crystal Housman, U.S. Air National Guard (California); public domain ([Commons copy of DVIDS 641200](https://commons.wikimedia.org/wiki/File:DOD_106225831.webm)). The appearance of U.S. Department of War (DoW) visual information does not imply or constitute DoW endorsement.
- Photographs of Paradise by Frank Schulenburg ([7436](https://commons.wikimedia.org/wiki/File:Paradise_after_the_Camp_Fire,_July_2019-7436.jpg), [7438](https://commons.wikimedia.org/wiki/File:Paradise_after_the_Camp_Fire,_July_2019-7438.jpg)), [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/); resized, cropped, animated, darkened, text added.
- Tap-sampling photograph: Paul Bradley, U.S. Geological Survey ([source](https://www.usgs.gov/media/images/water-sampling-pfas)); public domain.
- Laboratory data: U.S. EPA, [doi:10.23719/1528322](https://doi.org/10.23719/1528322) (public domain).
- Music, sound, 3D renders, graphics and captions were generated by this project's own code (`video/`); no stock music or samples. Narration: Sahil's own voice. Fonts: Instrument Serif, Geist and Geist Mono (SIL OFL 1.1).

## Submission package

| | |
|---|---|
| [`submission/SUBMISSION.md`](submission/SUBMISSION.md) | Index, with the source of every number |
| [`submission/project_description.md`](submission/project_description.md) | Project description (≤ 2,000 characters) and theme connection |
| [`submission/neglectedness_audit.md`](submission/neglectedness_audit.md) | Source-linked comparison with existing work |
| [`submission/judge_qa.md`](submission/judge_qa.md) | The 15 toughest judge questions, answered |
| [`submission/limitations_register.md`](submission/limitations_register.md) | Limitations and unfavourable results |
| [`submission/competition_case.md`](submission/competition_case.md) | The fuller evidence case |
