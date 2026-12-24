# Flowing-use case: cause of under-coverage and candidate fixes (L19 flow follow-up)

**All truths and observations in this report are simulated [SYN].** Seed 20261212, 100 in-prior truths (k = 0..99), the same six tests, noise stream, detection limit (0.5 ug/L, non-detects censored) and day-57 72-h target as the L19 study (`results/mismatch_coverage.md`).

> **Adaptive sigma note:** the adaptive sigma on rows and the `sigma est.` on rows in this study use the earlier in-sample residual-SD estimator. The current wired `adaptive_sigma` option uses leave-one-out residuals (`results/noise_case_study.md`); final matrix coverage (`results/summary_matrix.json`): control 0.88 -> 0.90, 2x noise 0.63 -> 0.85, flowing use 0.27 -> 0.76, all five 0.37 -> 0.78. The fixed-sigma rows are unchanged.

## 1. What is wrong with the flowing-use case

In the L19 benchmark the flowing-use truth (`flow_between`) uses clean water between tests: before each test the pipe is flushed and then left stagnant for 72 h, and between one test and the next the line is in normal use (clean water flow, inner water held at 0) instead of standing stagnant. The default inference model assumes stagnant gaps. The pipe solver has no flow-rate parameter, so a flowing event is clean water held at 0 for a chosen time; the extra shapes vary WHEN flow occurs in each gap (first half, second half, or a rising fraction across gaps).

### Default model across truth shapes (adaptive sigma off, fixed sigma 0.15)

| model | ensemble | cov90 | cov50 | width90 | bias | abs err | err SD | width/implied | re-centred cov90 | width-only cov90 | miss low / high | chi2 | mismatch | ESS |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| default (stagnant gaps) | 300x90 | 0.88 | 0.45 | 0.35 | -0.03 | 0.09 | 0.11 | 0.97 | 0.91 | 0.88 | 11% / 1% | 3.9 | 0% | 72 |
| default (stagnant gaps) | 900x270 | 0.91 | 0.48 | 0.36 | -0.03 | 0.09 | 0.11 | 0.98 | 0.89 | 0.90 | 8% / 1% | 3.7 | 0% | 231 |

**flow_steady** — every gap fully flowing (L19 flow_between)

| model | ensemble | cov90 | cov50 | width90 | bias | abs err | err SD | width/implied | re-centred cov90 | width-only cov90 | miss low / high | chi2 | mismatch | ESS |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| default (stagnant gaps) | 300x90 | 0.27 | 0.09 | 0.22 | -0.05 | 0.20 | 0.24 | 0.28 | 0.23 | 0.28 | 41% / 32% | 29.9 | 55% | 13 |
| oracle: full-gap flow only | 300x90 | 0.91 | 0.58 | 0.43 | -0.00 | 0.09 | 0.13 | 1.05 | 0.89 | 0.94 | 6% / 3% | 3.2 | 0% | 59 |

**flow_stop** — flowing first half of each gap, then stagnant (use stops part-way)

| model | ensemble | cov90 | cov50 | width90 | bias | abs err | err SD | width/implied | re-centred cov90 | width-only cov90 | miss low / high | chi2 | mismatch | ESS |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| default (stagnant gaps) | 300x90 | 0.54 | 0.22 | 0.27 | -0.03 | 0.14 | 0.18 | 0.46 | 0.55 | 0.54 | 22% / 24% | 15.0 | 24% | 26 |
| oracle: full-gap flow only | 300x90 | 0.81 | 0.29 | 0.42 | +0.12 | 0.14 | 0.14 | 0.92 | 0.87 | 0.78 | 2% / 17% | 4.2 | 1% | 51 |

**flow_start** — stagnant first half of each gap, then flowing (use starts part-way)

| model | ensemble | cov90 | cov50 | width90 | bias | abs err | err SD | width/implied | re-centred cov90 | width-only cov90 | miss low / high | chi2 | mismatch | ESS |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| default (stagnant gaps) | 300x90 | 0.45 | 0.17 | 0.26 | -0.11 | 0.17 | 0.18 | 0.44 | 0.51 | 0.36 | 45% / 10% | 16.8 | 24% | 22 |
| oracle: full-gap flow only | 300x90 | 0.92 | 0.54 | 0.43 | +0.03 | 0.10 | 0.12 | 1.07 | 0.91 | 0.93 | 5% / 3% | 3.5 | 0% | 55 |

**flow_ramp** — flowing fraction of each gap rises 0.20, 0.35, 0.50, ... (capped at 1)

| model | ensemble | cov90 | cov50 | width90 | bias | abs err | err SD | width/implied | re-centred cov90 | width-only cov90 | miss low / high | chi2 | mismatch | ESS |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| default (stagnant gaps) | 300x90 | 0.34 | 0.21 | 0.28 | +0.21 | 0.23 | 0.20 | 0.42 | 0.48 | 0.37 | 2% / 64% | 13.8 | 18% | 27 |
| oracle: full-gap flow only | 300x90 | 0.36 | 0.05 | 0.48 | +0.33 | 0.33 | 0.17 | 0.88 | 0.82 | 0.29 | 0% / 64% | 7.0 | 2% | 46 |

Reading the table:
- `width/implied` compares the 90% interval width with the width a calibrated Gaussian interval would need for the observed error scatter (2 x 1.645 x error SD). About 1 is calibrated; far below 1 is too narrow.
- `re-centred cov90` shifts the interval by the group's mean bias, so it asks whether the width would cover if the centre were right. `width-only cov90` keeps the width and centres it on each truth; it measures width adequacy alone.
- `mismatch` is the engine's model-mismatch warning; `miss low / high` splits the 10% misses by side.

### Cause (measured)

- **The profile shape is the root cause.** The default model is calibrated on the stagnant control (cov90 0.88, width 0.35, abs err 0.09, width/implied 0.97, mismatch 0%, chi2 3.9). On full-gap flow (`flow_steady`) it fails: cov90 0.27 (cov50 0.09), width 0.22 (control 0.35), abs err 0.20 (control 0.09), mismatch 55%, chi2 29.9. The larger 900x270 ensemble gives cov90 0.38, width 0.26, abs err 0.19, mismatch 53%: more draws do not repair a wrong profile.
- **Both centre and width are wrong.** On `flow_steady` the default model's signed errors are large (error SD 0.24 vs control 0.11; abs err 0.20), and the interval is too narrow for them (width 0.22 vs implied 0.80; width/implied 0.28). Re-centring the interval on the mean bias barely helps (re-centred cov90 0.23); keeping the width and centring it on each truth also fails (width-only cov90 0.28). Misses fall on both sides (41% below / 32% above): the wrong model is over-confident, not just shifted.
- **Widening sigma hides the bias.** With the adaptive-sigma option on, default-model cov90 rises to 0.70 (300x90) / 0.72 (900x270) only because sigma jumps to about 0.36 and the width doubles to 0.61 / 0.62; the median error gets no better (abs err 0.22 / 0.22), width/implied stays 0.70 / 0.73, and the mismatch flag never fires.
- **Fitting the shape fixes centre and width.** With the correct shape (`flow_oracle`, full-gap flow assumed), the same data give cov90 0.91, width 0.43, abs err 0.09, width/implied 1.05, width-only cov90 0.94, chi2 3.2, mismatch 0%. The information is in the data; the assumed profile is the block.
- **Shape variants.** When flow stops part-way (`flow_stop`) the default gives cov90 0.54 (width/implied 0.46, bias -0.03); when it starts part-way (`flow_start`) cov90 0.45 (width/implied 0.44, bias -0.11). The full-gap oracle fixes `flow_start` (cov90 0.92) but is off-centre on `flow_stop` (bias +0.12), so the TIMING inside the gap matters too. The approximate ramp (`flow_ramp`) has cov90 0.34, bias +0.21; the full-gap oracle gives cov90 0.36 and bias +0.33.

## 2. Candidate fixes

- **flow_mix: stagnant + full-gap flow**
- **flow_frac_only: uniform flow fraction f (no stagnant point)**
- **flow_stag_frac: stagnant + uniform flow fraction f**
- **flow_mix3: stagnant + full-gap flow + uniform flow fraction f**
- The two sizes are the app's ensembles: 300x90 (default) and 900x270 (larger ensemble). `sigma est.` off/on is the adaptive-sigma option (estimated lab noise from residuals, never below 0.15). Equal prior weight per structure in every mixture; `est. flow frac` is the posterior mean effective flowing fraction per gap (full-gap flow counts as 1, stagnant as 0, partial as its draw f).

### Flow truth (`flow_steady`): options off/on

| model | ensemble | sigma est. | cov90 | cov50 | width90 | bias | abs err | width/implied | mismatch | ESS | sigma raised | mean est. flow frac; structure weights |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| default (stagnant gaps) | 300x90 | off | 0.27 | 0.09 | 0.22 | -0.05 | 0.20 | 0.28 | 55% | 13 | 0% | 0.00; stag 1.00 / full 0.00 / part 0.00 |
| default (stagnant gaps) | 300x90 | on | 0.70 | 0.24 | 0.61 | +0.03 | 0.22 | 0.70 | 0% | 38 | 97% | 0.00; stag 1.00 / full 0.00 / part 0.00 |
| default (stagnant gaps) | 900x270 | off | 0.38 | 0.14 | 0.26 | -0.06 | 0.19 | 0.34 | 53% | 34 | 0% | 0.00; stag 1.00 / full 0.00 / part 0.00 |
| default (stagnant gaps) | 900x270 | on | 0.72 | 0.24 | 0.62 | +0.02 | 0.22 | 0.73 | 0% | 91 | 97% | 0.00; stag 1.00 / full 0.00 / part 0.00 |
| oracle: full-gap flow only | 300x90 | off | 0.91 | 0.58 | 0.43 | -0.00 | 0.09 | 1.05 | 0% | 59 | 0% | 1.00; stag 0.00 / full 1.00 / part 0.00 |
| oracle: full-gap flow only | 300x90 | on | 0.91 | 0.60 | 0.45 | -0.00 | 0.09 | 1.05 | 0% | 63 | 25% | 1.00; stag 0.00 / full 1.00 / part 0.00 |
| flow_mix: stagnant + full-gap flow | 300x90 | off | 0.90 | 0.55 | 0.44 | -0.01 | 0.09 | 1.04 | 0% | 31 | 0% | 0.99; stag 0.01 / full 0.99 / part 0.00 |
| flow_mix: stagnant + full-gap flow | 300x90 | on | 0.90 | 0.56 | 0.46 | -0.01 | 0.10 | 1.05 | 0% | 33 | 22% | 0.98; stag 0.02 / full 0.98 / part 0.00 |
| flow_mix: stagnant + full-gap flow | 900x270 | off | 0.91 | 0.59 | 0.45 | -0.01 | 0.09 | 1.06 | 0% | 93 | 0% | 0.99; stag 0.01 / full 0.99 / part 0.00 |
| flow_mix: stagnant + full-gap flow | 900x270 | on | 0.91 | 0.60 | 0.47 | -0.00 | 0.10 | 1.04 | 0% | 101 | 25% | 0.98; stag 0.02 / full 0.98 / part 0.00 |
| flow_frac_only: uniform flow fraction f (no stagnant point) | 300x90 | off | 0.86 | 0.43 | 0.40 | -0.02 | 0.11 | 0.87 | 0% | 46 | 0% | 0.65; stag 0.00 / full 0.00 / part 0.00 |
| flow_frac_only: uniform flow fraction f (no stagnant point) | 300x90 | on | 0.86 | 0.45 | 0.42 | -0.02 | 0.11 | 0.86 | 0% | 50 | 31% | 0.65; stag 0.00 / full 0.00 / part 0.00 |
| flow_frac_only: uniform flow fraction f (no stagnant point) | 900x270 | off | 0.89 | 0.49 | 0.42 | -0.02 | 0.10 | 0.95 | 0% | 137 | 0% | 0.66; stag 0.00 / full 0.00 / part 0.00 |
| flow_frac_only: uniform flow fraction f (no stagnant point) | 900x270 | on | 0.89 | 0.47 | 0.43 | -0.02 | 0.11 | 0.92 | 0% | 149 | 28% | 0.65; stag 0.00 / full 0.00 / part 0.00 |
| flow_stag_frac: stagnant + uniform flow fraction f | 300x90 | off | 0.80 | 0.43 | 0.38 | -0.02 | 0.11 | 0.84 | 0% | 24 | 0% | 0.64; stag 0.01 / full 0.00 / part 0.99 |
| flow_stag_frac: stagnant + uniform flow fraction f | 300x90 | on | 0.81 | 0.44 | 0.40 | -0.02 | 0.11 | 0.84 | 0% | 26 | 32% | 0.63; stag 0.01 / full 0.00 / part 0.99 |
| flow_stag_frac: stagnant + uniform flow fraction f | 900x270 | off | 0.87 | 0.45 | 0.39 | -0.02 | 0.10 | 0.85 | 0% | 71 | 0% | 0.66; stag 0.01 / full 0.00 / part 0.99 |
| flow_stag_frac: stagnant + uniform flow fraction f | 900x270 | on | 0.87 | 0.43 | 0.41 | -0.02 | 0.11 | 0.85 | 0% | 78 | 31% | 0.65; stag 0.01 / full 0.00 / part 0.99 |
| flow_mix3: stagnant + full-gap flow + uniform flow fraction f | 300x90 | off | 0.90 | 0.53 | 0.44 | -0.02 | 0.10 | 1.00 | 0% | 35 | 0% | 0.84; stag 0.01 / full 0.61 / part 0.39 |
| flow_mix3: stagnant + full-gap flow + uniform flow fraction f | 300x90 | on | 0.90 | 0.53 | 0.45 | -0.02 | 0.10 | 0.98 | 0% | 37 | 24% | 0.84; stag 0.01 / full 0.61 / part 0.39 |
| flow_mix3: stagnant + full-gap flow + uniform flow fraction f | 900x270 | off | 0.91 | 0.54 | 0.43 | -0.02 | 0.10 | 0.99 | 0% | 106 | 0% | 0.84; stag 0.01 / full 0.60 / part 0.39 |
| flow_mix3: stagnant + full-gap flow + uniform flow fraction f | 900x270 | on | 0.91 | 0.55 | 0.44 | -0.01 | 0.10 | 0.98 | 0% | 114 | 25% | 0.84; stag 0.01 / full 0.60 / part 0.39 |

### Stagnant control: options off/on

| model | ensemble | sigma est. | cov90 | cov50 | width90 | bias | abs err | width/implied | mismatch | ESS | sigma raised | mean est. flow frac; structure weights |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| default (stagnant gaps) | 300x90 | off | 0.88 | 0.45 | 0.35 | -0.03 | 0.09 | 0.97 | 0% | 72 | 0% | 0.00; stag 1.00 / full 0.00 / part 0.00 |
| default (stagnant gaps) | 300x90 | on | 0.89 | 0.49 | 0.38 | -0.03 | 0.09 | 1.04 | 0% | 79 | 31% | 0.00; stag 1.00 / full 0.00 / part 0.00 |
| default (stagnant gaps) | 900x270 | off | 0.91 | 0.48 | 0.36 | -0.03 | 0.09 | 0.98 | 0% | 231 | 0% | 0.00; stag 1.00 / full 0.00 / part 0.00 |
| default (stagnant gaps) | 900x270 | on | 0.91 | 0.53 | 0.38 | -0.03 | 0.09 | 1.04 | 0% | 250 | 31% | 0.00; stag 1.00 / full 0.00 / part 0.00 |
| oracle: full-gap flow only | 300x90 | off | 0.29 | 0.11 | 0.24 | -0.03 | 0.23 | 0.27 | 47% | 11 | 0% | 1.00; stag 0.00 / full 1.00 / part 0.00 |
| oracle: full-gap flow only | 300x90 | on | 0.64 | 0.18 | 0.63 | -0.11 | 0.27 | 0.61 | 0% | 48 | 94% | 1.00; stag 0.00 / full 1.00 / part 0.00 |
| flow_mix: stagnant + full-gap flow | 300x90 | off | 0.85 | 0.44 | 0.37 | -0.02 | 0.10 | 0.92 | 0% | 38 | 0% | 0.04; stag 0.96 / full 0.04 / part 0.00 |
| flow_mix: stagnant + full-gap flow | 300x90 | on | 0.87 | 0.47 | 0.39 | -0.02 | 0.10 | 0.98 | 0% | 42 | 29% | 0.04; stag 0.96 / full 0.04 / part 0.00 |
| flow_mix: stagnant + full-gap flow | 900x270 | off | 0.90 | 0.46 | 0.38 | -0.02 | 0.10 | 0.96 | 0% | 115 | 0% | 0.04; stag 0.96 / full 0.04 / part 0.00 |
| flow_mix: stagnant + full-gap flow | 900x270 | on | 0.90 | 0.50 | 0.40 | -0.02 | 0.10 | 1.02 | 0% | 126 | 29% | 0.04; stag 0.96 / full 0.04 / part 0.00 |
| flow_frac_only: uniform flow fraction f (no stagnant point) | 300x90 | off | 0.69 | 0.31 | 0.35 | +0.03 | 0.14 | 0.66 | 1% | 17 | 0% | 0.12; stag 0.00 / full 0.00 / part 0.00 |
| flow_frac_only: uniform flow fraction f (no stagnant point) | 300x90 | on | 0.71 | 0.30 | 0.39 | +0.02 | 0.15 | 0.68 | 0% | 22 | 56% | 0.14; stag 0.00 / full 0.00 / part 0.00 |
| flow_frac_only: uniform flow fraction f (no stagnant point) | 900x270 | off | 0.75 | 0.31 | 0.36 | +0.03 | 0.13 | 0.70 | 1% | 50 | 0% | 0.12; stag 0.00 / full 0.00 / part 0.00 |
| flow_frac_only: uniform flow fraction f (no stagnant point) | 900x270 | on | 0.76 | 0.33 | 0.39 | +0.03 | 0.13 | 0.73 | 0% | 62 | 52% | 0.13; stag 0.00 / full 0.00 / part 0.00 |
| flow_stag_frac: stagnant + uniform flow fraction f | 300x90 | off | 0.86 | 0.44 | 0.37 | -0.01 | 0.10 | 0.93 | 0% | 42 | 0% | 0.03; stag 0.86 / full 0.00 / part 0.14 |
| flow_stag_frac: stagnant + uniform flow fraction f | 300x90 | on | 0.88 | 0.45 | 0.39 | -0.01 | 0.10 | 0.98 | 0% | 46 | 29% | 0.04; stag 0.86 / full 0.00 / part 0.14 |
| flow_stag_frac: stagnant + uniform flow fraction f | 900x270 | off | 0.89 | 0.47 | 0.38 | -0.01 | 0.10 | 0.98 | 0% | 129 | 0% | 0.04; stag 0.85 / full 0.00 / part 0.15 |
| flow_stag_frac: stagnant + uniform flow fraction f | 900x270 | on | 0.90 | 0.50 | 0.40 | -0.01 | 0.10 | 1.03 | 0% | 140 | 29% | 0.04; stag 0.85 / full 0.00 / part 0.15 |
| flow_mix3: stagnant + full-gap flow + uniform flow fraction f | 300x90 | off | 0.90 | 0.43 | 0.38 | -0.01 | 0.10 | 0.94 | 0% | 29 | 0% | 0.05; stag 0.87 / full 0.02 / part 0.11 |
| flow_mix3: stagnant + full-gap flow + uniform flow fraction f | 300x90 | on | 0.90 | 0.46 | 0.40 | -0.01 | 0.10 | 1.00 | 0% | 32 | 29% | 0.05; stag 0.87 / full 0.02 / part 0.11 |
| flow_mix3: stagnant + full-gap flow + uniform flow fraction f | 900x270 | off | 0.91 | 0.48 | 0.39 | -0.01 | 0.10 | 0.99 | 0% | 87 | 0% | 0.05; stag 0.84 / full 0.02 / part 0.14 |
| flow_mix3: stagnant + full-gap flow + uniform flow fraction f | 900x270 | on | 0.91 | 0.51 | 0.41 | -0.01 | 0.09 | 1.04 | 0% | 95 | 29% | 0.05; stag 0.84 / full 0.02 / part 0.14 |

### Shape variants (adaptive sigma off; coverage / width / abs err / est. flow fraction)

| truth shape | model | ensemble | cov90 | width90 | abs err | bias | width/implied | mismatch | ESS | est. flow frac |
|---|---|---|---|---|---|---|---|---|---|---|
| control, every gap stagnant (validated condition) | default (stagnant gaps) | 300x90 | 0.88 | 0.35 | 0.09 | -0.03 | 0.97 | 0.00 | 72 | 0.00 |
| control, every gap stagnant (validated condition) | default (stagnant gaps) | 900x270 | 0.91 | 0.36 | 0.09 | -0.03 | 0.98 | 0.00 | 231 | 0.00 |
| control, every gap stagnant (validated condition) | flow_mix: stagnant + full-gap flow | 300x90 | 0.85 | 0.37 | 0.10 | -0.02 | 0.92 | 0.00 | 38 | 0.04 |
| control, every gap stagnant (validated condition) | flow_mix: stagnant + full-gap flow | 900x270 | 0.90 | 0.38 | 0.10 | -0.02 | 0.96 | 0.00 | 115 | 0.04 |
| control, every gap stagnant (validated condition) | flow_stag_frac: stagnant + uniform flow fraction f | 300x90 | 0.86 | 0.37 | 0.10 | -0.01 | 0.93 | 0.00 | 42 | 0.03 |
| control, every gap stagnant (validated condition) | flow_stag_frac: stagnant + uniform flow fraction f | 900x270 | 0.89 | 0.38 | 0.10 | -0.01 | 0.98 | 0.00 | 129 | 0.04 |
| control, every gap stagnant (validated condition) | flow_mix3: stagnant + full-gap flow + uniform flow fraction f | 300x90 | 0.90 | 0.38 | 0.10 | -0.01 | 0.94 | 0.00 | 29 | 0.05 |
| control, every gap stagnant (validated condition) | flow_mix3: stagnant + full-gap flow + uniform flow fraction f | 900x270 | 0.91 | 0.39 | 0.10 | -0.01 | 0.99 | 0.00 | 87 | 0.05 |
| every gap fully flowing (L19 flow_between) | default (stagnant gaps) | 300x90 | 0.27 | 0.22 | 0.20 | -0.05 | 0.28 | 0.55 | 13 | 0.00 |
| every gap fully flowing (L19 flow_between) | default (stagnant gaps) | 900x270 | 0.38 | 0.26 | 0.19 | -0.06 | 0.34 | 0.53 | 34 | 0.00 |
| every gap fully flowing (L19 flow_between) | flow_mix: stagnant + full-gap flow | 300x90 | 0.90 | 0.44 | 0.09 | -0.01 | 1.04 | 0.00 | 31 | 0.99 |
| every gap fully flowing (L19 flow_between) | flow_mix: stagnant + full-gap flow | 900x270 | 0.91 | 0.45 | 0.09 | -0.01 | 1.06 | 0.00 | 93 | 0.99 |
| every gap fully flowing (L19 flow_between) | flow_stag_frac: stagnant + uniform flow fraction f | 300x90 | 0.80 | 0.38 | 0.11 | -0.02 | 0.84 | 0.00 | 24 | 0.64 |
| every gap fully flowing (L19 flow_between) | flow_stag_frac: stagnant + uniform flow fraction f | 900x270 | 0.87 | 0.39 | 0.10 | -0.02 | 0.85 | 0.00 | 71 | 0.66 |
| every gap fully flowing (L19 flow_between) | flow_mix3: stagnant + full-gap flow + uniform flow fraction f | 300x90 | 0.90 | 0.44 | 0.10 | -0.02 | 1.00 | 0.00 | 35 | 0.84 |
| every gap fully flowing (L19 flow_between) | flow_mix3: stagnant + full-gap flow + uniform flow fraction f | 900x270 | 0.91 | 0.43 | 0.10 | -0.02 | 0.99 | 0.00 | 106 | 0.84 |
| flowing first half of each gap, then stagnant (use stops part-way) | default (stagnant gaps) | 300x90 | 0.54 | 0.27 | 0.14 | -0.03 | 0.46 | 0.24 | 26 | 0.00 |
| flowing first half of each gap, then stagnant (use stops part-way) | default (stagnant gaps) | 900x270 | 0.60 | 0.29 | 0.14 | -0.03 | 0.52 | 0.22 | 71 | 0.00 |
| flowing first half of each gap, then stagnant (use stops part-way) | flow_mix: stagnant + full-gap flow | 300x90 | 0.82 | 0.46 | 0.14 | +0.10 | 0.90 | 0.01 | 32 | 0.84 |
| flowing first half of each gap, then stagnant (use stops part-way) | flow_mix: stagnant + full-gap flow | 900x270 | 0.84 | 0.46 | 0.15 | +0.09 | 0.89 | 0.01 | 98 | 0.84 |
| flowing first half of each gap, then stagnant (use stops part-way) | flow_stag_frac: stagnant + uniform flow fraction f | 300x90 | 0.84 | 0.43 | 0.12 | +0.06 | 0.92 | 0.00 | 32 | 0.50 |
| flowing first half of each gap, then stagnant (use stops part-way) | flow_stag_frac: stagnant + uniform flow fraction f | 900x270 | 0.88 | 0.43 | 0.12 | +0.06 | 0.93 | 0.00 | 95 | 0.50 |
| flowing first half of each gap, then stagnant (use stops part-way) | flow_mix3: stagnant + full-gap flow + uniform flow fraction f | 300x90 | 0.86 | 0.44 | 0.13 | +0.07 | 0.89 | 0.00 | 36 | 0.66 |
| flowing first half of each gap, then stagnant (use stops part-way) | flow_mix3: stagnant + full-gap flow + uniform flow fraction f | 900x270 | 0.85 | 0.44 | 0.12 | +0.08 | 0.95 | 0.00 | 110 | 0.68 |
| stagnant first half of each gap, then flowing (use starts part-way) | default (stagnant gaps) | 300x90 | 0.45 | 0.26 | 0.17 | -0.11 | 0.44 | 0.24 | 22 | 0.00 |
| stagnant first half of each gap, then flowing (use starts part-way) | default (stagnant gaps) | 900x270 | 0.49 | 0.28 | 0.17 | -0.11 | 0.51 | 0.22 | 59 | 0.00 |
| stagnant first half of each gap, then flowing (use starts part-way) | flow_mix: stagnant + full-gap flow | 300x90 | 0.91 | 0.47 | 0.10 | +0.02 | 1.08 | 0.01 | 31 | 0.93 |
| stagnant first half of each gap, then flowing (use starts part-way) | flow_mix: stagnant + full-gap flow | 900x270 | 0.91 | 0.47 | 0.10 | +0.02 | 1.05 | 0.01 | 94 | 0.93 |
| stagnant first half of each gap, then flowing (use starts part-way) | flow_stag_frac: stagnant + uniform flow fraction f | 300x90 | 0.92 | 0.43 | 0.10 | -0.03 | 1.03 | 0.00 | 31 | 0.54 |
| stagnant first half of each gap, then flowing (use starts part-way) | flow_stag_frac: stagnant + uniform flow fraction f | 900x270 | 0.92 | 0.43 | 0.10 | -0.02 | 1.04 | 0.00 | 91 | 0.54 |
| stagnant first half of each gap, then flowing (use starts part-way) | flow_mix3: stagnant + full-gap flow + uniform flow fraction f | 300x90 | 0.93 | 0.45 | 0.10 | -0.00 | 1.03 | 0.00 | 37 | 0.72 |
| stagnant first half of each gap, then flowing (use starts part-way) | flow_mix3: stagnant + full-gap flow + uniform flow fraction f | 900x270 | 0.92 | 0.44 | 0.10 | +0.00 | 1.08 | 0.00 | 112 | 0.73 |
| flowing fraction of each gap rises 0.20, 0.35, 0.50, ... (capped at 1) | default (stagnant gaps) | 300x90 | 0.34 | 0.28 | 0.23 | +0.21 | 0.42 | 0.18 | 27 | 0.00 |
| flowing fraction of each gap rises 0.20, 0.35, 0.50, ... (capped at 1) | default (stagnant gaps) | 900x270 | 0.37 | 0.29 | 0.22 | +0.20 | 0.45 | 0.16 | 76 | 0.00 |
| flowing fraction of each gap rises 0.20, 0.35, 0.50, ... (capped at 1) | flow_mix: stagnant + full-gap flow | 300x90 | 0.49 | 0.50 | 0.28 | +0.28 | 0.81 | 0.01 | 31 | 0.74 |
| flowing fraction of each gap rises 0.20, 0.35, 0.50, ... (capped at 1) | flow_mix: stagnant + full-gap flow | 900x270 | 0.51 | 0.52 | 0.30 | +0.29 | 0.79 | 0.01 | 91 | 0.74 |
| flowing fraction of each gap rises 0.20, 0.35, 0.50, ... (capped at 1) | flow_stag_frac: stagnant + uniform flow fraction f | 300x90 | 0.40 | 0.45 | 0.28 | +0.27 | 0.74 | 0.01 | 31 | 0.43 |
| flowing fraction of each gap rises 0.20, 0.35, 0.50, ... (capped at 1) | flow_stag_frac: stagnant + uniform flow fraction f | 900x270 | 0.42 | 0.45 | 0.27 | +0.27 | 0.80 | 0.01 | 91 | 0.42 |
| flowing fraction of each gap rises 0.20, 0.35, 0.50, ... (capped at 1) | flow_mix3: stagnant + full-gap flow + uniform flow fraction f | 300x90 | 0.46 | 0.48 | 0.28 | +0.27 | 0.80 | 0.01 | 31 | 0.54 |
| flowing fraction of each gap rises 0.20, 0.35, 0.50, ... (capped at 1) | flow_mix3: stagnant + full-gap flow + uniform flow fraction f | 900x270 | 0.46 | 0.47 | 0.27 | +0.27 | 0.84 | 0.01 | 95 | 0.58 |

## 3. Decision

Candidate comparison (flow_steady and control, cov90; full tables above):

- flow_mix: stagnant + full-gap flow: 300x90 + sigma off: flow 0.90 / control 0.85; 300x90 + sigma on: flow 0.90 / control 0.87; 900x270 + sigma off: flow 0.91 / control 0.90; 900x270 + sigma on: flow 0.91 / control 0.90
- flow_frac_only: uniform flow fraction f (no stagnant point): 300x90 + sigma off: flow 0.86 / control 0.69; 300x90 + sigma on: flow 0.86 / control 0.71; 900x270 + sigma off: flow 0.89 / control 0.75; 900x270 + sigma on: flow 0.89 / control 0.76
- flow_stag_frac: stagnant + uniform flow fraction f: 300x90 + sigma off: flow 0.80 / control 0.86; 300x90 + sigma on: flow 0.81 / control 0.88; 900x270 + sigma off: flow 0.87 / control 0.89; 900x270 + sigma on: flow 0.87 / control 0.90
- flow_mix3: stagnant + full-gap flow + uniform flow fraction f: 300x90 + sigma off: flow 0.90 / control 0.90; 300x90 + sigma on: flow 0.90 / control 0.90; 900x270 + sigma off: flow 0.91 / control 0.91; 900x270 + sigma on: flow 0.91 / control 0.91

**Kept fix: `flow_mix3` (stagnant + full-gap flow + unknown flow fraction), wired as the new opt-in setting `flow_uncertain` (default false).** It is the only candidate that holds the stagnant control at 0.90–0.91 in all four option combinations while lifting `flow_steady` to 0.90–0.91, and it also handles `flow_stop` (cov90 0.86/0.85) and `flow_start` (0.93/0.92, 300x90/900x270, sigma off).

- **App wiring.** In Custom investigation the checkbox "Water may have flowed between tests (normal use)" sends `flow_uncertain: true` to `/api/custom/analyze` (default false) and calls `custom_analyze(..., flow_uncertain=True)`. The forecast, the sampling plan and the diagnostics all use the same three-structure mixture: (1) stagnant gaps (default model), (2) full-gap flowing use, (3) partial flowing use with an unknown fraction f ~ U(0,1) of each gap applied after a stagnant period at the end of the gap. Equal prior weight per structure; at 300x90 each structure gets 100 physics draws, at 900x270 each gets 300. Diagnostics report `structures` (posterior weight per structure) and `mean_flow_fraction`; the status line, statistical detail, assumption text and export report the option when it is on.
- **Combines with the other options.** `adaptive_sigma` estimates sigma on the same mixture (never below 0.15; flow_steady cov90 0.90 with it on); `large_ensemble` gives each structure 3x the draws (flow_steady cov90 0.91); `wall_uncertain` draws the wall span inside every structure (code path tested, coverage not measured in this study).
- **Defaults unchanged.** With `flow_uncertain=False` (the default) the ensemble, quantiles, plan, assumptions and all old numeric fields are unchanged. The engine additions are opt-in: `build_ensemble(..., flow_fraction_range=(lo, hi), flow_order='first'|'last')` (default None keeps every gap fully stagnant, or fully flowing with `between='flow'`) and fractional members in `build_structural_ensemble`. The engine's own default flow order stays 'first'.
- **Tests added.** 3 engine tests (`tests/test_inference_design.py`: f=0/f=1 endpoints equal stagnant/flow, order difference, independent-simulator check of the fractional gap physics, validation and three-structure mixture) and 5 custom-mode tests (`tests/test_custom_mode.py`: option off by default, mixture forecast matches a direct engine refit, combination with large/wall/sigma options, API flag, export). Full suite result is in `PROGRESS.md` (308 passed, 2 xfailed).

**Limits.** All truths are simulated [SYN]. Flow is outside the conditions the wall-diffusion model was validated for. The solver has no flow-rate parameter, so a smooth rate ramp cannot be simulated; `flow_ramp` only ramps the flowing TIME across gaps. It remains under-covered and biased under every candidate here (best cov90 0.51 with `flow_mix` 900x270; `flow_mix3` 0.46), so a time-varying flow profile is still a residual model gap and needs a different physics extension (for example a time-varying flow fraction or a flow-rate model). The flow fraction f is assumed uniform on [0,1], constant across gaps, and applied at the end of each gap (stagnant first, then flow); the study does not estimate a separate start or stop time per gap. Equal structure weights (1/3 each) are a prior choice, not fitted. The flow option splits the fixed physics budget across three structures, so each structure has fewer draws than the default single-structure ensemble (control cov90 stays 0.90/0.91 here, but ESS is lower: 29 vs 72 at 300x90). Flowing-use coverage with both flow and wall uncertainty on, or after carrying out the plan, was not measured in this study.

## 4. Reproduce

`.venv/bin/python scripts/flow_case_study.py` (700 jobs, 100 truths, seed 20261212, 4 worker processes, about 6.4 min) or `.venv/bin/python scripts/flow_case_study.py --reuse` to rebuild the report from `results/flow_case_study_rows.csv`. All numbers are also in `results/flow_case_study.json`.
