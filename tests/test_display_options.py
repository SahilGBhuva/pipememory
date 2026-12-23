"""Display options: screen-only larger text and high contrast toggles, local storage, reset and unchanged print HTML."""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

from fastapi.testclient import TestClient

import app as A
from webapp import service as S

ROOT = Path(__file__).resolve().parents[1]
DISPLAY_JS = ROOT / "web" / "js" / "display_options.js"
APP_JS = ROOT / "web" / "js" / "app.js"
CHART_JS = ROOT / "web" / "js" / "result_chart.js"
HTML = ROOT / "web" / "app.html"
CSS = ROOT / "web" / "css" / "app.css"
CHANGELOG = ROOT / "CHANGELOG.md"
client = TestClient(A.app)


def _node(script: str) -> str:
    proc = subprocess.run(["node", "--input-type=module", "--eval", script], cwd=ROOT,
                          capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    return proc.stdout


def test_display_toggles_store_choice_reload_keep_reset_and_announce_once():
    script = f"""
const m = await import({json.dumps(DISPLAY_JS.as_uri())});
const check = (ok, msg) => {{ if (!ok) throw new Error(msg); }};
const same = (a, b, msg) => check(a === b, msg + ": " + a + " != " + b);
check(m.DISPLAY_KEY === "pm-display", "storage key");
same(m.DISPLAY_SCALE, 1.25, "scale");
same(m.DISPLAY_LARGE_TEXT, "LARGER TEXT", "large label");
same(m.DISPLAY_HIGH_CONTRAST, "HIGH CONTRAST", "contrast label");
same(m.DISPLAY_RESET_TEXT, "RESET DISPLAY", "reset label");
check(m.DISPLAY_LARGE_ON === "Larger text on." && m.DISPLAY_LARGE_OFF === "Larger text off.", "large lines");
check(m.DISPLAY_CONTRAST_ON === "High contrast on." && m.DISPLAY_CONTRAST_OFF === "High contrast off.", "contrast lines");
same(m.DISPLAY_RESET_ANNOUNCE, "Display reset: larger text off, high contrast off.", "reset line");
check(!m.DISPLAY_LARGE_ON.includes("safety") && !m.DISPLAY_CONTRAST_ON.includes("safety"), "plain lines");

class Storage {{
  constructor(init = {{}}) {{ this.data = new Map(Object.entries(init)); this.throwWrites = false; }}
  getItem(k) {{ return this.data.has(k) ? this.data.get(k) : null; }}
  setItem(k, v) {{ if (this.throwWrites) throw new Error("blocked"); this.data.set(k, String(v)); }}
}}
class ClassList {{
  constructor() {{ this.set = new Set(); }}
  toggle(n, on) {{ if (on) this.set.add(n); else this.set.delete(n); }}
  add(n) {{ this.set.add(n); }}
  remove(n) {{ this.set.delete(n); }}
  contains(n) {{ return this.set.has(n); }}
}}
class El {{
  constructor(id) {{ this.id = id || ""; this.checked = false; this.classList = new ClassList(); this.attrs = {{}}; }}
  getAttribute(name) {{ return name in this.attrs ? this.attrs[name] : null; }}
  setAttribute(name, value) {{ this.attrs[name] = String(value); }}
  closest(sel) {{ return this.id === "display-reset" && sel === "#display-reset" ? this : null; }}
}}
function makeRoot() {{
  const els = {{
    "#display-large-text": new El("display-large-text"),
    "#display-high-contrast": new El("display-high-contrast"),
    "#display-reset": new El("display-reset"),
  }};
  const listeners = {{}};
  return {{
    els,
    addEventListener(type, fn) {{ (listeners[type] ||= []).push(fn); }},
    querySelector(sel) {{ return els[sel] || null; }},
    fire(type, event) {{ for (const fn of listeners[type] || []) fn(event); }},
  }};
}}
function makeDoc() {{ return {{ documentElement: new El("html"), body: new El("body") }}; }}

// Defaults: both off, no stored choice, no announcement on load.
const storage = new Storage();
let root = makeRoot();
let doc = makeDoc();
const announced = [];
const changes = [];
let ctl = m.wireDisplayOptions({{
  root, storage, document: doc,
  announce: (line) => announced.push(line),
  onChange: (p, changed) => changes.push([changed, p]),
}});
check(!!ctl, "controller");
check(ctl.largeText() === false && ctl.highContrast() === false, "both off by default");
check(root.els["#display-large-text"].checked === false && root.els["#display-high-contrast"].checked === false, "boxes unchecked by default");
check(announced.length === 0, "no announcement on load");
check(!doc.documentElement.classList.contains("display-large-text") && !doc.documentElement.classList.contains("display-high-contrast"), "no classes by default");
check(!doc.body.classList.contains("display-large-text") && !doc.body.classList.contains("display-high-contrast"), "no body classes by default");
check(storage.getItem("pm-display") === null, "no stored choice by default");

// Turn LARGER TEXT on via change event: stored choice, checked box, class, one announcement.
root.els["#display-large-text"].checked = true;
root.fire("change", {{ target: root.els["#display-large-text"] }});
check(ctl.largeText() === true && ctl.highContrast() === false, "large on only");
same(storage.getItem("pm-display"), JSON.stringify({{ largeText: true, highContrast: false }}), "stored large choice");
check(doc.documentElement.classList.contains("display-large-text") && doc.body.classList.contains("display-large-text"), "large classes on");
check(!doc.documentElement.classList.contains("display-high-contrast"), "contrast class still off");
check(root.els["#display-large-text"].checked === true, "large box checked");
same(announced.length, 1, "one announcement on large on");
same(announced[0], "Larger text on.", "large on line");
same(changes.at(-1)[0], "largeText", "change callback key");

// Turn HIGH CONTRAST on: both on, stored, one announcement for this change.
root.els["#display-high-contrast"].checked = true;
root.fire("change", {{ target: root.els["#display-high-contrast"] }});
check(ctl.largeText() === true && ctl.highContrast() === true, "both on");
same(storage.getItem("pm-display"), JSON.stringify({{ largeText: true, highContrast: true }}), "stored both choices");
check(doc.documentElement.classList.contains("display-high-contrast") && doc.body.classList.contains("display-high-contrast"), "contrast classes on");
same(announced.length, 2, "one announcement on contrast on");
same(announced[1], "High contrast on.", "contrast on line");
same(changes.at(-1)[0], "highContrast", "change callback key contrast");

// Reload with the same storage: choices stay, boxes checked, classes applied, no announcement on load.
root = makeRoot(); doc = makeDoc(); announced.length = 0; changes.length = 0;
ctl = m.wireDisplayOptions({{
  root, storage, document: doc,
  announce: (line) => announced.push(line),
  onChange: (p, changed) => changes.push([changed, p]),
}});
check(ctl.largeText() === true && ctl.highContrast() === true, "reload keeps both on");
check(root.els["#display-large-text"].checked === true && root.els["#display-high-contrast"].checked === true, "reload checks boxes");
check(doc.documentElement.classList.contains("display-large-text") && doc.documentElement.classList.contains("display-high-contrast"), "reload applies classes");
check(announced.length === 0 && changes.length === 0, "reload is quiet");
check(root.els["#display-large-text"].getAttribute("aria-checked") === null, "native checkbox state, no extra fake state");

// Toggle large off: one announcement, storage updated, contrast stays.
root.els["#display-large-text"].checked = false;
root.fire("change", {{ target: root.els["#display-large-text"] }});
check(ctl.largeText() === false && ctl.highContrast() === true, "large off contrast stays");
same(storage.getItem("pm-display"), JSON.stringify({{ largeText: false, highContrast: true }}), "stored large off");
check(!doc.documentElement.classList.contains("display-large-text") && doc.documentElement.classList.contains("display-high-contrast"), "large class removed");
same(announced.length, 1, "one announcement on large off");
same(announced[0], "Larger text off.", "large off line");

// RESET DISPLAY via button click: both back to off, stored off, boxes unchecked, one announcement.
announced.length = 0; changes.length = 0;
root.fire("click", {{ target: root.els["#display-reset"], preventDefault() {{}} }});
check(ctl.largeText() === false && ctl.highContrast() === false, "reset both off");
same(storage.getItem("pm-display"), JSON.stringify({{ largeText: false, highContrast: false }}), "reset stored off");
check(root.els["#display-large-text"].checked === false && root.els["#display-high-contrast"].checked === false, "reset unchecks boxes");
check(!doc.documentElement.classList.contains("display-large-text") && !doc.documentElement.classList.contains("display-high-contrast"), "reset removes classes");
check(!doc.body.classList.contains("display-large-text") && !doc.body.classList.contains("display-high-contrast"), "reset removes body classes");
same(announced.length, 1, "one announcement on reset");
same(announced[0], "Display reset: larger text off, high contrast off.", "reset line");
same(changes.at(-1)[0], "reset", "reset change callback");

// Reload after reset stays off.
root = makeRoot(); doc = makeDoc(); announced.length = 0;
ctl = m.wireDisplayOptions({{ root, storage, document: doc, announce: (l) => announced.push(l) }});
check(ctl.largeText() === false && ctl.highContrast() === false, "reload after reset stays off");
check(root.els["#display-large-text"].checked === false && root.els["#display-high-contrast"].checked === false, "reload after reset boxes off");
check(announced.length === 0, "reload after reset quiet");

// High contrast off announcement through the change path.
root.els["#display-high-contrast"].checked = true;
root.fire("change", {{ target: root.els["#display-high-contrast"] }});
announced.length = 0;
root.els["#display-high-contrast"].checked = false;
root.fire("change", {{ target: root.els["#display-high-contrast"] }});
same(announced.length, 1, "one announcement on contrast off");
same(announced[0], "High contrast off.", "contrast off line");

// Blocked storage is silent; damaged storage starts clean.
const blocked = new Storage(); blocked.throwWrites = true;
root = makeRoot(); doc = makeDoc(); announced.length = 0;
ctl = m.wireDisplayOptions({{ root, storage: blocked, document: doc, announce: (l) => announced.push(l) }});
root.els["#display-large-text"].checked = true;
root.fire("change", {{ target: root.els["#display-large-text"] }});
check(ctl.largeText() === true && doc.documentElement.classList.contains("display-large-text"), "blocked storage still toggles");
same(announced.length, 1, "blocked storage announces once");
check(blocked.getItem("pm-display") === null, "blocked storage wrote nothing");

const bad = new Storage({{ "pm-display": "not json" }});
root = makeRoot(); doc = makeDoc(); announced.length = 0;
ctl = m.wireDisplayOptions({{ root, storage: bad, document: doc, announce: (l) => announced.push(l) }});
check(ctl.largeText() === false && ctl.highContrast() === false, "damaged storage starts clean");
check(announced.length === 0 && !doc.documentElement.classList.contains("display-large-text"), "damaged storage quiet");
const wrong = new Storage({{ "pm-display": JSON.stringify({{ largeText: "yes", highContrast: 1 }}) }});
check(m.readDisplayPrefs(wrong) === null, "wrong types ignored");

console.log(JSON.stringify({{ ok: true }}));
"""
    assert json.loads(_node(script))["ok"] is True


def test_display_markup_wiring_css_and_high_contrast_chart_are_local_and_accessible():
    html = HTML.read_text(encoding="utf-8")
    mod = DISPLAY_JS.read_text(encoding="utf-8")
    js = APP_JS.read_text(encoding="utf-8")
    chart = CHART_JS.read_text(encoding="utf-8")
    css = CSS.read_text(encoding="utf-8")

    # Markup: small Display section with plain labelled native checkboxes and a type=button reset.
    assert '<section class="display-prefs" id="display-prefs" aria-labelledby="display-h">' in html
    assert '<h2 id="display-h">Display</h2>' in html
    assert '<label class="display-toggle" for="display-large-text"><input type="checkbox" id="display-large-text" name="display-large-text"><span>LARGER TEXT</span></label>' in html
    assert '<label class="display-toggle" for="display-high-contrast"><input type="checkbox" id="display-high-contrast" name="display-high-contrast"><span>HIGH CONTRAST</span></label>' in html
    assert '<button class="btn display-reset" id="display-reset" type="button">RESET DISPLAY</button>' in html
    assert 'id="display-large-text" name="display-large-text" checked' not in html
    assert 'id="display-high-contrast" name="display-high-contrast" checked' not in html
    assert html.index('id="display-prefs"') < html.index('id="ch-1"')
    assert 'user-scalable' not in html and 'maximum-scale' not in html, "zoom must not be blocked"
    assert html.count('<meta name="viewport"') == 1

    # Local module only: no import, no request, no outside URL, no new dependency.
    assert not re.search(r"https?://", mod)
    assert not re.search(r"(?m)^\s*import\s", mod)
    assert "fetch(" not in mod and "XMLHttpRequest" not in mod and "new Image" not in mod
    assert "/api/" not in mod and "window.open" not in mod and "window.print" not in mod
    assert 'DISPLAY_KEY = "pm-display"' in mod and "DISPLAY_SCALE = 1.25" in mod
    assert "JSON.parse" in mod and "JSON.stringify" in mod
    assert "checked = prefs.largeText" in mod and "checked = prefs.highContrast" in mod
    assert "classList" in mod and "display-large-text" in mod and "display-high-contrast" in mod

    # App wiring: local storage, one announcement from app's live region, chart redraw on change, screen only.
    assert 'from "./display_options.js"' in js and "wireDisplayOptions({" in js
    assert 'root: $("#display-prefs")' in js and "storage: displayStorage()" in js
    assert "function displayStorage()" in js
    disp_start = js.index("displayOptions = wireDisplayOptions({")
    disp_block = js[disp_start:js.index("// Result chart", disp_start)]
    assert "announce," in disp_block and "onChange: () => resultChart?.redraw?.()" in disp_block
    chart_start = js.index("resultChart = wireResultChart({")
    chart_block = js[chart_start:js.index('$("#btn-open-case")', chart_start)]
    assert "highContrast: () => displayOptions?.highContrast?.() === true" in chart_block
    # Print and saved report payloads do not read or send display choices.
    print_start = js.index("async function printReport()")
    print_block = js[print_start:js.index("async function printLimits()", print_start)]
    assert "display" not in print_block.lower() and "localStorage" not in print_block
    file_start = js.index("function reportFileSource()")
    file_block = js[file_start:js.index("function waitCheckSource()", file_start)]
    assert "display" not in file_block.lower() and "localStorage" not in file_block

    # Chart: high contrast uses black ink, darker grid and bolder strokes, but keeps the dash pattern.
    assert "export function drawResultChart(ctx, model, width, height, opts = {})" in chart
    assert "const hc = !!(opts && opts.highContrast);" in chart
    assert 'INK = hc ? "#000000" : "#1b1f1c"' in chart
    assert 'AXIS = hc ? "#000000" : "#2b302d"' in chart
    assert 'GRID = hc ? "#666666" : "#d8d5cd"' in chart
    assert 'ctx.lineWidth = hc ? 3 : 2;' in chart
    assert "ctx.arc(x, y, hc ? 5 : 4, 0, Math.PI * 2);" in chart
    assert "setLineDash(model.lineDash || RESULT_CHART_LINE_DASH)" in chart
    assert 'RESULT_CHART_LINE_DASH = [7, 4]' in chart
    assert "wireResultChart({ host, getSource, announce, storage, width, getWidth, highContrast } = {})" in chart
    assert "const hc = typeof highContrast === \"function\" ? !!highContrast() : !!highContrast;" in chart
    assert 'sec.setAttribute("data-high-contrast", hc ? "true" : "false");' in chart

    # CSS: 25% text scale on numbers/labels/lists/tables/panels/buttons, inner table scroll, high contrast, print off.
    assert "html { --display-text-scale: 1; }" in css
    assert "html.display-large-text { --display-text-scale: 1.25; }" in css
    assert "font-size: calc(15.5px * var(--display-text-scale, 1))" in css
    assert "font-size: calc(14px * var(--display-text-scale, 1))" in css
    assert "font-size: calc(34px * var(--display-text-scale, 1))" in css
    assert "font-size: calc(12.5px * var(--display-text-scale, 1))" in css
    assert "--fs-m: calc(13px * var(--display-text-scale, 1))" in css
    assert ".display-prefs" in css and ".display-toggle input[type=checkbox]" in css and ".display-reset" in css
    assert "html.display-large-text .chapter table.data" in css and "overflow-x: auto;" in css
    assert "html.display-high-contrast {" in css and "--ink: #000000" in css and "--bg: #FFFFFF" in css
    assert "html.display-high-contrast :focus-visible { outline: 3px solid #000000 !important;" in css
    assert "border-bottom-color: #000000" in css
    assert "html.display-high-contrast #result-chart-canvas { border: 1px solid #000000; }" in css
    assert "#display-prefs { display: none !important; }" in css
    assert "forced-color-adjust" not in css, "must not fight the operating system high contrast setting"
    assert "zoom:" not in css and "zoom :" not in css, "must not use CSS zoom or block browser zoom"

    # Result chart high contrast draw check with a fake 2D context.
    script = """
const m = await import("./web/js/result_chart.js");
const check = (ok, msg) => { if (!ok) throw new Error(msg); };
function fakeCtx() {
  const rec = { strokes: [], fills: [], dashes: [], widths: [], arcs: [], fonts: [] };
  return {
    rec,
    setTransform() {}, save() {}, restore() {},
    beginPath() {}, moveTo() {}, lineTo() {},
    fillRect() {}, fillText() {},
    translate() {}, rotate() {},
    setLineDash(d) { rec.dashes.push(d.slice()); },
    stroke() { rec.strokes.push(this.strokeStyle); rec.widths.push(this.lineWidth); },
    fill() { rec.fills.push(this.fillStyle); },
    arc(x, y, r) { rec.arcs.push(r); },
    set fillStyle(v) { this._fill = v; }, get fillStyle() { return this._fill; },
    set strokeStyle(v) { this._stroke = v; }, get strokeStyle() { return this._stroke; },
    set lineWidth(v) { this._lw = v; }, get lineWidth() { return this._lw; },
    set font(v) { this._font = v; rec.fonts.push(v); }, get font() { return this._font; },
    set textAlign(v) {}, set textBaseline(v) {}, set lineJoin(v) {}, set lineCap(v) {},
  };
}
const model = {
  mode: "custom", unit: "µg/L", xLabel: "Time (days)", yLabel: "Benzene in water (µg/L)",
  forecastDay: 63, q05: 1.65, q95: 7.01, lineDash: [7, 4],
  points: [{ x: 3, y: 12.5, nd: false }, { x: 11, y: 0.5, nd: true }],
  line: [{ x: 0, y: 2 }, { x: 30, y: 3 }, { x: 63, y: 3.2 }],
};
const normal = fakeCtx();
m.drawResultChart(normal, model, 420, 204);
check(normal.rec.strokes.includes("#1b1f1c"), "default ink unchanged");
check(normal.rec.strokes.includes("#d8d5cd"), "default grid unchanged");
check(normal.rec.dashes.some((d) => d.length === 2 && d[0] === 7 && d[1] === 4), "default dashed forecast");
const hc = fakeCtx();
const info = m.drawResultChart(hc, model, 420, 204, { highContrast: true });
check(hc.rec.strokes.includes("#000000"), "high contrast black ink");
check(hc.rec.fills.includes("#000000"), "high contrast black fill");
check(hc.rec.strokes.includes("#666666"), "high contrast darker grid");
check(!hc.rec.strokes.includes("#d8d5cd"), "old grid not in high contrast");
check(hc.rec.widths.some((w) => w === 3), "high contrast thicker forecast");
check(hc.rec.arcs.length === 2 && hc.rec.arcs.every((r) => r === 5), "high contrast point radius");
check(normal.rec.arcs.length === 2 && normal.rec.arcs.every((r) => r === 4), "default point radius");
check(hc.rec.dashes.some((d) => d.length === 2 && d[0] === 7 && d[1] === 4), "high contrast keeps dashed forecast");
check(info.lineDash.length === 2 && info.lineDash[0] === 7 && info.lineDash[1] === 4, "line dash info unchanged");
check(hc.rec.fonts.some((f) => f.startsWith("bold ")), "high contrast bold labels");
console.log("ok");
"""
    assert _node(script).strip() == "ok"

    # Changelog: newest What is new entry keeps prior required words, and this increment stays listed.
    changelog_lines = CHANGELOG.read_text(encoding="utf-8").splitlines()
    first_bullet = next(line for line in changelog_lines if line.startswith("- ") and "sorting and filters" in line)
    for needle in ("What is new", "Result chart", "Limits", "no outside request", "unchanged"):
        assert needle in first_bullet, needle
    display_bullet = next(line for line in changelog_lines
                          if line.startswith("- ") and "LARGER TEXT" in line)
    for needle in ("Display", "LARGER TEXT", "HIGH CONTRAST", "RESET DISPLAY"):
        assert needle in display_bullet, needle


def test_display_toggles_are_screen_only_and_print_and_saved_report_html_stay_same():
    state = S.epa_analyze("Fig2b", budget=0)
    payload = {"state": state, "data_file": "lab-results.csv", "sample": False,
               "case_build": "abc1234", "case_note": "keep note"}
    report_before = client.post("/api/report", json=payload)
    file_before = client.post("/api/report-file", json=payload)
    assert report_before.status_code == 200 and file_before.status_code == 200
    report_html = report_before.text
    file_html = file_before.text

    # Turn both toggles on in the client module and prove the choice is stored.
    script = f"""
const m = await import({json.dumps(DISPLAY_JS.as_uri())});
const store = new Map();
const storage = {{ getItem: (k) => (store.has(k) ? store.get(k) : null), setItem: (k, v) => store.set(k, String(v)) }};
class El {{ constructor(id) {{ this.id = id; this.checked = false; this.classList = {{ toggle() {{}} }}; }} closest() {{ return null; }} }}
const els = {{ "#display-large-text": new El("display-large-text"), "#display-high-contrast": new El("display-high-contrast") }};
const listeners = {{}};
const root = {{ addEventListener(t, f) {{ (listeners[t] ||= []).push(f); }}, querySelector: (s) => els[s] || null }};
const doc = {{ documentElement: new El("html"), body: new El("body") }};
const lines = [];
const ctl = m.wireDisplayOptions({{ root, storage, document: doc, announce: (l) => lines.push(l) }});
els["#display-large-text"].checked = true; listeners.change[0]({{ target: els["#display-large-text"] }});
els["#display-high-contrast"].checked = true; listeners.change[0]({{ target: els["#display-high-contrast"] }});
if (!ctl.largeText() || !ctl.highContrast()) throw new Error("toggles did not turn on");
if (lines.length !== 2) throw new Error("announcements: " + JSON.stringify(lines));
console.log(JSON.stringify({{ stored: store.get("pm-display"), lines }}));
"""
    out = json.loads(_node(script))
    assert json.loads(out["stored"]) == {"largeText": True, "highContrast": True}
    assert out["lines"] == ["Larger text on.", "High contrast on."]

    # The report and saved report file are built from the same payload and do not change with the screen toggles.
    report_after = client.post("/api/report", json=payload)
    file_after = client.post("/api/report-file", json=payload)
    assert report_after.status_code == 200 and file_after.status_code == 200
    assert report_after.text == report_html
    assert file_after.text == file_html
    for page in (report_html, file_html):
        low = page.lower()
        for token in ("display-large-text", "display-high-contrast", "display-prefs", "larger text",
                      "high contrast", "reset display", "--display-text-scale", "display-options"):
            assert token not in low, token
        assert "text-scale" not in low
        assert "http://" not in low and "https://" not in low
    # The server builders take no display option and the client does not send one.
    import inspect
    from webapp import report as RPT
    for fn in (RPT.print_report_html, RPT.print_limits_html):
        sig = inspect.signature(fn)
        assert not any("display" in name.lower() or "contrast" in name.lower() for name in sig.parameters), fn
    assert "LARGER TEXT" not in report_html and "HIGH CONTRAST" not in report_html
