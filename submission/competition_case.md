# PIPEMEMORY: evidence-backed competition case

Prepared by the independent validation/review stream, 2026-12-12. Every claim here points to a file in this repo that holds the source or the executed result. Where the evidence is weak, it says so. Companion files:
- [limitations_register.md](limitations_register.md)
- [../research/importance_evidence.md](../research/importance_evidence.md)
- [../research/competitor_update_2026-12-12.md](../research/competitor_update_2026-12-12.md)
- [../research/competitor_matrix.md](../research/competitor_matrix.md)
- [../results/table_s1_geometry_check.md](../results/table_s1_geometry_check.md)
- [../results/epa_validation.md](../results/epa_validation.md)
- [../results/epa_validation_audit.md](../results/epa_validation_audit.md)
- [../results/adversarial_engine_findings.md](../results/adversarial_engine_findings.md)

## 1. The narrow problem

After a wildfire, intact plastic (HDPE/PEX) service lines can absorb benzene and release it slowly after flushing. Investigators must decide **which stagnation samples to send to the lab, and when**, to learn whether a line will rebound above the limit, while not knowing the line's exposure history. PIPEMEMORY addresses only that decision: one contaminant (benzene), polyethylene pipe, stagnant water, one pipe at a time.

## 2. Importance: what is evidenced, and what is not

**Evidenced** (sources in `research/importance_evidence.md`; [V] means opened and read):
- At least eight US wildfires since 2017 have contaminated public water systems (APM Reports 2025). This counts fires, not systems.
- Advisories lasted months to about a year:
  - Santa Rosa: Nov 2017 to Oct 2018, 352 properties.
  - Lahaina: fully lifted Aug 2024.
  - Las Flores (LA 2025): lifted May 2025, benzene up to 440 ppb.
- Sampling and recovery are expensive. Paradise planned about 20,000 samples within a $53M plan. Santa Rosa took more than 7,000 samples at 65 locations.
- **Our mechanism has been observed in the field.**
  - Utilities believed systems were clean after post-flush samples, then contamination reappeared (APM 2025).
  - East Boulder detected benzene only under stagnation, weeks after its advisory was lifted.
  - LADWP: 14 sites were over the limit and 8 were still over after flushing.
- **The decision is still unresolved.**
  - California's §116596 requires post-fire benzene testing but sets no stagnation time, sample count or repeat rule.
  - EPA 2021 offers 8/24/48/72 h with no quantitative rule for choosing.
  - A UCLA Luskin workshop (Sept 2026) names the balance between testing and flushing as an open question.
  - Lab analyses were quoted at about $200–300 per VOC panel. This is a workshop statement, not a price list.

**Not evidenced, and therefore never claimed:**
- That PIPEMEMORY would have shortened any advisory, saved money or prevented exposure.
- That any utility uses the tool or has asked for it.

**Counter-evidence we acknowledge:**
- Paradise, Santa Rosa and Lahaina largely replaced or capped lines, which makes sampling design moot for those lines.
- Much contamination came from heated or melted plastic and from smoke intrusion, not from sorption in intact pipe.
- Louisville reports flushing was highly effective: 882 samples below the MCL after two flushes (MacArthur 2026, abstract only).

**Honest importance claim:** the disaster is large, but our slice is narrow. That slice is lab-sampling decisions for intact plastic lines where flushing, not replacement, is the remedy and rebound is plausible. It is real, recurring (LA 2025) and unresolved, but we cannot size it.

## 3. Neglectedness: the exact missing capability

**What already exists (we must not claim it):**
- **The physics.** Haupert et al. 2023 (EPA ORD) built the wall diffusion and partition model and its parameters.
- **One sample to a prediction.** An EPA ORD slide deck (Magnuson & Haupert, about 2021–22) already uses one post-flush stagnation sample and the forward model to estimate flushing time and 72 h exceedance for a wildfire HDPE service line. It is deterministic and assumes the contact history is known.
- **Remediation selection.** EPA Water-APT (2021) is an Excel tool that ranks benzene remediation technologies.
- **Procedural guidance.** WRF Project 5106 and its CONOPS plan (Whelton/Purdue, 2024–25) give procedural sampling and decision guidance, used by LADWP after the Palisades fire. The CONOPS plan is **subscriber-only** on waterrf.org (checked 2026-12-12), so we could not read its sampling chapter. **This is our largest residual risk.**
- **Spatial risk probabilities.** The Wildfire Vulnerability Explorer (Schmidt et al. 2022, *Machine Learning with Applications*) maps the probability of exceeding the CA benzene MCL after a fire on a 30 m grid. So we never claim to be the first probabilistic post-wildfire benzene tool.
- **Network sampling design.** Rodriguez et al. 2021 (*J. Infrastruct. Syst.*, PMC9628260) does budgeted, Bayesian-updated sampling-location design under unknown injection amount and duration, in flowing networks with binary detections. Hart et al. 2019 (PMC6733274) is its uncertainty-quantification precursor. Wang & Harrison 2013 is related.
- **Generic methods.** Bayesian experimental design (Shen & Huan 2021/23, non-greedy and sequential; Pyro OED), value-of-information design for groundwater, and censored-data likelihoods are all mature. Our greedy design is less sophisticated than the state of the art.

**What we did not find anywhere (searched 2026-12-12; see the competitor files):** a method or tool that does all of the following, in one open, runnable package:
1. Treats exposure concentration, exposure duration and the pipe's D and K as jointly uncertain.
2. Fits them from sparse stagnation samples with a likelihood that handles nondetects as censored.
3. Turns that ensemble into posterior-predictive rebound and exceedance probabilities for a stated stagnation test.
4. Ranks which stagnation tests to send to the lab next under a fixed budget, and updates as results arrive.

The EPA reference model is "available upon request", and the WRF plan is paywalled.

Full source-linked matrix: `submission/neglectedness_audit.md`.

**Tiebreak: would this exist without us?** EPA ORD named uncertain-history modelling as future work in 2023, and we found no follow-up through 2026. That suggests the combination would not appear soon. It is not proof.

## 4. Build: what actually works (executed evidence)

- **Code verification against measured geometry.** We recovered SI Table S1, the measured inner radius and wall thickness of all 8 pipes. With it, and with no tuned parameters, our solver reproduces all 10 published model curves (Fig2a–d, Fig3a–b, Fig4) to RMS log error 0.0004–0.026. This shows we implement EPA's equations; it does not show the equations are right in the field.
  - Source: `results/table_s1_geometry_check.md`, `scripts/table_s1_geometry_check.py`, test `test_all_published_model_curves_reproduced_with_measured_geometry`.
  - It retires the earlier inferred 0.4 cm wall and 0.495 in PEX inner diameter.
- **Retrospective lab hold-out (measured data, measured geometry; independent audit in `results/epa_validation_audit.md`).**
  - **Headline (leak-free):** fit log D and C0 on days 0–3, predict held-out days: pooled RMS log **0.163** (about 18% typical error, n = 62). Alternative leak-free normalisations give 0.152–0.162; calibrating on days 0–7 gives 0.142.
  - **0.112 only with the paper's C0**, which was fitted on all days and so leaks later information (a leak of 0.051). Never quote 0.112 alone.
  - **Why the leak-free fit is worse:** log D and log C0 correlate at 0.72–0.92 on 4 calibration points.
  - **Intervals:** plug-in intervals under-cover (80/95% coverage 0.73/0.92). Propagating parameter uncertainty restores 0.94/0.97, but with wider bands (log SD 0.315). Residuals are autocorrelated (Durbin–Watson down to 0.37), so the effective n is about 31–42, and coverage is uncertain by about ±0.1.
  - **Physics vs naive fits:** the physics clearly beats naive decay curves (best empirical baseline with the same days 0–3 calibration: 0.420; on the rebound points 0.414 vs 0.128).
  - **Real-data evidence for the ensemble:** when C0 is unknown, soak duration is **not identifiable** (the 95% interval covers the full 3–60 day grid on all four curves), and assuming a wrong soak gives 2–4× larger errors. That is real-data support for keeping an ensemble of histories and choosing discriminating measurements, rather than trusting one best fit.
- **Independent cross-lab test (unfavourable).** Huang 2018 (Purdue; crude-oil-contaminated water; HDPE and PEX-B) is **not** reproduced by EPA physics with EPA's parameters: 1 of 12 points falls inside the band. The engine flags MODEL MISMATCH from the third sample. With two samples it fails silently. See `results/independent_huang2018.md`.
- **Simulation benchmark v2 (unfavourable in part).** 300 simulated pipes, each scored under 2 decision windows, 12 settings.
  - Against back-to-back 72 h cycles the optimizer wins 12/12.
  - Against the best fixed schedule chosen in hindsight it wins 1, ties 8, loses 3; the adaptive variant wins 0, ties 4, loses 8.
  - Under model mismatch, 90% coverage is 0.00–0.23 per strategy averaged over settings, and at most 0.44 in any single setting.
  - I recomputed these from the raw rows. See `results/benchmark_v2_analysis.md`.
- **Engine tests.** The main session's tests plus independent adversarial tests (`tests/test_adversarial_engine.py`). Findings and their fix status are in `results/adversarial_engine_findings.md`.

## 5. Honesty rules for all public material

See `limitations_register.md`. The non-negotiable rules are:
- Never say "validated" without "retrospective lab". Never present code verification as validation.
- Never say the tool determines safety, lifts advisories or replaces required sampling. A nondetect is not proof of absence.
- Never present simulated benchmark numbers as field performance. Disclose the inverse crime (the same model generates the truth and does the inference).
- Lead with the leak-free hold-out number (0.163, about 18%). Mention 0.112 only with its leakage caveat. Say that sigma comes from Fig1, which contains the same pipes.
- Cite EPA ORD for the physics and for the earlier single-sample prediction idea.

## 6. Residual risks before submission

1. The WRF 5106 CONOPS plan and report may already contain quantitative sampling-time guidance. They are paywalled and unverified.
2. There is no field validation, and no public pipe-level field time series exists.
3. *Resolved, unfavourable:* benchmark v2 includes mismatch cases. Under mismatch the optimizer is no better than the best fixed schedule (one large loss at budget 5), and all strategies under-cover (90% coverage at most 0.44 in any setting). These results are reported.
