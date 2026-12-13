# The 15 toughest questions a scientific judge could ask, with evidence-based answers

Final version, 2026-12-12. This replaces the earlier 21-question draft.

**Rules for using these answers:**
- Every number comes from a committed file; the source is given in brackets.
- If a follow-up cannot be answered from the evidence, we concede. A concession for each answer is written out.

**Evidence keys:**
- [AUD] `results/epa_validation_audit.md`
- [S1] `results/table_s1_geometry_check.md`
- [BENCH] `results/benchmark_v2_analysis.md` and `results/benchmark_rows.csv`, recomputed independently (see Q9)
- [FIX] `results/fix_verification.md`
- [HUANG] `results/independent_huang2018.md`
- [AMB] `results/history_ambiguity.md`
- [DEMO] `results/demo_scenarios.md`
- [NEG] `submission/neglectedness_audit.md`
- [LIM] `submission/limitations_register.md`
- [IMP] `research/importance_evidence.md`

---

## Importance

**Q1. This happened in a handful of towns. Why does it matter?**
- **It recurs.** Post-fire VOC contamination of distribution systems followed the Tubbs (2017), Camp (2018), Marshall (2021), Lahaina (2023) and Los Angeles (2025) fires [IMP].
- **It is expected to continue.** California's 2025 Safe Drinking Water Plan (p. 98) says this contamination "is expected to occur routinely". It says most detections are in small-diameter service laterals and that remediation takes "weeks to several months".
- **Concentrations far above limits are documented.**
  - Camp Fire, HDPE service line: 2,200 µg/L about 11 weeks after the fire (Draper et al. 2022, PMC9135032). That is 440× the federal MCL of 5 µg/L and 2,200× California's MCL of 1 µg/L.
  - Utility-data maximum: 923 µg/L (Solomon et al. 2021).
- **Concede:** we cannot estimate how many lines or people our specific decision affects. We claim a recurring, costly and unresolved decision inside each event, not national scale.

**Q2. Utilities just replace the pipes, or flushing works anyway (Louisville). Is rebound a real problem, and is sampling design moot?**
- **Sometimes it is moot.** Where lines were replaced, sampling design no longer matters. Louisville reported more than 95% of samples below the MCL after one flush (MacArthur et al. 2026, abstract).
- **Where it is not.** Lines that stay in service are remediated by flushing, and the question is which stagnation tests confirm it.
- **Rebound is documented:**
  - in EPA's measured lab curves, rising up to 2.7× after a weekend of stagnation [DEMO];
  - in fire tests (Metz et al. 2026, Fire Technology);
  - in the field, where East Boulder detected benzene only under stagnation [IMP].
- **Concede:** we have no measurement of how often field lines rebound.

**Q3. What outcome improves if this is adopted?**
- **Intended benefit:** fewer uninformative lab analyses, and a quantified rebound risk for each line, for the engineers and regulators who make the decisions.
- **Concede:** we have measured no health, cost or time outcome and claim none. Our simulation benchmark (Q9) shows the gain over a well-chosen fixed schedule is small.

## Neglectedness

**Q4. EPA already has this diffusion model and has used it for post-wildfire decisions. What is actually new?**
- **What is EPA's.**
  - The physics (Haupert et al. 2023).
  - The idea of predicting flushing time and the 72 h concentration from one stagnation sample (Magnuson & Haupert slides). Those predictions assume a known contact duration and a single parameter set.
  - Water-APT, which ranks remediation technologies by AHP and has no physics or sampling design.
- **What we add:**
  - joint uncertainty over exposure concentration, exposure duration, D and K;
  - a censored likelihood for nondetects;
  - posterior-predictive rebound intervals and P(exceed);
  - budgeted choice of which stagnation tests to run;
  - all of it as open code [NEG §2].
- **Supporting point:** EPA's 2023 paper names uncertain contamination history as future work.
- **Concede:** this is a decision layer on EPA's physics, not new physics.

**Q5. Budgeted Bayesian sampling design for contamination of unknown history is published (Rodriguez et al. 2021). Isn't this that?**
- **What Rodriguez et al. 2021 does** (J. Infrastruct. Syst., PMC9628260): sampling-location design with an explicit cap on samples per cycle and Bayesian updating of scenario probabilities. It is the closest methodological analogue, and we cite it.
- **What it lacks for our problem:** it works on flowing networks, chooses *locations*, and uses *binary* yes/no detections. It has no wall reservoir and no rebound after flushing.
- **What PIPEMEMORY chooses instead:** *stagnation times and durations* for one line, using censored concentrations and wall physics.
- **Concede:** our greedy design is less sophisticated than published non-greedy sequential design methods (e.g. Shen & Huan 2021). We claim novelty of integration and application, not of method.

**Q6. The Wildfire Vulnerability Explorer already gives probabilities of benzene exceeding the limit after a fire. Aren't you second?**
- **On that capability, yes.** Schmidt et al. 2022 produces probabilities of exceeding the California MCL on a 30 m grid for Paradise and Santa Rosa, from landscape and infrastructure data. So we never say "first probabilistic tool".
- **What it lacks:** it is a static spatial screening map. It has no pipe physics and no time after flushing. It does not update on a line's lab results and does not choose tests.
- **They are complementary.** The map suggests *which lines* to investigate; PIPEMEMORY suggests *when* to sample them and *what the results imply*.

**Q7. Could the WRF 5106 playbook or another closed tool already do this?**
- **Possibly.** The full WRF report is subscriber-only and we could not read it. This is our largest residual risk [NEG §6].
- **What the public sources show:**
  - The playbook is procedural: fixed 72 h stagnation and repeated sampling.
  - LADWP used it in 2025 for 482 samples, and no modelling is reported.
- **What we searched:** literature, agency pages and GitHub (no repository implements the EPA model). We found no tool combining all five capabilities.
- **Concede:** "we found none" is not "none exists".

## Tractability and validity

**Q8. Has the model been validated?**
- **We separate three levels.**
  1. **Code verification [S1].** With the paper's measured pipe geometry and no tuning, we reproduce all 10 published model curves at RMS log 0.0004–0.026.
  2. **Retrospective lab hold-out [AUD].** Fitted on days 0–3, the held-out measured extractions are predicted at RMS log **0.163**, against 0.420 for a decay fit on the same days.
     - The 0.112 figure sometimes quoted leaks information: it uses EPA's C0, which was fitted on all days.
  3. **Independent lab data [HUANG].** **Failed** (see Q12).
- **Field validation:** none. We found no public time series of field samples for a single line.

**Q9. Does the optimizer actually beat simpler schedules?**
- **Benchmark design [BENCH]:** 300 simulated pipes (100 per regime, each scored under both decision windows) across in-prior, model-mismatch and out-of-prior regimes. Decision windows end on day 24 or 48, with budgets of 3 or 5 tests. Verdicts use paired-bootstrap 95% intervals.
- **Against back-to-back 72 h cycles:** better in **12 of 12** settings.
- **Against weekly 72 h sampling:** 9 wins and 3 ties.
- **Against the best fixed schedule, chosen in hindsight per setting:** **1 win, 8 ties, 3 losses.**
- **The adaptive version:** 0 wins, 4 ties, 8 losses against that same baseline.
- **Worst case:** model mismatch at budget 5, where the error is 0.81 against 0.47 for the EPA-durations schedule.
- **Independence check:** I recomputed all of this from the raw rows, and the per-setting verdicts and the 12/12 and 1/8/3 tallies match. Two adaptive-variant tallies differ by one borderline setting each. The optimizer spent its full budget (3.00 and 5.00 tests on average).
- **Interpretation:** the optimizer chooses a good schedule without knowing in advance which fixed schedule will be best; that changes between settings. It does **not** outperform the best fixed schedule.
- **Concede:** this is a modest, honest result.

**Q10. Are the uncertainty intervals calibrated?**
- **On real lab data [AUD]:**
  - Plug-in intervals under-cover: 80% and 95% intervals cover 0.73 and 0.92 of points.
  - Propagating parameter uncertainty gives 0.94 and 0.97, with intervals about twice as wide.
  - Residuals are autocorrelated (effective n about 31–42 of 62).
- **In simulation:**
  - When the model is right, 90% intervals cover 0.84–0.92 across strategies [BENCH].
  - Under model mismatch, coverage falls to 0.00–0.23 per strategy averaged over settings (0.00–0.44 in individual settings; optimizer 0.19 averaged, 0.03–0.34 by setting) [BENCH].
  - The optional structural ensemble raises coverage only near its member structures. For a wall thinner than any member, coverage is 0.77 against a 0.90 target, with only 11 of 30 cases flagged [FIX].
- **Concede:** the intervals are honest only when the physics is right.

**Q11. Isn't your benchmark an inverse crime, generating truths with the same model you invert?**
- **Partly, yes.** The benchmark's truths use an independent solver and continuous parameters, but the same physics. That is why it includes mismatch regimes (thicker or sealed wall, batch exposure, flowing use between tests, double noise) and out-of-prior regimes.
- **The optimizer's self-assessment is accurate:** predicted versus realized error is 1.02 for 150 truths and 1.09 for 300 [FIX].
- **Concede:** a real-world test requires data the physics was not built from, which is Q12.

**Q12. Does the physics work outside EPA's own lab?**
- **Not demonstrably.** On the one independent dataset we found (Huang 2018, Purdue; crude-oil-contaminated water; HDPE and PEX), EPA's physics with EPA's parameters **missed 11 of 12 points**. Release was over-predicted 3–35×, and no physically consistent parameter set fits [HUANG].
- **What the tool does with it:**
  - It raises **model mismatch from the third sample**.
  - With only one or two detected samples it cannot detect the mismatch, and now marks those forecasts as provisional [LIM L15].
- **Concede:** the scope is benzene in polyethylene under EPA-like stagnant conditions.

**Q13. Can sparse data identify a pipe's exposure history at all?**
- **Usually not, and we show it.**
  - On EPA's curves, the 95% interval for soak duration spans the whole 3–60 day range, and assuming the wrong soak gives held-out errors 2–4× larger [AUD].
  - In simulation, histories that fit the same first result give 1.7–2.6× different day-57 rebound [AMB].
- **This is why** PIPEMEMORY keeps an ensemble and never reports a single best-fit history.
- **Concede:** in the benchmark, the forecast objective recovers exposure duration *worse* than a history-focused objective; this trade-off is reported [BENCH, objective study].

## Limitations and safety

**Q14. What do nondetects mean in your tool, and could it be used to lift an advisory?**
- **Nondetects** are left-censored data, never zeros, and the tool always warns that a nondetect is not proof of absence.
- **Example [DEMO]:** after three simulated nondetects, P(72 h > 5 µg/L) is 0.007. With a stricter prior it is 0.035. This prior sensitivity is displayed.
- **Clean pipes:** these are no longer falsely flagged as mismatch (χ² 0) [FIX].
- **Safety wording:** the tool never outputs "safe", never recommends lifting advisories, and states that it does not replace required sampling. A test checks that output text never says "safe".

**Q15. What is still broken or unproven, and what would it take to trust this in the field?**
- **Still open [LIM]:**
  - a diffusion coefficient far outside the prior biases the history estimate;
  - walls thinner than any modelled structure are under-covered;
  - the greedy planner may leave budget unspent;
  - omitted flushes can mask mismatch, so the app requires a complete flush log;
  - there is no field validation;
  - the physics failed on independent lab data;
  - the planner has no advantage over the best fixed schedule.
- **To earn trust:**
  1. paired post-flush and post-stagnation field samples from the same lines;
  2. lab-measured D and K for more pipe stocks and matrices;
  3. a prospective comparison against the 72 h protocol under the same budget;
  4. review by utility engineers and regulators.
- **None of these has been done.**

---

## Scores a fair judge should give, by our own assessment

- **Importance:** high for the problem; moderate and unquantified for our slice of it.
- **Neglectedness:** strong for the combination; weak for each component taken alone. The WRF report is unread.
- **Build:** working, tested and open. Defects are documented as failing tests.
- **Honesty:** we report the leak-free number, the unfavourable benchmark, the failed cross-lab test and our own defects.
