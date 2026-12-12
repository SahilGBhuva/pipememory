# Post-wildfire benzene in drinking-water distribution systems: field context and sampling protocols

Compiled 2026-12-12 for the pipememory sampling-schedule tool. Every number below is tagged to a source (keys in the Sources section). Where a value could only be found second-hand, or could not be found, this file says so. Quotes are short (<15 words).

Verification levels:
- **[P]**: read in the primary document (full text)
- **[A]**: primary abstract or landing page only
- **[S]**: secondary source (news report, slides, or another paper citing it)

---

## 1. Regulatory and health thresholds, methods, detection limits

| Threshold | Value | Source / verification |
|---|---|---|
| Federal benzene MCL | **5 µg/L** (0.005 mg/L); MCLG = zero | ATSDR 2024 draft tox profile, regulations table, citing EPA 2009b [P of ATSDR]; ASCE 2021 [P]; APM 2025 [P] |
| California benzene MCL | **1 µg/L** | ASCE 2021 ("a low maximum contaminant level of 1 ppb") [P]; Solomon 2021 uses the 1 µg/L MCL [P] |
| EPA 1-day health advisory (10-kg child) | **200 µg/L** (0.2 mg/L) | ATSDR 2024 table citing EPA 2018a [S]. The EPA 2018 DWSHA table itself returned HTTP 403 and could not be read. |
| EPA 10-day health advisory (10-kg child) | **200 µg/L** (0.2 mg/L) | same as above [S] |
| EPA DWEL | 100 µg/L (0.1 mg/L) | same as above [S] |
| EPA lifetime HA | listed as 0.003 mg/L (**3 µg/L**) | ATSDR 2024 table citing EPA 2018a [S]. Needs checking against the EPA table. It is consistent with Oregon reporting more benzene "lifetime HAL" exceedances (45) than MCL exceedances (31). |
| EPA 10⁻⁴ cancer-risk concentration | ATSDR's extracted table reads "1–10 mg/L" | [S]. Possible extraction or formatting issue. Do not use without checking. |
| California short-term (child) benzene level | **26 µg/L** (26 ppb) | **Secondary only.** Reported as derived by CA OEHHA in 2019, after the Camp Fire (E&E News, Chico News & Review, Whelton essays, via search results) [S]. No primary OEHHA document was found. Cite as "reported CA OEHHA short-term value". |
| RCRA toxicity-characteristic (hazardous waste) level for benzene | **500 µg/L** | ASCE 2021 [P]; Purdue slides [S] |
| Santa Rosa service-line replacement trigger | **>0.5 µg/L** benzene (or location in the advisory area) | ASCE 2021 [P] |

**Lab methods**
- EPA 2021 fact sheet: utilities "should consider broader methods, such as EPA methods 502.2 or 524.2" [P, p.2]. It also notes that chemicals outside these methods may be present.
- Oregon OHA (Oct 2020) guidance: "VOC testing using Method 524.2 is highly recommended" [P].
- Oregon 2022 report: labs actually used EPA 524.2, EPA 8260 and DEQ-modified 524.2, analysing between 4 and 60 analytes [P].
- Purdue building guidance (rev. Jan 2025): "consider U.S. EPA Method 524.2". It suggests SVOCs by EPA 8270E as optional [P].
- Solomon 2021 (Camp Fire / PID data): EPA Method 524.2 [P].
- Draper 2022 used purge-and-trap EI GC-MS calibrated for 60 regulated VOCs. It gives a 14-day holding time ("within 14 days of collection") [P].
- **EPA 524.3**: not mentioned in any source read.
- **Reporting/detection limit**: no source states a method reporting limit for benzene.
  - 0.5 µg/L appears only as Santa Rosa's replacement trigger (ASCE) and as the target concentration in EPA's pre-fire flushing model (ASCE).
  - Solomon 2021 reports tap detections as low as 0.16 µg/L, so labs were detecting below 0.5 µg/L.
  - Treat "MRL ≈ 0.5 µg/L" as an **assumption**, not a sourced fact.

---

## 2. Stagnation and sampling protocols

### EPA 2021 fact sheet (EPA 817-F-21-011, Oct 2021) [P, p.3–4]
- A stagnation period "should be incorporated into the sampling protocol".
- "Stagnation periods of 8, 24, 48, and 72 hours have been suggested during past wildfires." Longer stagnation lets more contaminant enter the water, which makes detection more likely.
- Collect multiple samples, e.g. "first draw and then a second draw after a brief flush". This distinguishes localized from systemic contamination.
- Stagnation sampling departs from standard VOC methods. Samples should be marked investigative, and the lab should be told about the protocol.
- **Flushing.** The fact sheet recommends:
  - unidirectional flushing ASAP, from source to downstream;
  - "multiple flush cycles may be necessary" if permeation has occurred;
  - flushing "should be coupled with sampling after a period of stagnation to assess effectiveness".
- **Clearance and monitoring.** Water mains must be pressurized and cleared before service connections are confirmed. "While no standard exists for a monitoring program" (long-term monitoring).
- Sample plans should anticipate many samples "over an extended period (e.g., months)".
- One utility found ">50% of service connections at burned lots" contaminated (p.3).

### Oregon OHA Drinking Water Services, "Post-wildfire VOC sampling guidance" (Oct 2020) [P]
- "Experimental data shows that 72 hours is the optimal stagnation time". 24 or 48 h "may be used as an initial indicator".
- "Perform at least one round of unidirectional flushing prior to collecting samples", then "Stagnate water for an appropriate amount of time."
- "Multiple cycles or continual unidirectional flushing is strongly encouraged."
- Service-line samples: discard at least 1 cup, then sample (can be taken directly from the meter).
- Distribution screening samples: flush a few minutes until the water temperature is steady.
- Lines serving destroyed structures should be "sampled for VOCs (until determined to be free of contaminants) or replaced". A Do Not Drink / Do Not Boil notice stays in place "until repeated sampling" shows the system is clean.
- The Oregon 2022 report confirms that DEQ modified the 524.2 collection instructions to include an "OHA-DWS recommended minimum 72-hour stagnation period" [P].

### Field practice, Tubbs and Camp fires
- Santa Rosa and PID: "a standard stagnation time of 72 hours was adopted" [ASCE, P].
- The method is described as: clean water flushed into the system, then "allowed to stagnate within the pipes for 72 hours" [ASCE, P].
- A neighbouring Camp-fire district used no stagnation or 8 h [ASCE, P].
- Purdue building guidance: "72 hours was the Tubbs Fire and Camp Fire stagnation period". It also says the water "MUST stagnate" before sampling [P].
- Draper 2022 (Camp Fire HDPE service line):
  - Before the sample, there were "two flush/stagnate/test cycles", with total contact time estimated at "2 – 4 weeks total" [P].
  - Removing VOCs "required numerous rounds of continuous flushing" [P].
  - The surveillance sample followed stagnation "for several days" [P].
- Solomon 2021 (in-home tap study): stagnation minimum 12 h. Actual stagnation was 3–72+ h, with 38 of 136 homes at ≥72 h [P].
- Marshall Fire 2021 (Purdue slides, via search) [S]:
  - East Boulder County WD: sampled without stagnation and found nothing. Three weeks later, with stagnation, they found 5.1 ppb benzene.
  - Lafayette stagnated about 1 month before sampling.
- LA fires 2025: LADWP stagnated 72 h before sampling, across 482 samples [APM 2025, P].

### Recommended "conventional stagnation schedule" baseline
This baseline is a synthesis. No single source prescribes a fixed number of rounds, and EPA says no standard exists.

1. Unidirectional flush of the main and service line, at least one round [Oregon 2020; EPA 2021].
2. **72 h stagnation** [Oregon 2020 "optimal"; ASCE 2021 Santa Rosa/PID practice; Purdue 2025].
3. Collect a first-draw sample at the meter or service line (discard about 1 cup) and analyse it by EPA 524.2 [Oregon 2020; EPA 2021].
4. If the result is above the threshold (5 µg/L federal; 1 µg/L in CA), repeat steps 1–3. Continue cycling until a stagnated sample is below the threshold. "Repeated sampling" is needed before a line is cleared [Oregon 2020]. Lines that will not clear are candidates for replacement [EPA 2021; Oregon 2020].
5. Cycle timing:
   - Each cycle takes about 3 days of stagnation plus flushing.
   - Lab results take 3–14 days [Purdue 2025].
   - The next cycle usually waits for the result, so a cycle is about 1–2.5 weeks end-to-end.
   - Draper 2022 recorded 2 cycles over 2–4 weeks.

Modelling assumptions (not sourced):
- a fixed weekly cadence, i.e. one flush, 72 h stagnation and sample per week;
- a clearance rule of 1 or 2 consecutive sub-MCL stagnated samples.

The "2 consecutive" variant is a common regulatory pattern but was **not found** in the sources read. Label it as an assumption.

---

## 3. Observed field benzene concentrations

| Fire (year) | Benzene max / key values | Persistence and notes | Source |
|---|---|---|---|
| Tubbs, Santa Rosa CA (2017) | **40,000 µg/L** (Proctor 2020 abstract). Peak found "in a copper service line five months after the fire". | Do-not-drink/do-not-boil advisory lasted **11 months**. 5,244 samples in the first 8 months (3,103 service-line locations). 2,875 meters replaced. | Proctor 2020 [A]; ASCE 2021 [P] |
| Camp, Paradise CA (2018) | **>2,217 µg/L** (Proctor 2020 abstract). Draper 2022: 2,200 µg/L in an HDPE service line about 11 weeks after the fire, and 923 µg/L about 9 weeks after the fire. | PID data, Dec 2018–May 2020, N = 5,056 (Solomon 2021): service lines to destroyed structures had 29% detection, 21% >1 µg/L, median 2.4, max 923 µg/L. Service lines to standing structures: 2% detection, max 93. Mains: max 27. Hydrants: max 29.7. Benzene concentrations and detection frequency "declined over the months". | Proctor 2020 [A]; Draper 2022 [P]; Solomon 2021 [P] |
| Camp, neighbouring district | 530 µg/L, despite no do-not-use order | Used little or no stagnation | ASCE 2021 [P] |
| CZU Lightning Complex (2020), Santa Cruz Co. CA | About 2–9 µg/L, with spots around 40 µg/L where water stagnated (Riverside Grove/SLVWD area). One sample reported as >40× the CA MCL. | Big Basin Water Co.: 580 households under do-not-drink. About 7 mi of HDPE line destroyed. | News coverage via search (E&E News, STAT, Science News, Purdue news) [S]. No primary utility data read. |
| Oregon 2020 Labor Day fires (25 systems sampled) | Max **271 µg/L** (0.271 mg/L) | 1,767 valid samples; benzene detected 103 times out of 1,763; 31 MCL exceedances; two 1-day HAL and two 10-day HAL exceedances; 45 lifetime-HAL exceedances. All exceedances were at burned service lines; mains were not above MCL/HAL. | Oregon OHA 2022 report [P] |
| Marshall, Boulder Co. CO (2021) | Louisville about 221 µg/L. East Boulder County WD 5.1 µg/L, found only after stagnation. | Some VOCs persisted "for weeks" despite several flushes (search summary of KUNC/Purdue) | Purdue slides / KUNC [S] |
| LA (Eaton/Palisades) 2025 | Benzene reported in parts of the systems. LADWP: VOCs in about 11% of 482 samples, "far below" standards. | No max read | APM 2025 [P]; search results [S] |

**Rebound after flushing**
- EPA 2021 [P]: VOCs re-enter slowly, and the "potential for recontamination of the water will persist until all the VOC contamination has leached out".
- EPA 2021 [P]: flushing "may not always reduce the VOCs to the desired levels even after repeated applications".
- ASCE 2021 [P]: absorbed contamination "can slowly leach back into the water".
- Draper 2022 [P]: two flush/stagnate/test cycles still left a 2,200 µg/L line, and contamination persisted "many weeks or months after the fire".
- Marshall [S]: contamination evaded several flushes.

---

## 4. Plastic pipe and service-line issues

- **Materials named**
  - EPA 2021 [P]: PVC, HDPE, "or other plastic materials that degrade when exposed to heat". Also polyethylene and rubber as sinks that release VOCs later.
  - Isaacson et al. 2021 [S, via abstract/search]: 11 pipes (PEX, HDPE, PP, PVC, CPVC) heated to 200–400 °C. **10 of 11 leached benzene.** Leaching rose with temperature for polyethylene materials.
- **HDPE versus PVC.** HDPE "is more susceptible to becoming a sink" than PVC [ASCE 2021, P]. The Camp Fire 2,200 µg/L line was HDPE, and the main was PVC C900 [Draper 2022, P].
- **Metal is not immune.** Elevated VOCs were found in water from metal piping [EPA 2021, P]. The Tubbs peak of 40,000 µg/L was in a copper service line [ASCE 2021, P].
- **Desorption and rebound timing**
  - EPA's pre-fire models: up to **195 days of constant flushing** to bring 20 ppb benzene below 0.5 ppb in a single HDPE pipe [ASCE 2021, P].
  - Draper 2022 PVC lab test: VOCs "increased 3-fold between 24 and 72 hr". Lab stagnation intervals were 24/72/168 h (PVC), 6/100 h (PEX) and 4/72 h (HDPE) [P].
  - Release can continue for "months to years" depending on scale and water use [The Conversation article by Isaacson/Whelton et al., S].
  - The EPA 2021 fact sheet says only that release "is slow" and accumulates under stagnation [P].

---

## 5. Lab cost and turnaround

- **Turnaround.** "Laboratories typically provide results within 3 to 14 days, although faster turnaround times increase cost" [Purdue building guidance, rev. Jan 12 2025, P]. EPA 2021 advises asking labs about emergency rapid turnaround but gives no figure [P].
- **Holding time.** Analyse within 14 days of collection [Draper 2022, P].
- **Cost per VOC sample.** No wildfire source states one. Of the sources read, EPA, Oregon, Solomon, Draper, ASCE, APM and Purdue all give no figure.
  - Only proxy found: a Texas (TCEQ) lab fee schedule shows VOC (EPA 524.2) at **$56.77**, per search-result snippet [S]. The fee PDF returned 404 and could not be verified. It is a public-lab fee, not a commercial or homeowner price.
  - Oregon's DEQ lab ran 524.2 at **no cost** for systems serving ≤3,300 people [Oregon 2020/2022, P].
  - FEMA Public Assistance may cover "increased analytical testing" [EPA 2021, P].
- **Model input.** Treat cost as a user parameter. Default about $50–300 per sample is an **unsourced assumption** apart from the $56.77 proxy.

---

## 6. Scale

- "At least 8 wildfires have contaminated public drinking water systems across the United States" [APM Reports, Aug 2025, P]. This is a lower bound, attributed to Whelton.
- 2020 Oregon: 37 systems damaged or depressurized; 25 sampled; **20 of 25 had VOC detections**; 6 had MCL exceedances [Oregon 2022, P]. About 93 of 3,320 Oregon systems were affected by wildfire in 2020 [P].
- A search result attributes to a 2021 Whelton article the claim that at least 7 systems were found contaminated in 2020 [S]; the article itself was not read (HTTP 403). ASCE: "more water systems" were contaminated in 2020, with no count. Before 2020 there were "only two well-documented cases" (Tubbs, Camp) [ASCE 2021, P].
- Purdue's chemical list (Aug 2023) draws on wildfire-impacted systems in California, Oregon, Colorado, New Mexico and Canada since 2017 [P].
- Camp Fire alone: about 9,800 of 11,000 PID service connections destroyed [Solomon 2021, P]; 18,804 structures destroyed and 172 mi of damaged distribution system in Paradise [ASCE 2021, P]. Tubbs Fire: about 5,600 structures [ASCE, P].
- **No authoritative national count was found.**

---

## Sources
- **EPA 2021**: US EPA, "Addressing Contamination of Drinking Water Distribution Systems from VOCs After Wildfires", EPA 817-F-21-011, Oct 2021. https://www.epa.gov/system/files/documents/2021-09/addressing-contamination-of-drinking-water-distribution-systems-from-volatile-organic-compounds-after-wildfires_508.pdf (full text read)
- **Draper 2022**: Draper WM et al., "Organic Chemical Contaminants in Water System Infrastructure Following Wildfire", ACS ES&T Water 2022;2(2):357–366. https://pmc.ncbi.nlm.nih.gov/articles/PMC9135032/
- **ASCE 2021**: Proctor C, Whelton AJ, Shah AD, Lee J, "Response team investigates wildfire damage to buried drinking water infrastructure", Civil Engineering, Jan/Feb 2021. https://www.asce.org/publications-and-news/civil-engineering-source/civil-engineering-magazine/issues/magazine-issue/article/2021/01/response-team-investigates-wildfire-damage-to-buried-drinking-water-infrastructure/
- **Proctor 2020**: Proctor CR, Lee J, Yu D, Shah AD, Whelton AJ, "Wildfire caused widespread drinking water distribution network contamination", AWWA Water Science 2020;2(4):e1183. doi:10.1002/aws2.1183. Abstract via https://hero.epa.gov/reference/7294674 (Wiley full text returned 403).
- **Solomon 2021**: Solomon GM et al., "Fire and Water: Assessing Drinking Water Contamination After a Major Wildfire", ACS ES&T Water 2021;1(8):1878–1886. https://pmc.ncbi.nlm.nih.gov/articles/PMC8370107/
- **Oregon 2020**: Oregon OHA Drinking Water Services, "Post-wildfire VOC sampling guidance for public water systems", Oct 2020. https://www.oregon.gov/oha/PH/HEALTHYENVIRONMENTS/DRINKINGWATER/PREPAREDNESS/Documents/post-wildfire-VOC-sampling-guidance.pdf
- **Oregon 2022**: OHA, "Oregon Wildfires: Impacts on Drinking Water Systems and Water Quality" (VOC technical report 2022). https://www.oregon.gov/oha/PH/HEALTHYENVIRONMENTS/DRINKINGWATER/PREPAREDNESS/Documents/VOC-Tech-Rpt-2022.pdf
- **Purdue 2025**: Whelton / Center for Plumbing Safety, "After a Wildfire: Water Safety in Buildings", rev. Jan 12 2025. https://engineering.purdue.edu/PlumbingSafety/resources/After-a-Wildfire-Water-Safety-in-Buildings-2025-01-12.pdf
- **Purdue chem list**: "What chemicals need to be looked for...", updated Aug 13 2023. https://engineering.purdue.edu/PlumbingSafety/resources/Chemicals-Found-in-Wildfire-Impacted-Drinking-Water-Systems-Updated-Aug2023.pdf
- **ATSDR 2024**: Toxicological Profile for Benzene (Draft, Oct 2024), Ch. 7 Regulations. https://www.atsdr.cdc.gov/toxprofiles/tp3-c7.pdf
- **APM 2025**: APM Reports, Aug 26 2025. https://www.apmreports.org/story/2025/08/26/wildfires-drinking-water-utilities-lean-on-andrew-whelton
- **Isaacson 2021**: Isaacson KP et al., Environ. Sci.: Water Res. Technol. 2021, 7, 274–284. https://pubs.rsc.org/en/content/articlehtml/2021/ew/d0ew00836b (abstract-level only, via search)
- Secondary (search snippets only, not read in full): E&E News "Torched towns beset by poisoned water"; STAT News 2020-10-12; Chico News & Review via Purdue news; KUNC 2023-02-06; Purdue Marshall Fire slides; TCEQ lab-fee schedule.
