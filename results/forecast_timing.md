# Forecast timing study

All forecast numbers are **simulated model runs [SYN]**, not lab or field evidence.
Before = old slow path (`slow_path=True`, the 3D optimisation and scoring code).
After = default fast path (`slow_path=False`).

## Time to first answer on screen (browser)

Measured in headless Chromium against a fresh local server. Cold = first forecast on a fresh server.
Warm = repeated forecast on the same server, median of 3 runs. EPA warm is memoised (same inputs).
3D pipe draw calls were disabled during timing to remove software-GL noise; answer rendering was live.

| Scenario | Cold before (ms) | Cold after (ms) | Cold change | Warm before (ms) | Warm after (ms) | Warm change |
|---|---:|---:|---:|---:|---:|---:|
| EPA | 1058 | 796 | 25% faster (1.33x) | 32 | 32 | same (0.98x) |
| Custom | 1230 | 736 | 40% faster (1.67x) | 1138 | 627 | 45% faster (1.81x) |
| Field | 1637 | 1097 | 33% faster (1.49x) | 1317 | 827 | 37% faster (1.59x) |

## Server-side timing (no browser rendering)

Cold clears all cached ensembles and solvers. Warm repeats the same request. Median of 3 runs.

| Scenario | Cold before (s) | Cold after (s) | Warm before (s) | Warm after (s) |
|---|---:|---:|---:|---:|
| EPA | 0.639 | 0.399 | 0.000 | 0.000 |
| Custom | 1.210 | 0.749 | 1.034 | 0.565 |
| Field | 1.443 | 0.931 | 1.257 | 0.743 |

## Where the time goes (cold run, before)

Parts are non-overlapping wall-time stages from the profiler wrapper. Shares are of total scenario time.

**EPA** (total 0.637 s):

| Part | Seconds | Share |
|---|---:|---:|
| Greedy plan search | 0.242 | 38.1% |
| Prior ensemble build | 0.180 | 28.2% |
| Strategy and expected scores | 0.142 | 22.4% |

**Custom** (total 1.212 s):

| Part | Seconds | Share |
|---|---:|---:|
| Greedy plan search | 0.824 | 68.0% |
| Prior ensemble build | 0.186 | 15.4% |
| Strategy and expected scores | 0.135 | 11.1% |

**Field** (total 1.441 s):

| Part | Seconds | Share |
|---|---:|---:|
| Greedy plan search | 1.051 | 72.9% |
| Prior ensemble build | 0.183 | 12.7% |
| Strategy and expected scores | 0.146 | 10.1% |

## Where the time goes (cold run, after)

| Scenario | Total (s) | Top part | Share | Second part | Share | Third part | Share |
|---|---:|---|---:|---|---:|---|---:|
| EPA | 0.410 | Prior ensemble build | 43.6% | Greedy plan search | 28.0% | Strategy and expected scores | 10.7% |
| Custom | 0.751 | Greedy plan search | 60.9% | Prior ensemble build | 24.7% | Strategy and expected scores | 6.8% |
| Field | 0.917 | Greedy plan search | 67.5% | Prior ensemble build | 18.9% | Strategy and expected scores | 7.0% |

## Answer change: fast path vs slow path

Checked 18 case pairs: EPA, Custom and Field defaults at seeds 0 and 1, plus the
Custom example at waits 24, 72, 168, 336, 720, 2000 h for seeds 0 and 1.
Largest relative change in any output number (ignoring `runtime_s`): **0.0000%** (0.000e+00).
All outputs bit-identical: **yes**.
The test tolerance is 0.1% (`tests/test_forecast_fast_path.py`).
