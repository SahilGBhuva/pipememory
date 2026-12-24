# Mismatch flag: measurement and proposed change

All numbers are simulated [SYN]. Default ensemble, fixed sigma 0.15, 100 truths per scenario.

## Current catch rates (single-point test, threshold 2.558)

| scenario | mismatch flag rate |
|---|---:|
| well_specified (control) | 0.01 |
| flow_between (flowing use) | 0.82 |
| noise_2x (2x noise) | 0.50 |

## What the flag tests now

The flag finds, for each model history, the largest single-point miss between an observation and that history's prediction, measured in that point's own predicted spread. It fires when the smallest such largest miss, over all histories, is larger than the measured 99th percentile, 2.558.

## Why this test

A best-of-many chi-square can hide one bad point, because the best history absorbs part of the mismatch. The single-point test keeps the control false-alarm rate near 1% while catching more mismatched cases.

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