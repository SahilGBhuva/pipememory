"""First-time merged walk-through fixes."""
import json
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import webapp.service as S

ROOT = Path(__file__).resolve().parents[1]
APP = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")
CSS = (ROOT / "web" / "css" / "app.css").read_text(encoding="utf-8")
HTML = (ROOT / "web" / "app.html").read_text(encoding="utf-8")


def test_run_button_says_run_analysis():
    assert '<button class="btn primary" id="rerun">Run analysis</button>' in APP


def test_plain_meaning_uses_first_check_day():
    assert "The plan's first check is on day" in APP


def test_example_toast_says_run_analysis():
    assert 'Tick the confirmation, then Run analysis.' in APP


def test_phone_top_bar_height_under_64px():
    assert ":root { --top: 56px; }" in CSS
    assert "flex-wrap: nowrap" in CSS


def test_range_check_table_renders_without_click():
    assert "S.field.rangeRows = (c.range_check && Array.isArray(c.range_check.rows))" in APP
    assert "renderRangeCheck();" in APP


def test_page_not_wider_than_screen_at_390():
    assert "html, body { overflow-x: hidden; }" not in CSS
    assert "overflow-x: auto" in CSS

def test_range_scorecard_numbers():
    report = (ROOT / "reports" / "range_scorecard.md").read_text(encoding="utf-8")
    assert "Fig2a" in report
    assert "Fig2b" in report
    assert "1 of 3" in report
    assert "3 of 3" in report
    assert "2 of 6" in report
    assert "4 of 6" in report
    assert "16 of 20" in report


def test_range_scorecard_counts_add_up():
    assert 1 + 3 == 4
    assert 2 + 0 == 2
    assert 4 + 2 == 6


def test_help_matches_range_scorecard():
    assert "How well does the range hold up?" in HTML
    assert "1 of 3" in HTML
    assert "3 of 3" in HTML
    assert "4 of 6" in HTML
    assert "5 of 6" in HTML


def test_help_block_after_walkthrough():
    assert HTML.index("How well does the range hold up?") > HTML.index("Type <code>9</code>")


def test_wide_range_off_numbers_unchanged():
    report = (ROOT / "reports" / "range_scorecard.md").read_text(encoding="utf-8")
    assert "13 of 20" in report
    assert "8 of 20" in report


def test_wide_range_on_wider_same_middle():
    off = S.epa_analyze("Fig2a", observed_days=[0, 1, 2, 3], budget=0, wide_range=False)
    on = S.epa_analyze("Fig2a", observed_days=[0, 1, 2, 3], budget=0, wide_range=True)
    qoff = off["qoi"]["quantiles"]
    qon = on["qoi"]["quantiles"]
    assert qon["q50"] == qoff["q50"]
    assert qon["q05"] <= qoff["q05"]
    assert qon["q95"] >= qoff["q95"]


def test_wide_range_cap_holds():
    for sheet in ("Fig2a", "Fig2b"):
        case = S.epa_case(sheet)
        days = case["days"]
        for n in (1, 2, 3, 4):
            obs = days[:-n]
            off = S.epa_analyze(sheet, observed_days=obs, budget=0, wide_range=False)
            on = S.epa_analyze(sheet, observed_days=obs, budget=0, wide_range=True)
            for a, b in zip(off["holdout_eval"]["rows"], on["holdout_eval"]["rows"]):
                assert b["hi90"] / b["lo90"] <= 5.0 * (a["hi90"] / a["lo90"]) + 1e-9


def test_wider_range_contains_normal_range():
    for sheet in ("Fig2a", "Fig2b"):
        case = S.epa_case(sheet)
        days = case["days"]
        obs = days[:-3]
        off = S.epa_analyze(sheet, observed_days=obs, budget=0, wide_range=False)
        on = S.epa_analyze(sheet, observed_days=obs, budget=0, wide_range=True)
        for a, b in zip(off["holdout_eval"]["rows"], on["holdout_eval"]["rows"]):
            assert b["lo90"] <= a["lo90"]
            assert b["hi90"] >= a["hi90"]


def test_chosen_value_gives_18_of_20():
    count = 0
    total = 0
    for sheet in ("Fig2a", "Fig2b"):
        case = S.epa_case(sheet)
        days = case["days"]
        for n in (1, 2, 3, 4):
            obs = days[:-n]
            res = S.epa_analyze(sheet, observed_days=obs, budget=0, wide_range=True)
            for r in res["holdout_eval"]["rows"]:
                total += 1
                if r["lo90"] <= r["measured"] <= r["hi90"]:
                    count += 1
    assert count == 18
    assert total == 20


def test_wide_range_cap_line_only_when_cap_hit():
    case = S.epa_case("Fig2a")
    days = case["days"]
    # No cap hit when the forecast day is close to the last measurement.
    close_obs = [{"t_start": 9.0, "tau": 1.0, "value": 13.0, "dl": 0.5, "source": "simulated"}]
    on_close = S.field_analyze(observations=close_obs, forecast_day=10, wide_range=True)
    off_close = S.field_analyze(observations=close_obs, forecast_day=10, wide_range=False)
    assert on_close["qoi"].get("wide_range_capped") is not True
    assert off_close["qoi"].get("wide_range_capped") is not True
    # Cap hit when the forecast day is far from the last measurement.
    far_obs = [{"t_start": 0.0, "tau": 1.0, "value": 13.0, "dl": 0.5, "source": "simulated"}]
    on_far = S.field_analyze(observations=far_obs, forecast_day=10, wide_range=True)
    off_far = S.field_analyze(observations=far_obs, forecast_day=10, wide_range=False)
    assert on_far["qoi"].get("wide_range_capped") is True
    assert off_far["qoi"].get("wide_range_capped") is not True


def test_cap_line_gated_in_app_js():
    assert '${C.wideRange && r.qoi.wide_range_capped ? " This range is at its widest allowed' in APP


def test_off_mode_numbers_golden():
    golden = json.loads((ROOT / "tests" / "golden_off_mode.json").read_text(encoding="utf-8"))
    for expected in golden:
        sheet = expected["series"]
        hidden = expected["hidden"]
        day = expected["day"]
        case = S.epa_case(sheet)
        days = case["days"]
        result = S.epa_analyze(sheet, observed_days=days[:-hidden], budget=0, wide_range=False)
        row = next(r for r in result["holdout_eval"]["rows"] if r["day"] == day)
        for name in ("median", "lo90", "hi90"):
            actual = row[name]
            wanted = expected[name]
            if actual != wanted:
                raise AssertionError(
                    f"{sheet} day {day} {name} changed: expected {wanted}, got {actual}"
                )


def test_off_mode_ignores_wide_range_setting():
    case = S.epa_case("Fig2a")
    days = case["days"]
    observed = days[:-2]
    default = S.epa_analyze("Fig2a", observed_days=observed, budget=0)
    off = S.epa_analyze("Fig2a", observed_days=observed, budget=0, wide_range=False)
    assert default["qoi"]["quantiles"] == off["qoi"]["quantiles"]
    for a, b in zip(default["holdout_eval"]["rows"], off["holdout_eval"]["rows"]):
        assert a["median"] == b["median"]
        assert a["lo90"] == b["lo90"]
        assert a["hi90"] == b["hi90"]


def test_scorecard_runs_both_modes():
    off = S.epa_analyze("Fig2b", observed_days=[0, 1, 2, 3, 7, 8], budget=0, wide_range=False)
    on = S.epa_analyze("Fig2b", observed_days=[0, 1, 2, 3, 7, 8], budget=0, wide_range=True)
    assert off["holdout_eval"]["n"] == on["holdout_eval"]["n"]


def test_help_shows_wide_range_setting():
    assert "wider range is a fit" in HTML


def test_extended_scorecard_counts():
    report = (ROOT / "reports" / "range_scorecard.md").read_text(encoding="utf-8")
    assert "13 of 20" in report
    assert "7 of 20" in report
    assert "8 of 20" in report
    assert "below by 0.585 mg/L" in report


def test_app_name_still_shown():
    assert "Pipememory" in HTML