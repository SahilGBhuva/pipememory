"""Your first run: local self-ticking Field guide, separate hidden setting, 390 collapse."""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HTML = ROOT / "web" / "app.html"
CSS = ROOT / "web" / "css" / "app.css"
APP_JS = ROOT / "web" / "js" / "app.js"
FIRST_JS = ROOT / "web" / "js" / "first_run.js"
DISPLAY_JS = ROOT / "web" / "js" / "display_options.js"
CHANGELOG = ROOT / "CHANGELOG.md"


def _node(script: str) -> str:
    proc = subprocess.run(["node", "--input-type=module", "--eval", script], cwd=ROOT,
                          capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    return proc.stdout


def test_first_run_pure_steps_count_storage_and_wire():
    script = f"""
const m = await import({json.dumps(FIRST_JS.as_uri())});
const check = (ok, msg) => {{ if (!ok) throw new Error(msg); }};
const same = (a, b, msg) => check(a === b, msg + ": " + JSON.stringify(a));

const goodFile = {{ name: "lab.csv", check: {{ ok: true, rows_read: 6 }} }};
const goodObs = [
  {{ t_start: 0, tau: 1, value: 2, dl: 0.5, sampled: true }},
  {{ t_start: 4, tau: 1, value: null, dl: 0.5, sampled: true }},
];
const goodRes = {{ qoi: {{ t_start: 57 }} }};

// Step 1 ticks only when a file is loaded and rows are read.
for (const s of [
  {{ obs: goodObs }},
  {{ file: {{ name: "lab.csv", check: {{ ok: false, rows_read: 6 }} }}, obs: goodObs }},
  {{ file: {{ name: "lab.csv", check: {{ ok: true, rows_read: 0 }} }}, obs: goodObs }},
  {{ file: goodFile, obs: [] }},
  {{ file: {{ ...goodFile, error: "Field data file not loaded" }}, obs: goodObs }},
]) same(m.firstRunStepDone(s)[0], false, "step 1 must stay off");
check(m.firstRunStepDone({{ file: goodFile, obs: goodObs }})[0] === true, "step 1 real file");

// Step 2 ticks only when the data check passes.
same(m.firstRunStepDone({{ file: {{ check: {{ ok: false }} }} }})[1], false, "step 2 failed check");
same(m.firstRunStepDone({{ file: {{ check: {{ ok: true }} }} }})[1], true, "step 2 passing check");

// Step 3 ticks only when valid limits are in place on every row.
same(m.firstRunStepDone({{ obs: [] }})[2], false, "step 3 no rows");
for (const dl of [0, -1, NaN, Infinity, 2e6]) {{
  same(m.firstRunStepDone({{ obs: [{{ dl }}], dlRange: [1e-6, 1790000] }})[2], false, "bad dl " + dl);
}}
same(m.firstRunStepDone({{ obs: [{{ dl: 0.5 }}, {{ dl: 0.5 }}] }})[2], true, "valid dl");
same(m.firstRunStepDone({{ obs: [{{ dl: 0.05 }}], dlRange: [0.1, 10] }})[2], false, "below range");
same(m.firstRunStepDone({{ obs: [{{ dl: 0.5 }}], dlRange: [0.1, 10] }})[2], true, "inside range");

// Step 4 ticks only when a run finished for the current inputs.
same(m.firstRunStepDone({{ res: null, pending: false }})[3], false, "step 4 no run");
same(m.firstRunStepDone({{ res: goodRes, pending: true }})[3], false, "step 4 pending");
same(m.firstRunStepDone({{ res: goodRes, pending: false, runCurrent: false }})[3], false, "step 4 stale");
same(m.firstRunStepDone({{ res: goodRes, pending: false, runCurrent: true }})[3], true, "step 4 done");

// Real state drives the count line and all-done line.
const none = m.firstRunStepDone({{ obs: goodObs, file: goodFile, res: null }});
same(none.length, 4, "four steps");
same(m.firstRunCountLine(none), "3 of 4 done", "three done count before run");
same(m.firstRunCountLine([true, true, false, false]), "2 of 4 done", "two done count");
same(m.firstRunCountLine([true, true, true, false]), "3 of 4 done", "three done count");
same(m.firstRunCountLine([true, true, true, true]), "4 of 4 done", "four done count");
same(m.firstRunAllDone([true, true, true, false]), false, "not all done");
same(m.firstRunAllDone([true, true, true, true]), true, "all done");
same(m.firstRunCountLine(m.firstRunStepDone({{ file: goodFile, obs: goodObs, res: goodRes, pending: false, runCurrent: true }})), "4 of 4 done", "all real actions");

// Hidden setting is separate and starts hidden only for a user with saved cases.
class Storage {{
  constructor(init = {{}}) {{ this.map = new Map(Object.entries(init)); this.throwWrites = false; }}
  getItem(k) {{ return this.map.has(k) ? this.map.get(k) : null; }}
  setItem(k, v) {{ if (this.throwWrites) throw new Error("blocked"); this.map.set(k, String(v)); }}
}}
const empty = new Storage();
same(m.FIRST_RUN_KEY, "pm-first-run", "own storage key");
same(m.initialFirstRunHidden(empty, false), false, "new user sees guide");
same(m.initialFirstRunHidden(empty, true), true, "saved cases hide guide by default");
check(m.readFirstRunPrefs(empty) === null, "no stored pref by default");
const saved = new Storage({{ "pm-display": JSON.stringify({{ largeText: true, highContrast: false }}) }});
m.writeFirstRunPrefs(saved, {{ hidden: true }});
same(saved.getItem("pm-first-run"), JSON.stringify({{ hidden: true }}), "stored hidden");
same(saved.getItem("pm-display"), JSON.stringify({{ largeText: true, highContrast: false }}), "display untouched");
same(m.initialFirstRunHidden(saved, false), true, "hidden stays hidden on reload");
m.writeFirstRunPrefs(saved, {{ hidden: false }});
same(m.initialFirstRunHidden(saved, true), false, "shown preference beats saved-case default");
const damaged = new Storage({{ "pm-first-run": "not json" }});
check(m.readFirstRunPrefs(damaged) === null, "damaged pref ignored");
const blocked = new Storage(); blocked.throwWrites = true;
same(m.initialFirstRunHidden(blocked, true), true, "blocked storage keeps default");
same(m.writeFirstRunPrefs(blocked, {{ hidden: false }}), false, "blocked write is false");

// Minimal DOM harness for the panel wiring, keyboard actions and hide/show.
class ClassList {{
  constructor() {{ this.set = new Set(); }}
  toggle(name, force) {{ const on = force === undefined ? !this.set.has(name) : !!force; if (on) this.set.add(name); else this.set.delete(name); return on; }}
  contains(name) {{ return this.set.has(name); }}
}}
class El {{
  constructor(tag = "div", attrs = {{}}, className = "") {{
    this.tagName = tag; this.attrs = {{ ...attrs }}; this.hidden = false; this.textContent = "";
    this.listeners = {{}}; this.classList = new ClassList(); this.focused = false; this.scrolled = false;
    this.selected = false; this.className = className;
    for (const c of className.split(" ").filter(Boolean)) this.classList.set.add(c);
  }}
  setAttribute(k, v) {{ if (v === null || v === undefined) delete this.attrs[k]; else this.attrs[k] = String(v); }}
  getAttribute(k) {{ return Object.prototype.hasOwnProperty.call(this.attrs, k) ? this.attrs[k] : null; }}
  hasAttribute(k) {{ return Object.prototype.hasOwnProperty.call(this.attrs, k); }}
  removeAttribute(k) {{ delete this.attrs[k]; }}
  addEventListener(t, fn) {{ (this.listeners[t] ||= []).push(fn); }}
  async fire(t, ev = {{}}) {{ let out; for (const fn of (this.listeners[t] || [])) out = await fn({{ preventDefault() {{}}, ...ev }}); return out; }}
  focus() {{ this.focused = true; }}
  scrollIntoView() {{ this.scrolled = true; }}
  select() {{ this.selected = true; }}
  matches() {{ return false; }}
  contains() {{ return false; }}
  querySelector(sel) {{
    if (sel.startsWith("#")) return this.heading && this.heading.attrs.id === sel.slice(1) ? this.heading : null;
    if (sel === "[data-first-go]") return this.button || null;
    if (sel === ".first-run-tick") return this.tick || null;
    if (sel === ".first-run-state") return this.state || null;
    return null;
  }}
  querySelectorAll(sel) {{ return sel === "[data-first-step]" ? this.steps || [] : []; }}
}}
function makePanel() {{
  const section = new El("section", {{ id: "first-run" }}, "first-run");
  section.hidden = true;
  const heading = new El("h3", {{ id: "first-run-h", tabindex: "-1" }});
  section.heading = heading;
  section.steps = ["load", "check", "limit", "run"].map((id) => {{
    const step = new El("li", {{ "data-first-step": id }}, "first-run-step");
    step.tick = new El("span", {{}}, "first-run-tick");
    step.state = new El("span", {{}}, "sr-only first-run-state"); step.state.textContent = "Not done";
    step.button = new El("button", {{ "data-first-go": id, type: "button" }}, "btn first-run-go");
    return step;
  }});
  const countLine = new El("p", {{ id: "first-run-count" }}, "first-run-count"); countLine.textContent = "0 of 4 done";
  const doneLine = new El("p", {{ id: "first-run-done" }}, "first-run-done"); doneLine.hidden = true;
  const hideButton = new El("button", {{ id: "first-run-hide", type: "button" }}, "btn first-run-hide"); hideButton.hidden = true;
  const toggleButton = new El("button", {{ id: "first-run-toggle", type: "button" }}, "btn first-run-toggle"); toggleButton.textContent = "SHOW STEPS";
  const showLink = new El("a", {{ id: "first-run-show", href: "#first-run" }}, "btn");
  const dialog = new El("dialog", {{ id: "help-dlg" }}); dialog.open = true;
  return {{ section, heading, countLine, doneLine, hideButton, toggleButton, showLink, dialog }};
}}

const panel = makePanel();
const store = new Storage();
const state = {{ file: null, obs: [{{ dl: 0.5 }}], res: null, pending: false, runCurrent: false }};
const walked = [], hiddenCallbacks = [], announced = [], reveals = [], closed = [];
let mode = "field";
const ctl = m.wireFirstRun({{
  section: panel.section, countLine: panel.countLine, doneLine: panel.doneLine,
  hideButton: panel.hideButton, toggleButton: panel.toggleButton, showLink: panel.showLink,
  dialog: panel.dialog, storage: store, hasSavedCases: false,
  getState: () => state, getMode: () => mode,
  onGo: (id) => walked.push(id), onReveal: async () => reveals.push("reveal"),
  onHide: () => hiddenCallbacks.push("hide"), closeHelp: () => closed.push("close"),
  announce: (line) => announced.push(line),
}});

same(panel.section.hidden, false, "new Field user sees the panel");
same(panel.countLine.textContent, "1 of 4 done", "default valid limit shown honestly");
same(panel.hideButton.hidden, true, "HIDE THIS off before all done");
same(panel.doneLine.hidden, true, "all-done line hidden before done");
same(panel.toggleButton.textContent, "SHOW STEPS", "mobile toggle starts SHOW STEPS");
same(panel.toggleButton.getAttribute("aria-expanded"), "false", "toggle collapsed");
same(panel.section.steps[0].tick.textContent, "", "load tick empty");
same(panel.section.steps[0].state.textContent, "Not done", "load state Not done");

// Pressing a step button only moves the user; it does not tick or run anything.
for (const step of panel.section.steps) await step.button.fire("click");
check(JSON.stringify(walked) === JSON.stringify(["load", "check", "limit", "run"]), "step buttons call existing controls");
same(panel.countLine.textContent, "1 of 4 done", "buttons do not tick");
same(panel.section.steps[0].tick.textContent, "", "load still unticked after button");

// Real actions tick: valid file and passing data check.
state.file = goodFile; state.obs = goodObs; ctl.sync();
same(panel.countLine.textContent, "3 of 4 done", "file adds load and check ticks");
same(panel.section.steps[0].tick.textContent, "✓", "load tick");
same(panel.section.steps[1].tick.textContent, "✓", "check tick");
same(panel.section.steps[0].state.textContent, "Done", "load state Done");
same(panel.section.steps[3].tick.textContent, "", "run unticked before run");
same(panel.hideButton.hidden, true, "HIDE THIS still off");

// Real run finish ticks the last step and shows all-done line + HIDE THIS.
state.res = goodRes; state.runCurrent = true; state.pending = false; ctl.sync();
same(panel.countLine.textContent, "4 of 4 done", "all four count");
same(panel.section.steps[3].tick.textContent, "✓", "run tick");
same(panel.doneLine.hidden, false, "all-done line shown");
same(panel.hideButton.hidden, false, "HIDE THIS shown");
same(panel.section.steps.every((s) => s.classList.contains("is-done")), true, "all steps marked done");

// Hide keeps the panel away and stores the choice; Show in Help brings it back with focus.
await panel.hideButton.fire("click");
same(panel.section.hidden, true, "HIDE THIS hides panel");
same(store.getItem("pm-first-run"), JSON.stringify({{ hidden: true }}), "hide stored");
check(hiddenCallbacks.length === 1, "focus moved after hide");
same(panel.section.steps[0].focused || panel.heading.focused, false, "focus not left in hidden panel");
same(m.initialFirstRunHidden(store, true), true, "hidden survives reload with saved cases too");
ctl.sync();
same(panel.section.hidden, true, "sync keeps it hidden");

await panel.showLink.fire("click");
check(closed.length === 1 && reveals.length === 1, "Help link closes Help and reveals Field");
same(panel.section.hidden, false, "SHOW YOUR FIRST RUN brings panel back");
check(panel.heading.focused, "focus moves to panel heading");
same(store.getItem("pm-first-run"), JSON.stringify({{ hidden: false }}), "show stored");
same(panel.doneLine.hidden, false, "done state kept after show");

// Reload with a saved case hides by default until the Help link is pressed.
const defaultStore = new Storage();
const fresh = makePanel();
let freshReveal = 0;
const savedCtl = m.wireFirstRun({{
  section: fresh.section, countLine: fresh.countLine, doneLine: fresh.doneLine,
  hideButton: fresh.hideButton, toggleButton: fresh.toggleButton, showLink: fresh.showLink,
  dialog: fresh.dialog, storage: defaultStore, hasSavedCases: true,
  getState: () => ({{ file: null, obs: [], res: null, pending: false, runCurrent: false }}), getMode: () => "field",
  onReveal: async () => {{ freshReveal++; }}, closeHelp: () => {{}},
}});
same(fresh.section.hidden, true, "saved cases hide panel by default");
same(defaultStore.getItem("pm-first-run"), null, "saved-case default writes nothing");
await fresh.showLink.fire("click");
check(freshReveal === 1, "Help link reveals saved-case user panel");
same(fresh.section.hidden, false, "saved-case panel shown after link");
same(defaultStore.getItem("pm-first-run"), JSON.stringify({{ hidden: false }}), "saved-case show stored");

// 390 collapsed state: SHOW STEPS opens and closes the step list, aria-expanded follows.
same(fresh.toggleButton.getAttribute("aria-expanded"), "false", "collapsed initially");
await fresh.toggleButton.fire("click");
same(fresh.section.classList.contains("steps-open"), true, "SHOW STEPS expands");
same(fresh.toggleButton.getAttribute("aria-expanded"), "true", "expanded aria");
same(fresh.toggleButton.textContent, "HIDE STEPS", "toggle flips label");
await fresh.toggleButton.fire("click");
same(fresh.section.classList.contains("steps-open"), false, "HIDE STEPS collapses");
same(fresh.toggleButton.getAttribute("aria-expanded"), "false", "collapsed aria again");
same(fresh.toggleButton.textContent, "SHOW STEPS", "toggle back to SHOW STEPS");

// Panel leaves and returns with the Field mode; hidden preference stays in charge.
mode = "epa"; ctl.sync();
same(panel.section.hidden, true, "panel hidden outside Field mode");
mode = "field"; ctl.sync();
same(panel.section.hidden, false, "panel returns in Field mode when not hidden");

console.log(JSON.stringify({{ ok: true }}));
"""
    assert json.loads(_node(script))["ok"] is True


def test_first_run_markup_wiring_css_and_changelog_are_local_and_complete():
    html = HTML.read_text(encoding="utf-8")
    css = CSS.read_text(encoding="utf-8")
    js = APP_JS.read_text(encoding="utf-8")
    mod = FIRST_JS.read_text(encoding="utf-8")
    display = DISPLAY_JS.read_text(encoding="utf-8")

    # Panel sits above the Field body, with the four steps in order and exact app words.
    panel_start = html.index('<section class="first-run" id="first-run"')
    panel_end = html.index("</section>", panel_start) + len("</section>")
    panel = html[panel_start:panel_end]
    assert panel_start < html.index('<div id="ch2-body">') < html.index('<article class="chapter" id="ch-3"')
    assert '<h3 id="first-run-h" tabindex="-1">Your first run</h3>' in panel
    assert 'id="first-run-count">0 of 4 done</p>' in panel
    assert 'id="first-run-hide" type="button" hidden>HIDE THIS</button>' in panel
    assert 'id="first-run-toggle" type="button" aria-expanded="false" aria-controls="first-run-steps">SHOW STEPS</button>' in panel
    assert 'id="first-run-done" hidden>Your first run is done.</p>' in panel
    steps = re.findall(r'<li class="first-run-step" data-first-step="([^"]+)">(.*?)</li>', panel, re.S)
    assert [s[0] for s in steps] == ["load", "check", "limit", "run"]
    for (sid, body), label, button in zip(
        steps,
        ["Load a data file", "Check the data", "Set the detection limit", "Run the check"],
        ["LOAD A FILE", "CHECK THE DATA", "SET THE LIMIT", "RUN THE CHECK"],
    ):
        assert label in body, sid
        assert f'data-first-go="{sid}">{button}</button>' in body, sid
        assert 'class="first-run-tick"' in body and 'class="sr-only first-run-state"' in body
    assert "aria-live" not in panel, "panel is not a second live region"
    assert html.index('id="first-run-show"') > html.index('id="limits-link-help"')
    assert html.index('id="first-run-show"') < html.index('id="help-close"')
    help_html = re.search(r'<dialog[^>]*id="help-dlg".*?</dialog>', html, re.S).group(0)
    assert 'id="first-run-show" href="#first-run">SHOW YOUR FIRST RUN</a>' in help_html

    # Local module only: separate key, no dependency, no fetch, no outside URL.
    assert 'FIRST_RUN_KEY = "pm-first-run"' in mod
    assert 'DISPLAY_KEY = "pm-display"' in display and "FIRST_RUN_KEY" not in display
    assert not re.search(r"https?://", mod)
    assert not re.search(r"(?m)^\s*import\s", mod)
    for banned in ("fetch(", "XMLHttpRequest", "new Image", "WebSocket", "sendBeacon", "/api/"):
        assert banned not in mod, banned
    for label in ("LOAD A FILE", "CHECK THE DATA", "SET THE LIMIT", "RUN THE CHECK",
                  "HIDE THIS", "SHOW YOUR FIRST RUN", "SHOW STEPS", "Your first run is done."):
        assert label in mod, label
    assert "of 4 done" in mod and "Your first run" in mod
    assert 'id="first-run-count">0 of 4 done</p>' in html

    # App wiring: reads real state, moves focus only, never starts a run from the guide.
    assert 'import { wireFirstRun } from "./first_run.js"' in js
    assert "firstRun = wireFirstRun({" in js
    for needle in (
        'section: $("#first-run")', 'countLine: $("#first-run-count")', 'doneLine: $("#first-run-done")',
        'hideButton: $("#first-run-hide")', 'toggleButton: $("#first-run-toggle")', 'showLink: $("#first-run-show")',
        "storage: firstRunStorage()", "hasSavedCases: readSavedCases(firstRunStorage()).length > 0",
        "getState: firstRunFieldState", "getMode: () => S.mode", "onGo: goToFirstRunStep",
        'onReveal: async () => { if (S.mode !== "field") await setMode("field"); }',
    ):
        assert needle in js, needle
    go_start = js.index("function goToFirstRunStep(stepId)")
    go_block = js[go_start:js.index("function customSetupLimits()", go_start)]
    for needle in ('$("#field-file-load")', '$("#data-check")', '$("#field-file-host")',
                   """$("#obs-tbody input[data-k='dl']")""", '$("#field-dl-unit")', '$("#rerun")'):
        assert needle in go_block, needle
    assert "fetch(" not in go_block and "refresh(" not in go_block and "runCustom(" not in go_block
    assert "runCurrent: fieldRunMatchesCurrent()" in js
    assert "S.field.res = null;" in js and "S.field.dataChanged = true;" in js
    assert js.count("syncFirstRun();") >= 7
    assert js.count("firstRun") >= 8

    # CSS: normal flow above the table, scales, wraps, print off, 390 collapse without hiding the table.
    assert ".first-run {" in css and "overflow-wrap: anywhere" in css
    assert "var(--display-text-scale, 1)" in css[css.index(".first-run {"):]
    assert ".first-run[hidden], .first-run-done[hidden], .first-run-hide[hidden] { display: none !important; }" in css
    assert ".first-run .first-run-toggle { display: none; }" in css
    assert ".first-run:not(.steps-open) .first-run-steps { display: none; }" in css
    assert "@media (max-width: 760px)" in css[css.index("/* Your first run"):]
    first_run_css = css[css.index("/* Your first run"):]
    assert "#obs-table" not in first_run_css
    assert "position: fixed" not in first_run_css and "position: absolute" not in first_run_css
    print_css = css[css.index("@media print"):]
    assert "#first-run { display: none !important; }" in print_css
    assert "html.display-large-text .first-run" in css and ".display-large-text" in css

    # Changelog: newest text describes this work and keeps all older first-bullet words.
    first = next(line for line in CHANGELOG.read_text(encoding="utf-8").splitlines() if line.startswith("- ") and "sorting and filters" in line)
    for needle in ("Your first run", "LOAD A FILE", "CHECK THE DATA", "SET THE LIMIT", "RUN THE CHECK",
                   "3 of 4 done", "Your first run is done.", "HIDE THIS", "SHOW YOUR FIRST RUN",
                   "SHOW STEPS", "pm-first-run", "saved cases", "390 px", "no new dependency",
                   "no outside request", "All cases", "SAVE REPORT PACK", "PIPEMEMORY_DEBUG_TIMING"):
        assert needle in first, needle
    for forbidden in ("SAVE REPORT FILE", "LARGER TEXT", "HIGH CONTRAST"):
        assert forbidden not in first, forbidden
    assert "pipememory-report-" not in first.replace("pipememory-report-pack-<date>.html", "")
