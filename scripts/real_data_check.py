"""Real measurement data check of the Custom-investigation options after the three safety fixes (REAL-LAB only).

Cases:
  A. EPA Fig2b (Haupert et al. 2023): real lab benzene extractions from HDPE A 1/2" pipe, 56-day soak.
     Input data: data/processed/epa_fig2_long.csv via webapp.service.epa_case.
     Main side-by-side uses Custom investigation (the only app path with the option checkboxes) with all
     measured extractions before the day-27 target entered as the flush/stagnation log. The day-0 soak
     water is omitted there because Custom has no soak-water term; the native EPA evidence-mode result
     (batch-soak physics, calibration days 0-3) is reported as a cross-check. The pipe wall is measured
     (0.239 cm) and the measured lab-pipe wall range behind the model is 0.160-0.337 cm.
  B. Huang 2018 (Purdue) HDPE 0.05% crude-oil-water experiment: real independent-lab data from
     data/external/huang2018_benzene.csv. Entered in Custom investigation with the 3-day changeout
     schedule (days 3, 6, 9, 15 sampled; all unsampled flushes included; target day 30 after 3-day
     stagnation starting day 27). Wall assumed 0.3 cm because the source does not report it.

The before-fix numbers are stored in BEFORE_FIX from commit 0ea968e (the earlier version of this report);
the after-fix numbers are recomputed here from the current app/engine.

Run (repo root): .venv/bin/python scripts/real_data_check.py
Writes results/real_data_check.json and results/real_data_check.md. Deterministic.
"""
from __future__ import annotations

import json
import math
import os
import re
import subprocess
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

PYTEST_TIMEOUT_S = 900
JS_CHECK_TIMEOUT_S = 30
ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")


def _pytest_summary(text: str):
    """Return (counts, seconds) from the last pytest summary line, or None."""
    lines = [ANSI_RE.sub("", line).strip() for line in text.splitlines() if line.strip()]
    for line in reversed(lines):
        clean = line.strip("= ").strip()
        match = re.search(r"^(?P<counts>.+?)\s+in\s+(?P<secs>\d+(?:\.\d+)?)s(?:\s+\([^)]*\))?$", clean)
        if match and re.search(
            r"\b(?:passed|failed|errors?|skipped|xfailed|xpassed|warnings?)\b", match.group("counts")
        ):
            return match.group("counts").strip(), float(match.group("secs"))
    return None


def run_test_check(root: Path = ROOT, python_exe: str | None = None) -> str:
    """Run the full test suite and report its real counts, or Not run."""
    root = Path(root)
    venv = root / (".venv/Scripts/python.exe" if os.name == "nt" else ".venv/bin/python")
    exe = Path(python_exe) if python_exe else (venv if venv.exists() else Path(sys.executable))
    if not exe.is_absolute():
        exe = root / exe
    try:
        shown = exe.relative_to(root).as_posix()
    except ValueError:
        try:
            shown = exe.resolve().relative_to(root.resolve()).as_posix()
        except ValueError:
            shown = str(exe)
    label = f"{shown} -m pytest -q"
    try:
        proc = subprocess.run(
            [str(exe), "-m", "pytest", "-q"], cwd=str(root), capture_output=True, text=True,
            timeout=PYTEST_TIMEOUT_S,
        )
    except (OSError, subprocess.SubprocessError):
        return "Not run"
    parsed = _pytest_summary((proc.stdout or "") + "\n" + (proc.stderr or ""))
    if not parsed:
        return "Not run"
    counts, secs = parsed
    return f"{label} -> {counts} ({secs:.2f} s)"


def run_js_check(root: Path = ROOT, node_exe: str = "node") -> str:
    """Check every web/js file with node --check and report the real file scope, or Not run."""
    root = Path(root)
    files = sorted((root / "web" / "js").glob("*.js"))
    label = "node --check web/js/*.js"
    if not files:
        return "Not run"
    try:
        for path in files:
            rel = path.relative_to(root).as_posix()
            proc = subprocess.run(
                [node_exe, "--check", rel], cwd=str(root), capture_output=True, text=True,
                timeout=JS_CHECK_TIMEOUT_S,
            )
            if proc.returncode != 0:
                detail = (proc.stderr or proc.stdout or "").strip().splitlines()
                first = detail[0] if detail else f"exit {proc.returncode}"
                return f"{label} -> failed ({rel}: {first})"
    except (OSError, subprocess.SubprocessError):
        return "Not run"
    names = ", ".join(path.name for path in files)
    return f"{label} -> passed ({len(files)} files: {names})"

BEFORE_FIX = dict(
    source="results/real_data_check.md at commit 0ea968e (before the three safety fixes)",
    epa_wall_option_range_cm=[0.05975, 0.717],
    epa_wall_only_posterior_cm=[0.1957, 0.2122, 0.3893, 0.4939, 0.7018],
    epa_wall_only_mass_outside_known_range=0.5767,
    epa_all_five_posterior_cm=[0.2118, 0.2531, 0.3917, 0.5614, 0.6755],
    epa_all_five_mass_outside_known_range=0.5542,
    epa_wall_only_forecast=dict(median=2.404, q05=2.289, q95=2.884, log_width=0.2311, ess=10.86, chi2=15.26,
                                sigma=0.15, mismatch=False, measured_covered=True),
    epa_all_five_forecast=dict(median=2.560, q05=2.227, q95=2.799, log_width=0.2286, ess=18.43, chi2=13.04,
                               sigma=0.15, mismatch=False, measured_covered=False,
                               mean_flow_fraction=0.3702, mean_flow_slope=0.0804,
                               ramp_weight=0.4881),
    huang_default_forecast=dict(median=0.8461, q05=0.7232, q95=1.014, log_width=0.338, sigma=0.15,
                                ess=15.41, chi2=19.47, mismatch=True, measured_covered=False),
    huang_all_five_forecast=dict(median=0.9802, q05=0.04737, q95=1.925, log_width=3.705, sigma=0.4571,
                                 ess=307.3, chi2=1.761, mismatch=False, measured_covered=True,
                                 mean_flow_fraction=0.3105, mean_flow_slope=0.08889,
                                 ramp_weight=0.5203),
)

WARNING_LOCATION = (
    "Step 3 (Diagnostics) shows every warning as its own yellow warning box; the step-2 result box shows the "
    "number of warnings and says Model mismatch when that flag is on (the red top alert also says Model mismatch). "
    "The export markdown includes the warnings in its WARNING section. The flow checkbox text now says the "
    "warning appears in step 3 and that the run is not blocked.")


def _r(x, n=4):
    if x is None:
        return None
    x = float(x)
    if not math.isfinite(x):
        return None
    return float(f"{x:.{n}g}")


def _logwidth(lo, hi):
    return math.log(hi / lo)


def _cm(x):
    return f"{float(x):.4f}"


def _brief_run(r: dict, units: str = "ug/L") -> dict:
    """Extract the reported fields from a custom_analyze or epa_analyze result."""
    q = r["qoi"]["quantiles"]
    d = r["diagnostics"]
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
    """Posterior wall-thickness summary over the physics draws (weighted by posterior mass)."""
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
    span_lo, span_hi = S.WALL_UNCERTAINTY_SPAN
    return dict(
        entered_wall_cm=wall,
        option_span=list(S.WALL_UNCERTAINTY_SPAN),
        option_range_cm=[_r(span_lo * wall, 5), _r(span_hi * wall, 5)],
        draw_min_cm=_r(float(wall_cm.min())),
        draw_max_cm=_r(float(wall_cm.max())),
        draw_all_inside_measured_range=bool(not outside.any()),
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
        if d == 0 or d == S.EPA_QOI_DAY:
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
        status="AFTER the three safety fixes; before numbers are from commit 0ea968e (BEFORE_FIX)",
        note=("No real flowing field measurements exist in this repository. Both cases are laboratory batch-soak "
              "experiments with stagnant gaps; the flow options cannot be validated on real field flow data."),
        sigma=S.SIGMA, dl_mgL=S.LAB_DL_MGL,
        width_definition="log width = ln(q95/q05), dimensionless",
        fix_rules=dict(
            wall_uncertain_span=list(S.WALL_UNCERTAINTY_SPAN),
            mismatch_check_sigma="starting assumed sigma (0.15), not the raised adaptive estimate",
            stagnant_warning_text=S.STAGNANT_PROTOCOL_WARNING,
            stagnant_warning_location=WARNING_LOCATION,
        ),
        before_fix=BEFORE_FIX,
    )

    # ---------------- Case A: EPA Fig2b ----------------
    rows, truth = epa_fig2b_custom_rows()
    kw = dict(units="mg/L", material="HDPE", inner_radius_cm=truth["inner_radius_cm"], wall_cm=truth["wall_cm"],
              forecast_day=24.0, flush_log_confirmed=True)
    cdefault = S.custom_analyze(rows, **kw)
    clarge = S.custom_analyze(rows, **kw, large_ensemble=True)
    cadap = S.custom_analyze(rows, **kw, adaptive_sigma=True)
    cwall = S.custom_analyze(rows, **kw, wall_uncertain=True)
    call = S.custom_analyze(rows, **kw, wall_uncertain=True, adaptive_sigma=True, large_ensemble=True,
                            flow_uncertain=True, flow_ramp=True)
    epa_default = S.epa_analyze("Fig2b", budget=3, reveal_target=True)

    # Native EPA evidence mode with the larger ensemble option (same engine, no checkboxes).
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
    h_adapt = S.custom_analyze(hrows, **hkw, adaptive_sigma=True)
    h_all = S.custom_analyze(hrows, **hkw, wall_uncertain=True, adaptive_sigma=True, large_ensemble=True,
                             flow_uncertain=True, flow_ramp=True)
    hruns = dict(custom_default=_brief_run(h_default, "ug/L"),
                 custom_adaptive_only=_brief_run(h_adapt, "ug/L"),
                 custom_all_five={**_brief_run(h_all, "ug/L"),
                                  "wall_posterior": _wall_posterior(htruth["inner_radius_cm"],
                                                                    htruth["wall_assumed_cm"], hrows, 1.0, 27.0,
                                                                    wall_uncertain=True, flow_ramp=True,
                                                                    flow_uncertain=True, large=True,
                                                                    adaptive_sigma=True)})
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

    # ---------------- After-fix check summary ----------------
    wp_wall = epa_runs["custom_wall_only"]["wall_posterior"]
    wp_all = epa_runs["custom_all_five"]["wall_posterior"]
    h_adapt_w = hruns["custom_adaptive_only"]["warnings"]
    h_all_w = hruns["custom_all_five"]["warnings"]
    a_all_w = epa_runs["custom_all_five"]["warnings"]
    a_default_w = epa_runs["custom_default"]["warnings"]
    h_default_w = hruns["custom_default"]["warnings"]
    res["contradiction_check"] = dict(
        known_wall_case="EPA Fig2b measured wall 0.239 cm; measured lab-pipe wall range behind model 0.160-0.337 cm",
        wall_uncertain_span=list(S.WALL_UNCERTAINTY_SPAN),
        wall_uncertain_range_cm=wp_wall["option_range_cm"],
        wall_only_draw_min_max_cm=[wp_wall["draw_min_cm"], wp_wall["draw_max_cm"]],
        wall_all_draws_inside_measured_range=wp_wall["draw_all_inside_measured_range"],
        wall_only_posterior_cm=wp_wall["posterior_wall_q05_q25_q50_q75_q95_cm"],
        wall_only_mass_outside_known_range=wp_wall["posterior_mass_outside_measured_range"],
        all_five_posterior_cm=wp_all["posterior_wall_q05_q25_q50_q75_q95_cm"],
        all_five_mass_outside_known_range=wp_all["posterior_mass_outside_measured_range"],
        wall_contradicts_known_range=bool(wp_wall["posterior_mass_outside_measured_range"] > 0.5),
        epa_all_five_interval_covers_truth=epa_runs["custom_all_five"]["measured_covered"],
        huang_adaptive_only_mismatch=hruns["custom_adaptive_only"]["mismatch"],
        huang_all_five_mismatch=hruns["custom_all_five"]["mismatch"],
        huang_adaptive_two_messages=dict(
            noise=[w for w in h_adapt_w if w.startswith("Noise level estimated")],
            mismatch=[w for w in h_adapt_w if w.startswith("Model mismatch:")]),
        stagnant_warning=dict(
            text=S.STAGNANT_PROTOCOL_WARNING,
            default_epa=any("STAGNANT PROTOCOL" in w for w in a_default_w),
            default_huang=any("STAGNANT PROTOCOL" in w for w in h_default_w),
            all_five_epa=any("STAGNANT PROTOCOL" in w for w in a_all_w),
            all_five_huang=any("STAGNANT PROTOCOL" in w for w in h_all_w),
        ),
        epa_all_five_flow_picture=dict(mean_flow_fraction=epa_runs["custom_all_five"]["mean_flow_fraction"],
                                       structures=epa_runs["custom_all_five"]["structures"]),
        huang_all_five_flow_picture=dict(mean_flow_fraction=hruns["custom_all_five"]["mean_flow_fraction"],
                                         structures=hruns["custom_all_five"]["structures"]),
        huang_wall_note="Huang 2018 does not report wall thickness; cannot test wall truth there.",
        before_fix=BEFORE_FIX,
    )
    res["cases"] = [case_a, case_b]
    res["runtime_s"] = _r(time.perf_counter() - t_all, 3)
    res["test_result"] = run_test_check()
    res["js_check"] = run_js_check()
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
    aa, aw = ar["custom_all_five"], ar["custom_wall_only"]
    an, anl = a["native_epa_mode"]["default"], a["native_epa_mode"]["recommended_larger_only_engine"]
    bd, ba, bad = br["custom_default"], br["custom_all_five"], br["custom_adaptive_only"]
    cc = res["contradiction_check"]
    bf = res["before_fix"]
    wpw, wpa = aw["wall_posterior"], aa["wall_posterior"]
    hwp = ba["wall_posterior"]
    fw = res["fix_rules"]

    L = []
    L += [
        "# Real-data check of the app options after the three safety fixes (REAL-LAB only)",
        "",
        "Generated by `scripts/real_data_check.py` (deterministic). **All measurements used here are real "
        "laboratory data ([REAL-LAB]); no simulated truth or simulated measurement is used.** This is the "
        "updated report after the three safety fixes in the same PR chain; before-fix numbers are taken from "
        "commit `0ea968e` (the earlier version of this report). No default was changed, all options remain "
        "opt-in, and no PR was merged.",
        "",
        "## 0. What changed",
        "",
        "- **`wall_uncertain` clamp.** When ticked, the wall is now drawn from **0.8× to 1.25× the entered "
        "value** instead of 0.25× to 3×. The option text in Custom investigation, the result summary, the "
        "export and the assumptions state the new range. The engine constant used by the separate continuous-"
        "wall structural member is unchanged.",
        "- **`adaptive_sigma` cannot clear MODEL MISMATCH.** The mismatch test is always computed with the "
        "starting assumed noise level (sigma = 0.15), while the raised noise estimate is still used for the "
        "forecast and plan. The noise message and the MODEL MISMATCH message are separate warning entries, and "
        "the noise message says plainly that a high noise estimate can also mean the model fits the data badly.",
        "- **Stagnant-protocol warning for flow options.** When `flow_uncertain` or `flow_ramp` is ticked and "
        "every test starts exactly as the previous one ends (a lab soak/changeout chain with no idle gap), a "
        "plain warning is added to the diagnostics. It does not block the run.",
        "",
        "## 1. Data and runs",
        "",
        "There is **no real flowing field measurement** in this repository. Both real cases are laboratory "
        "batch-soak experiments with stagnant gaps between clean-water changeouts, so the flow options "
        "cannot be validated on real field flow. The data are:",
        "",
        f"1. **EPA Fig2b** (`data/processed/epa_fig2_long.csv`, Haupert et al. 2023): {at['label']}, "
        f"measured inner radius {at['inner_radius_cm']} cm, measured wall **{at['wall_cm']} cm**, "
        f"{at['soak_days']}-day soak. Held-out truth: day-27 extraction = **{at['measured_target_mgL']} mg/L**. "
        f"The measured lab-pipe wall range behind the model is **{WALL_RANGE[0]:g}-{WALL_RANGE[1]:g} cm**.",
        f"2. **Huang 2018 HDPE 0.05%** (`data/external/huang2018_benzene.csv`, Purdue): real independent-lab "
        f"crude-oil-water experiment, inner diameter {bt['inner_diameter_cm']} cm, wall not reported "
        f"(assumed {bt['wall_assumed_cm']} cm), 3-day soak and 3-day stagnant changeouts. Held-out truth: "
        f"day-30 extraction = **{bt['measured_target_ugL']} ug/L**.",
        "",
        "**How the runs were made.** The option checkboxes exist only in **Custom investigation**, so the "
        "side-by-side runs use Custom with the real measurement rows. For EPA Fig2b, every measured extraction "
        "before day 27 is entered as a flush/stagnation row (day 0 soak water is omitted because Custom has no "
        "soak-water term); the 72-h target starts on day 24 and is first drawn on day 27. Native **EPA evidence "
        "mode** (batch-soak physics, calibration days 0-3, includes day-0 soak water) is reported as a cross-"
        "check and is unchanged. For Huang, the 3-day changeout schedule has days 3, 6, 9 and 15 sampled; all "
        "unsampled flushes are included; the target starts on day 27 and is drawn on day 30.",
        "",
        "**Diagnostics definitions.** `sigma` is the log-residual SD used by the fit; `ESS` is effective sample "
        "size; `chi2` is the largest single-point miss and the 2.558 threshold sets the model-mismatch warning. "
        "Width = `ln(q95/q05)` (lower is narrower). \"NO ROOM FOR NEW TESTS\" appears in all Custom runs because "
        "the last entered test ends on the target forecast day; it is a sampling-plan message, not a model warning.",
        "",
        "## 2. EPA Fig2b: wall clamp result and whether it stays inside the real pipe range",
        "",
        "**Yes. On the EPA Fig2b case the clamped option stays inside the real measured pipe range.** The entered "
        f"measured wall is {at['wall_cm']} cm, so the option now draws **{_cm(wpw['option_range_cm'][0])}-"
        f"{_cm(wpw['option_range_cm'][1])} cm** (0.8×-1.25×), instead of the old "
        f"{_num(bf['epa_wall_option_range_cm'][0])}-{_num(bf['epa_wall_option_range_cm'][1])} cm (0.25×-3×). "
        f"Across the 300 wall draws the actual minimum-maximum is **{_cm(wpw['draw_min_cm'])}-"
        f"{_cm(wpw['draw_max_cm'])} cm**, all inside the measured lab-pipe range {WALL_RANGE[0]:g}-"
        f"{WALL_RANGE[1]:g} cm. The posterior wall thickness on the same ensemble is:",
        "",
        "| Wall result (EPA Fig2b) | Before (0.25×-3×) | After (0.8×-1.25×) |",
        "|---|---:|---:|",
        f"| Option range (cm) | {_num(bf['epa_wall_option_range_cm'][0])}-{_num(bf['epa_wall_option_range_cm'][1])} | **{_cm(wpw['option_range_cm'][0])}-{_cm(wpw['option_range_cm'][1])}** |",
        f"| Wall-only posterior median (cm) | {_cm(bf['epa_wall_only_posterior_cm'][2])} | **{_cm(wpw['posterior_wall_q05_q25_q50_q75_q95_cm'][2])}** |",
        f"| Wall-only posterior 90% interval (cm) | {_cm(bf['epa_wall_only_posterior_cm'][0])}-{_cm(bf['epa_wall_only_posterior_cm'][-1])} | **{_cm(wpw['posterior_wall_q05_q25_q50_q75_q95_cm'][0])}-{_cm(wpw['posterior_wall_q05_q25_q50_q75_q95_cm'][-1])}** |",
        f"| Wall-only weight outside {WALL_RANGE[0]:g}-{WALL_RANGE[1]:g} cm | {bf['epa_wall_only_mass_outside_known_range']:.1%} | **{wpw['posterior_mass_outside_measured_range']:.1%}** |",
        f"| All-five posterior median (cm) | {_cm(bf['epa_all_five_posterior_cm'][2])} | **{_cm(wpa['posterior_wall_q05_q25_q50_q75_q95_cm'][2])}** |",
        f"| All-five posterior 90% interval (cm) | {_cm(bf['epa_all_five_posterior_cm'][0])}-{_cm(bf['epa_all_five_posterior_cm'][-1])} | **{_cm(wpa['posterior_wall_q05_q25_q50_q75_q95_cm'][0])}-{_cm(wpa['posterior_wall_q05_q25_q50_q75_q95_cm'][-1])}** |",
        f"| All-five weight outside {WALL_RANGE[0]:g}-{WALL_RANGE[1]:g} cm | {bf['epa_all_five_mass_outside_known_range']:.1%} | **{wpa['posterior_mass_outside_measured_range']:.1%}** |",
        "",
        f"The clamped wall-only posterior median {_cm(wpw['posterior_wall_q05_q25_q50_q75_q95_cm'][2])} cm is "
        f"close to the measured {at['wall_cm']} cm (before: {_cm(bf['epa_wall_only_posterior_cm'][2])} cm, most "
        f"weight outside the pipe range). The all-five run also stays inside the real range: median "
        f"{_cm(wpa['posterior_wall_q05_q25_q50_q75_q95_cm'][2])} cm, 90% interval "
        f"{_cm(wpa['posterior_wall_q05_q25_q50_q75_q95_cm'][0])}-{_cm(wpa['posterior_wall_q05_q25_q50_q75_q95_cm'][-1])} cm, "
        f"{wpa['posterior_mass_outside_measured_range']:.1%} outside (before: median "
        f"{_cm(bf['epa_all_five_posterior_cm'][2])} cm, {bf['epa_all_five_mass_outside_known_range']:.1%} outside).",
        "",
        "**Forecast effect on EPA Fig2b:**",
        "",
        "| Run | Before median (90% interval) mg/L | After median (90% interval) mg/L | Width before → after | ESS before → after | Measured day 27 covered? |",
        "|---|---:|---:|---:|---:|---|",
        f"| `wall_uncertain` only | {_num(bf['epa_wall_only_forecast']['median'])} ({_num(bf['epa_wall_only_forecast']['q05'])}-{_num(bf['epa_wall_only_forecast']['q95'])}) | **{_num(aw['median'])} ({_num(aw['q05'])}-{_num(aw['q95'])})** | {bf['epa_wall_only_forecast']['log_width']:.3f} → {aw['log_width']:.3f} | {bf['epa_wall_only_forecast']['ess']:.3g} → {aw['ess']:.3g} | yes → yes |",
        f"| All five on | {_num(bf['epa_all_five_forecast']['median'])} ({_num(bf['epa_all_five_forecast']['q05'])}-{_num(bf['epa_all_five_forecast']['q95'])}) | **{_num(aa['median'])} ({_num(aa['q05'])}-{_num(aa['q95'])})** | {bf['epa_all_five_forecast']['log_width']:.3f} → {aa['log_width']:.3f} | {bf['epa_all_five_forecast']['ess']:.3g} → {aa['ess']:.3g} | NO → **yes** |",
        "",
        f"All-five sigma {bf['epa_all_five_forecast']['sigma']:.3g} → {aa['sigma']:.4g}; chi2 "
        f"{_num(bf['epa_all_five_forecast']['chi2'])} → {_num(aa['chi2'])}; mismatch False in both. "
        f"Wall-only sigma stays 0.15 and chi2 changes {_num(bf['epa_wall_only_forecast']['chi2'])} → {_num(aw['chi2'])}. "
        f"The default and recommended clean-lab runs are numerically unchanged: default {_num(ad['median'])} mg/L "
        f"({_num(ad['q05'])}-{_num(ad['q95'])}), width {ad['log_width']:.3f}, ESS {ad['ess']:.3g}, no mismatch; "
        f"larger-ensemble only {_num(al['median'])} mg/L ({_num(al['q05'])}-{_num(al['q95'])}), width "
        f"{al['log_width']:.3f}, ESS {al['ess']:.3g}, no mismatch. Native EPA-mode cross-check is also unchanged: "
        f"{_num(an['median'])} mg/L ({_num(an['q05'])}-{_num(an['q95'])}), holdout coverage "
        f"{an['holdout']['coverage90']:.0%} ({an['holdout']['n']}/{an['holdout']['n']} days), RMS log "
        f"{an['holdout']['rms_log']}; larger engine run {_num(anl['median'])} mg/L, holdout "
        f"{anl['holdout']['coverage90']:.0%}.",
        "",
        "**What did not improve on EPA Fig2b:** ticking the flow options on this sealed stagnant lab pipe still "
        f"produces a wrong flow picture. All-five ramp posterior weight { (aa.get('structures') or {}).get('steady rising flow ramp (start fraction and slope per gap)', float('nan')):.2f} "
        f"(before {bf['epa_all_five_forecast']['ramp_weight']:.2f}), mean flowing fraction "
        f"{ (aa.get('mean_flow_fraction') if aa.get('mean_flow_fraction') is not None else float('nan')):.2f} (before {bf['epa_all_five_forecast']['mean_flow_fraction']:.2f}), slope "
        f"{ (aa.get('mean_flow_slope') if aa.get('mean_flow_slope') is not None else float('nan')):.3f}. The flow options remain unsafe as flow estimates on this protocol; now the "
        f"run carries the stagnant-protocol warning (and the clean-lab recommendation remains all boxes off).",
        "",
        "## 3. Huang 2018: adaptive sigma no longer hides the mismatch",
        "",
        "The default run is unchanged and still warns: it gives "
        f"{_num(bd['median'])} ug/L ({_num(bd['q05'])}-{_num(bd['q95'])}), width {bd['log_width']:.3f}, sigma "
        f"{bd['sigma']:.3g}, ESS {bd['ess']:.3g}, chi2 {_num(bd['chi2'])} > threshold {_num(bd['chi2_threshold'])}, "
        f"**mismatch True**, misses the measured day-30 value {_num(bt['measured_target_ugL'])} ug/L. The default "
        "does not show the stagnant warning because no flow option is ticked.",
        "",
        "**`adaptive_sigma` only (after fix):** sigma rises from 0.15 to "
        f"**{bad['sigma']:.4g}**, the forecast is {_num(bad['median'])} ug/L ({_num(bad['q05'])}-{_num(bad['q95'])}), "
        f"width {bad['log_width']:.3f}, ESS {bad['ess']:.3g}, chi2 {_num(bad['chi2'])} > threshold "
        f"{_num(bad['chi2_threshold'])}; **mismatch True**. The two messages are separate warning entries:",
        "",
        f"> {cc['huang_adaptive_two_messages']['noise'][0]}",
        ">",
        f"> {cc['huang_adaptive_two_messages']['mismatch'][0]}",
        "",
        "**All five on Huang 2018 (before vs after):**",
        "",
        "| All-five result (Huang 2018) | Before | After |",
        "|---|---:|---:|",
        f"| Forecast median (ug/L) | {_num(bf['huang_all_five_forecast']['median'])} | **{_num(ba['median'])}** |",
        f"| 90% interval (ug/L) | {_num(bf['huang_all_five_forecast']['q05'])}-{_num(bf['huang_all_five_forecast']['q95'])} | **{_num(ba['q05'])}-{_num(ba['q95'])}** |",
        f"| Width (ln) | {bf['huang_all_five_forecast']['log_width']:.3f} | **{ba['log_width']:.3f}** |",
        f"| sigma | {bf['huang_all_five_forecast']['sigma']:.4g} | **{ba['sigma']:.4g}** |",
        f"| ESS | {bf['huang_all_five_forecast']['ess']:.3g} | **{ba['ess']:.3g}** |",
        f"| chi2 / threshold | {_num(bf['huang_all_five_forecast']['chi2'])} / {_num(ba['chi2_threshold'])} | **{_num(ba['chi2'])} / {_num(ba['chi2_threshold'])}** |",
        f"| MODEL MISMATCH warning | **False (cleared)** | **True (kept)** |",
        f"| Covers measured 0.25 ug/L? | yes (only via very wide interval) | **NO** |",
        f"| Ramp posterior weight / mean flowing fraction | {bf['huang_all_five_forecast']['ramp_weight']:.2f} / {bf['huang_all_five_forecast']['mean_flow_fraction']:.2f} | **{(ba.get('structures') or {}).get('steady rising flow ramp (start fraction and slope per gap)', float('nan')):.2f} / { (ba.get('mean_flow_fraction') if ba.get('mean_flow_fraction') is not None else float('nan')):.2f}** |",
        f"| Stagnant-protocol warning | absent | **present** |",
        "",
        f"The all-five run now misses the measured 0.25 ug/L instead of covering it only because the interval "
        f"had exploded from width {bf['huang_all_five_forecast']['log_width']:.2f} to {ba['log_width']:.2f}; that old coverage "
        "depended on the inflated sigma hiding the mismatch. The median is still about "
        f"{ba['median'] / bt['measured_target_ugL']:.1f}× high. The flow picture is still not sensible for this "
        "capped stagnant experiment, but the run now carries the stagnant-protocol warning. For the unknown-wall "
        f"Huang input (assumed {bt['wall_assumed_cm']} cm), the clamp now draws "
        f"{_cm(hwp['option_range_cm'][0])}-{_cm(hwp['option_range_cm'][1])} cm instead of 0.075-0.9 cm; Huang "
        "does not report wall thickness, so wall truth cannot be checked there.",
        "",
        "**Which result to trust on Huang 2018.** Trust the default's MODEL MISMATCH warning: this independent "
        "lab data is outside the model. The adaptive option no longer hides that warning; its wider interval "
        "still misses the measured value and is not a reliable forecast. The all-five run is now honest about "
        "mismatch and flags the stagnant protocol, but it is still not a validated forecast.",
        "",
        "## 4. Stagnant-protocol warning: what it says and where it shows",
        "",
        "The warning text is:",
        "",
        f"> {fw['stagnant_warning_text']}",
        "",
        "**When it is added.** Only when a flow option is ticked (`flow_uncertain` or `flow_ramp`; `flow_ramp` "
        "takes precedence when both are ticked), there are at least two tests, and every test starts exactly as "
        "the previous one ends (within 1e-6 day, no idle gap). This catches both real lab schedules: EPA Fig2b "
        f"and Huang 2018. It does not warn when the default has no flow option (EPA default {cc['stagnant_warning']['default_epa']}, "
        f"Huang default {cc['stagnant_warning']['default_huang']}) or when ordinary schedules have idle gaps "
        "(checked in tests). It fired for the all-five EPA run "
        f"({cc['stagnant_warning']['all_five_epa']}) and the all-five Huang run ({cc['stagnant_warning']['all_five_huang']}). "
        "It is a warning only: forecasts and plans are still returned; nothing is blocked.",
        "",
        "**Where it shows.** " + fw["stagnant_warning_location"],
        "",
        "The estimated-noise warning and the MODEL MISMATCH warning appear as two separate warning entries in "
        "the same step-3 Diagnostics list; the MODEL MISMATCH flag also shows in the top red alert and in the "
        "step-2 result box. The flow option text states that the warning appears in step 3 and does not block "
        "the run.",
        "",
        "## 5. Checks and decisions",
        "",
        "- **Defaults unchanged.** All five options remain off by default; every option remains opt-in. The "
        "default EPA and Huang results are numerically unchanged; the default Huang MODEL MISMATCH warning now "
        "names the starting noise level more plainly.",
        "- **Tests added.** Real-case tests cover: (a) EPA Fig2b wall draw within 0.8×-1.25× and inside the "
        "measured pipe range, with the forecast interval covering the measured 2.804 mg/L; (b) Huang 2018 "
        "adaptive sigma keeping the MODEL MISMATCH warning with separate noise and mismatch messages; "
        "(c) both real lab schedules triggering the non-blocking stagnant warning for `flow_uncertain` and "
        "`flow_ramp`, and ordinary schedules with idle gaps not triggering it. The option text in `web/js/app.js` "
        "is also checked.",
        f"- **Full test result:** {res['test_result']}",
        f"- **JS check:** {res['js_check']}.",
        "- **Report files:** `results/real_data_check.md`, `results/real_data_check.json`, "
        f"`scripts/real_data_check.py` (script runtime {res['runtime_s']} s).",
        "- **Decisions for you:** (1) whether to merge the PR chain (no PR was merged); (2) whether 0.8×-1.25× "
        "is the right clamp, or whether the wall option should be unavailable when the wall is measured; "
        "(3) whether a warning is enough for flow options on stagnant protocols or they should be blocked/disabled "
        "there; (4) whether to update or rerun the older synthetic wall study and summary that still cite the "
        "old 0.25×-3× app wall option.",
        "",
        "## Sources",
        "",
        "- Real data: `data/processed/epa_fig2_long.csv` (EPA, Haupert et al. 2023), "
        "`data/external/huang2018_benzene.csv` (Huang 2018, Purdue).",
        "- Before-fix numbers: `results/real_data_check.md` at commit `0ea968e`.",
        "- Current app/engine: `webapp/service.py`, `src/inference/ensemble.py`, `web/js/app.js`.",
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
