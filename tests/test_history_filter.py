"""Filter checks for the chapter 3 competing-histories list."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HELPER = ROOT / "web" / "js" / "history_filter.js"


def test_history_filter_matches_name_number_no_match_and_count_line():
    html = (ROOT / "web" / "app.html").read_text(encoding="utf-8")
    assert html.index('id="hist-filter"') < html.index('id="hist-list"')
    assert 'for="hist-search"' in html and "Find a history by name or value" in html
    assert 'id="hist-search"' in html and 'id="hist-clear"' in html and ">Clear</button>" in html
    assert 'id="hist-count"' in html and 'id="hist-empty"' in html
    js = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")
    assert 'from "./history_filter.js"' in js
    assert 'addEventListener("input", applyHistFilter)' in js
    assert 'histSearchInput.addEventListener("keydown"' in js
    assert 'row.hidden = !result.matched[i]' in js and "row.innerHTML" not in js.split("function applyHistFilter()", 1)[1].split("async function renderHistList", 1)[0]

    script = f"""
const m = await import({json.dumps(HELPER.as_uri())});
const check = (ok, msg) => {{ if (!ok) throw new Error(msg); }};
const rows = Array.from({{ length: 18 }}, (_, i) => {{
  const n = i + 1;
  if (n === 1) return "History 1: 1,234 µg/L for 5.2 days · fits 100% as well as the best match · D 2.35×10⁻⁹ cm²/s · K 26";
  if (n === 2) return "History 2: 45 µg/L for 12 days · fits 80% as well as the best match · D 1.84×10⁻⁹ cm²/s · K 25";
  return `History ${{n}}: ${{100 + n}} µg/L for ${{n}} days · fits ${{50 + n}}% as well as the best match · D 1.${{n}}0×10⁻⁹ cm²/s · K 2${{n}}`;
}});
const byName = m.filterHistories(rows, "history 2");
check(byName.shown === 1 && byName.matched[1] && !byName.matched[0], "match by name");
check(byName.countText === "1 of 18 histories", "name count: " + byName.countText);
const byNumber = m.filterHistories(rows, "2.35");
check(byNumber.shown === 1 && byNumber.matched[0], "match by number");
check(byNumber.countText === "1 of 18 histories", "number count: " + byNumber.countText);
const byComma = m.filterHistories(rows, "1,234");
check(byComma.shown === 1 && byComma.matched[0], "match by comma number");
const none = m.filterHistories(rows, "not a history");
check(none.shown === 0 && none.countText === "0 of 18 histories" && none.empty === true, "no match");
check(m.HIST_EMPTY_TEXT === "No history has that name or value.", "empty text");
const countRows = Array.from({{ length: 18 }}, (_, i) => `History ${{i + 1}}: ${{i < 3 ? "north line" : "south line"}} ${{100 + i}}`);
const three = m.filterHistories(countRows, "north");
check(three.shown === 3 && three.countText === "3 of 18 histories", "count line: " + three.countText);
console.log("history filter checks passed");
"""
    proc = subprocess.run(
        ["node", "--input-type=module", "--eval", script],
        cwd=ROOT, capture_output=True, text=True,
    )
    assert proc.returncode == 0, proc.stderr
    assert "history filter checks passed" in proc.stdout
