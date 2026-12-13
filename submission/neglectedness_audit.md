# PIPEMEMORY: final adversarial neglectedness audit and background research

Validation stream, 2026-12-12. This supersedes the novelty wording in earlier notes. It extends `research/competitor_matrix.md` and `research/competitor_update_2026-12-12.md`.

**Method.** Each source named in the brief was read in full, except where noted. Three research agents worked in parallel. I then re-checked every decisive claim myself in the browser:
- Rodriguez 2021 abstract, S_max and binary measurements
- Schmidt 2022 abstract
- Draper 2022: "2,200 μg/L", Jan 31 2019, HDPE, "11 weeks"
- the California 2025 Safe Drinking Water Plan, p. 98

The goal was to find overlap, not to confirm novelty.

**Legend:** **Y** = does it; **P** = partially or a different quantity; **N** = does not; **?** = could not verify.

---

## 1. The precise question

> Does any existing implementation combine **(1)** inference of an unknown pipe exposure history, **(2)** censored laboratory measurements, **(3)** transient benzene diffusion in the pipe wall, **(4)** probabilistic rebound forecasts and **(5)** budget-constrained sampling design?

**Answer: none that we could find.** No source we read or found combines all five. No source combines (3) with any of (1), (2), (4) or (5) in a probabilistic way.

But **every component exists separately**, and several pairs already exist:
- **(3) with a deterministic rebound and flushing prediction from one sample** exists in EPA ORD's slides (Magnuson & Haupert).
- **(1) with (5)** exists for flowing networks: a scenario ensemble with Bayesian updates and an explicit cap on samples per cycle (Rodriguez et al. 2021).
- **Probabilistic post-wildfire benzene exceedance** exists as a spatial map (Schmidt et al. 2022, Wildfire Vulnerability Explorer).

So PIPEMEMORY's novelty is the **integration**, applied to one service line over time. It is not any single method.

Search limits are listed in §6. The largest residual risk is the paywalled WRF 5106 report.

---

## 2. Source-linked comparison matrix

| # | Source | (1) Unknown-history inference | (2) Censored lab data | (3) Transient wall diffusion | (4) Probabilistic rebound | (5) Budgeted sampling design | Open code | Post-wildfire |
|---|---|---|---|---|---|---|---|---|
| 1 | **Haupert et al. 2023**, *ACS ES&T Water*, [doi:10.1021/acsestwater.3c00040](https://doi.org/10.1021/acsestwater.3c00040), [PMC10569255](https://pmc.ncbi.nlm.nih.gov/articles/PMC10569255/) | N (history known in the lab; "uncertain contamination history" named as future work) | N (fits measured values) | **Y** (the source of our physics; stagnant water only) | N (deterministic curves) | N | N (script "available upon request") | Y (motivation) |
| 2 | **EPA ORD, Magnuson & Haupert**, decision-support slides (c. 2021–22), [cfpub download 543905](https://cfpub.epa.gov/si/si_public_file_download.cfm?p_download_id=543905&Lab=CESER) | P (says the contamination concentrations are "unlikely to have been measured", but assumes a known contact duration) | N | **Y** | **P (deterministic)**: one stagnation sample predicts flushing time and a 72 h concentration | N (no choice of tests, no budget) | N | **Y** |
| 3 | **EPA Water-APT**: Haupert, McDonnell, Martel, Miles, Magnuson 2021, *J. Hazard. Mater. Adv.* 3:100013, [doi:10.1016/j.hazadv.2021.100013](https://doi.org/10.1016/j.hazadv.2021.100013), [PMC10581403](https://pmc.ncbi.nlm.nih.gov/articles/PMC10581403/) | N (mechanism "is still unknown") | N | P (qualitative only: polyethylene adds "intermittent flushing" as an option) | N | N (AHP ranking of *remediation technologies*; sampling is not a decision) | P (free Excel tool) | **Y** |
| 4 | **Wildfire Vulnerability Explorer**, [wildfirevulnerability.eemsonline.org](https://wildfirevulnerability.eemsonline.org/), built on **Schmidt, Ellsworth, Tilt, Gough 2022**, *Machine Learning with Applications* ([CBI page](https://consbio.org/publications/predicting-conditional-maximum-contaminant-level-exceedance-probabilities-for-drinking-water-after-wildfires-with-bayesian-regularized-network-ensembles/)) | N | N (binary exceedance labels) | N (no pipe physics) | **P (different quantity)**: probability of exceeding the benzene MCL by *location*, 30 m grid, Paradise and Santa Rosa, accuracy 83–88% | N (could guide *where* to sample) | P (public web map) | **Y** |
| 5 | **Hart et al. 2019**, *J. Water Resour. Plann. Manage.* 145(1), [doi:10.1061/(ASCE)WR.1943-5452.0001005](https://doi.org/10.1061/(ASCE)WR.1943-5452.0001005), [PMC6733274](https://pmc.ncbi.nlm.nih.gov/articles/PMC6733274/) | P (ensemble over injection amount, duration and timing, filtered by sample rejection) | N (binary at 0.01 mg/L) | N (bulk decay only) | P (probabilistic *spatial* extent) | N (random locations; optimization only suggested) | P (WNTR is open) | N |
| 6 | **Rodriguez et al. 2021**, *J. Infrastruct. Syst.* 27(3):04021026, [doi:10.1061/(ASCE)IS.1943-555X.0000628](https://doi.org/10.1061/(ASCE)IS.1943-555X.0000628), [PMC9628260](https://pmc.ncbi.nlm.nih.gov/articles/PMC9628260/) | **Y (network version)**: Bayesian updates of scenario probabilities over injection amount and duration | N ("binary measurement information (i.e., yes/no)") | N | P (scenario probabilities; extent, not rebound) | **Y**: MILP sampling-location design with "S_max … maximum number of samples" per cycle, sequential | P (Pyomo/WST) | N |
| 7 | **Wang & Harrison 2013** (cited in Rodriguez 2021) | Y (Bayesian scenario updates) | N | N | P | P (entropy-maximizing, one location per cycle; no budget) | ? | N |
| 8 | **WRF 5106 / Purdue CONOPS "playbook"** (Whelton et al. 2024–25), [Purdue PDF](https://engineering.purdue.edu/PlumbingSafety/resources/Wildfire-CONOPS-Plan-2024.pdf), [WRF](https://waterrf.org/node/3346996) | N in public descriptions | ? | P (cites the EPA forward model) | N | N (procedural, fixed 72 h stagnation, repeated sampling) | N | **Y** |
| 9 | **EPA 2021 wildfire VOC guide** (817-F-21-011), [PDF](https://www.epa.gov/system/files/documents/2021-09/addressing-contamination-of-drinking-water-distribution-systems-from-volatile-organic-compounds-after-wildfires_508.pdf) | N | N | qualitative | N | N (lists 8/24/48/72 h, no rule for choosing) | N | **Y** |
| 10 | **CA 2025 Safe Drinking Water Plan** (SWRCB, adopted Dec 2 2025), [PDF](https://www.waterboards.ca.gov/drinking_water/safedrinkingwaterplan/docs/final-2025-sdwp.pdf) | N | N | N (names "release of VOCs from heated plastic"; no wall physics) | N | N (none of its 78 recommendations is about post-fire VOC sampling) | — | **Y** (problem statement) |
| 11 | **McLatchy, Whelton et al. 2026**, Maui sampling, [PMC12910593](https://pmc.ncbi.nlm.nih.gov/articles/PMC12910593) | N | N | N | N | P (GIS prioritisation of *which properties*) | **Y** | Y |
| 12 | **KWR pipepermcalc** (PyPI/GitHub) | N | N | P (soil-to-pipe permeation, fixed 8 h stagnation) | N | N | **Y** | N |
| 13 | **WNTR / EPANET-MSX / Chama / CANARY** (EPA–Sandia) | N | N | N (no wall reservoir) | N | P (Chama: sensor *placement*, not temporal or lab design) | **Y** | N |
| 14 | **Generic sequential BOED**, e.g. Shen & Huan 2021, [arXiv:2110.15335](https://arxiv.org/abs/2110.15335); groundwater value-of-information studies (USGS, OSTI) | Y (source inversion) | N | N (advection–diffusion transport, not a wall reservoir) | Y | **Y** (non-greedy sequential; cost-versus-value) | ? | N |
| **—** | **PIPEMEMORY** | **Y** (posterior over C_exp, T_exp, D, K, plus a structural ensemble) | **Y** (left-censored likelihood) | **Y** (EPA physics, measured Table S1 geometry) | **Y** (posterior-predictive intervals and P(exceed)) | **Y** (greedy EIG / variance reduction over stagnation tests under a lab budget) | **Y** | **Y** |

---

## 3. Strongest counterarguments to our novelty, and our honest replies

1. **"EPA already links pipe-wall physics to post-wildfire decisions."**
   - **True** (rows 1–3). EPA ORD's slides predict flushing duration and a 72 h concentration from one stagnation sample.
   - **Reply.** Their prediction assumes a known contact duration and one parameter set, with no likelihood, nondetects, uncertainty or test selection.
   - **Concession.** We add a statistical and decision layer on EPA's physics. The physics-to-decision idea is EPA's.

2. **"Budgeted, adaptive, uncertainty-aware sampling for contamination with unknown history is published."**
   - **True** for flowing networks (Rodriguez 2021, Wang & Harrison 2013), and in generic BOED and groundwater value-of-information work.
   - **Reply.** Those works choose *locations*, use *binary* detections and have no hidden wall reservoir or rebound. We choose *stagnation times and durations* using concentrations with censoring.
   - **Concession.** Methodologically our greedy EIG is *less* sophisticated than non-greedy sequential BOED. We claim novelty of application and integration, not of method.

3. **"A probabilistic post-wildfire benzene exceedance tool already exists."**
   - **True** (Schmidt 2022, Wildfire Vulnerability Explorer).
   - **Reply.** It is a static spatial screening map. It has no time dimension, no physics and no updating from a line's lab results.
   - **Complementary use.** The map suggests *which lines* to investigate; PIPEMEMORY suggests *when to sample them and what the results imply*.
   - **We must not say** "first probabilistic post-wildfire benzene tool".

4. **"Practitioners already have a protocol; a model adds nothing."**
   - The WRF/Purdue playbook was used by LADWP in 2025, with 482 samples at 72 h stagnation.
   - **Reply.** The protocol fixes the stagnation time and repeats sampling. We found no public quantitative rule for choosing tests.
   - **Concession.** We have no evidence that utilities want a model, and we did not contact any (a hackathon constraint).

5. **"Your physics does not even transfer."**
   - **True and important.** On an independent lab dataset (Huang 2018, crude-oil water), the EPA physics with EPA parameters missed 11 of 12 points (`results/independent_huang2018.md`).
   - **Reply.** The tool flags model mismatch from the 3rd sample and marks 1–2-sample forecasts provisional. But tractability beyond EPA-like conditions is unproven.

6. **"Integration is not innovation."**
   - **Reply.** The judging criterion is a *missing capability*. We show the combination is absent and that each piece changes the answer. For example, the same first result gives a 1.7–2.6× different day-57 rebound across published parameter sets (`results/history_ambiguity.md`).
   - **Concession.** That is an engineering contribution, not a scientific discovery.

7. **"The WRF 5106 report may already do this."** It is subscriber-only and unread. Public descriptions and slides show only procedural guidance and the EPA forward model, but we cannot exclude it.

---

## 4. Field facts, verified

**Primary source: Draper et al. 2022.** Draper WM, Li N, Solomon GM, Heaney YC, Crenshaw RB, Hinrichs RL, Chandrasena REP. "Organic Chemical Contaminants in Water System Infrastructure Following Wildfire." *ACS ES&T Water* 2022. [doi:10.1021/acsestwater.1c00401](https://doi.org/10.1021/acsestwater.1c00401), [PMC9135032](https://pmc.ncbi.nlm.nih.gov/articles/PMC9135032/). Read directly.
- **Value:** "benzene (2,200 μg/L)" in Results; 2200 in Table 1.
- **Sample:** a service line constructed of **HDPE** on both sides of the meter. The house had burned to the ground.
- **Date and timing:** collected **Jan 31, 2019**. The Camp Fire ignited Nov 8, 2018, so this is **84 days (12.0 weeks)** after ignition. The paper itself says "11 weeks after the fire".
- **History:** the line had been dewatered for 6–8 weeks, then went through two flush/stagnate/test cycles before the sample.
- **Status:** Draper calls it the highest benzene reported in a drinking-water-system sample after the fire. It was a research sample, not a compliance result.
- **Same paper:** 923 µg/L about 9 weeks after the fire.

**Related figures:**
- **Proctor et al. 2020** (*AWWA Water Science* 2(4):e1183, [doi:10.1002/aws2.1183](https://doi.org/10.1002/aws2.1183)), abstract: "> 2,217 µg/L" for the Camp Fire and 40,000 µg/L for the Tubbs Fire.
  - The 2,217 is very likely the same Jan 31 sample as Draper's, but this is not proven.
  - The utility's own data maximum is 923 µg/L (Solomon et al. 2021, Table 1, [PMC8370107](https://pmc.ncbi.nlm.nih.gov/articles/PMC8370107/)).
  - "2217" also appears in Solomon 2021 as a *sample count*. Do not confuse the two.
  - The 40,000 µg/L figure is verified only as printed in Proctor's abstract. Its sample type and date are unverified.

**Benzene limits (distinguish them every time):**

| Standard | Value | Authority |
|---|---|---|
| **Federal MCL** | **5 µg/L** (0.005 mg/L) | 40 CFR 141.61(a), [LII](https://www.law.cornell.edu/cfr/text/40/141.61) |
| Federal MCLG | **0** | 40 CFR 141.50(a), [LII](https://www.law.cornell.edu/cfr/text/40/141.50) |
| **California MCL** | **1 µg/L** (0.001 mg/L) | 22 CCR §64444, Table 64444-A, [LII](https://www.law.cornell.edu/regulations/california/22-CCR-64444) |
| California PHG | 0.15 µg/L | SWRCB GAMA fact sheet, [PDF](https://waterboards.ca.gov/water_issues/programs/gama/docs/coc_benzene.pdf). The 2001 date is from a snippet only; OEHHA's page was not readable. |

The CA plan (p. 98) states both MCLs explicitly.

**Ratios for Draper's 2,200 µg/L:** **440× the federal MCL** and **2,200× the California MCL**. Draper's own "×-the-MCL" comparison was not checked against a specific MCL.

**Fix for the narration and description.** "Eleven weeks after California's Camp Fire, one plastic water line *still* measured twenty-two hundred parts per billion…" should become:

> "About eleven weeks after California's Camp Fire, water from one plastic service line measured twenty-two hundred parts per billion of benzene. The federal limit is five; California's is one."

Drop "still": the line was dry, then refilled, flushed and stagnated, so the contamination was not continuously present. Cite Draper et al. 2022 on screen.

---

## 5. Background research submission (ready to paste)

**Importance.**
- **The problem.** After wildfires in wildland–urban areas, benzene and other VOCs contaminate drinking-water distribution systems, mostly in small-diameter service lines. Sources:
  - CA 2025 Safe Drinking Water Plan, p. 98: "most VOC detections were found in small-diameter service laterals".
  - Benzene is a known human carcinogen (federal MCLG 0).
  - Federal MCL 5 µg/L; California MCL 1 µg/L.
- **Measured examples:**
  - Camp Fire: 2,200 µg/L in an HDPE service line, about 11 weeks after the fire (Draper et al. 2022).
  - Tubbs Fire: 40,000 µg/L (Proctor et al. 2020).
  - Los Angeles 2025: up to 440 µg/L in a small system, per Whelton slides.
- **The trend.** California's plan says this contamination "is expected to occur routinely". It describes remediation taking "weeks to several months", repeated testing, and strain on lab capacity (pp. 98, 173).
- **Why it lingers.** Plastic pipe walls absorb benzene and release it back after flushing (Haupert et al. 2023; Metz et al. 2026). So a clean post-flush sample can miss rebound after stagnation.
- **What remains unknown.** Investigators do not know a line's exposure history. Our simulations show that histories consistent with the same first result can give 1.7–2.6× different rebound across published parameter sets [SIMULATED].
- **What we do not claim.** This is a research prototype for benzene in polyethylene under stagnant conditions. We claim no health outcomes, do not certify water as safe, and do not replace required testing.

**Neglectedness.**
- **What exists:**
  - **Physics:** EPA ORD's (Haupert et al. 2023), with code only on request.
  - **Deterministic predictions:** flushing time and 72 h concentration from one sample (EPA ORD slides).
  - **Remediation choice:** technology ranking (EPA Water-APT).
  - **Spatial risk:** probabilistic exceedance maps (Schmidt et al. 2022).
  - **Field protocols:** fixed 72 h stagnation (EPA 2021, Oregon OHA, WRF/Purdue playbook).
  - **Network sampling design:** budgeted, Bayesian *location* design in flowing networks with binary detections (Hart et al. 2019; Rodriguez et al. 2021).
- **What is missing.** We found no implementation, open or closed, that combines:
  - uncertain-history inference for a single pipe,
  - a censored likelihood for nondetects,
  - transient wall diffusion,
  - probabilistic rebound forecasts, and
  - budget-constrained choice of *which stagnation tests* to send to the lab.

  The 2025 California plan names the problem but none of its 78 recommendations addresses this.
- **Our contribution** is that integration as open code: a statistical decision layer on EPA's physics, not new physics or new design theory.
- **Limits of the search:**
  - WRF 5106's full report is paywalled and unread.
  - Some full texts returned 403.
  - We contacted no practitioners.

**Tractability.**
- **What works:**
  - The engine runs in seconds on a laptop.
  - It reproduces all 10 of EPA's published model curves to within 2.6% (code verification, measured pipe geometry).
  - On EPA's lab data it predicts four weeks of held-out extractions with 0.163 RMS log error, leak-free, versus 0.420 for a simple decay fit.
  - Its uncertainty intervals and design are checked against simulated truths, including model mismatch, and a full test suite runs.
- **What is not yet shown:**
  - No field validation (no public field time series exists).
  - EPA physics did **not** reproduce an independent lab dataset (Huang 2018). The tool flags this as model mismatch from the third sample.
  - In simulation (300 simulated pipes, each scored under 2 decision windows, 12 settings), the optimizer beats back-to-back 72 h sampling in 12/12 settings, but against the best fixed schedule chosen in hindsight it wins 1, ties 8, loses 3; the adaptive variant does worse (0/4/8). Under model mismatch, 90% intervals cover only 0.00–0.23 per strategy averaged over settings (at most 0.44 in any single setting) (`results/benchmark_v2_analysis.md`, independently recomputed).
- **Adoption path:** a supplemental planning aid used by engineers alongside required sampling, with lab-validated parameters for more pipe materials.

---

## 6. Could not access or verify

- **WRF 5106 full report:** 403, subscriber-only. This is the main residual risk.
- **Proctor 2020 full text:** Wiley returned 403; abstract only.
- **The source behind 40,000 µg/L.**
- **Water-APT Excel file and supplement.**
- **Schmidt 2022 full text:** abstract plus explorer landing page only.
- **Wong et al. 2010 and Berglund et al. 2020:** not read.
- **OEHHA PHG page:** unreadable to the fetcher.
- **eCFR:** a bot-check page, not bypassed; Cornell LII was used instead.
- **Europe PMC full-text API:** HTTP 500 for one article; PMC was readable.
- **Whether 2,217 and 2,200 are the same sample:** consistent with the evidence, but not proven.
