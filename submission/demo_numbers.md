# Strongest verified numbers for the 2-minute demo

Independent validation stream, 2026-12-12. Every number below comes from a committed, deterministic script on branch `validation-review`, with its label. **On screen, the label must accompany the number.** Ranked by strength of evidence, not by how impressive the number is.

| # | Claim (say it like this) | Number | Label | Source |
|---|---|---|---|---|
| 1 | "With the pipe dimensions EPA measured, our solver matches all 10 of EPA's published model curves." | max RMS log error 0.026 (≤ 2.6%) | CODE VERIFICATION | `results/table_s1_geometry_check.md` |
| 2 | "In EPA's lab data, a pipe sampled after a 1-day rest read 0.80%; after a 3-day weekend rest it read 1.51%, nearly twice as high." | 1.89× (Fig2b day 17 → 20); weekend ratios up to 2.70× (Fig2a) | REAL-LAB, measured | `results/demo_scenarios.md` §1; EPA dataset doi:10.23719/1528322 |
| 3 | "Fit on the first four extractions, it predicts the next four weeks of real lab extractions with about 18% typical error, 2.6× better than a simple decay curve." | RMS log 0.163 vs 0.420 (same days 0–3 calibration, 62 points) | REAL-LAB, retrospective | `results/epa_validation_audit.md` |
| 4 | "The first four measurements fit a 6-day, a 15-day or a 37-day soak equally well, and those histories disagree about day 27." | χ² 0.28 / 0.09 / 0.04; day-27 forecasts 0.68 / 1.08 / 1.62% (measured 1.11%, true soak 14 d) | REAL-LAB (Fig2d, chosen by a pre-set rule) | `results/demo_scenarios.md` §2 |
| 5 | "PIPEMEMORY picked which two extracts to analyse. Revealing them, the forecast interval narrowed about 3×, and it still contains the measured value." | day-27 90% interval 0.556–1.87% → 0.895–1.36% (log-width 1.21 → 0.415); weight near the true soak 0.31 → 0.70 | REAL-LAB, single case | `results/demo_scenarios.md` §2 |
| 6 | "Two identical pipes give the same first lab result, 50 µg/L. Fifty-seven days later, one reads 1.7 and the other 7.7, above the federal 5 µg/L limit." | 4.5× (range 2.8–9.3× across D and flushing cadence) | SIMULATED (EPA geometry and parameters) | `results/demo_scenarios.md` §4, independently re-derived |
| 7 | "From that one shared sample, the tool doesn't pretend to know which pipe it is. One more well-chosen sample separates them." | before: P(>5 µg/L) 0.16; after: pipe A ≈ 0, pipe B 0.99 | SIMULATED | `results/demo_scenarios.md` §4 |
| 8 | "Three nondetects, and the tool still says rebound is possible. A nondetect is not proof of absence." | P(72 h > 5 µg/L) 0.007 (0.035 with a stricter prior), with an explicit warning | SIMULATED | `results/demo_scenarios.md` §3 |
| 9 | "When the data don't fit any modelled history, it says so." Independent Purdue crude-oil data: MODEL MISMATCH from the third sample. | χ² 16.8 > 16.3 (day 9), 151.9 > 20.5 (all days) | REAL-LAB, independent lab | `results/independent_huang2018.md` |

## Do NOT use in the demo

- **Fig2b fit quality.** It was the persistent-rebound curve chosen in advance, but only 7 of 15 held-out points fall inside the 90% band. Show its measured rebound ratio (row 2), not its fit.
- **"The optimizer beats baselines" on the real-data example.** A simple max-variance heuristic came close; the gap is a log-width of 0.415 vs 0.462. Quote only benchmark v2 numbers (engine session), including where baselines win.
- **The 0.112 hold-out figure** (it leaks), and "validated" without "retrospective lab".
- **The twin pipes' "above 5 µg/L" outcome as general.** It holds only for weekly flushing of an unoccupied line.
- **Any implied cross-lab or field validity.** The independent Huang dataset was **not** reproduced (row 9 is its honest use).
- **"Safe", "clears", "certifies".**
- **Projected health, cost or time savings.**

## Engine version

Rows 4–8 were rerun on engine f606efe (main 812160e merged), in commit 9f4efc4. No headline value changed: plans, intervals, P(exceed), coverage and mismatch flags are identical. Rerun `scripts/demo_scenarios.py` once more if the engine changes before recording.

## Suggested climax (§12, 75–110 s)

Use row 4, then row 5: real EPA data, ambiguous histories, the optimizer's pick, a real held-out reveal, and a narrower interval that still contains the truth. Follow with row 6 or 7 to show why it matters in the field, labelled SIMULATED. Close on row 9 to show honesty: the tool refuses to forecast when the physics doesn't fit.
