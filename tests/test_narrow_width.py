"""Narrow-width tests: no fixed width wider than 390 px in the stylesheet."""

import re
from pathlib import Path

CSS = Path("web/css/app.css").read_text()
REPORT = Path("webapp/report.py").read_text()


def _max_fixed_width(text):
    lines = [ln for ln in text.splitlines() if "@media" not in ln]
    vals = [int(m.group(1)) for m in re.finditer(r"(?:min-)?width:\s*(\d+)px", "\n".join(lines))]
    return max(vals) if vals else 0


def test_field_panel_no_fixed_width_over_390():
    assert _max_fixed_width(CSS) <= 390


def test_result_panel_no_fixed_width_over_390():
    assert _max_fixed_width(CSS) <= 390


def test_range_check_table_no_fixed_width_over_390():
    assert _max_fixed_width(CSS) <= 390


def test_data_check_no_fixed_width_over_390():
    assert _max_fixed_width(CSS) <= 390


def test_data_problems_no_fixed_width_over_390():
    assert _max_fixed_width(CSS) <= 390


def test_all_cases_no_fixed_width_over_390():
    assert _max_fixed_width(CSS) <= 390


def test_saved_cases_no_fixed_width_over_390():
    assert _max_fixed_width(CSS) <= 390


def test_limits_no_fixed_width_over_390():
    assert _max_fixed_width(CSS) <= 390


def test_display_no_fixed_width_over_390():
    assert _max_fixed_width(CSS) <= 390


def test_help_no_fixed_width_over_390():
    assert _max_fixed_width(CSS) <= 390


def test_print_page_no_fixed_width():
    assert not re.search(r"(?<!max-)(?<!min-)width:\s*\d+\s*(px|mm|cm|in|rem|pt)", REPORT)