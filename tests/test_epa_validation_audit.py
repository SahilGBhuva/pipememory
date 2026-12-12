"""Reproducibility and sanity checks for the EPA-validation audit (scripts/audit_epa_validation.py).

Recomputes a fast subset of the audit and compares it with results/epa_validation_audit.json.
"""
import importlib.util
import json
import math
from pathlib import Path

import numpy as np
import pytest

REPO = Path(__file__).resolve().parents[1]
JSON = REPO / "results" / "epa_validation_audit.json"


@pytest.fixture(scope="module")
def audit():
    spec = importlib.util.spec_from_file_location("audit_epa_validation", REPO / "scripts" / "audit_epa_validation.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def res():
    return json.loads(JSON.read_text())


@pytest.fixture(scope="module")
def setup(audit):
    book = audit.er.load_workbook(audit.RAW)
    curves = audit.load_curves(book)
    sigma = audit.er.fig1_analysis(book)["log_resid_sd"]
    return book, curves, sigma


def _walk_numbers(o):
    if isinstance(o, dict):
        for v in o.values():
            yield from _walk_numbers(v)
    elif isinstance(o, list):
        for v in o:
            yield from _walk_numbers(v)
    elif isinstance(o, (int, float)) and not isinstance(o, bool):
        yield o


def test_json_complete_and_finite(res):
    for k in ("q1_leakage", "q2_param_uncertainty", "q3_autocorrelation", "q4_geometry", "q5_unknown_soak",
              "q6_naive_baselines", "anchor_original_report_cal0_3"):
        assert k in res
    assert res["meta"]["deterministic"] and not res["meta"]["random_numbers_used"]
    assert all(math.isfinite(x) for x in _walk_numbers(res))


def test_coverage_and_counts_sane(res):
    for k, v in res["q2_param_uncertainty"].items():
        assert 0.0 <= v["cov80"] <= v["cov95"] <= 1.0, k
        assert v["n"] == (62 if "cal0-3" in k else 56)
        assert 1.0 <= v["n_eff"] <= v["n"]
        lo, hi = v["cov80_ci_neff"]
        assert lo <= v["cov80"] <= hi
        assert (hi - lo) >= (v["cov80_ci_n"][1] - v["cov80_ci_n"][0]) - 1e-12  # n_eff CI is wider
    for v in res["q3_autocorrelation"].values():
        for c in v["per_curve"]:
            assert -1 <= c["acf1"] <= 1 and 0 <= c["durbin_watson"] <= 4


def test_anchor_reproduces_original_report(res):
    a = res["anchor_original_report_cal0_3"]
    assert a["fit_D_only"] == pytest.approx(0.112, abs=5e-4)
    assert a["fit_D_and_C0scale"] == pytest.approx(0.182, abs=5e-4)


def test_point_fits_reproducible(audit, res, setup):
    _, curves, sigma = setup
    for mode in ("D_only", "D_scale", "day0_norm"):
        rows = []
        for c in curves:
            cal, hold = c["days"] <= 3, c["days"] > 3
            f = audit.fit(c, audit.GEOMS["tableS1"][c["sheet"]], cal, mode, sigma)
            rows.append(audit.holdout_metrics(c, f["lpred"], hold))
        got = audit.pooled(rows)["rms_log"]
        want = res["q1_leakage"]["point_fits"][f"tableS1|cal0-3|{mode}"]["pooled"]["rms_log"]
        assert got == pytest.approx(want, abs=1e-8), mode


def test_d_only_matches_epa_reproduction_module(res, setup, audit):
    """Our D-only Table S1 hold-out agrees with the project's own holdout_experiment (independent optimiser)."""
    book, _, sigma = setup
    rows = [audit.er.holdout_experiment(m, book[m.sheet], None, 3, False, sigma) for m in audit.er.FIG2]
    ref = audit.er._pool(rows)["rms_log"]
    assert res["q1_leakage"]["point_fits"]["tableS1|cal0-3|D_only"]["pooled"]["rms_log"] == pytest.approx(ref, abs=2e-3)


def test_posterior_coverage_reproducible(audit, res, setup):
    _, curves, sigma = setup
    hits = []
    for c in curves:
        cal, hold = c["days"] <= 3, c["days"] > 3
        post = audit.grid_posterior(c, audit.GEOMS["tableS1"][c["sheet"]], cal, "D_scale", sigma)
        hits += audit.predictive_eval(c, post, hold)["hit80"]
    assert np.mean(hits) == pytest.approx(res["q2_param_uncertainty"]["fig1_sd|cal0-3|D_scale|posterior"]["cov80"],
                                          abs=1e-8)


def test_naive_baselines_reproducible_and_worse(audit, res, setup):
    _, curves, _ = setup
    again = audit.q6_naive(curves, res["q1_leakage"]["point_fits"])
    for k, v in again.items():
        if "skipped" in v or "PHYSICS" in k:
            continue
        assert v["pooled"]["rms_log"] == pytest.approx(res["q6_naive_baselines"][k]["pooled"]["rms_log"], abs=1e-8)
    phys = res["q6_naive_baselines"]["cal0-3|PHYSICS_D_scale"]["pooled"]["rms_log"]
    best = min(v["pooled"]["rms_log"] for k, v in res["q6_naive_baselines"].items()
               if "PHYSICS" not in k and "skipped" not in v)
    assert best > phys


def test_leakage_and_degeneracy_direction(res):
    pf = res["q1_leakage"]["point_fits"]
    for cal in ("cal0-3", "cal0-7"):
        assert pf[f"tableS1|{cal}|D_scale"]["pooled"]["rms_log"] > pf[f"tableS1|{cal}|D_only"]["pooled"]["rms_log"]
    for k, v in res["q1_leakage"]["degeneracy"].items():
        assert v["corr_log10D_logscale"] > 0 and v["ci95_width_ratio"] >= 1.0, k


def test_soak_scan_one_curve_reproducible(audit, res, setup):
    """Fig2a, days 0-3, C0 free: profile over soak recomputed and compared."""
    _, curves, sigma = setup
    c = curves[0]
    geom = audit.GEOMS["tableS1"][c["sheet"]]
    cal = c["days"] <= 3
    ly = np.log(c["y"])
    prof = []
    for sk in audit.SOAK_GRID:
        prof.append(min(audit._scale_and_ssr(ly[cal] - audit.sim_log(c, geom, x, sk)[cal], "D_scale", c, sigma)[1]
                        for x in audit.LOG10D_GRID))
    stored = res["q5_unknown_soak"]["cal0-3|D_scale"]["per_curve"][0]
    assert stored["sheet"] == "Fig2a"
    assert list(stored["profile_ssr"].values()) == pytest.approx(prof, abs=1e-8)
    assert stored["ci95_soak_d"][0] <= stored["true_soak_d"] <= stored["ci95_soak_d"][1]
