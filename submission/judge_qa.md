# Adversarial judge Q&A

Prepared by the independent validation stream, 2026-12-12. The answers use only evidence in this repo. Every answer must survive a hostile follow-up; if it can't, we concede. Numbers marked *(pending)* must be filled from executed results before use; never fill them from memory.

Evidence files: `research/importance_evidence.md` (IMP), `research/competitor_update_2026-12-12.md` (COMP), `results/epa_validation_audit.md` (AUD), `results/table_s1_geometry_check.md` (S1), `results/adversarial_engine_findings.md` (ADV), `results/benchmark.md` (BENCH, owned by the engine session), `results/demo_scenarios.md` (DEMO).

---

## Importance

**Q1. Benzene in pipes after wildfires: isn't this a handful of towns? Why does it matter?**
At least eight US wildfires since 2017 have contaminated public systems (IMP; APM Reports 2025, a count of fires, not systems). Advisories lasted months to a year: Santa Rosa about 11 months, Lahaina about 12. Recovery cost millions per system. It recurred in Los Angeles in 2025 across 11 systems. We do not claim national scale. We claim a recurring, expensive, unresolved decision inside each event.
*Concede if pushed:* we cannot estimate how many lines or people our specific decision affects.

**Q2. Utilities like Paradise and Santa Rosa just replaced the pipes. Doesn't that make sampling design moot?**
Partly, yes, and we say so (IMP counter-evidence). Replacement made sampling moot for those lines. Where lines are intact and flushing is the remedy (Marshall, LA 2025, the many lines not replaced), the question of which stagnation samples to send to the lab is open. Even the decision to replace was triggered by sample results.

**Q3. Louisville says flushing worked: 882 samples below the MCL. Is rebound even a real problem?**
Sometimes flushing does suffice, and we acknowledge it. But the mechanism has been observed in the field:
- utilities judged lines clean after flushing, then contamination returned (APM 2025);
- East Boulder found benzene only under stagnation, weeks after its advisory was lifted;
- 8 of 14 LADWP sites stayed over the limit after flushing.

The tool's job is to tell these cases apart with few samples, not to assume rebound.

**Q4. What concrete outcome improves if this is adopted?**
At best, fewer wasted lab analyses and a quantified rebound risk for each line before advisory decisions, which regulators still make. We have **not** measured any health, cost or time outcome and do not claim one.

## Neglectedness and novelty

*Final audit with a source-linked matrix: `submission/neglectedness_audit.md`.* Three findings must shape every answer:
- Rodriguez et al. 2021 already does budgeted, Bayesian-updated sampling design for unknown-history contamination, but in flowing networks, choosing locations, with binary detections.
- Schmidt et al. 2022 (the Wildfire Vulnerability Explorer) already gives probabilistic post-wildfire benzene exceedance, but as a spatial map.
- EPA ORD slides already make deterministic single-sample rebound and flushing predictions.

Never say "first".

**Q5. EPA already has this model. What is new?**
The physics is EPA's (Haupert et al. 2023), and we cite it. An EPA ORD deck already used one stagnation sample to predict flushing time and 72 h exceedance, deterministically and with a known contact history (COMP).

What we did not find anywhere is the combination of:
1. joint uncertainty over exposure concentration, exposure duration, D and K;
2. a censored likelihood for nondetects;
3. posterior-predictive rebound and exceedance probabilities;
4. budgeted, adaptive choice of the next stagnation tests;
5. all of it as open code.

EPA named uncertain history as future work in 2023, and we found no follow-up.

**Q6. The Water Research Foundation's Project 5106 playbook covers post-fire sampling. Aren't you duplicating it?**
It is the closest guidance, and it is subscriber-only, so we could not read its sampling chapter. That is our largest residual risk, and we state it.
- *Public sources:* everything we could read describes it as procedural (testing steps, panels, 72 h stagnation, decision considerations), not a model-based sampling-design method. See `research/phase2_wrf_and_datasets.md`.
- *Complementarity:* if it does contain such a method, PIPEMEMORY is an open, inspectable implementation that sits alongside it.

**Q7. Bayesian experimental design is decades old. Isn't this just a textbook method applied to a niche?**
Yes. We claim application novelty, not method novelty. Our greedy design is less sophisticated than published non-greedy sequential methods (Shen & Huan). The contribution is making the method work, with the right physics, censoring and budget, for this decision.

**Q8. Would this exist without you?**
No public implementation of the EPA model exists ("available upon request"), and no follow-up through 2026 does history inference or design. That is evidence it would not exist soon, but not proof.

## Feasibility and validity

**Q9. Has this been validated?**
Only retrospectively at lab scale, and we keep three things separate:
- **Code verification (S1):** with the paper's measured pipe geometry and no tuning, we reproduce all 10 published model curves to RMS log 0.0004–0.026. This shows we implement EPA's equations correctly.
- **Lab hold-out (AUD):** after fitting on days 0–3, the held-out measured extractions are predicted to RMS log **0.163**, about 18% typical error, without leakage. The often-quoted 0.112 uses the paper's C0, which was fitted on all days and so leaks information.
- **Cross-lab test:** we also tested against an independent lab dataset, Huang 2018 (Purdue): HDPE and PEX, benzene from crude-oil-contaminated water, known 3-day soak. **It failed.**
  - With EPA's parameters, release is over-predicted 3–35×, and no physically consistent parameter set fits.
  - The engine flags MODEL MISMATCH from the third sample onward. With only two samples it fails silently, which is now a stated limitation.
  - We report this rather than hide it (`results/independent_huang2018.md`).
- **Field validation:** none. We found no public pipe-level field time series (see `research/phase2_wrf_and_datasets.md`).

**Q10. Your 0.112 number: isn't that leaked?**
Yes, which is why we lead with 0.163. The leak is worth 0.051 RMS log (AUD).

**Q11. Are your uncertainty intervals calibrated?**
Not with plug-in intervals: 80/95% coverage is 0.73/0.92 (AUD). Propagating parameter uncertainty gives 0.94/0.97, with intervals about twice as wide. Residuals are autocorrelated, so the effective sample size is about 31–42 of 62, and coverage is uncertain by about ±0.1. Our σ comes from Fig1, which contains the same pipes.

**Q12. Your benchmark generates truths from the same model you invert, an inverse crime. Isn't the optimizer's advantage inflated?**
Partly. The independent adversarial review drew truths from an independent physics chain and from outside the particle set:
- the designer's expected variance was 0.038, against 0.049 realized;
- it is mildly optimistic, by a ratio of 1.29 (ADV).

Benchmark results, including cases where baselines win, are in BENCH *(pending: quote them as reported, including losses)*.

**Q13. Can one sample identify the exposure history?**
No, and real data show it. On EPA's lab curves with unknown C0, the 95% interval on soak duration spans the whole 3–60 day grid, and assuming the wrong soak gives held-out errors 2–4× larger (AUD). That is why PIPEMEMORY keeps an ensemble and chooses measurements that discriminate between histories.

**Q14. Does the physics model beat a simple curve fit?**
Yes, on held-out lab data. RMS log is 0.163 for the leak-free physics against 0.420 for the best naive decay fit calibrated on the same days 0–3. On the weekend-rebound points it is 0.128 against 0.414 for the same naive fit (AUD; the baselines were deliberately simple).

**Q15. What happens with a perfectly clean pipe and all nondetects?**
- *Fixed:* the tool always warns that a nondetect is not proof of absence.
- *Defect found by our own adversarial tests (ADV, major):* with the default exposure range, five nondetects get labelled "model mismatch". *Update (fix verified, `results/fix_verification.md`):* with the exposure floor at 0.01, clean pipes are no longer flagged (χ² 0, ESS 80), and contaminated-pipe coverage is unchanged (0.85).
- *Prior sensitivity:* the exceedance probability after nondetects at a high detection limit depends heavily on the prior, ranging 0.04–0.35. We show the prior explicitly.

**Q16. What if the true history is outside your prior?**
- *Caught:* exposure-concentration outliers, wildly inconsistent data and a 1000× outlier all trigger a mismatch or edge warning.
- *Not yet caught (ADV, major):* a very long exposure or an out-of-range D raised no specific warning. *Update:* the exposure-duration case now warns. For a diffusion coefficient 10× below the prior, the forecast is still covered but the history estimate is biased; that is a documented limitation.

**Q17. Is it fast enough to use in the field?**
The forward model is exact in time (matrix exponential, about 1 ms per curve), and the full test suite runs in under 10 s. *(Quote app runtimes from DEMO.)*

**Q17b. Does your model work outside EPA's lab?**
Not demonstrably. On the one independent dataset we could find (Huang 2018, crude-oil-contaminated water), the EPA physics with EPA's parameters does not reproduce the measurements. The tool detects this: it raises MODEL MISMATCH once three samples are in. That is the behaviour we want, a refusal to forecast rather than a confident wrong answer. It is also why we claim scope only for benzene in polyethylene under EPA-like conditions.

## Limitations and safety

**Q18. Could a utility misuse this to lift an advisory?**
The tool never outputs "safe", never recommends lifting advisories, and states that supplemental optimized sampling does not replace required sampling (CLAUDE.md §13). Tests assert that the safety text never says "safe" (DEMO tests).

**Q19. Benzene is one of dozens of fire VOCs. Why only benzene?**
It has the measured diffusion and partition parameters (EPA) and the strictest limits. About 25% of Marshall samples had other VOCs without benzene, so benzene does not represent them all. Extending to other VOCs needs their D and K values; the code is compound-agnostic, but we claim nothing beyond benzene.

**Q20. Melted pipes, smoke drawn in through depressurization, copper lines?**
They are out of scope. Our model covers sorption and desorption in intact polyethylene under stagnation. A continuing source would show up as a model-mismatch warning. The 40,000 ppb Tubbs peak came from a copper line, outside our scope.

**Q21. What would it take to trust this in the field?**
1. Paired field data: post-flush and post-stagnation samples from the same lines.
2. Measured or estimated pipe parameters.
3. Prospective comparison against the conventional 72 h protocol under the same budget.
4. Review by utility engineers and regulators.

None of these has been done.

## Honest scores we expect a fair judge to give

- **Importance:** high for the problem, moderate for our slice. Its size can't be quantified.
- **Neglectedness:** strong for the combination, weak for each part. The WRF playbook is unverified.
- **Build:** working, tested, open. Known defects are documented as failing tests, not hidden.
- **Honesty:** we report the leak-free number, under-coverage, non-identifiability and our own defects.
