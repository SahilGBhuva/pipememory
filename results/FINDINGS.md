# PIPEMEMORY findings (main engine, 2026-12-12)

> **Historical snapshot (2026-12-12).** This file records findings at an earlier commit. Final coverage figures are in `results/summary.md` and `results/summary_matrix.json`.

Every number below is copied from a results file produced by a seeded script; the file is named in each section.

Evidence labels:
- **[REPRO]**: our solver reproduces the paper's published *model* curves. This is code verification, not physics validation.
- **[EXP]**: retrospective prediction of *measured* lab data. This is not field validation.
- **[SYN]**: simulated hidden truths. These are not measurements.

## 1. Physics and validation

- **[REPRO]** All 10 published model curves (Haupert et al. 2023, Fig2–4) are reproduced to RMS log 0.0004–0.026, using
  the measured SI Table S1 geometry and no tuning. Source: `results/epa_validation.md`, `results/table_s1_geometry_check.md`.
- **[EXP]** EPA Fig2a–d hold-out. Fitting D and C0 on days 0–3 and predicting the later days gives a leak-free RMS log
  error of **0.163** (about 18%). Source: `results/epa_validation_audit.md`.
- **[EXP] Cross-lab test** (validation session, `results/independent_huang2018.md`). On an independent Purdue dataset
  (Huang 2018), the EPA physics with EPA's parameter ranges over-predicts releases by 3–35×. With 2 samples the engine
  raises no warning. Since the third sample was taken it reports MODEL MISMATCH. **The physics does not transfer to that
  setup.** The engine now warns that with fewer than 3 detected results a wrong model usually cannot be detected yet.

## 2. Same first result, different future [SYN]

Source: `results/history_ambiguity.md`. Parameters are the published Table 1 D and K with the measured geometry.

- On the ¾" HDPE A pipe, an identical first 72-h result of 513.6 µg/L can come from a 1-day exposure at 2,180 µg/L or a
  60-day exposure at 932 µg/L.
- These histories predict a day-57 72-h result of **99.5 vs 254 µg/L**.
- The gap holds across all 14 published parameter sets (10 pipes plus the corners of the pooled interval): **1.7–2.6×**.
- With D, K, exposure duration and concentration all uncertain, the day-57 90% interval is 86–244 µg/L. Exposure duration
  explains **75%** of its log-variance; D explains 5% and K 0%. The unknown history, not the pipe parameters, dominates.
- **Relation to the external JavaScript prototype.** It reported 17.7 vs 79.3 µg/L (4.5×). We reproduced the phenomenon,
  not those numbers, because the ratio depends on the two durations compared and on the flushing between tests. The
  video's twin pipes (`video/data/twins.json`, our engine) use weekly flushing and give 4.5×.
- **Do not mix the two setups.** The 4.5× result comes from weekly flushing; the 1.7–2.6× result comes from no flushes
  between the two tests.

## 3. Sampling design vs fixed schedules [SYN]: our result agrees with the JavaScript prototype's negative finding

Sources: `results/benchmark.md` (all strategies and metrics) and `results/benchmark_v2_analysis.md` (verdicts).

**Setup**
- 100 truths per regime and window; 12 configurations (3 regimes × 2 decision windows × budgets 3 and 5).
- All strategies share the same truths, candidate tests (EPA's 8/24/48/72-h durations), budget, lab-noise draws and
  detection limit.
- Verdicts come from 95% paired-bootstrap confidence intervals.

Results for the planned optimizer, which minimises rebound-forecast uncertainty (wins / ties / losses):

| comparison | W | T | L |
|---|---|---|---|
| back-to-back 72-h cycles (OHA 2020 / EPA 2021 practice) | 12 | 0 | 0 |
| weekly 72-h | 9 | 3 | 0 |
| evenly spaced 72-h | 4 | 8 | 0 |
| EPA mixed durations, evenly spaced | 5 | 6 | 1 |
| 72-h tests packed before the decision date | 3 | 7 | 2 |
| **best fixed schedule chosen in hindsight** | **1** | **8** | **3** |

- **The optimizer does not reliably beat the best simple fixed schedule.** This independently confirms the external
  JavaScript prototype's negative finding.
- **What it does show:**
  - It beats the documented field practice of back-to-back 72-h cycles in all 12 configurations, and weekly 72-h tests
    in 9 of 12.
  - It is never significantly worse than evenly spaced 72-h tests.
  - Without knowing in advance which schedule is best, it ties the hindsight-best fixed schedule in 8 of 12
    configurations and beats it in 1 (it loses 3; it wins none of the 4 in-prior settings). The
    hindsight-best schedule changes between configurations: late 72-h tests in some, EPA mixed durations in others.
- **Losses:**
  - 72-h tests packed late in the window win out-of-prior with the day-48 window (+0.031 log error at both budgets).
  - Under model mismatch with the day-24 window and budget 5, EPA mixed durations (+0.35) and random sampling (+0.23)
    beat it.
- **The adaptive variant is worse than the planned optimizer.** It re-plans with a 5-day lab turnaround and scores
  0 / 4 / 8 against the best fixed schedule.
  - Receding-horizon commitment to the earliest test is a weakness of our adaptive policy.
  - We do not claim that adaptivity helps.
- **Coverage under model mismatch** of the 90% intervals is poor for every strategy (about 0.0–0.44); see
  `results/benchmark.md`.

## 4. Rebound-forecast objective vs exposure-history objectives [SYN]

Source: `results/benchmark_v2_analysis.md`.

| forecast objective vs | forecast error (W/T/L) | exposure-duration recovery (W/T/L) | concentration recovery (W/T/L) |
|---|---|---|---|
| history objective (Var log C + Var log T) | 2 / 9 / 1 | 3 / 2 / 7 | 2 / 6 / 4 |
| whole-scenario EIG | 6 / 5 / 1 | 2 / 4 / 6 | 0 / 6 / 6 |

- **Answer to "does optimizing rebound uncertainty give more practical value than learning the history?"** For the
  rebound forecast, it is about as good as targeting the exposure history (mostly ties) and better than generic
  information gain.
- Targeting the history recovers exposure duration better. In-prior mean |log error| is 0.36–0.45 vs 0.39–0.76.
- It does this at little forecast cost when the model is right.
- **We therefore do not claim the forecast objective is superior.** Its advantage is narrow: it focuses lab spend on the
  decision quantity and beats generic EIG.
- **The decision-entropy objective** (exceed) usually buys only about 1 test, because P(exceed 5 µg/L) is already
  decisive for most truths (C 30–3×10⁴ µg/L). Its forecast error is therefore larger.
- **The benchmark barely tests decisions.** Missed exceedances are 0–1 per 100 truths for every strategy.

## 5. Robust uncertainty and detecting a wrong model [SYN]

Source: `results/structural_uncertainty.md`. It uses the benchmark truths with identical data: an initial 72-h test plus
five evenly spaced 72-h tests.

- **The default model under mismatch:**
  - It over-trusts itself: 90% coverage is 0.34, and 0.22 when no warning fires.
  - At least one warning fires for 77% of mismatch truths.
- **Structural ensemble.** It mixes exposure mode, outer wall, wall thickness and *flowing use between tests*. Flowing use
  is outside the paper's validated conditions and is labelled as such.
  - Mismatch coverage rises from 0.34 to 0.64, and error falls from 0.253 to 0.201.
  - In-prior coverage rises from 0.88 to 0.91 at about 10% wider intervals.
- **Caveat:** the mismatch truth is close to members of the set, so this is partly an in-set result.
  - Validation-session probe: a wall half as thick as any member covers only 0.77, and only 11 of 30 truths are flagged.
  - Flowing use is identified (posterior 0.77); the stagnant variants are not identifiable from the data.
- **Missing flush records can hide a wrong model.** If unsampled flushes are left out of the log, the flowing structure
  can absorb them and clear the mismatch flag. The app must require a complete flush log.
- **Calibration of the design objective:** expected vs realised forecast variance is 1.02–1.09 off-particle (validation
  session, `results/fix_verification.md`).

## What we claim and do not claim

- **We claim** an open, tested integration on top of EPA's physics:
  - an uncertain-history ensemble;
  - a censored-likelihood fit for non-detects;
  - model-mismatch and structure diagnostics;
  - budgeted test design that beats documented back-to-back 72-h practice in simulation and, without hindsight,
    ties the best fixed schedule chosen in hindsight in 8 of 12 settings (it wins 1 and loses 3).
- **We do not claim:**
  - new physics, or the physics-to-decision link (EPA ORD already uses it deterministically);
  - superiority over well-chosen fixed schedules;
  - benefits from adaptivity;
  - any field validation;
  - any public-health outcome.
