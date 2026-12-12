# Project description (draft; 1,987 chars with the benchmark placeholder; final text must stay ≤ 2,000)

<!-- BEGIN DESCRIPTION -->
After wildfires, benzene can soak into plastic water pipes and leak back out after flushing. Utilities have judged lines clean right after flushing, then seen contamination return. Advisories lasted months to a year (Santa Rosa 2017, Lahaina 2023, Altadena 2025). Yet no rule says when to take stagnation samples or how many.

PIPEMEMORY is open decision-support software for that one question: which stagnation samples to send to the lab next.
- It reimplements EPA's wall diffusion model (Haupert et al. 2023) and, with the paper's measured pipe geometry, reproduces all 10 published model curves within 2.6%.
- Because a pipe's exposure history is unknown, it keeps an ensemble of possible histories (concentration, duration, D, K). It weights them with a likelihood that treats nondetects as censored, never as zero.
- It predicts rebound with uncertainty bands and the probability of exceeding a limit.
- It picks the tests that most reduce forecast uncertainty within a fixed lab budget, then updates when results arrive.
- It flags when no modelled history fits the data.

Evidence: on EPA's public lab data, fitted on days 0–3, held-out days are predicted with ~18% typical error (RMS log 0.163), 2.5x better than naive decay fits; with unknown soak duration the history is not identifiable, which is why we keep an ensemble. Benchmark against random, uniform, conventional 72 h and heuristic schedules: [INSERT from results/benchmark.md, including cases where baselines win].

What is new is not the physics (EPA's) or Bayesian design (standard). It is the combination of uncertain-history inference, censored nondetects, rebound uncertainty and budgeted test selection, as open code. EPA named uncertain history as future work; we found no tool that does it.

Limits: benzene only, polyethylene pipe, stagnant conditions, one pipe at a time, lab-scale validation only. PIPEMEMORY does not determine that water is safe and does not replace required sampling. Research prototype.
<!-- END DESCRIPTION -->

## Theme connection (≤ 2 sentences)

Wildfire contamination of drinking-water pipes made headlines in Santa Rosa, Paradise and Los Angeles, but how to sample for benzene that hides in plastic pipe walls is still undecided. PIPEMEMORY works on that leftover technical problem after the cameras have gone.
