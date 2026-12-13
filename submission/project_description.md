# Project description (final; 1,998 characters ≤ 2,000)

Every number below traces to a committed result; see `submission/SUBMISSION.md` for the source map.

<!-- BEGIN DESCRIPTION -->
After wildfires, benzene can soak into plastic water-service lines and leak back after flushing, so a clean post-flush sample can miss contamination that returns during stagnation. One Camp Fire HDPE line measured 2,200 µg/L about 11 weeks after the fire (Draper 2022); the federal limit is 5 µg/L, California's 1. Guidance lists 8–72 h stagnation tests but no rule for choosing them, and a line's exposure history is unknown.

PIPEMEMORY is open decision-support code for one question: which stagnation samples to send to the lab next.
- Reimplements EPA's wall-diffusion model (Haupert 2023); with measured pipe geometry it matches all 10 published model curves within 2.6%.
- Keeps an ensemble of possible exposure histories, weighted by a likelihood that treats nondetects as censored, never zero.
- Forecasts rebound with intervals and P(exceed limit), and flags when no history fits.
- Picks tests under a lab budget and updates as results arrive.
- Accepts a user's own pipe size and lab data (typed or CSV); not field-validated.

Evidence (EPA lab data, retrospective): fitted on days 0–3, held-out days are predicted at RMS log 0.163 vs 0.420 for a decay fit. Simulation benchmark (300 simulated pipes, 12 settings): beats back-to-back 72 h sampling in 12/12 settings, but against the best fixed schedule chosen in hindsight it wins 1, ties 8, loses 3; the adaptive variant does worse. Independent Purdue data were NOT reproduced; the tool flags mismatch from the 3rd sample.

New: not the physics (EPA's) or design theory. Related: EPA's deterministic one-sample predictions, Water-APT (ranks remediation), a spatial benzene-risk map (Schmidt 2022), network sampling design without pipe walls (Rodriguez 2021). We found none combining unknown-history inference, censored data, wall diffusion, probabilistic rebound and budgeted test choice.

Limits: benzene, polyethylene, stagnant water, lab-scale only. It never certifies water as safe or replaces required sampling. Research prototype.
<!-- END DESCRIPTION -->

## Theme connection: After the Headlines (2 sentences, 370 characters)

<!-- BEGIN THEME -->
The wildfires that contaminated drinking water in Santa Rosa, Paradise and Los Angeles have left the news, but benzene stored in plastic pipe walls can outlast the headlines, and we found no public quantitative rule for how to sample for it. PIPEMEMORY works on that unglamorous leftover problem: deciding which lab tests to run on each line after the cameras have gone.
<!-- END THEME -->
