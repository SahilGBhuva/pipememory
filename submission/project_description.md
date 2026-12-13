# Project description (final; 1,970 characters ≤ 2,000)

Every number below traces to a committed result; see `submission/SUBMISSION.md` for the source map. Every form answer: `submission/FINAL_SUBMISSION.md`.

<!-- BEGIN DESCRIPTION -->
After a wildfire, plastic water-service lines can absorb benzene, a carcinogen, and leak it back for weeks. Flushing clears the water, not the pipe wall, so a clean post-flush sample can miss what returns. One Camp Fire plastic line still measured 2,200 µg/L 11 weeks after the fire (Draper 2022); the federal limit is 5 µg/L, California's 1.

Who it helps: utility engineers deciding, for plastic lines kept in service, which stagnation samples (water left standing 8–72 h) to send to a limited lab next. EPA guidance lists these wait times but no rule for choosing; each line's exposure history is unknown.

PIPEMEMORY builds on EPA's published pipe-wall model (Haupert 2023). It:
- keeps many possible contamination histories, weighted by fit to the lab results; non-detects count as "below the limit", never zero.
- forecasts rebound as a range, with the chance of exceeding the limit; warns when no history fits.
- ranks next tests within a lab budget by how much each narrows that forecast. Takes users' own data.

Evidence:
- Matches all 10 of EPA's published model curves (code check).
- Fitted on days 0–3 of EPA's real lab data, it predicts later days with ~2.5× less error than the best simple curve fit (RMS log 0.163 vs 0.420; retrospective, not field).
- In simulation (300 pipes, 12 setups) it beat back-to-back 72 h testing in all 12, but only matched the best fixed schedule picked in hindsight (1 better, 8 tied, 3 worse); re-planning midway did worse. Its value: a competitive plan without hindsight.
- It did not fit independent Purdue lab data; in one series it warned of the mismatch only at the third sample.

Who else: EPA built the physics and predicts from one sample with a known history; field guides use fixed 72 h tests; network sampling tools omit the wall. We found none that plans tests for an unknown history.

Limits: benzene, polyethylene, standing water, lab evidence only. It never certifies water safe or replaces required testing.
<!-- END DESCRIPTION -->

## Theme connection: After the Headlines (2 sentences, 281 characters)

<!-- BEGIN THEME -->
Benzene from the Santa Rosa and Paradise fires left the news years ago, but it can stay in plastic pipe walls and return weeks after flushing. Long after the cameras leave, utilities still have to decide which lines to retest and when; PIPEMEMORY helps them choose those lab tests.
<!-- END THEME -->
