"""Independent (cross-laboratory) test against Huang 2018 / Huang et al. 2017 benzene release data.

Data: data/external/huang2018_benzene.csv (transcribed; provenance in its header). Different lab (Purdue),
different pipes (HDPE ID 2.09 cm, PEX-B ID 1.68 cm), benzene from crude-oil-contaminated water (a mixture,
unlike EPA's pure benzene), 3-day batch soak, drain/refill every 3 days, samples at days 3, 6, 9, 15, 30.
Nothing in this script is fitted to Huang's data in Part A.

Part A (blind forward prediction, 0.05% condition, C0 = 935 ug/L known): EPA physics (Haupert et al. 2023)
with EPA's parameter ranges only (D pooled 95% PI 0.33-4.29e-9 cm2/s; K 21-27), wall thickness unknown
(scanned 0.2-0.4 cm). Reports predicted band vs measured for the soak water and each release sample.

Part B (unknown-history inference with the PIPEMEMORY engine): each of the 4 series is treated as a field
case with UNKNOWN exposure concentration and duration (batch prior, T 1-60 d). Calibrate on the day-3 and
day-6 samples only; forecast days 9, 15, 30; report 90% interval coverage, the T_exp posterior vs the true
3 d, and diagnostics/warnings.

Run (repo root): .venv/bin/python scripts/independent_huang2018.py -> results/independent_huang2018.{md,json}
Deterministic (fixed seeds).
"""
from __future__ import annotations

import itertools
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.inference.ensemble import (Prior, build_ensemble, lab_chain_tests, parameter_marginals,  # noqa: E402
                                    predictive_summary, update)
from src.physics.pipe_wall import (PipeGeometry, WallModel, cm2s_to_cm2day, extraction_history,  # noqa: E402
                                   simulate_history)

CSV = ROOT / "data" / "external" / "huang2018_benzene.csv"
FULL = [0, 3, 6, 9, 12, 15, 18, 21, 24, 27, 30]  # drain/refill every 3 d
SAMPLED = [3, 6, 9, 15, 30]
C0_005 = 935.0  # ug/L, reported initial benzene (0.05% condition)
D_GRID = np.exp(np.linspace(np.log(0.33e-9), np.log(4.29e-9), 9))
K_GRID = (21.0, 24.0, 27.0)
WALLS = (0.2, 0.3, 0.4)
SIGMA, DL = 0.15, 0.24


def load() -> pd.DataFrame:
    return pd.read_csv(CSV, comment="#")


def forward(id_cm, D, K, wall, C0=1.0, soak=3.0):
    m = WallModel(PipeGeometry(id_cm / 2.0, wall), cm2s_to_cm2day(D), K, n_cells=40, grid_stretch=1.5,
                  outer_bc="sink")
    y, _ = simulate_history(m, extraction_history(C0, soak, FULL))
    return dict(zip(FULL, y))


def part_a(df) -> list[dict]:
    rows = []
    for pipe in ("HDPE", "PEX-B"):
        s = df[(df.condition == "0.05pct") & (df["pipe"] == pipe)].set_index("day")
        idc = float(s.id_cm.iloc[0])
        preds = {d: [] for d in [0] + SAMPLED}
        for D, K, w in itertools.product(D_GRID, K_GRID, WALLS):
            f = forward(idc, D, K, w, C0_005)
            for d in preds:
                preds[d].append(f[d])
        central = forward(idc, 2.31e-9, 24.0, 0.3, C0_005)
        for d in [0] + SAMPLED:
            lo, hi = float(np.min(preds[d])), float(np.max(preds[d]))
            meas = float(s.loc[d, "benzene_ug_L"])
            rows.append(dict(pipe=pipe, day=d, measured=meas, pred_central=float(central[d]), band_lo=lo,
                             band_hi=hi, inside_band=bool(lo <= meas <= hi),
                             log_err_central=float(np.log(central[d] / meas))))
    return rows


def part_b(df) -> list[dict]:
    out = []
    tests = lab_chain_tests(FULL)  # tests[i] samples at FULL[i+1]
    by_day = {FULL[i + 1]: t for i, t in enumerate(tests)}
    cal = [3, 6]
    for (cond, pipe), s in df[df.day > 0].groupby(["condition", "pipe"]):
        s = s.set_index("day")
        geom = PipeGeometry(float(s.id_cm.iloc[0]) / 2.0, 0.3)  # wall ASSUMED 0.3 cm (not reported)
        t0 = time.time()
        ens = build_ensemble(geom, Prior(exposure_mode="batch", T_exp_days=(1.0, 60.0)), n_phys=300,
                             n_conc=90, seed=0)
        obs = [(by_day[d], float(s.loc[d, "benzene_ug_L"]), DL) for d in cal]
        diag = update(ens, obs, SIGMA)
        mg = parameter_marginals(ens)
        fc = []
        for d in (9, 15, 30):
            chain = [by_day[x] for x in FULL[1:] if max(cal) < x < d]  # unsampled changeouts before day d
            ps = predictive_summary(ens, by_day[d], qs=(0.05, 0.5, 0.95), extra_schedule=chain)
            q = ps["quantiles"]
            meas = float(s.loc[d, "benzene_ug_L"])
            fc.append(dict(day=d, measured=meas, q05=q[0.05], q50=q[0.5], q95=q[0.95],
                           covered=bool(q[0.05] <= meas <= q[0.95]), log_err_median=float(np.log(q[0.5] / meas))))
        T = mg["T_exp_days"]
        out.append(dict(condition=cond, pipe=pipe, calibration_days=cal, T_exp_posterior_q05_q50_q95=T,
                        true_T_exp_days=3.0, T_exp_interval_contains_truth=bool(T[0] <= 3.0 <= T[2]),
                        C_exp_posterior_q05_q50_q95=mg["C_exp"], true_C_exp=C0_005 if cond == "0.05pct" else None,
                        D_posterior=mg["D_cm2_s"], ess=diag.ess, mismatch=diag.mismatch, best_chi2=diag.best_chi2,
                        warnings=diag.warnings, sigma_used=diag.sigma_used, forecasts=fc,
                        runtime_s=round(time.time() - t0, 2)))
    return out


def main():
    df = load()
    a, b = part_a(df), part_b(df)
    res = dict(source=str(CSV.relative_to(ROOT)), wall_cm_assumed_part_b=0.3, sigma=SIGMA, dl=DL, part_a=a, part_b=b)
    (ROOT / "results" / "independent_huang2018.json").write_text(json.dumps(res, indent=1))
    L = ["# Independent cross-lab test: Huang 2018 (Purdue) benzene release from HDPE and PEX-B",
         "", "Generated by `scripts/independent_huang2018.py` (deterministic). Data: `data/external/huang2018_benzene.csv` "
         "(transcribed from Huang 2018 dissertation, CC BY 4.0; tables reproduced there with WRF permission). "
         "REAL-LAB data from a different laboratory, pipe stock and contaminant matrix (crude-oil water) than EPA's.", "",
         "## A. Blind forward prediction (0.05% condition, C0 = 935 ug/L known; nothing fitted to Huang)", "",
         "EPA parameter ranges only: D 0.33-4.29e-9 cm2/s (pooled 95% PI), K 21-27, wall 0.2-0.4 cm (not reported). "
         "Central = D 2.31e-9, K 24, wall 0.3.", "",
         "| pipe | day | measured ug/L | central pred | band (min-max) | inside band | log(pred/meas) |", "|---|---|---|---|---|---|---|"]
    for r in a:
        L.append(f"| {r['pipe']} | {r['day']} | {r['measured']:g} | {r['pred_central']:.3g} | {r['band_lo']:.3g}-{r['band_hi']:.3g} | "
                 f"{'yes' if r['inside_band'] else 'NO'} | {r['log_err_central']:+.2f} |")
    n_in = sum(r["inside_band"] for r in a)
    rel = [r for r in a if r["day"] > 0]
    L += ["", f"Inside EPA-parameter band: {n_in}/{len(a)} points. Release samples (days 3-30): RMS log error of the central "
          f"prediction {np.sqrt(np.mean([r['log_err_central'] ** 2 for r in rel])):.2f}.", "",
          "## B. Unknown-history inference (engine), calibrate on days 3 and 6, forecast 9, 15, 30", "",
          "Batch-soak prior, exposure duration 1-60 d and concentration 0.01-1e5 ug/L unknown; true duration 3 d. "
          "Wall assumed 0.3 cm. sigma 0.15 (floored to 0.142 if lower), DL 0.24.", "",
          "| series | T_exp 5/50/95% (true 3) | C_exp 5/50/95% | mismatch | ESS | forecasts day: measured [q05, q50, q95] covered |",
          "|---|---|---|---|---|---|"]
    for r in b:
        T = r["T_exp_posterior_q05_q50_q95"]; C = r["C_exp_posterior_q05_q50_q95"]
        f = "; ".join(f"d{x['day']}: {x['measured']:g} [{x['q05']:.3g}, {x['q50']:.3g}, {x['q95']:.3g}] {'Y' if x['covered'] else 'N'}"
                      for x in r["forecasts"])
        L.append(f"| {r['condition']} {r['pipe']} | {T[0]:.1f}/{T[1]:.1f}/{T[2]:.1f} | {C[0]:.3g}/{C[1]:.3g}/{C[2]:.3g} | "
                 f"{r['mismatch']} | {r['ess']:.0f} | {f} |")
    cov = [x["covered"] for r in b for x in r["forecasts"]]
    L += ["", f"Forecast 90% interval coverage: {sum(cov)}/{len(cov)}.", "", "Warnings per series:"]
    for r in b:
        L.append(f"- {r['condition']} {r['pipe']}: " + (" | ".join(r["warnings"]) or "none"))
    L += ["", "## Caveats", "",
          "- Benzene was one component of crude-oil-contaminated water; co-solutes and an oily film may alter uptake/release.",
          "- Wall thickness, temperature and segment length are not reported; values are triplicate means without per-sample data.",
          "- Day-3 release samples may include residual contaminated water not removed by the ~200 mL rinse.",
          "- This is a lab test of the model and the inference, not field validation."]
    (ROOT / "results" / "independent_huang2018.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
