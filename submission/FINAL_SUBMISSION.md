# PIPEMEMORY: final submission answers

Copy and paste each block into the form. Character counts are exact, including line breaks within each block. **Do not submit until Sahil approves.** Prepared 2026-12-12.

## Before you submit (only you can do these)

1. **Check the official form and the kickoff email or Discord.** The public site, [blindspothack.io](https://www.blindspothack.io/), lists only "your public repo link and a 2-3 minute demo video". It does not publish the form's fields or limits, so the 2,000-character description and 2-sentence theme limits come from our earlier notes. If the form's field names differ, map these answers onto them.
2. **Video:** final, 1:59, uploaded unlisted at https://youtu.be/3LYf3KbB3Dw and playable without signing in (checked).
3. **Rename the YouTube video:** its title ends in "Copy" ("PIPEMEMORY | Non-Trivial Blind Spot Hackathon 2026 Copy"). Remove it in YouTube Studio.
4. **Add the credits to the YouTube description (required).** The CC BY-SA 4.0 photos need attribution, a licence link and a list of changes; the DoW footage needs its disclaimer. Paste the "YouTube description credits" block below.
5. **Eligibility (site):** a team of 1–4 people, aged 14–20 and pre-university; the repo was started after kickoff. The repo was created 2026-12-12 12:49 PT; kickoff was 06:00 AoE (10:00 PT). The first commit is at 12:33 PT, after kickoff.
6. **Deadline:** Sun 13 Dec, 06:00 AoE (10:00 AM PT). Target: 9:15 AM PT.
7. **AI-use wording:** settled. Claude Code is the only AI tool used; the README matches.
8. **Repo:** final documentation and the video session's final commits are pushed.

## Links (checked 2026-12-12 PT)

| Item | URL | Status |
|---|---|---|
| Public repo | https://github.com/SahilGBhuva/pipememory | 200, public, created after kickoff, 130+ commits of authentic history |
| Live app | https://pipememory.vercel.app (landing) · https://pipememory.vercel.app/app | 200; API computes server-side (judge agent called `/api/health`, `/api/meta` and `/api/epa/benchmark`; a negative budget is rejected with 422) |
| Demo video | https://youtu.be/3LYf3KbB3Dw | 200, unlisted, 1:59, playable without signing in |
| Tests | `.venv/bin/python -m pytest -q` | 276 passed, 2 strict xfails that document known limits (independent judge run) |

## Field answers

### Project name

*10 characters*

```text
PIPEMEMORY
```

### One-line tagline

*152 characters · use if the form asks*

```text
Which lab test should a utility run next on a post-wildfire plastic water line? Open software built on EPA's pipe-wall physics, with stated uncertainty.
```

### Project description

*1,977 characters · limit 2,000 · still under 2,000 even if line breaks count twice (1,990)*

```text
After a wildfire, plastic service lines can absorb benzene, a carcinogen, and release it back for weeks. Flushing clears the water but not the pipe wall, so a clean post-flush sample can miss what returns. About 11 weeks after the Camp Fire, one service line in Paradise measured 2,200 µg/L, 440 times the federal drinking-water limit (Draper 2022). California's 2025 Safe Drinking Water Plan expects such contamination "to occur routinely".

For each line, utilities must choose tests and timing. EPA guidance lists 8–72 hour standing-water tests but no rule for choosing; each line's exposure history is unknown, and lab capacity is limited.

PIPEMEMORY helps engineers choose. Enter a pipe's dimensions and upload your own lab results (typed or CSV), and it:
- weighs many possible exposure histories by fit to the results; non-detects count as "below the detection limit", never zero
- forecasts rebound as a range, with the chance of exceeding the limit
- ranks the next tests within your lab budget, explains each choice, and exports an investigation plan

It builds on EPA's pipe-wall model (Haupert 2023). EPA predicts from one sample when the history is known, and field guides use fixed 72-hour tests; we found no open tool that infers the unknown history and plans tests from it.

Evidence: it matches EPA's 10 published model curves (a code check). Fitted on the first four days of EPA lab data, it predicted later days with about 2.5× less error than the best simple curve fit (retrospective). In simulation it beat back-to-back 72-hour testing in all 12 setups; against the best fixed schedule picked in hindsight: better in 1, worse in 3, no clear difference in 8.

Limits: it failed on independent Purdue lab data. It warns when results fit no modelled history, but cannot catch every wrong model, especially with two samples or fewer. Benzene in polyethylene, standing water and lab evidence only. It never certifies water as safe or replaces required testing.
```

### Theme connection: After the headlines

*281 characters · 2 sentences*

```text
Benzene from the Santa Rosa and Paradise fires left the news years ago, but it can stay in plastic pipe walls and return weeks after flushing. Long after the cameras leave, utilities still have to decide which lines to retest and when; PIPEMEMORY helps them choose those lab tests.
```

### Who else is working on this, and what is missing

*795 characters · use for a neglectedness or "who else" field*

```text
EPA researchers (Haupert, Magnuson) built the benzene pipe-wall physics we use and make deterministic one-sample predictions when the exposure duration is known. EPA's 2021 guidance and state and university field guides (Oregon OHA, Purdue/WRF) use fixed 8–72 h stagnation tests, typically 72 h, with no quantitative rule for choosing. EPA's Water-APT ranks remediation options; a Wildfire Vulnerability Explorer maps where benzene exceedances are likely; network sampling-design methods (Rodriguez 2021) choose locations in flowing networks without a pipe wall. We found no open tool that infers an unknown exposure history from censored lab results and uses it to choose the next stagnation tests under a lab budget. We did not read the subscriber-only WRF 5106 report, our largest search gap.
```

### What it cannot do yet

*640 characters · use for an honesty or limitations field*

```text
No field validation: evidence is EPA lab data (retrospective) and simulation. It did not fit an independent Purdue dataset. It does not beat the best fixed sampling schedule chosen in hindsight, and re-planning midway did worse. When the model's assumptions are wrong its ranges usually miss (its 90% ranges held the truth in 0–44% of cases), and with fewer than 3 detected results it cannot reliably detect a wrong model, and warns that the fit is provisional. It cannot pin down one exposure history: several fit the same results, so it reports a range. Benzene in polyethylene under standing water only. It never certifies water as safe.
```

### AI tools used and how

*598 characters · site: "Tell us which tools you used and how"*

```text
Built with Claude Code (Anthropic), which did the implementation: code, simulations, literature searches (including recovering the measured pipe geometry from the paper's supplement) and production. I chose the problem, set the scientific and safety rules (no invented numbers, evidence labelled, non-detects never treated as zero, no safety certification), reviewed the results including the unfavourable ones, made the product and design decisions, and approved every merge and deployment. Every reported number comes from a committed, deterministic script; many commits list Claude as co-author.
```

### Prior or pre-existing code

*266 characters*

```text
None. All code was written during the hackathon in this fresh repo. It reimplements the published EPA model (Haupert et al. 2023) from the paper; EPA's own script is available only on request and was not used. The EPA dataset is public domain (doi:10.23719/1528322).
```

### YouTube description credits (paste at the end of the video description)

```text
Credits
Aerial footage and helicopter audio: Senior Airman Crystal Housman, U.S. Air National Guard (California), Camp Fire aerial footage, Nov. 16, 2018. Public domain. The appearance of U.S. Department of War (DoW) visual information does not imply or constitute DoW endorsement.
Photographs of Paradise by Frank Schulenburg, CC BY-SA 4.0 (https://creativecommons.org/licenses/by-sa/4.0/): https://commons.wikimedia.org/wiki/File:Paradise_after_the_Camp_Fire,_July_2019-7436.jpg and https://commons.wikimedia.org/wiki/File:Paradise_after_the_Camp_Fire,_July_2019-7438.jpg. Changes: resized, cropped, animated, darkened, text added.
Tap-sampling photo: Paul Bradley, U.S. Geological Survey (public domain).
Lab data: U.S. EPA, doi:10.23719/1528322 (public domain).
Music, sound, 3D renders and graphics: original, generated by the project's code. Narration: my own voice.
```

### Research sources

Paste [`references.md`](references.md), or this short list if the field is small:

```text
Haupert et al. 2023, ACS ES&T Water, doi:10.1021/acsestwater.3c00040 (PMC10569255) and SI Table S1
US EPA 2023 dataset, Sorption modeling data for benzene in polyethylene pipe, doi:10.23719/1528322
US EPA 2021, VOC contamination of distribution systems after wildfires, EPA 817-F-21-011
Draper et al. 2022, ACS ES&T Water, doi:10.1021/acsestwater.1c00401 (PMC9135032)
Solomon et al. 2021, ACS ES&T Water, doi:10.1021/acsestwater.1c00129 (PMC8370107)
California State Water Board, 2025 Safe Drinking Water Plan, p. 98
Huang 2018, Purdue (independent lab data; see results/independent_huang2018.md)
Rodriguez et al. 2021, J Infrastruct Syst (PMC9628260); Haupert et al. 2021 Water-APT (PMC10581403)
Schmidt et al. 2022, Machine Learning with Applications; Wildfire Vulnerability Explorer (wildfirevulnerability.eemsonline.org)
Full list with read status: submission/references.md
```

## Video narration (final, as recorded; full script in `video/narration/SCRIPT.md`)

- **Optimizer pick (s14):** "With three tests to spend, it picks the stored sample that tells it most about day twenty-seven: day twenty."
- **Benchmark (s18):** "In computer tests, it beat back-to-back testing in every setup. Against the best hindsight schedule, most were too close to call, some worse. Re-planning didn't help."
- **Limits (s19):** "A prototype. Wrong assumptions make it overconfident. Never proof of safety."
- **Who else (s10, s11 and the card):** "EPA lists four wait times, but no rule for choosing." / "The pipe physics is EPA's. We built what infers the history and picks the next test." Card: "...we found no open tool that infers a pipe wall's hidden history and picks the next test."

These match the written answers above.

## Adversarial review: where we stand

Three skeptical-judge agents reviewed the live site, the repo and the written answers; a fourth agent checked the official requirements. The validation session then verified every claim (no critical errors; its fixes are applied). This section is internal: do not paste it into the form.

| Reviewer | Scores |
|---|---|
| Environmental-engineering judge | Importance 6, Neglectedness 7.5 |
| Technical judge | Build 8, Honesty 8.5 |
| Cold 3-minute judge | Importance 8, Neglectedness 7, Tractability 7, Honesty 9 |

These are agent opinions, not predictions.

**Strongest reasons we could win**
- **Real, verified computation.** The solver matches all 10 EPA model curves. On EPA's real lab data, a leak-free hold-out gives about 2.5× less error than the best simple curve fit. 276 tests pass, and the live API computes.
- **Unusual honesty.** We publish the 1/8/3 result against the hindsight-best schedule, the adaptive variant losing, and the independent dataset the physics failed to fit.
- **An exact theme fit**, with a concrete mechanism: clean after flushing, contaminated again after stagnation.

**Strongest reasons we could lose, and what the answers now do about them**

1. **The optimizer does not beat a well-chosen fixed schedule.** The answers frame its value as choosing a competitive plan without hindsight, and never claim superiority.
2. **The importance chain is weak.** Utilities often replace lines outright (Paradise, Santa Rosa), and a lab test is cheap next to a replacement. The answers now name the beneficiary and limit the scope to plastic lines kept in service. The cost of a missed rebound is the residual risk.
3. **No field validation, and a cross-lab failure.** Both are stated plainly.
4. **Jargon.** RMS log, censored and ensemble are now explained or moved to parentheses, and the description opens with the plain mechanism and who it helps.
5. **Possible missed prior work:** the WRF 5106 report (subscriber-only) and generic spatial sampling planners such as Visual Sample Plan. These are declared as search gaps; we claim nothing about tools we have not examined.

**Source checks during the review**
- Draper 2022 confirmed: 2,200 µg/L in an HDPE line.
- The California 2025 plan, PDF page 99 (printed p. 98), confirmed: "this type of distribution system contamination is expected to occur routinely".
