# PIPEMEMORY: competitor and prior-work matrix

Research date: 2026-12-12. Scope: is there existing work or software that combines (1) benzene diffusion/partitioning into PE pipe walls, (2) inference of an unknown exposure history, (3) censored nondetects, (4) rebound prediction with uncertainty, and (5) adaptive, budget-constrained Bayesian sampling design, with a post-wildfire focus.

How sources are marked (details in section D):
- **[V]**: I opened the page or document and read the relevant content.
- **[S]**: I saw it only in search-result snippets, without opening the full text.
- **[C]**: It is cited inside a document I verified.

A "No" in the matrix means I found no evidence of that capability in the material I read. It is not proof the capability is absent.

## A. Capability matrix

Column key:
- **Wall**: wall diffusion physics
- **History**: inference of an unknown exposure history
- **Censor**: handling of censored nondetects
- **UQ**: uncertainty quantification
- **Adaptive**: adaptive selection of sampling times
- **Budget**: a lab budget constraint
- **Open SW**: open, usable software
- **Wildfire**: post-wildfire focus

| Tool / paper | Wall | History | Censor | UQ | Adaptive | Budget | Open SW | Wildfire | Notes |
|---|---|---|---|---|---|---|---|---|---|
| Haupert et al. 2023, ES&T Water [V] | **Yes** | Partial | No | Partial | No | No | No | Yes | Radial Fick + interfacial equilibrium. Fits C0, Kp,w and D to lab data. Script "available upon request". Names uncertain-history modelling as future work. |
| EPA benzene sorption dataset (DOI 10.23719/1528322) [V] | n/a (data) | No | No | No | No | No | Data only | Yes | Single file, bz_pipe_data.xlsx, with uptake/release time series. No code. Main calibration source for PIPEMEMORY. |
| Haupert & Magnuson 2021 EPA presentation, "Modeling Benzene Desorption..." [V, record page] | Yes | No ("given a specific contamination timeline") | No | No | No | No | No | Yes | Aims to inform flushing duration and cost, and the likelihood that a building exceeds a threshold. |
| Haupert/Magnuson 2019, J. Environ. Eng. 145(7): toluene in PEX flushing [S] | Yes | No | No | ? | No | No | No (data on data.gov) | No | Numerical diffusion model predicting flushing decontamination times, which may take days. |
| EPA OW 2021 wildfire VOC factsheet (EPA 817-F-21-011) [V] | Qualitative | No | No | No | No (fixed menu of 8/24/48/72 h) | Implicit | n/a | Yes | Recommends stagnation sampling and repeat flushing. Notes permeation and slow re-release. No quantitative method for choosing stagnation time. |
| Proctor, ..., Whelton 2020, AWWA Water Sci. [S/C] | Qualitative | No | ? | No | No | No | No | Yes | Field evidence from Tubbs and Camp fires. Proposes depressurization and plastic pyrolysis as mechanisms. |
| Isaacson, ..., Whelton 2021, ES:WR&T [C/S] | No (leaching experiments) | No | ? | No | No | No | No | Yes | Thermal degradation of plastics as a VOC source. |
| Purdue (Whelton) slide decks and thesis [S] | Partial | No | ? | ? | No | No | No | Yes | A slide reports modeled continuous flushing of >286 vs <64 days for 1-in HDPE service lines. Thesis found most sorbed mass stayed in the pipe after decontamination. |
| Solomon et al. 2021, "Fire and Water" (Paradise) [V] | No | No | Partial (PQL/sqrt2 substitution) | No (p-values only) | No | No | No | Yes | Analyzed more than 5,000 utility samples. Stagnation treated only as a categorical factor. No permeation model. |
| KWR pipepermcalc (PyPI, GitHub KWR-Water) [V docs] | Yes (soil to PE permeation, quasi-steady) | No (its "reverse" mode solves for an allowed groundwater concentration) | No | No | No | No | **Yes** | No | Fixed 8 h stagnation factor. Inside-out wildfire uptake and release is not its use case. |
| EPA WNTR [V] | No | No | No | Partial (scenario ensembles) | No | No | Yes (BSD) | No | Network hydraulics and water quality (EPANET). No polymer-wall reservoir. |
| EPA EPANET-MSX [S] | Partial (bulk/wall species reactions, not intra-wall diffusion) | No | No | No | No | No | Yes | No | Could host a reservoir term but does not ship one. |
| Sandia Chama / EPA TEVA-SPOT [V Chama / S TEVA] | No | No | No | Scenario-based | No (static placement) | Yes (sensor count/cost) | Yes | No | Static MILP/stochastic sensor placement over network nodes, not over sampling times. |
| EPA CANARY [S] | No | No | No | Partial | No | No | Yes | No | Real-time anomaly detection on online sensors. |
| EPA WCIT [S] | No | No | No | No | No | No | No (restricted; slated for archive after 2026-01-30) | No | Contaminant property database. |
| EPA PPMtools [V page] | No | No | No | No | No | No | Yes | No | Premise plumbing hydraulics and demand built on WNTR. |
| Wang & Harrison 2013, SERRA: adaptive sampling for contaminant source ID [S] | No | **Yes** (network source) | No | Yes (MCMC) | **Yes** (VOI, preposterior) | Partial | No | No | Closest methodological analogue: Bayesian adaptive mobile sampling for network source characterization. |
| Alnajim & Abokifa 2024, Water 16:168 [V] | No | Yes (source location and injection) | **No** (stated) | Partial | No (fixed sensors) | No | ? | No | Bayesian optimization over EPANET/WNTR scenarios. |
| Jerez et al. 2021; Ortega et al. (arXiv 1809.10626) [S] | No | Yes | No | Yes | No | No | ? | No | Bayesian model-class selection and belief propagation for source ID. |
| Vohra, Huan et al. 2016 (arXiv 1610.02558) [V] | Yes (diffusivity, other domain) | Parameter calibration | No | Yes | No (batch EIG design) | No | No | No | EIG-optimal design for calibrating Arrhenius diffusivity in nanolaminates. |
| Pyro `contrib.oed` / Deep Adaptive Design (Foster et al. 2021) [S] | No | Generic | Generic (user model) | Yes | **Yes** (generic) | User-defined | Yes | No | General BOED machinery with no water or pipe physics. |
| graph-based CSI repo yujue-zhou/Graph_CSI_WDS [V exists] | No | Yes (classifier) | No | No | No | No | Yes | No | GCN source identification across water distribution systems. |

GitHub searches on 2026-12-12 returned 0 repositories for "benzene pipe diffusion", "pipe permeation" and "polyethylene benzene". The searches for "wildfire drinking water" and "wildfire water contamination" returned one unrelated repository each: a governance architecture and a fire-spread visualizer. Later queries hit the API rate limit, so GitHub coverage is partial.

## B. Per-competitor notes

**Haupert et al. 2023 (EPA ORD).** This is the physics foundation PIPEMEMORY reuses.
- It sets up a 1-D radial Fickian wall model with a well-mixed stagnant water volume, local equilibrium at the inner wall (Kp,w about 23-26 for HDPE/PEX-b), and a zero-concentration outer boundary.
- It fits D (about 0.8-3.8e-9 cm²/s) and C0 to lab extractions, and runs a sensitivity analysis: Kp,w changes predictions by about 10%, and D keeps them within a factor of 2.
- It notes that pipes keep releasing benzene after flushing, so a sample taken right after a flush can miss contamination.
- **Missing:** inference over unknown field histories (the authors list this as future work), any likelihood for nondetects, posterior predictive rebound bands, sampling-time design, and public code (the Python script is "upon request").

**EPA ORD sorption dataset and 2021 desorption presentation.** These provide data and a framing in which desorption kinetics inform pre-sampling stagnation choice and threshold-exceedance likelihood.
- **Missing:** an executable tool. The modelling assumes a known contamination timeline.

**Haupert/Magnuson 2019 (toluene/PEX flushing).** Forward diffusion predictions of flushing time [S].
- **Missing:** benzene and wildfire specifics, inverse inference, and sampling design.

**EPA wildfire VOC factsheet (2021).** This is the operational baseline that PIPEMEMORY would augment.
- It says a stagnation period "should be established that best assures the presence or absence of contamination while also taking feasibility into consideration". It lists 8/24/48/72 h, recommends first-draw plus post-flush samples, and recommends repeated flush-then-stagnation sampling.
- **Missing:** any quantitative method for choosing stagnation times or which pipes to sample, any treatment of nondetects, and any model of rebound.

**Purdue/Whelton group (Proctor 2020, Isaacson 2021, Marshall Fire 2023, slide decks, thesis).** This group supplies field and lab evidence that plastics are VOC sources and sinks, plus decontamination experiments. One slide reports modeled flushing times of hundreds of days for HDPE service lines [S].
- **Missing (from what I could see):** released inverse or UQ software, and an optimal sampling design. I could not open the full texts (RSC and Wiley returned 403), so treat these "No" entries as lower confidence.

**Solomon et al. 2021 (Paradise).** An empirical survey analysis.
- It handles nondetects by PQL/√2 substitution only, and treats stagnation as a categorical factor.
- **Missing:** physics, censored-likelihood methods, and UQ.

**KWR pipepermcalc.** This is the closest open-source permeation code. It is pip-installable.
- It models soil-to-PE permeation with a fixed 8 h stagnation factor. Its "reverse" mode solves for the maximum groundwater concentration that stays under a drinking-water limit.
- **Missing:** transient inside-out uptake and release from a contaminated water slug, history inference, nondetects, UQ, and design.
- **Possible use for PIPEMEMORY:** a cross-check for partition and diffusion parameter conventions.

**WNTR / EPANET-MSX / PPMtools.** These are open EPA network, water-quality and premise-plumbing simulators.
- **Missing:** a polymer-wall reservoir model. They do no Bayesian inference or design by themselves.
- **Possible use for PIPEMEMORY:** a future extension that propagates rebound into a network.

**Chama / TEVA-SPOT / CANARY / WCIT.** Sensor placement (static, budgeted), event detection, and a contaminant database, respectively.
- **What overlaps:** budgeted placement in Chama and TEVA-SPOT.
- **Missing:** design over time, adaptive updating, and pipe-wall physics.

**Bayesian source-identification literature (Wang & Harrison 2013, Jerez 2021, Ortega, Alnajim & Abokifa 2024).** This literature covers the inverse-problem and adaptive-sampling ideas, including Wang & Harrison's value-of-information mobile sampling. It is network-advection based.
- **Missing:** wall diffusion, nondetect likelihoods (Alnajim & Abokifa do not address censored data), and any wildfire or service-line framing.

**General BOED (Pyro OED, DAD, Vohra/Huan 2016).** Mature EIG estimators and sequential or amortized design, including EIG design for diffusivity calibration.
- **Missing:** any application to pipe-wall rebound or to water-utility sampling decisions.

## C. Honest novelty assessment

**What is NOT novel (do not claim it):**
- **Wall physics.** The benzene/PE diffusion-partition model and its parameter values are Haupert et al. 2023 (EPA ORD). PIPEMEMORY reimplements it.
- **Rebound after flushing.** The phenomenon is documented by EPA ORD and in the EPA factsheet, and modeled qualitatively and quantitatively by EPA and Purdue.
- **Stagnation sampling.** Using stagnation samples to reveal reservoirs is in EPA guidance, as are the 8/24/48/72 h options.
- **Bayesian methods.** Bayesian inverse problems and adaptive value-of-information sampling exist for network contaminant source ID (e.g., Wang & Harrison 2013).
- **BOED machinery.** EIG estimators and sequential design are standard (Pyro OED, DAD) and have been applied to diffusivity calibration.
- **Censored-data likelihoods.** Tobit-style likelihoods are standard statistics.

**What appears missing (the specific gap PIPEMEMORY fills).** I found no tool or paper that does the following:
1. Treats the field exposure history (C0, contact duration, flush timing) and the pipe's D and Kp,w as unknowns, and infers an ensemble of them from sparse stagnation samples with a likelihood that handles censored nondetects properly. Haupert et al. explicitly name uncertain-history modelling as future work, and the Paradise analysis used substitution.
2. Gives posterior-predictive rebound and threshold-exceedance probabilities for a specific pipe after flushing.
3. Chooses which stagnation times and which pipes to sample next under a fixed lab budget by expected information gain, and updates adaptively as results arrive. Today the EPA guidance offers a fixed menu without a quantitative rule. Existing budgeted design tools (Chama, TEVA-SPOT) place sensors in space, statically, without wall physics.
4. Ships all of this as open, runnable code. The reference model is "available upon request", and the only open permeation code (pipepermcalc) targets a different direction and regime.

**Caveats:**
- Full texts of several Purdue, RSC, Wiley and ASCE papers were blocked (HTTP 403), so some of their "No" entries are inferred from abstracts and snippets.
- EPA ORD or Purdue may hold unpublished internal tools; the 2021 EPA slides mention estimating "likelihood" of exceedance.
- Water Research Foundation Project 5106 (post-wildfire distribution system impacts) [S] was not examined and could overlap.
- Frame the contribution as "integration plus a decision layer on top of EPA ORD physics", not new physics.

## D. References

**Opened and read [V]:**
- Haupert et al. 2023, Benzene Diffusion and Partitioning in Contaminated Drinking Water Pipes under Stagnant Conditions: https://pmc.ncbi.nlm.nih.gov/articles/PMC10569255/
- EPA 817-F-21-011 (2021), Addressing Contamination of Drinking Water Distribution Systems from VOCs After Wildfires: https://www.epa.gov/system/files/documents/2021-09/addressing-contamination-of-drinking-water-distribution-systems-from-volatile-organic-compounds-after-wildfires_508.pdf
- EPA dataset, Sorption modeling data for benzene in polyethylene pipe: https://catalog.data.gov/dataset/sorption-modeling-data-for-benzene-in-polyethylene-pipe
- Haupert & Magnuson 2021, Modeling Benzene Desorption from Contaminated Plastic Drinking Water Pipes (record page): https://cfpub.epa.gov/si/si_public_record_report.cfm?dirEntryId=353596&Lab=CESER
- Solomon et al. 2021, Fire and Water (Paradise): https://pmc.ncbi.nlm.nih.gov/articles/PMC8370107
- pipepermcalc documentation (equations): https://pipepermcalc.readthedocs.io/en/latest/equations.html
- KWR pipepermcalc repo (exists, via GitHub API): https://github.com/KWR-Water/pipepermcalc
- EPA Premise Plumbing Modeling Tools: https://www.epa.gov/emergency-response-research/premise-plumbing-modeling-tools
- USEPA WNTR repo: https://github.com/USEPA/WNTR
- Sandia Chama repo: https://github.com/sandialabs/chama
- Alnajim & Abokifa 2024, Bayesian Optimization for Contamination Source Identification in WDNs: https://www.mdpi.com/2073-4441/16/1/168
- Vohra, Huan, Weihs, Knio 2016, Design Analysis for Optimal Calibration of Diffusivity: https://arxiv.org/abs/1610.02558v1
- Graph_CSI_WDS repo (exists, via GitHub API): https://github.com/yujue-zhou/Graph_CSI_WDS

**Seen in search results or cited in verified documents [S/C]:**
- Removal of organic contaminants from PE pipes by flushing (EPA slides): https://www.epa.gov/sites/production/files/2020-03/documents/508removal_of_organic_contaminants_from_polyethylene_drinking_water_pipes_by_flushing.pdf
- Haupert/Magnuson 2019, J. Environ. Eng. (toluene/PEX flushing): https://ascelibrary.com/doi/10.1061/%28ASCE%29EE.1943-7870.0001542
- EPA abstract (Magnuson), benzene and plastic pipes: https://epa.gov/system/files/documents/2022-02/63_magnuson_abstract.pdf
- EPA ORD, Uptake and Release of Benzene from Stagnant Drinking Water Pipes: https://cfpub.epa.gov/si/si_public_record_Report.cfm?Lab=CESER&dirEntryId=356774
- EPA ORD, Benzene Uptake and Release from Plastic Drinking Water Pipes Affected by Wildfires: https://cfpub.epa.gov/si/si_public_record_report.cfm?dirEntryId=351786&Lab=CESER
- Proctor et al. 2020, AWWA Water Science: https://awwa.onlinelibrary.wiley.com/doi/full/10.1002/aws2.1183
- Isaacson et al. 2021, ES:WR&T (cited in the EPA factsheet): https://doi.org/10.1039/d0ew00836b
- Schulze & Fischer, burn severity vs. WDS contamination (cited in the EPA factsheet): https://doi.org/10.1021/acsestwater.0c00073
- Purdue Imperial College seminar slides (flushing-days figures): https://engineering.purdue.edu/PlumbingSafety/resources/Imperial-College-Seminar-2023-03-03.pdf
- Purdue ACE22 wildfire presentation: https://engineering.purdue.edu/PlumbingSafety/resources/ACE22-Wildfire-Presentation-FINAL.pdf
- Purdue thesis, Organic Contaminant Release from Plastic Drinking Water Pipes: https://hammer.purdue.edu/articles/thesis/Organic_Contaminant_Release_from_Plastic_Drinking_Water_Pipes_Assessing_Susceptibility_to_Thermal_Degradation_and_hydrocarbon_contamination/25346044
- Organic Chemical Contaminants in Water System Infrastructure Following Wildfire (eScholarship): https://escholarship.org/content/qt4449n36g/qt4449n36g_noSplash_795aa0e6d44acf645c38739328076730.pdf
- Whelton, Marshall Fire 2023 news release: https://purdue.edu/newsroom/2023/Q1/study-how-to-apply-lessons-from-colorados-costliest-wildfire-to-drinking-water-systems
- IUPUI 2012 permeation report for PPI: https://clvr.imiscloud.com/common/Uploaded%20files/1-PPI/Divisions/Municipal%20and%20Industrial/Division%20Publications/Potable%20Water/Permeation/Permeation%20Report%20(IUPUI,%20July%202012).pdf
- Sandia WNTR program page: https://energy.sandia.gov/programs/energy-water/water-network-tool-for-resilience-wntr/
- EPA Water Security tools (CANARY, TEVA-SPOT, EPANET-MSX): https://epa.gov/emergency-response-research/water-security
- EPA WCIT: https://www.epa.gov/waterdata/water-contaminant-information-tool-wcit
- Wang & Harrison 2013, adaptive sampling framework (DOI from snippet): https://bvbvf1.bib-bvb.de/vufind/PrimoRecord/cdi_proquest_miscellaneous_1671429216
- Jerez et al. 2021, Bayesian contaminant source ID: https://livrepository.liverpool.ac.uk/id/eprint/3118458
- Ortega et al., Belief propagation source detection: https://arxiv.org/pdf/1809.10626
- Pyro OED docs: https://docs.pyro.ai/en/dev/contrib.oed.html
- Foster et al. 2021, Deep Adaptive Design: https://proceedings.mlr.press/v139/foster21a.html
- BOED in chromatography (sampling instants as designs): https://arxiv.org/html/2406.19835v1
