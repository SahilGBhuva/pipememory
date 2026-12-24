# Mismatch flag: measurement and proposed change

All numbers are simulated [SYN]. Default ensemble, fixed sigma 0.15, 100 truths per scenario.

## Current catch rates (99.9% threshold)

| scenario | mismatch flag rate |
|---|---:|
| well_specified (control) | 0.00 |
| wall_thicker | 0.00 |
| sealed_outer | 0.00 |
| batch_exposure | 0.00 |
| flow_between (flowing use) | 0.55 |
| noise_2x (2x noise) | 0.26 |
| mismatch_all | 0.59 |

Across all seven scenarios, 140 of 700 truths (20%) fired the flag. Across control, flowing use, and 2x noise, 81 of 300 truths (27%) fired.

## What the flag tests now

The flag computes, for each model history, the sum of squared standardized residuals (chi-square) between the observations and that history's predictions. It fires only if the smallest of those sums, over all histories, is larger than the 99.9% chi-square threshold for the number of observations.

## Weak point

Because it uses the best-fitting history and a 99.9% threshold, one large miss or a moderate spread of misses can stay below the threshold. The best history absorbs part of the mismatch, so flowing use and noisy data are missed about half the time or more.

## Proposed change (not coded)

Lower the threshold from 99.9% to 99%. A threshold sweep on the same data gives control 1%, flowing use 65%, and 2x noise 40%, at a control false-alarm cost of about 1 in 100 cases.

## Calibration against clean data (500 runs, 6 observations)

Measured 99% point of best-of-many chi-square: 13.64. Textbook 99% value: 16.81. Measured 99.9% point: 16.23. Textbook 99.9% value: 22.46.

Catch rates with the threshold at the measured 99% point:

- control: 2%
- flowing use: 73%
- 2x noise: 49%

Second test, largest single point miss in its own predicted spread, threshold at its measured 99% point (2.56):

- control: 1%
- flowing use: 82%
- 2x noise: 50%

Keep the second test: it catches more mismatched cases at the same control false-alarm rate.