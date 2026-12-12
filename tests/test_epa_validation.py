"""Fast tests for src/validation/epa_reproduction.py (EPA dataset doi:10.23719/1528322)."""
from __future__ import annotations

import numpy as np
import pytest

from src.validation import epa_reproduction as er


@pytest.fixture(scope="module")
def book():
    if not er.RAW_XLSX.exists():
        pytest.skip("raw EPA workbook not present")
    return er.load_workbook()


def test_data_loads(book):
    for s in ("Fig1", "Fig2a", "Fig2b", "Fig2c", "Fig2d", "Fig3a", "Fig3b", "Fig4"):
        assert s in book
    assert book["Fig1"].shape == (575, 2)
    long = er.fig2_long(book)
    assert len(long) == 20 + 19 + 19 + 20
    assert (long["c_over_c0_pct_measured"] > 0).all()
    assert (long.groupby("sheet")["day"].first() == 0).all()


@pytest.mark.parametrize("sheet", ["Fig2a", "Fig2b", "Fig2d"])
def test_code_verification_hdpe(book, sheet):
    m = next(f for f in er.FIG2 if f.sheet == sheet)
    df = book[sheet]
    pred = er.simulate_pct(m.id_in_nominal, m.D_cm2_s, m.K, 7 * m.soak_weeks, df.iloc[:, 0].values)
    assert er.curve_metrics(pred, df.iloc[:, 2].values)["rms_log"] < 0.03


def test_fig4_schedule_with_hidden_day8(book):
    df = book["Fig4"]
    pred = er.simulate_pct(er.ID_3Q_SIDR, 2.4e-9, 26.0, 14, df.iloc[:, 0].values)
    assert er.curve_metrics(pred, df.iloc[:, 1].values)["rms_log"] < 0.03


def test_holdout_predictions_finite(book):
    m = er.FIG2[0]
    r = er.holdout_experiment(m, book[m.sheet], m.id_in_nominal, 3, False, 0.14)
    preds = np.array([p["predicted"] for p in r["predictions"]])
    assert np.all(np.isfinite(preds)) and np.all(preds > 0)
    assert r["holdout_n"] == 16 and np.isfinite(r["holdout_rms_log"])
    assert 0.5e-9 < r["D_fit_cm2_s"] < 1e-8


def test_fig1_segmentation_and_regression(book):
    f = er.fig1_analysis(book)
    assert f["n_series"] == 30
    assert sum(f["series_lengths"]) == 575
    reg = f["regression_x_measured_y_model"]
    assert abs(reg["slope"] - 1.030) < 0.005
    assert abs(reg["intercept"] - (-0.35)) < 0.02
    assert abs(reg["r2"] - 0.980) < 0.002
