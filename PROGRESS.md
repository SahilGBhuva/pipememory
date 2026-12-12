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
- **[SYN] Benchmark v1** (100 truths per regime and window; budgets 3 and 5):
  - **Front-loaded conventional cycles:** the optimizer beats them in every regime.
  - **Max-variance heuristic:** the optimizer beats it in every regime except mismatch with a day-24 window and budget 5, where the heuristic wins.
  - **Evenly spaced tests, in-prior:** mostly statistical ties (the CI crosses 0). The exception is the day-48 window with budget 3, where the optimizer wins by -0.056 in log error.
  - **Unfavorable:**
    - In the mismatch regime with a day-24 window, the optimizer loses to random (+0.15 and +0.26 log error for budgets 3 and 5) and, at budget 3, to uniform (+0.08).
    - Under mismatch, 90% coverage is poor for every strategy (0–0.35). The mismatch flag fires for 59–90% of optimizer runs.
- Tests: 120 pass. `tests/test_adversarial_engine.py` targets the old API and is being ported by the validation session.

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
