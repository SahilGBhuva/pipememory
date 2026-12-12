# PROGRESS

Last updated: Sat Dec 12 2026, main session. Repo: https://github.com/SahilGBhuva/pipememory

Evidence labels used everywhere:
- **[REPRO]** numerical reproduction of the paper's *published model curves*. This is code verification, not physics validation.
- **[EXP]** retrospective validation against *measured* EPA lab data (stagnant lab pipes; not field validation).
- **[SYN]** synthetic benchmark with simulated hidden truths (not measurements).

## Done
- Physics solver (`src/physics/pipe_wall.py`):
  - finite volume, exact matrix exponential
  - outer sink, as in the paper
  - exact mass ledger
- Inference (`src/inference/ensemble.py`):
  - exact schedule-aware forward model
  - generalized-eigen propagation
  - censored lognormal likelihood
  - mismatch and edge diagnostics
- Optimizer (`src/optimization/design.py`):
  - greedy Bayesian design on common random numbers
  - 5 baselines
  - receding-horizon adaptive variant
- EPA validation, with the merged validation-review audit and **measured SI Table S1 geometry**. The inferred geometry is retired.
- Synthetic benchmark v1 (`results/benchmark.md`).

## Verified results
- **[REPRO]** All 10 published model curves (Fig2–4) are reproduced to RMS log 0.0004–0.026, using measured geometry and no tuning.
- **[EXP] Hold-out, Fig2a–d:**
  - We fit D and C0 on days 0–3 and predict the later days.
  - **Leak-free RMS log error: 0.163, about 18%.**
  - If C0 is taken from the paper's all-data fit, the error is 0.112, but that leaks the later days.
  - Plug-in intervals under-cover (80/95%: 0.73/0.92). With parameter uncertainty propagated, they cover 0.94/0.97.
  - The physics beats naive decay fits by about 2.5x (0.417 vs 0.163).
  - With C0 unknown, soak duration cannot be identified from days 0–3 (95% interval 3–60 d).
- **[SYN] Benchmark v2** (full write-up: `results/FINDINGS.md` and `results/benchmark_v2_analysis.md`; v1 is archived in `results/benchmark_v1/`).
  - The optimizer beats back-to-back 72-h practice in 12 of 12 configurations and weekly 72-h tests in 9 of 12.
  - Against the best fixed schedule chosen in hindsight it scores 1 win, 8 ties and 3 losses. This confirms the external JavaScript prototype's negative finding.
  - The adaptive variant scores 0 / 4 / 8.
  - The rebound objective ties the history objective on forecasts (2/9/1). The history objective recovers exposure duration better.
- **[SYN] History ambiguity:** the same first result gives a 1.7–2.6× different day-57 rebound across all published parameter sets; exposure duration explains 75% of the forecast variance.
- **[SYN] Structural ensemble:** under mismatch, coverage rises from 0.34 to 0.64 (partly an in-set result).
- Tests: 181 pass, plus 2 strict xfails that document limitations.

## In progress (main session)
- Fix adversarial findings F1–F6: clean-pipe prior, edge detection in all dimensions, zero-value tests, ESS over physics draws, σ floor.
- Objective study: rebound-forecast variance vs information gain about the exposure history.
- Stronger conventional baselines: weekly 72-h, late 72-h, EPA multi-duration.
- Benchmark v2.

## Next / time-sensitive
- App (frontend session).
- README.
- Video.
- Submission at 9:15 AM PT Sunday. Feature freeze 10:30 PM PT tonight.
