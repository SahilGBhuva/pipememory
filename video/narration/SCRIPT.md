# PIPEMEMORY narration (1:56)

Read in your own voice, calmly. Each line has its own time window; finishing early is fine.

| Take | Film time | Line | You have | Support |
|---|---|---|---|---|
| s01 | 0:00.3–0:02.9 | The Camp Fire, 2018. | 2.6 s | Footage slate; fire began 8 Nov 2018 (Draper 2022) |
| s02 | 0:03.0–0:05.6 | Eight months later, the fire was long out. | 2.6 s | Photo dates, Frank Schulenburg, July 2019 |
| s03 | 0:05.7–0:10.2 | One water line: four hundred and forty times the federal benzene limit. | 4.5 s | Draper 2022: 2,200 ug/L, service line, 11 weeks after the fire; MCL 5 ug/L |
| s04 | 0:10.4–0:16.9 | Plastic soaks up benzene. Flush the pipe, and the wall gives it back. | 6.5 s | Haupert 2023; video/data/release.py (SIMULATED) |
| s05 | 0:17.1–0:19.4 | PIPEMEMORY picks the next sample. | 2.3 s | src/optimization/design.py |
| s06 | 0:19.6–0:24.6 | Two identical pipes: one bad day, or two milder months. | 5.0 s | video/data/twins.json (SIMULATED) |
| s07 | 0:24.8–0:28.1 | Three days later, both read the same. | 3.3 s | video/data/twins.json (SIMULATED) |
| s08 | 0:28.2–0:31.6 | With weekly flushing: four and a half times apart. | 3.4 s | video/data/twins.json (SIMULATED) |
| s09 | 0:31.8–0:34.4 | Samples cost money. Which next? | 2.6 s | Project premise; no cost figure claimed |
| s10 | 0:34.6–0:38.8 | EPA lists four standing times, but not how to choose. | 4.2 s | EPA 817-F-21-011; research/competitor_matrix.md |
| s11 | 0:39.0–0:45.8 | This is the working tool, on real EPA lab data. Anyone can try it. | 6.8 s | Live app https://pipememory.vercel.app; EPA dataset doi:10.23719/1528322 |
| s12 | 0:46.4–0:53.9 | We give it just four lab results from one pipe, and hide the rest. | 7.5 s | App chapter 2: days 0-3 in use (49.6, 21.6, 14.5, 11.6 mg/L, EPA measured) |
| s13 | 0:54.6–1:06.2 | Very different contamination histories fit those four numbers. So instead of guessing one, it forecasts a range. | 11.6 s | App chapter 3: 231 mg/L for 7.8 d to 439 mg/L for 48 d; 90% forecast 1.64-5.58 mg/L (SIMULATED) |
| s14 | 1:07.0–1:16.2 | Then it picks the sample expected to narrow that range the most: day twenty. | 9.2 s | App chapter 4: first recommendation is the day-20 extraction |
| s15 | 1:16.8–1:28.8 | We reveal EPA's real result for that day. The range shrinks by about half, and its next pick changes. | 12.0 s | App reveal: day 20 = 5.05 mg/L; 1.64-5.58 -> 2.97-5.01; next best day 20 -> 24 |
| s16 | 1:29.4–1:38.2 | Finally, it writes a plan an engineer can take away, with its limits stated on it. | 8.8 s | Plan file exported by the app during the take |
| s17 | 1:38.9–1:45.8 | In simulation, it always beat back-to-back testing, mostly tied the best simple schedule, and sometimes lost. | 6.9 s | results/benchmark_v2_analysis.md: 12/0/0, 1/8/3, 0/4/8 |
| s18 | 1:45.9–1:51.1 | A prototype: wrong assumptions make it overconfident. Never proof of safety. | 5.2 s | CLAUDE.md section 13; results/benchmark_rows.csv covered90 under mismatch |
| s19 | 1:51.3–1:55.4 | The wildfire is gone, but the pipes remember. | 4.1 s | Project line |

Recording: one file per take in `video/voice/` (`s01.m4a` … `s19.m4a`), quiet room, 15–20 cm from the microphone.
The mix lowers the music under your voice and targets −15 LUFS with a true peak of −1.5 dBTP.
