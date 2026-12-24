# Range scorecard

For each real example series, the last three measured points were hidden in the first check. The forecast was run from the points before them, and the hidden measured values were compared with the range the tool gives.

## With the normal range (wide_range off)

| Series | Hidden points | Inside 50% | Inside 95% | Outside 95% |
|---|---:|---:|---:|---:|
| Fig2a | 3 | 1 of 3 | 1 of 3 | 2 of 3 |
| Fig2b | 3 | 1 of 3 | 3 of 3 | 0 of 3 |
| All | 6 | 2 of 6 | 4 of 6 | 2 of 6 |

The same check was then run with 1, 2, 3 and 4 hidden points for each series. That gives 20 checks in total.

| Series | Hidden points | Inside 50% | Inside 95% | Outside 95% |
|---|---:|---:|---:|---:|
| Fig2a | 1 | 0 of 1 | 1 of 1 | 0 of 1 |
| Fig2a | 2 | 1 of 2 | 1 of 2 | 1 of 2 |
| Fig2a | 3 | 1 of 3 | 1 of 3 | 2 of 3 |
| Fig2a | 4 | 2 of 4 | 2 of 4 | 2 of 4 |
| Fig2b | 1 | 1 of 1 | 1 of 1 | 0 of 1 |
| Fig2b | 2 | 1 of 2 | 1 of 2 | 1 of 2 |
| Fig2b | 3 | 1 of 3 | 3 of 3 | 0 of 3 |
| Fig2b | 4 | 1 of 4 | 3 of 4 | 1 of 4 |
| All | 20 checks | 8 of 20 | 13 of 20 | 7 of 20 |

A 95% range should hold about 19 of 20 points on average. Across these 20 checks, 13 of 20 fell inside the 95% range, so the tool did worse than that. The middle estimate was within 20% of the measured value in 16 of 20 checks.

Hidden points that fell outside the 95% range:

- Fig2a, day 24, with 2 hidden points: measured 1.196 mg/L, range 1.758-2.092 mg/L, below by 0.562 mg/L.
- Fig2a, day 23, with 3 hidden points: measured 1.802 mg/L, range 1.935-2.338 mg/L, below by 0.133 mg/L.
- Fig2a, day 24, with 3 hidden points: measured 1.196 mg/L, range 1.781-2.180 mg/L, below by 0.585 mg/L.
- Fig2a, day 23, with 4 hidden points: measured 1.802 mg/L, range 1.922-2.398 mg/L, below by 0.120 mg/L.
- Fig2a, day 24, with 4 hidden points: measured 1.196 mg/L, range 1.765-2.224 mg/L, below by 0.569 mg/L.
- Fig2b, day 24, with 2 hidden points: measured 1.808 mg/L, range 1.459-1.789 mg/L, above by 0.019 mg/L.
- Fig2b, day 22, with 4 hidden points: measured 1.600 mg/L, range 1.820-2.234 mg/L, below by 0.220 mg/L.

As more points are hidden, the count inside the 95% range falls for Fig2a and stays high for Fig2b. The range gets worse for points further from the data you fitted: every miss is one of the last two hidden points of its series.

Range width for the normal range: median upper/lower ratio 1.25, largest ratio 1.45.

## With the wider range (wide_range on)

The wider range grows with the distance from the last measured point. It may not grow past 5 times its normal width. A cap of 5 was chosen because a range wider than that spans too many orders of magnitude and tells a lab worker nothing. Hitting the cap is counted in the candidate table below.

Candidate values for the extra width per day (cap 5 times normal width):

| Extra width per day | Inside 95% | Cap hits | Median range ratio | Largest range ratio |
|---:|---:|---:|---:|---:|
| 0.10 | 14 of 20 | 0 | 1.32 | 1.75 |
| 0.20 | 14 of 20 | 0 | 1.40 | 2.11 |
| 0.30 | 15 of 20 | 0 | 1.48 | 2.54 |
| 0.50 | 15 of 20 | 0 | 1.65 | 3.69 |
| 0.75 | 15 of 20 | 2 | 1.90 | 5.87 |
| 1.00 | 16 of 20 | 4 | 2.20 | 6.45 |
| 1.25 | 17 of 20 | 6 | 2.53 | 6.45 |
| 1.40 | 18 of 20 | 10 | 2.69 | 6.45 |
| 1.50 | 18 of 20 | 10 | 2.74 | 6.45 |
| 2.00 | 19 of 20 | 10 | 3.04 | 6.45 |

At the chosen 1.40, 10 of the 20 checks already hit the widest allowed range, so the cap does most of the widening and the per-day value matters little past 1.25.

The chosen value is 1.40, because it is the smallest value that gets at least 18 of 20 inside the 95% range without going past the cap. At that value, 10 of the 20 checks hit the cap. Most of the widening comes from the cap, not from the value.

Result with the chosen value:

| Series | Hidden points | Inside 50% | Inside 95% | Outside 95% |
|---|---:|---:|---:|---:|
| Fig2a | 1 | 0 of 1 | 1 of 1 | 0 of 1 |
| Fig2a | 2 | 1 of 2 | 1 of 2 | 1 of 2 |
| Fig2a | 3 | 1 of 3 | 3 of 3 | 0 of 3 |
| Fig2a | 4 | 2 of 4 | 4 of 4 | 0 of 4 |
| Fig2b | 1 | 1 of 1 | 1 of 1 | 0 of 1 |
| Fig2b | 2 | 1 of 2 | 2 of 2 | 0 of 2 |
| Fig2b | 3 | 1 of 3 | 3 of 3 | 0 of 3 |
| Fig2b | 4 | 1 of 4 | 4 of 4 | 0 of 4 |
| All | 20 checks | 8 of 20 | 18 of 20 | 2 of 20 |

With the wider range, 18 of 20 fell inside the 95% range, up from 13 of 20.

Two points still fall outside the 95% range with the chosen value, and both are below the range:

- Fig2a, day 24, with 2 hidden points: 1.196 mg/L measured, wider range 1.56-2.37 mg/L, below by 0.37 mg/L.
- Fig2a, day 24, with 3 hidden points: 1.196 mg/L measured, wider range 1.33-2.87 mg/L, below by 0.14 mg/L.

Both are below the range, so the forecast runs high at the last days of Fig2a.

Range width for the wider range: median upper/lower ratio 2.69, largest ratio 6.45.

Fig2a at day 24: 1.196 mg/L measured, wider range 1.33-2.87 mg/L.

The wider amount was chosen using these two real series, so this is a fit to them, and the check on more real series is still open. At the chosen 1.40, 10 of the 20 checks already hit the widest allowed range, so the cap does most of the widening and the per-day value matters little past 1.25.

## Experiment: grow the low side more than the high side (not in the tool)

Tried growing the low side twice as fast as the current rule while keeping the high side at the current rate. Result: 19 of 20 inside the 95% range, 14 cap hits.

- Fig2a, day 24, with 2 hidden points: 1.196 mg/L measured, new range 1.38-2.37 mg/L, still below by 0.19 mg/L.
- Fig2a, day 24, with 3 hidden points: 1.196 mg/L measured, new range 1.18-2.87 mg/L, now inside.

No new misses appeared on the upper side, because the high side kept its current growth. This idea does not fix both misses, so it does not work.