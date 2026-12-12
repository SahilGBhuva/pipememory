"""Three reproducible demonstration scenarios for PIPEMEMORY.

Usage (from repo root): .venv/bin/python scripts/demo_scenarios.py
Writes data/demo/<scenario>/{inputs.json, observations.csv}, results/demo_scenarios.json
and results/demo_scenarios.md. Deterministic (fixed seeds); runtime a few seconds.

Every number is labelled:
  REAL-LAB   measured in the EPA lab study (doi:10.23719/1528322; Haupert et al. 2023),
             or computed by our engine directly FROM those measurements (retrospective lab analysis);
  SIMULATED  produced by our physics solver from a hidden-truth history we chose (not a measurement);
  ASSUMPTION a modelling choice or a value no source states.

Scenarios
  1. persistent_rebound  (REAL-LAB, plus a SIMULATED field illustration)
  2. ambiguous_histories (REAL-LAB; the demo climax: a real held-out measurement changes the plan)
  3. repeated_nondetects (SIMULATED field)
None of this certifies water, replaces regulatory sampling, or claims field validation.
"""
from __future__ import annotations

import csv
import json
import sys
import time
from dataclasses import asdict
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from src.inference.ensemble import (SOAK, Prior, StagnationTest, build_ensemble, lab_chain_tests,  # noqa: E402
                                    parameter_marginals, predictive_summary, update)
from src.optimization.design import (Designer, baseline_max_variance, baseline_random)  # noqa: E402
from src.physics.pipe_wall import INCH_CM, PipeGeometry, PipeState, WallModel, cm2s_to_cm2day  # noqa: E402
from src.validation.epa_reproduction import (DATASET_DOI, FIG2, PAPER_DOI, TABLE_S1,  # noqa: E402
                                             load_workbook)

DEMO_DIR = REPO / "data" / "demo"
RESULTS_JSON = REPO / "results" / "demo_scenarios.json"
RESULTS_MD = REPO / "results" / "demo_scenarios.md"

SIGMA = 0.15  # ASSUMPTION: log-error SD; Fig1 measured-vs-model log residual SD is 0.142 (REAL-LAB derived)
QS = (0.05, 0.5, 0.95)
# Lab: metal-control extracts were < 0.24 mg/L (paper); expressed as % of a ~268 mg/L C0 -> ~0.09 %.
# No reporting limit is stated, so this is an ASSUMPTION. Every Fig2 value is far above it.
LAB_DL_PCT = 0.09
FIELD_DL = 0.5  # ug/L, ASSUMPTION (no wildfire source states a reporting limit for EPA 524.2)
MCL = 5.0  # ug/L, federal benzene MCL (regulatory value, not a model output)
GEOM_FIELD = PipeGeometry(1.028, 0.308)  # 3/4" HDPE A, measured (Haupert et al. 2023 SI Table S1)
GEOM_FIELD_SRC = '3/4" HDPE A, inner radius 1.028 cm, wall 0.308 cm, measured (Haupert et al. 2023 SI Table S1)'
S1_KEY = {"Fig2a": "HDPE A 3/4in SIDR-11.5", "Fig2b": "HDPE A 1/2in SIDR-11.5", "Fig2c": "PEX-b 1/2in CTS",
          "Fig2d": "HDPE field"}
SAFETY_NOTE = ("Research prototype and decision-support aid only. It does not certify water quality, does not "
               "recommend lifting advisories, and does not replace required regulatory sampling. A non-detect "
               "is not proof of absence. Benzene in HDPE/PEX-b only; stagnant-pipe physics only. Real "
               "decisions need qualified engineers, accredited labs and regulators.")

CFG = {
    "persistent_rebound": dict(
        featured="Fig2b", featured_rule="fixed in advance: Fig2b, the 8-week soak (longest exposure in Fig2)",
        calibration_days=[0, 1, 2, 3], n_phys=300, n_conc=90, seed=0,
        prior=dict(D_cm2_s=(0.2e-9, 6.0e-9), K=(21.0, 27.0), C_exp=(30.0, 300.0), exposure_mode="batch"),
        field=dict(truth=dict(C_exp_ug_L=60.0, T_exp_days=14.0, D_cm2_s=2.31e-9, K=24.0, exposure_mode="held"),
                   post_flush=dict(t_start=2.0, tau=1 / 96), stagnation_test=dict(t_start=7.0, tau=3.0),
                   n_phys=300, n_conc=90, seed=1, noise_seed=11,
                   prior=dict(D_cm2_s=(0.2e-9, 6.0e-9), K=(21.0, 27.0), T_exp_days=(1.0, 60.0),
                              C_exp=(0.01, 1.0e5), exposure_mode="held"))),
    "ambiguous_histories": dict(
        featured_rule="fixed in advance: the curve with the largest pre-reveal day-27 forecast spread "
                      "log(q95/q05)",
        calibration_days=[0, 1, 2, 3], n_phys=400, n_conc=90, seed=0,
        prior=dict(D_cm2_s=(0.2e-9, 6.0e-9), K=(21.0, 27.0), T_exp_days=(3.0, 60.0), C_exp=(30.0, 300.0),
                   exposure_mode="batch"),
        designer=dict(objective="qoi_var", budget=2, n_particles=1000, n_futures=150, seed=0),
        soak_bins=[(3.0, 7.0), (7.0, 20.0), (20.0, 60.0)], random_seed=0),
    "twin_pipes": dict(
        D_cm2_s=2.31e-9, K=24.0, n_cells=40, outer_bc="sink", T_short=1.0, T_long=60.0, sample1_ug_L=50.0,
        cadence_days=7.0, late_start=57.0, late_tau=3.0, first_tau=3.0,
        sensitivity_D=[1e-9, 2.31e-9, 4e-9], sensitivity_cadence=[1.0, 7.0, None],
        n_phys=300, n_conc=90, seed=0,
        designer=dict(n_particles=1000, n_futures=150, seed=0), budget=1),
    "repeated_nondetects": dict(
        truth=dict(C_exp_ug_L=15.0, T_exp_days=14.0, D_cm2_s=2.31e-9, K=24.0, exposure_mode="held"),
        observed_tests=[(2.0, 1 / 96), (4.0, 1 / 96), (7.0, 1 / 96)],
        query=(14.0, 3.0), n_phys=300, n_conc=90, seed=2, noise_seed=7,
        prior=dict(D_cm2_s=(0.2e-9, 6.0e-9), K=(21.0, 27.0), T_exp_days=(1.0, 60.0), C_exp=(0.01, 1.0e5),
                   exposure_mode="held"),
        legacy_prior_C_floor=10.0,
        candidate_starts=[8.0, 9.0, 10.0, 11.0], candidate_taus=[8 / 24, 1.0, 2.0, 3.0], horizon=14.0,
        designer=dict(objective="exceed", threshold=MCL, budget=1, n_particles=1000, n_futures=150, seed=0)),
}


# ---------------------------------------------------------------------------- helpers
def r(x, n=6):
    """Round to n significant figures for stable JSON."""
    if x is None:
        return None
    x = float(x)
    if x == 0 or not np.isfinite(x):
        return x
    return float(f"{x:.{n}g}")


def summ(s: dict) -> dict:
    out = {"q05": r(s["quantiles"][0.05]), "q50": r(s["quantiles"][0.5]), "q95": r(s["quantiles"][0.95]),
           "mean": r(s["mean"])}
    if "p_exceed" in s:
        out["p_exceed"] = r(s["p_exceed"])
    return out


def marg(ens) -> dict:
    m = parameter_marginals(ens)
    return {k: [r(v) for v in vals] for k, vals in m.items()}


def diag(d) -> dict:
    return dict(n_obs=d.n_obs, ess_phys=r(d.ess, 4), ess_grid=r(d.ess_grid, 4), best_chi2=r(d.best_chi2, 4),
                chi2_threshold=r(d.chi2_threshold, 4), mismatch=bool(d.mismatch), sigma_used=r(d.sigma_used),
                warnings=list(d.warnings))


def test_dict(t: StagnationTest) -> dict:
    return dict(t_start_days=r(t.t_start), tau_days=r(t.tau), t_sample_days=r(t.t_sample))


def fig2_series(book, sheet):
    df = book[sheet].iloc[:, :2]
    return [int(d) for d in df.iloc[:, 0]], [float(v) for v in df.iloc[:, 1]]


def fig2_geometry(meta):
    ra, wall, _ = TABLE_S1[S1_KEY[meta.sheet]]
    return PipeGeometry(ra, wall), dict(inner_radius_cm=ra, wall_cm=wall, label=S1_KEY[meta.sheet],
                                        source="Haupert et al. 2023 SI Table S1 (measured)")


def soak_mass_near(ens, truth, factor=1.5):
    wp = ens.weights().sum(axis=1)
    T = ens.phys[:, 2]
    return float(wp[(T >= truth / factor) & (T <= truth * factor)].sum())


def prior_soak_mass_near(prior, truth, factor=1.5):
    lo, hi = np.log(prior.T_exp_days)
    a, b = np.log(max(truth / factor, prior.T_exp_days[0])), np.log(min(truth * factor, prior.T_exp_days[1]))
    return float(max(b - a, 0) / (hi - lo))


def log_width(s):
    return float(np.log(s["quantiles"][0.95] / s["quantiles"][0.05]))


def field_chain(truth: dict, tests, n_cells=40):
    """Independent hidden-truth simulation (expm solver, 40 cells; inference uses 30 cells + eigen)."""
    m = WallModel(GEOM_FIELD, cm2s_to_cm2day(truth["D_cm2_s"]), truth["K"], n_cells=n_cells, grid_stretch=1.5)
    s = PipeState(m)
    (s.expose if truth["exposure_mode"] == "held" else s.expose_batch)(truth["C_exp_ug_L"], truth["T_exp_days"])
    s.flush()
    t, out = 0.0, []
    for x in tests:
        s.stagnate(x.t_start - t)
        s.flush()
        s.stagnate(x.tau)
        out.append(s.Cw)
        t = x.t_sample
    return out


def lab_rows(prefix, days, vals, tests, role):
    rows = [dict(test_id=f"{prefix}_d00", t_start_days="", tau_days="", value_ug_per_L_or_pct=vals[0],
                 nondetect=False, detection_limit=LAB_DL_PCT, source="REAL-LAB",
                 note=f"{prefix} day 0 = soak water at end of soak; unit % of C0 (C/C0 x 100); {role(0)}")]
    for t, d, v in zip(tests, days[1:], vals[1:]):
        rows.append(dict(test_id=f"{prefix}_d{d:02d}", t_start_days=r(t.t_start), tau_days=r(t.tau),
                         value_ug_per_L_or_pct=v, nondetect=False, detection_limit=LAB_DL_PCT, source="REAL-LAB",
                         note=f"{prefix} extraction day {d} after {r(t.tau)} d stagnation; unit % of C0; {role(d)}"))
    return rows


# ---------------------------------------------------------------------------- scenario 1
def run_persistent_rebound(book) -> tuple[dict, list, dict]:
    c = CFG["persistent_rebound"]
    t0 = time.perf_counter()
    prior_base = c["prior"]
    curves, rows, geoms = {}, [], {}
    for meta in FIG2:
        days, vals = fig2_series(book, meta.sheet)
        geom, gdesc = fig2_geometry(meta)
        geoms[meta.sheet] = gdesc
        tests = lab_chain_tests(days)
        tmap = dict(zip(days[1:], tests))
        # rebound pairs: each multi-day (weekend) stagnation vs the 1-day extraction just before it
        pairs = []
        for i in range(1, len(days)):
            gap = days[i] - days[i - 1]
            if gap > 1 and i >= 2:
                pairs.append(dict(day_before=days[i - 1], value_before_pct=r(vals[i - 1]),
                                  stagnation_before_days=days[i - 1] - days[i - 2],
                                  day_after=days[i], value_after_pct=r(vals[i]), stagnation_after_days=gap,
                                  ratio_after_over_before=r(vals[i] / vals[i - 1], 4)))
        soak = 7.0 * meta.soak_weeks
        prior = Prior(T_exp_days=(soak, soak), **prior_base)
        ens = build_ensemble(geom, prior, n_phys=c["n_phys"], n_conc=c["n_conc"], seed=c["seed"])
        cal = [d for d in days if d in c["calibration_days"]]
        obs = [(SOAK, vals[0], LAB_DL_PCT)] + [(tmap[d], vals[days.index(d)], LAB_DL_PCT) for d in cal[1:]]
        d = update(ens, obs, SIGMA, executed=tests)
        held = []
        observed = {o[0] for o in obs}
        for dd, v, t in zip(days[1:], vals[1:], tests):
            if dd in cal:
                continue
            extra = [x for x in tests if x.t_sample < t.t_sample and x not in observed]
            s = predictive_summary(ens, t, extra_schedule=extra)
            held.append(dict(day=dd, stagnation_days=r(t.tau), measured_pct=r(v), pred=summ(s),
                             inside_90=bool(s["quantiles"][0.05] <= v <= s["quantiles"][0.95]),
                             log_error_median=r(np.log(s["quantiles"][0.5] / v), 4),
                             post_weekend=bool(t.tau > 1)))
        pw = [h for h in held if h["post_weekend"]]
        curves[meta.sheet] = dict(
            pipe=f"{meta.material} {meta.size} ({meta.source})", true_soak_days=soak, geometry=gdesc,
            rebound_pairs=pairs, diagnostics=diag(d), marginals=marg(ens), held_out=held,
            coverage90_all=r(np.mean([h["inside_90"] for h in held]), 4), n_held_out=len(held),
            coverage90_post_weekend=r(np.mean([h["inside_90"] for h in pw]), 4), n_post_weekend=len(pw),
            rms_log_median=r(np.sqrt(np.mean([h["log_error_median"] ** 2 for h in held])), 4))
        role = lambda dd, cal=cal: "calibration (days 0-3)" if dd in cal else "held-out (never used in fit)"
        rows += lab_rows(meta.sheet, days, vals, tests, role)

    # SIMULATED field illustration: held exposure, flush, a 15-min post-flush sample, then a 72-h test.
    f = c["field"]
    pf = StagnationTest(f["post_flush"]["t_start"], f["post_flush"]["tau"])
    st = StagnationTest(f["stagnation_test"]["t_start"], f["stagnation_test"]["tau"])
    truth_vals = field_chain(f["truth"], [pf, st])
    rng = np.random.default_rng(f["noise_seed"])
    y_pf = float(truth_vals[0] * np.exp(SIGMA * rng.standard_normal()))
    ens = build_ensemble(GEOM_FIELD, Prior(**f["prior"]), n_phys=f["n_phys"], n_conc=f["n_conc"], seed=f["seed"])
    df = update(ens, [(pf, y_pf, FIELD_DL)], SIGMA)
    sf = predictive_summary(ens, st, threshold=MCL)
    field = dict(truth=f["truth"], label="SIMULATED (hidden truth chosen by us; solver output, not a measurement)",
                 post_flush_test=test_dict(pf), stagnation_test=test_dict(st),
                 truth_post_flush_ug_L=r(truth_vals[0]), observed_post_flush_ug_L=r(y_pf),
                 truth_72h_ug_L=r(truth_vals[1]), ratio_truth_72h_over_post_flush=r(truth_vals[1] / truth_vals[0], 4),
                 forecast_72h_from_post_flush_only=summ(sf), diagnostics=diag(df),
                 truth_inside_90=bool(sf["quantiles"][0.05] <= truth_vals[1] <= sf["quantiles"][0.95]))
    rows.append(dict(test_id="field_postflush", t_start_days=r(pf.t_start), tau_days=r(pf.tau),
                     value_ug_per_L_or_pct=r(y_pf), nondetect=y_pf < FIELD_DL, detection_limit=FIELD_DL,
                     source="SIMULATED", note="ug/L; 15-min first draw after flush on day 2; hidden truth + "
                                              "lognormal noise (sigma 0.15)"))

    out = dict(featured=c["featured"], featured_rule=c["featured_rule"], curves=curves, field_illustration=field,
               runtime_s=r(time.perf_counter() - t0, 3))
    inputs = dict(scenario="persistent_rebound", units="lab values: % of initial soak concentration (C/C0 x 100); "
                                                        "field values: ug/L; times: days",
                  data_source=f"REAL-LAB: EPA dataset doi:{DATASET_DOI} (bz_pipe_data.xlsx, sheets Fig2a-d), "
                              f"paper doi:{PAPER_DOI}",
                  geometry=geoms, field_geometry=GEOM_FIELD_SRC, sigma=SIGMA,
                  sigma_source="ASSUMPTION ~ Fig1 measured-vs-model log residual SD 0.142",
                  detection_limit_lab_pct=LAB_DL_PCT,
                  detection_limit_lab_source="ASSUMPTION from metal-control extracts < 0.24 mg/L / C0 ~268 mg/L",
                  detection_limit_field_ug_L=FIELD_DL, detection_limit_field_source="ASSUMPTION",
                  prior={k: v for k, v in c.items() if k not in ("field",)} | {
                      "T_exp_days": "fixed at each curve's known soak (lab protocol known)"},
                  field_illustration=f, exposure_mode="batch (lab soak) for REAL-LAB; held for SIMULATED field",
                  candidate_tests="none (forecast only)", budget=0)
    return out, rows, inputs


# ---------------------------------------------------------------------------- scenario 2
def _ambiguous_one(book, meta, c) -> tuple[dict, dict]:
    days, vals = fig2_series(book, meta.sheet)
    geom, gdesc = fig2_geometry(meta)
    tests = lab_chain_tests(days)
    vmap = dict(zip(tests, vals[1:]))
    tday = dict(zip(tests, days[1:]))
    true_soak = 7.0 * meta.soak_weeks
    prior = Prior(**c["prior"])
    ens = build_ensemble(geom, prior, n_phys=c["n_phys"], n_conc=c["n_conc"], seed=c["seed"])
    ncal = len(c["calibration_days"]) - 1
    obs0 = [(SOAK, vals[0], LAB_DL_PCT)] + [(t, vmap[t], LAB_DL_PCT) for t in tests[:ncal]]
    query = tests[-1]
    q_meas = vals[-1]
    cands = [t for t in tests[ncal:-1]]

    def fc(observed):
        extra = [t for t in tests[:-1] if t not in observed]
        return predictive_summary(ens, query, extra_schedule=extra)

    d0 = update(ens, obs0, SIGMA, executed=tests)
    s0 = fc([o[0] for o in obs0])
    marg0 = marg(ens)
    near0 = soak_mass_near(ens, true_soak)

    # distinct high-weight histories: best-weighted scenario inside each soak bin
    w = ens.weights()
    Ufull = ens.unit_predict([SOAK] + tests)  # (P, 1+len(tests)) full lab chain
    cal_idx = list(range(ncal + 1))
    y_cal = np.log(np.array(vals[:ncal + 1]))
    hist = []
    wmax = w.max()
    for lo, hi in c["soak_bins"]:
        mask = (ens.phys[:, 2] >= lo) & (ens.phys[:, 2] < hi)
        if not mask.any():
            continue
        wm = np.where(mask[:, None], w, -1.0)
        p, cc = np.unravel_index(np.argmax(wm), w.shape)
        pred = Ufull[p] * ens.conc[cc]
        chi2_cal = float(np.sum(((y_cal - np.log(pred[cal_idx])) / max(SIGMA, d0.sigma_used)) ** 2))
        hist.append(dict(soak_bin_days=[lo, hi], soak_days=r(ens.phys[p, 2], 4), D_cm2_s=r(ens.phys[p, 0], 4),
                         K=r(ens.phys[p, 1], 4), C0_pct=r(ens.conc[cc], 4),
                         weight_relative_to_best=r(w[p, cc] / wmax, 4), chi2_days0_3=r(chi2_cal, 4),
                         fit_days0_3_pct=[r(x, 4) for x in pred[cal_idx]],
                         forecast_day27_pct=r(pred[-1], 4),
                         bin_posterior_mass=r(w[mask].sum(), 4)))
    plan_des = Designer(ens, query, SIGMA, LAB_DL_PCT, fixed_schedule=tests,
                        **{k: v for k, v in c["designer"].items() if k != "budget"})
    plan = plan_des.greedy(cands, budget=c["designer"]["budget"], now=tests[ncal - 1].t_sample)
    scores = sorted(((tday[t], v, plan.candidate_eig_bits.get(t)) for t, v in plan.candidate_scores.items()),
                    key=lambda z: -z[1])
    rand = baseline_random(cands, c["designer"]["budget"], now=tests[ncal - 1].t_sample, seed=c["random_seed"])
    maxvar = baseline_max_variance(plan_des, cands, c["designer"]["budget"], now=tests[ncal - 1].t_sample)
    strategies = {"optimizer": plan.tests, "sequential_next_two": cands[:c["designer"]["budget"]],
                  "random": rand, "max_predictive_variance": maxvar}
    after = {}
    for name, picks in strategies.items():
        obs = obs0 + [(t, vmap[t], LAB_DL_PCT) for t in picks]
        dd = update(ens, obs, SIGMA, executed=tests)
        s = fc([o[0] for o in obs])
        after[name] = dict(
            picks_days=[tday[t] for t in picks], picks_stagnation_days=[r(t.tau) for t in picks],
            revealed_measured_pct=[r(vmap[t]) for t in picks], diagnostics=diag(dd), forecast_day27=summ(s),
            forecast_log_width_90=r(log_width(s), 4),
            day27_measured_inside_90=bool(s["quantiles"][0.05] <= q_meas <= s["quantiles"][0.95]),
            day27_log_error_median=r(np.log(s["quantiles"][0.5] / q_meas), 4),
            soak_marginal=marg(ens)["T_exp_days"], soak_mass_within_1p5x_truth=r(soak_mass_near(ens, true_soak), 4),
            marginals=marg(ens))
    res = dict(pipe=f"{meta.material} {meta.size} ({meta.source})", geometry=gdesc, true_soak_days=true_soak,
               prior_soak_mass_within_1p5x_truth=r(prior_soak_mass_near(prior, true_soak), 4),
               before=dict(diagnostics=diag(d0), forecast_day27=summ(s0), forecast_log_width_90=r(log_width(s0), 4),
                           day27_measured_inside_90=bool(s0["quantiles"][0.05] <= q_meas <= s0["quantiles"][0.95]),
                           marginals=marg0, soak_mass_within_1p5x_truth=r(near0, 4)),
               day27_measured_pct=r(q_meas), distinct_histories=hist,
               plan=dict(objective=plan.objective, budget=plan.budget, unspent=r(plan.unspent),
                         stop_reason=plan.stop_reason, prior_objective=r(plan.prior_objective, 4),
                         steps=[dict(day=tday[s.test], stagnation_days=r(s.test.tau), **test_dict(s.test),
                                     expected_objective=r(s.expected_objective, 4), reduction=r(s.reduction, 4),
                                     eig_bits=r(s.eig_bits, 4)) for s in plan.steps],
                         first_step_candidate_scores=[dict(day=a, reduction=r(b, 4), eig_bits=r(e, 4))
                                                      for a, b, e in scores]),
               after_reveal=after)
    role = lambda dd: ("calibration (days 0-3)" if dd <= 3 else
                       "QoI: day-27 value (forecast target, revealed only for scoring)" if dd == 27 else
                       "held-out; revealed only if a strategy picks it")
    return res, dict(rows=lab_rows(meta.sheet, days, vals, tests, role), geometry=gdesc)


def run_ambiguous_histories(book) -> tuple[dict, list, dict]:
    c = CFG["ambiguous_histories"]
    t0 = time.perf_counter()
    curves, rows, geoms = {}, [], {}
    for meta in FIG2:
        res, extra = _ambiguous_one(book, meta, c)
        curves[meta.sheet] = res
        rows += extra["rows"]
        geoms[meta.sheet] = extra["geometry"]
    featured = max(curves, key=lambda k: curves[k]["before"]["forecast_log_width_90"])
    out = dict(featured=featured, featured_rule=c["featured_rule"], curves=curves,
               runtime_s=r(time.perf_counter() - t0, 3),
               note="Single retrospective lab cases per curve; NOT a benchmark (see results/benchmark.md).")
    inputs = dict(scenario="ambiguous_histories",
                  units="% of initial soak concentration (C/C0 x 100); times in days; C0_pct is the inferred "
                        "initial soak concentration in the same % units",
                  data_source=f"REAL-LAB: EPA dataset doi:{DATASET_DOI}, sheets Fig2a-d", geometry=geoms,
                  sigma=SIGMA, detection_limit_pct=LAB_DL_PCT, detection_limit_source="ASSUMPTION",
                  prior=c["prior"], prior_note="ASSUMPTION: soak 3-60 d log-uniform, C0 30-300 % log-uniform "
                                               "(C0 unknown, as in the field), D log-uniform, K uniform",
                  calibration_days=c["calibration_days"], n_phys=c["n_phys"], n_conc=c["n_conc"], seed=c["seed"],
                  designer=c["designer"], budget=c["designer"]["budget"],
                  candidate_tests="every lab extraction after day 3 and before day 27 (the changeouts happen "
                                  "regardless; the choice is which extracts to analyse)",
                  query="day-27 extraction (after a 3-day weekend stagnation)", featured_rule=c["featured_rule"])
    return out, rows, inputs


# ---------------------------------------------------------------------------- scenario 3
def _nd_case(c, truth_C, prior_kw, obs_tests, rng_seed):
    truth = dict(c["truth"], C_exp_ug_L=truth_C)
    tv = field_chain(truth, obs_tests) if truth_C > 0 else [0.0] * len(obs_tests)
    rng = np.random.default_rng(rng_seed)
    y = [float(v * np.exp(SIGMA * rng.standard_normal())) for v in tv]
    obs = [(t, (v if v >= FIELD_DL else None), FIELD_DL) for t, v in zip(obs_tests, y)]
    ens = build_ensemble(GEOM_FIELD, Prior(**prior_kw), n_phys=c["n_phys"], n_conc=c["n_conc"], seed=c["seed"])
    d = update(ens, obs, SIGMA)
    return ens, d, tv, y, obs


def run_repeated_nondetects() -> tuple[dict, list, dict]:
    c = CFG["repeated_nondetects"]
    t0 = time.perf_counter()
    obs_tests = [StagnationTest(a, b) for a, b in c["observed_tests"]]
    query = StagnationTest(*c["query"])
    now = obs_tests[-1].t_sample
    cands = [StagnationTest(s, tau) for s in c["candidate_starts"] for tau in c["candidate_taus"]
             if s + tau <= c["horizon"] + 1e-9]
    cases, rows = {}, []
    for name, truth_C, prior_kw in (
            ("modest_exposure", c["truth"]["C_exp_ug_L"], c["prior"]),
            ("clean_pipe", 0.0, c["prior"]),
            ("clean_pipe_legacy_prior_floor10", 0.0, dict(c["prior"], C_exp=(c["legacy_prior_C_floor"], 1.0e5)))):
        ens, d, tv, y, obs = _nd_case(c, truth_C, prior_kw, obs_tests, c["noise_seed"])
        s = predictive_summary(ens, query, threshold=MCL)
        s7 = predictive_summary(ens, StagnationTest(query.t_start, 7.0), threshold=MCL)
        s1 = predictive_summary(ens, StagnationTest(query.t_start, 1 / 96), threshold=MCL)
        truth_q = field_chain(dict(c["truth"], C_exp_ug_L=truth_C), obs_tests + [query])[-1] if truth_C > 0 else 0.0
        case = dict(truth_C_exp_ug_L=truth_C, prior_C_exp=list(prior_kw["C_exp"]),
                    truth_values_ug_L=[r(v) for v in tv], observed_ug_L=[r(v) for v in y],
                    reported=["ND" if o[1] is None else r(o[1]) for o in obs],
                    all_nondetect=all(o[1] is None for o in obs), diagnostics=diag(d), marginals=marg(ens),
                    forecast_query_72h=summ(s), forecast_7d_same_start=summ(s7), forecast_15min_same_start=summ(s1),
                    truth_query_72h_ug_L=r(truth_q))
        if name != "clean_pipe_legacy_prior_floor10":
            dz = Designer(ens, query, SIGMA, FIELD_DL,
                          **{k: v for k, v in c["designer"].items() if k != "budget"})
            plan = dz.greedy(cands, budget=c["designer"]["budget"], now=now)
            ranked = sorted(plan.candidate_scores.items(), key=lambda kv: -kv[1])
            by_tau = {}
            for t, v in plan.candidate_scores.items():
                key = f"{t.tau * 24:g}h"
                by_tau[key] = max(by_tau.get(key, -np.inf), v)
            case["plan"] = dict(objective=plan.objective, threshold=MCL, budget=plan.budget,
                                unspent=r(plan.unspent), stop_reason=plan.stop_reason,
                                prior_objective_bits=r(plan.prior_objective, 4),
                                steps=[dict(**test_dict(s_.test), stagnation_hours=r(s_.test.tau * 24),
                                            reduction_bits=r(s_.reduction, 4), eig_bits=r(s_.eig_bits, 4))
                                       for s_ in plan.steps],
                                top5=[dict(**test_dict(t), stagnation_hours=r(t.tau * 24), reduction_bits=r(v, 4),
                                           eig_bits=r(plan.candidate_eig_bits[t], 4)) for t, v in ranked[:5]],
                                best_reduction_by_stagnation=[{"stagnation": k, "reduction_bits": r(v, 4)}
                                                              for k, v in by_tau.items()])
            case["recommends_longer_stagnation"] = bool(plan.steps) and all(
                s_.test.tau > obs_tests[-1].tau + 1e-9 for s_ in plan.steps)
        cases[name] = case
        if name != "clean_pipe_legacy_prior_floor10":
            for k, (t, v, o) in enumerate(zip(obs_tests, y, obs)):
                rows.append(dict(test_id=f"{name}_t{k + 1}", t_start_days=r(t.t_start), tau_days=r(t.tau),
                                 value_ug_per_L_or_pct="" if o[1] is None else r(v), nondetect=o[1] is None,
                                 detection_limit=FIELD_DL, source="SIMULATED",
                                 note=f"ug/L; 15-min first draw after flush; hidden truth C_exp={truth_C:g} ug/L "
                                      f"held {c['truth']['T_exp_days']:g} d; simulated value {r(v, 3)} "
                                      f"{'censored as ND' if o[1] is None else 'detected'}"))
    out = dict(label="SIMULATED field scenario (hidden truths chosen by us; no measurement)", cases=cases,
               query=test_dict(query), candidates=[test_dict(t) for t in cands],
               runtime_s=r(time.perf_counter() - t0, 3))
    inputs = dict(scenario="repeated_nondetects", units="ug/L; days", geometry=GEOM_FIELD_SRC, sigma=SIGMA,
                  detection_limit_ug_L=FIELD_DL, detection_limit_source="ASSUMPTION (no source states one)",
                  threshold_ug_L=MCL, threshold_source="federal benzene MCL 5 ug/L (regulatory value)",
                  hidden_truth=c["truth"], hidden_truth_label="SIMULATED", observed_tests=c["observed_tests"],
                  query=c["query"], prior=c["prior"], legacy_prior_C_floor=c["legacy_prior_C_floor"],
                  candidate_tests=[test_dict(t) for t in cands], budget=c["designer"]["budget"],
                  designer=c["designer"], n_phys=c["n_phys"], n_conc=c["n_conc"], seed=c["seed"],
                  noise_seed=c["noise_seed"])
    return out, rows, inputs


# ---------------------------------------------------------------------------- scenario 4
def twin_chain(T, D, K=24.0, cadence=7.0, late=57.0, n=40, bc="sink", first_tau=3.0, late_tau=3.0):
    """Per-unit-concentration (sample 1, late sample) for a held exposure of T days.

    Logic copied from the lead's independent check: flush at day 0, stagnate 3 d -> sample 1, flush at day 3;
    flush every `cadence` days while t + cadence < late (stagnant between); flush at `late`, stagnate 3 d.
    """
    m = WallModel(GEOM_FIELD, cm2s_to_cm2day(D), K, n_cells=n, grid_stretch=1.5, outer_bc=bc)
    st = PipeState(m)
    st.expose(1.0, T)
    st.flush()
    st.stagnate(first_tau)
    y1 = st.Cw
    st.flush()
    t = first_tau
    if cadence:
        while t + cadence < late:
            st.stagnate(cadence)
            st.flush()
            t += cadence
    st.stagnate(late - t)
    st.flush()
    st.stagnate(late_tau)
    return y1, st.Cw


def twin_pair(c, D=None, cadence="cfg"):
    D = c["D_cm2_s"] if D is None else D
    cad = c["cadence_days"] if cadence == "cfg" else cadence
    kw = dict(D=D, K=c["K"], cadence=cad, late=c["late_start"], n=c["n_cells"], bc=c["outer_bc"],
              first_tau=c["first_tau"], late_tau=c["late_tau"])
    a1, a2 = twin_chain(c["T_short"], **kw)
    b1, b2 = twin_chain(c["T_long"], **kw)
    Ca, Cb = c["sample1_ug_L"] / a1, c["sample1_ug_L"] / b1
    return dict(C_short_ug_L=Ca, C_long_ug_L=Cb, late_short_ug_L=a2 * Ca, late_long_ug_L=b2 * Cb,
                ratio_long_over_short=(b2 * Cb) / (a2 * Ca))


def twin_truth_values(c, T, C, tests):
    """Hidden-truth values of a schedule of tests (independent 40-cell expm solver)."""
    return field_chain(dict(D_cm2_s=c["D_cm2_s"], K=c["K"], C_exp_ug_L=C, T_exp_days=T, exposure_mode="held"),
                       tests, n_cells=c["n_cells"])


def run_twin_pipes() -> tuple[dict, list, dict]:
    c = CFG["twin_pipes"]
    t0 = time.perf_counter()
    base = twin_pair(c)
    sens = []
    for D in c["sensitivity_D"]:
        for cad in c["sensitivity_cadence"]:
            tp = twin_pair(c, D=D, cadence=cad)
            sens.append(dict(D_cm2_s=D, cadence_days=cad, **{k: r(v, 4) for k, v in tp.items()}))
    ratios = [x["ratio_long_over_short"] for x in sens]
    # the same operational schedule as StagnationTests (only test 1 is analysed)
    t1 = StagnationTest(0.0, c["first_tau"])
    cycles, t = [], c["first_tau"]
    while t + c["cadence_days"] < c["late_start"]:
        cycles.append(StagnationTest(t, c["cadence_days"]))
        t += c["cadence_days"]
    cycles.append(StagnationTest(t, c["late_start"] - t))
    query = StagnationTest(c["late_start"], c["late_tau"])
    # cross-check: engine-schedule truth chain reproduces the twin numbers
    chk = {name: twin_truth_values(c, T, C, [t1] + cycles + [query])
           for name, T, C in (("short", c["T_short"], base["C_short_ug_L"]),
                              ("long", c["T_long"], base["C_long_ug_L"]))}
    ens = build_ensemble(GEOM_FIELD, Prior(), n_phys=c["n_phys"], n_conc=c["n_conc"], seed=c["seed"])
    obs = [(t1, c["sample1_ug_L"], FIELD_DL)]
    d = update(ens, obs, SIGMA, executed=cycles)
    s = predictive_summary(ens, query, threshold=MCL, extra_schedule=cycles)
    lo, hi = s["quantiles"][0.05], s["quantiles"][0.95]
    spans = bool(lo <= base["late_short_ug_L"] and base["late_long_ug_L"] <= hi)
    # weight on short vs long exposures
    wp = ens.weights().sum(axis=1)
    T = ens.phys[:, 2]
    mass_short, mass_long = float(wp[T < 3].sum()), float(wp[T > 30].sum())
    marg0 = marg(ens)
    # Designer: which weekly first draw to analyse (the flushes happen regardless)
    fixed = [t1] + cycles
    plans = {}
    for obj in ("qoi_var", "history_var"):
        des = Designer(ens, query, SIGMA, FIELD_DL, objective=obj, fixed_schedule=fixed, **c["designer"])
        pl = des.greedy(cycles, budget=c["budget"], now=c["first_tau"])
        ranked = sorted(pl.candidate_scores.items(), key=lambda kv: -kv[1])
        plans[obj] = dict(steps=[dict(**test_dict(x.test), reduction=r(x.reduction, 4), eig_bits=r(x.eig_bits, 4))
                                 for x in pl.steps], prior_objective=r(pl.prior_objective, 4),
                          unspent=r(pl.unspent), stop_reason=pl.stop_reason,
                          top3=[dict(**test_dict(x), reduction=r(v, 4)) for x, v in ranked[:3]],
                          worst=dict(**test_dict(ranked[-1][0]), reduction=r(ranked[-1][1], 4)))
    # reveal: each twin's own (simulated) value of the qoi_var pick, then update and forecast
    pick = plans["qoi_var"]["steps"][0] if plans["qoi_var"]["steps"] else None
    reveal = {}
    if pick:
        pt = next(x for x in cycles if abs(x.t_start - pick["t_start_days"]) < 1e-9)
        k = ([t1] + cycles).index(pt)
        for name in ("short", "long"):
            v = chk[name][k]
            dd = update(ens, obs + [(pt, v, FIELD_DL)], SIGMA, executed=cycles)
            ss = predictive_summary(ens, query, threshold=MCL, extra_schedule=[x for x in cycles if x != pt])
            truth_late = base[f"late_{name}_ug_L"]
            reveal[name] = dict(revealed_value_ug_L=r(v), note="SIMULATED noise-free value of this twin",
                                forecast_late=summ(ss), truth_late_ug_L=r(truth_late),
                                truth_inside_90=bool(ss["quantiles"][0.05] <= truth_late <= ss["quantiles"][0.95]),
                                diagnostics=diag(dd), T_exp_marginal=marg(ens)["T_exp_days"])
    out = dict(label="SIMULATED (two hidden histories chosen by us; solver outputs, not measurements)",
               twins={k: r(v, 5) for k, v in base.items()},
               engine_schedule_check=dict(sample1_short=r(chk["short"][0], 5), sample1_long=r(chk["long"][0], 5),
                                          late_short=r(chk["short"][-1], 5), late_long=r(chk["long"][-1], 5)),
               sensitivity=sens, sensitivity_ratio_range=[r(min(ratios), 4), r(max(ratios), 4)],
               schedule=dict(analysed=test_dict(t1), flush_cycles=[test_dict(x) for x in cycles],
                             query=test_dict(query)),
               engine=dict(prior="default Prior() (held exposure; C_exp 0.01-1e5 ug/L; T_exp 1-60 d)",
                           diagnostics=diag(d), forecast_late=summ(s), interval_spans_both_twins=spans,
                           posterior_mass_T_below_3d=r(mass_short, 4), posterior_mass_T_above_30d=r(mass_long, 4),
                           marginals=marg0, plans=plans, reveal_pick=pick, reveal=reveal),
               runtime_s=r(time.perf_counter() - t0, 3))
    rows = [dict(test_id=f"twin_{name}_sample1", t_start_days=0.0, tau_days=c["first_tau"],
                 value_ug_per_L_or_pct=c["sample1_ug_L"], nondetect=False, detection_limit=FIELD_DL,
                 source="SIMULATED", note=f"ug/L; twin {name}: held {T:g} d at {base[f'C_{name}_ug_L']:.4g} ug/L "
                                          "(solved so sample 1 = 50 ug/L); the one analysed sample")
            for name, T in (("short", c["T_short"]), ("long", c["T_long"]))]
    rows += [dict(test_id=f"twin_{name}_late", t_start_days=query.t_start, tau_days=query.tau,
                  value_ug_per_L_or_pct=r(base[f"late_{name}_ug_L"], 5), nondetect=False, detection_limit=FIELD_DL,
                  source="SIMULATED", note="ug/L; hidden-truth day-57 72-h first draw (NOT given to the engine)")
             for name in ("short", "long")]
    inputs = dict(scenario="twin_pipes", units="ug/L; days", geometry=GEOM_FIELD_SRC,
                  physics=dict(D_cm2_s=c["D_cm2_s"], K=c["K"], n_cells=c["n_cells"], grid_stretch=1.5,
                               outer_bc=c["outer_bc"], label="ASSUMPTION: D = Table 1 pooled mean, K = 24"),
                  histories=dict(short=dict(T_exp_days=c["T_short"], mode="held"),
                                 long=dict(T_exp_days=c["T_long"], mode="held"),
                                 rule="exposure concentration solved so the first 72-h sample = 50 ug/L"),
                  schedule="flush day 0; 72-h stagnation -> sample 1; flush day 3; weekly flushes (stagnant "
                           "between); flush day 57; 72-h stagnation -> late sample",
                  sigma=SIGMA, detection_limit_ug_L=FIELD_DL, threshold_ug_L=MCL, engine_prior="default Prior()",
                  candidate_tests="analyse the first draw of one weekly flush cycle (flushes happen regardless)",
                  budget=c["budget"], config=c)
    return out, rows, inputs


# ---------------------------------------------------------------------------- outputs
CSV_COLS = ["test_id", "t_start_days", "tau_days", "value_ug_per_L_or_pct", "nondetect", "detection_limit",
            "source", "note"]


def write_scenario_files(name, rows, inputs):
    d = DEMO_DIR / name
    d.mkdir(parents=True, exist_ok=True)
    (d / "inputs.json").write_text(json.dumps(inputs, indent=2, default=str) + "\n")
    with open(d / "observations.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=CSV_COLS)
        w.writeheader()
        for row in rows:
            w.writerow(row)


def engine_commit() -> str:
    """Commit of the engine code these outputs came from (src/ must be unmodified)."""
    import subprocess
    try:
        h = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=REPO, capture_output=True, text=True,
                           check=True).stdout.strip()
        dirty = subprocess.run(["git", "status", "--porcelain", "--", "src"], cwd=REPO, capture_output=True,
                               text=True).stdout.strip()
        return h + ("+dirty-src" if dirty else "")
    except Exception:
        return "unknown"


def run_all() -> tuple[dict, dict]:
    book = load_workbook()
    t0 = time.perf_counter()
    s1, rows1, in1 = run_persistent_rebound(book)
    s2, rows2, in2 = run_ambiguous_histories(book)
    s3, rows3, in3 = run_repeated_nondetects()
    s4, rows4, in4 = run_twin_pipes()
    res = dict(generated_by="scripts/demo_scenarios.py", engine_commit=engine_commit(), safety_note=SAFETY_NOTE,
               labels=dict(REAL_LAB="EPA lab measurement or engine output computed from it",
                           SIMULATED="physics-solver output from a hidden truth we chose",
                           ASSUMPTION="modelling choice / unstated value"),
               persistent_rebound=s1, ambiguous_histories=s2, repeated_nondetects=s3, twin_pipes=s4,
               total_runtime_s=r(time.perf_counter() - t0, 3))
    files = {"persistent_rebound": (rows1, in1), "ambiguous_histories": (rows2, in2),
             "repeated_nondetects": (rows3, in3), "twin_pipes": (rows4, in4)}
    return res, files


def f2(x, n=3):
    return f"{x:.{n}g}"


def render_md(res: dict, prev: dict | None = None) -> str:
    s1, s2, s3 = res["persistent_rebound"], res["ambiguous_histories"], res["repeated_nondetects"]
    L = ["# PIPEMEMORY demonstration scenarios", "",
         f"Generated by `scripts/demo_scenarios.py` (fixed seeds) on engine commit `{res['engine_commit']}`; inputs in `data/demo/<scenario>/`; every "
         "number below is copied from `results/demo_scenarios.json`. Labels: **REAL-LAB** = EPA lab measurement "
         "(doi:10.23719/1528322) or our engine's output computed from it (retrospective lab analysis, not field "
         "validation); **SIMULATED** = solver output from a hidden truth we chose; **ASSUMPTION** = modelling "
         "choice.", "", f"> {res['safety_note']}", ""]

    # ---- 1
    fc = s1["curves"][s1["featured"]]
    pairs = fc["rebound_pairs"]
    L += ["## 1. persistent_rebound (REAL-LAB, featured " + s1["featured"] + ")", "",
          f"Featured curve rule: {s1['featured_rule']}. Model: soak duration known ({fc['true_soak_days']:g} d), "
          "C0, D, K unknown; fitted on days 0-3 only (soak water + 3 daily extractions); every later point "
          "is a held-out prediction.", "", "**What the video can say**", ""]
    big = max(pairs, key=lambda p: p["ratio_after_over_before"])
    hw = [h for h in fc["held_out"] if h["post_weekend"]]
    L += [f"- REAL-LAB: in {s1['featured']} ({fc['pipe']}, 8-week soak) the day-{big['day_before']} extraction "
          f"(after a 1-day stagnation) read {f2(big['value_before_pct'])} % of C0; after the "
          f"{big['stagnation_after_days']}-day weekend stagnation the day-{big['day_after']} extraction read "
          f"{f2(big['value_after_pct'])} % ({f2(big['ratio_after_over_before'])}x higher). Every weekend in this "
          "curve rebounds: ratios " + ", ".join(f"{f2(p['ratio_after_over_before'])}x (day {p['day_after']})"
                                                for p in pairs) + ".",
          f"- REAL-LAB (retrospective): fitted on days 0-3 only, the ensemble's 90% band contains "
          f"{sum(h['inside_90'] for h in hw)}/{len(hw)} post-weekend rebound points and "
          f"{sum(h['inside_90'] for h in fc['held_out'])}/{fc['n_held_out']} held-out points overall "
          f"(RMS log error of the median {f2(fc['rms_log_median'])}).",
          "- SIMULATED field illustration: " + _field_line(s1["field_illustration"]), ""]
    L += ["| day | stagnation (d) | measured % | predicted median % | 90% band | inside |", "|---|---|---|---|---|---|"]
    for h in fc["held_out"]:
        L.append(f"| {h['day']} | {h['stagnation_days']:g} | {f2(h['measured_pct'])} | {f2(h['pred']['q50'])} | "
                 f"{f2(h['pred']['q05'])}-{f2(h['pred']['q95'])} | {'yes' if h['inside_90'] else 'NO'} |")
    L += ["", "All four Fig2 curves, same procedure (REAL-LAB, retrospective):", "",
          "| curve | pipe | rebound ratios (weekend / preceding 1-day) | 90% coverage held-out | post-weekend | RMS log |",
          "|---|---|---|---|---|---|"]
    for k, cv in s1["curves"].items():
        L.append(f"| {k} | {cv['pipe']} | " + ", ".join(f2(p["ratio_after_over_before"]) for p in cv["rebound_pairs"])
                 + f" | {sum(h['inside_90'] for h in cv['held_out'])}/{cv['n_held_out']} | "
                   f"{sum(h['inside_90'] for h in cv['held_out'] if h['post_weekend'])}/{cv['n_post_weekend']} | "
                   f"{f2(cv['rms_log_median'])} |")
    L += ["", "**Caveats**", "",
          "- Lab soak (batch) of ~270-320 mg/L benzene in 63.5 cm segments at 19-22 C; values are % of the initial "
          "soak concentration, not field ug/L. Retrospective lab analysis, not field validation.",
          "- The soak duration is treated as known here; scenario 2 removes that. Lab replicates are averaged in "
          "the Fig2 sheets; consecutive extractions are autocorrelated (see results/epa_validation_audit.md).",
          "- The field illustration is a simulation of the same physics; it shows what the model implies, "
          "not what any real pipe did.", ""]

    # ---- 2
    fa = s2["curves"][s2["featured"]]
    opt = fa["after_reveal"]["optimizer"]
    L += [f"## 2. ambiguous_histories (REAL-LAB, featured {s2['featured']})", "",
          f"Featured curve rule ({s2['featured_rule']}). Soak (3-60 d), C0, D and K all unknown; calibrated on "
          f"days 0-3; the Designer chooses which later lab extracts to analyse (budget "
          f"{fa['plan']['budget']:g}) to reduce uncertainty in the day-27 value; the chosen extracts' REAL "
          "measured values are then revealed.", "", "**What the video can say**", ""]
    hist = fa["distinct_histories"]
    L += ["- REAL-LAB data, engine output: the same four measurements (days 0-3) fit histories with soaks of "
          + ", ".join(f"{f2(h['soak_days'])} d (C0 {f2(h['C0_pct'])} %, D {h['D_cm2_s']:.2g} cm2/s, chi2 "
                      f"{f2(h['chi2_days0_3'])})" for h in hist)
          + " about equally well, yet they forecast day-27 values of "
          + ", ".join(f"{f2(h['forecast_day27_pct'])} %" for h in hist)
          + f" (measured: {f2(fa['day27_measured_pct'])} %, true soak {fa['true_soak_days']:g} d).",
          f"- Engine output: the Designer picks extraction day(s) "
          + ", ".join(str(s['day']) for s in fa["plan"]["steps"])
          + f" (stagnation " + ", ".join(f"{s['stagnation_days']:g} d" for s in fa["plan"]["steps"])
          + f"); revealing their REAL measured values ({', '.join(f2(v) for v in opt['revealed_measured_pct'])} %) "
            f"narrows the day-27 90% interval from {f2(fa['before']['forecast_day27']['q05'])}-"
            f"{f2(fa['before']['forecast_day27']['q95'])} % to {f2(opt['forecast_day27']['q05'])}-"
            f"{f2(opt['forecast_day27']['q95'])} % (log-width {f2(fa['before']['forecast_log_width_90'])} -> "
            f"{f2(opt['forecast_log_width_90'])}); measured day-27 {f2(fa['day27_measured_pct'])} % is "
            f"{'inside' if opt['day27_measured_inside_90'] else 'OUTSIDE'} the new interval.",
          f"- Engine output: posterior mass on soaks within 1.5x of the true {fa['true_soak_days']:g} d goes "
          f"{f2(fa['before']['soak_mass_within_1p5x_truth'])} -> {f2(opt['soak_mass_within_1p5x_truth'])} "
          f"(prior {f2(fa['prior_soak_mass_within_1p5x_truth'])}); median soak "
          f"{f2(fa['before']['marginals']['T_exp_days'][1])} -> {f2(opt['marginals']['T_exp_days'][1])} d; "
          f"physics ESS {f2(fa['before']['diagnostics']['ess_phys'])} -> {f2(opt['diagnostics']['ess_phys'])}.",
          ""]
    L += ["All four curves, same procedure (no cherry-picking; featured row chosen by the rule above):", "",
          "| curve | true soak | plan (days) | day-27 90% before | after (optimizer) | log-width before -> after "
          "| soak mass @1.5x: prior / before / after | measured day 27 inside after |",
          "|---|---|---|---|---|---|---|---|"]
    for k, cv in s2["curves"].items():
        o = cv["after_reveal"]["optimizer"]
        b = cv["before"]
        L.append(f"| {k} | {cv['true_soak_days']:g} | {', '.join(str(s['day']) for s in cv['plan']['steps'])} | "
                 f"{f2(b['forecast_day27']['q05'])}-{f2(b['forecast_day27']['q95'])} | "
                 f"{f2(o['forecast_day27']['q05'])}-{f2(o['forecast_day27']['q95'])} | "
                 f"{f2(b['forecast_log_width_90'])} -> {f2(o['forecast_log_width_90'])} | "
                 f"{f2(cv['prior_soak_mass_within_1p5x_truth'])} / {f2(b['soak_mass_within_1p5x_truth'])} / "
                 f"{f2(o['soak_mass_within_1p5x_truth'])} | {'yes' if o['day27_measured_inside_90'] else 'NO'} |")
    L += ["", f"Same budget, other ways of choosing which extracts to analyse ({s2['featured']}; single case, "
              "not a benchmark):", "",
          "| strategy | days analysed | day-27 90% interval | log-width | median log error | measured inside |",
          "|---|---|---|---|---|---|"]
    for name, a in fa["after_reveal"].items():
        L.append(f"| {name} | {', '.join(map(str, a['picks_days']))} | {f2(a['forecast_day27']['q05'])}-"
                 f"{f2(a['forecast_day27']['q95'])} | {f2(a['forecast_log_width_90'])} | "
                 f"{f2(a['day27_log_error_median'])} | {'yes' if a['day27_measured_inside_90'] else 'NO'} |")
    win = {}
    for k, cv in s2["curves"].items():
        ws = {n: a["forecast_log_width_90"] for n, a in cv["after_reveal"].items()}
        win[k] = min(ws, key=ws.get)
    L += ["", "Narrowest day-27 interval after reveal, per curve: "
          + ", ".join(f"{k}: {v}" for k, v in win.items()) + ".", "", "**Caveats**", "",
          "- The Designer picks the last weekend (3-day) extraction before day 27 plus the day before the target's "
          "weekend: the same kind of measurement shortly before the target. A simple max-predictive-variance "
          "heuristic comes close; log-width optimizer vs max-variance per curve: "
          + ", ".join(f"{k} {f2(cv['after_reveal']['optimizer']['forecast_log_width_90'])} vs "
                      f"{f2(cv['after_reveal']['max_predictive_variance']['forecast_log_width_90'])}"
                      for k, cv in s2["curves"].items()) + ".",
          "- Single retrospective lab cases. Strategy comparisons here are illustrations; the controlled "
          "comparison is the simulated benchmark (results/benchmark.md).",
          "- C0 prior 30-300 % of the nominal value and soak prior 3-60 d are ASSUMPTIONS; batch soak, not a "
          "field exposure.", ""]

    # ---- 3
    c3 = s3["cases"]
    m = c3["modest_exposure"]
    cl = c3["clean_pipe"]
    lg = c3["clean_pipe_legacy_prior_floor10"]
    plan = m["plan"]
    L += ["## 3. repeated_nondetects (SIMULATED field)", "",
          f"Hidden truth (SIMULATED): {m['truth_C_exp_ug_L']:g} ug/L held for "
          f"{CFG['repeated_nondetects']['truth']['T_exp_days']:g} d in {GEOM_FIELD_SRC}; three 15-minute "
          f"post-flush first draws on days 2, 4, 7, DL {FIELD_DL} ug/L (ASSUMPTION). Query: a 72-h stagnation "
          "test starting day 14.", "", "**What the video can say**", ""]
    L += [f"- SIMULATED: all three post-flush samples are non-detects (simulated values "
          f"{', '.join(f2(v) for v in m['observed_ug_L'])} ug/L, DL {FIELD_DL}); the engine still gives "
          f"P(72-h test > 5 ug/L) = {f2(m['forecast_query_72h']['p_exceed'])} (90% interval "
          f"{f2(m['forecast_query_72h']['q05'])}-{f2(m['forecast_query_72h']['q95'])} ug/L; hidden truth "
          f"{f2(m['truth_query_72h_ug_L'])} ug/L) and warns: \""
          + next((w for w in m["diagnostics"]["warnings"] if "NOT proof" in w), "(no warning)") + "\"",
          "- SIMULATED, Designer (exceedance objective, budget 1): recommends "
          + (", ".join(f"a {s['stagnation_hours']:g}-h stagnation starting day {s['t_start_days']:g}"
                       for s in plan["steps"]) or "no test")
          + ". Best expected reduction by stagnation length: "
          + ", ".join(f"{b['stagnation']}: {f2(b['reduction_bits'])} bits" for b in plan["best_reduction_by_stagnation"])
          + (". It prefers a longer stagnation than the 15-min samples." if m.get("recommends_longer_stagnation")
             else ". It does NOT prefer a longer stagnation here."),
          f"- SIMULATED clean pipe (truth 0): the same three non-detects give P(72-h > 5 ug/L) = "
          f"{f2(cl['forecast_query_72h']['p_exceed'])} with the current default prior (C_exp floor "
          f"{cl['prior_C_exp'][0]:g} ug/L), mismatch flag {cl['diagnostics']['mismatch']}; the identical "
          f"modest-exposure and clean-pipe data are indistinguishable, which is the point: non-detects bound, "
          "they do not prove absence.", ""]
    L += ["| case | prior C_exp floor | reported | P(72h > 5) | 72-h 90% interval ug/L | mismatch | ESS | warnings |",
          "|---|---|---|---|---|---|---|---|"]
    for k, cs in c3.items():
        L.append(f"| {k} | {cs['prior_C_exp'][0]:g} | {', '.join(map(str, cs['reported']))} | "
                 f"{f2(cs['forecast_query_72h']['p_exceed'])} | {f2(cs['forecast_query_72h']['q05'])}-"
                 f"{f2(cs['forecast_query_72h']['q95'])} | {cs['diagnostics']['mismatch']} | "
                 f"{f2(cs['diagnostics']['ess_phys'])} | {len(cs['diagnostics']['warnings'])} |")
    L += ["", "**Caveats**", "",
          f"- Everything here is SIMULATED. The hidden truth's own 72-h value is {f2(m['truth_query_72h_ug_L'])} "
          "ug/L; the point is the honest uncertainty, not a predicted exceedance.",
          "- P(exceed) after all non-detects is prior-dominated (results/adversarial_engine_findings.md F1). With "
          f"the legacy C_exp floor of {lg['prior_C_exp'][0]:g} ug/L the clean-pipe case gives P = "
          f"{f2(lg['forecast_query_72h']['p_exceed'])} and mismatch = {lg['diagnostics']['mismatch']}"
          + (" (the documented F2 defect fires; the current default floor 0.01 is the fix)." if lg["diagnostics"]["mismatch"]
             else "; the false MODEL MISMATCH (F2) does not fire for these data even with the legacy floor, and "
                  f"does not fire with the current default (clean-pipe mismatch = {cl['diagnostics']['mismatch']}, "
                  f"best chi2 {f2(cl['diagnostics']['best_chi2'])} vs threshold {f2(cl['diagnostics']['chi2_threshold'])}).")
          + " So P(exceed) moves about " + f2(lg['forecast_query_72h']['p_exceed'] / max(cl['forecast_query_72h']['p_exceed'], 1e-12), 2)
          + "x with an assumption about the smallest plausible exposure: quote it as a range, never as a clearance.",
          f"- The Designer's preference is modest: prior decision entropy is {f2(plan['prior_objective_bits'])} bits "
          "(P(exceed) is already small); best expected reductions for 8/24/48/72-h options are "
          + ", ".join(f"{f2(b['reduction_bits'])}" for b in plan["best_reduction_by_stagnation"])
          + " bits. Longer stagnation ranks first, but every option is within a factor of ~1.2 of it.",
          "- Lines with 15-min stagnation and modest exposure, stagnant between tests; no flowing network, no "
          "damaged pipe, benzene only.", ""]
    s4 = res["twin_pipes"]
    tw, en = s4["twins"], s4["engine"]
    fl = en["forecast_late"]
    pq = en["plans"]["qoi_var"]["steps"]
    ph = en["plans"]["history_var"]["steps"]
    rv = en["reveal"]
    L += ["## 4. twin_pipes (SIMULATED)", "",
          f"Two hidden histories in {GEOM_FIELD_SRC}, D 2.31e-9 cm2/s, K 24 (ASSUMPTION: Table 1 pooled values), "
          f"sink outer wall, 40 cells. Pipe A: held {CFG['twin_pipes']['T_short']:g} d at "
          f"{f2(tw['C_short_ug_L'], 4)} ug/L; pipe B: held {CFG['twin_pipes']['T_long']:g} d at "
          f"{f2(tw['C_long_ug_L'], 4)} ug/L (concentrations solved so the first 72-h sample is 50 ug/L in both). "
          "Then weekly flushes (stagnant between), flush on day 57, 72-h stagnation, late first draw.", "",
          "**What the video can say**", "",
          f"- SIMULATED: both pipes give the same first 72-h sample, 50 ug/L, but on day 57 a 72-h stagnation "
          f"draw reads {f2(tw['late_short_ug_L'])} ug/L in pipe A and {f2(tw['late_long_ug_L'])} ug/L in pipe B, "
          f"{f2(tw['ratio_long_over_short'])}x apart (one below, one above the 5 ug/L MCL). Across D "
          "{1, 2.31, 4}e-9 cm2/s and flushing cadence {daily, weekly, none} the ratio stays between "
          f"{f2(s4['sensitivity_ratio_range'][0])}x and {f2(s4['sensitivity_ratio_range'][1])}x.",
          f"- Engine output (default prior, the single 50 ug/L sample): day-57 72-h forecast 90% interval "
          f"{f2(fl['q05'])}-{f2(fl['q95'])} ug/L, median {f2(fl['q50'])}, P(>5 ug/L) = {f2(fl['p_exceed'])}; "
          f"exposure duration 90% interval {f2(en['marginals']['T_exp_days'][0])}-"
          f"{f2(en['marginals']['T_exp_days'][2])} d. The interval "
          + ("spans both twins' values." if en["interval_spans_both_twins"] else
             f"contains pipe A's value but NOT pipe B's ({f2(tw['late_long_ug_L'])} ug/L lies above the 95th "
             "percentile): the ensemble keeps both histories, but leans toward intermediate ones."),
          (f"- Engine output: to cut forecast uncertainty the Designer would analyse the first draw of the weekly "
           f"cycle ending day {pq[0]['t_sample_days']:g} ({pq[0]['tau_days']:g}-d stagnation; "
           f"EIG {f2(pq[0]['eig_bits'])} bits); for exposure-history uncertainty it picks the cycle ending day "
           f"{ph[0]['t_sample_days']:g}. Revealing the day-{pq[0]['t_sample_days']:g} draw (SIMULATED, noise-free) gives "
           f"{f2(rv['short']['revealed_value_ug_L'])} ug/L in pipe A vs {f2(rv['long']['revealed_value_ug_L'])} "
           f"in pipe B, and the late forecasts separate: A {f2(rv['short']['forecast_late']['q05'])}-"
           f"{f2(rv['short']['forecast_late']['q95'])} ug/L (P>5 = {f2(rv['short']['forecast_late']['p_exceed'])}), "
           f"B {f2(rv['long']['forecast_late']['q05'])}-{f2(rv['long']['forecast_late']['q95'])} ug/L "
           f"(P>5 = {f2(rv['long']['forecast_late']['p_exceed'])}); both truths inside: "
           f"{rv['short']['truth_inside_90']}/{rv['long']['truth_inside_90']}.") if pq else
          "- Engine output: the Designer recommended no test.", ""]
    L += ["Sensitivity (SIMULATED):", "", "| D cm2/s | flush cadence d | late A ug/L | late B ug/L | ratio |",
          "|---|---|---|---|---|"]
    for x in s4["sensitivity"]:
        L.append(f"| {x['D_cm2_s']:.3g} | {x['cadence_days'] if x['cadence_days'] else 'none'} | "
                 f"{f2(x['late_short_ug_L'])} | {f2(x['late_long_ug_L'])} | {f2(x['ratio_long_over_short'])} |")
    L += ["", "**Caveats**", "",
          "- Entirely SIMULATED with the Haupert et al. stagnant-pipe physics; the twins demonstrate "
          "non-identifiability in the model, not a field observation.",
          "- The forecast-variance pick is the cycle immediately before the target (a close proxy of it); the "
          "history pick is an earlier cycle. Revealed values are noise-free model values; a real lab value "
          "carries ~15% log error.",
          f"- Pipe B's 60-d exposure sits at the prior's upper edge; after the reveal the engine warns: "
          + "; ".join(rv.get("long", {}).get("diagnostics", {}).get("warnings", []) or ["(no warning)"]), ""]
    L += changes_vs_previous(res, prev)
    L += ["## Runtimes", "", f"- persistent_rebound {s1['runtime_s']} s; ambiguous_histories {s2['runtime_s']} s; "
          f"repeated_nondetects {s3['runtime_s']} s; twin_pipes {s4['runtime_s']} s; total {res['total_runtime_s']} s (this machine).", ""]
    return "\n".join(L)


def key_numbers(res: dict) -> dict:
    """Headline outputs used for the 'changed vs previous run' list."""
    k = {}
    for c, cv in res["persistent_rebound"]["curves"].items():
        k[f"S1 {c} held-out 90% coverage"] = f"{sum(h['inside_90'] for h in cv['held_out'])}/{cv['n_held_out']}"
    fi = res["persistent_rebound"]["field_illustration"]["forecast_72h_from_post_flush_only"]
    k["S1 field 72-h 90% interval ug/L"] = f"{f2(fi['q05'])}-{f2(fi['q95'])}"
    k["S1 field P(>5)"] = f2(fi["p_exceed"])
    for c, cv in res["ambiguous_histories"]["curves"].items():
        o = cv["after_reveal"]["optimizer"]
        k[f"S2 {c} plan (days)"] = ", ".join(str(x["day"]) for x in cv["plan"]["steps"])
        k[f"S2 {c} day-27 90% after reveal %"] = f"{f2(o['forecast_day27']['q05'])}-{f2(o['forecast_day27']['q95'])}"
    for n, cs in res["repeated_nondetects"]["cases"].items():
        k[f"S3 {n} P(72h>5)"] = f2(cs["forecast_query_72h"]["p_exceed"])
        k[f"S3 {n} mismatch"] = str(cs["diagnostics"]["mismatch"])
        if "plan" in cs:
            k[f"S3 {n} plan"] = ", ".join(f"{x['stagnation_hours']:g} h from day {x['t_start_days']:g}"
                                         for x in cs["plan"]["steps"]) or "none"
    e = res["twin_pipes"]["engine"]
    k["S4 day-57 90% interval ug/L"] = f"{f2(e['forecast_late']['q05'])}-{f2(e['forecast_late']['q95'])}"
    k["S4 P(>5)"] = f2(e["forecast_late"]["p_exceed"])
    k["S4 interval spans both twins"] = str(e["interval_spans_both_twins"])
    for obj, pl in e["plans"].items():
        k[f"S4 plan ({obj})"] = ", ".join(f"cycle ending day {x['t_sample_days']:g}" for x in pl["steps"]) or "none"
    for n, rv in e["reveal"].items():
        k[f"S4 after reveal, pipe {n} 90% ug/L"] = f"{f2(rv['forecast_late']['q05'])}-{f2(rv['forecast_late']['q95'])}"
    return k


SKIP_DIFF = ("runtime_s", "total_runtime_s", "key_numbers", "previous_run", "engine_commit")


def leaf_diff(a, b, path="") -> list:
    """Paths of leaves that differ between two result trees (runtimes ignored)."""
    if isinstance(a, dict) and isinstance(b, dict):
        out = []
        for k in sorted(set(a) | set(b)):
            if k in SKIP_DIFF:
                continue
            out += leaf_diff(a.get(k), b.get(k), f"{path}/{k}")
        return out
    if isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        return [d for i, (x, y) in enumerate(zip(a, b)) for d in leaf_diff(x, y, f"{path}[{i}]")]
    return [] if a == b else [f"{path}: {a!r} -> {b!r}"]


def changes_vs_previous(res: dict, prev: dict | None) -> list:
    """prev: {'engine_commit', 'key_numbers'} of the last run on a different engine commit."""
    if not prev or not prev.get("key_numbers"):
        return []
    old, new = prev["key_numbers"], key_numbers(res)
    diff = [(k, old.get(k, "-"), v) for k, v in new.items() if old.get(k) != v]
    L = [f"## Changed vs previous run (engine `{prev['engine_commit']}` -> `{res['engine_commit']}`)", ""]
    other = prev.get("other_changes")
    tail = []
    if other is not None:
        tail = [f"- Other output fields that changed (full JSON, runtimes ignored): {other['count']}"
                + (". Examples: " + "; ".join(f"`{x}`" for x in other["examples"]) if other["examples"] else "")
                + ".", ""]
    if not diff:
        return L + ["- No headline number changed (plans, forecast intervals, P(exceed), coverage, mismatch "
                    "flags all identical).", ""] + tail
    L += ["| output | previous | now |", "|---|---|---|"]
    L += [f"| {k} | {a} | {b} |" for k, a, b in diff]
    return L + ["", f"{len(new) - len(diff)} other headline outputs unchanged.", ""] + tail


def _field_line(f):
    p = f["forecast_72h_from_post_flush_only"]
    return (f"a hidden {f['truth']['C_exp_ug_L']:g} ug/L, {f['truth']['T_exp_days']:g}-day held exposure gives a "
            f"15-min post-flush sample of {f2(f['observed_post_flush_ug_L'])} ug/L (below the 5 ug/L MCL) while the "
            f"72-h stagnation test five days later reaches {f2(f['truth_72h_ug_L'])} ug/L "
            f"({f2(f['ratio_truth_72h_over_post_flush'])}x the post-flush truth); from the post-flush sample alone "
            f"the engine forecasts the 72-h value at {f2(p['q05'])}-{f2(p['q95'])} ug/L (90%), "
            f"P(>5 ug/L) = {f2(p['p_exceed'])}.")


def main():
    prev = json.loads(RESULTS_JSON.read_text()) if RESULTS_JSON.exists() else None
    res, files = run_all()
    for name, (rows, inputs) in files.items():
        write_scenario_files(name, rows, inputs)
    if prev and prev.get("engine_commit") == res["engine_commit"]:
        prev_summary = prev.get("previous_run")  # same engine: keep diffing against the last different one
    elif prev:
        ld = leaf_diff(prev, res)
        prev_summary = dict(engine_commit=prev.get("engine_commit", "?"),
                            key_numbers=prev.get("key_numbers") or key_numbers(prev),
                            other_changes=dict(count=len(ld), examples=sorted(set(ld))[:3]))
    else:
        prev_summary = None
    res["key_numbers"] = key_numbers(res)
    res["previous_run"] = prev_summary
    RESULTS_JSON.write_text(json.dumps(res, indent=2) + "\n")
    RESULTS_MD.write_text(render_md(res, prev_summary))
    print(f"wrote {RESULTS_JSON.relative_to(REPO)}, {RESULTS_MD.relative_to(REPO)} and data/demo/* "
          f"in {res['total_runtime_s']} s")


if __name__ == "__main__":
    main()
