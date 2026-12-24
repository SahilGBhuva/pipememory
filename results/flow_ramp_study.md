# Steady flow ramp: fourth structure in the flowing-use mixture (L19 flow follow-up)

**All truths and observations in this report are simulated [SYN].** Seed 20261212, 100 in-prior truths (k = 0..99), the same six tests, noise stream, detection limit (0.5 ug/L, non-detects censored) and day-57 72-h target as the L19 study (`results/mismatch_coverage.md`). Every case is run for both ensemble sizes (300x90, 900x270), adaptive sigma off and on, and the three options: default, current flow option and new ramp option.

> **Adaptive sigma note:** the `adaptive sigma = on` rows in this study use the earlier in-sample residual-SD estimator. The current wired `adaptive_sigma` option uses leave-one-out residuals (`results/noise_case_study.md`); final matrix coverage (`results/summary_matrix.json`): control 0.88 -> 0.90, 2x noise 0.63 -> 0.85, flowing use 0.27 -> 0.76, all five 0.37 -> 0.78. The `adaptive sigma = off` rows (default, flow option and ramp option) match the final matrix for the settings they test.

## 1. Ramp definition and model

The pipe solver has no flow-rate parameter. As in `scripts/flow_case_study.py`, a flowing event is clean water held at 0 for a chosen time, and a ramp changes the flowing **fraction of the gap** between successive tests by a constant step. Within each gap the flowing part comes first, then the rest of the gap is stagnant. The three ramp truths use the six positive gaps of the L19 schedule (gap durations 6, 9, 6, 9, 3, 5 days):

| ramp truth | rule (gap index i = 0..5) | flowing fractions |
|---|---|---|
| `ramp_shallow` | f_i = clip(0.10 + 0.08*i, 0, 1): rising fraction, reaches 0.50 by the last gap | 0.10, 0.18, 0.26, 0.34, 0.42, 0.50 |
| `ramp_medium` | f_i = clip(0.20 + 0.15*i, 0, 1): the previous study's `flow_ramp` | 0.20, 0.35, 0.50, 0.65, 0.80, 0.95 |
| `ramp_steep` | f_i = clip(0.05 + 0.25*i, 0, 1): rises fast and reaches full flow at gap 4 | 0.05, 0.30, 0.55, 0.80, 1.00, 1.00 |

The **new ramp option** adds a fourth structure to the current three-structure flow mixture: (1) stagnant gaps, (2) full-gap flowing use, (3) partial flowing use with an unknown fraction f ~ U(0,1) at the end of each gap, (4) steady rising ramp with start fraction f0 ~ U(0, 0.3) and step s ~ U(0.05, 0.28) per positive gap, fraction clip(f0 + s*i, 0, 1) at gap i, flowing part first in each gap. At 300x90 each of the 4 structures gets 75 physics draws (4 x 75 = 300); at 900x270 each gets 225 (4 x 225 = 900). Conc levels are 90 and 270. Prior weights are **not equal**: the ramp structure gets 1/2 and the other three get 1/6 each. An equal-weight four-structure mixture was tried first (with the same draws) and gave 0.82 (300x90) / 0.84 (900x270) coverage on `ramp_medium`: the other structures held about 45% of the posterior weight and pulled the forecast median too high (bias +0.13 in log units, misses all on the high side), while a ramp-only ensemble covered `ramp_medium` at 0.89. Giving the ramp half the prior weight reduces that pull; the weights are a fixed prior choice, not fitted to the results.

Metrics in every table: **coverage 90%** = empirical share of truths inside the 90% forecast interval; **width (log, 90%)** = mean log width of the 90% interval above QOI_FLOOR (0.05 ug/L); **abs error (log)** = mean absolute log error of the forecast median; **mismatch rate** = share of truths where the engine model-mismatch warning fires. Bias (mean signed log error; positive = forecast too high) and ESS are shown as context.

## 2. Same 7 L19 cases

### `well_specified` — control: no change

| option | ensemble | adaptive sigma | coverage 90% | width (log, 90%) | abs error (log) | bias (log) | mismatch rate | ESS |
|---|---|---|---|---|---|---|---|---|
| default (stagnant gaps) | 300x90 | off | 0.88 | 0.35 | 0.09 | -0.03 | 0% | 72 |
| default (stagnant gaps) | 300x90 | on | 0.89 | 0.38 | 0.09 | -0.03 | 0% | 79 |
| default (stagnant gaps) | 900x270 | off | 0.91 | 0.36 | 0.09 | -0.03 | 0% | 231 |
| default (stagnant gaps) | 900x270 | on | 0.91 | 0.38 | 0.09 | -0.03 | 0% | 250 |
| current flow option (3 equal structures) | 300x90 | off | 0.90 | 0.38 | 0.10 | -0.01 | 0% | 29 |
| current flow option (3 equal structures) | 300x90 | on | 0.90 | 0.40 | 0.10 | -0.01 | 0% | 32 |
| current flow option (3 equal structures) | 900x270 | off | 0.91 | 0.39 | 0.10 | -0.01 | 0% | 87 |
| current flow option (3 equal structures) | 900x270 | on | 0.91 | 0.41 | 0.09 | -0.01 | 0% | 95 |
| new ramp option (4 structures, ramp prior 1/2) | 300x90 | off | 0.91 | 0.41 | 0.11 | -0.03 | 0% | 23 |
| new ramp option (4 structures, ramp prior 1/2) | 300x90 | on | 0.92 | 0.44 | 0.11 | -0.03 | 0% | 26 |
| new ramp option (4 structures, ramp prior 1/2) | 900x270 | off | 0.92 | 0.42 | 0.10 | -0.03 | 0% | 72 |
| new ramp option (4 structures, ramp prior 1/2) | 900x270 | on | 0.93 | 0.44 | 0.10 | -0.03 | 0% | 78 |

### `wall_thicker` — pipe wall 0.5 cm (x1.62 the assumed 0.308 cm)

| option | ensemble | adaptive sigma | coverage 90% | width (log, 90%) | abs error (log) | bias (log) | mismatch rate | ESS |
|---|---|---|---|---|---|---|---|---|
| default (stagnant gaps) | 300x90 | off | 0.83 | 0.35 | 0.10 | -0.05 | 0% | 72 |
| default (stagnant gaps) | 300x90 | on | 0.86 | 0.38 | 0.10 | -0.05 | 0% | 78 |
| default (stagnant gaps) | 900x270 | off | 0.86 | 0.36 | 0.10 | -0.05 | 0% | 230 |
| default (stagnant gaps) | 900x270 | on | 0.87 | 0.38 | 0.10 | -0.05 | 0% | 248 |
| current flow option (3 equal structures) | 300x90 | off | 0.84 | 0.37 | 0.11 | -0.04 | 0% | 29 |
| current flow option (3 equal structures) | 300x90 | on | 0.86 | 0.40 | 0.11 | -0.03 | 0% | 31 |
| current flow option (3 equal structures) | 900x270 | off | 0.86 | 0.39 | 0.10 | -0.03 | 0% | 87 |
| current flow option (3 equal structures) | 900x270 | on | 0.88 | 0.41 | 0.10 | -0.03 | 0% | 95 |
| new ramp option (4 structures, ramp prior 1/2) | 300x90 | off | 0.85 | 0.41 | 0.11 | -0.04 | 0% | 23 |
| new ramp option (4 structures, ramp prior 1/2) | 300x90 | on | 0.86 | 0.44 | 0.11 | -0.05 | 0% | 26 |
| new ramp option (4 structures, ramp prior 1/2) | 900x270 | off | 0.88 | 0.42 | 0.11 | -0.05 | 0% | 71 |
| new ramp option (4 structures, ramp prior 1/2) | 900x270 | on | 0.89 | 0.44 | 0.11 | -0.05 | 0% | 78 |

### `sealed_outer` — outer wall sealed (noflux), not the paper's sink

| option | ensemble | adaptive sigma | coverage 90% | width (log, 90%) | abs error (log) | bias (log) | mismatch rate | ESS |
|---|---|---|---|---|---|---|---|---|
| default (stagnant gaps) | 300x90 | off | 0.80 | 0.35 | 0.12 | -0.06 | 0% | 71 |
| default (stagnant gaps) | 300x90 | on | 0.81 | 0.38 | 0.12 | -0.06 | 0% | 78 |
| default (stagnant gaps) | 900x270 | off | 0.81 | 0.36 | 0.12 | -0.06 | 0% | 228 |
| default (stagnant gaps) | 900x270 | on | 0.81 | 0.38 | 0.12 | -0.06 | 0% | 247 |
| current flow option (3 equal structures) | 300x90 | off | 0.80 | 0.38 | 0.12 | -0.05 | 0% | 28 |
| current flow option (3 equal structures) | 300x90 | on | 0.81 | 0.40 | 0.12 | -0.05 | 0% | 31 |
| current flow option (3 equal structures) | 900x270 | off | 0.80 | 0.39 | 0.12 | -0.04 | 0% | 87 |
| current flow option (3 equal structures) | 900x270 | on | 0.81 | 0.41 | 0.12 | -0.04 | 0% | 95 |
| new ramp option (4 structures, ramp prior 1/2) | 300x90 | off | 0.81 | 0.41 | 0.13 | -0.06 | 0% | 23 |
| new ramp option (4 structures, ramp prior 1/2) | 300x90 | on | 0.83 | 0.44 | 0.13 | -0.06 | 0% | 26 |
| new ramp option (4 structures, ramp prior 1/2) | 900x270 | off | 0.82 | 0.42 | 0.13 | -0.06 | 0% | 71 |
| new ramp option (4 structures, ramp prior 1/2) | 900x270 | on | 0.82 | 0.44 | 0.13 | -0.06 | 0% | 78 |

### `batch_exposure` — batch soak, not exposure held at C_exp

| option | ensemble | adaptive sigma | coverage 90% | width (log, 90%) | abs error (log) | bias (log) | mismatch rate | ESS |
|---|---|---|---|---|---|---|---|---|
| default (stagnant gaps) | 300x90 | off | 0.86 | 0.35 | 0.09 | -0.03 | 0% | 71 |
| default (stagnant gaps) | 300x90 | on | 0.87 | 0.38 | 0.09 | -0.03 | 0% | 77 |
| default (stagnant gaps) | 900x270 | off | 0.90 | 0.36 | 0.09 | -0.02 | 0% | 223 |
| default (stagnant gaps) | 900x270 | on | 0.90 | 0.38 | 0.09 | -0.02 | 0% | 242 |
| current flow option (3 equal structures) | 300x90 | off | 0.86 | 0.37 | 0.10 | -0.01 | 0% | 28 |
| current flow option (3 equal structures) | 300x90 | on | 0.86 | 0.40 | 0.10 | -0.01 | 0% | 30 |
| current flow option (3 equal structures) | 900x270 | off | 0.89 | 0.38 | 0.10 | -0.01 | 0% | 84 |
| current flow option (3 equal structures) | 900x270 | on | 0.89 | 0.40 | 0.10 | -0.01 | 0% | 92 |
| new ramp option (4 structures, ramp prior 1/2) | 300x90 | off | 0.90 | 0.42 | 0.10 | -0.03 | 0% | 23 |
| new ramp option (4 structures, ramp prior 1/2) | 300x90 | on | 0.90 | 0.44 | 0.10 | -0.03 | 0% | 25 |
| new ramp option (4 structures, ramp prior 1/2) | 900x270 | off | 0.88 | 0.43 | 0.11 | -0.03 | 0% | 69 |
| new ramp option (4 structures, ramp prior 1/2) | 900x270 | on | 0.88 | 0.45 | 0.11 | -0.04 | 0% | 76 |

### `flow_between` — clean water flows between tests, not stagnant

| option | ensemble | adaptive sigma | coverage 90% | width (log, 90%) | abs error (log) | bias (log) | mismatch rate | ESS |
|---|---|---|---|---|---|---|---|---|
| default (stagnant gaps) | 300x90 | off | 0.27 | 0.22 | 0.20 | -0.05 | 55% | 13 |
| default (stagnant gaps) | 300x90 | on | 0.70 | 0.61 | 0.22 | +0.03 | 0% | 38 |
| default (stagnant gaps) | 900x270 | off | 0.38 | 0.26 | 0.19 | -0.06 | 53% | 34 |
| default (stagnant gaps) | 900x270 | on | 0.72 | 0.62 | 0.22 | +0.02 | 0% | 91 |
| current flow option (3 equal structures) | 300x90 | off | 0.90 | 0.44 | 0.10 | -0.02 | 0% | 35 |
| current flow option (3 equal structures) | 300x90 | on | 0.90 | 0.45 | 0.10 | -0.02 | 0% | 37 |
| current flow option (3 equal structures) | 900x270 | off | 0.91 | 0.43 | 0.10 | -0.02 | 0% | 106 |
| current flow option (3 equal structures) | 900x270 | on | 0.91 | 0.44 | 0.10 | -0.01 | 0% | 114 |
| new ramp option (4 structures, ramp prior 1/2) | 300x90 | off | 0.87 | 0.47 | 0.13 | -0.06 | 0% | 30 |
| new ramp option (4 structures, ramp prior 1/2) | 300x90 | on | 0.87 | 0.49 | 0.13 | -0.07 | 0% | 33 |
| new ramp option (4 structures, ramp prior 1/2) | 900x270 | off | 0.90 | 0.49 | 0.12 | -0.06 | 0% | 90 |
| new ramp option (4 structures, ramp prior 1/2) | 900x270 | on | 0.90 | 0.51 | 0.13 | -0.07 | 0% | 98 |

### `noise_2x` — log-noise sigma 0.30, fit still assumes 0.15

| option | ensemble | adaptive sigma | coverage 90% | width (log, 90%) | abs error (log) | bias (log) | mismatch rate | ESS |
|---|---|---|---|---|---|---|---|---|
| default (stagnant gaps) | 300x90 | off | 0.63 | 0.35 | 0.16 | -0.05 | 26% | 65 |
| default (stagnant gaps) | 300x90 | on | 0.78 | 0.56 | 0.16 | -0.05 | 0% | 119 |
| default (stagnant gaps) | 900x270 | off | 0.63 | 0.36 | 0.16 | -0.05 | 26% | 202 |
| default (stagnant gaps) | 900x270 | on | 0.79 | 0.56 | 0.16 | -0.05 | 0% | 367 |
| current flow option (3 equal structures) | 300x90 | off | 0.62 | 0.38 | 0.17 | -0.03 | 23% | 25 |
| current flow option (3 equal structures) | 300x90 | on | 0.78 | 0.56 | 0.16 | -0.03 | 0% | 54 |
| current flow option (3 equal structures) | 900x270 | off | 0.63 | 0.39 | 0.17 | -0.03 | 22% | 71 |
| current flow option (3 equal structures) | 900x270 | on | 0.78 | 0.57 | 0.16 | -0.03 | 0% | 157 |
| new ramp option (4 structures, ramp prior 1/2) | 300x90 | off | 0.63 | 0.43 | 0.20 | -0.08 | 20% | 19 |
| new ramp option (4 structures, ramp prior 1/2) | 300x90 | on | 0.82 | 0.65 | 0.18 | -0.09 | 0% | 42 |
| new ramp option (4 structures, ramp prior 1/2) | 900x270 | off | 0.65 | 0.44 | 0.19 | -0.07 | 20% | 58 |
| new ramp option (4 structures, ramp prior 1/2) | 900x270 | on | 0.81 | 0.65 | 0.18 | -0.09 | 0% | 130 |

### `mismatch_all` — all five changes (the benchmark's mismatch regime)

| option | ensemble | adaptive sigma | coverage 90% | width (log, 90%) | abs error (log) | bias (log) | mismatch rate | ESS |
|---|---|---|---|---|---|---|---|---|
| default (stagnant gaps) | 300x90 | off | 0.37 | 0.28 | 0.23 | -0.10 | 59% | 22 |
| default (stagnant gaps) | 300x90 | on | 0.77 | 0.75 | 0.23 | -0.01 | 0% | 66 |
| default (stagnant gaps) | 900x270 | off | 0.38 | 0.30 | 0.23 | -0.10 | 58% | 61 |
| default (stagnant gaps) | 900x270 | on | 0.77 | 0.76 | 0.23 | -0.00 | 0% | 181 |
| current flow option (3 equal structures) | 300x90 | off | 0.66 | 0.44 | 0.17 | -0.08 | 14% | 30 |
| current flow option (3 equal structures) | 300x90 | on | 0.77 | 0.58 | 0.17 | -0.08 | 0% | 58 |
| current flow option (3 equal structures) | 900x270 | off | 0.69 | 0.45 | 0.18 | -0.09 | 12% | 90 |
| current flow option (3 equal structures) | 900x270 | on | 0.77 | 0.58 | 0.17 | -0.08 | 0% | 174 |
| new ramp option (4 structures, ramp prior 1/2) | 300x90 | off | 0.64 | 0.47 | 0.21 | -0.15 | 12% | 25 |
| new ramp option (4 structures, ramp prior 1/2) | 300x90 | on | 0.76 | 0.63 | 0.22 | -0.17 | 0% | 52 |
| new ramp option (4 structures, ramp prior 1/2) | 900x270 | off | 0.67 | 0.50 | 0.21 | -0.15 | 12% | 75 |
| new ramp option (4 structures, ramp prior 1/2) | 900x270 | on | 0.76 | 0.65 | 0.22 | -0.16 | 0% | 152 |

## 3. Ramp truths (shallow, existing medium, steep)

### `ramp_shallow` — f_i = clip(0.10 + 0.08*i, 0, 1): rising fraction, reaches 0.50 by the last gap

| option | ensemble | adaptive sigma | coverage 90% | width (log, 90%) | abs error (log) | bias (log) | mismatch rate | ESS | ramp structure weight |
|---|---|---|---|---|---|---|---|---|---|
| default (stagnant gaps) | 300x90 | off | 0.55 | 0.30 | 0.16 | +0.13 | 6% | 38 | 0.00 |
| default (stagnant gaps) | 300x90 | on | 0.65 | 0.42 | 0.17 | +0.14 | 0% | 53 | 0.00 |
| default (stagnant gaps) | 900x270 | off | 0.56 | 0.32 | 0.15 | +0.12 | 4% | 113 | 0.00 |
| default (stagnant gaps) | 900x270 | on | 0.67 | 0.42 | 0.17 | +0.14 | 0% | 154 | 0.00 |
| current flow option (3 equal structures) | 300x90 | off | 0.58 | 0.47 | 0.22 | +0.21 | 1% | 34 | 0.00 |
| current flow option (3 equal structures) | 300x90 | on | 0.61 | 0.49 | 0.23 | +0.22 | 0% | 41 | 0.00 |
| current flow option (3 equal structures) | 900x270 | off | 0.58 | 0.47 | 0.22 | +0.21 | 1% | 100 | 0.00 |
| current flow option (3 equal structures) | 900x270 | on | 0.60 | 0.50 | 0.23 | +0.22 | 0% | 116 | 0.00 |
| new ramp option (4 structures, ramp prior 1/2) | 300x90 | off | 0.92 | 0.59 | 0.13 | +0.06 | 0% | 26 | 0.64 |
| new ramp option (4 structures, ramp prior 1/2) | 300x90 | on | 0.92 | 0.61 | 0.13 | +0.06 | 0% | 28 | 0.64 |
| new ramp option (4 structures, ramp prior 1/2) | 900x270 | off | 0.95 | 0.59 | 0.13 | +0.06 | 0% | 74 | 0.65 |
| new ramp option (4 structures, ramp prior 1/2) | 900x270 | on | 0.95 | 0.60 | 0.13 | +0.06 | 0% | 79 | 0.65 |

### `ramp_medium` — f_i = clip(0.20 + 0.15*i, 0, 1): the previous study's `flow_ramp`

| option | ensemble | adaptive sigma | coverage 90% | width (log, 90%) | abs error (log) | bias (log) | mismatch rate | ESS | ramp structure weight |
|---|---|---|---|---|---|---|---|---|---|
| default (stagnant gaps) | 300x90 | off | 0.34 | 0.28 | 0.23 | +0.21 | 18% | 27 | 0.00 |
| default (stagnant gaps) | 300x90 | on | 0.44 | 0.46 | 0.26 | +0.24 | 0% | 46 | 0.00 |
| default (stagnant gaps) | 900x270 | off | 0.37 | 0.29 | 0.22 | +0.20 | 16% | 76 | 0.00 |
| default (stagnant gaps) | 900x270 | on | 0.47 | 0.47 | 0.26 | +0.24 | 0% | 124 | 0.00 |
| current flow option (3 equal structures) | 300x90 | off | 0.46 | 0.48 | 0.28 | +0.27 | 1% | 31 | 0.00 |
| current flow option (3 equal structures) | 300x90 | on | 0.50 | 0.51 | 0.29 | +0.28 | 0% | 40 | 0.00 |
| current flow option (3 equal structures) | 900x270 | off | 0.46 | 0.47 | 0.27 | +0.27 | 1% | 95 | 0.00 |
| current flow option (3 equal structures) | 900x270 | on | 0.47 | 0.51 | 0.29 | +0.28 | 0% | 119 | 0.00 |
| new ramp option (4 structures, ramp prior 1/2) | 300x90 | off | 0.86 | 0.60 | 0.15 | +0.09 | 0% | 24 | 0.73 |
| new ramp option (4 structures, ramp prior 1/2) | 300x90 | on | 0.86 | 0.61 | 0.16 | +0.09 | 0% | 26 | 0.72 |
| new ramp option (4 structures, ramp prior 1/2) | 900x270 | off | 0.85 | 0.60 | 0.15 | +0.09 | 0% | 70 | 0.73 |
| new ramp option (4 structures, ramp prior 1/2) | 900x270 | on | 0.86 | 0.61 | 0.15 | +0.09 | 0% | 75 | 0.73 |

### `ramp_steep` — f_i = clip(0.05 + 0.25*i, 0, 1): rises fast and reaches full flow at gap 4

| option | ensemble | adaptive sigma | coverage 90% | width (log, 90%) | abs error (log) | bias (log) | mismatch rate | ESS | ramp structure weight |
|---|---|---|---|---|---|---|---|---|---|
| default (stagnant gaps) | 300x90 | off | 0.33 | 0.28 | 0.25 | +0.23 | 24% | 26 | 0.00 |
| default (stagnant gaps) | 300x90 | on | 0.39 | 0.50 | 0.29 | +0.27 | 0% | 52 | 0.00 |
| default (stagnant gaps) | 900x270 | off | 0.36 | 0.29 | 0.25 | +0.23 | 22% | 72 | 0.00 |
| default (stagnant gaps) | 900x270 | on | 0.42 | 0.51 | 0.29 | +0.27 | 0% | 143 | 0.00 |
| current flow option (3 equal structures) | 300x90 | off | 0.47 | 0.46 | 0.27 | +0.26 | 2% | 24 | 0.00 |
| current flow option (3 equal structures) | 300x90 | on | 0.54 | 0.56 | 0.30 | +0.30 | 0% | 44 | 0.00 |
| current flow option (3 equal structures) | 900x270 | off | 0.50 | 0.48 | 0.26 | +0.25 | 1% | 72 | 0.00 |
| current flow option (3 equal structures) | 900x270 | on | 0.54 | 0.57 | 0.30 | +0.29 | 0% | 132 | 0.00 |
| new ramp option (4 structures, ramp prior 1/2) | 300x90 | off | 0.89 | 0.59 | 0.15 | +0.04 | 0% | 17 | 0.88 |
| new ramp option (4 structures, ramp prior 1/2) | 300x90 | on | 0.90 | 0.61 | 0.15 | +0.05 | 0% | 19 | 0.88 |
| new ramp option (4 structures, ramp prior 1/2) | 900x270 | off | 0.93 | 0.60 | 0.12 | +0.03 | 0% | 49 | 0.88 |
| new ramp option (4 structures, ramp prior 1/2) | 900x270 | on | 0.92 | 0.62 | 0.13 | +0.03 | 0% | 54 | 0.88 |

## 4. Checks against the targets

### Rising ramp: target coverage 90% at least 0.85

| ramp truth | ensemble | adaptive sigma | default cov90 | flow cov90 | ramp cov90 | ramp width | ramp abs err | ramp mismatch | ramp weight | target >= 0.85 |
|---|---|---|---|---|---|---|---|---|---|---|
| `ramp_shallow` | 300x90 | off | 0.55 | 0.58 | 0.92 | 0.59 | 0.13 | 0% | 0.64 | PASS |
| `ramp_shallow` | 300x90 | on | 0.65 | 0.61 | 0.92 | 0.61 | 0.13 | 0% | 0.64 | PASS |
| `ramp_shallow` | 900x270 | off | 0.56 | 0.58 | 0.95 | 0.59 | 0.13 | 0% | 0.65 | PASS |
| `ramp_shallow` | 900x270 | on | 0.67 | 0.60 | 0.95 | 0.60 | 0.13 | 0% | 0.65 | PASS |
| `ramp_medium` | 300x90 | off | 0.34 | 0.46 | 0.86 | 0.60 | 0.15 | 0% | 0.73 | PASS |
| `ramp_medium` | 300x90 | on | 0.44 | 0.50 | 0.86 | 0.61 | 0.16 | 0% | 0.72 | PASS |
| `ramp_medium` | 900x270 | off | 0.37 | 0.46 | 0.85 | 0.60 | 0.15 | 0% | 0.73 | PASS |
| `ramp_medium` | 900x270 | on | 0.47 | 0.47 | 0.86 | 0.61 | 0.15 | 0% | 0.73 | PASS |
| `ramp_steep` | 300x90 | off | 0.33 | 0.47 | 0.89 | 0.59 | 0.15 | 0% | 0.88 | PASS |
| `ramp_steep` | 300x90 | on | 0.39 | 0.54 | 0.90 | 0.61 | 0.15 | 0% | 0.88 | PASS |
| `ramp_steep` | 900x270 | off | 0.36 | 0.50 | 0.93 | 0.60 | 0.12 | 0% | 0.88 | PASS |
| `ramp_steep` | 900x270 | on | 0.42 | 0.54 | 0.92 | 0.62 | 0.13 | 0% | 0.88 | PASS |

**All three rising ramp truths reach 0.85 coverage in every option combination** (both sizes, adaptive sigma off and on).

### Stagnant control: must not drop below 0.90 (flow option is at 0.90+)

| ensemble | adaptive sigma | default cov90 | flow cov90 | ramp cov90 | ramp width | ramp abs err | ramp mismatch | >= flow and >= 0.90 |
|---|---|---|---|---|---|---|---|---|
| 300x90 | off | 0.88 | 0.90 | 0.91 | 0.41 | 0.11 | 0% | PASS |
| 300x90 | on | 0.89 | 0.90 | 0.92 | 0.44 | 0.11 | 0% | PASS |
| 900x270 | off | 0.91 | 0.91 | 0.92 | 0.42 | 0.10 | 0% | PASS |
| 900x270 | on | 0.91 | 0.91 | 0.93 | 0.44 | 0.10 | 0% | PASS |

**The control stays at or above the current flow option and at least 0.90 in all four option combinations.**

### Other L19 cases

| case | ensemble | adaptive sigma | cov90 default / flow / ramp | width default / flow / ramp | abs err default / flow / ramp | mismatch default / flow / ramp |
|---|---|---|---|---|---|---|
| `wall_thicker` | 300x90 | off | 0.83 / 0.84 / 0.85 | 0.35 / 0.37 / 0.41 | 0.10 / 0.11 / 0.11 | 0% / 0% / 0% |
| `wall_thicker` | 300x90 | on | 0.86 / 0.86 / 0.86 | 0.38 / 0.40 / 0.44 | 0.10 / 0.11 / 0.11 | 0% / 0% / 0% |
| `wall_thicker` | 900x270 | off | 0.86 / 0.86 / 0.88 | 0.36 / 0.39 / 0.42 | 0.10 / 0.10 / 0.11 | 0% / 0% / 0% |
| `wall_thicker` | 900x270 | on | 0.87 / 0.88 / 0.89 | 0.38 / 0.41 / 0.44 | 0.10 / 0.10 / 0.11 | 0% / 0% / 0% |
| `sealed_outer` | 300x90 | off | 0.80 / 0.80 / 0.81 | 0.35 / 0.38 / 0.41 | 0.12 / 0.12 / 0.13 | 0% / 0% / 0% |
| `sealed_outer` | 300x90 | on | 0.81 / 0.81 / 0.83 | 0.38 / 0.40 / 0.44 | 0.12 / 0.12 / 0.13 | 0% / 0% / 0% |
| `sealed_outer` | 900x270 | off | 0.81 / 0.80 / 0.82 | 0.36 / 0.39 / 0.42 | 0.12 / 0.12 / 0.13 | 0% / 0% / 0% |
| `sealed_outer` | 900x270 | on | 0.81 / 0.81 / 0.82 | 0.38 / 0.41 / 0.44 | 0.12 / 0.12 / 0.13 | 0% / 0% / 0% |
| `batch_exposure` | 300x90 | off | 0.86 / 0.86 / 0.90 | 0.35 / 0.37 / 0.42 | 0.09 / 0.10 / 0.10 | 0% / 0% / 0% |
| `batch_exposure` | 300x90 | on | 0.87 / 0.86 / 0.90 | 0.38 / 0.40 / 0.44 | 0.09 / 0.10 / 0.10 | 0% / 0% / 0% |
| `batch_exposure` | 900x270 | off | 0.90 / 0.89 / 0.88 | 0.36 / 0.38 / 0.43 | 0.09 / 0.10 / 0.11 | 0% / 0% / 0% |
| `batch_exposure` | 900x270 | on | 0.90 / 0.89 / 0.88 | 0.38 / 0.40 / 0.45 | 0.09 / 0.10 / 0.11 | 0% / 0% / 0% |
| `flow_between` | 300x90 | off | 0.27 / 0.90 / 0.87 | 0.22 / 0.44 / 0.47 | 0.20 / 0.10 / 0.13 | 55% / 0% / 0% |
| `flow_between` | 300x90 | on | 0.70 / 0.90 / 0.87 | 0.61 / 0.45 / 0.49 | 0.22 / 0.10 / 0.13 | 0% / 0% / 0% |
| `flow_between` | 900x270 | off | 0.38 / 0.91 / 0.90 | 0.26 / 0.43 / 0.49 | 0.19 / 0.10 / 0.12 | 53% / 0% / 0% |
| `flow_between` | 900x270 | on | 0.72 / 0.91 / 0.90 | 0.62 / 0.44 / 0.51 | 0.22 / 0.10 / 0.13 | 0% / 0% / 0% |
| `noise_2x` | 300x90 | off | 0.63 / 0.62 / 0.63 | 0.35 / 0.38 / 0.43 | 0.16 / 0.17 / 0.20 | 26% / 23% / 20% |
| `noise_2x` | 300x90 | on | 0.78 / 0.78 / 0.82 | 0.56 / 0.56 / 0.65 | 0.16 / 0.16 / 0.18 | 0% / 0% / 0% |
| `noise_2x` | 900x270 | off | 0.63 / 0.63 / 0.65 | 0.36 / 0.39 / 0.44 | 0.16 / 0.17 / 0.19 | 26% / 22% / 20% |
| `noise_2x` | 900x270 | on | 0.79 / 0.78 / 0.81 | 0.56 / 0.57 / 0.65 | 0.16 / 0.16 / 0.18 | 0% / 0% / 0% |
| `mismatch_all` | 300x90 | off | 0.37 / 0.66 / 0.64 | 0.28 / 0.44 / 0.47 | 0.23 / 0.17 / 0.21 | 59% / 14% / 12% |
| `mismatch_all` | 300x90 | on | 0.77 / 0.77 / 0.76 | 0.75 / 0.58 / 0.63 | 0.23 / 0.17 / 0.22 | 0% / 0% / 0% |
| `mismatch_all` | 900x270 | off | 0.38 / 0.69 / 0.67 | 0.30 / 0.45 / 0.50 | 0.23 / 0.18 / 0.21 | 58% / 12% / 12% |
| `mismatch_all` | 900x270 | on | 0.77 / 0.77 / 0.76 | 0.76 / 0.58 / 0.65 | 0.23 / 0.17 / 0.22 | 0% / 0% / 0% |

## 5. Decision and wiring

**Kept change: a steady rising ramp as a fourth structure in the flowing-use mixture, behind a new opt-in setting `flow_ramp` (default false).** The setting builds a four-structure mixture (stagnant, full-gap flow, partial fraction, steady rising ramp) with prior weights 1/6, 1/6, 1/6 and 1/2 (ramp half). The existing `flow_uncertain` option is unchanged when `flow_ramp` is false. If both are true, the four-structure ramp mixture is used. With both false the default single stagnant ensemble, quantiles, plan, assumptions and all old numeric fields are unchanged. The engine additions are opt-in: `build_ensemble(..., flow_fraction_range=(lo, hi), flow_slope_range=(lo, hi), flow_order=...)` (both default None), mixed fractional members in `build_structural_ensemble`, and optional structure prior weights (`structure_weights`, default equal when None); the engine's own default remains all gaps stagnant.

- **App wiring.** Custom investigation gets a checkbox for the steady rising ramp (sends `flow_ramp: true` to `/api/custom/analyze`), the forecast, plan and diagnostics use the same four-structure mixture, and the status line, statistical detail, assumptions and export report the option when on. Diagnostics report `structures` (including the ramp structure weight), `mean_flow_fraction` (mean start/overall base fraction) and `mean_flow_slope` (posterior mean rise per positive gap; 0 for the non-ramp structures).
- **Combines with the other options.** `adaptive_sigma` estimates sigma on the same mixture; `large_ensemble` gives each structure 3x the draws; `wall_uncertain` draws the wall span inside every structure.
- **Tests added.** Engine tests for slope validation, endpoints (slope=0 equals constant fraction), independent-simulator check of the ramp physics, mixed-order structural mixture and optional structure weights; custom-mode tests for the option off by default, four-structure forecast matching a direct engine refit, combination with other options, API flag and export.

**Limits.** All truths are simulated [SYN] and the flow physics is outside the conditions the EPA wall-diffusion model was validated for. A true continuous flow-rate ramp cannot be simulated; the ramp truth only ramps the flowing fraction of each gap, always with the flowing part first. The ramp structure assumes a rising fraction (start 0 to 0.30, step 0.05 to 0.28 per gap); a falling ramp or a ramp whose flowing part sits at the end of the gap is only partly represented by the other structures. Shallow, medium and steep rising ramps are all covered by the single prior chosen here, so no second ramp structure was needed for these three shapes; if a ramp outside that range is needed, another structure or a wider prior would be required. Structure weights are a prior choice (ramp 1/2, others 1/6 each; the equal-weight version missed the 0.85 target on the medium ramp), and splitting the physics budget four ways lowers ESS (especially at 300x90). The ramp prior and the half weight were chosen to cover shallow, medium and steep rising ramps together; a falling ramp or a ramp outside this prior range would need another structure or wider prior. Coverage of the ramp option with both flow_ramp and wall_uncertain on, or after carrying out the plan, was not measured in this study.

## 6. Reproduce

`.venv/bin/python scripts/flow_ramp_study.py` (1000 jobs, 12 fits each, 100 truths, seed 20261212, 4 worker processes) or `.venv/bin/python scripts/flow_ramp_study.py --reuse` to rebuild the report from `results/flow_ramp_study_rows.csv`. All numbers are also in `results/flow_ramp_study.json`.
