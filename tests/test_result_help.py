"""Result help: a What does this mean? button on each result part, plain text, Escape, print exclusion."""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

from fastapi.testclient import TestClient

import app as A
from webapp import report as RPT
from webapp import service as S

ROOT = Path(__file__).resolve().parents[1]
HELP_JS = ROOT / "web" / "js" / "result_help.js"
APP_JS = ROOT / "web" / "js" / "app.js"
CSS = ROOT / "web" / "css" / "app.css"
client = TestClient(A.app)
HELP_KEYS = ("forecast", "plan", "wait", "wall", "fit")
OBS = [dict(t_start=0, tau=3, value=12.0, dl=0.5), dict(t_start=4, tau=1, value=None, dl=0.5),
       dict(t_start=7, tau=3, value=6.1, dl=0.5)]


def _node(script: str) -> str:
    proc = subprocess.run(["node", "--input-type=module", "--eval", script], cwd=ROOT, capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    return proc.stdout


def _between(text: str, start: str, end: str) -> str:
    i = text.index(start)
    return text[i:text.index(end, i)]


def test_result_help_is_wired_to_all_five_result_parts_and_how_to_read():
    mod = HELP_JS.read_text(encoding="utf-8")
    js = APP_JS.read_text(encoding="utf-8")
    assert not re.search(r"https?://", mod)
    assert not re.search(r"(?m)^\s*import\s", mod), "no dependency in result_help.js"
    assert 'from "./result_help.js"' in js
    assert "wireResultHelp(document)" in js
    for key in HELP_KEYS:
        assert f'resultHelp("{key}")' in js, key
    for call in ("howToRead()", "howToReadLine()", "wireResultHelp(doc"):
        assert call in mod, call

    # Custom result panel: How to read this first, then forecast and sample-wait help.
    status = _between(js, "function customStatusHtml()", "function customRangeWarnHtml()")
    assert status.index("howToReadLine()") < status.index("Analysed ${r.observations.length}")
    assert 'resultHelp("forecast")' in status and 'resultHelp("wait")' in status
    assert ("Day-${r.qoi.t_start} first-draw forecast · ${SAMPLE_WAIT_LABEL}: ${QHOURS()} hours: "
            "<b>${fmtR(q.q05, q.q95)} µg/L</b> (90% interval, simulated).") in status

    # Chapter 3: forecast help in What this answer rests on, fit quality, and the wall check line.
    rests = _between(js, "function restsOnHtml", "function visibleHistRows")
    assert 'resultHelp("forecast")' in rests
    hist = _between(js, "async function renderHistList", "// Filter existing rows in place")
    assert "howToReadLine()" in hist
    assert 'resultHelp("fit")' in hist and 'resultHelp("wall")' in hist
    assert 'class="cu-wall-check"' in hist

    # Chapter 4: plan count help beside the plan summary, forecast and wait help under the intro.
    ch4 = _between(js, "function renderCh4()", '$("#budget").oninput')
    assert ch4.count('resultHelp("plan")') == 1
    assert ch4.index('resultHelp("plan")') > ch4.index("plan-sum")
    assert 'resultHelp("forecast")' in ch4 and 'resultHelp("wait")' in ch4
    assert "insertAdjacentHTML(\"beforeend\", introHelp)" in ch4


def test_help_texts_are_plain_short_sentences_with_no_unexplained_statistics():
    data = json.loads(_node(
        f"const m = await import({json.dumps(HELP_JS.as_uri())});"
        "console.log(JSON.stringify({help: m.RESULT_HELP, button: m.HELP_BUTTON_TEXT, howto: m.HOW_TO_READ_TEXT}));"
    ))
    assert set(data["help"]) == set(HELP_KEYS)
    assert data["button"] == "What does this mean?"
    assert data["howto"] == "How to read this"
    for key, item in data["help"].items():
        text = item["text"]
        assert item["name"], key
        assert len(text) >= 100, key
        sentences = [s for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s]
        assert 2 <= len(sentences) <= 3, (key, len(sentences))
        low = text.lower()
        for word in ("posterior", "prior", "likelihood", "chi-square", "chi squared", "χ²", "bayesian",
                     "monte carlo", "quantile", "sigma", "p-value", "standard deviation", "http"):
            assert word not in low, (key, word)
    # The statistics that remain carry their plain meaning in the same sentence.
    assert "90% range" in data["help"]["forecast"]["text"] and "9 out of 10" in data["help"]["forecast"]["text"]
    assert "model mismatch" in data["help"]["fit"]["text"] and "do not rely" in data["help"]["fit"]["text"]
    assert "90% range" not in data["help"]["plan"]["text"] or "forecast range" in data["help"]["plan"]["text"]


def test_every_help_button_opens_its_text_and_escape_closes_to_the_button():
    script = f"""
const m = await import({json.dumps(HELP_JS.as_uri())});
const check = (ok, msg) => {{ if (!ok) throw new Error(msg); }};
const help = m.RESULT_HELP;
const keys = {json.dumps(list(HELP_KEYS))};
check(Object.keys(help).sort().join(",") === [...keys].sort().join(","), "help keys");
check(m.HELP_BUTTON_TEXT === "What does this mean?", "button text");
check(m.HOW_TO_READ_TEXT === "How to read this", "howto text");

class El {{
  constructor(tag, attrs = {{}}, doc = null) {{
    this.tag = tag.toLowerCase(); this.attrs = {{ ...attrs }}; this.ownerDocument = doc;
    this.hidden = "hidden" in attrs; this.listeners = {{}}; this.parent = null; this.children = [];
    this.isConnected = true; this.textContent = ""; this.innerHTML = "";
  }}
  get id() {{ return this.attrs.id || ""; }}
  getAttribute(n) {{ return Object.prototype.hasOwnProperty.call(this.attrs, n) ? String(this.attrs[n]) : null; }}
  setAttribute(n, v) {{ this.attrs[n] = String(v); if (n === "hidden") this.hidden = true; }}
  removeAttribute(n) {{ delete this.attrs[n]; if (n === "hidden") this.hidden = false; }}
  addEventListener(t, fn) {{ (this.listeners[t] ||= []).push(fn); }}
  focus() {{ if (this.ownerDocument) this.ownerDocument.activeElement = this; }}
  append(...kids) {{ for (const k of kids) {{ k.parent = this; this.children.push(k); }} return this; }}
  contains(node) {{ if (node === this) return true; return this.children.some((c) => c.contains(node)); }}
  classes() {{ return (this.attrs.class || "").split(/\\s+/).filter(Boolean); }}
  matches(sel) {{
    if (sel === ".help-q") return this.classes().includes("help-q");
    if (sel === ".help-text") return this.classes().includes("help-text");
    if (sel === ".help-wrap") return this.classes().includes("help-wrap");
    if (sel === ".cu-result") return this.classes().includes("cu-result");
    if (sel === "#ch3-diag") return this.attrs.id === "ch3-diag";
    if (sel === "[data-help-open]") return Object.prototype.hasOwnProperty.call(this.attrs, "data-help-open");
    if (sel === "dialog[open]") return this.tag === "dialog" && Object.prototype.hasOwnProperty.call(this.attrs, "open");
    const h = sel.match(/^\\.help-q\\[data-help="([^"]+)"\\]$/);
    if (h) return this.matches(".help-q") && this.attrs["data-help"] === h[1];
    return false;
  }}
  closest(sel) {{ let n = this; while (n) {{ if (n.matches(sel)) return n; n = n.parent; }} return null; }}
  querySelector(sel) {{
    for (const c of this.children) {{
      if (c.matches(sel)) return c;
      const hit = c.querySelector(sel);
      if (hit) return hit;
    }}
    return null;
  }}
}}
const attrs = (tag) => {{
  const out = {{}};
  for (const mm of tag.matchAll(/([\\w-]+)="([^"]*)"/g)) out[mm[1]] = mm[2];
  if (/(?:^|\\s)hidden(?:\\s|$)/.test(tag)) out.hidden = "";
  return out;
}};
const root = new El("main", {{}}, null);
const doc = {{
  activeElement: null, nodes: {{}}, listeners: {{}},
  addEventListener(t, fn) {{ (this.listeners[t] ||= []).push(fn); }},
  getElementById(id) {{ return this.nodes[id] || null; }},
  querySelector(sel) {{ return root.querySelector(sel); }},
  fire(type, event) {{ for (const fn of this.listeners[type] || []) fn(event); }},
}};
root.ownerDocument = doc;
const api = m.wireResultHelp(doc);
check(api, "wireResultHelp returns a controller");
const click = (el) => {{
  let prevented = false;
  doc.fire("click", {{ target: el, preventDefault() {{ prevented = true; }} }});
  return prevented;
}};
const keydown = (key, target) => {{
  let prevented = false;
  doc.fire("keydown", {{ key, target, preventDefault() {{ prevented = true; }} }});
  return prevented;
}};
function makeHelp(key, parent) {{
  const html = m.resultHelp(key);
  const bm = html.match(/^<span class="help-wrap"><button ([^>]*)>([\\s\\S]*?)<\\/button><span ([^>]*)>([\\s\\S]*?)<\\/span><\\/span>$/);
  check(bm, "markup shape for " + key);
  const btn = new El("button", attrs(bm[1]), doc);
  btn.innerHTML = bm[2];
  const panel = new El("span", attrs(bm[3]), doc);
  panel.textContent = bm[4];
  const wrap = new El("span", {{ class: "help-wrap" }}, doc);
  wrap.append(btn, panel);
  parent.append(wrap);
  doc.nodes[btn.id] = btn;
  doc.nodes[panel.id] = panel;
  return {{ html: html, btn: btn, panel: panel, wrap: wrap, label: bm[2] }};
}}
const holder = new El("div", {{ class: "cu-result" }}, doc);
holder.ownerDocument = doc;
root.append(holder);
const made = {{}};
for (const key of keys) made[key] = makeHelp(key, holder);
for (const key of keys) {{
  const {{ html, btn, panel, label }} = made[key];
  check(!html.includes("http"), key + " help markup is local");
  check(label.includes("sr-only") && label.includes(help[key].name), key + " button has a clear name");
  check(btn.getAttribute("aria-expanded") === "false", key + " starts closed");
  check(panel.hidden === true, key + " panel starts hidden");
  check(help[key].text.length > 60, key + " text is not empty");
  check(panel.textContent === help[key].text, key + " panel text matches");
  check(btn.getAttribute("aria-controls") === panel.id && panel.getAttribute("aria-labelledby") === btn.id, key + " ids");
  check(btn.getAttribute("data-help") === key, key + " data-help");
  check(panel.getAttribute("role") === "region" && panel.getAttribute("tabindex") === "-1", key + " panel semantics");
  check(click(btn) === true, key + " click is handled");
  check(btn.getAttribute("aria-expanded") === "true", key + " opens");
  check(panel.hidden === false, key + " panel is shown");
  check(doc.activeElement === panel, key + " moves focus to the panel");
  for (const other of keys) if (other !== key) check(made[other].panel.hidden === true, key + " opens alone");
  check(keydown("Escape", panel) === true, key + " Escape is handled");
  check(panel.hidden === true && btn.getAttribute("aria-expanded") === "false", key + " Escape closes");
  check(doc.activeElement === btn, key + " Escape returns focus to the button");
}}
// A second click closes the same panel and keeps focus on its button.
click(made.plan.btn);
click(made.plan.btn);
check(made.plan.panel.hidden === true && doc.activeElement === made.plan.btn, "second click closes");
// Opening another part closes the first one.
click(made.forecast.btn);
click(made.plan.btn);
check(made.forecast.panel.hidden === true && made.plan.panel.hidden === false, "one open at a time");
check(keydown("Escape", made.plan.panel) === true, "Escape closes the other part");
// Escape inside an open dialog belongs to the dialog, not the inline help.
click(made.fit.btn);
const dlg = new El("dialog", {{ open: "" }}, doc);
dlg.parent = holder;
check(keydown("Escape", dlg) === false && made.fit.panel.hidden === false, "dialog Escape leaves help open");
check(keydown("Escape", made.fit.panel) === true, "Escape closes help outside a dialog");
// How to read this opens the first forecast explanation in its result group.
const cu = new El("div", {{ class: "cu-result" }}, doc);
cu.ownerDocument = doc;
root.append(cu);
const howHtml = m.howToReadLine();
const hm = howHtml.match(/^<div class="result-howto"><button ([^>]*)>([^<]*)<\\/button><span class="help-note">([^<]*)<\\/span><\\/div>$/);
check(hm, "how-to-read markup shape");
check(hm[2] === "How to read this", "how-to-read label");
const howBtn = new El("button", attrs(hm[1]), doc);
howBtn.textContent = hm[2];
cu.append(howBtn);
const cuForecast = makeHelp("forecast", cu);
const cuPlan = makeHelp("plan", cu);
click(made.forecast.btn);
check(click(howBtn) === true, "how-to-read click is handled");
check(cuForecast.panel.hidden === false && cuForecast.btn.getAttribute("aria-expanded") === "true",
      "how-to-read opens the first forecast explanation");
check(made.forecast.panel.hidden === true, "how-to-read closes the previous open help");
check(doc.activeElement === cuForecast.panel, "how-to-read moves focus to the panel");
check(cuPlan.panel.hidden === true, "how-to-read opens only the first explanation");
check(keydown("Escape", cuForecast.panel) === true, "Escape closes the how-to-read panel");
check(doc.activeElement === cuForecast.btn, "Escape returns to the forecast button");
console.log("result help checks passed");
"""
    out = _node(script)
    assert "result help checks passed" in out


def test_print_page_and_print_css_have_no_help_buttons():
    css = CSS.read_text(encoding="utf-8")
    assert "@media print" in css
    print_css = css[css.index("@media print"):]
    for selector in (".result-howto", ".result-help-row", ".help-q", ".help-text", ".help-howto"):
        assert selector in print_css, selector
    assert "display: none !important" in print_css

    r = S.custom_analyze(OBS, inner_radius_cm=0.95, wall_cm=0.22, forecast_day=40,
                         flush_log_confirmed=True, budget=1)
    page = RPT.print_report_html(r, generated="2026-12-20", build="abc1234")
    assert "@media print" in page
    for needle in ("What does this mean?", "How to read this", "help-q", "help-text", "help-howto",
                   "help-wrap", "result-help", "data-help"):
        assert needle not in page, needle
    response = client.post("/api/report", json={"state": r})
    assert response.status_code == 200, response.text
    for needle in ("What does this mean?", "How to read this", "help-q", "help-text", "data-help"):
        assert needle not in response.text, needle
