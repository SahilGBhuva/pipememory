"""Lab walkthrough fixes."""
import json
import subprocess
from pathlib import Path

from webapp import service as S

ROOT = Path(__file__).resolve().parents[1]

def test_mg_l_detection_limit_header_is_rejected():
    try:
        S.parse_field_csv("day,value,detection_limit_mg_l\n0,1,0.5\n")
    except ValueError as e:
        assert "must be in µg/L" in str(e)
    else:
        raise AssertionError("expected ValueError")

def test_day_error_mentions_days_since_fire():
    try:
        S.parse_field_csv("day,value\n400,1\n")
    except ValueError as e:
        assert "days since the fire" in str(e)
    else:
        raise AssertionError("expected ValueError")

def test_data_check_shows_preview_count():
    script = """
import fs from "node:fs";
const m = await import("./web/js/field_file.js");
    const check = { ok: true, rows_read: 7, first_day: "0", last_day: "24", rows: [{ day: "0", value: "1" }] };
const html = m.dataCheckHtml(check, "x.csv");
console.log(html.includes("Showing the first 5 of 7 rows.") ? "OK" : "MISSING");
"""
    proc = subprocess.run(["node", "--input-type=module", "--eval", script], cwd=ROOT,
                          capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    assert "OK" in proc.stdout

def test_flush_log_warning_is_announced():
    text = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")
    assert 'class="callout warn" role="alert"' in text