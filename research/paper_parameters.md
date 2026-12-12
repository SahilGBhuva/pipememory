# Haupert et al. (2023) — extracted parameters

Source read: PMC author manuscript PMC10569255 (NIHMS1926841), full HTML text, fetched 2026-12-12.
Published version: ACS ES&T Water 2023, 3(8), 2247–2254, doi:10.1021/acsestwater.3c00040.
Figures 2–4 images were also inspected (panel titles/legends).

**Supporting Information: NOT ACCESSIBLE.** Both PMC SI PDFs (NIHMS1926841-supplement-*.pdf)
are served behind a bot-check (proof-of-work) page, the ACS SI link returns a Cloudflare 403, and
Europe PMC reports the article is not open access. So everything in Table S1 (wall thickness,
inner radius, density per pipe) and SI sections S1–S3 (numerical scheme, node count, eq 4 derivation)
is NOT FOUND here. Do not treat geometry below as known unless marked as from the main text.

Notation used in the paper: C = concentration in polymer, C_w = aqueous concentration,
C_a = polymer concentration at inner wall surface, r_a = inner radius, r_b = outer radius,
K_p,w = polymer/water partition coefficient, D = diffusion coefficient in polymer,
C_0 = initial concentration of contaminating solution, t_c = contamination duration.

---

## 1. Governing equations and boundary conditions (Section 2, "Diffusion Model")

- **Eq 1 (radial Fickian diffusion in wall):** dC/dt = (1/r) d/dr ( r D dC/dr ).
  The PMC rendering prints dC/dt inside the bracket. This is a typesetting error. The intended
  term is dC/dr (the standard cylindrical Fick's law). D is a constant: no concentration
  dependence is modeled.
- **Outer boundary (r = r_b):** C = 0. The paper assumes benzene "volatilizes immediately" at the
  exterior surface because the pipes were kept in a well-ventilated area. The alternative
  dC/dr = 0 at r_b, for pipes encased in impermeable material, is mentioned but was not studied.
- **Eq 2 (inner boundary from interfacial mass balance, citing Haupert & Magnuson 2019):**
  dC_a/dt = 2 D (K_p,w / r_a) dC_a/dr, evaluated at r = r_a.
  The MathML has K_p,w in the numerator and r_a in the denominator. Derivation: water volume
  pi r_a^2 L, wetted area 2 pi r_a L, so dC_w/dt = (2D/r_a) dC/dr|_ra, then multiply by K.
- **Eq 3 (local equilibrium at the interface):** C_w = C_a / K_p,w, so **K_p,w = C_polymer / C_water**.
  K is dimensionless. It is computed from polymer density times water volume over polymer mass,
  so it is a volume-based ratio.
- **Water phase:** treated as well-mixed. Film diffusion and liquid-phase diffusion are neglected.
- **Loss terms:** in the model, the only loss is the C = 0 outer boundary (volatilization from the
  outer surface). No headspace term and no end-cap sorption or volatilization term.
  Experimentally, end-cap effects were minimized by using long segments, 25 in. (63.5 cm).
  The metal-pipe controls showed minimal adsorption and volatility loss (Section 4.1).
- **Simulation procedure (end of Section 2):**
  1. Initial state: the polymer grid is all zeros, except C_a = C_0 K_p,w.
  2. Integrate over the contamination contact time t_c.
  3. Each extraction: set C_a = 0, carry over the rest of the grid, and integrate over that
     stagnation time.
  - Note: C_a is held at C_0 K_p,w only as the initial value. During contamination, C_w evolves
    through eq 2, so the solution is depleted. This is not a constant-concentration reservoir.

## 2. Parameters (Table 1; Section 4.2; Section 5.2)

Table 1 values are mean ± SD with n = 3. D is in units of 10^-9 cm^2/s. K_p,w comes from separate
batch experiments; C_0 and D were fitted to the serial extraction data.

| # | material | source | size (in.) | K_p,w | t_c (weeks) | C_0 (mg/L) | D (×10^-9 cm²/s) |
|---|---|---|---|---|---|---|---|
| 1 | HDPE | A | ½ | 23 ± 1 | 8 | 268 ± 14 | 1.48 ± 0.33 |
| 2 | HDPE | A | ½ | 23 ± 1 | 4 | 317 ± 6 | 1.73 ± 0.03 |
| 3 | HDPE | A | ½ | 23 ± 1 | 2 | 268 ± 13 | 1.59 ± 0.41 |
| 4 | HDPE | A | ¾ | 26 ± 6 | 2 | 272 ± 8 | 2.35 ± 0.34 |
| 5 | HDPE | A | 1 | 24 ± 3 | 2 | 274 ± 31 | 3.70 ± 0.58 |
| 6 | HDPE | B | ½ | 23 ± 2 | 2 | 325 ± 8 | 2.57 ± 0.03 |
| 7 | HDPE | C | ½ | 23 ± 2 | 2 | 284 ± 9 | 3.77 ± 0.05 |
| 8 | HDPE | field | – | 23 ± 2 | 2 | 296 ± 5 | 3.26 ± 0.26 |
| 9 | PEX-b | – | ½ | 25 ± 2 | 2 | 233 ± 5 | 1.84 ± 0.23 |
| 10 | PEX-b | – | 1 | 24 ± 2 | 2 | 249 ± 12 | 0.84 ± 0.08 |

- **Materials:**
  - HDPE from three manufacturers: A = "SuperLon", B = "Polytech Excel", C = "Flying W Plastics".
  - HDPE field samples (Paradise Irrigation District, per the Acknowledgments).
  - PEX: only PEX-b ("Apollo"). PEX-a and PEX-c were not tested.
  - ½ in. copper and stainless steel pipes were run as controls (Section 3).
- **Wall standard:** purchased HDPE was SIDR-11.5 and SDR-13.5. The paper says these are thinner
  than typical service lines (often SDR-9). Which pipe used which standard: NOT FOUND, except that
  the Fig 3 caption names the ¾ in. HDPE as SIDR-11.5.
- **Ranges:**
  - K_p,w means range 23–26 (Section 4.2). Tukey HSD found no significant pairwise differences
    (all P > 0.7).
  - The 10-day batch K values were 9.3% higher on average than the 4-day values. The paper
    reports the overall average.
  - Pooled 95% prediction interval: **K_p,w = 24 ± 3** (Section 5.2).
  - D range in Table 1: 0.84–3.77 ×10^-9 cm²/s.
  - Pooled 95% prediction interval: **D = (2.31 ± 1.98) ×10^-9 cm²/s** (Section 5.2).
  - Tukey critical difference for D: 1.70 ×10^-9 cm²/s. Adjusted P values are in Table 2.
- **Literature comparisons (Section 4.2/4.3, not this study's data):**
  - Mao et al.: K 23.7; D 2.0–2.8 ×10^-9 cm²/s (HDPE pipe).
  - Sangam & Rowe: K 25.
  - Joo et al.: K ~28.2.
  - McWatters: D 2.0→0.6 ×10^-9 cm²/s when going from 23 to 7 °C (geomembranes).
- **Geometry:**
  - Pipe segment length: **25 in. (63.5 cm)** (Section 3.1).
  - Inner diameter / inner radius: NOT FOUND (in Table S1, which was not accessible).
  - Wall thickness: NOT FOUND (Table S1).
  - Outer diameter: NOT FOUND. Only nominal sizes ½, ¾ and 1 in. are given, plus SIDR-11.5 and
    SDR-13.5.
  - Polymer density: NOT FOUND (Table S1, measured by ASTM D792-20).
  - Water volume per pipe: NOT FOUND (would be pi r_a^2 × 63.5 cm).
- **Batch shavings:** thickness 0.23 ± 0.09 mm; about 1.5 g in 40 mL VOA vials.
- **Eq 4 (batch K):** K_p,w = (rho V_w / m_p)(C_w0/C_wf − 1). The derivation is in SI S3, which was
  not accessible.

## 3. Experimental protocol (Sections 3, 3.1, 3.2, 4.3)

- **Temperature:** room temperature, **19–22 °C** (Section 3).
- **Stock solution:**
  - Target about **350 mg/L** (0.4 mL benzene per L of 18.2 MΩ water). It was stirred for at least
    8 h with no headspace.
  - Stock measured 310 mg/L for the metal-control run (Section 4.1).
  - Fitted C_0 values were 233–325 mg/L (Table 1).
  - The batch companion vials averaged 280 ± 40 mg/L, minimum 230 mg/L (Section 4.3).
- **Contamination (soak) duration t_c:** 2, 4 or 8 weeks of stagnation in sealed pipes (Section 3.1).
  Most experiments used 2 weeks; see Table 1. The metal controls used 8 weeks.
- **Extraction protocol:**
  - At the end of t_c, the remaining benzene in the water was measured. The pipes were then
    emptied, rinsed, and refilled with 18.2 MΩ water.
  - "Benzene measurements and water changeouts were conducted daily except for weekends and
    holidays." (Section 3.1)
  - Each marker is C at the time of water changeout (Fig 2 caption). So each data point is the
    concentration after one stagnation interval, and the water is then replaced.
- **"extract day" / t axis:** the paper defines it as elapsed time since the end of the contamination
  phase (Fig 2–4 captions).
  - The first point is at t = 0 with C/C0 around 10–18%, which is nonzero. Whether the first
    extraction interval is 1 day (with an offset axis) or something else is NOT stated.
    **The length of the first stagnation interval is NOT FOUND.**
  - Jumps at days 6, 13, 20 and 27 come after 3-day gaps (days 4–5, 11–12, 18–19 and 25–26 are
    missing). These are weekends, with longer stagnation and therefore higher C. The paper notes
    the model predicts "increased concentrations for the longer stagnation times during holidays
    and weekends" (Section 4.3).
  - Fig2b and Fig2c have no day 6. The next point is day 7, a 4-day stagnation, which is
    consistent with a holiday (inference).
  - The Fig3 and Fig4 simulated schedules use days 0,1,2,3,6,7,9,10,13,...,27. Day 8 is missing,
    so the schedule includes a 2-day interval from 7 to 9.
- **Replicates:** triplicate pipe segments per experiment, n = 3 (Section 3.1; Table 1 footnote).
  That gives 10 plastic-pipe experiments × 3 = 30 pipe segments, plus the metal controls.
- **Sealing:**
  - PEX: threaded stainless steel caps.
  - Copper: brass compression fittings.
  - Stainless steel: stainless steel compression fittings.
  - All other pipes: glass stoppers and hose clamps.
- **Analysis:** HP 6890 GC-FID with Teledyne Tekmar AQUATek LVA purge-and-trap
  (EPA Methods 5030C and 8015D).
  - **Detection limit / quantitation limit: NOT FOUND** in the main text.
  - The weighting w_i = (1/y_i)^2 assumes error is proportional to concentration within the
    calibration range.
  - Metal-pipe extracts were all < 0.24 mg/L, about 0.06% of the starting concentration
    (Section 4.1).
- **Fitting:**
  - C_0 and D were fitted by minimizing WRSS = sum w_i (y_i − g_i)^2 with w_i = (1/y_i)^2 (eq 5),
    using Nelder–Mead (scipy.optimize).
  - K_p,w was fixed from the batch experiments, because estimating D and K together was not
    expected to be possible.
  - Fig 1 regression: slope 1.030 (SD 0.006), intercept −0.35 mg/L (SD 0.08), r² 0.980.
- **Fig1 organization (576 rows):** the paper does NOT describe the row ordering. The following is
  inferred from the dataset (575 data rows + 1 header):
  - Splitting at large upward jumps in the model column gives **30 series** (10 experiments × 3
    replicates).
  - Series lengths are 16–20 points: 19,18,17,19,20,20,19,20,20,20,19,19,19,19,19,20,20,20,20,19,20,20,20,20,18,18,16,19,19,19.
  - Consecutive series form triplets with similar first values in mg/L: (51.7,51.6,48.1),
    (50.9,49.6,47.9), (59.4,58.6,60.2), (45.1,45.7,44.9), (25.3,26.6,27.7), (43.4,40.7,38.7),
    (38.6,37.5,39.7), (52.7,52.5,53.5), (80.5,73.9,78.0), (36.5,32.4,32.5).
  - The mapping of triplets to Table 1 rows is NOT given and does not obviously follow Table 1
    order. For example, the triplet starting near 26 mg/L matches 8-week ½ in. HDPE A, since
    Fig2b day 0 is 10.3% of 268 mg/L, which is about 27.6.
  - Some series may be missing points (NOT FOUND why).

## 4. What the figures and dataset sheets are

- **Fig1:** modeled vs observed extraction concentrations (mg/L) for all contamination and
  serial-extraction experiments.
- **Fig2 (fitted model vs experiment; y = 100·C/C0, normalized by fitted C0):**
  The sheet-to-panel mapping below was matched on day-0 values and the presence or absence of day 6.
  The sheets run down the columns of the 2×2 figure.

  | sheet | panel | day-0 value | Table 1 row |
  |---|---|---|---|
  | Fig2a | top-left: "3/4" HDPE, A, t_c: 2 wk" | 18.2 | 4 |
  | Fig2b | bottom-left: "1/2" HDPE, A, t_c: 8 wk" | 10.3 | 1 |
  | Fig2c | top-right: "1/2" PEX, t_c: 2 wk" | 13.6 | 9 |
  | Fig2d | bottom-right: "HDPE, Field, t_c: 2 wk" | 17.6 | 8 |

- **Fig3:** sensitivity runs for ¾ in. SIDR-11.5 HDPE with t_c = 2 weeks, model only.
  - **Fig3a:** K_p,w = **21 (Low K)** vs **27 (High K)**. This is the pooled 95% PI 24 ± 3, with D
    at the pooled average (2.31 ×10^-9 cm²/s).
  - **Fig3b:** D = **0.33 ×10^-9 (Low D)** vs **4.29 ×10^-9 cm²/s (High D)**. This is
    2.31 ± 1.98. The K used is not explicitly stated, presumably the pooled average of 24
    (inference).
  - Effect: K changes extraction concentrations by less than 10%; D changes them by less than a
    factor of 2.
- **Fig4:** model for ¾ in. vs ½ in. pipe dimensions (source A), with D = 2.4 ×10^-9 cm²/s,
  K_p,w = 26 and t_c = 2 weeks. The diameter has little effect on long-term desorption.

## 5. Limitations and future work (paraphrased; Sections 2, 4.1, 5.3, 6)

- The model treats radial transport only. It applies strictly to fully stagnant pipes, or to flow
  so fast that diffusion does not change the water concentration. Continuous or leaking flow needs
  further development.
- It cannot by itself predict concentrations at fixtures. That would need a full premise-plumbing
  model with dispersion, fittings, gaskets, water heaters, sediment, biofilm and material
  degradation.
- Results depend strongly on the contamination and water-use pattern, so the model should be run
  case by case.
- Temperature dependence of D is unknown. Colder buried pipes would have slower diffusion, and hot
  PEX lines are flagged for further study.
- D may depend on activity or concentration above the tested concentrations, especially near or
  above solubility. This is likely minor at or below about 350 mg/L.
- The model ignores the liquid film and diffusion in the water.
- Glassy PVC and cPVC are non-Fickian and are out of scope.
- The pristine metal pipes showed negligible persistence. Corroded or biofilm-covered pipe is
  suggested for future study.
- The initial concentrations behind field-measured post-wildfire benzene levels are unknown
  (Section 3).
- Conclusion (Section 6): extending the model to systems with heavy sedimentation, scale or
  biofilm, to systems with serious leaks, or to systems "having uncertain contamination history"
  are promising research directions. Simulating various use patterns and schedules for remediation
  is also suggested.

## 6. Numerical method (Section 2)

- Spatial discretization: orthogonal collocation on finite elements (Carey & Finlayson 1975). This
  turns eqs 1–2 into an ODE system.
- Time integration: LSODA via `scipy.integrate.odeint`.
- About 2 orders of magnitude faster than the scheme in Haupert & Magnuson (2019).
- Full details are in SI sections S1–S2, which were NOT ACCESSIBLE. **Number of elements,
  collocation points or nodes: NOT FOUND.**
- The Python script is "available upon request". It is not COMSOL.

## 7. Licenses

- **Paper (PMC10569255):**
  - It is an "EPA Author Manuscript" in PMC, under the publisher's ACS copyright.
  - **No Creative Commons license is stated.** The PMC page shows only the generic "PMC Copyright
    Notice".
  - PMC XML says the publisher does not allow downloading the full text in XML form.
  - Europe PMC says it is not open access.
  - Treat it as free to read, not CC-BY. Cite it and do not redistribute its text or figures.
- **EPA dataset (doi:10.23719/1528322, "Sorption modeling data for benzene in polyethylene
  pipe", file bz_pipe_data.xlsx):**
  - License URL: https://pasteur.epa.gov/license/sciencehub-license.html.
  - That page says EPA data is public domain by default under 17 U.S.C. § 105 (US Public Domain
    label), with a no-warranty disclaimer.
  - Contact: Levi Haupert. Dataset last updated 2022-12-06.
  - The dataset README sheet defines only C (aqueous benzene concentration) and C0 (initial
    concentration).
