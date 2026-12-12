"""Reproducibility and wording checks for the demonstration scenarios (scripts/demo_scenarios.py).

Re-runs every scenario (about 10 s) and compares key outputs with the committed
results/demo_scenarios.json, which records the expected behaviour of the current engine.
"""
import csv
import importlib.util
import json
import re
from pathlib import Path

import numpy as np
import pytest

REPO = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("demo_scenarios", REPO / "scripts" / "demo_scenarios.py")
demo = importlib.util.module_from_spec(spec)
spec.loader.exec_module(demo)

RTOL = 1e-3
SAFE_WORD = re.compile(r"\bsafe\b", re.IGNORECASE)


@pytest.fixture(scope="module")
def fresh():
    res, files = demo.run_all()
    return res, files


@pytest.fixture(scope="module")
def stored():
    return json.loads((REPO / "results" / "demo_scenarios.json").read_text())


def close(a, b):
    return np.isclose(a, b, rtol=RTOL, atol=1e-9)


# ------------------------------------------------------------ 1. persistent_rebound
def test_rebound_measured_ratios_and_forecasts_stable(fresh, stored):
    for k, cv in fresh[0]["persistent_rebound"]["curves"].items():
        sv = stored["persistent_rebound"]["curves"][k]
        assert [p["ratio_after_over_before"] for p in cv["rebound_pairs"]] == \
               [p["ratio_after_over_before"] for p in sv["rebound_pairs"]]
        for h, g in zip(cv["held_out"], sv["held_out"]):
            assert h["day"] == g["day"] and h["inside_90"] == g["inside_90"]
            assert close(h["pred"]["q50"], g["pred"]["q50"])
    # REAL-LAB: Fig2b weekend extractions exceed the preceding 1-day extraction
    fb = fresh[0]["persistent_rebound"]["curves"]["Fig2b"]
    assert all(p["ratio_after_over_before"] > 1 for p in fb["rebound_pairs"])


def test_observation_csv_matches_epa_workbook(fresh):
    book = demo.load_workbook()
    rows = {r["test_id"]: r for r in fresh[1]["persistent_rebound"][0]}
    for meta in demo.FIG2:
        days, vals = demo.fig2_series(book, meta.sheet)
        for d, v in zip(days, vals):
            r = rows[f"{meta.sheet}_d{d:02d}"]
            assert r["source"] == "REAL-LAB" and r["value_ug_per_L_or_pct"] == v


# ------------------------------------------------------------ 2. ambiguous_histories
def test_ambiguous_plan_and_reveal_stable(fresh, stored):
    f, s = fresh[0]["ambiguous_histories"], stored["ambiguous_histories"]
    assert f["featured"] == s["featured"]
    for k, cv in f["curves"].items():
        sv = s["curves"][k]
        assert [x["day"] for x in cv["plan"]["steps"]] == [x["day"] for x in sv["plan"]["steps"]]
        for when in ("before",):
            assert close(cv[when]["forecast_log_width_90"], sv[when]["forecast_log_width_90"])
        o, so = cv["after_reveal"]["optimizer"], sv["after_reveal"]["optimizer"]
        assert close(o["forecast_log_width_90"], so["forecast_log_width_90"])
        assert o["day27_measured_inside_90"] == so["day27_measured_inside_90"]
        # the reveal narrows the day-27 forecast
        assert o["forecast_log_width_90"] < cv["before"]["forecast_log_width_90"]
        # several distinct soaks fit days 0-3 (non-identifiability)
        assert len({h["soak_bin_days"][0] for h in cv["distinct_histories"]}) >= 3


def test_featured_curve_follows_fixed_rule(fresh):
    f = fresh[0]["ambiguous_histories"]
    widths = {k: cv["before"]["forecast_log_width_90"] for k, cv in f["curves"].items()}
    assert f["featured"] == max(widths, key=widths.get)


# ------------------------------------------------------------ 3. repeated_nondetects
def test_nondetects_warn_and_keep_nonzero_exceedance(fresh, stored):
    c = fresh[0]["repeated_nondetects"]["cases"]
    for name in ("modest_exposure", "clean_pipe"):
        cs = c[name]
        assert cs["all_nondetect"]
        assert any("NOT proof of absence" in w for w in cs["diagnostics"]["warnings"])
        assert cs["forecast_query_72h"]["p_exceed"] > 0
        assert close(cs["forecast_query_72h"]["p_exceed"],
                     stored["repeated_nondetects"]["cases"][name]["forecast_query_72h"]["p_exceed"])
        assert [x["t_start_days"] for x in cs["plan"]["steps"]] == \
               [x["t_start_days"] for x in stored["repeated_nondetects"]["cases"][name]["plan"]["steps"]]
        assert [x["tau_days"] for x in cs["plan"]["steps"]] == \
               [x["tau_days"] for x in stored["repeated_nondetects"]["cases"][name]["plan"]["steps"]]
    # current engine (b93e4e6+): clean-pipe non-detects are not flagged as model mismatch
    assert c["clean_pipe"]["diagnostics"]["mismatch"] is False


# ------------------------------------------------------------ 4. twin_pipes
def test_twin_ratio_and_sensitivity(fresh):
    t = fresh[0]["twin_pipes"]
    assert abs(t["twins"]["ratio_long_over_short"] - 4.53) <= 0.02
    assert abs(t["twins"]["late_short_ug_L"] - 1.69) <= 0.01 and abs(t["twins"]["late_long_ug_L"] - 7.67) <= 0.01
    assert abs(t["twins"]["C_short_ug_L"] - 216) <= 1 and abs(t["twins"]["C_long_ug_L"] - 94.2) <= 0.5
    lo, hi = t["sensitivity_ratio_range"]
    assert abs(lo - 2.84) <= 0.02 and abs(hi - 9.31) <= 0.02
    chk = t["engine_schedule_check"]
    assert close(chk["sample1_short"], 50) and close(chk["sample1_long"], 50)
    assert close(chk["late_long"] / chk["late_short"], t["twins"]["ratio_long_over_short"])


def test_twin_engine_outputs_stable(fresh, stored):
    e, s = fresh[0]["twin_pipes"]["engine"], stored["twin_pipes"]["engine"]
    assert close(e["forecast_late"]["q95"], s["forecast_late"]["q95"])
    assert e["interval_spans_both_twins"] == s["interval_spans_both_twins"]
    for obj in ("qoi_var", "history_var"):
        assert [x["t_start_days"] for x in e["plans"][obj]["steps"]] == \
               [x["t_start_days"] for x in s["plans"][obj]["steps"]]
    for name in ("short", "long"):
        assert e["reveal"][name]["truth_inside_90"] == s["reveal"][name]["truth_inside_90"]


# ------------------------------------------------------------ wording / files
def test_no_safe_claims_anywhere(fresh):
    texts = [demo.render_md(fresh[0]), json.dumps(fresh[0]),
             (REPO / "results" / "demo_scenarios.md").read_text()]
    for name, (rows, inputs) in fresh[1].items():
        texts.append(json.dumps(inputs, default=str))
        texts += [r["note"] for r in rows]
    for t in texts:
        assert not SAFE_WORD.search(t), SAFE_WORD.search(t)


def test_every_observation_labelled_and_files_present(fresh):
    for name in fresh[1]:
        d = REPO / "data" / "demo" / name
        assert (d / "inputs.json").exists()
        with open(d / "observations.csv") as fh:
            rows = list(csv.DictReader(fh))
        assert rows and set(rows[0]) == set(demo.CSV_COLS)
        assert all(r["source"] in ("REAL-LAB", "SIMULATED") for r in rows)
        assert len(rows) == len(fresh[1][name][0])
