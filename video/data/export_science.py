"""Export every number and curve the video draws, computed with the repository's own code.

Run from the repo root:  .venv/bin/python video/data/export_science.py
Writes video/data/science.json.  Nothing on screen is typed in by hand.

Evidence classes (the renderer labels them):
  measured  : EPA dataset doi:10.23719/1528322, Fig2a (3/4" HDPE A, lab, stagnant).
              Stored as C/C0 x 100; converted to mg/L with the paper's C0 = 272 mg/L (Table 1 row 4).
  simulated : src/physics + src/inference + src/optimization.
The replay is retrospective: the "next samples" are picked using only days 0-3, then the
real measured values for those days are revealed.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from src.inference.ensemble import (SOAK, Prior, StagnationTest, build_ensemble, lab_chain_tests,  # noqa: E402
                                    parameter_marginals, update, weighted_quantiles)
from src.optimization.design import Designer  # noqa: E402
from src.physics.pipe_wall import PipeGeometry, PipeState, WallModel, cm2s_to_cm2day  # noqa: E402

SIGMA, DL, SEED = 0.15, 0.24, 1
# sheet: inner radius cm, wall cm (SI Table S1), C0 mg/L, D cm2/s, K, soak days (Table 1)
CURVES = {"Fig2a": (1.028, 0.308, 272.0, 2.35e-9, 26, 14), "Fig2b": (0.794, 0.239, 268.0, 1.48e-9, 23, 56),
          "Fig2c": (0.603, 0.190, 233.0, 1.84e-9, 25, 14), "Fig2d": (1.072, 0.318, 296.0, 3.26e-9, 23, 14)}
GRID = np.round(np.arange(0.0, 27.0001, 0.1), 3)  # days, for drawn curves


def r(a, n=4):
    return np.round(np.asarray(a, float), n).tolist()


def load(sheet):
    d = pd.read_excel(ROOT / "data/raw/bz_pipe_data.xlsx", sheet_name=sheet)
    d.columns = ["day", "meas", "model"]
    days = [float(x) for x in d.day]
    mg = {x: m / 100 * CURVES[sheet][2] for x, m in zip(days, d.meas)}
    return days, mg


def dense_tests(days):
    """For each grid time: how many changeouts have happened, and the test ending at that time."""
    out = []
    for t in GRID:
        k = max(int(np.searchsorted(days, t - 1e-9, side="left")) - 1, 0)
        out.append((k, StagnationTest(days[k], t - days[k]) if t - days[k] > 1e-9 else None))
    return out


def trajectories(ens, days, pc):
    """Water concentration (mg/L) on GRID for scenario indices pc = [(p, c), ...]."""
    chain = lab_chain_tests(days)
    p = np.array([a for a, _ in pc])
    c = ens.conc[np.array([b for _, b in pc])]
    out = np.zeros((len(pc), GRID.size))
    for j, (k, test) in enumerate(dense_tests(days)):
        if test is None:  # instant of a changeout: the sample just before the water is replaced
            u = ens.unit_predict([SOAK] if k == 0 else chain[:k], draws=p)[:, -1]
        else:
            u = ens.unit_predict(chain[:k] + [test], draws=p)[:, -1]
        out[:, j] = u * c
    return out


def sample_scenarios(ens, n, seed):
    w = ens.weights().ravel()
    idx = np.random.default_rng(seed).choice(w.size, size=n, p=w)
    return [tuple(int(v) for v in np.unravel_index(i, ens.log_w.shape)) for i in idx]


def truth_simulation(days):
    """Forward run of the paper's model with its Table-1 parameters (wall profiles for the cross-section)."""
    ri, wl, C0, D, K, soak = CURVES["Fig2a"]
    m = WallModel(PipeGeometry(ri, wl), cm2s_to_cm2day(D), K, n_cells=40, grid_stretch=1.5)
    s = PipeState(m)
    s.expose_batch(C0, 1e-6)
    soak_frames, prev = [], 0.0
    for t in np.linspace(0, soak, 85):
        if t > prev:
            s.stagnate(float(t - prev))
            prev = t
        soak_frames.append((t, s.Cw, s.Cp.copy(), s.wall_mass()))
    frames, k = [], 1
    s.flush()
    prev = 0.0
    for t in GRID:
        while k < len(days) and days[k] < t - 1e-9:
            if days[k] > prev:
                s.stagnate(float(days[k] - prev))
            s.flush()
            prev = days[k]
            k += 1
        if t > prev:
            s.stagnate(float(t - prev))
            prev = t
        frames.append((t, s.Cw, s.Cp.copy(), s.wall_mass()))
    pack = lambda fr: {"t": r([f[0] for f in fr]), "cw": r([f[1] for f in fr]),
                       "cp": [r(f[2], 1) for f in fr], "wall_mass": r([f[3] for f in fr])}
    return {"centres_cm": r(s.d.centres), "inner_radius_cm": ri, "wall_cm": wl, "D_cm2_s": D, "K": K,
            "soak_days": soak, "C0": C0, "soak": pack(soak_frames), "flushing": pack(frames)}


def history_profile(ens, p, c, geometry):
    """Wall profile right after the exposure of one posterior scenario."""
    D, K, T = ens.phys[p]
    m = WallModel(geometry, cm2s_to_cm2day(D), K, n_cells=40, grid_stretch=1.5)
    s = PipeState(m)
    s.expose_batch(float(ens.conc[c]), float(T))
    return {"D_cm2_s": float(D), "K": float(K), "soak_days": float(T), "C": float(ens.conc[c]),
            "cp": r(s.Cp, 1), "centres_cm": r(s.d.centres)}


def replay(sheet, seed=SEED, full=False):
    ri, wl, _, _, _, soak_true = CURVES[sheet]
    days, mg = load(sheet)
    chain = lab_chain_tests(days)
    test_at = {days[i + 1]: chain[i] for i in range(len(chain))}
    geometry = PipeGeometry(ri, wl)
    ens = build_ensemble(geometry, Prior(exposure_mode="batch", C_exp=(1.0, 1e4)), n_phys=600, n_conc=160,
                         seed=seed)
    target = days[-1]

    def fit(ds):
        obs = [(SOAK if x == 0 else test_at[x], mg[x], DL) for x in sorted(ds)]
        diag = update(ens, obs, SIGMA, executed=chain[:-1])
        w = ens.weights()
        q = weighted_quantiles(ens.predict(chain)[:, :, -1], w, [0.05, 0.5, 0.95])
        return {"days": [int(x) for x in sorted(ds)], "target_q": r(q, 3),
                "soak_q": r(parameter_marginals(ens)["T_exp_days"], 2), "ess": round(diag.ess, 1),
                "mismatch": bool(diag.mismatch)}

    base = [x for x in days if x <= 3]
    before = fit(base)
    before_pc = sample_scenarios(ens, 140, seed)
    designer = Designer(ens, chain[-1], SIGMA, DL, fixed_schedule=chain, n_futures=300, seed=seed)
    cand_days = [x for x in days if 3 < x < target]
    plan = designer.greedy([test_at[x] for x in cand_days], 2, now=3.0)
    picks = [float(s.test.t_sample) for s in plan.steps]
    extra = {}
    if full:
        p = np.array([a for a, _ in before_pc])
        extra["before_traj"] = r(trajectories(ens, days, before_pc), 3)
        extra["before_soak"] = r(ens.phys[p, 2], 2)
        for name, lo, hi in (("short", 2.5, 4.0), ("long", 45.0, 56.0)):
            w = ens.weights()
            rows = np.flatnonzero((ens.phys[:, 2] >= lo) & (ens.phys[:, 2] <= hi))
            i, j = np.unravel_index(int(np.argmax(w[rows])), w[rows].shape)
            pi = (int(rows[i]), int(j))
            h = history_profile(ens, *pi, geometry)
            h["traj"] = r(trajectories(ens, days, [pi])[0], 3)
            extra[f"history_{name}"] = h
        extra["candidates"] = [{"day": int(t.t_sample), "score": float(v / plan.prior_objective)}
                               for t, v in sorted(plan.candidate_scores.items(), key=lambda kv: kv[0].t_sample)]
    after = fit(base + picks)
    if full:
        extra["after_traj"] = r(trajectories(ens, days, sample_scenarios(ens, 140, seed)), 3)
    earliest = fit(base + cand_days[:2])
    meas = float(mg[target])
    inside = lambda f: bool(f["target_q"][0] <= meas <= f["target_q"][2])
    return {"sheet": sheet, "seed": seed, "target_day": int(target), "measured_target": round(meas, 3),
            "true_soak_days": soak_true, "before": before, "picks": [int(x) for x in picks], "after": after,
            "earliest_two": earliest, "inside_before": inside(before), "inside_after": inside(after),
            "days": days, "measured": r([mg[x] for x in days], 3), **extra}


def benchmark_path():
    # v2 is preferred; v1 was moved aside while v2 is being generated
    p = ROOT / "results/benchmark_summary.json"
    return p if p.exists() else ROOT / "results/benchmark_v1/benchmark_summary.json"


def benchmark():
    s = json.loads(benchmark_path().read_text())
    keep = ("regime", "window_end", "strategy", "n", "mean_abs_err_log_qoi")
    return [{k: x[k] for k in keep} for x in s["aggregate"] if x["budget"] == 3]


def git(*a):
    return subprocess.check_output(["git", "-C", str(ROOT), *a], text=True).strip()


def main():
    days, _ = load("Fig2a")
    out = {"git_commit": git("rev-parse", "--short", "HEAD"),
           "engine_dirty": bool(git("status", "--porcelain", "--", "src", "data/raw")),
           "truth": truth_simulation(days), "replay": replay("Fig2a", full=True),
           "robustness": [{k: v for k, v in replay(s, seed).items() if k not in ("days", "measured")}
                          for s, seed in [("Fig2a", 2), ("Fig2a", 3), ("Fig2b", 1), ("Fig2c", 1), ("Fig2d", 1)]],
           "benchmark": benchmark(),
           "benchmark_file": str(benchmark_path().relative_to(ROOT))}
    path = ROOT / "video/data/science.json"
    path.write_text(json.dumps(out, separators=(",", ":")))
    rp = out["replay"]
    print("engine", out["git_commit"], "dirty" if out["engine_dirty"] else "clean")
    for x in [rp] + out["robustness"]:
        print(x["sheet"], x["seed"], "meas", x["measured_target"], "before", x["before"]["target_q"],
              x["before"]["soak_q"], "picks", x["picks"], "after", x["after"]["target_q"], x["after"]["soak_q"],
              "earliest", x["earliest_two"]["target_q"], x["inside_after"])


if __name__ == "__main__":
    main()
