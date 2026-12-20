# Cautious mode: one-page recommendation

**20 December 2026. Proposal only; no app or default change.** *Update after the flow-block fix:* flow options are now blocked on a stagnant soak protocol (every test starts as the previous test ends). The all-five real-lab rows below (ramp weights 0.57 on EPA and 0.51 on Huang) are from before that fix; see `results/stagnant_flow_check.md` for the current before/after check. The recommendation not to ship a cautious button is unchanged.

Cautious mode would turn on all five switches: uncertain wall, estimated lab noise, larger history ensemble, possible flowing use, and a rising flow ramp. When both flow boxes are on, the rising ramp replaces flowing use. Sources: `results/sensitivity_band_study_rows.csv` (7 simulated cases, 100 truths each), `results/real_data_check.json` (2 real lab sets), and a fresh timing run.

## Coverage, width, and error

Coverage = truths inside the 90% forecast interval. Width = mean log width (lower is narrower). Error = mean absolute log error of the middle answer (lower is closer). [SYN] = simulated; [REAL-LAB] = held-out measured day.

| Case | All off | All five on | Change | Width off -> five | Error off -> five |
|---|---:|---:|---:|---:|---:|
| Clean control [SYN] | 88/100 (0.88) | 93/100 (0.93) | +5 points | 0.354 -> 0.534 | 0.090 -> 0.107 |
| Thicker wall [SYN] | 83/100 (0.83) | 92/100 (0.92) | +9 points | 0.354 -> 0.532 | 0.099 -> 0.116 |
| Sealed outer wall [SYN] | 80/100 (0.80) | 84/100 (0.84) | +4 points | 0.351 -> 0.532 | 0.116 -> 0.133 |
| Batch exposure [SYN] | 86/100 (0.86) | 93/100 (0.93) | +7 points | 0.355 -> 0.538 | 0.091 -> 0.107 |
| Flowing use [SYN] | 27/100 (0.27) | 90/100 (0.90) | +63 points | 0.225 -> 0.586 | 0.206 -> 0.128 |
| 2x lab noise [SYN] | 63/100 (0.63) | 89/100 (0.89) | +26 points | 0.348 -> 0.826 | 0.164 -> 0.191 |
| All five changes [SYN] | 37/100 (0.37) | 81/100 (0.81) | +44 points | 0.276 -> 0.810 | 0.236 -> 0.222 |
| **All 7 simulated** | **464/700 (0.663)** | **622/700 (0.889)** | **+22.6 points** | | |
| EPA Fig2b, 2.8036 mg/L [REAL-LAB] | yes (2.116-2.876) | yes (2.163-2.814) | same | 0.307 -> 0.263 | 0.086 -> 0.099 |
| Huang 2018, 0.250 ug/L [REAL-LAB] | no (0.723-1.014) | no (0.676-1.893) | same | 0.338 -> 1.029 | 1.219 -> 1.449 |

No case got worse on coverage; all 7 simulated cases improved. But 163 truths gained coverage and 5 lost it (one each in clean control, thicker wall, sealed wall, batch exposure, all-five changes). Error got worse in 5 of 7 cases and better in 2. The top-to-bottom interval ratio (q95/q05) grows by about 20% in clean control, thicker wall, sealed wall and batch, 44% in flowing use, 61% in 2x noise, and 71% in all five changes.

**Real lab sets.** On EPA Fig2b, all five still covers the measured 2.8036 mg/L, but barely: the top 2.814 is only 0.010 mg/L above it. Its interval is slightly narrower than off, and its wall posterior 0.204-0.295 cm sits inside the measured lab-pipe wall range 0.160-0.337 cm (0% outside). On Huang 2018, both settings miss the measured 0.250 ug/L. All five has a higher median (1.065, 4.3x high) than off (0.846, 3.4x high) and is twice as wide top-to-bottom. Huang does not report wall thickness, so the wall answer cannot be checked; 26.5% of the all-five wall posterior (0.250-0.368 cm) is above the measured range top of 0.337 cm.

**Warnings.** With all five on, MODEL MISMATCH fires 0/100 times in clean control, thicker wall, sealed wall and batch. It falls from 55 to 0 in flowing use, 26 to 19 in 2x noise, and 59 to 11 in all five changes. The 19/100 noise-only warnings are not wrong at the starting noise level, but noise alone can trigger them. EPA has no mismatch in either setting; Huang has mismatch in both. STAGNANT PROTOCOL fires with all five on both real lab sets, correctly, because both are lab series with no idle gap. It does not stop a misleading flow answer: ramp weight is 0.57 on EPA and 0.51 on Huang, with mean flowing fraction 0.30 and 0.32 on sealed stagnant tests.

## Cost

One process, same four custom example rows as `scripts/summary_speed.py`. Cold clears the ensemble and wall-check caches; warm is the median of 5 calls after one warm-up. Measured 20 December 2026.

| Run | All off | All five on | Added |
|---|---:|---:|---:|
| Forecast only (budget 0), cold | 0.24 s | 1.85 s | +1.60 s |
| Forecast only, warm | 0.06 s | 0.72 s | +0.66 s |
| With plan (budget 3), cold | 1.26 s | 4.49 s | +3.24 s |
| With plan, warm | 1.14 s | 3.66 s | +2.52 s |

In plain words: all five adds about **1.6 seconds** to the first forecast-only run and **0.7 seconds** to a repeat. With a plan, it adds about **3.2 seconds** to the first run (1.3 s becomes 4.5 s) and **2.5 seconds** to a repeat (1.1 s becomes 3.7 s).

## What it cannot fix

- Sealed outer wall (0.84), 2x lab noise (0.89) and all five changes (0.81) stay below 90%. No switch models a sealed outer wall or batch exposure. The wall option only varies 0.8-1.25x the entered wall, so a wall typed far wrong is not rescued.
- It has no real flowing-field validation and still fits a false flow picture on stagnant lab soak tests.
- On Huang 2018 it keeps MODEL MISMATCH and misses the measured value by about 4.3x. It cannot fix wrong inputs or a poor model fit, cannot make a forecast safe, and the upper 95% bound holds only 81% of all-five truths (`results/bias_study.md`).
- These numbers cover the 7 band-study cases and 2 real lab sets only. The ramp and wall stress studies have no paired all-five-vs-off row.

## Exact words if the button is built later

**Button label:** `Cautious mode (all five checks on)`

**Text under the button:** `Use this when you do not know which check fits. Turns on all five checks: uncertain wall, estimated lab noise, larger history ensemble, possible flowing use, and a rising flow ramp. The range gets wider and the run takes longer. It cannot fix a sealed outer wall, batch exposure, wrong data, or a poor model fit. On a lab soak test it can give a misleading flow answer.`

## Alternative and recommendation

**Alternative: leave it to the guide and ship no button.** `results/README.md` already maps what the user sees to the matching switch. It avoids turning on flow options for a stagnant lab series, keeps error lower on the clean control, and costs no extra seconds. The cost is that the user must read the table, and a multi-cause case needs the user to tick all five boxes.

**Recommendation: do not ship the cautious button now.** Keep defaults off and keep the guide. Coverage rises from 66.3% to 88.9% across all simulated cases, but the same data show 5 lost truths, worse error in 5 of 7 cases, wider intervals, a misleading flow answer on both real lab tests, and a miss on Huang. Revisit after a flow-safe cautious set is studied, or after real flowing-field data are available.
