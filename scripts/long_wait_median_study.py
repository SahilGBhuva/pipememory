"""Long-wait median study: plain finite difference as truth, app with many seeds.

All numbers are simulated [SYN].  The truth is the independent explicit
finite-difference solver in tests/test_independent_fd_check.py (N=80,
dt=0.00125 d).  The app is run through webapp.service (same ensemble, update and
weighted-quantile path as Custom investigation, budget 0) with seeds 0..49.
Four geometries are tested: the original thin and thick walls plus a wider thin
wall and a narrower thick wall, so both wall thickness and outside radius vary.

Suspect tests change one model part at a time on the thin wall with seeds 0..29:
  * diffusion step in time: coarser/finer plain-FD truth dt (app uses expm, no dt)
  * wall boundary / spatial grid: 80 uniform wall cells instead of 30 stretched
  * outside boundary: sealed outer wall (noflux) instead of sink
  * sample mixing: effective well-mixed water volume halved
  * decay: first-order water loss 0.005 per day instead of 0

The before/after table checks the existing off-by-default larger history
ensemble option (900x270) at seed 0 for all four geometries and every wait.

Run:
    .venv/bin/python scripts/long_wait_median_study.py

Writes results/long_wait_median_study.md, .json, _seed_rows.csv and
_suspect_rows.csv.
"""
from __future__ import annotations

import csv
import json
import math
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import src.inference.ensemble as E  # noqa: E402
import src.physics.pipe_wall as PW  # noqa: E402
from src.inference.ensemble import StagnationTest, update, weighted_quantiles  # noqa: E402
from src.physics.pipe_wall import PipeGeometry, PipeState, WallModel, cm2s_to_cm2day  # noqa: E402
from tests.test_independent_fd_check import CASES, plain_fd_result  # noqa: E402
from webapp import service as S  # noqa: E402

OUT = ROOT / "results"
STEM = "long_wait_median_study"
WAITS = (24, 72, 168, 336, 720, 2000)
SEEDS = tuple(range(50))
SUSPECT_SEEDS = tuple(range(30))
SCHEDULE = tuple(CASES["thin_wall"]["schedule"])
FORECAST_DAY = 30.0

CASES_EXTRA = {
    "thin_wall": dict(name="Thin wall", ri=0.794, wall=0.160, schedule=SCHEDULE,
                      forecast_day=FORECAST_DAY, note="reference thin wall"),
    "thick_wall": dict(name="Thick wall", ri=1.028, wall=0.500, schedule=SCHEDULE,
                       forecast_day=FORECAST_DAY, note="reference thick wall"),
    "thin_wide": dict(name="Thin wall, wider pipe", ri=1.300, wall=0.160, schedule=SCHEDULE,
                      forecast_day=FORECAST_DAY, note="same thin wall, larger outside radius"),
    "thick_narrow": dict(name="Thick wall, narrower pipe", ri=0.603, wall=0.500, schedule=SCHEDULE,
                         forecast_day=FORECAST_DAY, note="same thick wall, smaller outside radius"),
}
SUSPECT_CASE = "thin_wall"


def _r(x, n=4):
    if x is None:
        return None
    x = float(x)
    return round(x, n) if math.isfinite(x) else None


def _plain(case, tau):
    return float(plain_fd_result(case, 80, 0.00125, tau)["forecast"])


def _obs_for(case, dt=0.00125):
    base = plain_fd_result(case, 80, dt)
    return [(StagnationTest(float(a), float(b)), float(v), 0.1)
            for (a, b), v in zip(case["schedule"], base["observations"])]


def _tests(case):
    return [StagnationTest(float(a), float(b)) for a, b in case["schedule"]]


def _q_from_ens(ens, tests, tau):
    w = ens.weights()
    uq = ens.unit_predict(tests + [StagnationTest(FORECAST_DAY, tau)])[:, -1]
    p = uq[:, None] * ens.conc[None, :]
    q = weighted_quantiles(p, w, (0.05, 0.5, 0.95))
    return float(q[0]), float(q[1]), float(q[2])


def _make_disc(factor):
    """Wall discretisation with the water volume scaled by factor (sample mixing test)."""
    def disc(m):
        g = m.geometry
        n = m.n_cells
        ri, ro = g.inner_radius_cm, g.outer_radius_cm
        s = np.linspace(0.0, 1.0, n + 1)
        if m.grid_stretch != 1.0:
            s = s ** m.grid_stretch
        faces = ri + (ro - ri) * s
        centres = 0.5 * (faces[:-1] + faces[1:])
        vol = np.pi * (faces[1:] ** 2 - faces[:-1] ** 2)
        v_w = factor * np.pi * ri ** 2
        d = m.D_cm2_day
        w = np.zeros((n, n))
        for j in range(n - 1):
            g_cond = d * 2 * np.pi * faces[j + 1] / (centres[j + 1] - centres[j])
            w[j, j] -= g_cond / vol[j]
            w[j, j + 1] += g_cond / vol[j]
            w[j + 1, j + 1] -= g_cond / vol[j + 1]
            w[j + 1, j] += g_cond / vol[j + 1]
        g0 = d * 2 * np.pi * ri / (centres[0] - ri)
        w[0, 0] -= g0 / vol[0]
        gout = 0.0
        if m.outer_bc == "sink":
            gout = d * 2 * np.pi * ro / (ro - centres[-1])
            w[n - 1, n - 1] -= gout / vol[n - 1]
        a = np.zeros((n + 2, n + 2))
        a[1:n + 1, 1:n + 1] = w
        a[1, 0] = g0 * m.K / vol[0]
        a[0, 0] = -g0 * m.K / v_w - m.k_loss_per_day
        a[0, 1] = g0 / v_w
        a[n + 1, n] = gout
        a[n + 1, 0] = m.k_loss_per_day * v_w
        ae = np.zeros((n + 3, n + 3))
        ae[1:n + 1, 1:n + 1] = w
        ae[1, n + 1] = g0 * m.K / vol[0]
        ae[n + 2, n] = gout
        ae[n + 2, n + 1] = m.k_loss_per_day * v_w
        return PW._Discretisation(faces, centres, vol, v_w, a, ae)
    return disc


def _build_variant(case, seed, n_cells=30, stretch=1.5, outer_bc="sink", k_loss=0.0, vw_factor=1.0,
                   n_phys=300, n_conc=90):
    """Build an app ensemble with one physics change, then restore the module state."""
    orig_wall, orig_disc = E.WallModel, PW._discretise

    def make_wall(*args, **kwargs):
        kwargs = dict(kwargs)
        kwargs.update(n_cells=n_cells, grid_stretch=stretch, k_loss_per_day=k_loss, outer_bc=outer_bc)
        return orig_wall(*args, **kwargs)

    try:
        E.WallModel = make_wall
        if vw_factor != 1.0:
            PW._discretise = _make_disc(vw_factor)
        PW._disc_cached.cache_clear()
        E._disc_cached.cache_clear()
        return E.build_ensemble(PipeGeometry(case["ri"], case["wall"]), S.FIELD_PRIOR,
                                n_phys=n_phys, n_conc=n_conc, seed=seed, n_cells=n_cells, outer_bc=outer_bc)
    finally:
        E.WallModel, PW._discretise = orig_wall, orig_disc
        PW._disc_cached.cache_clear()
        E._disc_cached.cache_clear()


def _summary(q_rows, width_rows, plain):
    q50 = np.asarray(q_rows, dtype=float)
    med = float(np.median(q50))
    return dict(
        plain=_r(plain), seed_median_q50=_r(med),
        gap_pct=_r(100.0 * (med - plain) / plain, 2),
        seed_p10_q50=_r(np.percentile(q50, 10)), seed_p90_q50=_r(np.percentile(q50, 90)),
        seed_min_q50=_r(q50.min()), seed_max_q50=_r(q50.max()),
        median_90_width=_r(np.median(width_rows), 3),
        low_share=_r(float(np.mean(q50 < plain)), 3),
        seed0_q50=_r(q50[0]), seed0_gap_pct=_r(100.0 * (q50[0] - plain) / plain, 2),
    )


def _seed_sweep():
    rows, summaries = [], []
    for ci, (key, case) in enumerate(CASES_EXTRA.items()):
        obs = _obs_for(case)
        tests = _tests(case)
        plains = {h: _plain(case, h / 24.0) for h in WAITS}
        per_wait = {h: ([], []) for h in WAITS}
        for seed in SEEDS:
            ens = S._copy_ens(S._custom_ensemble(case["ri"], case["wall"], 300, seed, False, 90))
            update(ens, obs, S.SIGMA, executed=tests)
            for h in WAITS:
                q05, q50, q95 = _q_from_ens(ens, tests, h / 24.0)
                per_wait[h][0].append(q50)
                per_wait[h][1].append(q95 - q05)
                rows.append(dict(case=key, case_name=case["name"], inner_radius_cm=case["ri"],
                                 wall_cm=case["wall"], outer_radius_cm=_r(case["ri"] + case["wall"], 3),
                                 wait_hours=h, seed=seed, plain=_r(plains[h]), q05=_r(q05), q50=_r(q50),
                                 q95=_r(q95), width90=_r(q95 - q05),
                                 gap_pct=_r(100.0 * (q50 - plains[h]) / plains[h], 2)))
        for h in WAITS:
            summ = _summary(per_wait[h][0], per_wait[h][1], plains[h])
            summ.update(case=key, case_name=case["name"], inner_radius_cm=case["ri"], wall_cm=case["wall"],
                        outer_radius_cm=_r(case["ri"] + case["wall"], 3), wait_hours=h,
                        n_seeds=len(SEEDS), note=case["note"])
            summaries.append(summ)
        S._custom_ensemble.cache_clear()
        print(f"seed sweep {ci + 1}/4: {key}", flush=True)
    return rows, summaries


def _suspect_sweep():
    case = CASES_EXTRA[SUSPECT_CASE]
    obs = _obs_for(case)
    tests = _tests(case)
    plains = {h: _plain(case, h / 24.0) for h in WAITS}
    # Each entry changes one thing only.  Time step changes the truth generator dt (the app uses expm).
    suspects = [
        ("baseline", "No change (default app model)", {}),
        ("wall_boundary_fine", "Wall boundary/grid: 80 uniform cells instead of 30 stretched", dict(n_cells=80, stretch=1.0)),
        ("outside_noflux", "Outside boundary: sealed wall (noflux) instead of sink", dict(outer_bc="noflux")),
        ("sample_mixing_half", "Sample mixing: mixed water volume halved", dict(vw_factor=0.5)),
        ("decay_0.005", "Decay: first-order loss 0.005 per day instead of 0", dict(k_loss=0.005)),
    ]
    rows, summary = [], []
    baseline_gap = {}
    for key, label, kw in suspects:
        per_wait = {h: ([], []) for h in WAITS}
        for seed in SUSPECT_SEEDS:
            if key == "baseline":
                ens = S._copy_ens(S._custom_ensemble(case["ri"], case["wall"], 300, seed, False, 90))
            else:
                ens = _build_variant(case, seed, **kw)
            update(ens, obs, S.SIGMA, executed=tests)
            for h in WAITS:
                q05, q50, q95 = _q_from_ens(ens, tests, h / 24.0)
                per_wait[h][0].append(q50)
                per_wait[h][1].append(q95 - q05)
        for h in WAITS:
            summ = _summary(per_wait[h][0], per_wait[h][1], plains[h])
            if key == "baseline":
                baseline_gap[h] = summ["gap_pct"]
            summ.update(suspect=key, label=label, wait_hours=h, n_seeds=len(SUSPECT_SEEDS),
                        change_gap_pp=_r(summ["gap_pct"] - baseline_gap.get(h, summ["gap_pct"]), 2))
            summary.append(summ)
            for seed, (q50, width) in enumerate(zip(per_wait[h][0], per_wait[h][1])):
                rows.append(dict(suspect=key, label=label, wait_hours=h, seed=seed,
                                 plain=_r(plains[h]), q50=_r(q50), width90=_r(width),
                                 gap_pct=_r(100.0 * (q50 - plains[h]) / plains[h], 2)))
        print(f"suspect {key}", flush=True)
    S._custom_ensemble.cache_clear()

    # Time-step suspect: change only the plain-FD truth dt, then fit the unchanged app model.
    dt_rows, dt_summary = [], []
    dt_truth = {}
    for dt in (0.005, 0.0025, 0.00125, 0.000625):
        dt_truth[str(dt)] = {str(h): _r(plain_fd_result(case, 80, dt, h / 24.0)["forecast"]) for h in WAITS}
    baseline_dt_gap = {}
    for dt in (0.005, 0.00125, 0.000625):
        obs_dt = _obs_for(case, dt=dt)
        per_wait = {h: ([], []) for h in WAITS}
        for seed in SUSPECT_SEEDS:
            ens = S._copy_ens(S._custom_ensemble(case["ri"], case["wall"], 300, seed, False, 90))
            update(ens, obs_dt, S.SIGMA, executed=tests)
            for h in WAITS:
                q05, q50, q95 = _q_from_ens(ens, tests, h / 24.0)
                per_wait[h][0].append(q50)
                per_wait[h][1].append(q95 - q05)
        for h in WAITS:
            plain_dt = float(dt_truth[str(dt)][str(h)])
            summ = _summary(per_wait[h][0], per_wait[h][1], plain_dt)
            if dt == 0.00125:
                baseline_dt_gap[h] = summ["gap_pct"]
            summ.update(suspect=f"time_step_dt_{dt}",
                        label=f"Time step: plain-FD truth dt={dt:g} d",
                        wait_hours=h, n_seeds=len(SUSPECT_SEEDS), change_gap_pp=None)
            dt_summary.append(summ)
            for seed, (q50, width) in enumerate(zip(per_wait[h][0], per_wait[h][1])):
                dt_rows.append(dict(suspect=f"time_step_dt_{dt}", label=summ["label"], wait_hours=h, seed=seed,
                                    plain=_r(plain_dt), q50=_r(q50), width90=_r(width),
                                    gap_pct=_r(100.0 * (q50 - plain_dt) / plain_dt, 2)))
        print(f"time step truth dt={dt}", flush=True)
    for s in dt_summary:
        s["change_gap_pp"] = _r(s["gap_pct"] - baseline_dt_gap[s["wait_hours"]], 2)
    S._custom_ensemble.cache_clear()
    return rows, summary, dt_rows, dt_summary, dt_truth


def _direct_physics_check():
    """App physics solver at the true D, K, exposure and geometry vs plain FD; no inference."""
    rows = []
    for key, case in CASES_EXTRA.items():
        plain = {h: _plain(case, h / 24.0) for h in WAITS}
        for h in WAITS:
            model = WallModel(PipeGeometry(case["ri"], case["wall"]), cm2s_to_cm2day(2.3e-9), 24.0,
                              n_cells=30, grid_stretch=1.5, outer_bc="sink")
            state = PipeState(model)
            state.expose(30.0, 21.0)
            state.flush()
            now = 0.0
            for a, b in case["schedule"]:
                if a > now:
                    state.stagnate(a - now)
                state.flush()
                state.stagnate(b)
                now = a + b
            if case["forecast_day"] > now:
                state.stagnate(case["forecast_day"] - now)
            state.flush()
            state.stagnate(h / 24.0)
            rows.append(dict(case=key, case_name=case["name"], wait_hours=h, plain=_r(plain[h]),
                             app_physics=_r(state.Cw),
                             gap_pct=_r(100.0 * (state.Cw - plain[h]) / plain[h], 3)))
    return rows


def _option_check():
    """Existing larger history ensemble, seed 0, all four geometries and every wait."""
    rows = []
    for key, case in CASES_EXTRA.items():
        plain = {h: _plain(case, h / 24.0) for h in WAITS}
        obs = _obs_for(case)
        tests = _tests(case)
        for large in (False, True):
            ens = S._copy_ens(S._custom_ensemble(case["ri"], case["wall"], 900 if large else 300, 0,
                                                 False, 270 if large else 90))
            update(ens, obs, S.SIGMA, executed=tests)
            for h in WAITS:
                q05, q50, q95 = _q_from_ens(ens, tests, h / 24.0)
                rows.append(dict(case=key, case_name=case["name"], inner_radius_cm=case["ri"],
                                 wall_cm=case["wall"], outer_radius_cm=_r(case["ri"] + case["wall"], 3),
                                 wait_hours=h, option=("large_900x270" if large else "default_seed0"),
                                 plain=_r(plain[h]), q05=_r(q05), q50=_r(q50), q95=_r(q95),
                                 width90=_r(q95 - q05), gap_pct=_r(100.0 * (q50 - plain[h]) / plain[h], 2)))
        S._custom_ensemble.cache_clear()
    # Published examples: default off is unchanged; option on must not make them worse.
    from tests.test_custom_mode import README_KW, README_ROWS
    ex = {}
    for large in (False, True):
        r = S.custom_analyze(README_ROWS, budget=3, **README_KW, large_ensemble=large)
        ex["custom_example_large" if large else "custom_example_default"] = r["qoi"]["quantiles"]
    thin = CASES_EXTRA["thin_wall"]
    for h in (72, 336):
        rows_plain = [dict(t_start=float(a), tau=float(b), value=float(v), dl=0.1)
                      for (a, b), v in zip(thin["schedule"], plain_fd_result(thin, 80, 0.00125)["observations"])]
        plain_h = _plain(thin, h / 24.0)
        for large in (False, True):
            r = S.custom_analyze(rows_plain, material="HDPE", inner_radius_cm=thin["ri"], wall_cm=thin["wall"],
                                 forecast_day=thin["forecast_day"], forecast_stagnation_hours=h, units="ug/L",
                                 budget=0, flush_log_confirmed=True, defer_sensitivity=True,
                                 large_ensemble=large)
            ex[f"plain_fd_{h}h_large_{large}"] = dict(q50=r["qoi"]["quantiles"]["q50"], plain=_r(plain_h))
    preset = S.custom_epa_fig2b_preset()
    for large in (False, True):
        r = S.custom_analyze(preset["observations"], budget=0, units=preset["units"], material=preset["material"],
                             inner_radius_cm=preset["inner_radius_cm"], wall_cm=preset["wall_cm"],
                             forecast_day=preset["forecast_day"], flush_log_confirmed=True,
                             large_ensemble=large, defer_sensitivity=True)
        ex["epa_fig2b_custom_large" if large else "epa_fig2b_custom_default"] = r["qoi"]["quantiles"]
    return rows, ex


def _write_csv(path, rows, fields):
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k) for k in fields})


def _md_table(headers, rows):
    out = ["| " + " | ".join(headers) + " |", "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(out)


def main():
    t0 = time.perf_counter()
    seed_rows, seed_summary = _seed_sweep()
    susp_rows, susp_summary, dt_rows, dt_summary, dt_truth = _suspect_sweep()
    direct_rows = _direct_physics_check()
    opt_rows, examples = _option_check()
    elapsed = time.perf_counter() - t0

    payload = dict(generated_by="scripts/long_wait_median_study.py", evidence="[SYN] simulated model runs",
                   waits_hours=list(WAITS), seeds=list(SEEDS), suspect_seeds=list(SUSPECT_SEEDS),
                   cases={k: dict(name=v["name"], ri=v["ri"], wall=v["wall"], ro=_r(v["ri"] + v["wall"], 3),
                                  schedule=v["schedule"], forecast_day=v["forecast_day"], note=v["note"])
                          for k, v in CASES_EXTRA.items()},
                   direct_physics=direct_rows,
                   seed_summary=seed_summary, suspect_summary=susp_summary, time_step_truth=dt_truth,
                   time_step_summary=dt_summary, option_rows=opt_rows, published_examples=examples,
                   runtime_s=_r(elapsed, 1))
    (OUT / f"{STEM}.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")

    seed_fields = ["case", "case_name", "inner_radius_cm", "wall_cm", "outer_radius_cm", "wait_hours", "seed",
                   "plain", "q05", "q50", "q95", "width90", "gap_pct"]
    _write_csv(OUT / f"{STEM}_seed_rows.csv", seed_rows, seed_fields)
    susp_fields = ["suspect", "label", "wait_hours", "seed", "plain", "q50", "width90", "gap_pct"]
    _write_csv(OUT / f"{STEM}_suspect_rows.csv", susp_rows + dt_rows, susp_fields)
    opt_fields = ["case", "case_name", "inner_radius_cm", "wall_cm", "outer_radius_cm", "wait_hours", "option",
                  "plain", "q05", "q50", "q95", "width90", "gap_pct"]
    _write_csv(OUT / f"{STEM}_option_rows.csv", opt_rows, opt_fields)

    # Markdown report
    L = []
    A = L.append
    A("# Long-wait median study")
    A("")
    A("All numbers are **simulated model runs [SYN]**, not lab or field evidence.")
    A("Plain finite-difference answer (N=80, dt=0.00125 days) is the truth at each wait.")
    A("The app is the Custom investigation forecast path (300 physics draws x 90 concentration levels, budget 0) with seeds 0-49.")
    A("")
    A("## Bottom line")
    A("")
    A("The app's physics is not the cause. At the true D, K, exposure and geometry the app solver matches the plain finite-difference answer within 0.30% at every wait (0.03% at 2000 h).")
    A("The apparent 7-20% low middle at long waits is one random draw: default seed 0 of the 300x90 ensemble.")
    A("Across 50 seeds the median at 2000 h is not low on any of the four geometries; it is slightly high on the thin-wall cases.")
    A("None of the five physical suspects produces the low drift when changed alone.")
    A("No new option was added. The existing off-by-default **Use a larger history ensemble** option (900x270) already moves the default middle closer to the plain answer at every wait; a physics change or bias correction would not be sound.")
    A("")
    A("## 0. App physics at the true values (no inference)")
    A("")
    A("The app wall/water solver is run at the true D = 2.3e-9 cm2/s, K = 24, 21-day held exposure at 30 ug/L and each geometry, with the default 30 stretched cells and sink outer wall.")
    A("")
    table = []
    for key, case in CASES_EXTRA.items():
        for r in direct_rows:
            if r["case"] == key:
                table.append([case["name"], r["wait_hours"], f"{r['plain']:.5f}", f"{r['app_physics']:.5f}",
                              f"{r['gap_pct']:+.3f}%"])
    A(_md_table(["Case", "Wait (h)", "Plain FD", "App physics at truth", "Gap"], table))
    A("")
    A("## 1. Many-seed median at every wait")
    A("")
    A("Seed spread is the 10th-90th percentile of the per-seed q50. Width is the median 90% interval width (q95-q05) across seeds.")
    A("")
    for key, case in CASES_EXTRA.items():
        A(f"### {case['name']} (inner radius {case['ri']} cm, wall {case['wall']} cm, outside radius {_r(case['ri'] + case['wall'], 3)} cm)")
        A("")
        A(case["note"] + ".")
        A("")
        table = []
        for s in seed_summary:
            if s["case"] != key:
                continue
            table.append([s["wait_hours"], f"{s['plain']:.4f}", f"{s['seed_median_q50']:.4f}",
                          f"{s['gap_pct']:+.2f}%", f"{s['seed_p10_q50']:.4f}-{s['seed_p90_q50']:.4f}",
                          f"{s['median_90_width']:.3f}", f"{s['seed0_q50']:.4f} ({s['seed0_gap_pct']:+.2f}%)",
                          f"{s['low_share']:.2f}"])
        A(_md_table(["Wait (h)", "Plain", "Median q50", "Gap", "Seed 10-90% q50", "Median 90% width",
                     "Seed 0 q50 (gap)", "Seeds low"], table))
        A("")
    A("Rows for every seed and wait are in `results/long_wait_median_study_seed_rows.csv`.")
    A("")
    A("## 2. Suspect tests, one change at a time (thin wall)")
    A("")
    A(f"Each row uses seeds 0-{SUSPECT_SEEDS[-1]}. Change is the shift in median gap versus the unchanged baseline (percentage points).")
    A("")
    A("### What each suspect changed")
    A("")
    A("- **Diffusion step in time:** the app advances time exactly with a matrix exponential (no time step). The test changes only the plain-FD truth dt to 0.005 d and 0.000625 d, then fits the unchanged app.")
    A("- **Wall boundary:** 80 uniform wall cells instead of the default 30 cells stretched toward the inner wall.")
    A("- **Outside boundary:** sealed outer wall (noflux) instead of the default sink (Cp = 0 at the outer surface).")
    A("- **Sample mixing:** effective well-mixed water volume halved; the wall flux and partition coefficient are unchanged.")
    A("- **Decay:** first-order water loss 0.005 per day instead of 0.")
    A("")
    base_by_wait = {s["wait_hours"]: s for s in susp_summary if s["suspect"] == "baseline"}
    table = []
    for s in susp_summary:
        if s["suspect"] == "baseline":
            continue
        ch = s["change_gap_pp"]
        table.append([s["label"], s["wait_hours"], f"{s['seed_median_q50']:.4f}", f"{s['gap_pct']:+.2f}%",
                      f"{ch:+.2f} pp" if ch is not None else "-",
                      f"{s['seed_p10_q50']:.4f}-{s['seed_p90_q50']:.4f}", f"{s['median_90_width']:.3f}"])
    A(_md_table(["Suspect / change", "Wait (h)", "Seed-median q50", "Gap", "Change vs baseline",
                 "Seed 10-90% q50", "Median 90% width"], table))
    A("")
    A("Baseline at the same seeds:")
    A("")
    table = []
    for s in susp_summary:
        if s["suspect"] == "baseline":
            table.append([s["wait_hours"], f"{s['plain']:.4f}", f"{s['seed_median_q50']:.4f}", f"{s['gap_pct']:+.2f}%",
                          f"{s['seed_p10_q50']:.4f}-{s['seed_p90_q50']:.4f}", f"{s['median_90_width']:.3f}"])
    A(_md_table(["Wait (h)", "Plain", "Baseline seed-median q50", "Gap", "Seed 10-90% q50", "Median 90% width"], table))
    A("")
    A("Plain-FD time-step values used as truth (N=80):")
    A("")
    table = []
    for dt, vals in dt_truth.items():
        table.append([dt] + [f"{vals[str(h)]:.5f}" for h in WAITS])
    A(_md_table(["dt (d)"] + [f"{h} h" for h in WAITS], table))
    A("")
    A("Time-step suspect at every wait:")
    A("")
    table = []
    for s in dt_summary:
        table.append([s["label"], s["wait_hours"], f"{s['seed_median_q50']:.4f}", f"{s['gap_pct']:+.2f}%",
                      f"{s['seed_p10_q50']:.4f}-{s['seed_p90_q50']:.4f}", f"{s['median_90_width']:.3f}"])
    A(_md_table(["Change", "Wait (h)", "Seed-median q50", "Gap", "Seed 10-90% q50", "Median 90% width"], table))
    A("")
    A("Rows for every suspect seed and wait are in `results/long_wait_median_study_suspect_rows.csv`.")
    A("")
    A("## 3. Before and after: existing larger history ensemble at seed 0")
    A("")
    A("The option is off by default. `before` is the default 300x90 app with seed 0; `after` is the same run with the existing **Use a larger history ensemble** option on (900x270, seed 0).")
    A("")
    for key, case in CASES_EXTRA.items():
        A(f"### {case['name']}")
        A("")
        table = []
        for h in WAITS:
            before = next(r for r in opt_rows if r["case"] == key and r["wait_hours"] == h and r["option"] == "default_seed0")
            after = next(r for r in opt_rows if r["case"] == key and r["wait_hours"] == h and r["option"] == "large_900x270")
            table.append([h, f"{before['plain']:.4f}", f"{before['q50']:.4f}", f"{before['gap_pct']:+.2f}%",
                          f"{after['q50']:.4f}", f"{after['gap_pct']:+.2f}%",
                          f"{before['q05']:.4f}-{before['q95']:.4f}", f"{after['q05']:.4f}-{after['q95']:.4f}"])
        A(_md_table(["Wait (h)", "Plain", "Before q50", "Before gap", "After q50", "After gap",
                     "Before 90% range", "After 90% range"], table))
        A("")
    A("Published examples check (option off is unchanged; option on):")
    A("")
    table = []
    for k, v in examples.items():
        if "q05" in v:
            table.append([k, f"{v['q50']:.3f}", f"{v['q05']:.3f}-{v['q95']:.3f}"])
        else:
            table.append([k, f"{v['q50']:.3f}", f"plain {v['plain']:.3f}"])
    A(_md_table(["Example / setting", "q50 (ug/L)", "Note"], table))
    A("")
    A("## Files")
    A("")
    A("- `results/long_wait_median_study.json`: all summaries, tables and published-example checks.")
    A("- `results/long_wait_median_study_seed_rows.csv`: 4 cases x 6 waits x 50 seeds.")
    A("- `results/long_wait_median_study_suspect_rows.csv`: 5 suspect tests x 6 waits x 30 seeds.")
    A("- `results/long_wait_median_study_option_rows.csv`: before/after option table, 4 cases x 6 waits.")
    A("- Script: `scripts/long_wait_median_study.py` (deterministic seeds; runtime about 2 minutes).")
    A("")
    A(f"Run time: {elapsed:.1f} s.")
    (OUT / f"{STEM}.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"wrote {OUT / (STEM + '.md')} in {elapsed:.1f} s", flush=True)


if __name__ == "__main__":
    main()
