# PIPEMEMORY narration (1:56)

Read in your own voice, calmly. Each line has its own time window; finishing early is fine.

| Take | Film time | Line | Words/s | Support |
|---|---|---|---|---|
| s01 | 0:00.5–0:02.6 | November 2018. The Camp Fire. | 2.4 | Footage slate; fire began 8 Nov 2018 (Draper 2022) |
| s02 | 0:03.0–0:05.6 | Eight months later, the fire was long out. | 3.1 | Photo dates, Frank Schulenburg, July 2019 |
| s03 | 0:05.7–0:10.0 | One plastic water line: four hundred and forty times the federal benzene limit. | 3.0 | Draper 2022: 2,200 ug/L, service line, 11 weeks after the fire; MCL 5 ug/L |
| s04 | 0:10.4–0:16.9 | Plastic soaks up benzene. Flush the pipe, and the wall gives it back. | 2.0 | Haupert 2023; video/data/release.py (SIMULATED) |
| s05 | 0:17.2–0:19.2 | PIPEMEMORY picks the next sample. | 2.5 | src/optimization/design.py |
| s06 | 0:19.6–0:24.6 | Two identical pipes: strong contamination for one day, or weaker for two months. | 2.6 | video/data/twins.json (SIMULATED) |
| s07 | 0:24.8–0:28.1 | Flush, wait three days, sample. Same result. | 2.1 | video/data/twins.json (SIMULATED) |
| s08 | 0:28.2–0:31.3 | With weekly flushing: four and a half times apart. | 2.9 | video/data/twins.json (SIMULATED) |
| s09 | 0:31.8–0:34.4 | Every sample costs money. Which one next? | 2.7 | Project premise; no cost figure claimed |
| s10 | 0:34.7–0:38.5 | EPA mentions four standing times, but no formula for choosing. | 2.6 | EPA 817-F-21-011; research/competitor_matrix.md |
| s11 | 0:39.0–0:45.8 | This is the working tool, on real EPA lab data. Anyone can try it. | 2.1 | Live app https://pipememory.vercel.app; EPA dataset doi:10.23719/1528322 |
| s12 | 0:46.4–0:53.9 | We give it just four lab results from one pipe, and hide the rest. | 1.9 | App chapter 2: days 0-3 in use (49.6, 21.6, 14.5, 11.6 mg/L, EPA measured) |
| s13 | 0:54.6–1:06.2 | Very different contamination histories fit those four numbers. So instead of guessing one, it forecasts a range. | 1.5 | App chapter 3: 231 mg/L for 7.8 d to 439 mg/L for 48 d; 90% forecast 1.64-5.58 mg/L (SIMULATED) |
| s14 | 1:07.0–1:16.2 | Then it picks the sample expected to narrow that range the most: day twenty. | 1.5 | App chapter 4: first recommendation is the day-20 extraction |
| s15 | 1:16.8–1:28.8 | We reveal EPA's real result for that day. The range shrinks by about half, and its next pick changes. | 1.6 | App reveal: day 20 = 5.05 mg/L; 1.64-5.58 -> 2.97-5.01; next best day 20 -> 24 |
| s16 | 1:29.4–1:38.2 | Finally, it writes a plan an engineer can take away, with its limits stated on it. | 1.8 | Plan file exported by the app during the take |
| s17 | 1:38.9–1:45.8 | In simulation it beat back-to-back testing in all twelve setups, mostly tied the best simple schedule, and sometimes lost. | 2.8 | results/benchmark_v2_analysis.md: 12/0/0, 1/8/3, 0/4/8 |
| s18 | 1:46.0–1:50.9 | It's a prototype. Wrong assumptions make it overconfident. It never certifies water safe. | 2.7 | CLAUDE.md section 13; results/benchmark_rows.csv covered90 under mismatch |
| s19 | 1:51.0–1:55.1 | The wildfire is gone, but the pipes remember. | 2.0 | Project line |

Recording: one file per take in `video/voice/` (`s01.m4a` … `s19.m4a`), quiet room, 15–20 cm from the microphone.
The mix lowers the music under your voice and targets −15 LUFS with a true peak of −1.5 dBTP.
