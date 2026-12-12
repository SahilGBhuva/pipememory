# Phase 2 research: WRF 5106 / CONOPS sampling design, and independent datasets

Date: 2026-12-12. This extends `competitor_update_2026-12-12.md` (§WRF 5106) and does not repeat it.
Marks: **[V]** = I opened and read the document or file myself; **[S]** = search snippet or secondary summary only.
Rules followed: public sources only. No logins, no paywall or bot-check bypass. waterrf.org serves a Cloudflare challenge and returns 403, so I stopped there.
Scratch copies (untrusted, not in the repo): `/private/tmp/claude-502/s/381014373540/scratchpad/datasets/`

---

## Part A: what the CONOPS playbook and WRF 5106 say about sampling design

### Primary or near-primary public evidence

1. **CONOPS table of contents** [V]: Whelton slides, Paradise 2026-10-17 (slide 15) and LA 2025-01-15. Relevant sections:
   - §10 "Water sampling considerations"
   - §11 "Decision-making considerations using water sample results"
   - §9 "Post-fire chemical analysis"
   - App. A "Example return to service plan"
   - App. C "Target chemicals for water sampling"
   - App. D "Water sampling SOPs"
   - Citation: Whelton, Isaacson, Shah (2024), *CONOPS Plan for Water Distribution System Testing and Recovery*, WRF Project 5106. The file is `waterrf.org/serve-file/resource/PROJECTPAPER-5106-1.pdf`, which returned 403 behind a Cloudflare challenge.
   - URLs: https://engineering.purdue.edu/PlumbingSafety/resources/Paradise-Whelton-2026-10-17.pdf and https://engineering.purdue.edu/PlumbingSafety/resources/LA-Fires-Water-Intro-2025-01-15-AWhelton.pdf
2. **Decision framing** [V], slide 16 of the same decks: "There are 3 main phases of water utility response decisions".
   - "Repeated sampling" and "Laboratories" appear as boxes in phases 2–3.
   - Slide 17 (Paradise 2026): utilities "should rate customer buildings to assess their potential for being a SOURCE of the contamination."
   - So the prioritization is a qualitative damage-scale rating, not a computed score.
3. **Stagnation rule** [V], LA 2025 deck, slide 6: "To assess VOC contamination, you must stagnate before taking a sample (i.e., 72 hr)".
   - Whelton slides also say repeated sampling at a location was needed, that "soak time" was often >72 h, and that duplicate samples sometimes differed by +77% benzene [S].
4. **Purdue opinion on revising CA code**, 2025-02-26 [V]. It cites the CONOPS and is the most specific public text from the same team. https://engineering.purdue.edu/PlumbingSafety/project/opinions/Opinion-Revision-CA-Code-Drinking-Water-Post-Fire-2025-02-26.pdf
   - Test 51 fire-related VOCs by EPA 524.2/524.4, with MDL ≤ 0.5 ppb.
   - Test hydrants, service lines, meters and appurtenances.
   - "To remove the water advisory, representative VOC sample collection and analysis shall be conducted after a 72 hour stagnation period … A 24 hour or 48 hour stagnation period may be used as an initial indicator … but shall not be used for final certification."
   - Lab reports must be public within 7 days.
   - The opinion contains **no sample counts, no statistics and no model.**
5. **Modelling in the team's talks** [V], Clarke workshop 2026-01-21, slide 16: "Stagnation needed to find contamination"; "Numerical modeling: Greater than 286 days vs. less than 64 days of continuous water flushing for 1-inch HDPE service line"; "Collaboration between Us & USEPA".
   - The model is used only for decontamination duration (the EPA forward model, Haupert & Magnuson 2019). It is **not** used for sampling design.
   - https://engineering.purdue.edu/PlumbingSafety/resources/Water-x-Fire-Clarke-Workshop-Whelton-2026-01-21.pdf
6. **Paradise 2026 "lessons" slide** [V]: "Use EPA Method 524.2 as the minimum … Confirm your lab screens for what you need … Make data and methods publicly available … The absence of benzene doesn't mean your drinking water is safe."
7. **Adoption** [V], RAD-20 Coimbra slides 2026-11-01: CONOPS "Adopted by 12 utilities after 2025 L.A. Fires and 2026 Spokane Fires."
   - There is a 2026 Utilities Policy paper (doi 10.1016/j.jup.2026.102245) that I did not open, because it is hosted by Elsevier.
   - LADWP's Jonathan Leung said staff "referred to this playbook" [S, CPR via search; cpr.org returned 403].
8. **AEESP/AWWA 2025 deck** [V]: the text layer is mostly images. It cites the 5106 report and lists target chemicals. It has no sampling-design rule in extractable text.

### Utility and regulator implementations

- **LADWP Water Quality Restoration page** [V counts / S protocol]:
  - Protocol [S]: after flushing, "service lines must be stagnated for 72 hours before collecting samples"; testing must proceed "upstream to downstream" between zones; DDW-approved screening plan; benzene plus Title 22 VOCs.
  - What I read on the page [V] is aggregate counts only:
    - 602 customer-tap samples, 0 benzene-positive
    - 49 compliance VOC samples
    - 498 service laterals flushed
    - 189 dead ends identified
  - The page has no per-location data, no repeat rule and no statistics. https://webprod.ladwp.com/who-we-are/water-system/water-quality/water-quality-restoration
- **LA County Waterworks District 29, Post-Fire Water Quality Reports** [V]:
  - One district-wide range per analyte. Benzene is "ND", DLR 0.5 ppb, MCL 1 ppb.
  - No downloadable files, no per-address time series, no stagnation hours.
- **CA SWRCB wildfire recovery page** [V]: flush → stagnate → test. If contaminated, flush, stagnate again and retest. Prioritize sources, tanks and reservoirs. It gives no stagnation hours, sample counts or clearance statistic.
- **EPA 2021** (already in the repo): 8/24/48/72 h stagnation options with no rule for choosing between them.

### Answer to the key question

From everything public, the CONOPS approach is **procedural and expert-rule based**:
- a fixed stagnation of **72 h for clearance**, with 24/48 h only for screening
- repeated sampling until results are acceptable
- a broad VOC panel with MDL ≤ 0.5 ppb
- qualitative prioritization by building and infrastructure damage and depressurization
- upstream→downstream sequencing (LADWP)
- public reporting

I found **no public evidence** of any of the following:
- a quantitative or model-based rule for choosing stagnation duration, number of samples, or which lines to resample
- statistical handling of nondetects (Solomon 2021 used PQL/√2; the CONOPS materials say nothing on this)
- use of the EPA diffusion/partitioning model for *sampling design*, as opposed to illustrating decontamination time

**Confidence: moderate (about 70%).** Reasons:
- Six independent public renderings by the same team (TOC, slides, an opinion letter that codifies its recommendations, workshop talks) and the implementations by LADWP and SWRCB all show fixed-duration procedural rules.
- But I have **not read** CONOPS §10–11, Appendix D, or the 5106 final report (Mar 2025). Those could contain a decision tree or sample-size guidance.
- A model-based optimal-design method would be out of character with every derived document, but that is not proof.

**Wording for the submission:** "public descriptions of the CONOPS playbook show fixed 72-h stagnation and repeated-sampling procedures; we found no public description of model-based or statistical sample selection", not "CONOPS has no model".

---

## Part B: independent experimental datasets beyond Haupert et al. 2023

Usability key: **(i)** validating benzene D/K physics; **(ii)** testing history inference (known exposure, release under a schedule, censoring); **(iii)** field rebound demo.

### B1. EPA toluene–PEX flushing dataset (Haupert & Magnuson 2019, J. Environ. Eng. 145(7)) [V downloaded]

- **Source and access:**
  - Catalog: https://catalog.data.gov/dataset/magnusonmatthew_a-893d_dataset_20180816-xlsx; DOI https://doi.org/10.23719/1502531
  - File: https://pasteur.epa.gov/uploads/10.23719/1502531/MagnusonMatthew_A-893d_dataset_20180816.xlsx (158 KB, downloaded)
  - "Access level: public", EPA ScienceHub license [V metadata]. This is a federal work. The paper itself is paywalled.
- **Shape** [V, openpyxl, values only]:

| Sheet | Rows | Contents |
|---|---|---|
| Fig 2 | 1,501 | `Time (h)`, `Experimental C (mg/L)`, `Model C (mg/L)`. Uptake/soak, starting at 32.2 mg/L |
| Fig 3 | 412 | Six series a–f of `Time (h)`, `C/C0` |
| Fig 4 | 161 | Triplicate experimental `C/C0` (stagnant desorption), triplicate `C/Cf`, plus model columns |
| Fig 5 | 97 | Model-only wall profiles (8/24/72/336 h) |
| Fig 6 | 96 | Model-only flushing results |
| Fig 7 | 96 | Model-only flushing results |
| Fig 8 | 101 | Model-only flushing results |

- **Experimental context** [V], EPA HSRP webinar slides, Sept 2018 (https://www.epa.gov/sites/production/files/2020-03/documents/508removal_of_organic_contaminants_from_polyethylene_drinking_water_pipes_by_flushing.pdf):
  - Toluene measured by fluorescence, in PEX.
  - Rinsing for (a) 2 min, (b) 1 h, (c) 2 h, followed by a post-rinse extraction. The model under-predicts by about 8%, and has about 3% error otherwise.
  - Stagnant (de)sorption with sacrificed segments; MAE about 3.1%.
  - Scenario: 3/8" PEX-a. Slides state K_pw = 5 for the example.
  - **Not yet established:** which Fig 3 series are experimental and which are model, and the pipe ID and wall thickness. Both are in the paywalled paper.
- **Usable:**
  - (i) Partially: it tests the *same* diffusion–partition model form on a different solute. Benzene D/K cannot be taken from it. It comes from the same EPA lab, so it is an independent experiment but not an independent group.
  - (ii) Yes, as a "hidden flush duration" test: known rinse lengths, then measured release.
  - (iii) No.

### B2. Huang (Purdue) 2018 dissertation, Ch. 1 = Huang et al. 2017, J. Hazard. Mater. 339:385–394 [V downloaded]

- **Source and access:**
  - https://hammer.purdue.edu/articles/thesis/Towards_A_Better_Understanding_of_Contaminant_Fate_in_Plastic_Plumbing_Systems_and_Their_Remediation/7409177
  - PDF: https://ndownloader.figshare.com/files/13745795 (121 pp)
  - **CC BY 4.0.** The tables carry "Reproduced with permission by the Water Research Foundation (2016)". Cite both the dissertation and WRF. The numbers are facts; do not copy the tables verbatim.
- **Design** [V]:
  - Pipes: PEX-A, PEX-B, HDPE, CPVC and copper. ID 1.70, 1.68, 2.09, 1.77 and 2.06 cm respectively.
  - Exposure: filled with crude-oil-saturated water (0.05% or 0.3% v/v), no headspace, **3-day stagnant exposure**, triplicates.
  - Then drained, rinsed (~200 mL), and refilled with synthetic tap water **every 3 days for 30 days**.
  - Sampled on days 3, 6, 9, 15 and 30, so the changeouts on days 12, 18, 21, 24 and 27 were *not* sampled. This is my reading of "repeated every three days".
  - HS-SPME-GC/MS, **benzene MDL 0.24 µg/L**. Nondetects are reported as "-". Only means are tabulated; SDs appear in Fig 1.2 (bar chart).
- **Benzene values (µg/L, mean of 3)** [V], 0.3% condition, days 3/6/9/15/30:
  - PEX-A: 1,434 / 121 / 51.3 / 21.0 / 0.23
  - PEX-B: 1,168 / 80.2 / 37.6 / 16.5 / 0.34
  - HDPE: 1,274 / 100.5 / 47.4 / 18.5 / 0.28
  - The 0.05% condition HDPE: 39.6 / 24.2 / 5.03 / 2.10 / 0.25
- **Uptake:**
  - Initial benzene in the "crude oil water" was 935 ± 41 µg/L [V]. After 3 days in the 0.05% mix, PEX-A was 255, PEX-B 269 and HDPE 214 µg/L.
  - **Ambiguity:** the text does not state clearly which mixture the 935 belongs to. The day-3 0.3% release values (>935) imply that the 0.3% initial concentration was higher and is not stated.
- **Not stated** in what I read: wall thickness and coupon length (probably SDR-9 CTS; this is an assumption). Benzene was a co-solute in a BTEX/PAH mixture.
- **Usable:**
  - (i) Partially: uptake (935 → ~214–269 µg/L in 3 d) plus the release decay could constrain K and D for these pipes, if a wall thickness is assumed.
  - (ii) **Yes, the best independent test found.** Known 3-day exposure history, a documented changeout schedule, sparse sampled days, nondetect/near-MDL values at day 30, triplicate means, and an independent lab (Purdue, not EPA).
  - (iii) No.
- This is a lab bench study, not a field study.

### B3. Isaacson (Purdue) 2024 dissertation, Ch. 5: water-supply connectors [V downloaded]

- **Source and access:** https://hammer.purdue.edu/articles/thesis/Organic_Contaminant_Release_from_Plastic_Drinking_Water_Pipes_Assessing_Susceptibility_to_Thermal_Degradation_and_hydrocarbon_contamination/25346044, CC BY 4.0, 219 pp.
- **Design:**
  - Materials: LDPE tubing (ID 0.410 cm), LDPE ice-maker line (0.438 cm), PEX/HDPE ice-maker line (0.381 cm), PVC and EPDM.
  - 24-h exposure to 0.3% oil water containing **benzene 6,210 µg/L**; more than 90% sorbed.
  - Then **three successive 72-h stagnations** (days 4, 7 and 9 per the appendix labels). n = 3. Benzene MDL 0.31 µg/L.
- **Limitation:** the benzene release values appear only in **Figure 5-3, a graph**. No numeric table was found, so the values would have to be digitized. Table 5-3 gives the % of sorbed mass removed.
- **Usable:** (ii) marginally, after digitizing; (i) weak, because these are thin flexible tubes, not pipe; (iii) no.

### B4. Older BTEX/gasoline permeation studies [S only]

- **Mao, Gaunt, Cheng & Ong 2010**, JAWWA 102(3):107–118, BTEX through HDPE under simulated field conditions. Paywalled.
- **Ong et al. 2008**, AwwaRF report: BTEX diffusion coefficients for 1" IPS HDPE, 0.146" wall [S, PPI Statement N]. Subscriber-only.
- These measure *external* soil/gasoline → water permeation, not internal contamination → release. Neither has a public data file.
- **KWR pipepermcalc** is a model, not a dataset.

### B5. Field time series (service-line benzene after flushing)

- **Paradise ID, Camp Fire.** Solomon et al. 2021, ACS ES&T Water 1(8) [V, eScholarship text]:
  - The authors "obtained a downloadable data file from PID of all sampling results" for Dec 2018–May 2020. Fields: date, location, compliance status, and service line connected to a vacant, standing or destroyed structure.
  - They used the maximum per location (almost always the first sample) and PQL/√2 for nondetects.
  - **No public copy found**; pidwater.com was not in the search index. The data has no stagnation-duration field.
  - (iii) Possible only if PID or the authors provide it.
- **LADWP / LA County 2025:** aggregates only [V]. No per-line time series.
- **Maui / Lahaina 2023:** first 27 samples, one benzene detect at 0.7 µg/L [S]. A resident-built spreadsheet exists [S, Civil Beat]. Low concentrations and no rebound series.
- **Marshall Fire:** East Boulder County WD found 5.1 ppb benzene only after about 3 weeks of stagnation [S]. No public data file found.
- **Proctor et al. 2020** (AWWA Water Science, Santa Rosa/Paradise): SI not found [S].
- **CA DDW EDT library / SDWIS:** https://www.waterboards.ca.gov/drinking_water/certlic/drinkingwater/EDTlibrary.html [V listing].
  - All lab-submitted results, updated twice monthly.
  - SDWIS2.zip (2015–2018) is 343 MB, SDWIS3.zip (2019–2022) 386 MB, SDWIS5.zip (2026–) 118 MB.
  - **Not downloaded (too large for this task).** Unknown whether post-fire service-line investigation samples were submitted through EDT, and stagnation times are almost certainly not recorded.
  - Worth a filtered stream later (PWS ID for PID, Santa Rosa Fountaingrove, LADWP) if a field-plausibility check is wanted.

**Bottom line for Part B:**
- Real, public, downloadable independent datasets exist **for lab release kinetics only**:
  - B2 (benzene, Purdue, PEX/HDPE, tabulated) is the best.
  - B1 (toluene, EPA, PEX, digital xlsx) is second.
- **No public field time series** of benzene rebound in service lines with known stagnation durations was found. Any field demo must remain labelled as simulated or illustrative.

---

## Six-line summary

1. CONOPS/WRF 5106, from all public renderings [V slides, opinion letter, TOC]: procedural. Fixed 72-h stagnation for clearance (24/48 h screening only), repeated sampling, qualitative damage-based prioritization, 51-VOC panel with MDL ≤ 0.5 ppb. Confidence moderate (~70%) because §10–11, App. D and the 5106 report are unread (WRF 403 behind a Cloudflare challenge).
2. No public evidence of model-based or statistical choice of stagnation time, sample count or resampling, or statistical nondetect handling. The EPA diffusion model appears only for decontamination duration (">286 d vs <64 d" flushing).
3. LADWP followed flush → 72-h service-line stagnation → upstream-to-downstream sampling [S]. Its public page reports only aggregates: 602 tap samples, 0 benzene-positive [V].
4. Best independent dataset: Huang 2018 / Huang et al. 2017 (CC BY 4.0 dissertation). Benzene release from PEX-A, PEX-B and HDPE after a known 3-day exposure, 3-day changeouts, days 3–30, MDL 0.24 µg/L. Usable for history-inference testing, and partly for D/K given an assumed wall thickness.
5. Second: EPA toluene–PEX xlsx (doi 10.23719/1502531, downloaded; experimental and model sheets) tests the model form under known rinse histories, but it is not benzene. The Isaacson 2024 connector data (benzene, 3×72 h) exists only as a graph.
6. No public field benzene rebound time series was found (PID file not posted; LA, Maui and Marshall data are aggregate or absent; CA EDT bulk files are 340–390 MB and were not checked). The field demo must stay labelled as simulated.

## Could not access

- waterrf.org: the 5106 project page, the CONOPS resource page and `PROJECTPAPER-5106-1.pdf` all returned 403 behind a Cloudflare challenge (not bypassed). The 5106 final report and executive summary were also not accessed.
- The Purdue URL `Wildfire-CONOPS-Plan-2024.pdf` redirects to the Center for Plumbing Safety homepage instead of serving the PDF.
- Not attempted (paywalls): the Haupert & Magnuson 2019 paper (pipe geometry, and which Fig 3 series are experimental), the Huang et al. 2017 JHM paper (wall thickness, coupon length), Mao 2010, Ong 2008 AwwaRF, and the Proctor 2020 SI.
- Elsevier Utilities Policy 2026 (doi 10.1016/j.jup.2026.102245) was not opened.
- cpr.org returned 403.
- The PID sampling data file (no public URL found).
- The CA EDT SDWIS bulk zips were not downloaded because of their size.
- The AEESP/AWWA 2025 deck is mostly images, so its text was only partially extractable.
