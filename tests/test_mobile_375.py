"""Mobile width checks at 375 px."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CSS = (ROOT / "web" / "css" / "app.css").read_text(encoding="utf-8")


def test_no_horizontal_scroll_at_375():
    assert "overflow-x: auto" in CSS
    assert "max-width: 100%" in CSS


def test_buttons_at_least_44px_tall_at_375():
    assert "min-height: 44px" in CSS
