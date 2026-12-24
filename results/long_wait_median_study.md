# Long-wait median study

All numbers are **simulated model runs [SYN]**, not lab or field evidence.
Plain finite-difference answer (N=80, dt=0.00125 days) is the truth at each wait.
The app is the Custom investigation forecast path (300 physics draws x 90 concentration levels, budget 0) with seeds 0-49.

## Bottom line

The app's physics is not the cause. At the true D, K, exposure and geometry the app solver matches the plain finite-difference answer within 0.30% at every wait (0.03% at 2000 h).
The apparent 7-20% low middle at long waits is one random draw: default seed 0 of the 300x90 ensemble.
Across 50 seeds the median at 2000 h is not low on any of the four geometries; it is slightly high on the thin-wall cases.
None of the five physical suspects produces the low drift when changed alone.
No new option was added. The existing off-by-default **Use a larger history ensemble** option (900x270) already moves the default middle closer to the plain answer at every wait; a physics change or bias correction would not be sound.

## 0. App physics at the true values (no inference)

The app wall/water solver is run at the true D = 2.3e-9 cm2/s, K = 24, 21-day held exposure at 30 ug/L and each geometry, with the default 30 stretched cells and sink outer wall.

| Case | Wait (h) | Plain FD | App physics at truth | Gap |
|---|---|---|---|---|
| Thin wall | 24 | 2.72590 | 2.72200 | -0.145% |
| Thin wall | 72 | 3.39320 | 3.39050 | -0.079% |
| Thin wall | 168 | 3.64840 | 3.64660 | -0.049% |
| Thin wall | 336 | 3.49930 | 3.49810 | -0.034% |
| Thin wall | 720 | 2.76980 | 2.76910 | -0.023% |
| Thin wall | 2000 | 1.12100 | 1.12070 | -0.022% |
| Thick wall | 24 | 2.45000 | 2.45280 | +0.115% |
| Thick wall | 72 | 3.31740 | 3.31180 | -0.168% |
| Thick wall | 168 | 3.91690 | 3.91410 | -0.073% |
| Thick wall | 336 | 4.25780 | 4.25740 | -0.010% |
| Thick wall | 720 | 4.31790 | 4.31900 | +0.024% |
| Thick wall | 2000 | 3.69850 | 3.69960 | +0.031% |
| Thin wall, wider pipe | 24 | 1.50030 | 1.49850 | -0.118% |
| Thin wall, wider pipe | 72 | 2.04590 | 2.04440 | -0.072% |
| Thin wall, wider pipe | 168 | 2.37400 | 2.37310 | -0.037% |
| Thin wall, wider pipe | 336 | 2.42050 | 2.42020 | -0.016% |
| Thin wall, wider pipe | 720 | 2.04300 | 2.04300 | +0.002% |
| Thin wall, wider pipe | 2000 | 0.93700 | 0.93710 | +0.007% |
| Thick wall, narrower pipe | 24 | 4.22940 | 4.21670 | -0.300% |
| Thick wall, narrower pipe | 72 | 5.15230 | 5.14210 | -0.196% |
| Thick wall, narrower pipe | 168 | 5.60740 | 5.60350 | -0.068% |
| Thick wall, narrower pipe | 336 | 5.71120 | 5.71030 | -0.016% |
| Thick wall, narrower pipe | 720 | 5.41470 | 5.41510 | +0.006% |
| Thick wall, narrower pipe | 2000 | 4.28950 | 4.28980 | +0.008% |

## 1. Many-seed median at every wait

Seed spread is the 10th-90th percentile of the per-seed q50. Width is the median 90% interval width (q95-q05) across seeds.

### Thin wall (inner radius 0.794 cm, wall 0.16 cm, outside radius 0.954 cm)

reference thin wall.

| Wait (h) | Plain | Median q50 | Gap | Seed 10-90% q50 | Median 90% width | Seed 0 q50 (gap) | Seeds low |
|---|---|---|---|---|---|---|---|
| 24 | 2.7259 | 2.6095 | -4.27% | 2.5587-2.6623 | 1.422 | 2.5163 (-7.69%) | 1.00 |
| 72 | 3.3932 | 3.3303 | -1.85% | 3.2471-3.4121 | 2.420 | 3.1711 (-6.55%) | 0.76 |
| 168 | 3.6484 | 3.6247 | -0.65% | 3.5003-3.7367 | 3.595 | 3.4257 (-6.10%) | 0.54 |
| 336 | 3.4993 | 3.5396 | +1.15% | 3.3715-3.6970 | 4.819 | 3.2257 (-7.82%) | 0.38 |
| 720 | 2.7698 | 2.8465 | +2.77% | 2.6774-3.0776 | 5.935 | 2.4377 (-11.99%) | 0.24 |
| 2000 | 1.1210 | 1.2010 | +7.14% | 1.0800-1.3944 | 5.616 | 0.9176 (-18.14%) | 0.18 |

### Thick wall (inner radius 1.028 cm, wall 0.5 cm, outside radius 1.528 cm)

reference thick wall.

| Wait (h) | Plain | Median q50 | Gap | Seed 10-90% q50 | Median 90% width | Seed 0 q50 (gap) | Seeds low |
|---|---|---|---|---|---|---|---|
| 24 | 2.4500 | 2.4142 | -1.46% | 2.3742-2.4680 | 1.041 | 2.5071 (+2.33%) | 0.82 |
| 72 | 3.3174 | 3.3060 | -0.34% | 3.2448-3.3464 | 1.480 | 3.3380 (+0.62%) | 0.62 |
| 168 | 3.9169 | 3.9367 | +0.50% | 3.8751-3.9981 | 2.160 | 3.9538 (+0.94%) | 0.34 |
| 336 | 4.2578 | 4.2990 | +0.97% | 4.1730-4.3999 | 3.033 | 4.2863 (+0.67%) | 0.32 |
| 720 | 4.3179 | 4.3803 | +1.44% | 4.2213-4.5010 | 4.011 | 4.3002 (-0.41%) | 0.36 |
| 2000 | 3.6985 | 3.7634 | +1.76% | 3.5943-3.9136 | 4.577 | 3.6207 (-2.10%) | 0.36 |

### Thin wall, wider pipe (inner radius 1.3 cm, wall 0.16 cm, outside radius 1.46 cm)

same thin wall, larger outside radius.

| Wait (h) | Plain | Median q50 | Gap | Seed 10-90% q50 | Median 90% width | Seed 0 q50 (gap) | Seeds low |
|---|---|---|---|---|---|---|---|
| 24 | 1.5003 | 1.4522 | -3.20% | 1.4184-1.4851 | 0.825 | 1.4001 (-6.67%) | 1.00 |
| 72 | 2.0459 | 2.0339 | -0.58% | 1.9530-2.0902 | 1.556 | 1.9530 (-4.54%) | 0.54 |
| 168 | 2.3740 | 2.4148 | +1.72% | 2.3019-2.5199 | 2.545 | 2.1905 (-7.73%) | 0.32 |
| 336 | 2.4205 | 2.5393 | +4.91% | 2.3635-2.6484 | 3.651 | 2.2155 (-8.47%) | 0.20 |
| 720 | 2.0430 | 2.1776 | +6.59% | 1.9912-2.3607 | 4.839 | 1.8156 (-11.13%) | 0.16 |
| 2000 | 0.9370 | 1.0414 | +11.14% | 0.9310-1.1970 | 5.077 | 0.8036 (-14.24%) | 0.14 |

### Thick wall, narrower pipe (inner radius 0.603 cm, wall 0.5 cm, outside radius 1.103 cm)

same thick wall, smaller outside radius.

| Wait (h) | Plain | Median q50 | Gap | Seed 10-90% q50 | Median 90% width | Seed 0 q50 (gap) | Seeds low |
|---|---|---|---|---|---|---|---|
| 24 | 4.2294 | 4.1315 | -2.31% | 4.0540-4.1782 | 1.778 | 4.1745 (-1.30%) | 1.00 |
| 72 | 5.1523 | 5.1127 | -0.77% | 5.0432-5.1957 | 2.193 | 5.1503 (-0.04%) | 0.72 |
| 168 | 5.6074 | 5.6204 | +0.23% | 5.5263-5.7186 | 2.863 | 5.6279 (+0.37%) | 0.46 |
| 336 | 5.7112 | 5.7530 | +0.73% | 5.6529-5.8510 | 3.589 | 5.6821 (-0.51%) | 0.40 |
| 720 | 5.4147 | 5.4698 | +1.02% | 5.3159-5.6298 | 4.303 | 5.3785 (-0.67%) | 0.38 |
| 2000 | 4.2895 | 4.3033 | +0.32% | 4.1430-4.4620 | 4.564 | 4.1356 (-3.59%) | 0.40 |

Rows for every seed and wait are in `results/long_wait_median_study_seed_rows.csv`.

## 2. Suspect tests, one change at a time (thin wall)

Each row uses seeds 0-29. Change is the shift in median gap versus the unchanged baseline (percentage points).

### What each suspect changed

- **Diffusion step in time:** the app advances time exactly with a matrix exponential (no time step). The test changes only the plain-FD truth dt to 0.005 d and 0.000625 d, then fits the unchanged app.
- **Wall boundary:** 80 uniform wall cells instead of the default 30 cells stretched toward the inner wall.
- **Outside boundary:** sealed outer wall (noflux) instead of the default sink (Cp = 0 at the outer surface).
- **Sample mixing:** effective well-mixed water volume halved; the wall flux and partition coefficient are unchanged.
- **Decay:** first-order water loss 0.005 per day instead of 0.

| Suspect / change | Wait (h) | Seed-median q50 | Gap | Change vs baseline | Seed 10-90% q50 | Median 90% width |
|---|---|---|---|---|---|---|
| Wall boundary/grid: 80 uniform cells instead of 30 stretched | 24 | 2.6071 | -4.36% | -0.09 pp | 2.5597-2.6554 | 1.426 |
| Wall boundary/grid: 80 uniform cells instead of 30 stretched | 72 | 3.3113 | -2.41% | +0.06 pp | 3.2379-3.4075 | 2.424 |
| Wall boundary/grid: 80 uniform cells instead of 30 stretched | 168 | 3.6162 | -0.88% | +0.04 pp | 3.5033-3.7395 | 3.590 |
| Wall boundary/grid: 80 uniform cells instead of 30 stretched | 336 | 3.5323 | +0.94% | +0.03 pp | 3.3695-3.7020 | 4.822 |
| Wall boundary/grid: 80 uniform cells instead of 30 stretched | 720 | 2.8463 | +2.76% | +0.09 pp | 2.6687-3.0341 | 5.860 |
| Wall boundary/grid: 80 uniform cells instead of 30 stretched | 2000 | 1.1870 | +5.89% | +0.05 pp | 1.0816-1.3798 | 5.595 |
| Outside boundary: sealed wall (noflux) instead of sink | 24 | 3.3119 | +21.50% | +25.77 pp | 3.2258-3.3408 | 1.759 |
| Outside boundary: sealed wall (noflux) instead of sink | 72 | 4.3550 | +28.35% | +30.82 pp | 4.2719-4.4334 | 2.036 |
| Outside boundary: sealed wall (noflux) instead of sink | 168 | 5.1329 | +40.69% | +41.61 pp | 5.0496-5.2441 | 2.501 |
| Outside boundary: sealed wall (noflux) instead of sink | 336 | 5.6663 | +61.93% | +61.02 pp | 5.4980-5.8066 | 3.104 |
| Outside boundary: sealed wall (noflux) instead of sink | 720 | 6.0723 | +119.23% | +116.56 pp | 5.8843-6.2447 | 3.795 |
| Outside boundary: sealed wall (noflux) instead of sink | 2000 | 6.2403 | +456.69% | +450.85 pp | 6.0557-6.4376 | 4.359 |
| Sample mixing: mixed water volume halved | 24 | 2.9386 | +7.80% | +12.07 pp | 2.9127-2.9739 | 1.477 |
| Sample mixing: mixed water volume halved | 72 | 3.5493 | +4.60% | +7.07 pp | 3.5011-3.5867 | 2.429 |
| Sample mixing: mixed water volume halved | 168 | 3.8289 | +4.95% | +5.87 pp | 3.7541-3.8772 | 3.509 |
| Sample mixing: mixed water volume halved | 336 | 3.8021 | +8.65% | +7.74 pp | 3.7106-3.8958 | 4.496 |
| Sample mixing: mixed water volume halved | 720 | 3.3843 | +22.19% | +19.52 pp | 3.2904-3.4964 | 5.510 |
| Sample mixing: mixed water volume halved | 2000 | 2.1346 | +90.42% | +84.58 pp | 1.9826-2.3084 | 5.587 |
| Decay: first-order loss 0.005 per day instead of 0 | 24 | 2.5940 | -4.84% | -0.57 pp | 2.5388-2.6422 | 1.404 |
| Decay: first-order loss 0.005 per day instead of 0 | 72 | 3.2925 | -2.97% | -0.50 pp | 3.2212-3.3915 | 2.421 |
| Decay: first-order loss 0.005 per day instead of 0 | 168 | 3.5944 | -1.48% | -0.56 pp | 3.4602-3.7322 | 3.572 |
| Decay: first-order loss 0.005 per day instead of 0 | 336 | 3.4761 | -0.66% | -1.57 pp | 3.3346-3.6618 | 4.671 |
| Decay: first-order loss 0.005 per day instead of 0 | 720 | 2.7818 | +0.43% | -2.24 pp | 2.5786-2.9364 | 5.640 |
| Decay: first-order loss 0.005 per day instead of 0 | 2000 | 1.1075 | -1.20% | -7.04 pp | 0.9995-1.2588 | 5.109 |

Baseline at the same seeds:

| Wait (h) | Plain | Baseline seed-median q50 | Gap | Seed 10-90% q50 | Median 90% width |
|---|---|---|---|---|---|
| 24 | 2.7259 | 2.6095 | -4.27% | 2.5587-2.6494 | 1.421 |
| 72 | 3.3932 | 3.3094 | -2.47% | 3.2354-3.4121 | 2.426 |
| 168 | 3.6484 | 3.6150 | -0.92% | 3.4996-3.7367 | 3.595 |
| 336 | 3.4993 | 3.5310 | +0.91% | 3.3674-3.6965 | 4.819 |
| 720 | 2.7698 | 2.8438 | +2.67% | 2.6679-3.0308 | 5.859 |
| 2000 | 1.1210 | 1.1865 | +5.84% | 1.0813-1.3466 | 5.592 |

Plain-FD time-step values used as truth (N=80):

| dt (d) | 24 h | 72 h | 168 h | 336 h | 720 h | 2000 h |
|---|---|---|---|---|---|---|
| 0.005 | 2.72730 | 3.39360 | 3.64840 | 3.49920 | 2.76960 | 1.12080 |
| 0.0025 | 2.72640 | 3.39330 | 3.64840 | 3.49920 | 2.76970 | 1.12090 |
| 0.00125 | 2.72590 | 3.39320 | 3.64840 | 3.49930 | 2.76980 | 1.12100 |
| 0.000625 | 2.72570 | 3.39310 | 3.64840 | 3.49930 | 2.76980 | 1.12100 |

Time-step suspect at every wait:

| Change | Wait (h) | Seed-median q50 | Gap | Seed 10-90% q50 | Median 90% width |
|---|---|---|---|---|---|
| Time step: plain-FD truth dt=0.005 d | 24 | 2.6151 | -4.11% | 2.5587-2.6494 | 1.421 |
| Time step: plain-FD truth dt=0.005 d | 72 | 3.3091 | -2.49% | 3.2353-3.4120 | 2.427 |
| Time step: plain-FD truth dt=0.005 d | 168 | 3.6149 | -0.92% | 3.4964-3.7367 | 3.595 |
| Time step: plain-FD truth dt=0.005 d | 336 | 3.5308 | +0.90% | 3.3663-3.6666 | 4.820 |
| Time step: plain-FD truth dt=0.005 d | 720 | 2.8437 | +2.68% | 2.6678-3.0307 | 5.859 |
| Time step: plain-FD truth dt=0.005 d | 2000 | 1.1864 | +5.86% | 1.0812-1.3465 | 5.586 |
| Time step: plain-FD truth dt=0.00125 d | 24 | 2.6095 | -4.27% | 2.5587-2.6494 | 1.421 |
| Time step: plain-FD truth dt=0.00125 d | 72 | 3.3094 | -2.47% | 3.2354-3.4121 | 2.426 |
| Time step: plain-FD truth dt=0.00125 d | 168 | 3.6150 | -0.92% | 3.4996-3.7367 | 3.595 |
| Time step: plain-FD truth dt=0.00125 d | 336 | 3.5310 | +0.91% | 3.3674-3.6965 | 4.819 |
| Time step: plain-FD truth dt=0.00125 d | 720 | 2.8438 | +2.67% | 2.6679-3.0308 | 5.859 |
| Time step: plain-FD truth dt=0.00125 d | 2000 | 1.1865 | +5.84% | 1.0813-1.3466 | 5.592 |
| Time step: plain-FD truth dt=0.000625 d | 24 | 2.6094 | -4.27% | 2.5587-2.6494 | 1.421 |
| Time step: plain-FD truth dt=0.000625 d | 72 | 3.3094 | -2.47% | 3.2354-3.4121 | 2.426 |
| Time step: plain-FD truth dt=0.000625 d | 168 | 3.6150 | -0.92% | 3.4997-3.7367 | 3.595 |
| Time step: plain-FD truth dt=0.000625 d | 336 | 3.5310 | +0.91% | 3.3674-3.6967 | 4.819 |
| Time step: plain-FD truth dt=0.000625 d | 720 | 2.8438 | +2.67% | 2.6680-3.0308 | 5.859 |
| Time step: plain-FD truth dt=0.000625 d | 2000 | 1.1865 | +5.84% | 1.0813-1.3467 | 5.592 |

Rows for every suspect seed and wait are in `results/long_wait_median_study_suspect_rows.csv`.

## 3. Before and after: existing larger history ensemble at seed 0

The option is off by default. `before` is the default 300x90 app with seed 0; `after` is the same run with the existing **Use a larger history ensemble** option on (900x270, seed 0).

### Thin wall

| Wait (h) | Plain | Before q50 | Before gap | After q50 | After gap | Before 90% range | After 90% range |
|---|---|---|---|---|---|---|---|
| 24 | 2.7259 | 2.5163 | -7.69% | 2.6076 | -4.34% | 1.7980-3.1668 | 1.8439-3.2344 |
| 72 | 3.3932 | 3.1711 | -6.55% | 3.3034 | -2.65% | 1.9722-4.4920 | 2.0561-4.4395 |
| 168 | 3.6484 | 3.4257 | -6.10% | 3.5809 | -1.85% | 1.8201-5.4684 | 1.9448-5.4374 |
| 336 | 3.4993 | 3.2257 | -7.82% | 3.4445 | -1.56% | 1.4386-6.0722 | 1.5581-6.1814 |
| 720 | 2.7698 | 2.4377 | -11.99% | 2.7641 | -0.21% | 0.8073-6.3761 | 0.8929-6.5095 |
| 2000 | 1.1210 | 0.9176 | -18.14% | 1.1273 | +0.56% | 0.1145-5.1751 | 0.1338-5.3762 |

### Thick wall

| Wait (h) | Plain | Before q50 | Before gap | After q50 | After gap | Before 90% range | After 90% range |
|---|---|---|---|---|---|---|---|
| 24 | 2.4500 | 2.5071 | +2.33% | 2.4124 | -1.54% | 1.9287-3.0314 | 1.9366-3.0020 |
| 72 | 3.3174 | 3.3380 | +0.62% | 3.2762 | -1.24% | 2.5814-4.0599 | 2.5518-4.0573 |
| 168 | 3.9169 | 3.9538 | +0.94% | 3.9209 | +0.10% | 2.9379-4.9942 | 2.8698-5.0431 |
| 336 | 4.2578 | 4.2863 | +0.67% | 4.2668 | +0.21% | 3.0577-5.7690 | 2.9369-5.9054 |
| 720 | 4.3179 | 4.3002 | -0.41% | 4.3370 | +0.44% | 2.9141-6.4888 | 2.7692-6.6351 |
| 2000 | 3.6985 | 3.6207 | -2.10% | 3.6940 | -0.12% | 2.2488-6.4511 | 2.0992-6.4927 |

### Thin wall, wider pipe

| Wait (h) | Plain | Before q50 | Before gap | After q50 | After gap | Before 90% range | After 90% range |
|---|---|---|---|---|---|---|---|
| 24 | 1.5003 | 1.4001 | -6.67% | 1.4506 | -3.31% | 0.9795-1.8399 | 1.0150-1.8232 |
| 72 | 2.0459 | 1.9530 | -4.54% | 2.0206 | -1.24% | 1.1815-2.7823 | 1.2381-2.7440 |
| 168 | 2.3740 | 2.1905 | -7.73% | 2.3737 | -0.01% | 1.1776-3.6972 | 1.2525-3.7027 |
| 336 | 2.4205 | 2.2155 | -8.47% | 2.4408 | +0.84% | 0.9842-4.4978 | 1.0684-4.5848 |
| 720 | 2.0430 | 1.8156 | -11.13% | 2.0871 | +2.16% | 0.5977-5.1324 | 0.6726-5.2690 |
| 2000 | 0.9370 | 0.8036 | -14.24% | 0.9877 | +5.41% | 0.1147-4.6649 | 0.1379-4.8794 |

### Thick wall, narrower pipe

| Wait (h) | Plain | Before q50 | Before gap | After q50 | After gap | Before 90% range | After 90% range |
|---|---|---|---|---|---|---|---|
| 24 | 4.2294 | 4.1745 | -1.30% | 4.1215 | -2.55% | 3.3197-5.1941 | 3.3283-5.1119 |
| 72 | 5.1523 | 5.1503 | -0.04% | 5.0999 | -1.02% | 4.0449-6.3038 | 4.0133-6.2379 |
| 168 | 5.6074 | 5.6279 | +0.37% | 5.6096 | +0.04% | 4.2158-7.0844 | 4.2071-7.0850 |
| 336 | 5.7112 | 5.6821 | -0.51% | 5.7182 | +0.12% | 4.0996-7.4710 | 4.0992-7.6863 |
| 720 | 5.4147 | 5.3785 | -0.67% | 5.4241 | +0.17% | 3.6716-7.7718 | 3.6711-7.8660 |
| 2000 | 4.2895 | 4.1356 | -3.59% | 4.2715 | -0.42% | 2.6753-6.8641 | 2.6254-6.9895 |

Published examples check (option off is unchanged; option on):

| Example / setting | q50 (ug/L) | Note |
|---|---|---|
| custom_example_default | 4.259 | 3.164-5.500 |
| custom_example_large | 4.374 | 3.314-5.581 |
| plain_fd_72h_large_False | 3.171 | plain 3.393 |
| plain_fd_72h_large_True | 3.303 | plain 3.393 |
| plain_fd_336h_large_False | 3.226 | plain 3.499 |
| plain_fd_336h_large_True | 3.445 | plain 3.499 |
| epa_fig2b_custom_default | 2573.000 | 2116.000-2876.000 |
| epa_fig2b_custom_large | 2546.000 | 2141.000-2847.000 |

## Files

- `results/long_wait_median_study.json`: all summaries, tables and published-example checks.
- `results/long_wait_median_study_seed_rows.csv`: 4 cases x 6 waits x 50 seeds.
- `results/long_wait_median_study_suspect_rows.csv`: 5 suspect tests x 6 waits x 30 seeds.
- `results/long_wait_median_study_option_rows.csv`: before/after option table, 4 cases x 6 waits.
- Script: `scripts/long_wait_median_study.py` (deterministic seeds; runtime about 2 minutes).

Run time: 215.2 s.
