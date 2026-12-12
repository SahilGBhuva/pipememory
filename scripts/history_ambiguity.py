"""Same first measurement, different future: the consequence of an unknown contamination history.

Independent reproduction, in our Python engine and with published parameters, of a phenomenon an external
JavaScript prototype reported (two histories with an identical first measurement of 513.6 ug/L but later
rebound of 17.7 vs 79.3 ug/L). We do NOT use that implementation or its parameters; we only reuse 513.6 ug/L
as the normalisation of the first measurement.

Parts
  A. Two exact histories (short intense vs long moderate exposure) on the measured 3/4" HDPE A pipe
     (Haupert et al. 2023 SI Table S1) with its Table 1 D and K, scaled to the same first 72-h result.
  B. Robustness across every published Table 1 pipe/parameter set (each with its measured geometry) and the
     pooled 95% prediction-interval ends of D and K.
  C. Full parameter uncertainty: posterior ensemble given only the first result; predictive interval of the
     later rebound and how much of its variance the unknown exposure duration explains (law of total variance).
  D. Does one more test resolve it? Designer-chosen next test, simulated under each history.
  E. Misspecification: same exercise when the truth comes from physics the model does not assume.

Every truth here is SIMULATED. No result is a field measurement.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.inference.ensemble import (Prior, StagnationTest, build_ensemble,  # noqa: E402
                                    build_structural_ensemble, predictive_summary, structure_posterior, update,
                                    weighted_quantiles)
from src.optimization.design import EPA_DURATIONS, Designer  # noqa: E402
from src.physics.pipe_wall import PipeGeometry, PipeState, WallModel, cm2s_to_cm2day  # noqa: E402

FIRST = 513.6           # ug/L, normalisation of the first 72-h result (from the external report)
SIGMA, DL, MCL = 0.15, 0.5, 5.0
INITIAL = StagnationTest(0.0, 3.0)
LATER = [StagnationTest(14.0, 3.0), StagnationTest(57.0, 3.0)]
SHORT_T, LONG_T = 1.0, 60.0  # exposure durations, days (both inside the inference prior)
# Table 1 rows (K, D 1e-9 cm2/s) with SI Table S1 geometry (r_a cm, wall cm)
TABLE1 = [("HDPE A 1/2in 8wk", 23, 1.48, 0.794, 0.239), ("HDPE A 1/2in 4wk", 23, 1.73, 0.794, 0.239),
          ("HDPE A 1/2in 2wk", 23, 1.59, 0.794, 0.239), ("HDPE A 3/4in", 26, 2.35, 1.028, 0.308),
          ("HDPE A 1in", 24, 3.70, 1.300, 0.239), ("HDPE B 1/2in", 23, 2.57, 0.794, 0.160),
          ("HDPE C 1/2in", 23, 3.77, 0.913, 0.218), ("HDPE field", 23, 3.26, 1.072, 0.318),
          ("PEX-b 1/2in", 25, 1.84, 0.603, 0.190), ("PEX-b 1in", 24, 0.84, 1.082, 0.337)]
GEOM = PipeGeometry(1.028, 0.308)
OUT = ROOT / "results"


def chain(geom, D, K, T, C, tests, mode="held", outer_bc="sink", wall=None, n_cells=40):
    """Independent truth simulator: expose, flush (t=0), then each test = flush + stagnate + first draw."""
    g = geom if wall is None else PipeGeometry(geom.inner_radius_cm, wall)
    s = PipeState(WallModel(g, cm2s_to_cm2day(D * 1e-9), K, n_cells=n_cells, outer_bc=outer_bc))
    (s.expose if mode == "held" else s.expose_batch)(C, T)
    wall_mass = s.wall_mass()
    s.flush()
    out, t = {}, 0.0
    for x in sorted(tests, key=lambda z: z.t_start):
        s.stagnate(x.t_start - t); s.flush(); s.stagnate(x.tau)
        out[x] = s.Cw
        t = x.t_sample
    return out, wall_mass


def matched_pair(geom, D, K, later, **kw):
    """Two histories scaled to give exactly FIRST on the initial test; returns their later values."""
    res = {}
    for name, T in (("short", SHORT_T), ("long", LONG_T)):
        unit, _ = chain(geom, D, K, T, 1.0, [INITIAL, later], **kw)
        C = FIRST / unit[INITIAL]
        vals, wm = chain(geom, D, K, T, C, [INITIAL, later], **kw)
        res[name] = dict(T_exp_days=T, C_exp=C, first=vals[INITIAL], later=vals[later], wall_mass_per_cm=wm)
    return res


def main():
    t0 = time.time()
    R = {"first_result_ug_L": FIRST, "note": "All truths simulated. Exposure 'held' = contaminated supply renewed "
         "during exposure; investigation day 0 = first flush after exposure; the line is stagnant between flushes."}

    # A. exact pair on the default pipe
    A = {}
    for q in LATER:
        p = matched_pair(GEOM, 2.35, 26, q)
        A[f"{q.t_start:g}+{q.tau:g}"] = p
    R["A_default_pipe"] = dict(pipe='HDPE A 3/4in (Table 1 row 4: K 26, D 2.35e-9; SI Table S1 geometry)', pairs=A)

    # B. robustness across published parameter sets (day-57 72-h test)
    B = []
    q = LATER[1]
    for name, K, D, ra, wl in TABLE1:
        p = matched_pair(PipeGeometry(ra, wl), D, K, q)
        B.append(dict(pipe=name, K=K, D_1e9=D, short=p["short"]["later"], long=p["long"]["later"],
                      ratio=p["long"]["later"] / p["short"]["later"]))
    for D in (0.33, 4.29):
        for K in (21, 27):
            p = matched_pair(GEOM, D, K, q)
            B.append(dict(pipe=f"3/4in, pooled-PI end D={D}e-9 K={K}", K=K, D_1e9=D, short=p["short"]["later"],
                          long=p["long"]["later"], ratio=p["long"]["later"] / p["short"]["later"]))
    R["B_published_parameter_sets"] = B

    # C. full parameter uncertainty: ensemble given only the first result
    ens = build_ensemble(GEOM, Prior(), n_phys=600, n_conc=120, seed=11)
    d = update(ens, [(INITIAL, FIRST, DL)], SIGMA)
    w = ens.weights()
    C_ = {"diagnostics": dict(ess_phys=d.ess, mismatch=d.mismatch, warnings=d.warnings)}
    for q in LATER:
        P = ens.predict([INITIAL, q])[:, :, 1]
        lp = np.log(np.maximum(P, 1e-12))
        qs = weighted_quantiles(P, w, (0.05, 0.25, 0.5, 0.75, 0.95))
        mu = float((w * lp).sum()); var = float((w * (lp - mu) ** 2).sum())
        explained = {}
        for k, nm in enumerate(["D", "K", "T_exp"]):
            x = np.log(ens.phys[:, k]) if nm != "K" else ens.phys[:, k]
            edges = np.quantile(x, np.linspace(0, 1, 11))
            b = np.clip(np.searchsorted(edges, x, side="right") - 1, 0, 9)
            m = np.zeros(10); mass = np.zeros(10)
            for i in range(10):
                sel = b == i
                ww = w[sel]
                mass[i] = ww.sum()
                m[i] = (ww * lp[sel]).sum() / max(mass[i], 1e-300)
            explained[nm] = float((mass * (m - mu) ** 2).sum() / var)  # Var(E[log y | binned param]) / Var
        Tm = ens.phys[:, 2]
        by_T = {}
        for lab, sel in (("T_exp<3d", Tm < 3), ("3-20d", (Tm >= 3) & (Tm < 20)), ("T_exp>=20d", Tm >= 20)):
            ww = w[sel]
            by_T[lab] = dict(post_mass=float(ww.sum()),
                             q05_q50_q95=[float(v) for v in weighted_quantiles(P[sel], ww / ww.sum(),
                                                                                 (0.05, 0.5, 0.95))])
        C_[f"{q.t_start:g}+{q.tau:g}"] = dict(
            q05_q25_q50_q75_q95=[float(v) for v in qs], ratio_q95_q05=float(qs[4] / qs[0]),
            p_exceed_MCL=float(w[P > MCL].sum()), log_var=var, variance_share_by_param=explained,
            by_exposure_duration=by_T)
    R["C_parameter_uncertainty"] = C_

    # D. does one designed test resolve it? (budget 1, candidates days 3-48, EPA durations)
    cands = [StagnationTest(float(t), tau) for t in np.arange(3, 48, 3.0) for tau in EPA_DURATIONS
             if t + tau <= 48]
    des = Designer(ens, LATER[1], SIGMA, DL, n_particles=1500, n_futures=200, seed=3)
    plan = des.greedy(cands, budget=1, now=3.0)
    top = sorted(plan.candidate_scores.items(), key=lambda kv: -kv[1])[:5]
    Dres = dict(chosen=[f"{t.t_start:g}+{t.tau:g}" for t in plan.tests],
                top5_first_step_scores={f"{t.t_start:g}+{t.tau:g}": float(v) for t, v in top},
                conventional_next="3+3", outcomes={})
    for label, test in (("designed", plan.tests[0]), ("conventional_next_72h", StagnationTest(3.0, 3.0))):
        for hist, T in (("short", SHORT_T), ("long", LONG_T)):
            unit, _ = chain(GEOM, 2.35, 26, T, 1.0, [INITIAL])
            C = FIRST / unit[INITIAL]
            vals, _ = chain(GEOM, 2.35, 26, T, C, [INITIAL, test, LATER[1]])
            dd = update(ens, [(INITIAL, FIRST, DL), (test, vals[test] if vals[test] >= DL else None, DL)], SIGMA)
            s = predictive_summary(ens, LATER[1], threshold=MCL)
            Dres["outcomes"][f"{label}:{hist}"] = dict(
                test=f"{test.t_start:g}+{test.tau:g}", observed=float(vals[test]), true_day57=float(vals[LATER[1]]),
                post_q05_q50_q95=[float(s["quantiles"][k]) for k in (0.05, 0.5, 0.95)],
                covered=bool(s["quantiles"][0.05] <= vals[LATER[1]] <= s["quantiles"][0.95]),
                mismatch=dd.mismatch)
    R["D_one_more_test"] = Dres

    # E. misspecified truth: thicker sealed wall, batch exposure; is it flagged, and are forecasts covered?
    E = []
    sens = build_structural_ensemble(GEOM, Prior(), n_phys_per=150, n_conc=120, seed=11)
    for (ename, en), (hist, T) in [(a, b) for a in (("default", ens), ("structural", sens))
                                   for b in (("short", SHORT_T), ("long", LONG_T))]:
        kw = dict(mode="batch", outer_bc="noflux", wall=0.5)
        unit, _ = chain(GEOM, 2.35, 26, T, 1.0, [INITIAL], **kw)
        C = FIRST / unit[INITIAL]
        tests = [INITIAL, StagnationTest(9.0, 3.0), StagnationTest(30.0, 3.0), LATER[1]]
        vals, _ = chain(GEOM, 2.35, 26, T, C, tests, **kw)
        dd = update(en, [(t, vals[t], DL) for t in tests[:3]], SIGMA)
        s = predictive_summary(en, LATER[1], threshold=MCL)
        sp = structure_posterior(en)
        E.append(dict(ensemble=ename, top_structure=max(sp, key=sp.get) if sp else "", history=hist, truth="0.5 cm sealed wall, batch exposure", obs={f"{t.t_start:g}+{t.tau:g}":
                 float(vals[t]) for t in tests[:3]}, true_day57=float(vals[LATER[1]]), mismatch=dd.mismatch,
                 best_chi2=dd.best_chi2, threshold=dd.chi2_threshold,
                 post_q05_q50_q95=[float(s["quantiles"][k]) for k in (0.05, 0.5, 0.95)],
                 covered=bool(s["quantiles"][0.05] <= vals[LATER[1]] <= s["quantiles"][0.95]), warnings=dd.warnings))
    R["E_misspecified_truth"] = E
    R["runtime_s"] = time.time() - t0
    (OUT / "history_ambiguity.json").write_text(json.dumps(R, indent=1, default=float))
    write_md(R)
    print(f"done in {R['runtime_s']:.0f} s")


def f(x, n=3):
    return f"{x:.{n}g}"


def write_md(R):
    L = ["# Same first result, different future: unknown contamination history", "",
         "Generated by `scripts/history_ambiguity.py` (deterministic seeds). **All truths are simulated "
         "[SYN]; nothing here is a field measurement.** Physics and parameters: Haupert et al. 2023 (Table 1 D, K; "
         "SI Table S1 measured geometry). An external JavaScript prototype reported this effect (513.6 ug/L first "
         "result; 17.7 vs 79.3 ug/L later). We reproduced the *phenomenon* independently; we reuse only the 513.6 "
         "normalisation, not that code or its parameters, so our later values are not expected to equal 17.7/79.3.",
         "", "## A. Two histories, identical first 72-h result (3/4in HDPE A, K 26, D 2.35e-9 cm2/s)", "",
         "| later test (start+days) | history | exposure | first result | later result |", "|---|---|---|---|---|"]
    for k, p in R["A_default_pipe"]["pairs"].items():
        for h in ("short", "long"):
            x = p[h]
            L.append(f"| {k} | {h} | {f(x['C_exp'])} ug/L for {x['T_exp_days']:g} d | {x['first']:.1f} | "
                     f"{f(x['later'])} |")
    L += ["", "## B. Robustness across all published parameter sets (later test = 72 h on day 57)", "",
          "| pipe / parameters | K | D (1e-9 cm2/s) | short-exposure later | long-exposure later | ratio |",
          "|---|---|---|---|---|---|"]
    for b in R["B_published_parameter_sets"]:
        L.append(f"| {b['pipe']} | {b['K']} | {b['D_1e9']} | {f(b['short'])} | {f(b['long'])} | "
                 f"{b['ratio']:.1f}x |")
    C = R["C_parameter_uncertainty"]
    L += ["", "## C. With D, K, exposure duration and concentration all uncertain (posterior given the first "
          "result only)", "", f"Diagnostics: ESS (physics) {C['diagnostics']['ess_phys']:.0f}, mismatch "
          f"{C['diagnostics']['mismatch']}.", "",
          "| later test | 5% | 25% | median | 75% | 95% | 95%/5% | P(> 5 ug/L) | variance share D / K / T_exp |",
          "|---|---|---|---|---|---|---|---|---|"]
    for k in ("14+3", "57+3"):
        c = C[k]; q = c["q05_q25_q50_q75_q95"]; v = c["variance_share_by_param"]
        L.append(f"| {k} | {f(q[0])} | {f(q[1])} | {f(q[2])} | {f(q[3])} | {f(q[4])} | {c['ratio_q95_q05']:.0f}x | "
                 f"{c['p_exceed_MCL']:.2f} | {v['D']:.2f} / {v['K']:.2f} / {v['T_exp']:.2f} |")
    L += ["", "Posterior predictive of the day-57 test by exposure duration:", "",
          "| exposure duration | posterior mass | 5% | median | 95% |", "|---|---|---|---|---|"]
    for lab, x in C["57+3"]["by_exposure_duration"].items():
        q = x["q05_q50_q95"]
        L.append(f"| {lab} | {x['post_mass']:.2f} | {f(q[0])} | {f(q[1])} | {f(q[2])} |")
    D = R["D_one_more_test"]
    L += ["", "## D. Does one more test resolve it?", "",
          f"Designer (budget 1, rebound-forecast objective) chose **{D['chosen']}** (start day + stagnation days). "
          f"Top first-step scores: {', '.join(f'{k}: {v:.3g}' for k, v in D['top5_first_step_scores'].items())}.",
          "", "| next test | true history | observed | true day-57 | posterior 90% interval (median) | covered |",
          "|---|---|---|---|---|---|"]
    for k, o in D["outcomes"].items():
        q = o["post_q05_q50_q95"]
        L.append(f"| {k.split(':')[0]} {o['test']} | {k.split(':')[1]} | {f(o['observed'])} | {f(o['true_day57'])} | "
                 f"{f(q[0])}-{f(q[2])} ({f(q[1])}) | {o['covered']} |")
    L += ["", "## E. Truth from physics the model does not assume (0.5 cm sealed wall, batch exposure)", "",
          "| ensemble | history | mismatch flagged | structure warning | best chi2 / threshold | true day-57 | "
          "posterior 90% interval | covered |", "|---|---|---|---|---|---|---|---|"]
    for e in R["E_misspecified_truth"]:
        q = e["post_q05_q50_q95"]
        sw = any(w.startswith("STRUCTURE") for w in e["warnings"])
        L.append(f"| {e['ensemble']} | {e['history']} | {e['mismatch']} | {sw} | {e['best_chi2']:.1f} / {e['threshold']:.1f} | "
                 f"{f(e['true_day57'])} | {f(q[0])}-{f(q[2])} | {e['covered']} |")
    (OUT / "history_ambiguity.md").write_text("\n".join(L) + "\n")


if __name__ == "__main__":
    main()
