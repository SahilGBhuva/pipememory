"""Built-in Field example data: 40 made-up rows, notice, blocks, fixed answer and reports."""
from __future__ import annotations

import copy
import json
import re
import subprocess
from pathlib import Path

from fastapi.testclient import TestClient

import app as A
from webapp import report as RPT
from webapp import service as S

ROOT = Path(__file__).resolve().parents[1]
HTML = ROOT / "web" / "app.html"
CSS = ROOT / "web" / "css" / "app.css"
APP_JS = ROOT / "web" / "js" / "app.js"
FIRST_JS = ROOT / "web" / "js" / "first_run.js"
CASES_JS = ROOT / "web" / "js" / "cases_all.js"
EXAMPLE_JS = ROOT / "web" / "js" / "example_data.js"
CHANGELOG = ROOT / "CHANGELOG.md"
client = TestClient(A.app)

NAME = "Example data (40 made-up rows)"
LINE = "This is example data. It is not your own data."
SAVE_REASON = "Save case is off while example data is loaded."
PACK_REASON = "Save report pack is off while example data is loaded."


def _node(script: str) -> str:
    proc = subprocess.run(["node", "--input-type=module", "--eval", script], cwd=ROOT,
                          capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    return proc.stdout


def _example_csv() -> str:
    mod = EXAMPLE_JS.read_text(encoding="utf-8")
    return re.search(r"export const EXAMPLE_CSV = `(.*?)`;", mod, re.S).group(1)


def _parsed():
    resp = client.post("/api/field/parse_csv", json={"text": _example_csv()})
    assert resp.status_code == 200, resp.text
    return resp.json()


def _analyze(obs):
    body = dict(observations=obs, budget=3, objective="qoi_var", threshold=5,
                geometry="HDPE A 3/4in", forecast_stagnation_hours=72, forecast_day=300)
    resp = client.post("/api/field/analyze", json=body)
    assert resp.status_code == 200, resp.text
    return resp.json()


def _without_runtime(result):
    out = copy.deepcopy(result)
    out.pop("runtime_s", None)
    return out


def test_example_module_data_and_first_run_example_button_are_local_and_keyboard_ready():
    mod = EXAMPLE_JS.read_text(encoding="utf-8")
    first = FIRST_JS.read_text(encoding="utf-8")
    html = HTML.read_text(encoding="utf-8")
    for banned in ("fetch(", "XMLHttpRequest", "WebSocket", "sendBeacon", "localStorage", "sessionStorage", "/api/", "import "):
        assert banned not in mod, banned
    assert not re.search(r"https?://", mod)
    assert f'EXAMPLE_NAME = "{NAME}"' in mod
    assert f'EXAMPLE_LINE = "{LINE}"' in mod
    assert 'EXAMPLE_BUTTON_TEXT = "TRY AN EXAMPLE"' in mod
    assert 'EXAMPLE_OWN_TEXT = "LOAD YOUR OWN FILE"' in mod

    # Step 1 has TRY AN EXAMPLE first and LOAD A FILE second, both native focusable buttons.
    panel_start = html.index('<section class="first-run" id="first-run"')
    panel_end = html.index("</section>", panel_start) + len("</section>")
    panel = html[panel_start:panel_end]
    load_step = re.search(r'<li class="first-run-step" data-first-step="load">(.*?)</li>', panel, re.S).group(1)
    example_pos = load_step.index('data-first-go="example">TRY AN EXAMPLE</button>')
    load_pos = load_step.index('data-first-go="load">LOAD A FILE</button>')
    assert example_pos < load_pos
    ex_btn = re.search(r'<button[^>]*data-first-go="example"[^>]*>', load_step).group(0)
    assert 'type="button"' in ex_btn
    assert "disabled" not in ex_btn and "tabindex" not in ex_btn
    assert 'data-first-go="example">TRY AN EXAMPLE</button>' in load_step

    # Module data: 40 data rows; gaps grow from 3 days then spread out; one 72 h stagnation; 0.5 DL; above and below DL.
    rows = [line.split(",") for line in _example_csv().splitlines() if line and not line.startswith(("#", "day,"))]
    assert len(rows) == 40
    days = [float(r[0]) for r in rows]
    taus = {float(r[1]) for r in rows}
    dls = {float(r[3]) for r in rows}
    assert days == sorted(days) and len(set(days)) == 40
    gaps = [days[i + 1] - days[i] for i in range(len(days) - 1)]
    assert max(gaps[:4]) <= 3 and max(gaps[-6:]) >= 10 and gaps[-1] == 14
    assert gaps[0] == 3 and gaps[-1] > gaps[0]
    assert taus == {72.0} and dls == {0.5}
    values = [r[2] for r in rows]
    assert any(not v.startswith("<") and float(v) > 0.5 for v in values)
    assert any(v == "<0.5" for v in values)
    assert sum(1 for v in values if v == "<0.5") == 16

    # First-run wiring binds every button, passes its action, and still handles the old single-button harness.
    script = f"""
const m = await import({json.dumps(FIRST_JS.as_uri())});
const check = (ok, msg) => {{ if (!ok) throw new Error(msg); }};
const makeBtn = (go) => ({{ attrs: {{ "data-first-go": go }}, listeners: [], getAttribute(k) {{ return this.attrs[k] ?? null; }},
  addEventListener(t, fn) {{ if (t === "click") this.listeners.push(fn); }}, fire() {{ for (const fn of this.listeners) fn({{ preventDefault() {{}} }}); }} }});
const tick = {{ textContent: "" }}, state = {{ textContent: "" }};
const exampleBtn = makeBtn("example"), loadBtn = makeBtn("load");
const step = {{
  attrs: {{ "data-first-step": "load" }}, classList: {{ toggle() {{}} }}, setAttribute() {{}},
  getAttribute(k) {{ return this.attrs[k] ?? null; }},
  querySelector(sel) {{ if (sel === "[data-first-go]") return exampleBtn; if (sel === ".first-run-tick") return tick; if (sel === ".first-run-state") return state; return null; }},
  querySelectorAll(sel) {{ return sel === "[data-first-go]" ? [exampleBtn, loadBtn] : []; }},
}};
const section = {{ hidden: false, classList: {{ toggle() {{}} }}, setAttribute() {{}}, removeAttribute() {{}},
  querySelectorAll(sel) {{ return sel === "[data-first-step]" ? [step] : []; }} }};
const storage = {{ map: new Map(), getItem(k) {{ return this.map.get(k) ?? null; }}, setItem(k, v) {{ this.map.set(k, String(v)); }} }};
const got = [];
m.wireFirstRun({{ section, storage, getState: () => ({{ file: null, obs: [], res: null, pending: false, runCurrent: false }}),
  getMode: () => "field", onGo: (id, action) => got.push([id, action ?? null]) }});
exampleBtn.fire(); loadBtn.fire();
check(JSON.stringify(got) === JSON.stringify([["load", "example"], ["load", "load"]]), "both step 1 buttons call onGo with action: " + JSON.stringify(got));
check([...exampleBtn.listeners, ...loadBtn.listeners].length === 2, "both buttons bound");
// Old single-button fake DOM still binds the fallback querySelector button.
    const oldBtn = makeBtn("check"), oldGot = [];
const oldStep = {{ attrs: {{ "data-first-step": "check" }}, classList: {{ toggle() {{}} }}, setAttribute() {{}},
  getAttribute(k) {{ return this.attrs[k] ?? null; }}, querySelector(sel) {{ return sel === "[data-first-go]" ? oldBtn : null; }} }};
const oldSection = {{ hidden: false, classList: {{ toggle() {{}} }}, setAttribute() {{}}, removeAttribute() {{}},
  querySelectorAll(sel) {{ return sel === "[data-first-step]" ? [oldStep] : []; }} }};
m.wireFirstRun({{ section: oldSection, storage, getState: () => ({{ file: null, obs: [], res: null, pending: false, runCurrent: false }}),
  getMode: () => "field", onGo: (id, action) => oldGot.push([id, action ?? null]) }});
oldBtn.fire();
check(JSON.stringify(oldGot) === JSON.stringify([["check", "check"]]), "fallback single button: " + JSON.stringify(oldGot));
console.log(JSON.stringify({{ ok: true }}));
"""
    assert json.loads(_node(script))["ok"] is True
    assert "querySelectorAll" in first and 'data-first-go' in first


def test_example_analysis_result_and_fixed_wait_check_are_deterministic():
    parsed = _parsed()
    assert parsed["n_used"] == 40 and len(parsed["observations"]) == 40
    assert parsed["warnings"] == []
    assert all(o["tau"] == 3 and o["dl"] == 0.5 and o["sampled"] is True for o in parsed["observations"])
    obs = [dict(t_start=o["t_start"], tau=o["tau"], value=o["value"], dl=o["dl"],
                sampled=o.get("sampled", True), source="example") for o in parsed["observations"]]

    r1 = _analyze(obs)
    r2 = _analyze(obs)
    assert _without_runtime(r1) == _without_runtime(r2), "all forecast numbers, plan and warnings must repeat"
    q = r1["qoi"]["quantiles"]
    assert {k: q[k] for k in ("q05", "q25", "q50", "q75", "q95")} == {
        "q05": 0.02665, "q25": 0.04729, "q50": 0.05748, "q75": 0.06455, "q95": 0.2876}
    assert r1["qoi"]["t_start"] == 300.0 and r1["qoi"]["tau"] == 3.0
    assert r1["qoi"]["p_exceed"] == 0.0
    assert r1["diagnostics"]["mismatch"] is False
    assert [(p["t_start"], p["tau"]) for p in r1["plan"][:3]] == [(294.0, 3.0), (291.0, 3.0), (288.0, 3.0)]
    warns = " ".join(r1["diagnostics"]["warnings"])
    assert "Only ~6 effective physics scenarios remain; results are coarse." in warns
    assert "Model limit" in warns or "MODEL LIMIT" in warns

    inputs = dict(observations=obs, geometry="HDPE A 3/4in", budget=3, objective="qoi_var", threshold=5,
                  forecast_stagnation_hours=72, forecast_day=300, limit_unit="ug/L")
    wbody = dict(scenario="field", inputs=inputs, options=dict(flush_log_ok=False, slow_path=False))
    w1 = client.post("/api/sample-wait-check", json=wbody)
    w2 = client.post("/api/sample-wait-check", json=wbody)
    assert w1.status_code == 200 and w2.status_code == 200
    wait = w1.json()
    assert wait == w2.json()
    assert wait["summary"] == "Sample wait check: 5 waits checked."
    assert wait["no_real_difference"] is False
    assert "longer wait makes no real difference" not in wait["help"]
    assert wait["rows"] == [
        {"wait_hours": "72", "day_forecast_range": "Day 300: 0.027–0.288 µg/L", "change": "0.00 / 0.00 µg/L", "is_own_wait": True},
        {"wait_hours": "96", "day_forecast_range": "Day 300: 0.028–0.309 µg/L", "change": "0.00 / +0.02 µg/L", "is_own_wait": False},
        {"wait_hours": "144", "day_forecast_range": "Day 300: 0.029–0.338 µg/L", "change": "0.00 / +0.05 µg/L", "is_own_wait": False},
        {"wait_hours": "240", "day_forecast_range": "Day 300: 0.030–0.371 µg/L", "change": "0.00 / +0.08 µg/L", "is_own_wait": False},
        {"wait_hours": "2000", "day_forecast_range": "Day 300: 0.018–0.414 µg/L", "change": "-0.01 / +0.13 µg/L", "is_own_wait": False},
    ]
    assert wait["csv"] == (
        "Sample wait (hours),Day forecast range,Change from own wait (low / high)\n"
        "72,Day 300: 0.027–0.288 µg/L,0.00 / 0.00 µg/L\n"
        "96,Day 300: 0.028–0.309 µg/L,0.00 / +0.02 µg/L\n"
        "144,Day 300: 0.029–0.338 µg/L,0.00 / +0.05 µg/L\n"
        "240,Day 300: 0.030–0.371 µg/L,0.00 / +0.08 µg/L\n"
        "2000,Day 300: 0.018–0.414 µg/L,-0.01 / +0.13 µg/L\n")


def test_example_methods_note_print_report_and_saved_report_say_example_data_and_change_nothing_else():
    parsed = _parsed()
    obs = [dict(t_start=o["t_start"], tau=o["tau"], value=o["value"], dl=o["dl"],
                sampled=o.get("sampled", True), source="example") for o in parsed["observations"]]
    result = _analyze(obs)
    payload = {"state": result, "data_file": NAME, "limit_unit": "ug/L", "rows_read": 40}
    note = client.post("/api/methods-note", json=payload)
    report = client.post("/api/report", json=payload)
    report_file = client.post("/api/report-file", json=payload)
    assert note.status_code == 200 and report.status_code == 200 and report_file.status_code == 200
    assert "Example data" in note.json()["text"]
    assert "field data file Example data (40 made-up rows)" in note.json()["text"]
    for page in (report.text, report_file.text):
        assert "Example data" in page
        assert "Data came from:</b> Example data (40 made-up rows)" in page or "Example data (40 made-up rows)" in page
    # No read-clock number is sent for the example, so this sentence repeats exactly.
    assert "File check: 40 rows read; 40 rows used." in note.json()["text"]
    assert "read in" not in note.json()["text"]

    real = "my-lab-results.csv"
    real_note = S.methods_note_text(result, data_file=real, limit_unit="ug/L", rows_read=40)
    assert note.json()["text"].replace(NAME, real) == real_note
    page_ex = RPT.print_report_html(result, generated="2026-12-23", build="abc1234", version=S.APP_VERSION,
                                    data_file=NAME, limit_unit="ug/L", rows_read=40)
    page_real = RPT.print_report_html(result, generated="2026-12-23", build="abc1234", version=S.APP_VERSION,
                                      data_file=real, limit_unit="ug/L", rows_read=40)
    assert page_ex.replace(NAME, real) == page_real
    assert page_ex.replace(NAME, real) in page_real or page_real.replace(real, NAME) == page_ex
    # The report-file path uses the same report source; only the example name carries the label.
    page_file_ex = RPT.print_report_html(result, generated="2026-12-23", build="abc1234", version=S.APP_VERSION,
                                         data_file=NAME, limit_unit="ug/L", rows_read=40)
    assert "Example data" in page_file_ex
    # Exporting the result is not blocked: plan export and wait-check CSV keep their own paths.
    js = APP_JS.read_text(encoding="utf-8")
    wait_js = (ROOT / "web" / "js" / "wait_check.js").read_text(encoding="utf-8")
    export_block = js[js.index("async function exportPlan()"):js.index("function download(blob, name)")]
    assert "exampleBlocksCaseFiles" not in export_block and "EXAMPLE_SAVE_REASON" not in export_block
    assert "#wait-check-download" in wait_js and "Download table (CSV)" in wait_js
    assert "exampleBlocksCaseFiles" not in wait_js and "EXAMPLE_SAVE_REASON" not in wait_js


def test_example_notice_blocks_real_file_clearing_reload_and_pack_rules():
    js = APP_JS.read_text(encoding="utf-8")
    css = CSS.read_text(encoding="utf-8")
    cases = CASES_JS.read_text(encoding="utf-8")
    html = HTML.read_text(encoding="utf-8")
    mod = EXAMPLE_JS.read_text(encoding="utf-8")

    # Exact notice line and button are rendered above the Field table while the example is loaded.
    assert f'EXAMPLE_LINE = "{LINE}"' in mod
    assert 'EXAMPLE_OWN_TEXT = "LOAD YOUR OWN FILE"' in mod
    assert 'id="example-line">${esc(EXAMPLE_LINE)}</p>' in js
    assert 'id="example-load-own" type="button">${esc(EXAMPLE_OWN_TEXT)}</button>' in js
    field_render = js[js.index("function renderCh2()"):js.index("function renderCh2()") + 7000]
    assert 'exampleNoticeShown()' in field_render and 'example-banner' in field_render
    assert field_render.index("field-limits") < field_render.index("example-banner") < field_render.index('id="obs-table"')
    assert 'exampleOwn.onclick' in js and 'fieldFileInput.click()' in js

    # Loader: local endpoint only, 40 parsed rows, no pending/last-run write, clears pending, fixed settings.
    loader = js[js.index("async function loadExampleData()"):js.index("function goToFirstRunStep(stepId)")]
    assert "api(FIELD_FILE_URL, { text: EXAMPLE_CSV })" in loader
    assert "dataCheckFromParse(EXAMPLE_NAME, parsed)" in loader
    assert "delete check.seconds;" in loader
    assert 'S.field.file = { name: EXAMPLE_NAME, example: true' in loader
    assert 'source: "example"' in loader
    assert 'S.field.forecastDay = String(EXAMPLE_FORECAST_DAY);' in loader
    assert 'forecastDay = String(EXAMPLE_FORECAST_DAY)' in mod or 'EXAMPLE_FORECAST_DAY = 300' in mod
    assert "clearDataCheck(lastRunStorage());" in loader
    for banned in ("storePendingFieldCheck(", "writeDataCheck(", "writeLastRun(", "localStorage", "sessionStorage", "fetch(", "http://"):
        assert banned not in loader, banned
    assert "refresh(" not in loader and "runCustom(" not in loader
    assert 'if (stepId === "load" && arguments[1] === "example") { loadExampleData(); return; }' in js
    go_start = js.index("function goToFirstRunStep(stepId)")
    go_block = js[go_start:js.index("function customSetupLimits()", go_start)]
    assert "fetch(" not in go_block and "refresh(" not in go_block and "runCustom(" not in go_block
    # Store skip: an example check or edit never becomes a pending record that could reload.
    store = js[js.index("function storePendingFieldCheck"):js.index("function resultChartStorage")]
    assert "S.field.file.example === true" in store and "clearDataCheck(lastRunStorage());" in store
    # Last run and cases are blocked for the example or its result.
    assert "function exampleNoticeShown()" in js and "function resultIsExample()" in js
    assert "function exampleBlocksCaseFiles()" in js
    assert "btn.disabled = on;" in js and "btn.setAttribute(\"aria-label\", EXAMPLE_SAVE_REASON)" in js
    assert "saveLastRunIfFinished" in js and "if (m === \"field\" && exampleBlocksCaseFiles()) return null;" in js
    save_dialog = js[js.index("function openSaveDialog()"):js.index("$(\"#btn-save-case\").onclick")]
    assert "exampleBlocksCaseFiles()" in save_dialog and "EXAMPLE_SAVE_REASON" in save_dialog
    dl_case = js[js.index("async function downloadCase("):js.index("function openSaveDialog()")]
    assert "exampleBlocksCaseFiles()" in dl_case and "EXAMPLE_SAVE_REASON" in dl_case
    # Real file load makes a fresh non-example file object; a failed real file after example resets the example rows.
    onchange = js[js.index("if (fieldFileInput) fieldFileInput.onchange"):js.index('body.querySelector("#data-check-clear")')]
    assert "S.field.file = { name: f.name, warnings, check, columns };" in onchange
    assert "const prevWasExample = !!(S.field.file && S.field.file.example === true);" in onchange
    assert "if (prevWasExample) clearFieldResultForDataChange();" in onchange
    assert "const wasExample = !!(S.field.file && S.field.file.example === true);" in onchange
    assert "S.field.obs = structuredClone(S.meta.field_default_observations);" in onchange
    # Clear example file resets to default rows and clears the example result so no example result can be saved.
    clear = js[js.index('body.querySelector("#data-check-clear")'):js.index('const fw = $("#field-wait")')]
    assert "const wasExample = S.field.file.example === true;" in clear
    assert "clearFieldResultForDataChange();" in clear
    assert "S.field.file = null;" in clear and "S.field.obs = structuredClone(S.meta.field_default_observations);" in clear
    assert "refresh(" not in clear

    # Pack button pure state + wiring: off with reason while example blocks, normal otherwise.
    assert "export function allCasesPackButtonState" in cases
    assert "getPackBlockReason" in cases and "const blocked = packBlockReason();" in cases
    assert "getPackBlockReason: () => (exampleBlocksCaseFiles() ? EXAMPLE_PACK_REASON : \"\")," in js
    assert "aria-label" in html or "btn-save-case" in html
    script = f"""
const m = await import({json.dumps(CASES_JS.as_uri())});
const check = (ok, msg) => {{ if (!ok) throw new Error(msg); }};
const blocked = m.allCasesPackButtonState(2, {json.dumps(PACK_REASON)});
check(blocked.disabled === true && blocked.ariaLabel === {json.dumps(PACK_REASON)} && blocked.text === m.ALL_CASES_PACK_TEXT, "blocked state: " + JSON.stringify(blocked));
const none = m.allCasesPackButtonState(0, "");
check(none.disabled === true && none.text === m.ALL_CASES_PACK_TEXT && none.ariaLabel === m.ALL_CASES_PACK_TEXT, "none: " + JSON.stringify(none));
const two = m.allCasesPackButtonState(2, "");
check(two.disabled === false && two.text === m.ALL_CASES_PACK_TEXT + " (2)" && two.ariaLabel === two.text, "two: " + JSON.stringify(two));
console.log(JSON.stringify({{ ok: true }}));
"""
    assert json.loads(_node(script))["ok"] is True
    assert 'EXAMPLE_SAVE_REASON = "Save case is off while example data is loaded."' in mod
    assert 'EXAMPLE_PACK_REASON = "Save report pack is off while example data is loaded."' in mod
    assert "Save case is off while example data is loaded." in mod
    assert "Save report pack is off while example data is loaded." in mod

    # CSS wraps, scales, handles high contrast and phone width, hides in print; never touches #obs-table in first-run slice.
    for needle in (".example-banner {", ".example-banner .example-line", ".example-banner .example-load-own",
                   "flex-wrap: wrap", "overflow-wrap: anywhere", "var(--display-text-scale, 1)",
                   "html.display-high-contrast .example-banner", "@media (max-width: 760px)", ".example-banner { display: none !important; }"):
        assert needle in css, needle
    assert "#obs-table" not in css[css.index("/* Your first run"):]
    assert "position: fixed" not in css[css.index("/* Example data notice"):css.index("/* Your first run")]
    assert "position: absolute" not in css[css.index("/* Example data notice"):css.index("/* Your first run")]
    assert ".example-banner" in css[css.index("@media print"):]

    # Changelog keeps all older words and describes this work.
    first = next(line for line in CHANGELOG.read_text(encoding="utf-8").splitlines() if line.startswith("- ") and "sorting and filters" in line)
    for needle in ("TRY AN EXAMPLE", "40-row", "This is example data. It is not your own data.", "LOAD YOUR OWN FILE",
                   "SAVE CASE", "SAVE REPORT PACK", "screen-reader", "Example data", "real file", "reload",
                   "keyboard", "390 px", "1280 px", "no sideways scroll", "outside requests", "no new dependency"):
        assert needle in first, needle
    for forbidden in ("SAVE REPORT FILE", "LARGER TEXT", "HIGH CONTRAST"):
        assert forbidden not in first, forbidden
    assert "pipememory-report-" not in first.replace("pipememory-report-pack-<date>.html", "")
