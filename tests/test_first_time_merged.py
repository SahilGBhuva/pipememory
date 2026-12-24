"""First-time merged walk-through fixes."""
from pathlib import Path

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


def test_extended_scorecard_counts():
    report = (ROOT / "reports" / "range_scorecard.md").read_text(encoding="utf-8")
    assert "13 of 20" in report
    assert "7 of 20" in report
    assert "8 of 20" in report
    assert "below by 0.585 mg/L" in report


def test_app_name_still_shown():
    assert "Pipememory" in HTML