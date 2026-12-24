"""Range check: how solid is this range."""
from pathlib import Path

from webapp import service as S

ROOT = Path(__file__).resolve().parents[1]

def test_three_ranges_computed():
    obs = [{"t_start": 0, "tau": 3, "value": None, "dl": 0.5, "sampled": True}]
    a = S.field_analyze(obs, budget=0, forecast_day=300, forecast_stagnation_hours=72, dl_multiplier=1.0)
    b = S.field_analyze(obs, budget=0, forecast_day=300, forecast_stagnation_hours=96, dl_multiplier=1.0)
    c = S.field_analyze(obs, budget=0, forecast_day=300, forecast_stagnation_hours=72, dl_multiplier=2.0)
    assert a["qoi"]["quantiles"]["q05"] != c["qoi"]["quantiles"]["q05"] or a["qoi"]["quantiles"]["q95"] != c["qoi"]["quantiles"]["q95"]
    assert b["qoi"]["quantiles"]["q05"] != a["qoi"]["quantiles"]["q05"] or b["qoi"]["quantiles"]["q95"] != a["qoi"]["quantiles"]["q95"]

def test_same_numbers_when_nothing_changes():
    obs = [{"t_start": 0, "tau": 3, "value": 2, "dl": 0.5, "sampled": True}]
    a = S.field_analyze(obs, budget=0, forecast_day=300, forecast_stagnation_hours=72, dl_multiplier=1.0)
    b = S.field_analyze(obs, budget=0, forecast_day=300, forecast_stagnation_hours=72, dl_multiplier=1.0)
    assert a["qoi"]["quantiles"] == b["qoi"]["quantiles"]

def test_range_check_ui_strings():
    js = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")
    for s in ("HOW SOLID IS THIS RANGE?", "of 3.", "COPY THIS CHECK",
              "All three stay under the test limit.", "One of these crosses the test limit.",
              "The range moves from"):
        assert s in js, s