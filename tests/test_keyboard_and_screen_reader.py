"""Keyboard and screen-reader checks: Tab order, connected labels, named groups, one result line."""
from __future__ import annotations

import json
import re
import subprocess
from html.parser import HTMLParser
from pathlib import Path

from fastapi.testclient import TestClient

import app as A

ROOT = Path(__file__).resolve().parents[1]
APP_JS = ROOT / "web" / "js" / "app.js"
A11Y_JS = ROOT / "web" / "js" / "a11y.js"
SAMPLE_JS = ROOT / "web" / "js" / "sample_case.js"
WHATS_NEW_JS = ROOT / "web" / "js" / "whats_new.js"
CHECK_COPY_JS = ROOT / "web" / "js" / "check_copy.js"
client = TestClient(A.app)

VOID_TAGS = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}


class Node:
    def __init__(self, tag, attrs, parent=None):
        self.tag = tag
        self.attrs = dict(attrs)
        self.parent = parent
        self.children = []
        self.text_parts = []

    @property
    def classes(self):
        return (self.attrs.get("class") or "").split()

    def text(self, skip_hidden=False):
        parts = []
        for child in self.children:
            if isinstance(child, str):
                parts.append(child)
            elif not (skip_hidden and child.attrs.get("aria-hidden") == "true"):
                parts.append(child.text(skip_hidden=skip_hidden))
        return " ".join(" ".join(parts).split())


class TreeParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Node("#document", {}, None)
        self.stack = [self.root]
        self.ids = {"#document": self.root}

    def handle_starttag(self, tag, attrs):
        node = Node(tag, attrs, self.stack[-1])
        self.stack[-1].children.append(node)
        if node.attrs.get("id"):
            self.ids[node.attrs["id"]] = node
        if tag not in VOID_TAGS:
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        node = Node(tag, attrs, self.stack[-1])
        self.stack[-1].children.append(node)
        if node.attrs.get("id"):
            self.ids[node.attrs["id"]] = node

    def handle_endtag(self, tag):
        for index in range(len(self.stack) - 1, 0, -1):
            if self.stack[index].tag == tag:
                del self.stack[index:]
                break

    def handle_data(self, data):
        if self.stack[-1].tag in ("script", "style"):
            return
        self.stack[-1].children.append(data)


def _is_hidden(node):
    current = node
    while current is not None and current.tag != "#document":
        if "hidden" in current.attrs:
            return True
        if current.tag == "dialog" and "open" not in current.attrs:
            return True
        if "tour" in current.classes and "on" not in current.classes:
            return True
        if current.tag in ("script", "style", "template"):
            return True
        current = current.parent
    return False


def _all_elements(node):
    for child in node.children:
        if isinstance(child, Node):
            yield child
            yield from _all_elements(child)


def _label_text(node):
    return node.text(skip_hidden=True)


def _accessible_name(node, ids):
    labelledby = node.attrs.get("aria-labelledby")
    if labelledby:
        parts = []
        for ref in labelledby.split():
            target = ids.get(ref)
            if target is not None:
                parts.append(target.text(skip_hidden=True))
        return " ".join(" ".join(parts).split())
    if node.attrs.get("aria-label"):
        return " ".join(node.attrs["aria-label"].split())
    if node.tag in ("input", "select", "textarea"):
        current = node.parent
        while current is not None and current.tag != "#document":
            if current.tag == "label":
                return _label_text(current)
            current = current.parent
        node_id = node.attrs.get("id")
        if node_id:
            for element in _all_elements(ids.get("#document", node)):
                if element.tag == "label" and element.attrs.get("for") == node_id:
                    return _label_text(element)
        if node.tag == "input" and node.attrs.get("type") in ("button", "submit", "reset"):
            return " ".join((node.attrs.get("value") or "").split())
        return ""
    if node.tag in ("button", "a", "summary") or "role" in node.attrs:
        return _label_text(node)
    return ""


def _is_disabled(node):
    current = node
    if "disabled" in node.attrs:
        return True
    return current.tag in ("button", "input", "select", "textarea") and "disabled" in node.attrs


def _focusable(node):
    if _is_hidden(node) or _is_disabled(node):
        return False
    tag = node.tag
    if tag == "a" and "href" in node.attrs:
        return True
    if tag in ("button", "select", "textarea"):
        return True
    if tag == "input":
        return node.attrs.get("type", "text").lower() != "hidden"
    if tag == "summary":
        return True
    if "tabindex" in node.attrs:
        try:
            return int(node.attrs["tabindex"]) >= 0
        except ValueError:
            return False
    return False


def _tab_stops(html):
    parser = TreeParser()
    parser.feed(html)
    parser.close()
    stops = []
    for node in _all_elements(parser.root):
        if _focusable(node):
            stops.append((node, _accessible_name(node, parser.ids)))
    return stops, parser


def _labels_for(parser, node_id):
    names = []
    target = parser.ids.get(node_id)
    if target is None:
        return names
    parent = target.parent
    while parent is not None and parent.tag != "#document":
        if parent.tag == "label":
            names.append(_label_text(parent))
            break
        parent = parent.parent
    for element in _all_elements(parser.root):
        if element.tag == "label" and element.attrs.get("for") == node_id:
            names.append(_label_text(element))
    return names


def test_start_page_tab_walk_in_order_with_a_visible_name_at_every_stop():
    html = client.get("/app").text
    assert html.count('id="live-status"') == 1
    stops, parser = _tab_stops(html)
    assert stops, "no focusable controls found"
    for node, name in stops:
        assert name, f"focus stop has no accessible name: <{node.tag} {node.attrs}>"
    assert not [node for node in _all_elements(parser.root)
                if node.attrs.get("tabindex", "").lstrip("+-").isdigit() and int(node.attrs["tabindex"]) > 0], \
        "no control may use a positive tabindex"

    # Skip link is the first Tab stop, visible on focus, and targets the main form chapter.
    first, first_name = stops[0]
    assert first.tag == "a" and "skip-link" in first.classes
    assert first.attrs.get("href") == "#ch-2" and first_name == "Skip to main form"
    main_form = parser.ids["ch-2"]
    assert main_form.tag == "article" and main_form.attrs.get("tabindex") == "-1"
    assert parser.ids["ch2-title"] in list(_all_elements(main_form))
    css = (ROOT / "web" / "css" / "app.css").read_text(encoding="utf-8")
    assert ".skip-link" in css and ".skip-link:focus" in css
    assert "transform: none" in css and "opacity: 1" in css
    for selector in ("button:focus-visible", "a:focus-visible", "input:focus-visible",
                     "select:focus-visible", "textarea:focus-visible", "summary:focus-visible",
                     "[tabindex]:focus-visible"):
        assert selector in css, selector

    # The served start page controls come in a sensible order: header, pipe controls, chapters, footer.
    order = []
    for node, _ in stops:
        if "skip-link" in node.classes:
            order.append("skip-link")
        elif "brand" in node.classes:
            order.append("brand")
        elif node.attrs.get("id"):
            order.append(node.attrs["id"])
    expected = ["skip-link", "brand", "mode-epa", "mode-field", "mode-custom", "btn-tour", "btn-selfcheck",
                "btn-help", "btn-save-case", "btn-compare", "btn-report", "btn-open-case", "btn-export-cases",
                "btn-import-cases", "btn-run-all-cases", "btn-export", "details-btn", "play", "track", "hist-search", "hist-clear", "budget",
                "btn-export-2", "btn-export-json", "slow-path"]
    positions = [order.index(key) for key in expected]
    assert positions == sorted(positions), f"Tab order: {order}"
    assert order[-1] == "slow-path"
    names_by_key = {}
    for node, name in stops:
        key = "skip-link" if "skip-link" in node.classes else "brand" if "brand" in node.classes else node.attrs.get("id")
        if key:
            names_by_key[key] = name
    assert names_by_key["btn-help"] == "Help"
    assert names_by_key["btn-import-cases"] == "Import cases"
    assert names_by_key["btn-run-all-cases"] == "Run all saved cases"
    assert names_by_key["track"] == "Time in the simulated history"
    assert names_by_key["play"] == "Play or pause the simulated history"
    assert names_by_key["budget"] == "Lab budget"
    assert "slow path" in names_by_key["slow-path"]

    # Every visible static field has a real label connected to it.
    for field_id in ("budget", "hist-search", "slow-path"):
        assert _labels_for(parser, field_id), f"field {field_id} has no label"
    assert _labels_for(parser, "budget") == ["Lab budget"]
    assert _labels_for(parser, "hist-search") == ["Find a history by name or value"]
    # The watched result summary is not a second live region; only #live-status announces the result.
    assert "aria-live" not in parser.ids["glance"].attrs
    skip_script = APP_JS.read_text(encoding="utf-8")
    assert 'document.querySelector(".skip-link")?.addEventListener("click"' in skip_script
    assert 'target.focus({ preventScroll: true });' in skip_script


def test_connected_labels_for_every_dynamic_field_and_named_result_groups():
    js = APP_JS.read_text(encoding="utf-8")
    sample_mod = SAMPLE_JS.read_text(encoding="utf-8")
    html = (ROOT / "web" / "app.html").read_text(encoding="utf-8")
    css = (ROOT / "web" / "css" / "app.css").read_text(encoding="utf-8")

    # Custom fields: <label for> or a wrapping <label>.
    for field_id in ("cu-mat", "cu-preset", "cu-ra", "cu-wall", "cu-wait", "cu-day", "cu-budget", "cu-obj", "cu-thr"):
        assert f'<label for="{field_id}">' in js, field_id
    assert '<label class="cu-units" for="cu-units">' in js
    for field_id in ("cu-wallunc", "cu-sigmaest", "cu-largeens", "cu-flushlog"):
        assert f'<label class="confirm cu-confirm"><input type="checkbox" id="{field_id}"' in js, field_id
    for field_id in ("cu-flowunc", "cu-flowramp"):
        assert re.search(rf'<label class="confirm cu-confirm[^>]*><input type="checkbox" id="{field_id}"', js), field_id
    # Field and EPA fields.
    for field_id in ("sheet", "geom", "objective", "thr", "field-wait"):
        assert f'<label for="{field_id}">' in js, field_id
    assert '<label class="note"><input type="checkbox" id="show-hold"' in js
    assert '<label class="confirm"><input type="checkbox" id="flushlog"' in js

    # Table fields have no floating aria-label: they point at column headers and a row label.
    for header_id in ("cu-h-start", "cu-h-hours", "cu-h-sampled", "cu-h-result", "cu-h-dl"):
        assert f'id="{header_id}"' in js, header_id
    for column in ("start", "hours", "sampled", "result", "dl"):
        assert f'aria-labelledby="cu-row-${{i + 1}} cu-h-{column}"' in js, column
    assert '<span id="cu-row-${i + 1}"><span class="sr-only">Row </span>${i + 1}</span>' in js
    for header_id in ("fi-h-start", "fi-h-tau", "fi-h-sampled", "fi-h-value", "fi-h-dl"):
        assert f'id="{header_id}"' in js, header_id
    for column in ("start", "tau", "sampled", "value", "dl"):
        assert f'aria-labelledby="fi-row-${{i + 1}} fi-h-{column}"' in js, column
    assert '<span class="sr-only" id="fi-row-${i + 1}">Row ${i + 1}</span>' in js
    assert 'id="epa-h-use"' in js and 'id="epa-day-${p.day}"' in js
    assert 'aria-labelledby="epa-h-use epa-day-${p.day}"' in js
    assert 'aria-label="row ' not in js and 'aria-label="use day ' not in js
    assert js.count('aria-label="remove row ${i + 1}"') >= 2

    # Clear names for icon/button controls and hidden file pickers.
    assert 'id="play" aria-label="Play or pause the simulated history"' in html
    assert 'id="case-file" accept=".json,.txt,application/json,text/plain" hidden aria-label="Open a saved case file"' in html
    assert 'id="cases-files" accept=".json,.txt,application/json,text/plain" multiple hidden aria-label="Choose saved case files to export"' in html
    assert 'id="cases-import-file" accept=".csv,text/csv" hidden aria-label="Choose a case CSV file to import"' in html
    assert 'id="cases-run-files" accept=".json,.txt,application/json,text/plain" multiple hidden aria-label="Choose saved case files to run"' in html
    assert 'id="cu-file" accept=".csv,text/csv" hidden aria-label="Import CSV file"' in js

    # Result panel is a named region with a heading; the sample note is a named region with a heading.
    for text in (
        '<section class="cu-result-panel" id="cu-result-panel" role="region" aria-labelledby="cu-result-h">',
        '<h3 class="sr-only" id="cu-result-h">Analysis result</h3>',
        '<div id="cu-status"></div>',
    ):
        assert text in js, text
    assert js.index('${C.sample ? sampleNoteHtml(esc) : ""}') < js.index('id="cu-result-panel"') < js.index('<div id="cu-status"></div>')
    assert 'export const SAMPLE_NOTE_HEADING_ID = "cu-sample-heading";' in sample_mod
    assert 'role="region" aria-labelledby="${SAMPLE_NOTE_HEADING_ID}"' in sample_mod
    assert '<h3 class="cu-sample-tag" id="${SAMPLE_NOTE_HEADING_ID}">${SAMPLE_TAG}</h3>' in sample_mod
    assert "role=\"note\"" not in sample_mod
    assert ".cu-sample-tag" in css and "margin: 0" in css


def _node(script):
    proc = subprocess.run(["node", "--input-type=module", "--eval", script], cwd=ROOT, capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    return proc.stdout


def test_live_region_gets_one_result_line_with_day_forecast_and_plan_count():
    js = APP_JS.read_text(encoding="utf-8")
    assert 'from "./a11y.js"' in js
    assert js.count("announce(runFinishedLine(") == 2
    assert "announce(runFinishedLine(res, m, fmtR))" in js
    assert "announce(runFinishedLine(R(), m, fmtR))" in js
    # Screen updates and input edits do not call announce directly; only run start/finish and events do.
    for start, end in (
        ("function updateRunState()", "function submitCustomFromKeyboard()"),
        ("function renderCustomCh2(body)", '$("#ch2-body")?.addEventListener("change"'),
        ("function renderGlance()", "function renderCh4()"),
        ("function renderCh4()", '$("#budget").oninput'),
    ):
        body = js[js.index(start):js.index(end)]
        assert "announce(" not in body, start
    assert "announce(runFinishedLine(" not in js[js.index("function updateRunState()"):js.index("function renderCustomCh2(body)")]

    fields = json.loads(_node(
        f"const m = await import({json.dumps(SAMPLE_JS.as_uri())}); console.log(JSON.stringify(m.sampleFields()));"
    ))
    observations = []
    for row in fields["obs"]:
        if row["sampled"] is False:
            observations.append({"t_start": float(row["t_start"]), "tau": float(row["hours"]) / 24.0,
                                 "value": None, "dl": None, "sampled": False, "source": "user"})
        else:
            observations.append({"t_start": float(row["t_start"]), "tau": float(row["hours"]) / 24.0,
                                 "value": float(row["result"]), "dl": float(row["dl"]), "sampled": True, "source": "user"})
    request = dict(
        observations=observations, budget=int(fields["budget"]), objective=fields["objective"],
        threshold=float(fields["threshold"]), units=fields["units"], material=fields["material"],
        inner_radius_cm=float(fields["ra"]), wall_cm=float(fields["wall"]),
        forecast_day=float(fields["forecastDay"]), forecast_stagnation_hours=int(fields["waitHours"]),
        flush_log_confirmed=True, wall_uncertain=False, adaptive_sigma=False,
        large_ensemble=False, flow_uncertain=False, flow_ramp=False,
        defer_wall_check=True, defer_sensitivity=True, slow_path=False,
    )
    response = client.post("/api/custom/analyze", json=request)
    assert response.status_code == 200, response.text
    result = response.json()
    assert len(result["plan"]) == 3

    script = f"""
const m = await import({json.dumps(A11Y_JS.as_uri())});
const check = (ok, msg) => {{ if (!ok) throw new Error(msg); }};
const result = {json.dumps(result)};
const fmtR = (a, b) => {{
  const d = Math.max(0, 2 - Math.floor(Math.log10(Math.max(Math.abs(a), 1e-9))));
  const k = Math.min(3, d);
  return `${{a.toFixed(k)}}–${{b.toFixed(k)}}`;
}};
// Same text/dedupe rule as the page's announce() writes into #live-status.
const live = {{ textContent: "" }};
const announce = (text) => {{
  const line = m.nextLiveLine(live.textContent, text);
  if (line) live.textContent = line;
}};
announce(m.runFinishedLine(result, "custom", fmtR));
const expected = "Run finished. Day-57 forecast 3.16–5.50 µg/L. 3 tests in the plan.";
check(live.textContent === expected, "live region after the run: " + JSON.stringify(live.textContent));
check(live.textContent.includes("Day-57 forecast"), "day forecast in the live region");
check(live.textContent.includes("3 tests in the plan"), "plan count in the live region");
// A repeated render with the same result must not change or re-announce the line.
announce(m.runFinishedLine(result, "custom", fmtR));
check(live.textContent === expected, "repeat update must not change the live region");
check(m.nextLiveLine("same", "same") === null && m.nextLiveLine("", "  ") === null, "empty or duplicate text is ignored");
// Plan count wording, mismatch suffix and EPA day/unit.
const one = {{ ...result, plan: [result.plan[0]] }};
check(m.runFinishedLine(one, "custom", fmtR) === "Run finished. Day-57 forecast 3.16–5.50 µg/L. 1 test in the plan.", "one test");
const none = {{ ...result, plan: [] }};
check(m.runFinishedLine(none, "custom", fmtR) === "Run finished. Day-57 forecast 3.16–5.50 µg/L. 0 tests in the plan.", "no tests");
const mismatch = {{ ...result, diagnostics: {{ ...result.diagnostics, mismatch: true, warnings: ["Model mismatch: the measurement on day 4 is further from every modelled history than the model allows. Predictions are not reliable."] }} }};
check(m.runFinishedLine(mismatch, "custom", fmtR) === expected + " Model mismatch: the measurement on day 4 is further from every modelled history than the model allows, so do not rely on the forecast.", "mismatch suffix");
const epa = {{ qoi: {{ t_start: 27, quantiles: {{ q05: 2.3, q95: 2.5 }} }}, plan: [{{}}, {{}}, {{}}], diagnostics: {{ mismatch: false }} }};
check(m.runFinishedLine(epa, "epa", fmtR) === "Run finished. Day-27 forecast 2.30–2.50 mg/L. 3 tests in the plan.", "EPA line");
console.log("a11y live checks passed");
"""
    out = _node(script)
    assert "a11y live checks passed" in out


def test_enter_submits_the_form_and_escape_closes_all_three_panels_to_their_openers():
    js = APP_JS.read_text(encoding="utf-8")
    whats_new = WHATS_NEW_JS.read_text(encoding="utf-8")
    check_copy = CHECK_COPY_JS.read_text(encoding="utf-8")
    # Enter in any Custom field (number, text, select, checkbox) runs the normal form path or shows the reason.
    assert 'if (!t.matches("input:not([type=file]):not([type=hidden]), select, textarea")) return;' in js
    assert "submitCustomFromKeyboard();" in js
    submit_start = js.index("function submitCustomFromKeyboard()")
    submit_body = js[submit_start:js.index("function markStale(", submit_start)]
    assert 'if (btn && !btn.disabled) { btn.click(); return; }' in submit_body
    assert "announce(line)" in submit_body and "toast(line, true)" in submit_body
    assert "body.onkeydown" in js and 'if (e.key !== "Enter"' in js
    # Help, What is new and Check this copy all close on Escape and put focus back on the opener.
    assert "function closeHelp()" in js
    assert '$("#help-dlg").addEventListener("keydown", (e) => { if (e.key === "Escape") { e.preventDefault(); closeHelp(); } });' in js
    assert '$("#help-dlg").addEventListener("cancel", (e) => { e.preventDefault(); closeHelp(); });' in js
    help_focus = js[js.index("function helpReturnFocus()"):js.index("function openHelp(")]
    assert "const target = helpOpener;" in help_focus and "target.focus()" in help_focus
    assert '$("#btn-help")?.focus();' in help_focus
    assert '$("#help-dlg").addEventListener("close", helpReturnFocus);' in js
    assert 'e.key === "Escape"' in whats_new and "returnFocus" in whats_new
    assert 'e.key === "Escape"' in check_copy and "returnFocus" in check_copy
    for module in (whats_new, check_copy):
        assert 'dialog.addEventListener("cancel"' in module and 'dialog.addEventListener("keydown"' in module
