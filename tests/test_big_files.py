"""Big Field files: 20,000-row CSV/.xlsx limit, cut warning, same-answers check and fast speed smoke."""
from __future__ import annotations

import time
from pathlib import Path

import pytest

from webapp import service as S

ROOT = Path(__file__).resolve().parents[1]
FIELD_JS = ROOT / "web" / "js" / "field_file.js"

GEOMETRY = "HDPE A 3/4in"
TARGET_DAY = 306.0


def make_rows(rows: int, extra_invalid: bool = False) -> str:
    lines = ["day,value,stagnation_hours"]
    for i in range(rows):
        if extra_invalid and i == 20001:
            lines.append("999.9,not-a-number,1")
        else:
            lines.append(f"{i * 0.015:.4f},{2.0 + (i % 17) * 0.03:.3f},0.2")
    return "\n".join(lines) + "\n"


@pytest.fixture(scope="module")
def big_run():
    parsed = S.parse_field_csv(make_rows(20000))
    body = dict(observations=parsed["observations"], budget=0, objective="qoi_var", threshold=5,
                geometry=GEOMETRY, forecast_stagnation_hours=72, forecast_day=parsed["forecast_day"])
    started = time.perf_counter()
    result20 = S.field_analyze(**body)
    elapsed = time.perf_counter() - started
    # Same time span, cut to 5,000 rows: every 4th row, same target day and settings.
    obs5 = parsed["observations"][::4]
    result5 = S.field_analyze(**dict(body, observations=obs5))
    return dict(parsed=parsed, result20=result20, result5=result5, elapsed=elapsed)


def test_20000_row_field_run_shape_and_speed_smoke(big_run):
    parsed = big_run["parsed"]
    result = big_run["result20"]
    assert parsed["n_points"] == parsed["n_used"] == 20000
    assert parsed["rows_in_file"] == 20000 and parsed["truncated"] is False
    assert parsed["data_check"]["rows_read"] == 20000
    assert parsed["forecast_day"] == TARGET_DAY
    assert len(parsed["observations"]) == 20000
    assert result["diagnostics"]["n_obs"] == 20000
    assert len(result["observations"]) == 20000
    assert len(result["obs_fit"]["q50"]) == 20000
    assert len(result["histories"][0]["curve"]) == 20000
    assert result["qoi"]["t_start"] == TARGET_DAY
    # Fast smoke check: one full 20,000-row run, not a timing benchmark loop.
    # A loaded machine can take twice as long; this test is here to catch a
    # real slowdown, not to measure speed, so the limit is generous.
    assert big_run["elapsed"] < 45.0, f"20,000-row Field run took {big_run['elapsed']:.1f} s"


def test_20000_row_file_and_same_data_cut_to_5000_same_where_the_method_allows(big_run):
    a = big_run["result20"]
    b = big_run["result5"]
    # Same inputs, settings and forecast target: these figures cannot depend on the row limit.
    for key in ("mode", "kind", "units", "geometry", "budget", "objective", "forecast_stagnation_hours"):
        assert a[key] == b[key], key
    assert a["qoi"]["t_start"] == b["qoi"]["t_start"] == TARGET_DAY
    assert a["qoi"]["tau"] == b["qoi"]["tau"]
    assert a["qoi"]["stagnation_hours"] == b["qoi"]["stagnation_hours"]
    assert a["qoi"]["threshold"] == b["qoi"]["threshold"]
    assert a["qoi"]["label"] == b["qoi"]["label"]
    # The display days depend on the last sample day, which is within 0.05 days here, so the same days show.
    assert a["display"] == b["display"]
    for key in ("n_scenarios", "n_phys", "n_conc", "ensemble", "sigma", "plan_sigma", "dl"):
        assert a["diagnostics"][key] == b["diagnostics"][key], key

    # Data-dependent figures cannot match: the 20,000-row file uses 4 times as many rows.
    assert a["diagnostics"]["n_obs"] == 20000 and b["diagnostics"]["n_obs"] == 5000
    assert len(a["obs_fit"]["q50"]) == 20000 and len(b["obs_fit"]["q50"]) == 5000
    assert a["qoi"]["quantiles"] != b["qoi"]["quantiles"]
    assert a["qoi"]["prior_quantiles"] != b["qoi"]["prior_quantiles"]
    assert a["bands"] != b["bands"]
    assert a["prior_bands"] != b["prior_bands"]
    assert a["histories"] != b["histories"]
    # The input echo keeps all rows of each file, and the 20,000-row echo starts with the cut rows.
    assert len(a["observations"]) == 20000 and len(b["observations"]) == 5000
    assert a["observations"][0] == b["observations"][0]


def test_cut_warning_uses_20000_rows_and_a_longer_file_is_cut():
    full = S.parse_field_csv(make_rows(20000))
    assert full["n_points"] == 20000 and full["truncated"] is False
    cut = S.parse_field_csv(make_rows(20001, extra_invalid=True))
    assert cut["n_points"] == cut["n_used"] == 20000
    assert cut["rows_in_file"] == 20001 and cut["truncated"] is True
    assert cut["data_check"]["rows_read"] == 20000
    assert cut["observations"] == full["observations"]
    assert cut["forecast_day"] == full["forecast_day"]
    js = FIELD_JS.read_text(encoding="utf-8")
    assert "FIELD_FILE_MAX_ROWS = 20000" in js
    assert 'FIELD_FILE_LONG_LINE = "This file is long. The tool reads the first 20,000 rows."' in js
    assert 'ROW_FULL_LINE = "This file is full at 20,000 rows."' in js
    assert 'ROW_CUT_LINE = "A row cannot be added because this file was cut at 20,000 rows."' in js
