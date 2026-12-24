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

## With the wider range (wide_range on)

The wider range uses an extra 2.0 (200%) of the range width for each day after the last measured point. The middle value stays the same.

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
| All | 20 checks | 8 of 20 | 19 of 20 | 1 of 20 |

With the wider range, 19 of 20 fell inside the 95% range, up from 13 of 20.

The wider amount was chosen using these two real series, so this is a fit to them, and the check on more real series is still open.