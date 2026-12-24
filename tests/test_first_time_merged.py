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
    assert "html, body { overflow-x: hidden; }" in CSS
    assert "overflow: visible !important" in CSS

def test_app_name_still_shown():
    assert "Pipememory" in HTML