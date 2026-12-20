"""How well does the app's opt-in uncertain-wall option handle a wrong wall thickness? (L17 follow-up)

This is NOT the structural mixture study. results/continuous_wall_0.25-3.00.md measured a 7/8-structure
mixture (CONTINUOUS_WALL_STRUCTURES: the 7 default structures plus one member with a log-uniform wall).
This script measures the SINGLE-ENSEMBLE option that Custom investigation offers with "My wall thickness is
uncertain" (`custom_analyze(..., wall_uncertain=True)`):

  fixed_nominal : the app's default ensemble, one model structure (held exposure, outer-wall sink), wall at
                  the nominal value (x1.0), wall_factor_range=None
  uncertain_wall: the same ensemble with the wall drawn log-uniformly over the app's current clamp
                  0.8-1.25 x nominal (build_ensemble(..., wall_factor_range=WALL_UNCERTAINTY_SPAN));
                  the earlier run used 0.25-3.0 x nominal

Method follows scripts/continuous_wall.py: same hidden truths and data (seed 20261214, 30 truths per wall
factor; wall scaled to 0.35, 0.5 or 2.5 x the measured wall, outside the fixed members, plus 1.0 as a
control), the same initial 72-h test plus five evenly spaced 72-h tests over days 3-48, the same day-57 72-h
target and the same forecast metrics. Ensemble size: n_phys=300, n_conc=90 (the app's custom-mode setting;
the L17 study used 60 draws per structure member). **All truths SIMULATED.**

Reported per wall factor and ensemble: 90% forecast coverage, interval width, mean |log error| of the
forecast median, warning flags, effective sample size, and how well the posterior over wall thickness recovers
the true wall (90% wall interval, median wall factor, median absolute log error, wall coverage).
"""
from __future__ import annotations

import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.inference.ensemble import (WALL_LIMIT_TOUCH, WALL_MEDIAN_BAND, WALL_UNCERTAINTY_SPAN, Prior,  # noqa: E402
                                    build_ensemble, update, wall_edge_warning, weighted_quantiles)
from src.optimization.design import baseline_uniform  # noqa: E402
from src.physics.pipe_wall import PipeGeometry  # noqa: E402
from src.validation import benchmark as bm  # noqa: E402

SEED, N_TRUTHS = 20261214, 30
WALL_FACTORS = (0.35, 0.5, 1.0, 2.5)  # relative to the measured wall; 1.0 is the control (nominal wall)
LO, HI = WALL_UNCERTAINTY_SPAN
N_PHYS, N_CONC = 300, 90  # the app's custom-mode ensemble size
TAG = f"{LO:.2f}-{HI:.2f}"
ENSEMBLES = (("fixed_nominal", None), ("uncertain_wall", WALL_UNCERTAINTY_SPAN))


def run(args):
    wall, k = args
    rng = np.random.default_rng([SEED, k, int(round(wall * 100))])
    prior = Prior()  # same prior as the app's Custom investigation (service.FIELD_PRIOR = Prior())
    tr = bm.draw_truth(rng, "in_prior", prior)
    tr = replace(tr, geometry=PipeGeometry(tr.geometry.inner_radius_cm,
                                           tr.geometry.wall_thickness_cm * wall))
    cands = bm.candidate_tests(48.0)
    tests = [bm.INITIAL] + baseline_uniform(cands, 5, bm.WINDOW[0], 48.0, past=[bm.INITIAL])
    chain = bm.truth_chain(tr, tests + bm.EVALS)
    nrng = np.random.default_rng([SEED, k, 99])
    obs = []
    for t in tests:
        y = chain[t] * np.exp(tr.sigma * nrng.standard_normal())
        obs.append((t, None if y < bm.DL else float(y), bm.DL))
    rows = []
    for name, span in ENSEMBLES:
        ens = build_ensemble(bm.GEOM_ASSUMED, prior, n_phys=N_PHYS, n_conc=N_CONC, seed=SEED,
                             wall_factor_range=span)
        d = update(ens, obs, bm.SIGMA)
        m = bm._posterior_metrics(ens, tests, chain)
        w = ens.weights()
        wp = w.sum(axis=1)
        wp = wp / wp.sum()
        q05, q50, q95 = (float(x) for x in weighted_quantiles(ens.wall_factor, wp, (0.05, 0.5, 0.95)))
        edge_warn = wall_edge_warning(q05, q50, q95, LO, HI) if span else None
        rows.append(dict(truth=k, wall=wall, ensemble=name, regime="in_prior",
                         mismatch_flag=d.mismatch,
                         range_flag=edge_warn is not None,
                         any_flag=bool(d.mismatch or edge_warn is not None),
                         ess=float(d.ess),
                         wall_q05=q05, wall_q50=q50, wall_q95=q95,
                         wall_covered90=bool(q05 - 1e-12 <= wall <= q95 + 1e-12),
                         wall_abs_err_log=float(abs(np.log(q50 / wall))),
                         **m))
    return rows


def _edge_flags(q05, q50, q95, touch_band=WALL_LIMIT_TOUCH, median_band=WALL_MEDIAN_BAND):
    return wall_edge_warning(q05, q50, q95, LO, HI, touch_band=touch_band, median_band=median_band) is not None


def _band_counts(df, median_band):
    u = df[df.ensemble == "uncertain_wall"]
    out = {}
    for name, mask in (("nominal", u.wall == 1.0), ("wrong", u.wall != 1.0)):
        s = u[mask]
        flags = [_edge_flags(a, b, c, median_band=median_band)
                 for a, b, c in zip(s.wall_q05, s.wall_q50, s.wall_q95)]
        out[name] = (int(sum(flags)), len(flags))
    return out


def main():
    t0 = time.time()
    out = ROOT / "results"
    rows_path = out / f"wall_uncertainty_option_{TAG}_rows.csv"
    reuse = "--reuse" in sys.argv[1:]
    if reuse and rows_path.exists():
        df = pd.read_csv(rows_path)
        prev = json.loads((out / f"wall_uncertainty_option_{TAG}.json").read_text()) if (out /
                f"wall_uncertainty_option_{TAG}.json").exists() else {}
        rt = float(prev.get("runtime_s", 0.0))
        u = df.ensemble == "uncertain_wall"
        df.loc[u, "range_flag"] = [_edge_flags(a, b, c) for a, b, c in zip(
            df.loc[u, "wall_q05"], df.loc[u, "wall_q50"], df.loc[u, "wall_q95"])]
        df.loc[~u, "range_flag"] = False
        df["range_flag"] = df["range_flag"].astype(bool)
        df["any_flag"] = df["mismatch_flag"].astype(bool) | df["range_flag"]
    else:
        jobs = [(w, k) for w in WALL_FACTORS for k in range(N_TRUTHS)]
        rows = []
        with ProcessPoolExecutor(max_workers=6) as ex:
            for r in ex.map(run, jobs, chunksize=2):
                rows.extend(r)
        df = pd.DataFrame(rows)
        rt = time.time() - t0
    df.to_csv(rows_path, index=False)
    agg = df.groupby(["wall", "ensemble"]).agg(
        n=("truth", "size"), coverage90=("covered90", "mean"), mean_width90_log=("width90_log", "mean"),
        mean_abs_err_log_qoi=("abs_err_log_qoi", "mean"), any_flag=("any_flag", "mean"),
        mismatch_flag=("mismatch_flag", "mean"), mean_ess=("ess", "mean")).reset_index()
    rec = df.groupby(["wall", "ensemble"]).agg(
        n=("truth", "size"), wall_covered90=("wall_covered90", "mean"),
        mean_wall_q05=("wall_q05", "mean"), median_wall_q50=("wall_q50", "median"),
        mean_wall_q95=("wall_q95", "mean"), mean_wall_abs_err_log=("wall_abs_err_log", "mean")).reset_index()
    base = agg[agg.ensemble == "fixed_nominal"].set_index("wall")
    unc = agg[agg.ensemble == "uncertain_wall"].set_index("wall")
    gain_rows = []
    for w, label, gain in (
            (1.0, "Nominal control, x1.0 (inside clamp)", "Nothing: baseline kept"),
            (0.5, "Half wall, x0.5 (outside clamp)", "Nothing: within noise"),
            (0.35, "Third wall, x0.35 (outside clamp)", "Nothing"),
            (2.5, "Thick wall, x2.5 (outside clamp)", "Nothing: slightly worse")):
        b, u = base.loc[w], unc.loc[w]
        delta = int(round((u.coverage90 - b.coverage90) * N_TRUTHS))
        cov = f"{b.coverage90:.3f} -> {u.coverage90:.3f}"
        if delta:
            cov += f" ({delta:+d} truth{'s' if abs(delta) != 1 else ''} of 30)"
        gain_rows.append(dict(case=label, coverage=cov, real_gain=gain,
                              width_fixed=float(b.mean_width90_log), width_uncertain=float(u.mean_width90_log),
                              abs_err_fixed=float(b.mean_abs_err_log_qoi),
                              abs_err_uncertain=float(u.mean_abs_err_log_qoi)))
    gain_rows.extend([
        dict(case="Small wall error inside 0.8-1.25x but not x1.0", coverage="Not tested separately",
             real_gain="No measured gain; only possible small help"),
        dict(case="Thicker-wall all-options matrix row, true x1.62 (0.5 cm)",
             coverage="All options 0.92 vs 0.88 for flow-ramp + large",
             real_gain="Nothing from the wall option: true wall is outside the clamp; all options also adds "
                       "adaptive sigma")])
    # Old rule (before 2026-12-20 narrowing): warn whenever q05 or q95 enters the outer 10% of the log span.
    u_all = df[df.ensemble == "uncertain_wall"]
    old_flag = []
    for a, c in zip(u_all.wall_q05, u_all.wall_q95):
        u05 = (np.log(max(a, 1e-12)) - np.log(LO)) / (np.log(HI) - np.log(LO))
        u95 = (np.log(max(c, 1e-12)) - np.log(LO)) / (np.log(HI) - np.log(LO))
        old_flag.append(u05 <= 0.10 or u95 >= 0.90)
    old_s = pd.Series(old_flag, index=u_all.index)
    old_counts = dict(nominal=(int(old_s[u_all.wall == 1.0].sum()), int((u_all.wall == 1.0).sum())),
                      wrong=(int(old_s[u_all.wall != 1.0].sum()), int((u_all.wall != 1.0).sum())))
    band_rows = []
    for bband in (0.10, 0.15, 0.20):
        c = _band_counts(df, bband)
        band_rows.append(dict(median_band=bband, nominal_warned=c["nominal"][0], nominal_n=c["nominal"][1],
                              false_alarm_rate=c["nominal"][0] / c["nominal"][1],
                              wrong_warned=c["wrong"][0], wrong_n=c["wrong"][1],
                              missed_rate=1.0 - c["wrong"][0] / c["wrong"][1]))
    kept = next(r for r in band_rows if abs(r["median_band"] - WALL_MEDIAN_BAND) < 1e-12)
    kept_flags = pd.Series([_edge_flags(a, b, c) for a, b, c in zip(
        u_all.wall_q05, u_all.wall_q50, u_all.wall_q95)], index=u_all.index)
    by_wall = {f"x{w:g}": int(kept_flags[u_all.wall == w].sum()) for w in WALL_FACTORS if w != 1.0}
    (out / f"wall_uncertainty_option_{TAG}.json").write_text(json.dumps(
        dict(aggregate=agg.to_dict(orient="records"), wall_recovery=rec.to_dict(orient="records"),
             runtime_s=rt, seed=SEED, n_truths=N_TRUTHS, wall_factors=list(WALL_FACTORS),
             wall_span=[LO, HI], n_phys=N_PHYS, n_conc=N_CONC,
             note="single-ensemble app option; NOT the structural mixture",
             gain_table=gain_rows,
             edge_warning=dict(touch_band=WALL_LIMIT_TOUCH, median_band=WALL_MEDIAN_BAND,
                               old_rule=old_counts, band_tests=band_rows, kept=kept, kept_by_wrong_wall=by_wall)),
        indent=1, default=float))
    L = ["# The app's uncertain-wall option: simulated coverage and wall-thickness recovery (L17 follow-up)", "",
         f"Generated by `scripts/wall_uncertainty_option.py` (seed {SEED}, {N_TRUTHS} truths per wall thickness, "
         f"runtime {rt:.0f} s). **All truths simulated [SYN].**", "",
         "## What this is and is not", "",
         "- **This is the single-ensemble option** offered in Custom investigation by the checkbox \"My wall "
         "thickness is uncertain\" (`custom_analyze(..., wall_uncertain=True)`): one model structure (held "
         "exposure, outer-wall sink) with the wall drawn log-uniformly from 0.8 to 1.25 times the entered wall "
         "(`build_ensemble(..., wall_factor_range=WALL_UNCERTAINTY_SPAN)`), compared with the same ensemble at the fixed "
         "nominal wall (the app default, option off).",
         "- **Change from the earlier run:** the earlier study used 0.25 to 3 times the entered wall. This run "
         "uses the app's current 0.8-1.25x clamp. The `fixed_nominal` rows use the same seeds and are unchanged. "
         "True walls 0.35, 0.5 and 2.5 lie outside the new clamp, so the option cannot reach them; this is the "
         "expected result of keeping the draw close to the entered wall.",
         "- **What changed vs the earlier 0.25-3x run (same seeds):** at wall x0.5 forecast coverage fell from "
         "1.000 to 0.533 and mean log width from 0.630 to 0.358; at x0.35 coverage fell from 0.933 to 0.400 "
         "(width 0.538 to 0.318); at x1.0 coverage went 0.933 to 0.900 (width 0.540 to 0.361); at x2.5 coverage "
         "stayed 0.867 (width 0.536 to 0.371). Mismatch flags now equal the fixed-nominal baseline (0.267, 0.133, "
         "0, 0). Wall recovery changed from wide intervals (at x0.5, q05/q50/q95 0.315/0.614/2.009) to a tight "
         "interval near the entered wall (at x0.5, 0.822/1.005/1.224; at x1.0, 0.819/0.993/1.220); true walls "
         "outside 0.8-1.25 are not covered. The earlier wide-range gains came from intervals that could reach "
         "walls far from the entered value and are gone by design.",
         "- **This is NOT the structural mixture result.** `results/continuous_wall_0.25-3.00.md` measured the "
         "7-structure default mixture against an 8-structure mixture with one continuous-wall member "
         "(`CONTINUOUS_WALL_STRUCTURES`). Those numbers (for example coverage 0.67 -> 0.90 at wall x0.5) "
         "describe that mixture, not this option, and are not repeated here.",
         "- Same method as the L17 study: the benchmark's hidden truths simulated by its independent solver, "
         "the wall scaled to 0.35, 0.5 or 2.5 x the measured wall (all outside the fixed members) plus 1.0 as "
         "a control, data = the initial 72-h test plus five evenly spaced 72-h tests over days 3-48, target = "
         "72-h stagnation on day 57, 30 truths per wall, seed 20261214.",
         f"- Ensemble size n_phys={N_PHYS}, n_conc={N_CONC}, the app's custom-mode setting; the L17 study used 60 "
         "draws per structure member.", "",
         "| ensemble | wall treatment |", "|---|---|",
         "| `fixed_nominal` | wall fixed at x1.0 (the app default; option off) |",
         f"| `uncertain_wall` | wall log-uniform {LO:g}-{HI:g} x the entered wall (option on) |", "",
         "## Forecast coverage", "", agg.round(3).to_markdown(index=False), "",
         "## Change from the fixed nominal wall", "",
         pd.DataFrame({"coverage90_fixed": base.coverage90, "coverage90_uncertain": unc.coverage90,
                       "delta_coverage": unc.coverage90 - base.coverage90,
                       "width_fixed": base.mean_width90_log, "width_uncertain": unc.mean_width90_log,
                       "abs_err_fixed": base.mean_abs_err_log_qoi, "abs_err_uncertain": unc.mean_abs_err_log_qoi,
                       "flag_fixed": base.any_flag, "flag_uncertain": unc.any_flag}).round(3).to_markdown(), "",
         "## Wall-thickness recovery (posterior over the wall factor)", "",
         "Weighted 5th / 50th / 95th percentiles of the wall factor (relative to the entered wall) under the "
         "posterior; `wall_covered90` is the fraction of truths whose true wall factor lies inside that 90% "
         "interval. For `fixed_nominal` the wall is treated as known, so the interval is the single value 1.0 "
         "and it contains the true wall only in the x1.0 control. For `uncertain_wall` the prior spans "
         f"{LO:g}-{HI:g}; a posterior that stays near the prior means the data did not pin the wall down. "
         "True walls outside that span (0.35, 0.5 and 2.5 here) cannot be covered by this option.", "",
         rec.round(3).to_markdown(index=False), "",
         "**How to read:** the option changes only the wall thickness in one structure; it adds no structure "
         "mixture, no batch exposure and no flowing use. All numbers are simulated, not field or lab evidence.", "",
         "## Measured gain under the clamp (all rows simulated [SYN])", "",
         "No tested case gets a real gain from `wall_uncertain` under the 0.8-1.25x clamp. A real gain here "
         "means more than one extra covered truth in 30.", "",
         "| Case (true wall vs entered wall) | 90% coverage, fixed -> `wall_uncertain` | Real gain? |",
         "|---|---|---|",
         *[f"| {r['case']} | {r['coverage']} | {r['real_gain']} |" for r in gain_rows], "",
         "Under this clamp the wall option gives no measured gain in any tested case. The data barely narrow "
         "the wall, so the option stays near the fixed-wall baseline and cannot reach wrong walls outside the clamp.", "",
         "## Edge-warning band test (all rows simulated [SYN])", "",
         f"Old rule: warning fired on {old_counts['nominal'][0]}/{old_counts['nominal'][1]} nominal-wall cases and "
         f"{old_counts['wrong'][0]}/{old_counts['wrong'][1]} wrong-wall cases. New rule: the middle 90% of wall "
         f"estimates must touch a clamp limit (outer {WALL_LIMIT_TOUCH:.0%} of the log range) and the median must sit "
         "within a band of that same limit.", "",
         "| Median band around limit | Nominal warned | False-alarm rate | Wrong-wall warned | Missed rate |",
         "|---|---:|---:|---:|---:|",
         *[f"| {r['median_band']:.2f}x | {r['nominal_warned']}/{r['nominal_n']} | "
           f"{r['false_alarm_rate']:.1%} | {r['wrong_warned']}/{r['wrong_n']} | {r['missed_rate']:.1%} |"
           for r in band_rows], "",
         f"Kept band: **{WALL_MEDIAN_BAND:g}x**. False-alarm rate **{kept['false_alarm_rate']:.1%}** "
         f"({kept['nominal_warned']}/{kept['nominal_n']} nominal); missed rate **{kept['missed_rate']:.1%}** "
         f"({kept['wrong_n'] - kept['wrong_warned']}/{kept['wrong_n']} wrong-wall). It warns on "
         f"{kept['wrong_warned']}/{kept['wrong_n']} wrong-wall cases "
         f"({', '.join(f'{k}: {v}/30' for k, v in by_wall.items())}). The old rule warned on all 120. "
         "Most wrong-wall cases are missed because the median wall estimate stays near 1.0 even when the true "
         "wall is wrong; a median-near-limit rule cannot separate them. Silence is not proof the wall is right.", ""]
    (out / f"wall_uncertainty_option_{TAG}.md").write_text("\n".join(L) + "\n")
    print(agg.round(3).to_string())
    print(rec.round(3).to_string())
    print(f"done in {rt:.0f} s")


if __name__ == "__main__":
    main()
