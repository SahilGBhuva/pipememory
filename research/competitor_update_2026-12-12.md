# PIPEMEMORY: adversarial prior-art update (2026-12-12)

This update extends `competitor_matrix.md` and does not repeat what that file already verified. It targets the gaps listed there (WRF 5106, newer EPA/Purdue work, the 2025 LA fires, GitHub, and generic adaptive or censored sampling design). The aim was to find overlap, not to confirm novelty.

Source marks:
- **[V]**: I opened and read the document or page.
- **[A]**: I read only the abstract, via OpenAlex metadata.
- **[S]**: I saw only search snippets or secondary reporting.

Capability columns are the same as the matrix: Wall, History, Censor, UQ, Adaptive, Budget, Open SW, Wildfire.

## 1. Most important overlap found (read this first)

**EPA ORD, Magnuson & Haupert, "Benzene Contamination of Drinking Water Systems following Wildfires: Remediation research and decision support"** (slide deck, about 2021-22) [V]
- URL: https://cfpub.epa.gov/si/si_public_file_download.cfm?p_download_id=543905&Lab=CESER
- The companion abstract is https://epa.gov/system/files/documents/2022-02/63_magnuson_abstract.pdf [V].
- **Overlap 1, unknown history.** Slide 8, "Modeling a Service Line Contaminated After a Wildfire", sets out exactly PIPEMEMORY's scenario. It notes that the concentrations at the start and end of contamination (C0, C1) are "unlikely to have been measured". It then models a post-flush stagnation sample C2, decontamination, and a second fixed-stagnation sample.
- **Overlap 2, decontamination duration.** Slides 9-11 estimate flushing duration from one stagnation sample, using the pipe diameter, a known contact duration, and a goal concentration such as the CA MCL of 1 µg/L. Their Goal B, staying below the goal for a 72 h stagnation, is close to our "rebound exceedance" quantity of interest. They compare continuous with intermittent flushing.
- **Overlap 3, translating stagnation times.** Slides 12-13 ask whether an 8 h stagnation result can predict the concentration after 72 h, given the water-use interval. This is a physics-based translation between stagnation durations, and it is a direct precursor to sampling-time reasoning.
- **Overlap 4, open questions.** The abstract frames the questions as "sampling strategies" and "how likely a building will be to exceeding a certain threshold".
- **Not present in the deck:**
  - The contact duration is treated as known, and there is a single deterministic parameter set (Mao et al. 2015 parameters).
  - There is no ensemble, likelihood or posterior.
  - There is no treatment of nondetects.
  - There are no uncertainty bands, only parameter variability noted as ongoing research.
  - There is no optimisation of which samples or stagnation durations to send to the lab, and no budget.
  - The model code is not public. The 2023 paper's script is "upon request".
- **Implication.** The physics-based link from a stagnation sample to a flushing or exceedance prediction is EPA ORD's idea, not ours. PIPEMEMORY's defensible additions are:
  - treating contact duration, concentration, D and K as uncertain jointly;
  - a censored likelihood;
  - posterior-predictive exceedance probabilities;
  - budgeted EIG selection of which tests to run.

**EPA Water-APT** (Excel AHP decision tool for choosing a remediation technology) [V slides 16-23 of the deck above]
- Paper: "Informing remediation of benzene contamination in drinking water distribution systems through multi-criteria decision analysis", J. Hazard. Mater. Adv. 2021, doi:10.1016/j.hazadv.2021.100013. Available at https://www.ncbi.nlm.nih.gov/pmc/articles/PMC10581403/ [S].
- It is a free wildfire-benzene decision tool, but it ranks remediation technologies (flushing, pigging, replacement and so on) by AHP. It has no physics, inference or sampling design.
- **Implication.** We cannot say "no decision-support tool exists for post-wildfire benzene". We can say that none exists for **sampling design**.

## 2. Water Research Foundation

**WRF Project 5106, "Post-Wildfire Distribution System Water Quality Impacts and Potential Responses"** (Whelton et al., Purdue; report dated 2025-03-05 per the WRF listing) [S]
- Project page: https://waterrf.org/node/3346996 (HTTP 403 for me).
- **The CONOPS plan / "Playbook"** (Oct 2024), https://engineering.purdue.edu/PlumbingSafety/resources/Wildfire-CONOPS-Plan-2024.pdf, served HTML to my fetcher, so I did not read it.
  - Its table of contents [V], from slide 25 of https://engineering.purdue.edu/PlumbingSafety/resources/Whelton-NASEM-2025-05-14.pdf, includes:
    - "Water sampling considerations"
    - "Decision-making considerations using results"
    - "Example return to service plan"
    - "Target chemicals"
    - "Water sampling SOPs"
- **Use after the 2025 LA fires** [V, APM Reports secondary]: https://www.apmreports.org/story/2025/08/26/wildfires-drinking-water-utilities-lean-on-andrew-whelton
  - LADWP used this playbook after the Palisades fire.
  - It ran 482 samples with 72 h stagnation and a broad VOC panel.
  - The reporting mentions no modelling or software.
- **Capabilities (from what I could see):**

| Wall | History | Censor | UQ | Adaptive | Budget | Open SW | Wildfire |
|---|---|---|---|---|---|---|---|
| qualitative | no | ? | no | ? (procedural) | ? | no (PDF guidance) | **yes** |

- **Risk.** The full 5106 report, which I could not access, might contain modelling chapters. The Whelton slides cite "Numerical modeling: >286 days vs <64 days of continuous flushing" for a 1-inch HDPE service line, attributed to Haupert et al. 2019 [V slide text]. So the modelling inside the WRF material appears to be the EPA forward model.

**Other WRF wildfire projects** [S]
- #5168, wildfire readiness (Brown and Caldwell / Portland / Waterloo; source-water focus): https://www.waterworld.com/drinking-water-treatment/press-release/14288425/research-project-to-prepare-water-utilities-for-wildfire-events
- #4590, treatment-process performance.
- #4482 (2013), utility survey.
- None of these is about pipe walls or sampling design.
- I found no evidence for projects numbered 5153, 5205 or 5288, nor for a wildfire Tailored Collaboration project.

## 3. Newer papers (2023-2026)

| Item | Wall | History | Censor | UQ | Adaptive | Budget | Open SW | Wildfire | Notes |
|---|---|---|---|---|---|---|---|---|---|
| MacArthur, Kaplan, Mathews, Seidel 2026, "Responding to Post-Wildfire Water System VOCs and SVOCs", AWWA Water Sci., doi:10.1002/aws2.70060 [A] | No | No | ? | No | Procedural (sample, then flush, then resample) | ? | No | Yes | Louisville (Marshall Fire): 882 samples and 94,469 analyses. 0.56% were above the MRL and 0.03% exceeded an MCL. After one flush, more than 95% were below the MCL; after two, all were. Also finds benzene is not a comprehensive surrogate. Full text returned 403. **Matters as a counter-argument:** in a mostly-metal system, simple flushing worked. |
| Metz, Fischer, Wham et al. 2026, Fire Technology, doi:10.1007/s10694-026-01898-z [A] | Experimental | No | No | No | No | No | No | Yes | Fire-compartment tests on HDPE, PVC and galvanized pipe. "Subsequent stagnation significantly increased VOC leaching" after flushing. Independent support for the rebound premise, with no modelling. |
| Isaacson, Verma, Whelton, Youngblood, Shah 2025, J. Hazard. Mater. 137562, doi:10.1016/j.jhazmat.2025.137562 [S] | Thermal-generation chemistry | No | No | No | No | No | No | Yes | Benzene formed in heated pipes. A source term, not wall diffusion. |
| McLatchy, Whelton et al. 2026, ACS ES&T Water 6(2):793, Maui community sampling, https://pmc.ncbi.nlm.nih.gov/articles/PMC12910593 [V] | No | No | No (reported only above the MRL) | No | GIS prioritisation by burn zone | Free testing, implicit | **Yes** (data and code on GitHub/Zenodo) | Yes | Spatial prioritisation of which properties to sample. No temporal design and no physics. |
| Mitchell, Gong, Moon, Wu 2025, "Bushfire Impact on Drinking Water Distribution Networks and Investigation Methods: A Review", Water Resour. Res., doi:10.1029/2024WR038225 [A] | Review | No | No | No | No | No | No | Yes (Australia) | A systematic review of investigation methods. I saw no design or inference tool in the abstract. |
| Mitchell et al. 2026, Environ. Res. Commun., doi:10.1088/2515-7620/aec83b [A] | Lab method | No | No | No | No | No | No | Yes | Compares capped and immersion leaching-test methods. |
| Dantsker, Zhuk, Brito 2025 preprint, "Detecting Sources of Drinking Water Contamination Originated by Wildfires", doi:10.20944/preprints202510.0950.v1 [V partial] | No (network transport with TDS sensors) | Yes (least-squares source location, intensity and a diffusion coefficient) | No | No | Flow-regime change as the excitation | No | No (Raspberry Pi; code not given) | Yes | Not peer reviewed. Wildfire-labelled inverse problem, but deterministic and network-scale. No wall reservoir. |
| Belongia et al. 2023, Sci. Adv., doi:10.1126/sciadv.adf9534 [V] | No | No | No | No | No | No | No | Yes | Literature review only. |
| EPA ORD "Wildfire Impacts on Water Infrastructure" page and Sept 2024 webinar, https://epa.gov/emergency-response-research/wildfire-impacts-water-infrastructure [V page] | Yes (research on hot and cold premise-plumbing uptake/release, Maui) | ? | ? | ? | ? | ? | No | Yes | The webinar (https://youtu.be/2psfMvMbQ4s) was not watched. **Possible unpublished EPA follow-up on uptake/release; watch it if time allows.** |

I found **no 2023-2026 peer-reviewed follow-up to Haupert et al. 2023** that performs history inference, UQ or sampling design. Searches covered OpenAlex, Crossref (rate-limited), web search, and the EPA and Purdue publication pages. The Purdue publications page stops at 2020.

## 4. Post-2025 LA fires (Eaton / Palisades): agency protocols and tools

- **CA AB 541 (2023), Health & Safety Code §116596** [S]
  - Requires benzene testing after a wildfire of 300 acres or more that damages structures.
  - Gives DDW authority to order testing. It is benzene-only, which Whelton/Purdue criticise.
  - Sources: https://legiscan.com/CA/bill/AB541/2023 and https://engineering.purdue.edu/PlumbingSafety/project/opinions/Opinion-Revision-CA-Code-Drinking-Water-Post-Fire-2025-02-26.pdf
- **SWRCB press release, 2025-05-09** [V]: https://waterboards.ca.gov/press_room/press_releases/2025/pr20250509-la-wildfire-recovery.html
  - Nine systems received formal orders for benzene screening.
  - Advisories were lifted after "comprehensive sampling and field verification".
  - It gives no protocol details and no tools.
- **SWRCB wildfire recovery page** [V]: https://www.waterboards.ca.gov/water_issues/programs/emp/wildfire_recovery/
  - Stage 2 is flush, then stagnate, then test, then re-flush and retest.
  - It states no stagnation duration and lists no models or dashboards.
- **Benzene maxima** (Whelton slides [V text]): Las Flores Water Co. 440 ppb; Lincoln Ave. 31 ppb; LADWP 22.5 ppb.
- **LADWP** [S news]: 276 sites tested, 14 then 8 sites above limits, and flushing. Customer flushing guidance only.
- **Pasadena Water & Power** [S]: do-not-drink notices lifted; FAQ only.
- **I found no published software, model, sampling-optimisation tool or dashboard** from LADWP, PWP, Cal Water or DDW for benzene in service lines.

## 5. Tools and GitHub (searched 2026-12-12 with `gh search repos` / `gh search code`)

- Repository queries returned **0** relevant repos for:
  - "benzene pipe"
  - "wildfire water quality"
  - "pipe permeation"
  - "PEX VOC"
  - "stagnation sampling"
  - "bayesian experimental design water"
  - "pipe wall diffusion"
  - "polyethylene diffusion"
  - "adaptive sampling contamination"
  - "censored nondetect bayesian"
- "wildfire drinking water" returned only `chopinregis/WaterOS-WildfireTreatability`: treatment-plant process governance, unrelated.
- "wildfire benzene" returned only the PIPEMEMORY repository itself.
- Code search for "Haupert" and for the paper DOI found no implementation of the EPA model.
- **KWR pipepermcalc** [V via PyPI/GitHub API]
  - Latest release 0.9.0 (2024-10-17); last commit 2024-11-18 ("added pvc to the description").
  - No new inverse, uncertainty or design features are visible.
- **`Faike123/PipePermCalc_Operator`** [V README]
  - A Streamlit dashboard wrapping pipepermcalc (forward and reverse soil-to-pipe permeation; PDF/JSON export), created 2026-07-27.
  - Not wildfire-related, and has no inference or design. **Note:** it is a precedent for "Streamlit + export" around permeation physics, so the UI pattern is not novel.
- **EPA Incident Action Checklist – Wildfires** (817-F-22-001, March 2022) [S]: https://www.epa.gov/system/files/documents/2022-03/220218-incident-action-checklist-wildfires.pdf
  - A "fire-specific sampling plan" that can be adjusted during the incident.
  - Qualitative, with no tool.
- **Oregon OHA post-wildfire VOC sampling guidance** [S]: https://www.oregon.gov/oha/PH/HEALTHYENVIRONMENTS/DRINKINGWATER/PREPAREDNESS/Documents/post-wildfire-VOC-sampling-guidance.pdf
  - 72 h stagnation is "optimal"; 24 or 48 h may serve as an initial indicator. This was already known.
- **Not checked:** AWWA wildfire resource hub and CDC/ATSDR. I did not reach them, and no snippet suggested a quantitative tool.

## 6. Generic adaptive or censored sampling design (other domains)

| Item | Wall | History | Censor | UQ | Adaptive | Budget | Open SW | Wildfire |
|---|---|---|---|---|---|---|---|---|
| Shen & Huan 2021/23, sequential BOED via policy-gradient RL, demonstrated on contaminant source inversion in convection-diffusion, https://arxiv.org/abs/2110.15335 [S] | No | Yes (source) | No | Yes | **Yes** (non-greedy, sequential) | Finite horizon | ? | No |
| Shen & Chen 2026, SBOED in infinite dimensions for PDE contaminant tracking, https://arxiv.org/abs/2601.05868 [S] | No | Yes | No | Yes | **Yes** | Horizon | ? | No |
| Argonne, Bayesian/geostatistical adaptive sampling programs, https://www.osti.gov/biblio/81017 [S] | No | Spatial plume | Indicator kriging | Yes | **Yes** | Implicit | No | No |
| USGS, "Evaluating data worth for ground-water management under uncertainty", https://pubs.usgs.gov/publication/70021443 [S] | No | Parameters | No | Yes | Data-worth | **Yes** (cost versus value) | No | No |
| "When enough is enough" Bayesian data worth for plume remediation, https://www.osti.gov/biblio/93920 [S] | No | Plume | No | Yes | VOI | **Yes** | No | No |
| EGU25-15707, VOI plus well-cost multi-objective monitoring, https://meetingorganizer.copernicus.org/EGU25/EGU25-15707.html [S] | No | ? | No | Yes | VOI | **Yes** | ? | No |
| Cowley 2024 PhD thesis (Newcastle), left-censored hydrocarbon groundwater data without DL/2 substitution, https://theses.ncl.ac.uk/jspui/bitstream/10443/6566/1/Cowley%20J%202024.pdf [S] | No | No | **Yes** | Yes | No | No | ? | No |

**Takeaway.** Budgeted, value-of-information and sequential Bayesian design (including non-greedy RL policies that beat greedy ones) and censored likelihoods are all established in groundwater and source-inversion work.
- PIPEMEMORY's greedy EIG is methodologically **less** sophisticated than Shen & Huan's sequential policy.
- Claim application novelty, not method novelty.
- Name greedy myopia as a limitation.

## 7. Revised exact missing capability (defensible given the evidence)

1. EPA ORD already maps a single stagnation sample to flushing duration and to a longer-stagnation concentration through wall diffusion, assuming the contact history is known (Magnuson & Haupert slides).
2. I found no published method or tool that treats the post-wildfire contact concentration, contact duration and pipe D and K as **jointly uncertain**, and fits them from sparse stagnation samples with a **censored-nondetect likelihood**.
3. Nor did I find one that turns that ensemble into **posterior-predictive rebound and threshold-exceedance probabilities** for a stated stagnation test.
4. Nor did I find one that ranks **which stagnation tests or durations to send to the lab next under a fixed budget** by expected information or variance reduction, updated as results arrive.
5. Nor did I find that combination available as open, runnable code. Existing tools are guidance PDFs (WRF CONOPS, EPA, OHA), a remediation-selection spreadsheet (Water-APT), forward permeation code (pipepermcalc), or generic BOED.

## 8. Could not access or verify

- **WRF 5106 full report and executive summary**: waterrf.org returned 403. The CONOPS PDF URL served HTML instead of the PDF. Its modelling content is unknown. **This remains the biggest residual risk.**
- **MacArthur et al. 2026** (AWWA Water Science) full text: Wiley returned 403. I read the abstract only.
- **CPR / APM article**: cpr.org returned 403. I read the APM Reports version instead.
- **Water-APT paper** (PMC10581403): snippet only.
- **EPA Sept 2024 wildfire webinar** (YouTube): not watched. It may describe newer EPA uptake/release modelling, including hot-water pipes.
- **Isaacson 2025 J. Hazard. Mater.**: no abstract available. Snippet only.
- **AWWA wildfire resources, CDC/ATSDR pages and Cal Water**: not reached.
- **DDW formal orders to the 9 LA systems** (which may specify stagnation protocols): not found online.
- **EPA Science Inventory**: no direct search interface used. Only records surfaced by web search were checked.
- **Crossref**: rate-limited after one query. OpenAlex was used instead.
- **Earlier GitHub caveat now resolved**: no rate limiting this time, so all queries above completed.
