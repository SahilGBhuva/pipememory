"""Run compare: screen-only line under the answer against the latest saved case of the same name."""
from __future__ import annotations

import copy
import csv
import io
import json
import re
import subprocess
from functools import lru_cache
from pathlib import Path

from fastapi.testclient import TestClient

import app as A

ROOT = Path(__file__).resolve().parents[1]
RUN_JS = ROOT / "web" / "js" / "run_compare.js"
APP_JS = ROOT / "web" / "js" / "app.js"
HTML = ROOT / "web" / "app.html"
CSS = ROOT / "web" / "css" / "app.css"
README = ROOT / "README.md"
DOC = ROOT / "docs" / "Using PipeMemory.md"
CHANGELOG = ROOT / "CHANGELOG.md"
client = TestClient(A.app)

ROWS = [
    dict(t_start=0, tau=3, value=12.5, dl=0.5, sampled=True, source="user"),
    dict(t_start=4, tau=1, value=6.0, dl=0.5, sampled=True, source="user"),
    dict(t_start=6, tau=1, value=None, dl=None, sampled=False, source="user"),
    dict(t_start=8, tau=3, value=9.0, dl=0.5, sampled=True, source="user"),
]
EXPECTED_EXPORT_HEADER = [
    "case_name", "pipe_material", "inner_radius_cm", "wall_thickness_cm", "detection_limit", "unit",
    "sample_days_count", "budget", "forecast_day", "sample_wait_hours",
    "fit_q05", "fit_q25", "fit_q50", "fit_q75", "fit_q95",
    "forecast_low", "forecast_high", "status", "saved_at", "note",
]


def _node(script: str, payload=None) -> str:
    proc = subprocess.run(
        ["node", "--input-type=module", "--eval", script], cwd=ROOT,
        input=json.dumps(payload or {}), capture_output=True, text=True,
    )
    assert proc.returncode == 0, proc.stderr
    return proc.stdout


@lru_cache(maxsize=1)
def _saved_custom() -> dict:
    body = dict(
        observations=copy.deepcopy(ROWS), budget=0, objective="qoi_var", threshold=5,
        units="ug/L", material="HDPE", inner_radius_cm=1.028, wall_cm=0.308,
        forecast_day=57, forecast_stagnation_hours=72, flush_log_confirmed=True,
        wall_uncertain=False, adaptive_sigma=False, large_ensemble=False,
        flow_uncertain=False, flow_ramp=False, slow_path=False,
    )
    analyzed = client.post("/api/custom/analyze", json=body)
    assert analyzed.status_code == 200, analyzed.text
    inputs = {k: body[k] for k in (
        "units", "material", "inner_radius_cm", "wall_cm", "forecast_day",
        "forecast_stagnation_hours", "budget", "objective", "threshold", "observations",
    )}
    options = {k: body[k] for k in (
        "flush_log_confirmed", "wall_uncertain", "adaptive_sigma", "large_ensemble",
        "flow_uncertain", "flow_ramp", "slow_path",
    )}
    saved = client.post("/api/case/save", json=dict(
        scenario="custom", inputs=inputs, options=options, results=analyzed.json(), note="compare note",
    ))
    assert saved.status_code == 200, saved.text
    return saved.json()


def _record(saved: dict, name: str, saved_at: str, note: str = "") -> dict:
    record = dict(saved["saved_case"])
    record["case_name"] = name
    record["saved_at"] = saved_at
    record["note"] = note
    if saved.get("text"):
        record["case_text"] = saved["text"]
    return record


def test_compare_line_cases_no_saved_higher_lower_wider_narrower_equal_and_latest():
    record = {
        "case_name": "alpha.json", "saved_at": "2026-12-22T09:00:00Z",
        "forecast_low": "0.100", "forecast_high": "0.200",
        "case_text": json.dumps({"results": {"qoi": {"quantiles": {"q05": 0.1, "q95": 0.2}}}}),
    }
    older = {**record, "saved_at": "2026-12-20T09:00:00Z",
             "forecast_low": "0.300", "forecast_high": "0.400",
             "case_text": json.dumps({"results": {"qoi": {"quantiles": {"q05": 0.3, "q95": 0.4}}}})}
    other = {**record, "case_name": "beta.json", "saved_at": "2026-12-23T09:00:00Z",
             "forecast_low": "0.500", "forecast_high": "0.600",
             "case_text": json.dumps({"results": {"qoi": {"quantiles": {"q05": 0.5, "q95": 0.6}}}})}
    tie_old = {**record, "saved_at": "2026-12-22T09:00:00Z"}
    tie_new = {**record, "saved_at": "2026-12-22T09:00:00Z",
               "forecast_low": "0.150", "forecast_high": "0.250",
               "case_text": json.dumps({"results": {"qoi": {"quantiles": {"q05": 0.15, "q95": 0.25}}}})}
    summary_only = {"case_name": "summary.json", "saved_at": "2026-12-21T09:00:00Z",
                    "forecast_low": "0.1", "forecast_high": "0.2", "case_text": "{not json"}
    payload = {
        "record": record, "older": older, "other": other, "tieOld": tie_old, "tieNew": tie_new,
        "summaryOnly": summary_only,
    }
    script = r"""
const m = await import(__RUN_JS__);
const p = __PAYLOAD__;
const check = (ok, msg) => { if (!ok) throw new Error(msg); };
const cases = [p.record, p.older, p.other];
const line = (name, lo, hi, list = cases, unit = "µg/L") =>
  m.runCompareLine({ name, cases: list, currentLow: lo, currentHigh: hi, unit });
const eq = (got, want, label) => check(got === want, label + ": " + JSON.stringify(got) + " != " + JSON.stringify(want));

// No saved case with that name, or no name: show nothing at all.
eq(line("missing.json", 0.1, 0.2), "", "no saved case");
eq(line("", 0.1, 0.2), "", "blank name");
eq(line("alpha.json", 0.1, 0.2, null), "", "no saved list");
eq(line("alpha.json", 0.1, 0.2, [p.other]), "", "other name only");

// Latest same-name saved case by saved_at, not array position; a later array row wins a tie.
eq(line("alpha.json", 0.1, 0.2), "Last saved on 2026-12-22: 0.100–0.200 µg/L. This run is the same as the last saved one.", "latest date");
eq(m.latestSavedCase([p.tieOld, p.tieNew], "alpha.json").forecast_low, "0.150", "later row wins tie");
eq(line("alpha.json", 0.1, 0.2, [p.tieOld, p.tieNew]), "Last saved on 2026-12-22: 0.150–0.250 µg/L. This run is lower by 0.050 µg/L.", "tie picks later row");

// Equal to the figures shown: same-as line, even if the raw range differs below shown precision.
eq(line("alpha.json", 0.1004, 0.2004), "Last saved on 2026-12-22: 0.100–0.200 µg/L. This run is the same as the last saved one.", "equal shown");
eq(line("alpha.json", 0.1004, 0.1996), "Last saved on 2026-12-22: 0.100–0.200 µg/L. This run is the same as the last saved one.", "shown only same");

// Higher, lower, wider and narrower with the shown low and high figures.
eq(line("alpha.json", 0.15, 0.25), "Last saved on 2026-12-22: 0.100–0.200 µg/L. This run is higher by 0.050 µg/L.", "higher");
eq(line("alpha.json", 0.05, 0.15), "Last saved on 2026-12-22: 0.100–0.200 µg/L. This run is lower by 0.050 µg/L.", "lower");
eq(line("alpha.json", 0.05, 0.25), "Last saved on 2026-12-22: 0.100–0.200 µg/L. This run is wider by 0.100 µg/L.", "wider");
eq(line("alpha.json", 0.12, 0.18), "Last saved on 2026-12-22: 0.100–0.200 µg/L. This run is narrower by 0.040 µg/L.", "narrower");

// Stored case_text range comes first; summary fields are the fallback when case_text has no range.
eq(m.savedCaseRange(p.record).low, 0.1, "case_text range");
eq(m.savedCaseRange(p.summaryOnly).low, 0.1, "summary fallback");
eq(line("summary.json", 0.15, 0.25, [p.summaryOnly]), "Last saved on 2026-12-21: 0.100–0.200 µg/L. This run is higher by 0.050 µg/L.", "summary fallback line");

// Same format rule as the app's shown range; date uses YYYY-MM-DD; no saved date shows nothing.
eq(m.formatRunRange(0.027, 0.288), "0.027–0.288", "fmtR 0.027");
eq(m.formatRunRange(5, 20), "5.00–20.00", "fmtR 5");
check(m.savedCaseDate("2026-12-23T11:30:00Z") === "2026-12-23", "date part");
eq(line("no-date.json", 0.1, 0.2, [{ ...p.record, case_name: "no-date.json", saved_at: "" }]), "", "no date");
console.log("run compare module checks passed");
"""
    script = script.replace("__RUN_JS__", json.dumps(RUN_JS.as_uri())).replace("__PAYLOAD__", json.dumps(payload))
    out = _node(script)
    assert "run compare module checks passed" in out


def _single_report(case_text: str) -> str:
    opened = client.post("/api/case/open", json={"text": case_text})
    assert opened.status_code == 200, opened.text
    c = opened.json()
    payload = {
        "state": c["results"], "data_file": None, "sample": False,
        "case_build": c.get("saved_build") or None, "case_note": c.get("build_note") or None,
    }
    res = client.post("/api/report-file", json=payload)
    assert res.status_code == 200, res.text
    return res.text


def test_export_report_pack_print_report_and_report_file_do_not_gain_compare_line():
    saved = _saved_custom()
    record = _record(saved, "well-compare.json", "2026-12-23T11:30:00Z", "compare note")
    case_data = json.loads(record["case_text"])
    q = case_data["results"]["qoi"]["quantiles"]

    export = client.post("/api/cases/export", json={"cases": [{
        "name": record["case_name"], "text": record["case_text"],
        "saved_at": record["saved_at"], "note": record["note"],
    }]})
    assert export.status_code == 200, export.text
    parsed = list(csv.reader(io.StringIO(export.text)))
    assert parsed[0] == EXPECTED_EXPORT_HEADER
    rows = list(csv.DictReader(io.StringIO(export.text)))
    assert len(rows) == 1
    assert rows[0]["case_name"] == "well-compare.json"
    assert rows[0]["sample_days_count"] == "4"
    assert float(rows[0]["forecast_low"]) == q["q05"]
    assert float(rows[0]["forecast_high"]) == q["q95"]
    assert "Last saved on" not in export.text and "This run is" not in export.text

    report_file = _single_report(record["case_text"])
    assert "Forecast and next test for benzene" in report_file
    assert "Last saved on" not in report_file and "This run is" not in report_file

    print_report = client.post("/api/report", json={
        "state": case_data["results"], "data_file": None, "sample": False,
    })
    assert print_report.status_code == 200, print_report.text
    assert "Forecast and next test for benzene" in print_report.text
    assert "Last saved on" not in print_report.text and "This run is" not in print_report.text

    payload = {"rows": [{
        "case_name": "well-compare.json", "date_saved": "2026-12-23", "rows": "4",
        "detection_limit": "0.5", "wait_check": "Enough samples are in hand.",
        "data_check": "Pass", "note": "compare note",
    }], "report": report_file}
    script = r"""
const m = await import(__ALL_JS__);
const p = __PAYLOAD__;
const check = (ok, msg) => { if (!ok) throw new Error(msg); };
const parts = m.reportPackParts(p.report);
check(parts && parts.body, "report parts");
check(!parts.body.includes("Last saved on") && !parts.body.includes("This run is"), "body clean");
const pack = m.reportPackHtml({
  date: "2026-12-23", rows: p.rows,
  pages: [{ row: p.rows[0], error: false, body: parts.body }],
  reportCss: parts.css,
});
check(pack.includes(parts.body), "pack keeps exact report body");
check(pack.includes("Forecast and next test for benzene"), "pack keeps report content");
check(!pack.includes("Last saved on") && !pack.includes("This run is"), "pack has no compare line");
console.log("report pack clean");
"""
    script = script.replace("__ALL_JS__", json.dumps((ROOT / "web/js/cases_all.js").as_uri())).replace("__PAYLOAD__", json.dumps(payload))
    out = _node(script)
    assert "report pack clean" in out


def test_compare_wiring_example_guard_help_docs_changelog_and_layout():
    html = HTML.read_text(encoding="utf-8")
    js = APP_JS.read_text(encoding="utf-8")
    mod = RUN_JS.read_text(encoding="utf-8")
    css = CSS.read_text(encoding="utf-8")
    readme = README.read_text(encoding="utf-8")
    doc = DOC.read_text(encoding="utf-8")
    changelog = CHANGELOG.read_text(encoding="utf-8")

    assert 'import { runCompareLine } from "./run_compare.js";' in js
    assert js.count("runCompareLine") == 2, "compare helper is called only from the glance line"
    assert "export const RUN_COMPARE_SAME" in mod
    assert "export function runCompareLine" in mod
    assert not re.search(r"(?m)^\s*import\s", mod)
    assert not re.search(r"https?://", mod)
    for banned in ("fetch(", "XMLHttpRequest", "new Image", "WebSocket", "sendBeacon"):
        assert banned not in mod, banned

    helper_start = js.index("function savedCasesForCompare(")
    helper_end = js.index("function renderGlance(", helper_start)
    helper = js[helper_start:helper_end]
    assert 'S.mode === "field" && exampleBlocksCaseFiles()' in helper
    assert 'S.mode === "custom" && S.custom && (S.custom.sample || S.custom.example)' in helper
    assert 'const name = typeof S.caseFileName === "string" ? S.caseFileName.trim() : "";' in helper
    assert "unit: U()" in helper
    assert "compareLastSavedLine" in helper

    glance_end = js.index("function renderCh4(", helper_end)
    glance = js[helper_end:glance_end]
    assert "const cmpText = compareLastSavedLine(r);" in glance
    assert 'const cmp = cmpText ? `<p class="run-compare" id="run-compare">${esc(cmpText)}</p>` : "";' in glance
    assert "</div>${cmp}${dbg}`;" in glance
    no_result = glance[glance.index("if (!r)"):glance.index("const q = r.qoi.quantiles")]
    assert "run-compare" not in no_result and "compareLastSavedLine" not in no_result

    for needle in (".run-compare", "overflow-wrap: anywhere;", "max-width: 100%;",
                   "var(--display-text-scale, 1)", "@media (max-width: 760px) { .run-compare"):
        assert needle in css, needle

    help_html = re.search(r'<dialog[^>]*id="help-dlg".*?</dialog>', html, re.S).group(0)
    assert 'id="help-run-compare"' in help_html
    assert "Last saved on &lt;date&gt;: &lt;range&gt; µg/L. This run is higher, lower, wider or narrower by &lt;amount&gt;." in help_html
    assert "This run is the same as the last saved one." in help_html
    assert "example data" in help_html and "print report" in help_html

    for text, label in ((readme, "README"), (doc, "Using PipeMemory")):
        assert "`Last saved on <date>: <range> µg/L. This run is higher, lower, wider or narrower by <amount>.`" in text, label
        assert "`This run is the same as the last saved one.`" in text, label
        assert "example data" in text and "report pack" in text and "print report" in text, label
        assert "CSV export" in text, label

    section = changelog[changelog.index("## Version 0.2"):]
    next_heading = section.find("\n## ", 1)
    section = section if next_heading < 0 else section[:next_heading]
    for needle in ("Last saved on", "same as the last saved one", "higher", "lower", "wider",
                   "narrower", "example data", "CSV export", "report pack", "print report",
                   "no new dependency", "no outside request", "What is new"):
        assert needle in section, needle

    # Server report, export and saved-case modules do not know the compare line.
    for path in (ROOT / "webapp/casefile.py", ROOT / "webapp/report.py",
                 ROOT / "web/js/report_file.js", ROOT / "web/js/cases_all.js"):
        text = path.read_text(encoding="utf-8")
        assert "Last saved on" not in text and "This run is" not in text, path.name


def test_compare_line_uses_mg_per_litre_and_ignores_saved_record_without_valid_range():
    record = {
        "case_name": "mg.json", "saved_at": "2026-12-22T09:00:00Z",
        "forecast_low": "0.100", "forecast_high": "0.200",
        "case_text": json.dumps({"results": {"qoi": {"quantiles": {"q05": 0.1, "q95": 0.2}}}}),
    }
    no_range = {
        "case_name": "bad.json", "saved_at": "2026-12-22T09:00:00Z",
        "forecast_low": "", "forecast_high": "", "case_text": "{}",
    }
    payload = {"record": record, "noRange": no_range}
    script = r"""
const m = await import(__RUN_JS__);
const p = __PAYLOAD__;
const check = (ok, msg) => { if (!ok) throw new Error(msg); };
const got = m.runCompareLine({ name: "mg.json", cases: [p.record], currentLow: 0.15, currentHigh: 0.25, unit: "mg/L" });
check(got === "Last saved on 2026-12-22: 0.100–0.200 mg/L. This run is higher by 0.050 mg/L.", "mg/L line: " + got);
const none = m.runCompareLine({ name: "bad.json", cases: [p.noRange], currentLow: 0.1, currentHigh: 0.2 });
check(none === "", "no saved range: " + JSON.stringify(none));
console.log("mg/L and no-range checks passed");
"""
    script = script.replace("__RUN_JS__", json.dumps(RUN_JS.as_uri())).replace("__PAYLOAD__", json.dumps(payload))
    assert "mg/L and no-range checks passed" in _node(script)
