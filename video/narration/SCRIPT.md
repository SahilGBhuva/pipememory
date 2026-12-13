# PIPEMEMORY narration: revision 5, for your approval (film 1:56, 234 words)

Read calmly, in your own voice. Each line has its own time window, and finishing early is fine.

| Take | Film time | On screen | Line | You have | Support |
|---|---|---|---|---|---|
| s01 | 0:00.2–0:02.7 | Aerial, Camp Fire | The Camp Fire, 2018. | 2.5 s | Footage slate; fire began 8 Nov 2018 (Draper 2022) |
| s02 | 0:02.8–0:05.3 | After the headlines; Paradise, July 2019 | Then the headlines moved on. | 2.5 s | Footage Nov 2018, photo July 2019 (dates on screen) |
| s03 | 0:05.5–0:10.6 | 440x statistic | But one home's water line hit four hundred and forty times the federal benzene limit. | 5.1 s | Draper 2022: 2,200 ug/L in an HDPE service line to a burned home, Jan 31 2019 (about 11 weeks after the fire; shown on screen); federal MCL 5 ug/L. Past tense: no claim it was still that high at eight months |
| s04 | 0:10.9–0:16.8 | Pipe render, then simulated release | Benzene causes cancer. Plastic pipe soaks it up, then gives it back after flushing. | 5.9 s | Benzene: known human carcinogen (EPA MCLG 0); Haupert 2023 sorption and release; release scene SIMULATED |
| s05 | 0:17.1–0:19.3 | Name | PIPEMEMORY picks the next sample. | 2.2 s | src/optimization/design.py |
| s06 | 0:19.5–0:24.5 | Two pipes, exposure | Two identical pipes: one bad day, or two milder months. | 5.0 s | video/data/twins.json (SIMULATED): 215 ug/L for 1 d vs 94 ug/L for 60 d |
| s07 | 0:24.7–0:28.4 | First sample | Flush, wait three days: both read the same. | 3.7 s | twins.json: both 50 ug/L after a 3-day stagnation (exposures chosen so they match; stated on screen) |
| s08 | 0:29.4–0:33.3 | Eight weeks later | Eight weeks later: one under the federal limit, one over. | 3.9 s | twins.json: 1.69 vs 7.67 ug/L at day 57 with weekly flushing; federal limit 5 ug/L (1.69 exceeds California 1 ug/L, so the screen says federal) |
| s09 | 0:33.5–0:36.3 | Sampling photo (illustrative) | Each test costs money. Which next? | 2.8 s | Project premise; no cost figure claimed |
| s10 | 0:36.5–0:40.1 | Why it is still open | EPA lists four wait times, but no rule for choosing. | 3.6 s | EPA 817-F-21-011 lists 8/24/48/72 h; competitor matrix |
| s11 | 0:40.3–0:46.0 | Live app opens | The pipe physics is EPA's. We built what infers the history and picks the next test. | 5.7 s | Haupert et al. 2023 model; ensemble inference and budgeted test design are ours (CLAUDE.md section 5) |
| s12 | 0:46.4–0:50.8 | Step 1: four real results | Four results from a strong lab soak go in. The rest stay hidden. | 4.4 s | App: days 0-3 in use (49.6-11.6 mg/L, a lab soak far above field levels; stated on screen); later days hidden |
| s13 | 0:51.2–0:59.2 | Step 2: histories and range | Pasts from eight to forty-eight days all fit, so it forecasts a range. | 8.0 s | App: 4 plausible histories 7.8-48 d (true lab soak 14 d, on screen); day-27 90% forecast 1.64-5.58 mg/L (SIMULATED) |
| s14 | 0:59.6–1:05.6 | Step 3: next sample | With three tests to spend, it picks the stored sample that tells it most: day twenty. | 6.0 s | App: budget 3; first pick day-20 extraction (largest expected forecast-variance reduction) |
| s15 | 1:06.0–1:15.0 | Step 4: reveal and update | We reveal EPA's real result. The range halves, and still holds the hidden day-twenty-seven value. | 9.0 s | App: day 20 = 5.05 mg/L; day-27 range 1.64-5.58 -> 2.97-5.01 (width -48%); EPA held-out day 27 = 1.188% x 272 = 3.23 mg/L (data/processed/epa_fig2_long.csv), inside |
| s16 | 1:15.4–1:20.8 | Step 5: download the plan | It writes a plan an engineer can use, with its limits on it. | 5.4 s | Plan file exported during the take: supplemental, does not certify water safety |
| s17 | 1:21.2–1:36.0 | Step 6: your own data | Or load your own results from a spreadsheet, and it plans the next tests for your pipe. | 14.8 s | Custom investigation (live): template file with placeholder values, labelled on screen; plan of flush-and-wait tests shown |
| s18 | 1:36.6–1:44.7 | Results squares | In simulation, it always beat back-to-back testing and mostly tied the best schedule, chosen in hindsight. Re-planning didn't help. | 8.1 s | benchmark_v2_analysis.md: 12/0/0, 1/8/3, adaptive 0/4/8; metric |log error| of the rebound forecast; truths from a separate solver |
| s19 | 1:44.9–1:49.9 | Limits | A prototype. Wrong assumptions make it overconfident. Never proof of safety. | 5.0 s | 90% coverage 0.00-0.44 under model mismatch (benchmark_rows.csv); CLAUDE.md section 13 |
| s20 | 1:50.1–1:55.8 | Close | It helps pick the next test. The wildfire is gone, but the pipes remember. | 5.7 s | Project line |

Recording: one file per take in `video/voice/` (`s01.m4a` … `s20.m4a`), in a quiet room, 15–20 cm from the microphone.
The mix lowers the music under your voice and targets −15 LUFS with a true peak of −1.5 dBTP.

## Changes in this revision, and why

- **Timeline:** the 440× sample was taken about 11 weeks after the fire. The old "Eight months later … 440×" line made it sound like eight months. The card now reads "After the headlines" (the hackathon theme); the Nov 2018 → Jul 2019 dates stay underneath.
- **Credit and gap:** "The pipe physics is EPA's. We built what infers the history and picks the next test."
- **Payoff:** EPA's hidden day-27 result (3.2 mg/L) is now shown. It falls inside the narrowed range.
- **Benchmark:** the narration no longer celebrates "the plan updates". It says plainly that re-planning didn't help, and the card names the score and that the truths come from a separate solver.
- **Your own data:** Custom investigation is shown from CSV import to a computed test plan. It uses the app's own template file, labelled on screen as placeholder values, not real data.
- **Twins:** 1.7 µg/L is now labelled "under the federal limit", because it exceeds California's 1 µg/L.
- **Readability:** large on-screen numbers for each key result. The lab-soak data is marked as far above field levels.
