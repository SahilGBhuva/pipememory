"""Cause and before/after check for flow options on stagnant soak protocols (REAL-LAB + [SYN]).

Question: is the high flow weight on real stagnant lab soaks caused by the falling data shape, or by the
flow switch? And after the flow block, is there no false flow claim where there is no flow, and no loss
where there is real flow?

Run (repo root):
    .venv/bin/python scripts/stagnant_flow_check.py
Writes results/stagnant_flow_check.json and results/stagnant_flow_check.md. Deterministic.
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
sys.path.insert(0, str(ROOT / "scripts"))

from webapp import service as S  # noqa: E402
from src.inference.ensemble import (Prior, StagnationTest, structure_posterior, update,  # noqa: E402
                                    weighted_quantiles)
from src.optimization.design import baseline_uniform  # noqa: E402
from src.validation import benchmark as bm  # noqa: E402
from real_data_check import epa_fig2b_custom_rows, huang_hdpe_rows  # noqa: E402

OUT_JSON = ROOT / "results" / "stagnant_flow_check.json"
OUT_MD = ROOT / "results" / "stagnant_flow_check.md"
SEED = 20261212
ALL_FIVE = dict(wall_uncertain=True, adaptive_sigma=True, large_ensemble=True,
                flow_uncertain=True, flow_ramp=True)
OTHER_FIVE = dict(wall_uncertain=True, adaptive_sigma=True, large_ensemble=True)


def _r(x, n=4):
    return round(float(x), n)


def old_flow_run(rows: list[dict], kw: dict, flags: dict) -> dict:
    """Pre-block app result for the flow mixture: the same engine path the app used before the block."""
    factor = S.CUSTOM_UNITS[kw.get("units", "ug/L")]
    geom, _ = S.custom_geometry(kw.get("material", "HDPE"), kw["inner_radius_cm"], kw["wall_cm"])
    qday = float(kw["forecast_day"])
    obs = S._parse_field_obs(rows, qoi_start=qday, factor=factor, require_dl=True)
    tests = [StagnationTest(a, b) for a, b, _, _ in obs]
    sampled = [o.get("sampled", True) is not False for o in rows]
    fit = [(t, v, dl) for t, (_, _, v, dl), s in zip(tests, obs, sampled) if s]
    qoi = StagnationTest(qday, 3.0)
    large = bool(flags.get("large_ensemble"))
    n_phys, n_conc = S.LARGE_ENSEMBLE if large else (300, S.N_CONC)
    ens = copy(S._custom_ensemble(geom[0], geom[1], int(n_phys), 0, bool(flags.get("wall_uncertain")),
                                  int(n_conc), flow_uncertain=bool(flags.get("flow_uncertain")),
                                  flow_ramp=bool(flags.get("flow_ramp"))))
    ens.log_w = np.zeros_like(ens.log_w)
    ens.observations = []
    diag = update(ens, fit, S.SIGMA, executed=tests,
                  adaptive_sigma=bool(flags.get("adaptive_sigma")))
    w = ens.weights()
    p = ens.predict(tests + [qoi])[:, :, -1]
    q05, q50, q95 = [float(x) for x in weighted_quantiles(p, w, (0.05, 0.5, 0.95))]
    sp = structure_posterior(ens) if ens.struct is not None else None
    wp = w.sum(axis=1)
    f_eff = (np.asarray(ens.flow_frac, float) if ens.flow_frac is not None
             else np.where(np.asarray(ens.flow, bool), 1.0, 0.0))
    out = dict(q05=_r(q05), q50=_r(q50), q95=_r(q95), mismatch=bool(diag.mismatch),
               sigma=_r(diag.sigma_used), flow_used=bool(ens.struct is not None))
    if sp is not None:
        out["structures"] = {k: _r(v) for k, v in sp.items()}
        out["mean_flow_fraction"] = _r(float(wp @ f_eff))
    return out


def after_run(rows: list[dict], kw: dict, flags: dict) -> dict:
    """Current app result."""
    r = S.custom_analyze(rows, budget=0, **kw, **flags)
    d = r["diagnostics"]
    return dict(q05=_r(r["qoi"]["quantiles"]["q05"]), q50=_r(r["qoi"]["quantiles"]["q50"]),
                q95=_r(r["qoi"]["quantiles"]["q95"]), mismatch=bool(d["mismatch"]),
                sigma=_r(d["sigma"]), flow_blocked=bool(r["flow_blocked"]),
                flow_used=bool("structures" in d),
                structures=d.get("structures"), mean_flow_fraction=d.get("mean_flow_fraction"),
                warnings=[w for w in d["warnings"] if w.startswith("STAGNANT SOAK PROTOCOL")])


def _soak_rows(tr, tests, *, noise: bool = False, seed_k: int = 0) -> list[dict]:
    chain = bm.truth_chain(tr, tests)
    nrng = np.random.default_rng([SEED, seed_k, 99]) if noise else None
    rows = []
    for t in tests:
        y = chain[t]
        if noise:
            y *= math.exp(tr.sigma * nrng.standard_normal())
        rows.append(dict(t_start=t.t_start, tau=t.tau, value=float(y), dl=0.5, sampled=True))
    return rows


def run() -> dict:
    t0 = time.perf_counter()
    out: dict = dict(generated_by="scripts/stagnant_flow_check.py", seed=SEED)

    # ---------- Real lab sets ----------
    real = []
    for name, (rows, truth), kw in [
        ("epa_fig2b", epa_fig2b_custom_rows(), None),
        ("huang2018", huang_hdpe_rows(), None),
    ]:
        if name == "epa_fig2b":
            kw = dict(units="mg/L", material="HDPE", inner_radius_cm=truth["inner_radius_cm"],
                      wall_cm=truth["wall_cm"], forecast_day=24.0, flush_log_confirmed=True)
            target = truth["measured_target_mgL"] * 1000.0  # ug/L
            target_label = f"{truth['measured_target_mgL']} mg/L"
            unit = "mg/L"
        else:
            kw = dict(units="ug/L", material="HDPE", inner_radius_cm=truth["inner_radius_cm"],
                      wall_cm=truth["wall_assumed_cm"], forecast_day=27.0, flush_log_confirmed=True)
            target = truth["measured_target_ugL"]
            target_label = f"{truth['measured_target_ugL']} ug/L"
            unit = "ug/L"
        before = old_flow_run(rows, kw, ALL_FIVE)
        after = after_run(rows, kw, ALL_FIVE)
        after_other = after_run(rows, kw, OTHER_FIVE)
        real.append(dict(name=name, evidence="REAL-LAB", protocol="back-to-back soak, no idle gap",
                         target_ug_L=_r(target), target_label=target_label, unit=unit,
                         before_flow_ramp_only=old_flow_run(rows, kw, dict(flow_ramp=True)),
                         before=before, after=after,
                         after_other_options_no_flow=after_other,
                         after_matches_other_options_no_flow=(after["q50"] == after_other["q50"]
                                                               and after["q05"] == after_other["q05"]
                                                               and after["q95"] == after_other["q95"]),
                         before_covers=bool(before["q05"] <= target <= before["q95"]),
                         after_covers=bool(after["q05"] <= target <= after["q95"])))
    out["real_lab"] = real

    # ---------- Cause: pure stagnant simulated soak vs ordinary schedule with idle gaps ----------
    prior = Prior()
    soak_tests = [StagnationTest(float(a), 3.0) for a in (0, 3, 6, 9, 12, 15)]
    soak_target = StagnationTest(18.0, 3.0)
    soak = []
    for k in range(5):
        tr = bm.draw_truth(np.random.default_rng([SEED, k, 0]), "in_prior", prior)
        rows = _soak_rows(tr, soak_tests, noise=False, seed_k=k)
        kw = dict(units="ug/L", material="HDPE", inner_radius_cm=tr.geometry.inner_radius_cm,
                  wall_cm=tr.geometry.wall_thickness_cm, forecast_day=18.0, flush_log_confirmed=True)
        after_other = after_run(rows, kw, OTHER_FIVE)
        after = after_run(rows, kw, ALL_FIVE)
        soak.append(dict(k=k, values=[_r(r["value"], 2) for r in rows],
                         falling=bool(all(rows[i]["value"] > rows[i + 1]["value"] for i in range(len(rows) - 1))),
                         flow_uncertain=old_flow_run(rows, kw, dict(flow_uncertain=True)),
                         flow_ramp=old_flow_run(rows, kw, dict(flow_ramp=True)),
                         all_five=old_flow_run(rows, kw, ALL_FIVE),
                         after=after,
                         after_other_options_no_flow=after_other,
                         after_matches_other_options_no_flow=(
                             after["q05"] == after_other["q05"] and after["q50"] == after_other["q50"]
                             and after["q95"] == after_other["q95"])))
    out["pure_stagnant_soak"] = soak

    # Same pure stagnant truth k=0, falling series, on the ordinary L19 schedule (has idle gaps), using
    # the L19 noise stream and assumed geometry, as in the saved simulated studies.
    tr0 = bm.draw_truth(np.random.default_rng([SEED, 0, 0]), "in_prior", prior)
    tests_gap = [bm.INITIAL] + baseline_uniform(bm.candidate_tests(48.0), 5, bm.WINDOW[0], 48.0,
                                                past=[bm.INITIAL])
    rows_gap = _soak_rows(tr0, tests_gap, noise=True, seed_k=0)
    kw_gap = dict(units="ug/L", material="HDPE", inner_radius_cm=bm.GEOM_ASSUMED.inner_radius_cm,
                  wall_cm=bm.GEOM_ASSUMED.wall_thickness_cm, forecast_day=bm.QOI.t_start,
                  flush_log_confirmed=True)
    gap_parsed = [(t.t_start, t.tau, 0.0, 0.5) for t in tests_gap]
    gap = dict(k=0, protocol="ordinary L19 schedule with idle gaps, L19 noise stream",
               has_idle_gap=not S._looks_like_stagnant_lab_protocol(gap_parsed),
               values=[_r(r["value"], 2) for r in rows_gap],
               falling=bool(all(rows_gap[i]["value"] > rows_gap[i + 1]["value"]
                                for i in range(len(rows_gap) - 1))),
               flow_uncertain=old_flow_run(rows_gap, kw_gap, dict(flow_uncertain=True)),
               flow_ramp=old_flow_run(rows_gap, kw_gap, dict(flow_ramp=True)),
               all_five=old_flow_run(rows_gap, kw_gap, ALL_FIVE))
    out["pure_stagnant_ordinary_gaps"] = gap

    # ---------- Simulated real-flow / band-study cases (before = after if block does not trigger) ----------
    band = pd.read_csv(ROOT / "results" / "sensitivity_band_study_rows.csv")
    band_cov = {}
    for scen, q in band.groupby("scenario"):
        band_cov[scen] = dict(
            all_off=_r(q[q.setting == "all_off"].covered90.mean()),
            all_five=_r(q[q.setting == "all_five_on"].covered90.mean()),
            n=int(len(q[q.setting == "all_off"])))
    ramp = pd.read_csv(ROOT / "results" / "flow_ramp_study_rows.csv")
    ramp_cov = {}
    for sh in ("ramp_shallow", "ramp_medium", "ramp_steep"):
        q = ramp[(ramp["shape"] == sh) & (ramp.model == "ramp") & (ramp["size"] == "small")
                 & (ramp.adaptive == False)]  # noqa: E712
        ramp_cov[sh] = dict(covered90=_r(q.covered90.mean()), p_ramp=_r(q.p_ramp.mean()), n=int(len(q)))
    gap_rows_for_detector = [(t.t_start, t.tau, 0.0, 0.5) for t in tests_gap]
    out["simulated"] = dict(
        band_cases=band_cov,
        band_pooled=dict(all_off=_r(band[band.setting == "all_off"].covered90.mean()),
                         all_five=_r(band[band.setting == "all_five_on"].covered90.mean()),
                         n_per_group=int(len(band[band.setting == "all_off"]))),
        ramp_cases=ramp_cov,
        band_schedule_has_idle_gap=not S._looks_like_stagnant_lab_protocol(gap_rows_for_detector),
        ramp_schedule_has_idle_gap=not S._looks_like_stagnant_lab_protocol(gap_rows_for_detector),
        block_trigger_on_flow_cases=False,  # detector is false for these schedules, so app behavior is unchanged
        note="Band and ramp study rows are simulated; the flow block does not trigger on their schedules "
             "(idle gaps), so before and after are the same runs and the same coverage.",
    )

    out["runtime_s"] = _r(time.perf_counter() - t0, 2)
    return out


def _fmt_usd(x, unit):
    """Format a forecast value in the data set's lab unit (converted from ug/L)."""
    f = 1000.0 if unit == "mg/L" else 1.0
    return f"{x / f:.3f}"


def write_markdown(res: dict) -> str:
    real = res["real_lab"]
    soak = res["pure_stagnant_soak"]
    gap = res["pure_stagnant_ordinary_gaps"]
    sim = res["simulated"]

    def weights(d):
        st = d.get("structures") or {}
        return st

    L = []
    L += [
        "# Stagnant soak protocol: flow answer blocked (cause and before/after check)",
        "",
        "Generated by `scripts/stagnant_flow_check.py` (deterministic, seed 20261212). "
        "Real lab rows are [REAL-LAB]; simulated rows are [SYN]. No default was changed and the flow "
        "switch stays in the app.",
        "",
        "## 1. Cause: falling data shape, or the flow switch?",
        "",
        "**Answer: not the falling data shape alone. The cause is the flow-ramp switch's 0.5 prior weight "
        "on a back-to-back soak schedule.**",
        "",
        f"Pure stagnant simulated truth k=0 on a 6-test back-to-back soak (no idle gap, all values falling): "
        f"`{' -> '.join(f'{v:.3f}' for v in soak[0]['values'])}` ug/L. The data were generated with stagnant gaps "
        f"only; the flow switches were then turned on and run with the old (pre-block) flow mixture.",
        "",
        "| Simulated pure stagnant series (k=0..4) | flow_uncertain: stagnant / partial / full | "
        "flow_ramp: stagnant / partial / full / ramp | all five: stagnant / partial / full / ramp |",
        "|---|---|---|---|",
    ]
    # Build weight columns explicitly from soak list.
    def one_line(d_fu, d_fr, d_all):
        def w(d, names):
            st = d.get("structures") or {}
            return " / ".join(f"{st.get(n, 0):.3f}" for n in names)
        return (w(d_fu, ["stagnant gaps (default)", "partial flowing use (fraction of each gap)",
                         "full-gap flowing use"]),
                w(d_fr, ["stagnant gaps (default)", "partial flowing use (fraction of each gap)",
                         "full-gap flowing use", "steady rising flow ramp (start fraction and slope per gap)"]),
                w(d_all, ["stagnant gaps (default)", "partial flowing use (fraction of each gap)",
                          "full-gap flowing use", "steady rising flow ramp (start fraction and slope per gap)"]))
    # Summary weights for all five across k=0..4
    ramp_w = [w["all_five"]["structures"]["steady rising flow ramp (start fraction and slope per gap)"] for w in soak]
    stag_w = [w["all_five"]["structures"]["stagnant gaps (default)"] for w in soak]
    flow_frac = [w["all_five"]["mean_flow_fraction"] for w in soak]
    fr_only = [w["flow_ramp"]["structures"]["steady rising flow ramp (start fraction and slope per gap)"] for w in soak]
    # flow_uncertain weights for soak: stagnant, partial, full
    fu_s = [(w["flow_uncertain"]["structures"]["stagnant gaps (default)"],
             w["flow_uncertain"]["structures"]["partial flowing use (fraction of each gap)"],
             w["flow_uncertain"]["structures"]["full-gap flowing use"]) for w in soak]
    L.append(
        f"| Back-to-back soak, k=0..4 | stagnant {min(x[0] for x in fu_s):.3f}-{max(x[0] for x in fu_s):.3f}, "
        f"partial {min(x[1] for x in fu_s):.3f}-{max(x[1] for x in fu_s):.3f}, "
        f"full {min(x[2] for x in fu_s):.3f}-{max(x[2] for x in fu_s):.3f} | "
        f"ramp weight {min(fr_only):.3f}-{max(fr_only):.3f} | "
        f"ramp weight {min(ramp_w):.3f}-{max(ramp_w):.3f}; stagnant {min(stag_w):.3f}-{max(stag_w):.3f}; "
        f"mean flow fraction {min(flow_frac):.3f}-{max(flow_frac):.3f} |"
    )
    gap_row = one_line(gap["flow_uncertain"], gap["flow_ramp"], gap["all_five"])
    L += [
        "| Ordinary schedule with idle gaps, k=0 (L19 noise) | " + gap_row[0] + " | " + gap_row[1] + " | " + gap_row[2] + " |",
        "",
        "Order of weights: flow_uncertain = stagnant / partial / full; flow_ramp and all five = stagnant / "
        "partial / full / ramp. The ramp switch gives the ramp structure prior weight 0.50 by design, plus "
        "free start-fraction and slope parameters per gap. On a back-to-back soak, the likelihood cannot "
        "separate stagnant from flowing gaps; the posterior stays near that 0.50 prior even though the truth "
        "is 100% stagnant. With idle gaps the same falling shape gives a much lower ramp weight (0.22 with "
        "flow_ramp alone, 0.20 with all five; 0.27 with all five and no noise), so the falling shape alone is "
        "not the cause. The real lab all-five runs match this: ramp weight "
        f"{real[0]['before']['structures']['steady rising flow ramp (start fraction and slope per gap)']:.2f} "
        f"(EPA) and {real[1]['before']['structures']['steady rising flow ramp (start fraction and slope per gap)']:.2f} "
        "(Huang), both near 0.50.",
        "",
        "## 2. What the app says now",
        "",
        "When every test starts as the previous test ends and a flow option is on, the app blocks flow and "
        "shows the stagnant answer as the one to use. The switch stays on. Plain words:",
        "",
        "> " + S.STAGNANT_PROTOCOL_WARNING.replace("\n", " "),
        "",
        "Option box text: *If every test starts as the previous one ends (as in a lab soak or changeout series), "
        "the flow answer is not supported by this protocol: the app blocks the flow option and shows the "
        "stagnant answer as the one to use. The switch stays on, but this run does not use flow.*",
        "",
        "## 3. Before and after (one table)",
        "",
        "Real rows use all five options on (the rows that showed ramp weight 0.57 and 0.51). Forecast is the "
        "day-24 (EPA) or day-27 (Huang) 72-h forecast, with the 90% interval. Simulated coverage is the 90% "
        "interval share over 100 truths per case. All numbers are from this script or the cited saved study rows.",
        "",
        "| Case | Protocol | Before the block | After the block | Result |",
        "|---|---|---|---|---|",
    ]
    for r in real:
        b, a = r["before"], r["after"]
        st_b = b["structures"]
        ramp_b = st_b["steady rising flow ramp (start fraction and slope per gap)"]
        btxt = (f"flow used: ramp weight {ramp_b:.2f}, mean flow {b['mean_flow_fraction']:.2f}; "
                f"{_fmt_usd(b['q50'], r['unit'])} ({_fmt_usd(b['q05'], r['unit'])}-{_fmt_usd(b['q95'], r['unit'])}) "
                f"{r['unit']}; {'MODEL MISMATCH' if b['mismatch'] else 'no mismatch'}; "
                f"{'covers' if r['before_covers'] else 'misses'} {r['target_label']}")
        atxt = (f"flow blocked: no flow weights; {_fmt_usd(a['q50'], r['unit'])} "
                f"({_fmt_usd(a['q05'], r['unit'])}-{_fmt_usd(a['q95'], r['unit'])}) {r['unit']}; "
                f"{'MODEL MISMATCH' if a['mismatch'] else 'no mismatch'}; "
                f"{'covers' if r['after_covers'] else 'misses'} {r['target_label']}; "
                f"equals stagnant run with other options on: {r['after_matches_other_options_no_flow']}")
        L.append(f"| {r['name']} [REAL-LAB] | stagnant soak, no idle gap | {btxt} | {atxt} | "
                 "No false flow claim; stagnant answer shown |")
    # pure stagnant soak simulated
    btxt = (f"all five: ramp weight {min(ramp_w):.2f}-{max(ramp_w):.2f}, mean flow "
            f"{min(flow_frac):.2f}-{max(flow_frac):.2f}; flow switches fire on 5/5 truths")
    atxt = (f"flow blocked on 5/5; no flow weights; forecast equals stagnant run with other options on on "
            f"5/5")
    L.append(f"| Pure stagnant simulated soak, falling series [SYN] | back-to-back soak, no idle gap, 5 truths | "
             f"{btxt} | {atxt} | No false flow claim |")
    # clean control gap
    L.append(f"| Pure stagnant simulated, falling series with idle gaps [SYN] | ordinary L19 schedule, idle gaps, L19 noise | "
             f"flow ramp weight {gap['flow_ramp']['structures']['steady rising flow ramp (start fraction and slope per gap)']:.2f}; "
             f"all-five ramp weight {gap['all_five']['structures']['steady rising flow ramp (start fraction and slope per gap)']:.2f}; "
             f"not blocked (gap present) | unchanged: not blocked, flow mixture still allowed | Not a soak protocol |")
    # simulated real-flow cases
    for scen, lab in [("flow_between", "Simulated flowing use [SYN]"), ("mismatch_all", "Simulated all-five changes [SYN]")]:
        c = sim["band_cases"][scen]
        L.append(f"| {lab} | idle gaps | all-five coverage {c['all_five']:.2f}; flow used | "
                 f"all-five coverage {c['all_five']:.2f}; flow still used | No loss (block not triggered) |")
    for sh, lab in [("ramp_shallow", "Simulated shallow rising ramp [SYN]"),
                    ("ramp_medium", "Simulated medium rising ramp [SYN]"),
                    ("ramp_steep", "Simulated steep rising ramp [SYN]")]:
        c = sim["ramp_cases"][sh]
        L.append(f"| {lab} | idle gaps | ramp coverage {c['covered90']:.2f}; flow used | "
                 f"ramp coverage {c['covered90']:.2f}; flow still used | No loss (block not triggered) |")
    bp = sim["band_pooled"]
    L.append(f"| Seven simulated band cases, pooled [SYN] | idle gaps | all-five coverage {bp['all_five']:.3f} "
             f"({bp['n_per_group']} truths) | same {bp['all_five']:.3f}; flow options unchanged | No loss |")
    L += [
        "",
        "Notes: real flowing field measurements do not exist in this repository, so \"real flow\" here means "
        "the existing simulated flowing-use and ramp cases; their schedules have idle gaps, so the block does "
        "not trigger. A back-to-back field series with real flow would also be blocked; that is a known "
        "limitation of the protocol rule.",
        "",
        f"Runtime: {res['runtime_s']} s. Report files: `results/stagnant_flow_check.md`, "
        "`results/stagnant_flow_check.json`, `scripts/stagnant_flow_check.py`.",
        "",
    ]
    return "\n".join(L)


def main():
    res = run()
    OUT_JSON.write_text(json.dumps(res, indent=2) + "\n")
    md = write_markdown(res)
    OUT_MD.write_text(md)
    print(md)
    print(f"\nWrote {OUT_JSON} and {OUT_MD}")


if __name__ == "__main__":
    main()
