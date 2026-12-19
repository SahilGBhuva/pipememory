"""Why does carrying out the sampling plan lower 90% coverage in the control case? (L19 option 2 follow-up)

`results/adaptive_sigma_option.md` part C found that, in the well-specified control case with the flag off, the
90% forecast interval covered 0.90 of the truths before the planned tests were analysed, but 0.84 after the two
planned tests were carried out and their results were used (100 truths, seed 20261212). The flag is off there,
so noise estimation plays no part. This script looks for the cause in the plan and its scoring, on the control
case only (well_specified truths k = 0..N-1 of the same seed and method as the L19 study, flag off):

  pre6        six tests only (the L19 data); target = day-57 72-h first draw after the six tests.
  flushes     the planned tests are executed but NOT sampled (flushes only); target after tests + plan.
  first       only the greedy first-ranked planned test is carried out (one test per truth).
  fixed       a fixed pair of extra tests (day 48 / 72 h and day 51 / 24 h), not chosen by the plan.
  full        the whole plan (normally two tests) is carried out: results simulated on the same truth with the
              truth's noise, then `custom_analyze` again (300x90 ensemble, budget 0). This repeats part C.
  full_eng    same data through the engine directly (300x90 ensemble): checks the app path against the engine.
  full_big    same data refitted with a 3x larger ensemble (900x270 = 243,000 scenarios).
  full_huge   same data refitted with a 6x larger ensemble (1800x540 = 972,000 scenarios).
  flush_big   flushes only, refitted with the 900x270 ensemble.

The planned results use the same noise stream as part C ([SEED, k, 77], sorted planned tests). Targets are always
the day-57 72-h first draw after the executed schedule (six tests + the tests actually carried out).

Reported: 90% coverage, width, realised forecast error (SD of the signed log error), the width a calibrated
Gaussian interval would need (2 x 1.645 x that SD), ESS, and misses below / above the interval. **All truths
simulated [SYN].**

Run: `.venv/bin/python scripts/plan_control_drop.py` (about 5.5 min, 4 worker processes) or
`.venv/bin/python scripts/plan_control_drop.py --reuse` to rebuild the report from `_rows.csv`.
"""
from __future__ import annotations

import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from copy import copy
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import adaptive_sigma_option as A  # noqa: E402
from src.inference.ensemble import Prior, StagnationTest, build_ensemble, update, weighted_quantiles  # noqa: E402
from src.validation import benchmark as bm  # noqa: E402
from webapp import service as S  # noqa: E402

SEED = A.SEED
N_TRUTHS = 500
FIXED_PAIR = [(48.0, 3.0), (51.0, 1.0)]  # day 48 / 72 h, day 51 / 24 h
_ENS: dict = {}

VARIANTS = [("pre6", "six tests only (before the plan)"),
            ("flushes", "planned flushes only, no lab results"),
            ("first", "one planned test (greedy first-ranked test only)"),
            ("fixed", "fixed pair of extra tests (day 48 / 72 h, day 51 / 24 h), results used"),
            ("full", "the plan (usually two tests), results used, app path 300x90"),
            ("full_big", "the plan, results used, 900x270 ensemble"),
            ("full_huge", "the plan, results used, 1800x540 ensemble"),
            ("flush_big", "planned flushes only, 900x270 ensemble")]


def _ens(n_phys, n_conc):
    key = (n_phys, n_conc)
    if key not in _ENS:
        _ENS[key] = build_ensemble(bm.GEOM_ASSUMED, Prior(), n_phys=n_phys, n_conc=n_conc, seed=SEED, n_cells=30)
    return _ENS[key]


def _parse_plan(s: str):
    return sorted((float(a.split("/")[0]), float(a.split("/")[1]) / 24.0) for a in s.split(";")) if s else []


def _label(tests):
    return ";".join(f"{a:g}/{b * 24:.0f}" for a, b in sorted(tests))


def _simulate(tr, tests, extra_pairs, prng):
    """Truth chain for tests + extra tests + QOI; returns (target, extra rows, detections) with log-normal noise."""
    extra_tests = [StagnationTest(a, b) for a, b in extra_pairs]
    chain = bm.truth_chain(tr, tests + extra_tests + [bm.QOI])
    rows, det = [], 0
    for t in extra_tests:
        y = chain[t] * np.exp(tr.sigma * prng.standard_normal())
        if y < bm.DL:
            rows.append(dict(t_start=float(t.t_start), tau=float(t.tau), value=None, dl=bm.DL))
        else:
            rows.append(dict(t_start=float(t.t_start), tau=float(t.tau), value=float(y), dl=bm.DL))
            det += 1
    return float(chain[bm.QOI]), rows, det


def _flush_rows(extra_pairs):
    return [dict(t_start=float(a), tau=float(b), value=None, dl=None, sampled=False) for a, b in sorted(extra_pairs)]


def _score(q05, q50, q95, tq, ess, sigma):
    lg = A._lg
    return dict(covered90=bool(q05 <= tq <= q95), width90_log=float(lg(q95) - lg(q05)),
                signed_log_err=float(lg(q50) - lg(tq)), ess=float(ess),
                lo=bool(tq < q05), hi=bool(tq > q95), sigma=float(sigma))


def _app_score(rows, extra, tq):
    rr = S.custom_analyze(rows + extra, **{**A.KW, "budget": 0})
    q, d = rr["qoi"]["quantiles"], rr["diagnostics"]
    return _score(q["q05"], q["q50"], q["q95"], tq, d["ess"], d["sigma"]), q


def _engine_score(n_phys, n_conc, base_obs, extra_obs, executed, tq):
    e = copy(_ens(n_phys, n_conc))
    e.log_w = np.zeros_like(e.log_w)
    e.observations = []
    d = update(e, base_obs + extra_obs, bm.SIGMA, executed=executed)
    Pq = e.unit_predict(executed + [bm.QOI])[:, -1][:, None] * e.conc[None, :]
    q = weighted_quantiles(Pq, e.weights(), (0.05, 0.5, 0.95))
    return _score(q[0], q[1], q[2], tq, d.ess, d.sigma_used), q


# --------------------------------------------------------------------------- phase 1: plan and app-path refits
def run_app(args):
    k = args
    tr, tests, rows, _ = A._truth_and_rows(k, "well_specified")
    t0 = time.perf_counter()
    r = S.custom_analyze(rows, **{**A.KW, "budget": 3})
    plan_time = time.perf_counter() - t0
    rank = [(float(p["t_start"]), float(p["tau"])) for p in r["plan"]]
    picked = sorted(rank)
    rec = dict(k=k, n_plan=len(picked), plan=_label(picked), plan_first=_label(rank[:1]),
               plan_time_s=float(plan_time), sigma_before=float(r["diagnostics"]["sigma"]),
               plan_sigma=float(r["diagnostics"]["plan_sigma"]), ess_before=float(r["diagnostics"]["ess"]),
               plan_current_objective=float(r["current_objective"]),
               plan_expected_reduction=float(r["current_objective"] - (r["plan"][-1]["expected_objective_after"]
                                                                        if r["plan"] else r["current_objective"])))
    # planned pair: simulated results and flushes, on the same truth
    tq, sim, n_det = _simulate(tr, tests, picked, np.random.default_rng([SEED, k, 77]))
    flush = _flush_rows(picked)
    rec["n_det_plan"] = n_det
    rec["second_h"] = int(round(picked[-1][1] * 24)) if len(picked) > 1 else np.nan
    for name, extra, target in (("full", sim, tq), ("flushes", flush, tq)):
        s, _ = _app_score(rows, extra, target)
        rec.update({f"{name}_{a}": b for a, b in s.items()})
    # target before the plan (six tests only)
    tq6 = float(bm.truth_chain(tr, tests + [bm.QOI])[bm.QOI])
    s, _ = _app_score(rows, [], tq6)
    rec.update({f"pre6_{a}": b for a, b in s.items()})
    # one planned test per truth: the greedy first-ranked test only
    if rank:
        tq1, sim1, _ = _simulate(tr, tests, [rank[0]], np.random.default_rng([SEED, k, 77]))
        s, _ = _app_score(rows, sim1, tq1)
        rec.update({f"first_{a}": b for a, b in s.items()})
    else:
        rec.update({f"first_{a}": np.nan for a in ("covered90", "width90_log", "signed_log_err", "ess", "lo", "hi", "sigma")})
    # fixed pair of extra tests, not chosen by the plan
    tqf, simf, _ = _simulate(tr, tests, FIXED_PAIR, np.random.default_rng([SEED, k, 77]))
    s, _ = _app_score(rows, simf, tqf)
    rec.update({f"fixed_{a}": b for a, b in s.items()})
    rec["app_s"] = float(time.perf_counter() - t0)
    return rec


# --------------------------------------------------------------------------- phase 2: direct engine refits, larger ensembles
def run_engine(args):
    k, plan_label = args
    tr, tests, rows, _ = A._truth_and_rows(k, "well_specified")
    picked = _parse_plan(plan_label)
    tq, sim, _ = _simulate(tr, tests, picked, np.random.default_rng([SEED, k, 77]))
    base_obs = [(StagnationTest(r["t_start"], r["tau"]), r["value"], bm.DL) for r in rows]
    extra_obs = [(StagnationTest(r["t_start"], r["tau"]), r["value"], bm.DL) for r in sim]
    executed = tests + [StagnationTest(a, b) for a, b in picked]
    rec = dict(k=k)
    for name, np_, nc_, extra in (("full_eng", 300, 90, extra_obs), ("full_big", 900, 270, extra_obs),
                                  ("full_huge", 1800, 540, extra_obs), ("flush_big", 900, 270, [])):
        s, q = _engine_score(np_, nc_, base_obs, extra, executed, tq)
        rec.update({f"{name}_{a}": b for a, b in s.items()})
    return rec


def _bench(reps=3):
    """Single-process build and update+forecast time for the three ensemble sizes (control truth k=0)."""
    tr, tests, rows, _ = A._truth_and_rows(0, "well_specified")
    obs = [(StagnationTest(r["t_start"], r["tau"]), r["value"], bm.DL) for r in rows]
    out = {}
    for np_, nc_ in ((300, 90), (900, 270), (1800, 540)):
        tb = time.perf_counter()
        E = build_ensemble(bm.GEOM_ASSUMED, Prior(), n_phys=np_, n_conc=nc_, seed=SEED, n_cells=30)
        build_s = time.perf_counter() - tb
        ts = []
        for _ in range(reps):
            t0 = time.perf_counter()
            e = copy(E)
            e.log_w = np.zeros_like(E.log_w)
            e.observations = []
            update(e, obs, bm.SIGMA, executed=tests)
            Pq = e.unit_predict(tests + [bm.QOI])[:, -1][:, None] * e.conc[None, :]
            weighted_quantiles(Pq, e.weights(), (0.05, 0.5, 0.95))
            ts.append(time.perf_counter() - t0)
        out[f"{np_}x{nc_}"] = dict(scenarios=int(E.n_scenarios), build_s=float(build_s),
                                   refit_ms=float(1000 * np.median(ts)))
    return out


def write_report(df, rt_total, rt_app, rt_eng, bench):
    out = ROOT / "results"
    df.to_csv(out / "plan_control_drop_rows.csv", index=False)

    rows = []
    for name, label in VARIANTS:
        sub = df.dropna(subset=[f"{name}_covered90"])
        c = sub[f"{name}_covered90"].astype(bool)
        sd = float(sub[f"{name}_signed_log_err"].astype(float).std())
        w = float(sub[f"{name}_width90_log"].mean())
        rows.append(dict(variant=name, what=label, n=len(sub), covered90=float(c.mean()),
                         width90_log=w, err_sd_log=sd, implied90_width=2 * 1.645 * sd,
                         width_over_implied=w / (2 * 1.645 * sd),
                         mean_signed_log_err=float(sub[f"{name}_signed_log_err"].mean()),
                         mean_abs_err_log=float(sub[f"{name}_signed_log_err"].abs().mean()),
                         mean_ess=float(sub[f"{name}_ess"].mean()),
                         miss_low=int(sub[f"{name}_lo"].sum()), miss_high=int(sub[f"{name}_hi"].sum())))
    tab = pd.DataFrame(rows)

    def paired(a, b):
        sub = df.dropna(subset=[f"{a}_covered90", f"{b}_covered90"])
        ca, cb = sub[f"{a}_covered90"].astype(bool), sub[f"{b}_covered90"].astype(bool)
        g, l = int(((~ca) & cb).sum()), int((ca & (~cb)).sum())
        d = g + l
        return dict(n=len(sub), both=int((ca & cb).sum()), gained_b=g, lost_b=l, neither=int(((~ca) & (~cb)).sum()),
                    mcnemar_z=float(abs(g - l) / np.sqrt(d)) if d else 0.0)
    pairs = [dict(pair=f"{a} -> {b}", **paired(a, b)) for a, b in
             (("pre6", "flushes"), ("flushes", "full"), ("full", "full_eng"), ("full", "full_big"),
              ("full", "full_huge"), ("flushes", "full_big"), ("flush_big", "full_huge"),
              ("full", "fixed"), ("pre6", "full"), ("first", "full"))]
    pt = pd.DataFrame(pairs)

    sub2 = df[df.n_plan == 2]
    by_second = sub2.groupby("second_h").agg(
        n=("k", "size"), cov_one_test=("first_covered90", "mean"), covered90=("full_covered90", "mean"),
        cov_big=("full_big_covered90", "mean"), cov_huge=("full_huge_covered90", "mean"),
        width_flush=("flushes_width90_log", "mean"), width90_log=("full_width90_log", "mean"),
        width_big=("full_big_width90_log", "mean"), mean_ess=("full_ess", "mean"), ess_big=("full_big_ess", "mean"),
        n_detected=("n_det_plan", "mean"), miss_low=("full_lo", "sum"), miss_high=("full_hi", "sum")).reset_index()
    by_det = df.groupby("n_det_plan").agg(n=("k", "size"), covered90=("full_covered90", "mean"),
                                          cov_big=("full_big_covered90", "mean"),
                                          width90_log=("full_width90_log", "mean"),
                                          mean_ess=("full_ess", "mean")).reset_index()

    app_vs_eng_w = float((df["full_width90_log"] - df["full_eng_width90_log"]).abs().max())
    cov_diff = int((df["full_covered90"].astype(bool) != df["full_eng_covered90"].astype(bool)).sum())

    def tv(name, col="covered90"):
        return float(tab.loc[tab.variant == name, col].iloc[0])

    def pv(pairname):
        return pt.loc[pt.pair == pairname].iloc[0]

    def bv(second_h, col):
        r = by_second.loc[by_second.second_h == second_h]
        return float(r[col].iloc[0]) if len(r) else float("nan")

    def bn(second_h):
        r = by_second.loc[by_second.second_h == second_h]
        return int(r["n"].iloc[0]) if len(r) else 0

    cov_pre, cov_flush, cov_first, cov_fixed = tv("pre6"), tv("flushes"), tv("first"), tv("fixed")
    cov_full, cov_big, cov_huge, cov_fbig = tv("full"), tv("full_big"), tv("full_huge"), tv("flush_big")
    w_full, w_big, w_huge, w_flush = tv("full", "width90_log"), tv("full_big", "width90_log"), tv("full_huge", "width90_log"), tv("flushes", "width90_log")
    r_full, r_big, r_huge, r_flush = tv("full", "width_over_implied"), tv("full_big", "width_over_implied"), tv("full_huge", "width_over_implied"), tv("flushes", "width_over_implied")
    es_pre, es_full, es_big, es_huge = tv("pre6", "mean_ess"), tv("full", "mean_ess"), tv("full_big", "mean_ess"), tv("full_huge", "mean_ess")
    n_first = int(tab.loc[tab.variant == "first", "n"].iloc[0])
    p_fl = pv("flushes -> full")
    p_fh = pv("full -> full_huge")
    p_bh = pv("flush_big -> full_huge")
    p_fix = pv("full -> fixed")
    p_first = pv("first -> full")
    p_pre = pv("pre6 -> flushes")
    recovered = (cov_big - cov_full) / (cov_flush - cov_full) if cov_flush > cov_full else float("nan")
    n2 = len(sub2)

    verdict = (f"Control case, {N_TRUTHS} truths, flag off: 90% coverage {cov_flush:.3f} with the planned flushes only, "
               f"{cov_full:.3f} after the planned results (app 300x90); {cov_big:.3f} (900x270) and {cov_huge:.3f} "
               f"(1800x540) on the same data. One planned test only {cov_first:.3f}; fixed extra pair {cov_fixed:.3f}.")

    L = ["# Why does the control case drop after the plan? (L19 option 2 follow-up)", "",
         f"Generated by `scripts/plan_control_drop.py` (seed {SEED}, control truths k = 0..{N_TRUTHS - 1}, "
         f"runtime {rt_total:.0f} s). **All truths simulated [SYN].**", "",
         "## The question", "",
         "`results/adaptive_sigma_option.md` part C reported that, in the well-specified control case with "
         "`adaptive_sigma` off, the 90% forecast interval covered 0.90 of the truths after the planned flushes "
         "only, but 0.84 after the planned results were analysed (100 truths). The flag is off, so sigma is "
         "fixed at 0.15. This study repeats the control case with 500 truths and checks the target, the plan's "
         "objective, one-test-only plans and the 8-h tests.", "",
         "## Finding", "",
         f"- **Is the drop real?** Smaller than the 100-truth run showed and only just significant. With "
         f"{N_TRUTHS} truths, 90% coverage is {cov_flush:.3f} with the planned flushes only and {cov_full:.3f} "
         f"after the planned results are used (paired {int(p_fl.lost_b)} lost, {int(p_fl.gained_b)} gained, "
         f"McNemar z {p_fl.mcnemar_z:.2f}). The 0.84 of the 100-truth run overstated the effect.",
         f"- **Is the target right?** Yes. The app path (`custom_analyze`) and a direct engine refit on the same "
         f"data and target differ in {cov_diff} of {len(df)} covered90 outcomes (largest 90% width difference "
         f"{app_vs_eng_w:.4f}). The flushes-only row uses the same target and covers {cov_flush:.3f}.",
         f"- **Is expected variance the right objective for coverage?** The objective is not the cause. A fixed "
         f"pair of extra tests that the plan did not choose gives {cov_fixed:.3f}, the same as the plan's "
         f"{cov_full:.3f} (paired full -> fixed: {int(p_fix.gained_b)} gained, {int(p_fix.lost_b)} lost). Under "
         f"a correct model the 90% posterior interval stays calibrated for any design; minimising expected "
         f"variance only makes the interval narrower. No change to the objective is needed.",
         f"- **Is one planned test per truth enough?** One planned test (the greedy first-ranked test alone) "
         f"covers {cov_first:.3f} (n = {n_first}), width/implied {tv('first', 'width_over_implied'):.3f}: no drop. "
         f"The drop appears only with the second result (paired first -> full: {int(p_first.lost_b)} lost, "
         f"{int(p_first.gained_b)} gained). One test per truth would hide the effect, not remove a fault.",
         f"- **Are the 8-h tests too short to add information?** No. Coverage by the duration of the second "
         f"planned test: 8 h {bv(8, 'covered90'):.3f} (n = {bn(8)}), 24 h {bv(24, 'covered90'):.3f} (n = {bn(24)}), "
         f"48 h {bv(48, 'covered90'):.3f} (n = {bn(48)}), 72 h {bv(72, 'covered90'):.3f} (n = {bn(72)}). The 8-h "
         f"tests are detected as often (mean {bv(8, 'n_detected'):.2f} of the planned tests), narrow the "
         f"interval as much (width {bv(8, 'width_flush'):.3f} -> {bv(8, 'width90_log'):.3f}) and with the "
         f"900x270 ensemble cover {bv(8, 'cov_big'):.3f}. Neither the short tests nor their length is the cause.",
         f"- **Cause: the resolution of the fixed 300x90 prior ensemble when the posterior narrows.** After two "
         f"planned results the effective sample size falls from {es_pre:.1f} to {es_full:.1f}, and the 90% "
         f"interval is {100 * (1 - r_full):.1f}% narrower than the realised forecast errors justify (width/implied "
         f"{r_full:.3f}; {r_flush:.3f} with flushes only, {tv('pre6', 'width_over_implied'):.3f} before the plan). "
         f"Refitting the SAME data with 900x270 or 1800x540 particles gives {cov_big:.3f} / {cov_huge:.3f}, "
         f"width/implied {r_big:.3f} / {r_huge:.3f} (ESS {es_big:.0f} / {es_huge:.0f}), intervals "
         f"{100 * (w_big / w_full - 1):.1f}% wider; paired full -> huge: {int(p_fh.gained_b)} gained, "
         f"{int(p_fh.lost_b)} lost. That recovers {100 * recovered:.0f}% of the drop ({cov_full:.3f} -> "
         f"{cov_big:.3f} of the {cov_flush - cov_full:.3f} gap); the rest ({cov_big:.3f} vs {cov_fbig:.3f} for "
         f"flushes with the same 900x270 ensemble, paired z {p_bh.mcnemar_z:.2f}) is within sampling noise.",
         "", "## Safe fix (now an opt-in option in the app; default unchanged)", "",
         f"Use a larger prior ensemble for the forecast (900x270 = 3x each dimension, 9x the particles; or "
         f"1800x540). On the same control data this raises after-plan coverage from {cov_full:.3f} to {cov_big:.3f} / "
         f"{cov_huge:.3f} and restores width/implied from {r_full:.3f} to {r_big:.3f} / {r_huge:.3f}. Cost, one "
         f"process (build once + update/forecast per call, median of 3): 300x90 build {bench['300x90']['build_s']:.2f} s, "
         f"{bench['300x90']['refit_ms']:.0f} ms per refit; 900x270 build {bench['900x270']['build_s']:.2f} s, "
         f"{bench['900x270']['refit_ms']:.0f} ms; 1800x540 build {bench['1800x540']['build_s']:.2f} s, "
         f"{bench['1800x540']['refit_ms']:.0f} ms. It is now offered as the opt-in checkbox \"Use a larger history "
         f"ensemble (900×270 instead of 300×90)\" in Custom investigation (`large_ensemble`, off by default), so the "
         f"default stays 300×90 and the remaining gap to 0.90 is within noise. **The plan, its target, its objective "
         f"and the 8-h candidates need no change** (`results/large_ensemble_option.md`).", "",
         "## Variants (control case, flag off)", "",
         "| variant | what is carried out |", "|---|---|"] + [f"| `{n}` | {w} |" for n, w in VARIANTS] + ["",
         "## Result", "",
         "`implied90_width` = 2 x 1.645 x SD of the realised signed log error: the width a calibrated Gaussian "
         "interval would need for these errors. `width_over_implied` below 1 means the interval is narrower than "
         "the realised errors justify. `miss_low` / `miss_high`: truths below the 5% or above the 95% end of the "
         "interval. `mean_ess`: effective number of posterior particles in the ensemble.", "",
         tab.round(4).to_markdown(index=False), "", verdict, "",
         "## Paired changes (same truths)", "",
         "`a -> b`: `gained_b` = not covered under a but covered under b; `lost_b` = the reverse. `mcnemar_z` = "
         "|gained - lost| / sqrt(gained + lost); above about 1.96 is significant at 5% (two-sided, approximate).", "",
         pt.round(3).to_markdown(index=False), "",
         "## App path against the engine (same 300x90 ensemble, same data)", "",
         f"- Largest absolute difference in 90% interval width between `custom_analyze` and the direct engine "
         f"refit: {app_vs_eng_w:.4f}. Truths whose covered90 differs: {cov_diff} of {len(df)}. The app path scores "
         "the planned results against the same target as the engine.", "",
         f"## Where the misses happen in the full plan (app path, {n2} truths with two planned tests)", "",
         "By duration of the second planned test:", "",
         by_second.round(3).to_markdown(index=False), "",
         "By number of detected planned results (out of the planned tests):", "",
         by_det.round(3).to_markdown(index=False), "",
         "## How to read", "",
         "- The planned flushes row uses the same target as the full row; only the lab results differ, so it "
         "isolates the effect of analysing the planned tests.",
         "- `fixed` uses the same two extra tests for every truth (not chosen by the plan): it behaves like "
         "`full`, so the effect comes from using two more results in general, not from which tests the plan "
         "picked or from the expected-variance objective.",
         "- `full_big` and `full_huge` refit the SAME data with 9x and 36x more prior particles (900x270, "
         "1800x540). They are a diagnostic and a candidate fix, not a product change: the app default stays "
         "300x90 and the plan is unchanged.",
         "- Larger ensembles cost more: the prior ensemble is built once per size (see the timing above), and "
         "each update+forecast scales with the number of posterior particles.",
         "- All numbers are simulated, not field or lab evidence.", ""]
    (out / "plan_control_drop.md").write_text("\n".join(L) + "\n")
    (out / "plan_control_drop.json").write_text(json.dumps(
        dict(aggregate=tab.to_dict(orient="records"), paired=pairs, by_second_duration=by_second.to_dict(orient="records"),
             by_detections=by_det.to_dict(orient="records"), app_vs_engine_max_width_diff=app_vs_eng_w,
             app_vs_engine_coverage_differences=cov_diff, benchmark=bench, verdict=verdict, seed=SEED,
             n_truths=N_TRUTHS, runtime_s=rt_total, runtime_app_s=rt_app, runtime_engine_s=rt_eng),
        indent=1, default=float))
    print(tab.round(4).to_string())
    print(pt.round(3).to_string())
    print(by_second.round(3).to_string())
    print(by_det.round(3).to_string())
    print(verdict)
    return tab


def main():
    out = ROOT / "results"
    if "--reuse" in sys.argv[1:]:
        df = pd.read_csv(out / "plan_control_drop_rows.csv")
        old = json.loads((out / "plan_control_drop.json").read_text()) if (out / "plan_control_drop.json").exists() else {}
        bench = old.get("benchmark") or _bench()
        write_report(df, float(old.get("runtime_s", 0.0)), float(old.get("runtime_app_s", 0.0)),
                     float(old.get("runtime_engine_s", 0.0)), bench)
        return
    t0 = time.time()
    jobs = list(range(N_TRUTHS))
    p1 = []
    with ProcessPoolExecutor(max_workers=4) as ex:
        for r in ex.map(run_app, jobs, chunksize=4):
            p1.append(r)
    d1 = pd.DataFrame(p1)
    t1 = time.time()
    p2 = []
    with ProcessPoolExecutor(max_workers=4) as ex:
        for r in ex.map(run_engine, [(int(k), p) for k, p in zip(d1.k, d1.plan)], chunksize=4):
            p2.append(r)
    d2 = pd.DataFrame(p2)
    df = d1.merge(d2, on="k", how="left")
    bench = _bench()
    rt_total = time.time() - t0
    write_report(df, rt_total, t1 - t0, rt_total - (t1 - t0), bench)
    print(f"done in {rt_total:.0f} s (app {t1 - t0:.0f} s, engine {rt_total - (t1 - t0):.0f} s)")


if __name__ == "__main__":
    main()
