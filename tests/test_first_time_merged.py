"""First-time merged walk-through fixes."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")


def test_run_button_says_run_analysis():
    assert '<button class="btn primary" id="rerun">Run analysis</button>' in APP


def test_plain_meaning_uses_first_check_day():
    assert "The plan's first check is on day" in APP


def test_example_toast_says_run_analysis():
    assert 'Tick the confirmation, then Run analysis.' in APP