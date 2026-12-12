"""Reproduction and retrospective validation against the public EPA benzene/PE-pipe dataset.

Source data: US EPA, "Sorption modeling data for benzene in polyethylene pipe",
doi:10.23719/1528322 (file bz_pipe_data.xlsx, US public domain), which backs
Haupert et al. (2023) ACS ES&T Water 3(8) 2247-2254, doi:10.1021/acsestwater.3c00040.

Three separate things are done here and must not be conflated:

1. CODE VERIFICATION: our finite-volume / matrix-exponential solver
   (src/physics/pipe_wall.py) is run with the paper's published D and K and
   compared to the paper's own MODEL columns (Fig2a-d, Fig3a-b, Fig4). This
   checks that we implement the same physics; it is not evidence that the
   physics is right.
2. EXPERIMENTAL VALIDATION (retrospective, lab scale): predictions are compared
   to MEASURED concentrations (Fig2a-d), both with the published (D, K) and in a
   calibration / hold-out design (fit log D on early extractions only, predict
   later ones, including weekend-rebound extractions).
3. FIG1 ERROR MODEL: measured vs paper-model concentrations for all 30 pipe
   segments, giving an empirical log-scale sigma and the paper's regression.

Geometry is NOT in the accessible paper (Table S1 unavailable). Inner
diameters follow ASTM D2239 SIDR nominal values; wall thickness and the PEX
inner diameter are INFERRED by matching the paper's model columns (see
`geometry_scan`). Everything here is deterministic (no random numbers).
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats
from scipy.optimize import minimize_scalar

from src.physics.pipe_wall import (
    INCH_CM,
    PipeGeometry,
    WallModel,
    cm2s_to_cm2day,
    extraction_history,
    simulate_history,
)

REPO = Path(__file__).resolve().parents[2]
RAW_XLSX = REPO / "data" / "raw" / "bz_pipe_data.xlsx"
DATASET_DOI = "10.23719/1528322"
PAPER_DOI = "10.1021/acsestwater.3c00040"

# ---------------------------------------------------------------------------
# Geometry assumptions (all lengths in inches unless noted)
# ---------------------------------------------------------------------------
ID_HALF_SIDR = 0.622  # ASTM D2239 1/2" SIDR inside diameter
ID_3Q_SIDR = 0.824  # ASTM D2239 3/4" SIDR inside diameter
PEX_CTS_SDR9_ID = 0.485  # nominal 1/2" CTS SDR-9 PEX (OD 0.625 in, wall 0.070 in)
# Default wall used for all runs. The paper's model columns are reproduced only
# when the wall is thick enough that the outer sink is not felt within ~41 days
# (>= ~0.25-0.3 cm); results are flat above that. 0.4 cm sits on that plateau.
DEFAULT_WALL_CM = 0.40
N_CELLS = 40
GRID_STRETCH = 1.5
WALL_SCAN_CM = [0.137, 0.182, 0.20, 0.22, 0.25, 0.30, 0.40, 0.60, 1.00]
PEX_ID_SCAN_IN = np.round(np.arange(0.400, 0.7001, 0.005), 3)

# Full changeout schedule used in the lab for 2-week soaks with a day-6 sample.
# Fig3/Fig4 sheets omit day 8 but their values match a schedule that includes
# a day-8 changeout (e.g. Fig4 3/4" days 7 and 9 equal Fig2a-model days 7 and 9),
# so those curves are simulated on this schedule and day 8 is not reported.
FULL_SCHEDULE = [0, 1, 2, 3, 6, 7, 8, 9, 10, 13, 14, 15, 16, 17, 20, 21, 22, 23, 24, 27]


@dataclass(frozen=True)
class Fig2Meta:
    sheet: str
    material: str
    size: str
    source: str
    soak_weeks: int
    table1_row: int
    K: float
    D_cm2_s: float
    id_in_nominal: float | None  # None -> scanned (PEX)


FIG2 = [
    Fig2Meta("Fig2a", "HDPE", '3/4"', "A", 2, 4, 26.0, 2.35e-9, ID_3Q_SIDR),
    Fig2Meta("Fig2b", "HDPE", '1/2"', "A", 8, 1, 23.0, 1.48e-9, ID_HALF_SIDR),
    Fig2Meta("Fig2c", "PEX-b", '1/2"', "-", 2, 9, 25.0, 1.84e-9, None),
    # Field-pipe size is not given in the main text; 3/4" SIDR is ASSUMED
    # (it matches the paper model; see geometry scan).
    Fig2Meta("Fig2d", "HDPE", "field (assumed 3/4\")", "field", 2, 8, 23.0, 3.26e-9, ID_3Q_SIDR),
]

# (sheet, column index, label, ID in, D cm2/s, K, soak days)
OTHER_MODEL_CURVES = [
    ("Fig3a", 1, "Low K=21, D=2.31e-9, 3/4in", ID_3Q_SIDR, 2.31e-9, 21.0, 14),
    ("Fig3a", 2, "High K=27, D=2.31e-9, 3/4in", ID_3Q_SIDR, 2.31e-9, 27.0, 14),
    ("Fig3b", 1, "Low D=0.33e-9, K=24, 3/4in", ID_3Q_SIDR, 0.33e-9, 24.0, 14),
    ("Fig3b", 2, "High D=4.29e-9, K=24, 3/4in", ID_3Q_SIDR, 4.29e-9, 24.0, 14),
    ("Fig4", 1, '3/4" D=2.4e-9, K=26', ID_3Q_SIDR, 2.4e-9, 26.0, 14),
    ("Fig4", 2, '1/2" D=2.4e-9, K=26', ID_HALF_SIDR, 2.4e-9, 26.0, 14),
]


# ---------------------------------------------------------------------------
# Data loading
# ---------------------------------------------------------------------------
def load_workbook(path: Path = RAW_XLSX) -> dict[str, pd.DataFrame]:
    return pd.read_excel(path, sheet_name=None)


def fig2_long(book: dict[str, pd.DataFrame]) -> pd.DataFrame:
    rows = []
    for m in FIG2:
        df = book[m.sheet]
        for day, meas, mod in df.iloc[:, :3].itertuples(index=False):
            rows.append(dict(sheet=m.sheet, material=m.material, size=m.size, source=m.source,
                             soak_weeks=m.soak_weeks, table1_row=m.table1_row, day=int(day),
                             c_over_c0_pct_measured=float(meas),
                             c_over_c0_pct_papermodel=float(mod)))
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# Forward model (normalised: C0 = 1 -> output is 100*C/C0; model is linear in C0)
# ---------------------------------------------------------------------------
def simulate_pct(id_in: float, D_cm2_s: float, K: float, soak_days: float, days,
                 wall_cm: float = DEFAULT_WALL_CM) -> np.ndarray:
    """100*Cw/C0 at each requested extraction day.

    If the requested days are a subset of FULL_SCHEDULE that omits intermediate
    changeouts (Fig3/Fig4), the full schedule is simulated and subsampled.
    """
    days = [int(d) for d in days]
    sched = days
    if set(days) <= set(FULL_SCHEDULE) and set(days) != set(FULL_SCHEDULE) and days[-1] == 27 and 6 in days:
        sched = FULL_SCHEDULE
    geom = PipeGeometry(id_in * INCH_CM / 2.0, wall_cm)
    model = WallModel(geom, cm2s_to_cm2day(D_cm2_s), K, n_cells=N_CELLS,
                      grid_stretch=GRID_STRETCH, outer_bc="sink")
    c, _ = simulate_history(model, extraction_history(1.0, soak_days, sched))
    c = 100.0 * c
    idx = {d: i for i, d in enumerate(sched)}
    return np.array([c[idx[d]] for d in days])


def curve_metrics(pred, ref) -> dict:
    pred, ref = np.asarray(pred, float), np.asarray(ref, float)
    lr = np.log(pred / ref)
    rel = pred / ref - 1.0
    return dict(n=int(lr.size), rms_log=float(np.sqrt(np.mean(lr ** 2))),
                mean_log=float(np.mean(lr)), max_abs_rel=float(np.max(np.abs(rel))),
                median_abs_rel=float(np.median(np.abs(rel))))


# ---------------------------------------------------------------------------
# 1. Code verification against the paper's model columns
# ---------------------------------------------------------------------------
def geometry_scan(book) -> dict:
    """Sensitivity of code-verification RMS to the assumed wall and PEX ID."""
    wall = {}
    curves = [(m.sheet, 2, m.sheet, m.id_in_nominal or ID_HALF_SIDR, m.D_cm2_s, m.K, 7 * m.soak_weeks)
              for m in FIG2] + OTHER_MODEL_CURVES
    for sheet, col, label, idin, D, K, soak in curves:
        df = book[sheet]
        days, ref = df.iloc[:, 0].values, df.iloc[:, col].values
        wall[f"{sheet}:{label}" if sheet != label else sheet] = {
            f"{w:.3f}": curve_metrics(simulate_pct(idin, D, K, soak, days, w), ref)["rms_log"]
            for w in WALL_SCAN_CM}
    # PEX inner-diameter scan at the default wall
    pex = FIG2[2]
    df = book[pex.sheet]
    days, ref = df.iloc[:, 0].values, df.iloc[:, 2].values
    pex_rms = [curve_metrics(simulate_pct(i, pex.D_cm2_s, pex.K, 14, days), ref)["rms_log"]
               for i in PEX_ID_SCAN_IN]
    best = int(np.argmin(pex_rms))
    # same 1-D ID scan for the two HDPE 1/2" and field curves (consistency check)
    id_checks = {}
    for m in (FIG2[0], FIG2[1], FIG2[3]):
        dfm = book[m.sheet]
        r = [curve_metrics(simulate_pct(i, m.D_cm2_s, m.K, 7 * m.soak_weeks, dfm.iloc[:, 0].values),
                           dfm.iloc[:, 2].values)["rms_log"] for i in np.round(np.arange(0.4, 1.0001, 0.005), 3)]
        ids = np.round(np.arange(0.4, 1.0001, 0.005), 3)
        id_checks[m.sheet] = dict(best_id_in=float(ids[int(np.argmin(r))]), best_rms_log=float(min(r)),
                                  nominal_id_in=m.id_in_nominal,
                                  rms_log_at_nominal=float(curve_metrics(
                                      simulate_pct(m.id_in_nominal, m.D_cm2_s, m.K, 7 * m.soak_weeks,
                                                   dfm.iloc[:, 0].values), dfm.iloc[:, 2].values)["rms_log"]))
    return dict(
        wall_cm_scan_rms_log=wall,
        nominal_sidr11p5_walls_cm={'1/2"': round(ID_HALF_SIDR * INCH_CM / 11.5, 4),
                                   '3/4"': round(ID_3Q_SIDR * INCH_CM / 11.5, 4)},
        pex_id_scan=dict(id_in=PEX_ID_SCAN_IN.tolist(), rms_log=pex_rms,
                         best_id_in=float(PEX_ID_SCAN_IN[best]), best_rms_log=float(pex_rms[best]),
                         rms_log_at_0p622=float(curve_metrics(
                             simulate_pct(ID_HALF_SIDR, pex.D_cm2_s, pex.K, 14, days), ref)["rms_log"]),
                         rms_log_at_cts_sdr9_0p485=float(curve_metrics(
                             simulate_pct(PEX_CTS_SDR9_ID, pex.D_cm2_s, pex.K, 14, days), ref)["rms_log"])),
        hdpe_id_scan=id_checks,
    )


def code_verification(book, pex_id_in: float) -> list[dict]:
    out = []
    for m in FIG2:
        df = book[m.sheet]
        idin = m.id_in_nominal if m.id_in_nominal else pex_id_in
        pred = simulate_pct(idin, m.D_cm2_s, m.K, 7 * m.soak_weeks, df.iloc[:, 0].values)
        out.append(dict(curve=m.sheet, label=f"{m.material} {m.size} {m.soak_weeks}wk (Table1 row {m.table1_row})",
                        id_in=idin, wall_cm=DEFAULT_WALL_CM, D_cm2_s=m.D_cm2_s, K=m.K,
                        id_inferred=m.id_in_nominal is None or m.source == "field",
                        **curve_metrics(pred, df.iloc[:, 2].values)))
    for sheet, col, label, idin, D, K, soak in OTHER_MODEL_CURVES:
        df = book[sheet]
        pred = simulate_pct(idin, D, K, soak, df.iloc[:, 0].values)
        out.append(dict(curve=f"{sheet}[{df.columns[col].split('[')[-1].rstrip(']')}]", label=label,
                        id_in=idin, wall_cm=DEFAULT_WALL_CM, D_cm2_s=D, K=K, id_inferred=False,
                        **curve_metrics(pred, df.iloc[:, col].values)))
    return out


# ---------------------------------------------------------------------------
# 2. Experimental validation on Fig2 measured data
# ---------------------------------------------------------------------------
LOG10_D_BOUNDS = (-11.0, -7.5)


def fit_log_d(idin, K, soak_days, days, y_meas, fit_scale: bool) -> dict:
    """Least squares on log residuals over log10 D (K fixed).

    fit_scale=True also fits a multiplicative factor on the normalised data
    (equivalent to re-fitting C0), profiled analytically in log space.
    """
    days = np.asarray(days)
    ly = np.log(np.asarray(y_meas, float))

    def resid(log10D):
        lp = np.log(simulate_pct(idin, 10.0 ** log10D, K, soak_days, days))
        r = ly - lp
        s = float(np.mean(r)) if fit_scale else 0.0
        return r - s, s

    res = minimize_scalar(lambda x: float(np.sum(resid(x)[0] ** 2)), bounds=LOG10_D_BOUNDS,
                          method="bounded", options=dict(xatol=1e-5))
    r, s = resid(res.x)
    return dict(log10_D=float(res.x), D_cm2_s=float(10.0 ** res.x), log_scale=s,
                scale=float(math.exp(s)), cal_residuals=r.tolist(),
                at_bound=bool(min(abs(res.x - b) for b in LOG10_D_BOUNDS) < 1e-3))


def _rebound_mask(days_all: np.ndarray, sel: np.ndarray) -> np.ndarray:
    gaps = np.diff(np.concatenate([[days_all[0]], days_all]))
    return (gaps >= 3) & sel


def holdout_experiment(m: Fig2Meta, df: pd.DataFrame, idin: float, cal_max_day: int,
                       fit_scale: bool, fig1_sigma: float) -> dict:
    days = df.iloc[:, 0].values.astype(int)
    y = df.iloc[:, 1].values.astype(float)
    cal = days <= cal_max_day
    hold = days > cal_max_day
    soak = 7 * m.soak_weeks
    fit = fit_log_d(idin, m.K, soak, days[cal], y[cal], fit_scale)
    pred = simulate_pct(idin, fit["D_cm2_s"], m.K, soak, days) * fit["scale"]
    n_par = 2 if fit_scale else 1
    dof = int(cal.sum()) - n_par
    r_cal = np.asarray(fit["cal_residuals"])
    sigma_cal = float(np.sqrt(np.sum(r_cal ** 2) / dof)) if dof > 0 else float("nan")
    lr = np.log(y[hold] / pred[hold])

    def coverage(sigma, q80, q95):
        return dict(sigma_log=sigma, cov80=float(np.mean(np.abs(lr) <= q80 * sigma)),
                    cov95=float(np.mean(np.abs(lr) <= q95 * sigma)))

    rb = _rebound_mask(days, hold)
    lr_rb = np.log(y[rb] / pred[rb])
    return dict(
        sheet=m.sheet, cal_days=days[cal].tolist(), holdout_days=days[hold].tolist(),
        fit_scale=fit_scale, K_fixed=m.K, D_fit_cm2_s=fit["D_cm2_s"], D_table1_cm2_s=m.D_cm2_s,
        D_ratio_fit_over_table1=fit["D_cm2_s"] / m.D_cm2_s, scale_fit=fit["scale"],
        D_fit_at_bound=fit["at_bound"],
        holdout_n=int(hold.sum()),
        holdout_rms_log=float(np.sqrt(np.mean(lr ** 2))),
        holdout_mean_log_meas_over_pred=float(np.mean(lr)),
        holdout_median_abs_rel=float(np.median(np.abs(y[hold] / pred[hold] - 1))),
        holdout_max_abs_rel=float(np.max(np.abs(y[hold] / pred[hold] - 1))),
        rebound_days=days[rb].tolist(),
        rebound_rms_log=float(np.sqrt(np.mean(lr_rb ** 2))) if rb.any() else None,
        rebound_median_abs_rel=float(np.median(np.abs(y[rb] / pred[rb] - 1))) if rb.any() else None,
        # Prediction intervals: log-normal, centred on the prediction (parameter
        # uncertainty ignored). (i) sigma from calibration residuals with
        # Student-t quantiles on dof = n_cal - n_par; (ii) sigma from Fig1 (normal
        # quantiles; NOT independent: Fig1 includes these same pipes).
        pi_calibration_sigma=(coverage(sigma_cal, stats.t.ppf(0.90, dof), stats.t.ppf(0.975, dof))
                              | dict(dof=dof)) if dof > 0 else None,
        pi_fig1_sigma=coverage(fig1_sigma, stats.norm.ppf(0.90), stats.norm.ppf(0.975)),
        predictions=[dict(day=int(d), measured=float(a), predicted=float(p), split="cal" if c else "holdout")
                     for d, a, p, c in zip(days, y, pred, cal)],
    )


def _pool(rows: list[dict]) -> dict:
    """Pool held-out points over the four Fig2 curves (each with its own fit/sigma)."""
    lr, rel, c80, c95, f80, f95 = [], [], [], [], [], []
    for r in rows:
        pc, pf = r["pi_calibration_sigma"], r["pi_fig1_sigma"]
        hold = [p for p in r["predictions"] if p["split"] == "holdout"]
        for p in hold:
            x = math.log(p["measured"] / p["predicted"])
            lr.append(x)
            rel.append(abs(p["measured"] / p["predicted"] - 1))
            if pc:
                c80.append(abs(x) <= stats.t.ppf(0.90, pc["dof"]) * pc["sigma_log"])
                c95.append(abs(x) <= stats.t.ppf(0.975, pc["dof"]) * pc["sigma_log"])
            f80.append(abs(x) <= stats.norm.ppf(0.90) * pf["sigma_log"])
            f95.append(abs(x) <= stats.norm.ppf(0.975) * pf["sigma_log"])
    lr = np.array(lr)
    return dict(n=int(lr.size), rms_log=float(np.sqrt(np.mean(lr ** 2))),
                median_abs_rel=float(np.median(rel)), mean_log_meas_over_pred=float(np.mean(lr)),
                cov80_cal_sigma=float(np.mean(c80)) if c80 else None,
                cov95_cal_sigma=float(np.mean(c95)) if c95 else None,
                cov80_fig1_sigma=float(np.mean(f80)), cov95_fig1_sigma=float(np.mean(f95)))


def published_parameter_errors(book, pex_id_in: float) -> list[dict]:
    out = []
    for m in FIG2:
        df = book[m.sheet]
        idin = m.id_in_nominal if m.id_in_nominal else pex_id_in
        days, y, paper = df.iloc[:, 0].values, df.iloc[:, 1].values, df.iloc[:, 2].values
        pred = simulate_pct(idin, m.D_cm2_s, m.K, 7 * m.soak_weeks, days)
        ours = curve_metrics(pred, y)
        theirs = curve_metrics(paper, y)
        late = days >= 6
        out.append(dict(sheet=m.sheet, ours_vs_measured=ours, papermodel_vs_measured=theirs,
                        ours_vs_measured_days_ge6=curve_metrics(pred[late], y[late])))
    return out


# ---------------------------------------------------------------------------
# 3. Fig1
# ---------------------------------------------------------------------------
def fig1_analysis(book, jump_ratio: float = 4.0) -> dict:
    df = book["Fig1"]
    meas = df.iloc[:, 0].values.astype(float)
    mod = df.iloc[:, 1].values.astype(float)
    starts = [0] + [i for i in range(1, len(mod)) if mod[i] > jump_ratio * mod[i - 1]]
    bounds = list(zip(starts, starts[1:] + [len(mod)]))
    lengths = [b - a for a, b in bounds]
    lr = np.log(meas / mod)
    # per-series residual SD and pooled SD
    per_series_sd = [float(np.std(lr[a:b], ddof=1)) for a, b in bounds]
    reg_meas_on_model = stats.linregress(mod, meas)
    reg_model_on_meas = stats.linregress(meas, mod)

    def reg(r):
        return dict(slope=float(r.slope), slope_se=float(r.stderr), intercept=float(r.intercept),
                    intercept_se=float(r.intercept_stderr), r2=float(r.rvalue ** 2))

    return dict(
        n_points=int(len(mod)), n_series=len(bounds), series_lengths=lengths,
        series_first_model_mgL=[float(mod[a]) for a, _ in bounds],
        series_first_measured_mgL=[float(meas[a]) for a, _ in bounds],
        segmentation_rule=f"new series where model[i] > {jump_ratio} * model[i-1]",
        log_resid_mean=float(np.mean(lr)), log_resid_sd=float(np.std(lr, ddof=1)),
        log_resid_mad_sd=float(1.4826 * np.median(np.abs(lr - np.median(lr)))),
        log_resid_sd_series_median=float(np.median(per_series_sd)),
        log_resid_sd_series_range=[float(min(per_series_sd)), float(max(per_series_sd))],
        log_resid_quantiles={q: float(np.quantile(lr, q)) for q in (0.025, 0.1, 0.5, 0.9, 0.975)},
        regression_x_model_y_measured=reg(reg_meas_on_model),
        regression_x_measured_y_model=reg(reg_model_on_meas),
        paper_reported=dict(slope=1.030, slope_sd=0.006, intercept=-0.35, intercept_sd=0.08, r2=0.980),
    )


# ---------------------------------------------------------------------------
# Orchestration and outputs
# ---------------------------------------------------------------------------
def run_all(book=None) -> dict:
    book = book if book is not None else load_workbook()
    scan = geometry_scan(book)
    pex_id = scan["pex_id_scan"]["best_id_in"]
    verif = code_verification(book, pex_id)
    f1 = fig1_analysis(book)
    pub = published_parameter_errors(book, pex_id)
    holdouts = {}
    for cal_max in (3, 7):
        for fit_scale in (False, True):
            key = f"cal_days_0-{cal_max}_" + ("fit_D_and_C0scale" if fit_scale else "fit_D_only")
            rows = [holdout_experiment(m, book[m.sheet], m.id_in_nominal or pex_id, cal_max,
                                       fit_scale, f1["log_resid_sd"]) for m in FIG2]
            holdouts[key] = dict(per_curve=rows, pooled=_pool(rows))
    return dict(
        meta=dict(dataset_doi=DATASET_DOI, paper_doi=PAPER_DOI,
                  solver="src/physics/pipe_wall.py finite volume + matrix exponential",
                  n_cells=N_CELLS, grid_stretch=GRID_STRETCH, outer_bc="sink",
                  default_wall_cm=DEFAULT_WALL_CM, pex_id_in_inferred=pex_id,
                  units="100*C/C0 (model is linear in C0, so C0 cancels; measured values are "
                        "normalised by the paper's fitted C0)",
                  deterministic=True),
        geometry_scan=scan,
        code_verification=verif,
        published_params_vs_measured=pub,
        holdout=holdouts,
        fig1=f1,
    )


def _fmt(x, nd=3):
    return "n/a" if x is None or (isinstance(x, float) and not np.isfinite(x)) else f"{x:.{nd}f}"


def write_markdown(res: dict, path: Path):
    L = []
    a = L.append
    a("# EPA benzene / PE-pipe reproduction and retrospective validation\n")
    a(f"Data: US EPA dataset doi:{DATASET_DOI} (public domain); paper Haupert et al. 2023, doi:{PAPER_DOI}.")
    a("Generated by `scripts/run_epa_validation.py` (deterministic). All numbers below are code output.\n")
    a("Units: 100*C/C0. The model is linear in C0, so C0 cancels. The measured values in the dataset are "
      "normalised by the paper's *fitted* C0.\n")
    g = res["geometry_scan"]
    a("## 0. Geometry assumptions (inferred; Table S1 not accessible)\n")
    a(f"- 1/2\" HDPE ID {ID_HALF_SIDR} in, 3/4\" HDPE ID {ID_3Q_SIDR} in (ASTM D2239 SIDR nominal). "
      "Field pipe assumed 3/4\" SIDR.")
    a(f"- Wall thickness {DEFAULT_WALL_CM} cm (inferred). Nominal SIDR-11.5 walls "
      f"({g['nominal_sidr11p5_walls_cm']}) do NOT reproduce the paper's model at late days: the outer C=0 sink "
      "is felt and late extractions are underpredicted. RMS log error vs wall (cm):\n")
    walls = list(next(iter(g["wall_cm_scan_rms_log"].values())).keys())
    a("| curve | " + " | ".join(walls) + " |")
    a("|---|" + "---|" * len(walls))
    for k, v in g["wall_cm_scan_rms_log"].items():
        a(f"| {k} | " + " | ".join(_fmt(v[w]) for w in walls) + " |")
    p = g["pex_id_scan"]
    a(f"\n- PEX-b 1/2\" ID scanned against the paper's Fig2c model column: best ID {p['best_id_in']} in "
      f"(RMS log {_fmt(p['best_rms_log'], 4)}); at 0.622 in RMS {_fmt(p['rms_log_at_0p622'], 4)}; at nominal "
      f"CTS SDR-9 0.485 in RMS {_fmt(p['rms_log_at_cts_sdr9_0p485'], 4)}. The best-fit ID is an INFERRED "
      "assumption, consistent with copper-tube-size PEX.")
    a("- 1-D ID scans for HDPE curves (same wall): " + "; ".join(
        f"{k}: best {v['best_id_in']} in (RMS {_fmt(v['best_rms_log'], 4)}) vs nominal {v['nominal_id_in']} in "
        f"(RMS {_fmt(v['rms_log_at_nominal'], 4)})" for k, v in g["hdpe_id_scan"].items()) + "\n")

    a("## 1. Code verification (agreement with the PUBLISHED MODEL, not with experiments)\n")
    a("| curve | label | ID in | D cm2/s | K | RMS log err | max rel err |")
    a("|---|---|---|---|---|---|---|")
    for c in res["code_verification"]:
        a(f"| {c['curve']} | {c['label']} | {c['id_in']}{' (inferred)' if c['id_inferred'] else ''} | "
          f"{c['D_cm2_s']:.3g} | {c['K']:g} | {_fmt(c['rms_log'], 4)} | {_fmt(c['max_abs_rel'], 4)} |")
    a("\nFig3/Fig4 sheets omit day 8; they are simulated with a day-8 changeout (the published values "
      "match that schedule) and day 8 is not compared.\n")

    a("## 2a. Published (D, K) vs MEASURED Fig2 data\n")
    a("| sheet | ours RMS log | ours median abs rel | ours max abs rel | ours bias (mean log pred/meas) | "
      "paper-model RMS log | ours RMS log, days>=6 |")
    a("|---|---|---|---|---|---|---|")
    for r in res["published_params_vs_measured"]:
        o, t = r["ours_vs_measured"], r["papermodel_vs_measured"]
        a(f"| {r['sheet']} | {_fmt(o['rms_log'])} | {_fmt(o['median_abs_rel'])} | {_fmt(o['max_abs_rel'])} | "
          f"{_fmt(o['mean_log'])} | {_fmt(t['rms_log'])} | {_fmt(r['ours_vs_measured_days_ge6']['rms_log'])} |")
    a("\nNote: the published D and C0 were fitted by the paper to these same data, so this is a goodness-of-fit, "
      "not a prediction.\n")

    a("## 2b. Calibration / hold-out (K fixed at Table 1 batch value; fit log10 D on early days only)\n")
    a("Prediction intervals are log-normal around the point prediction (parameter uncertainty ignored). "
      "'cal-sigma' = SD of calibration log residuals (dof = n_cal - n_params, Student-t quantiles); "
      "'Fig1-sigma' = pooled Fig1 log residual SD (normal quantiles; not independent of these pipes). "
      "'fit_D_only' keeps the paper's C0 normalisation (mild leakage: that C0 was fitted on all days); "
      "'fit_D_and_C0scale' also refits a multiplicative C0 factor on the calibration days (no leakage).\n")
    a("Pooled over the four curves (held-out points only):\n")
    a("| variant | n | RMS log | median abs rel | bias | cov80/95 cal-sigma | cov80/95 Fig1-sigma |")
    a("|---|---|---|---|---|---|---|")
    for key, v in res["holdout"].items():
        q = v["pooled"]
        a(f"| {key} | {q['n']} | {_fmt(q['rms_log'])} | {_fmt(q['median_abs_rel'])} | "
          f"{_fmt(q['mean_log_meas_over_pred'])} | {_fmt(q['cov80_cal_sigma'], 2)}/{_fmt(q['cov95_cal_sigma'], 2)} | "
          f"{_fmt(q['cov80_fig1_sigma'], 2)}/{_fmt(q['cov95_fig1_sigma'], 2)} |")
    a("")
    for key, v in res["holdout"].items():
        rows = v["per_curve"]
        a(f"### {key}\n")
        a("| sheet | D fit (x1e-9) | D Table1 | C0 scale | n hold | RMS log | median abs rel | max abs rel | "
          "bias (mean log meas/pred) | rebound days | rebound RMS log | cal-sigma | cov80/95 (cal-sigma) | "
          "cov80/95 (Fig1-sigma) |")
        a("|" + "---|" * 14)
        for r in rows:
            pc = r["pi_calibration_sigma"]
            pf = r["pi_fig1_sigma"]
            a(f"| {r['sheet']} | {r['D_fit_cm2_s'] * 1e9:.2f}{' (at bound)' if r['D_fit_at_bound'] else ''} | "
              f"{r['D_table1_cm2_s'] * 1e9:.2f} | {r['scale_fit']:.3f} | {r['holdout_n']} | "
              f"{_fmt(r['holdout_rms_log'])} | {_fmt(r['holdout_median_abs_rel'])} | {_fmt(r['holdout_max_abs_rel'])} | "
              f"{_fmt(r['holdout_mean_log_meas_over_pred'])} | {r['rebound_days']} | {_fmt(r['rebound_rms_log'])} | "
              f"{_fmt(pc['sigma_log']) if pc else 'n/a'} | "
              f"{(_fmt(pc['cov80'], 2) + '/' + _fmt(pc['cov95'], 2)) if pc else 'n/a'} | "
              f"{_fmt(pf['cov80'], 2)}/{_fmt(pf['cov95'], 2)} |")
        a("")
    f = res["fig1"]
    a("## 3. Fig1 (all 30 pipe segments, mg/L)\n")
    a(f"- Segmentation ({f['segmentation_rule']}): {f['n_series']} series, {f['n_points']} points; lengths "
      f"{f['series_lengths']}.")
    a(f"- log(measured/paper-model): mean {_fmt(f['log_resid_mean'], 4)}, SD {_fmt(f['log_resid_sd'], 4)}, "
      f"robust (MAD) SD {_fmt(f['log_resid_mad_sd'], 4)}, per-series SD median "
      f"{_fmt(f['log_resid_sd_series_median'], 4)} (range {_fmt(f['log_resid_sd_series_range'][0], 4)}-"
      f"{_fmt(f['log_resid_sd_series_range'][1], 4)}). This is our empirical measurement+model sigma.")
    ra, rb = f["regression_x_model_y_measured"], f["regression_x_measured_y_model"]
    a(f"- OLS measured ~ model: slope {ra['slope']:.4f} (SE {ra['slope_se']:.4f}), intercept "
      f"{ra['intercept']:.3f} mg/L (SE {ra['intercept_se']:.3f}), r2 {ra['r2']:.4f}.")
    a(f"- OLS model ~ measured: slope {rb['slope']:.4f} (SE {rb['slope_se']:.4f}), intercept "
      f"{rb['intercept']:.3f} mg/L (SE {rb['intercept_se']:.3f}), r2 {rb['r2']:.4f}.")
    a("- Paper reports slope 1.030 (SD 0.006), intercept -0.35 mg/L (SD 0.08), r2 0.980.\n")
    a("## Limitations\n")
    a("- Lab-scale, stagnant, sealed 63.5 cm pipe segments at 19-22 C, one contaminant (benzene), ~270 mg/L "
      "soak. Not field validation; no flow, no fittings, no temperature variation.")
    a("- Retrospective: the data were already used by the paper to fit D and C0; our hold-out only "
      "withholds later extractions from our own D fit.")
    a("- Pipe geometry (wall thickness, PEX ID, field pipe size) is assumed/inferred from the paper's model "
      "columns, not measured.")
    a("- The paper's model has the same physics as ours, so code verification shows implementation agreement, "
      "not physical correctness.")
    a("- Fig2 measured values are (presumably triplicate-mean) values normalised by the paper's fitted C0; Fig1 is the only "
      "per-segment data, and its segment-to-experiment mapping is not documented.")
    a("- Hold-out residuals within one curve are autocorrelated; coverage numbers rest on 14-16 points per curve.")
    path.write_text("\n".join(L) + "\n")


def _jsonable(o):
    if isinstance(o, dict):
        return {str(k): _jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_jsonable(v) for v in o]
    if isinstance(o, (np.floating, float)):
        return None if not np.isfinite(o) else float(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, np.bool_):
        return bool(o)
    return o


PROCESSED_README = """# data/processed

## epa_fig2_long.csv

Tidy form of sheets Fig2a-Fig2d of `data/raw/bz_pipe_data.xlsx`.

Provenance: US EPA, "Sorption modeling data for benzene in polyethylene pipe",
doi:10.23719/1528322. US public domain (17 U.S.C. 105; EPA ScienceHub license). Companion paper:
Haupert et al. (2023) ACS ES&T Water 3(8):2247-2254, doi:10.1021/acsestwater.3c00040.

Columns:
- sheet: source sheet (Fig2a-d).
- material, size, source, soak_weeks, table1_row: panel identity. This was inferred from the
  paper's Figure 2 panel titles and Table 1 by matching day-0 values. Field pipe size is not given;
  it is marked as an assumed 3/4".
- day: extraction day since the end of the soak. Day 0 is the soak water itself. Each later row is
  sampled at a water changeout.
- c_over_c0_pct_measured: 100*C/C0, experimental (triplicate mean). C0 is the paper's fitted C0.
- c_over_c0_pct_papermodel: 100*C/C0 from the paper's fitted model.

Regenerate with `.venv/bin/python scripts/run_epa_validation.py`.
"""


def write_outputs(res: dict, book) -> dict[str, Path]:
    results_dir = REPO / "results"
    proc = REPO / "data" / "processed"
    results_dir.mkdir(exist_ok=True)
    proc.mkdir(parents=True, exist_ok=True)
    paths = dict(json=results_dir / "epa_validation.json", md=results_dir / "epa_validation.md",
                 csv=proc / "epa_fig2_long.csv", readme=proc / "README.md")
    paths["json"].write_text(json.dumps(_jsonable(res), indent=2))
    write_markdown(res, paths["md"])
    long = fig2_long(book)[["sheet", "material", "size", "source", "soak_weeks", "table1_row", "day",
                            "c_over_c0_pct_measured", "c_over_c0_pct_papermodel"]]
    long.to_csv(paths["csv"], index=False)
    paths["readme"].write_text(PROCESSED_README)
    return paths


def main():
    import time
    t0 = time.time()
    book = load_workbook()
    res = run_all(book)
    res["meta"]["runtime_s"] = round(time.time() - t0, 2)
    paths = write_outputs(res, book)
    print(paths["md"].read_text())
    print(f"runtime {res['meta']['runtime_s']} s; wrote " + ", ".join(str(p) for p in paths.values()))
    return res


if __name__ == "__main__":
    main()
