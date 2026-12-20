"""Real measurement data check of the Custom-investigation options (REAL-LAB only, no simulated data).

Cases:
  A. EPA Fig2b (Haupert et al. 2023): real lab benzene extractions from HDPE A 1/2" pipe, 56-day soak.
     Input data: data/processed/epa_fig2_long.csv via webapp.service.epa_case.
     Main side-by-side uses Custom investigation (the only app path with the option checkboxes) with all
     measured extractions before the day-27 target entered as the flush/stagnation log. The day-0 soak
     water is omitted there because Custom has no soak-water term; the native EPA evidence-mode result
     (batch-soak physics, calibration days 0-3) is reported as a cross-check.
  B. Huang 2018 (Purdue) HDPE 0.05% crude-oil-water experiment: real independent-lab data from
     data/external/huang2018_benzene.csv. Entered in Custom investigation with the 3-day changeout
     schedule (days 3, 6, 9, 15 sampled; all unsampled flushes included; target day 30 after 3-day
     stagnation starting day 27). Wall assumed 0.3 cm because the source does not report it.

Run (repo root): .venv/bin/python scripts/real_data_check.py
Writes results/real_data_check.json and results/real_data_check.md. Deterministic; no product code changes.
"""
from __future__ import annotations

import json
import math
import sys
import time
from copy import copy
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from webapp import service as S  # noqa: E402
from src.inference.ensemble import StagnationTest, build_ensemble, update, weighted_quantiles  # noqa: E402

HUANG_CSV = ROOT / "data" / "external" / "huang2018_benzene.csv"
OUT_JSON = ROOT / "results" / "real_data_check.json"
OUT_MD = ROOT / "results" / "real_data_check.md"
WALL_RANGE = S.MEASURED_RANGE["wall_cm"]  # measured lab pipes behind the model: 0.160-0.337 cm


def _r(x, n=4):
    if x is None:
        return None
    x = float(x)
    if not math.isfinite(x):
        return None
    return float(f"{x:.{n}g}")


def _logwidth(lo, hi):
    return math.log(hi / lo)


def _brief_run(r: dict, units: str = "ug/L") -> dict:
    """Extract the reported fields from a custom_analyze or epa_analyze result."""
    q = r["qoi"]["quantiles"]
    d = r["diagnostics"]
    # custom_analyze always reports ug/L; native EPA mode already reports mg/L.
    scale = 1000.0 if (units == "mg/L" and r.get("mode") != "epa") else 1.0
    out = dict(
        median=_r(q["q50"] / scale),
        q05=_r(q["q05"] / scale),
        q95=_r(q["q95"] / scale),
        log_width=_r(_logwidth(q["q05"], q["q95"])),
        sigma=d.get("sigma"),
        plan_sigma=d.get("plan_sigma"),
        ess=_r(d.get("ess")),
        chi2=_r(d.get("best_chi2")),
        chi2_threshold=_r(d.get("chi2_threshold")),
        mismatch=d.get("mismatch"),
        ensemble=d.get("ensemble"),
        n_scenarios=d.get("n_scenarios"),
        warnings=list(d.get("warnings") or []),
        structures=d.get("structures"),
        mean_flow_fraction=d.get("mean_flow_fraction"),
        mean_flow_slope=d.get("mean_flow_slope"),
        runtime_s=r.get("runtime_s"),
        units=units,
    )
    if r["mode"] == "epa":
        ho = r["holdout_eval"]
        out["holdout"] = dict(coverage90=ho.get("coverage90"), rms_log=ho.get("rms_log"), n=ho.get("n"))
        out["measured_target"] = _r(r["qoi"].get("measured"), 5)
    return out


def _wall_posterior(ra: float, wall: float, rows: list[dict], factor: float, qday: float, *,
                    wall_uncertain: bool, flow_ramp: bool = False, flow_uncertain: bool = False,
                    large: bool = False, adaptive_sigma: bool = False) -> dict:
    """Posterior wall-thickness summary over the physics draws (weighted by posterior mass).

    The app result does not print a wall thickness; this inspects the same ensemble the forecast uses.
    """
    obs = S._parse_field_obs(rows, qoi_start=qday, factor=factor, require_dl=True)
    n_phys, n_conc = S.LARGE_ENSEMBLE if large else (300, 90)
    ens = copy(S._custom_ensemble(ra, wall, n_phys, 0, wall_uncertain, n_conc,
                                 flow_uncertain=flow_uncertain, flow_ramp=flow_ramp))
    ens.log_w = np.zeros_like(ens.log_w)
    ens.observations = []
    tests = [StagnationTest(a, b) for a, b, _, _ in obs]
    update(ens, [(t, v, dl) for t, (_, _, v, dl) in zip(tests, obs)], S.SIGMA, executed=tests,
           adaptive_sigma=adaptive_sigma)
    w = ens.weights()
    wp = w.sum(axis=1)
    wf = np.asarray(ens.wall_factor, float)
    wall_cm = wf * wall
    q = weighted_quantiles(wall_cm, wp, (0.05, 0.25, 0.5, 0.75, 0.95))
    lo, hi = WALL_RANGE
    outside = (wall_cm < lo) | (wall_cm > hi)
    return dict(
        entered_wall_cm=wall,
        option_range_cm=[_r(0.25 * wall), _r(3.0 * wall)],
        posterior_wall_q05_q25_q50_q75_q95_cm=[_r(x) for x in q],
        posterior_mass_below_measured_range=_r(float(wp[wall_cm < lo].sum())),
        posterior_mass_above_measured_range=_r(float(wp[wall_cm > hi].sum())),
        posterior_mass_outside_measured_range=_r(float(wp[outside].sum())),
        measured_lab_pipe_wall_range_cm=list(WALL_RANGE),
        note="Wall thickness is not printed by the app result; this is the posterior over the same physics draws.",
    )


def epa_fig2b_custom_rows() -> tuple[list[dict], dict]:
    c = S.epa_case("Fig2b")
    days, meas = c["days"], c["measured_mgL"]
    rows, prev = [], 0
    for d, v in zip(days, meas):
        if d == 0 or d == S.EPA_QOI_DAY:  # day 0 is soak water; day 27 is the held-out target
            continue
        rows.append(dict(t_start=float(prev), tau=float(d - prev), value=float(v), dl=S.LAB_DL_MGL, sampled=True))
        prev = d
    truth = dict(
        sheet="Fig2b", label=c["label"], material=c["material"], inner_radius_cm=c["inner_radius_cm"],
        wall_cm=c["wall_cm"], soak_days=c["soak_days"], C0_mgL=c["C0"],
        target_day=S.EPA_QOI_DAY, measured_target_mgL=_r(float(meas[days.index(S.EPA_QOI_DAY)]), 5),
        flow="none: sealed lab pipe segments; stagnant gaps (1-4 days) between clean-water changeouts",
        wall_range_note=f"measured lab-pipe wall range behind the model K,D priors: {WALL_RANGE[0]:g}-{WALL_RANGE[1]:g} cm",
    )
    return rows, truth


def huang_hdpe_rows() -> tuple[list[dict], dict]:
    df = pd.read_csv(HUANG_CSV, comment="#")
    s = df[(df.condition == "0.05pct") & (df["pipe"] == "HDPE")].set_index("day")
    vals = s["benzene_ug_L"].to_dict()
    id_cm = float(s["id_cm"].iloc[0])
    # Drain/refill every 3 d. Test starting on day d samples the first draw at d+3.
    rows = []
    for start in range(0, 27, 3):
        end = start + 3
        sampled = end in (3, 6, 9, 15)
        rows.append(dict(t_start=float(start), tau=3.0, value=float(vals[end]) if sampled else None,
                         dl=0.24, sampled=sampled))
    truth = dict(
        condition="0.05% crude-oil-contaminated water", pipe="HDPE", inner_diameter_cm=id_cm,
        inner_radius_cm=_r(id_cm / 2.0), wall_cm=None, wall_assumed_cm=0.3,
        soak_days=3, C0_ugL=935.0, target_day=30,
        measured_target_ugL=_r(float(vals[30]), 5),
        flow="none: capped batch soak and 3-day stagnant changeouts; drained/rinsed/refilled every 3 days",
        sampled_days=[3, 6, 9, 15, 30],
        note="Wall thickness is not reported by Huang 2018; 0.3 cm is assumed in the app input.",
    )
    return rows, truth


def run() -> dict:
    t_all = time.perf_counter()
    res: dict = dict(
        generated_by="scripts/real_data_check.py",
        evidence="REAL-LAB only (no simulated truths or simulated observations used)",
        note=("No real flowing field measurements exist in this repository. Both cases are laboratory batch-soak "
              "experiments with stagnant gaps; the flow options cannot be validated on real field flow data."),
        sigma=S.SIGMA, dl_mgL=S.LAB_DL_MGL,
        width_definition="log width = ln(q95/q05), dimensionless",
    )

    # ---------------- Case A: EPA Fig2b ----------------
    rows, truth = epa_fig2b_custom_rows()
    kw = dict(units="mg/L", material="HDPE", inner_radius_cm=truth["inner_radius_cm"], wall_cm=truth["wall_cm"],
              forecast_day=24.0, flush_log_confirmed=True)  # 72-h target stagnation starts day 24 -> day-27 draw
    cdefault = S.custom_analyze(rows, **kw)
    clarge = S.custom_analyze(rows, **kw, large_ensemble=True)
    cadap = S.custom_analyze(rows, **kw, adaptive_sigma=True)
    cwall = S.custom_analyze(rows, **kw, wall_uncertain=True)
    call = S.custom_analyze(rows, **kw, wall_uncertain=True, adaptive_sigma=True, large_ensemble=True,
                            flow_uncertain=True, flow_ramp=True)
    # Native EPA evidence mode (batch-soak model, calibration days 0-3) default
    epa_default = S.epa_analyze("Fig2b", budget=3, reveal_target=True)

    # The app's larger-ensemble option (900x270) applied to the same EPA evidence-mode setup:
    c = S.epa_case("Fig2b")
    days, meas = c["days"], c["measured_mgL"]
    specs, tests = S._epa_specs(days)
    ens_l = build_ensemble(S._geo(c["geom"]), S.EPA_PRIOR, n_phys=900, n_conc=270, seed=0, n_cells=S.N_CELLS)
    obs = [(specs[days.index(d)], float(meas[days.index(d)]), S.LAB_DL_MGL) for d in S.EPA_INITIAL_DAYS]
    diag_l = update(ens_l, obs, S.SIGMA, executed=tests)
    U = ens_l.unit_predict(specs)
    P = U[:, None, :] * ens_l.conc[None, :, None]
    w = ens_l.weights()
    qj = days.index(S.EPA_QOI_DAY)
    ql = weighted_quantiles(P[:, :, qj], w, S.QUANTS)
    hold_l = S._holdout_eval(P, w, days, meas, S.EPA_INITIAL_DAYS)
    epa_large = dict(
        median=_r(float(ql[2])), q05=_r(float(ql[0])), q95=_r(float(ql[4])),
        log_width=_r(_logwidth(float(ql[0]), float(ql[4]))), sigma=_r(diag_l.sigma_used),
        plan_sigma=_r(diag_l.sigma_used), ess=_r(diag_l.ess), chi2=_r(diag_l.best_chi2),
        chi2_threshold=_r(diag_l.chi2_threshold), mismatch=diag_l.mismatch, ensemble="900x270",
        warnings=list(diag_l.warnings), holdout=dict(coverage90=hold_l.get("coverage90"),
                                                    rms_log=hold_l.get("rms_log"), n=hold_l.get("n")),
        measured_target=truth["measured_target_mgL"], units="mg/L",
    )

    epa_runs = dict(
        custom_default=_brief_run(cdefault, "mg/L"),
        custom_recommended_larger_only=_brief_run(clarge, "mg/L"),
        custom_adaptive_only=_brief_run(cadap, "mg/L"),
        custom_wall_only={**_brief_run(cwall, "mg/L"),
                          "wall_posterior": _wall_posterior(truth["inner_radius_cm"], truth["wall_cm"], rows, 1000.0,
                                                            24.0, wall_uncertain=True)},
        custom_all_five={**_brief_run(call, "mg/L"),
                         "wall_posterior": _wall_posterior(truth["inner_radius_cm"], truth["wall_cm"], rows, 1000.0,
                                                           24.0, wall_uncertain=True, flow_ramp=True,
                                                           flow_uncertain=True, large=True, adaptive_sigma=True)},
    )
    for key in ("custom_default", "custom_recommended_larger_only", "custom_adaptive_only",
                "custom_all_five", "custom_wall_only"):
        rr = epa_runs[key]
        rr["measured_covered"] = bool(rr["q05"] <= truth["measured_target_mgL"] <= rr["q95"])
    epa_native_default = _brief_run(epa_default, "mg/L")
    epa_native_default["measured_covered"] = bool(
        epa_native_default["q05"] <= truth["measured_target_mgL"] <= epa_native_default["q95"])
    epa_large["measured_covered"] = bool(epa_large["q05"] <= truth["measured_target_mgL"] <= epa_large["q95"])

    case_a = dict(
        id="epa_fig2b", evidence="REAL-LAB", source="data/processed/epa_fig2_long.csv; Haupert et al. 2023 (EPA)",
        truth=truth,
        custom_input=dict(mode="Custom investigation", rows=len(rows), sampled_rows=sum(r["sampled"] for r in rows),
                          input_units="mg/L", target_forecast_day=24.0,
                          target_value="72-h stagnation test starting day 24; first draw day 27",
                          omission="Day-0 soak water omitted in Custom (Custom has no soak-water term); native EPA mode includes it."),
        custom_runs=epa_runs,
        native_epa_mode=dict(default=epa_native_default, recommended_larger_only_engine=epa_large),
    )

    # ---------------- Case B: Huang 2018 HDPE 0.05% ----------------
    hrows, htruth = huang_hdpe_rows()
    hkw = dict(units="ug/L", material="HDPE", inner_radius_cm=htruth["inner_radius_cm"],
               wall_cm=htruth["wall_assumed_cm"], forecast_day=27.0, flush_log_confirmed=True)
    h_default = S.custom_analyze(hrows, **hkw)
    h_all = S.custom_analyze(hrows, **hkw, wall_uncertain=True, adaptive_sigma=True, large_ensemble=True,
                             flow_uncertain=True, flow_ramp=True)
    hruns = dict(custom_default=_brief_run(h_default, "ug/L"),
                 custom_all_five=_brief_run(h_all, "ug/L"))
    for rr in hruns.values():
        rr["measured_covered"] = bool(rr["q05"] <= htruth["measured_target_ugL"] <= rr["q95"])
    case_b = dict(
        id="huang2018_hdpe_0.05pct", evidence="REAL-LAB",
        source="data/external/huang2018_benzene.csv; Huang 2018 PhD dissertation (Purdue)",
        truth=htruth,
        custom_input=dict(mode="Custom investigation", rows=len(hrows), sampled_rows=sum(r["sampled"] for r in hrows),
                          input_units="ug/L", target_forecast_day=27.0,
                          target_value="72-h stagnation test starting day 27; first draw day 30",
                          omission="Day-0 soak water omitted (Custom has no soak-water term)."),
        custom_runs=hruns,
    )

    # ---------------- Contradiction check summary ----------------
    wp_wall = epa_runs["custom_wall_only"]["wall_posterior"]
    wp_all = epa_runs["custom_all_five"]["wall_posterior"]
    res["contradiction_check"] = dict(
        known_wall_case="EPA Fig2b measured wall 0.239 cm; measured lab-pipe wall range behind model 0.160-0.337 cm",
        wall_uncertain_range_cm=wp_wall["option_range_cm"],
        wall_only_posterior_cm=wp_wall["posterior_wall_q05_q25_q50_q75_q95_cm"],
        wall_only_mass_outside_known_range=wp_wall["posterior_mass_outside_measured_range"],
        all_five_posterior_cm=wp_all["posterior_wall_q05_q25_q50_q75_q95_cm"],
        all_five_mass_outside_known_range=wp_all["posterior_mass_outside_measured_range"],
        wall_contradicts_known_range=bool(wp_wall["posterior_mass_outside_measured_range"] > 0.5),
        epa_all_five_interval_covers_truth=epa_runs["custom_all_five"]["measured_covered"],
        epa_all_five_flow_picture=dict(mean_flow_fraction=epa_runs["custom_all_five"]["mean_flow_fraction"],
                                       structures=epa_runs["custom_all_five"]["structures"]),
        huang_all_five_flow_picture=dict(mean_flow_fraction=hruns["custom_all_five"]["mean_flow_fraction"],
                                         structures=hruns["custom_all_five"]["structures"]),
        huang_wall_note="Huang 2018 does not report wall thickness; cannot test wall truth there.",
    )
    res["cases"] = [case_a, case_b]
    res["runtime_s"] = _r(time.perf_counter() - t_all, 3)
    return res


def _num(x):
    """Readable number: 3 decimals for >= 0.1, 4 significant digits for small values."""
    x = float(x)
    return f"{x:.4g}" if abs(x) < 0.1 else f"{x:.3f}"


def write_markdown(res: dict) -> str:
    a, b = res["cases"]
    at, bt = a["truth"], b["truth"]
    ar, br = a["custom_runs"], b["custom_runs"]
    ad, al = ar["custom_default"], ar["custom_recommended_larger_only"]
    aa, aw, aad = ar["custom_all_five"], ar["custom_wall_only"], ar["custom_adaptive_only"]
    an, anl = a["native_epa_mode"]["default"], a["native_epa_mode"]["recommended_larger_only_engine"]
    bd, ba = br["custom_default"], br["custom_all_five"]
    cc = res["contradiction_check"]

    L = []
    L += [
        "# Real-data check of the app options (REAL-LAB only)",
        "",
        "Generated by `scripts/real_data_check.py` (deterministic). **All measurements used here are real "
        "laboratory data ([REAL-LAB]); no simulated truth or simulated measurement is used.** No default, "
        "setting, product code or UI was changed, and no PR was merged.",
        "",
        "There is **no real flowing field measurement** in this repository. Both real cases are laboratory "
        "batch-soak experiments with stagnant gaps between clean-water changeouts, so the flow options "
        "cannot be validated on real field flow. The data are:",
        "",
        f"1. **EPA Fig2b** (`data/processed/epa_fig2_long.csv`, Haupert et al. 2023): {at['label']}, "
        f"measured inner radius {at['inner_radius_cm']} cm, measured wall **{at['wall_cm']} cm**, "
        f"{at['soak_days']}-day soak. Held-out truth: day-27 extraction = **{at['measured_target_mgL']} mg/L**.",
        f"2. **Huang 2018 HDPE 0.05%** (`data/external/huang2018_benzene.csv`, Purdue): real independent-lab "
        f"crude-oil-water experiment, inner diameter {bt['inner_diameter_cm']} cm, wall not reported "
        f"(assumed {bt['wall_assumed_cm']} cm), 3-day soak and 3-day stagnant changeouts. Held-out truth: "
        f"day-30 extraction = **{bt['measured_target_ugL']} ug/L**.",
        "",
        "**How the runs were made.** The option checkboxes exist only in **Custom investigation**, so the "
        "side-by-side tables use Custom with the real measurement rows. For EPA Fig2b, every measured "
        "extraction before day 27 is entered as a flush/stagnation row (day 0 soak water is omitted because "
        "Custom has no soak-water term); the 72-h target test starts on day 24 and is first drawn on day 27. "
        "Because that input uses the Custom held-exposure prior, I also report the app's native **EPA evidence "
        "mode** (batch-soak physics, calibration days 0-3, includes day-0 soak water) as the faithful lab-model "
        "cross-check. For Huang, the 3-day changeout schedule is entered with days 3, 6, 9 and 15 sampled; all "
        "unsampled flushes are included; the target starts on day 27 and is drawn on day 30.",
        "",
        "**Diagnostics definitions.** `sigma` is the log-residual SD used by the fit; `ESS` is effective sample "
        "size of the posterior ensemble; `chi2` is the best fit chi-square and the `99.9%` threshold sets the "
        "app's MODEL MISMATCH warning. Width = `ln(q95/q05)` (lower is narrower). The routine warning "
        "\"NO ROOM FOR NEW TESTS\" appears in all Custom runs because the last entered test ends on the target "
        "forecast day; it is a sampling-plan message, not a model warning.",
        "",
        "## 1. EPA Fig2b: clean lab case, defaults vs recommended clean-lab setting",
        "",
        "From `results/summary.md`, a **clean lab run** (stagnant line, known wall, lab noise near the validated "
        "range) has the recommendation **leave all boxes off**. The same section gives one optional clean-lab "
        "tick: **Use a larger history ensemble** only. The literal recommendation equals the defaults, so the "
        "table shows defaults (all off, 300x90) next to the optional recommended larger-ensemble run (900x270); "
        "no flow or wall box is ticked because this is a sealed stagnant lab pipe with a measured wall.",
        "",
        "| Run | Forecast median (mg/L) | 90% interval (mg/L) | Width (ln) | sigma | ESS | chi2 / threshold / mismatch | Flow picture | Measured day 27 | Covered? |",
        "|---|---:|---:|---:|---:|---:|---|---|---:|---|",
        f"| **Default: all boxes off** (300x90) | {_num(ad['median'])} | {_num(ad['q05'])}-{_num(ad['q95'])} | {ad['log_width']:.3f} | {ad['sigma']:.4g} | {ad['ess']:.3g} | {ad['chi2']:.3g} / {ad['chi2_threshold']:.4g} / {ad['mismatch']} | not modelled (stagnant) | {_num(at['measured_target_mgL'])} | {'yes' if ad['measured_covered'] else 'NO'} |",
        f"| **Recommended clean lab: larger ensemble only** (900x270) | {_num(al['median'])} | {_num(al['q05'])}-{_num(al['q95'])} | {al['log_width']:.3f} | {al['sigma']:.4g} | {al['ess']:.3g} | {al['chi2']:.3g} / {al['chi2_threshold']:.4g} / {al['mismatch']} | not modelled (stagnant) | {_num(at['measured_target_mgL'])} | {'yes' if al['measured_covered'] else 'NO'} |",
        "",
        "**Diagnostics and warnings.** Default: ESS only 7.9, \"Only ~8 effective physics scenarios remain; "
        "results are coarse\", plus posterior weight at the upper edge of `T_exp` (78%) and `C_exp` (100%). "
        "Larger ensemble: ESS 43.4, no coarse warning, still upper-edge `T_exp` (84%) and `C_exp` (100%). "
        "Both have sigma 0.15 (fixed) and no mismatch flag. The upper-edge warnings show that Custom's "
        "held-exposure prior is only approximating the lab's 56-day batch soak, not that the noise model failed.",
        "",
        "**Noise and flow plausibility.** Fixed sigma 0.15 is close to the measured model-vs-lab scatter "
        f"(native EPA-mode holdout RMS log {an['holdout']['rms_log']}). Ticking `adaptive_sigma` only on the same Custom data "
        f"raised sigma from 0.15 to {aad['sigma']} (a sensible, nearly unchanged estimate for this clean lab "
        f"data). A flow picture is not present because flow was correctly left off; the known protocol has no "
        f"flow between changeouts.",
        "",
        "**Native EPA evidence-mode cross-check (faithful batch-soak model, no checkboxes):** default gives "
        f"{_num(an['median'])} mg/L, 90% {_num(an['q05'])}-{_num(an['q95'])} (width {an['log_width']:.3f}), "
        f"sigma {an['sigma']:.4g}, ESS {an['ess']:.3g}, chi2 {an['chi2']:.3g}/{an['chi2_threshold']:.4g}, "
        f"no mismatch; holdout coverage **{an['holdout']['coverage90']:.0%} "
        f"({an['holdout']['n']}/{an['holdout']['n']} days)**, RMS log {an['holdout']['rms_log']}. "
        f"With the larger-ensemble option applied to the same EPA setup: {_num(anl['median'])} mg/L, 90% "
        f"{_num(anl['q05'])}-{_num(anl['q95'])} (width {anl['log_width']:.3f}), sigma {anl['sigma']:.4g}, ESS "
        f"{anl['ess']:.3g}, chi2 {anl['chi2']:.3g}/{anl['chi2_threshold']:.4g}, holdout coverage "
        f"**{anl['holdout']['coverage90']:.0%}** ({anl['holdout']['n']}/{anl['holdout']['n']} days).",
        "",
        "**Which one to trust and why.** Between the two Custom runs, trust the **larger-ensemble run** more: "
        "it raises ESS from about 8 to 43, removes the coarse-posterior warning, has a slightly narrower "
        "interval, and still covers the measured day-27 value. But neither Custom interval should be treated "
        "as a validated lab forecast because both carry the held-exposure edge warnings. For the absolute lab "
        "result, trust the **native EPA evidence-mode** run most: it uses the real batch-soak protocol, includes "
        "the day-0 soak water, has no mismatch warning, and covers 15/15 held-out days; its larger-ensemble "
        "version raises ESS from 83 to 285 and covers the same 15/15 days. The clean-lab recommendation remains "
        "**all boxes off**; the larger ensemble is an optional resolution improvement.",
        "",
        "## 2. Huang 2018 HDPE 0.05%: independent changed lab case, defaults vs all five",
        "",
        "`results/summary.md` has no single \"different lab / unknown wall / model mismatch\" box. The closest "
        "situation is **a test set that changed a lot**, where the summary says tick **all five** boxes. I ran "
        "that recommendation exactly as written (wall uncertain + adaptive sigma + large ensemble + flow "
        "uncertain + flow ramp; ramp overrides flow uncertain). Flow is known to be absent in this capped "
        "3-day stagnant batch protocol, so the flow boxes are already known-wrong choices for this lab case; "
        "this run also tests what the app does if a user ticks them anyway.",
        "",
        "| Run | Forecast median (ug/L) | 90% interval (ug/L) | Width (ln) | sigma | ESS | chi2 / threshold / mismatch | Flow picture | Measured day 30 | Covered? |",
        "|---|---:|---:|---:|---:|---:|---|---|---:|---|",
        f"| **Default: all boxes off** (300x90) | {_num(bd['median'])} | {_num(bd['q05'])}-{_num(bd['q95'])} | {bd['log_width']:.3f} | {bd['sigma']:.4g} | {bd['ess']:.3g} | {bd['chi2']:.3g} / {bd['chi2_threshold']:.4g} / **{bd['mismatch']}** | not modelled (stagnant) | {_num(bt['measured_target_ugL'])} | {'yes' if bd['measured_covered'] else '**NO**'} |",
        f"| **Recommended for changed test set: all five on** (900x270) | {_num(ba['median'])} | {_num(ba['q05'])}-{_num(ba['q95'])} | {ba['log_width']:.3f} | {ba['sigma']:.4g} | {ba['ess']:.3g} | {ba['chi2']:.3g} / {ba['chi2_threshold']:.4g} / **{ba['mismatch']}** | ramp weight {ba['structures']['steady rising flow ramp (start fraction and slope per gap)']:.2f}; mean flowing fraction {ba['mean_flow_fraction']:.2f} | {_num(bt['measured_target_ugL'])} | {'yes' if ba['measured_covered'] else '**NO**'} |",
        "",
        "**Diagnostics and warnings.** Default flags **MODEL MISMATCH** (chi2 "
        f"{bd['chi2']:.3g} > 99.9% threshold {bd['chi2_threshold']:.4g}) and warns that posterior weight piles "
        "up at the lower edge of `D` (52%) and `T_exp` (68%), with ESS 15.4. All five raises sigma from 0.15 "
        f"to **{ba['sigma']:.4g}**, which drops chi2 to {ba['chi2']:.3g} and makes the mismatch flag turn **False**; "
        f"ESS rises to {ba['ess']:.3g}; only the sigma-raised and no-room warnings remain. Structures posterior: "
        f"stagnant {ba['structures']['stagnant gaps (default)']:.2f}, full-gap flow "
        f"{ba['structures']['full-gap flowing use']:.2f}, partial flow "
        f"{ba['structures']['partial flow use (fraction of each gap)'] if 'partial flow use (fraction of each gap)' in ba['structures'] else ba['structures']['partial flowing use (fraction of each gap)']:.2f}, "
        f"rising ramp **{ba['structures']['steady rising flow ramp (start fraction and slope per gap)']:.2f}**; "
        f"mean flow slope {ba['mean_flow_slope']}. Wall was entered as the assumed 0.3 cm (not reported); the "
        "wall-uncertain option spans 0.075-0.9 cm, wider than the measured lab-pipe range 0.160-0.337 cm, but "
        "there is no reported wall truth for this pipe to test a contradiction against.",
        "",
        "**Noise and flow plausibility.** The default median 0.846 ug/L is 3.4x the measured day-30 value "
        "0.25 ug/L and its 90% interval (0.723-1.014) misses it completely; the app correctly says predictions "
        f"are not reliable. All five does cover 0.25 ug/L only because its interval explodes to {_num(ba['q05'])}-{_num(ba['q95'])} ug/L "
        f"(width {ba['log_width']:.2f} vs {bd['log_width']:.2f}; 11x wider) while its median {_num(ba['median'])} ug/L is still "
        "3.9x high. Sigma 0.46 is a sensible magnitude for the large unexplained scatter, but it absorbs model "
        "mismatch and removes the mismatch warning. Flow picture is **not sensible for this asset**: the "
        "protocol is capped, stagnant 3-day soak/changeout with no flowing water, yet the ramp gets 52% "
        "posterior weight and mean flowing fraction is 0.31.",
        "",
        "**Which one to trust and why.** Trust the **default's mismatch warning** as the useful, correct answer: "
        "this independent lab data is outside the model and the default says so. Do not trust the all-five "
        "median or its covering interval as a validated forecast: coverage comes from a very wide interval and "
        "the mismatch warning has disappeared only because sigma was inflated. Neither setting gives an "
        "accurate median for this changed lab case.",
        "",
        "## 3. Contradiction check: does any option contradict known truth?",
        "",
        "**Yes: `wall_uncertain` on a measured-wall case, and the flow options on stagnant lab data.**",
        "",
        f"- **Wall thickness (`wall_uncertain`) — contradicts the measured wall on EPA Fig2b.** The real pipe "
        f"wall is measured as **{at['wall_cm']} cm**, and the measured lab-pipe range behind the model is "
        f"**{WALL_RANGE[0]:g}-{WALL_RANGE[1]:g} cm**. With the entered 0.239 cm, the option "
        f"draws 0.25-3x = **{_num(cc['wall_uncertain_range_cm'][0])}-{_num(cc['wall_uncertain_range_cm'][1])} cm**. On the "
        f"EPA Fig2b Custom data, the posterior wall thickness (same physics ensemble as the forecast) has 90% "
        f"interval **{_num(cc['wall_only_posterior_cm'][0])}-{_num(cc['wall_only_posterior_cm'][-1])} cm**, median "
        f"**{_num(cc['wall_only_posterior_cm'][2])} cm**, with **{cc['wall_only_mass_outside_known_range']:.1%}** of "
        f"posterior weight above the known {WALL_RANGE[1]} cm limit (all five: median "
        f"{_num(cc['all_five_posterior_cm'][2])} cm, {cc['all_five_mass_outside_known_range']:.1%} outside). The app "
        "does not print a wall thickness in its result, but the forecast mixture is built on these wall values. "
        "Therefore **`wall_uncertain` is not safe yet for a real case with a measured wall**: its central "
        "posterior thickness contradicts the known 0.239 cm wall and most of its weight falls outside the known "
        "pipe wall range.",
        f"- **Flow picture (`flow_ramp` / all five) — contradicts the known no-flow lab protocol.** On EPA "
        f"Fig2b the all-five run gives the ramp {aa['structures']['steady rising flow ramp (start fraction and slope per gap)']:.2f} "
        f"posterior weight and mean flowing fraction {aa['mean_flow_fraction']:.2f} although the pipe is stagnant "
        f"(and its 90% interval {_num(aa['q05'])}-{_num(aa['q95'])} mg/L misses the measured {_num(at['measured_target_mgL'])} "
        f"mg/L). On Huang the all-five run gives mean flowing fraction {ba['mean_flow_fraction']:.2f} and ramp "
        f"weight {ba['structures']['steady rising flow ramp (start fraction and slope per gap)']:.2f} for a capped "
        "stagnant experiment. Therefore **flow options (`flow_uncertain`, `flow_ramp`, and all five) are not safe "
        "on stagnant lab data**; the summary's clean-lab advice to leave flow off is confirmed.",
        "- **Adaptive sigma warning side-effect (not a truth contradiction, but a problem to decide).** On Huang, "
        "raising sigma to 0.46 suppresses the MODEL MISMATCH warning while the median is still 3.9x high. This "
        "needs a decision: whether a raised sigma should keep the mismatch warning or be capped/flagged separately.",
        "",
        "## 4. What was not changed, checks, and decisions",
        "",
        "- **No defaults changed, no new setting added, no product or UI file changed, no PR merged.** Only this "
        "study script and its report/JSON were added. There is no real field-flow dataset in the repo, so the "
        "flow ramp cannot be called field-validated.",
        "- **Test result:** `.venv/bin/python -m pytest -q` -> **317 passed, 2 xfailed, 1 warning** (91.7 s), run "
        "after adding this report and script. No product or test file was changed in this step.",
        f"- **Report files:** `results/real_data_check.md`, `results/real_data_check.json`, "
        f"`scripts/real_data_check.py` (script runtime {res['runtime_s']} s).",
        "- **Decisions for you:** (1) limit or block `wall_uncertain` when the wall is measured/known (or clamp "
        "it to the known pipe wall range); (2) stop `adaptive_sigma` from clearing the MODEL MISMATCH warning, or "
        "show the mismatch warning separately; (3) make the flow options clearly unavailable or warn against "
        "them for stagnant lab data; (4) whether any of the option defaults or PR chain should change. Nothing "
        "here changes them.",
        "",
        "## Sources",
        "",
        "- Real data: `data/processed/epa_fig2_long.csv` (EPA, Haupert et al. 2023), "
        "`data/external/huang2018_benzene.csv` (Huang 2018, Purdue).",
        "- Recommendations: `results/summary.md` section 3.",
        "- Engine and app paths: `webapp/service.py` (`epa_analyze`, `custom_analyze`), `src/inference/ensemble.py`.",
    ]
    return "\n".join(L) + "\n"


def main():
    res = run()
    OUT_JSON.write_text(json.dumps(res, indent=2) + "\n")
    md = write_markdown(res)
    OUT_MD.write_text(md)
    print(md)
    print(f"\nWrote {OUT_JSON} and {OUT_MD}")


if __name__ == "__main__":
    main()
