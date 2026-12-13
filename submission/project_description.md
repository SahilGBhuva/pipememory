# Project description (final; 1,977 characters ≤ 2,000)

Every number below traces to a committed result; see `submission/SUBMISSION.md` for the source map. Every form answer: `submission/FINAL_SUBMISSION.md`.

<!-- BEGIN DESCRIPTION -->
After a wildfire, plastic service lines can absorb benzene, a carcinogen, and release it back for weeks. Flushing clears the water but not the pipe wall, so a clean post-flush sample can miss what returns. About 11 weeks after the Camp Fire, one service line in Paradise measured 2,200 µg/L, 440 times the federal drinking-water limit (Draper 2022). California's 2025 Safe Drinking Water Plan expects such contamination "to occur routinely".

For each line, utilities must choose tests and timing. EPA guidance lists 8–72 hour standing-water tests but no rule for choosing; each line's exposure history is unknown, and lab capacity is limited.

PIPEMEMORY helps engineers choose. Enter a pipe's dimensions and upload your own lab results (typed or CSV), and it:
- weighs many possible exposure histories by fit to the results; non-detects count as "below the detection limit", never zero
- forecasts rebound as a range, with the chance of exceeding the limit
- ranks the next tests within your lab budget, explains each choice, and exports an investigation plan

It builds on EPA's pipe-wall model (Haupert 2023). EPA predicts from one sample when the history is known, and field guides use fixed 72-hour tests; we found no open tool that infers the unknown history and plans tests from it.

Evidence: it matches EPA's 10 published model curves (a code check). Fitted on the first four days of EPA lab data, it predicted later days with about 2.5× less error than the best simple curve fit (retrospective). In simulation it beat back-to-back 72-hour testing in all 12 setups; against the best fixed schedule picked in hindsight: better in 1, worse in 3, no clear difference in 8.

Limits: it failed on independent Purdue lab data. It warns when results fit no modelled history, but cannot catch every wrong model, especially with two samples or fewer. Benzene in polyethylene, standing water and lab evidence only. It never certifies water as safe or replaces required testing.
<!-- END DESCRIPTION -->

## Theme connection: After the Headlines (2 sentences, 281 characters)

<!-- BEGIN THEME -->
Benzene from the Santa Rosa and Paradise fires left the news years ago, but it can stay in plastic pipe walls and return weeks after flushing. Long after the cameras leave, utilities still have to decide which lines to retest and when; PIPEMEMORY helps them choose those lab tests.
<!-- END THEME -->
