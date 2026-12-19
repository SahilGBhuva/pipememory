# PIPEMEMORY: competition submission package

Non-Trivial Blind Spot Hackathon, theme "After the headlines". Finalized 2026-12-12.

**Rules for the numbers:**
- Every number traces to a committed, deterministic script, with its file given here.
- Labels: **REAL-LAB** = EPA or independent laboratory measurements. **SIMULATED** = model-generated. **CODE VERIFICATION** = matching published model output.
- **Nothing here is field validation.**

| Component | File |
|---|---|
| **Final form answers, every field, with checklist** | [`FINAL_SUBMISSION.md`](FINAL_SUBMISSION.md) |
| Project description (≤ 2,000 characters) and theme connection | [`project_description.md`](project_description.md) |
| Background research with the source-linked competitor matrix | [`neglectedness_audit.md`](neglectedness_audit.md) |
| Fuller evidence case | [`competition_case.md`](competition_case.md) |
| The 15 toughest judge questions | [`judge_qa.md`](judge_qa.md) |
| Limitations and unfavourable results (L1–L21) | [`limitations_register.md`](limitations_register.md) |
| References | [`references.md`](references.md) |
| Ranked demo numbers and a do-not-say list | [`demo_numbers.md`](demo_numbers.md) |

---

## 1. Theme connection (2 sentences)

Benzene from the Santa Rosa and Paradise fires left the news years ago, but it can stay in plastic pipe walls and return weeks after flushing. Long after the cameras leave, utilities still have to decide which lines to retest and when; PIPEMEMORY helps them choose those lab tests.

## 2. Importance (evidence)

- **The problem is recurring and officially expected to continue.**
  - California's 2025 Safe Drinking Water Plan ([PDF](https://www.waterboards.ca.gov/drinking_water/safedrinkingwaterplan/docs/final-2025-sdwp.pdf), p. 98, adopted Dec 2 2025) says:
    - "most VOC detections were found in small-diameter service laterals";
    - remediation takes "weeks to several months";
    - this contamination "is expected to occur routinely".
  - Page 173 of the plan describes repeated testing and strain on lab capacity.
- **Concentrations are far above the limits.**
  - Camp Fire: **2,200 µg/L** benzene in an HDPE service line, sampled Jan 31 2019, about 11 weeks after the fire (Draper et al. 2022, [PMC9135032](https://pmc.ncbi.nlm.nih.gov/articles/PMC9135032/)).
  - Tubbs Fire: 40,000 µg/L, reported in a copper line (Proctor et al. 2020, [doi:10.1002/aws2.1183](https://doi.org/10.1002/aws2.1183)).
  - Utility-data maximum at Paradise: 923 µg/L (Solomon et al. 2021, [PMC8370107](https://pmc.ncbi.nlm.nih.gov/articles/PMC8370107/)).
- **The limits differ, so always state both:**

  | Standard | Value | Source |
  |---|---|---|
  | Federal MCL | **5 µg/L** | [40 CFR 141.61](https://www.law.cornell.edu/cfr/text/40/141.61) |
  | Federal MCLG | **0** | [40 CFR 141.50](https://www.law.cornell.edu/cfr/text/40/141.50) |
  | California MCL | **1 µg/L** | [22 CCR §64444](https://www.law.cornell.edu/regulations/california/22-CCR-64444) |

  2,200 µg/L is 440× the federal MCL and 2,200× California's.
- **Why the problem lingers.** Polyethylene walls absorb benzene and release it after flushing (Haupert et al. 2023, [PMC10569255](https://pmc.ncbi.nlm.nih.gov/articles/PMC10569255/)). EPA's measured lab curves rise up to 2.7× after a weekend of stagnation [REAL-LAB, `results/demo_scenarios.md`]. So a clean post-flush sample can miss rebound.
- **Why the decision is hard.** A line's exposure history is unknown. Histories consistent with the same first result give 1.7–2.6× different rebound [SIMULATED, `results/history_ambiguity.md`].
- **What we do not claim:** any measured health, cost or time benefit, or the number of lines affected.

## 3. Neglectedness (evidence)

**Answer to the precise question.** We found no implementation that combines all five of the following:
1. inference of an unknown pipe exposure history;
2. censored laboratory measurements;
3. transient benzene diffusion in the pipe wall;
4. probabilistic rebound forecasts;
5. budget-constrained sampling design.

Each component exists somewhere, and several pairs exist. **We do not claim to be first or only.** Full matrix and limits of the search: [`neglectedness_audit.md`](neglectedness_audit.md).

| Source | What it does | What it does not do | Relation to PIPEMEMORY |
|---|---|---|---|
| **EPA diffusion model** (Haupert et al. 2023, [PMC10569255](https://pmc.ncbi.nlm.nih.gov/articles/PMC10569255/)) and EPA ORD slides ([cfpub 543905](https://cfpub.epa.gov/si/si_public_file_download.cfm?p_download_id=543905&Lab=CESER)) | Wall diffusion and partitioning. Deterministic flushing-time and 72 h predictions from one sample, deterministic, for a given contact duration. | No history inference, censoring, uncertainty or test selection. Code "upon request". | **We build on it.** Our physics is EPA's; we add the statistical and decision layer. |
| **EPA Water-APT** (Haupert et al. 2021, [PMC10581403](https://pmc.ncbi.nlm.nih.gov/articles/PMC10581403/)) | Excel AHP tool that ranks *remediation technologies* by weighted criteria. | No concentrations, physics, uncertainty or sampling design. | Complementary: Water-APT chooses the fix, PIPEMEMORY plans the investigation. |
| **Wildfire Vulnerability Explorer** ([site](https://wildfirevulnerability.eemsonline.org/); Schmidt et al. 2022, *Mach. Learn. Appl.*) | Neural-network probability of exceeding the CA benzene MCL on a 30 m map (Paradise, Santa Rosa), plus social vulnerability. | Static and spatial. No pipe physics, no forecast over time, no update from lab results, no test design. | Complementary: the map says *which lines*; PIPEMEMORY says *when to sample them and what the results mean*. |
| **Hart et al. 2019** ([PMC6733274](https://pmc.ncbi.nlm.nih.gov/articles/PMC6733274/)) and **Rodriguez et al. 2021** ([PMC9628260](https://pmc.ncbi.nlm.nih.gov/articles/PMC9628260/)) | Scenario ensembles under unknown injection history. Rodriguez: budgeted (S_max), Bayesian-updated sampling-*location* design. | Flowing networks, binary detections, no wall reservoir or rebound, no choice of stagnation time. | Closest methodological analogue. We apply the idea to one line's stagnation tests, with wall physics and censoring. |
| **Field protocols**: EPA 2021 ([PDF](https://www.epa.gov/system/files/documents/2021-09/addressing-contamination-of-drinking-water-distribution-systems-from-volatile-organic-compounds-after-wildfires_508.pdf)), Oregon OHA, WRF 5106 / Purdue playbook | 8/24/48/72 h stagnation options; fixed 72 h practice; repeated sampling. | No quantitative rule for choosing tests (in public descriptions). | Our baselines. WRF 5106 full report is unread, our largest residual risk. |
| **CA 2025 Safe Drinking Water Plan** | Names the problem and its routine recurrence. | None of its 78 recommendations addresses post-fire VOC sampling design. | Importance evidence. It does not call for our tool. |

**Why it is neglected** (our inference, not proven):
- EPA named uncertain contamination history as future work in 2023.
- We found no follow-up, and no public implementation of the EPA model on GitHub.
- Practice relies on fixed protocols.

## 4. Tractability (evidence, favourable and unfavourable)

| Claim | Result | Label | File |
|---|---|---|---|
| Physics implemented correctly | All 10 published model curves matched, RMS log 0.0004–0.026 (≤ 2.6%) | CODE VERIFICATION | `results/table_s1_geometry_check.md` |
| Predicts held-out lab data | Fit days 0–3: RMS log **0.163** vs 0.420 for a decay fit (n = 62; leak-free) | REAL-LAB, retrospective | `results/epa_validation_audit.md` |
| Intervals on lab data | Plug-in 80/95% intervals cover 0.73/0.92; with parameter uncertainty 0.94/0.97 | REAL-LAB | same |
| **Independent lab data** | **Not reproduced**: 11 of 12 points missed, release over-predicted 3–35×. Mismatch is flagged from the 3rd sample. | REAL-LAB, independent (Huang 2018) | `results/independent_huang2018.md` |
| Optimizer vs back-to-back 72 h | 12 wins / 0 ties / 0 losses (12 settings, 300 simulated pipes) | SIMULATED | `results/benchmark_v2_analysis.md` |
| **Optimizer vs best fixed schedule (hindsight)** | **1 win / 8 ties / 3 losses**; adaptive variant 0 / 4 / 8 | SIMULATED | same; independently recomputed |
| **Coverage under model mismatch** | **0.00–0.23** per strategy averaged over settings, at most 0.44 in any single setting (0.84–0.92 when the model is right) | SIMULATED | `results/benchmark_rows.csv` |
| Optimizer self-assessment | Predicted vs realized error 1.02–1.09 | SIMULATED | `results/fix_verification.md` |
| Speed | ~1 ms per forward curve; 3.1 s mean (20 s max) per optimized plan | measured | `results/benchmark_rows.csv` |

**Honest summary:**
- The physics is correctly implemented and predicts EPA's own lab data well.
- It does not transfer to an independent lab's crude-oil experiment.
- The planner picks a competitive schedule without knowing in advance which fixed schedule is best, but it does **not** beat the best fixed schedule.
- When the physics is wrong, intervals under-cover. The mismatch warning is the safeguard, and it is imperfect.

## 5. Unfavourable results and unresolved limitations

See [`limitations_register.md`](limitations_register.md) (L1–L21), in particular:
- **No field validation** (L2).
- **Cross-lab failure** (L14).
- **1–2 samples cannot reveal mismatch** (L15).
- **The planner may leave budget unspent** (L16).
- **Thin-wall truths are under-covered**: 0.77 vs 0.90, mostly unflagged (L17). A continuous wall-thickness member (added 2026-12-14) lifts this to 0.90 at half the measured wall and 0.77 at a third, with wider intervals.
- **No advantage over the best fixed schedule** (L18).
- **Mismatch under-coverage** (L19).
- **The forecast objective trades away history recovery** (L20).
- **History is not identifiable** (L6, L13).

Open strict-xfail tests in `tests/test_adversarial_engine.py` document the defects that remain.

## 6. Safety statement

PIPEMEMORY is a research prototype and decision-support aid:
- for benzene in polyethylene pipe under stagnant conditions only;
- it never certifies water as safe, never recommends lifting advisories, and does not replace required regulatory sampling;
- a nondetect is not proof of absence;
- real decisions require qualified engineers, laboratories and regulators.
