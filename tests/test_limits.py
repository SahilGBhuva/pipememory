"""Limits panel: fixed plain text, local links, copy, print, keyboard and screen reader."""
from __future__ import annotations

import html
import json
import re
import subprocess
from pathlib import Path

from fastapi.testclient import TestClient

import app as A
from webapp import report as RPT
from webapp import service as S

ROOT = Path(__file__).resolve().parents[1]
LIMITS_JS = ROOT / "web" / "js" / "limits.js"
APP_JS = ROOT / "web" / "js" / "app.js"
HTML = ROOT / "web" / "app.html"
CSS = ROOT / "web" / "css" / "app.css"
CHANGELOG = ROOT / "CHANGELOG.md"
client = TestClient(A.app)

HEADINGS = ("What the tool does", "What it assumes", "What it cannot tell you", "When to look again")
PHRASES = (
    "It reads the Field rows and shows the day forecast range in µg/L for the chosen forecast day and sample wait. It also ranks the next test to run and explains why.",
    "The rows are from the same water and use the same lab method.",
    "Flow and mixing do not change in a way the Field rows do not show.",
    "The detection limit on each row is correct. A result below the detection limit is a non-detect, not zero.",
    "The Field table is complete and the flush log is confirmed when you tick the flush log box.",
    "It cannot tell you about a sample from another place or another lab method.",
    "It cannot tell you anything when there are fewer than 6 points.",
    "It cannot tell you the cause of a change in the day forecast range.",
    "It cannot tell you the true benzene level outside the day forecast range in µg/L.",
    "A day forecast range, a sample wait or a value near the detection limit needs more samples before a decision. The Data warnings under the Field table say when the data is thin.",
)


def _node(script: str) -> str:
    proc = subprocess.run(["node", "--input-type=module", "--eval", script], cwd=ROOT,
                          capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    return proc.stdout


def _visible_text(fragment: str) -> str:
    text = re.sub(r"<(script|style).*?</\1>", " ", fragment, flags=re.S)
    text = re.sub(r"<[^>]+>", " ", text)
    return " ".join(html.unescape(text).split())


def test_limits_links_panel_fixed_text_copy_print_and_no_case_number():
    html_page = client.get("/app").text
    assert html_page.count('id="live-status"') == 1

    footer = re.search(r'<div class="footer">.*?</div>', html_page, re.S)
    assert footer, "footer is missing"
    footer_html = footer.group(0)
    assert 'id="limits-link-footer" href="#limits-dlg"' in footer_html
    assert 'aria-haspopup="dialog" aria-controls="limits-dlg">Limits</a>' in footer_html

    help_match = re.search(r'<dialog[^>]*id="help-dlg".*?</dialog>', html_page, re.S)
    assert help_match, "Help panel is missing"
    help_html = help_match.group(0)
    assert 'id="limits-link-help" href="#limits-dlg"' in help_html
    assert 'aria-haspopup="dialog" aria-controls="limits-dlg">Limits</a>' in help_html
    assert html_page.index('id="btn-whats-new"') < html_page.index('id="limits-link-help"') < html_page.index('id="help-close"')

    dlg = re.search(r'<dialog[^>]*id="limits-dlg".*?</dialog>', html_page, re.S)
    assert dlg, "Limits panel is missing"
    panel = dlg.group(0)
    assert 'class="help-dlg limits-dlg"' in panel
    assert 'aria-labelledby="limits-h"' in panel
    assert 'tabindex="-1"' in panel
    assert 'id="limits-h">Limits<' in panel
    assert 'id="limits-close"' in panel and ">CLOSE</button>" in panel
    assert 'id="limits-print"' in panel and ">PRINT LIMITS</button>" in panel
    assert 'id="limits-copy"' in panel and ">COPY LIMITS</button>" in panel
    assert 'id="limits-fallback" hidden' in panel
    assert 'for="limits-copy-box">Limits text</label>' in panel
    assert 'id="limits-copy-box" readonly' in panel
    assert "live-status" not in panel and "aria-live" not in panel
    assert not re.search(r"https?://|(?:href|src)\s*=\s*[\"']//", panel)

    for heading in HEADINGS:
        assert f">{heading}</h3>" in panel, heading
    panel_text = _visible_text(panel)
    for phrase in PHRASES:
        assert phrase in panel_text, phrase
    # Fixed words only: the only digit in the panel is the required "6 points".
    assert set(re.findall(r"\d+(?:\.\d+)?", panel_text)) == {"6"}
    low = panel_text.lower()
    for claim in ("safe", "safety", "health", "drinking", "advisory"):
        assert claim not in low, claim
    assert low.count("water") == 1 and "same water" in low

    # A finished case's numbers never appear in the fixed panel text.
    case = S.epa_analyze("Fig2b", budget=0)
    q = case["qoi"]["quantiles"]
    case_tokens = [str(case["qoi"].get("t_start", "")), str(case["qoi"].get("threshold", "")),
                   str(case.get("forecast_day", ""))]
    case_tokens += [RPT._report_num(q[key]) for key in ("q05", "q25", "q50", "q75", "q95")]
    case_tokens += [RPT._report_prob(case["qoi"].get("p_exceed"))]
    for token in case_tokens:
        if token and re.fullmatch(r"\d+(?:\.\d+)?", token) and token != "6":
            assert token not in panel_text, token

    mod = LIMITS_JS.read_text(encoding="utf-8")
    js = APP_JS.read_text(encoding="utf-8")
    css = CSS.read_text(encoding="utf-8")
    assert 'from "./limits.js"' in js and "wireLimits({" in js
    assert 'LIMITS_PRINT_URL = "/api/limits/print"' in mod
    assert 'LIMITS_OPENED = "Limits panel opened."' in mod
    assert 'LIMITS_CLOSED = "Limits panel closed."' in mod
    assert 'LIMITS_COPY_TEXT = "COPY LIMITS"' in mod and 'LIMITS_COPIED_TEXT = "COPIED"' in mod
    assert 'LIMITS_COPY_FALLBACK_LABEL = "Limits text"' in mod
    assert 'LIMITS_COPIED_MS = 1600' in mod
    assert "fetch(" not in mod and "import " not in mod
    assert "http://" not in mod and "https://" not in mod
    assert "S." not in mod and "R(" not in mod and "state" not in mod
    assert 'openers: [$("#limits-link-footer"), $("#limits-link-help")]' in js
    assert 'copyText: copyPlainText' in js and 'printPage: printLimits' in js
    assert "navigator.clipboard.writeText(text)" in js

    # Print path matches the report path in the page and reads no case.
    start = js.index("async function printLimits()")
    end = js.index('$("#btn-report").onclick = printReport;', start)
    print_fn = js[start:end]
    assert 'window.open("", "_blank")' in print_fn
    assert "fetch(LIMITS_PRINT_URL" in print_fn
    assert "w.document.open(); w.document.write(html); w.document.close(); w.focus();" in print_fn
    assert "R()" not in print_fn and "S." not in print_fn and "state" not in print_fn

    assert "dialog.limits-dlg" in css and ".limits-section" in css and ".limits-copy-box" in css
    print_css = css[css.index("@media print"):]
    assert "#limits-dlg { display: none !important; }" in print_css

    first_bullet = next(line for line in CHANGELOG.read_text(encoding="utf-8").splitlines()
                        if line.startswith("- ") and "sorting and filters" in line)
    for needle in ("Limits", "What is new", "Result chart", "no outside request", "unchanged"):
        assert needle in first_bullet, needle


def test_limits_plain_text_falls_back_when_dialog_is_missing_or_broken():
    script = f"""
const m = await import({json.dumps(LIMITS_JS.as_uri())});
const check = (ok, msg) => {{ if (!ok) throw new Error(msg); }};
check(m.limitsPlainText(null) === m.LIMITS_PLAIN_TEXT, "null dialog fallback");
check(m.limitsPlainText({{ querySelector() {{ throw new Error("broken"); }} }}) === m.LIMITS_PLAIN_TEXT, "broken dialog fallback");
console.log("limits fallback checks passed");
"""
    proc = subprocess.run(["node", "--input-type=module", "--eval", script], cwd=ROOT,
                          capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    assert "limits fallback checks passed" in proc.stdout


def test_limits_print_page_and_copy_text_are_the_same_fixed_words_only():
    expected = RPT.limits_plain_text()
    for heading in HEADINGS:
        assert heading in expected
    for phrase in PHRASES:
        assert phrase in expected
    assert expected.startswith("Limits\n\nWhat the tool does\n")

    # The JavaScript fixed copy text and the Python print text are identical.
    out = _node(
        "const m = await import(" + json.dumps(LIMITS_JS.as_uri()) + ");\n"
        "console.log(JSON.stringify(m.LIMITS_PLAIN_TEXT));\n"
    )
    js_text = json.loads(out)
    assert js_text == expected
    # Every fixed line is also present in the page panel markup.
    panel = re.search(r'<dialog[^>]*id="limits-dlg".*?</dialog>', client.get("/app").text, re.S).group(0)
    panel_text = _visible_text(panel)
    for line in expected.splitlines():
        if line.strip() and line != "Limits":
            assert line.lstrip("- ") in panel_text, line

    resp = client.get("/api/limits/print")
    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("text/html")
    page = resp.text
    for heading in HEADINGS:
        assert heading in page
    for phrase in PHRASES:
        assert html.escape(phrase) in page
    assert "window.print()" in page and "@page" in page and "@media print" in page
    assert "http://" not in page and "https://" not in page
    for report_only in ("What was entered", "The answer", "Recommended sample plan", "Full warning list",
                        "Methods note", "Made with build", "PIPEMEMORY version"):
        assert report_only not in page, report_only
    body = page.split("<body>", 1)[1].split("</body>", 1)[0]
    body_text = _visible_text(body)
    assert body_text == " ".join(expected.replace("- ", " ").split())
    assert set(re.findall(r"\d+(?:\.\d+)?", body_text)) == {"6"}

    # The existing report endpoint and its output stay separate.
    report = client.post("/api/report", json={"state": S.epa_analyze("Fig2b", budget=0)})
    assert report.status_code == 200
    assert "What the tool does" not in report.text and "fewer than 6 points" not in report.text


def test_limits_panel_esc_button_focus_return_trap_copy_and_no_outside_request():
    script = f"""
const m = await import({json.dumps(LIMITS_JS.as_uri())});
const check = (ok, msg) => {{ if (!ok) throw new Error(msg); }};
const tick = () => new Promise((r) => setTimeout(r, 0));
const doc = {{ activeElement: null }};
class El {{
  constructor(tag) {{
    this.tag = tag.toUpperCase(); this.ownerDocument = doc; this.children = [];
    this.listeners = {{}}; this.attrs = {{}}; this.hidden = false; this.disabled = false;
    this.textContent = ""; this.value = ""; this.focused = false; this.selected = false;
    this.selection = null; this.open = false; this.parentElement = null; this.parentNode = null;
  }}
  appendChild(child) {{ child.parentElement = this; child.parentNode = this; this.children.push(child); return child; }}
  setAttribute(name, value) {{ this.attrs[name] = String(value); if (name === "hidden") this.hidden = true; if (name === "open") this.open = true; }}
  removeAttribute(name) {{ delete this.attrs[name]; if (name === "hidden") this.hidden = false; if (name === "open") this.open = false; }}
  getAttribute(name) {{ return name in this.attrs ? this.attrs[name] : null; }}
  addEventListener(type, fn) {{ (this.listeners[type] ||= []).push(fn); }}
  fire(type, event = {{}}) {{ for (const fn of this.listeners[type] || []) fn(event); }}
  focus() {{ this.focused = true; doc.activeElement = this; }}
  select() {{ this.selected = true; }}
  setSelectionRange(a, b) {{ this.selection = [a, b]; }}
  showModal() {{ this.open = true; }}
  close() {{ if (!this.open) return; this.open = false; this.fire("close"); }}
}}
const dialog = new El("dialog");
dialog.open = false;
const closeButton = new El("button");
const printButton = new El("button");
const copyButton = new El("button");
const footerLink = new El("a");
const helpLink = new El("a");
const fallback = new El("div");
fallback.hidden = true;
fallback.setAttribute("hidden", "");
const box = new El("textarea");
fallback.appendChild(box);
dialog.querySelectorAll = () => [closeButton, printButton, copyButton, box];
dialog.querySelector = () => null;  // copy uses the fixed plain-text constant

const lines = [], notified = [], copied = [], printed = [], timers = [];
let failCopy = false;
const panel = m.wireLimits({{
  dialog, openers: [footerLink, helpLink], closeButton, copyButton, printButton, fallback, box,
  announce: (text) => lines.push(text),
  notify: (line, isError) => notified.push([line, isError]),
  copyText: async (text) => {{ if (failCopy) throw new Error("not allowed"); copied.push(text); }},
  printPage: () => printed.push(1),
  setTimeoutFn: (fn) => {{ timers.push(fn); return timers.length; }},
  clearTimeoutFn: () => {{}},
}});
check(panel, "panel wiring");
check(m.LIMITS_PRINT_URL === "/api/limits/print" && !/^https?:/.test(m.LIMITS_PRINT_URL), "local print URL");
check(m.LIMITS_COPY_TEXT === "COPY LIMITS" && m.LIMITS_COPIED_TEXT === "COPIED", "copy labels");
check(m.LIMITS_OPENED === "Limits panel opened." && m.LIMITS_CLOSED === "Limits panel closed.", "announce lines");
check(!dialog.open, "closed at start");

// Footer link opens the panel: focus on dialog, title via aria-labelledby, one open line.
let prevented = false;
footerLink.fire("click", {{ preventDefault() {{ prevented = true; }} }});
check(prevented && dialog.open, "footer link opens panel without navigation");
check(doc.activeElement === dialog, "focus moves to dialog on open");
check(lines.length === 1 && lines[0] === "Limits panel opened.", "one open announcement: " + JSON.stringify(lines));

// Tab stays inside while open: dialog/back wrap forward, last wraps backward.
let tabPrevented = false;
dialog.fire("keydown", {{ key: "Tab", preventDefault() {{ tabPrevented = true; }} }});
check(tabPrevented && doc.activeElement === closeButton, "Tab from dialog moves to first control");
doc.activeElement = copyButton;
dialog.fire("keydown", {{ key: "Tab", preventDefault() {{ tabPrevented = true; }} }});
check(doc.activeElement === closeButton, "Tab from last control wraps to first");
doc.activeElement = closeButton;
dialog.fire("keydown", {{ key: "Tab", shiftKey: true, preventDefault() {{ tabPrevented = true; }} }});
check(doc.activeElement === copyButton, "Shift+Tab from first wraps to last");

// Escape closes and returns focus to the footer link; one close announcement.
dialog.fire("keydown", {{ key: "Escape", preventDefault() {{ prevented = true; }} }});
check(!dialog.open, "Escape closes panel");
check(doc.activeElement === footerLink, "Escape returns focus to footer link");
check(lines.length === 2 && lines[1] === "Limits panel closed.", "one close announcement: " + JSON.stringify(lines));

// Help link opens it and CLOSE closes it, returning focus to the help link.
helpLink.fire("click", {{ preventDefault() {{}} }});
check(dialog.open && doc.activeElement === dialog, "help link opens panel");
check(lines.length === 3 && lines[2] === "Limits panel opened.", "open again announces once");
closeButton.fire("click");
check(!dialog.open && doc.activeElement === helpLink, "CLOSE returns focus to help link");
check(lines.length === 4 && lines[3] === "Limits panel closed.", "CLOSE announces close once");

// Copy puts the whole fixed text on the clipboard, shows COPIED, then resets.
footerLink.fire("click", {{ preventDefault() {{}} }});
check(dialog.open && lines.length === 5, "open for copy");
copyButton.fire("click");
await tick();
check(copied.length === 1 && copied[0] === m.LIMITS_PLAIN_TEXT, "clipboard gets whole plain text");
check(copied[0].includes("Limits\\n\\nWhat the tool does") && copied[0].includes("What it cannot tell you")
  && copied[0].includes("fewer than 6 points") && copied[0].includes("When to look again"), "whole text sections");
check(!copied[0].includes("<") && !copied[0].includes(">"), "plain words, no HTML");
check(copyButton.textContent === "COPIED", "COPIED shows after copy");
check(fallback.hidden === true, "fallback stays hidden on success");
check(timers.length === 1, "COPIED has a reset timer");
timers[0]();
check(copyButton.textContent === "COPY LIMITS", "copy label returns after a moment");

// When copy is not allowed: labelled read-only box holds and selects the text.
failCopy = true;
copyButton.fire("click");
await tick();
check(copyButton.textContent === "COPY LIMITS", "label returns on failed copy");
check(fallback.hidden === false, "fallback shown on failed copy");
check(box.value === m.LIMITS_PLAIN_TEXT && box.focused && box.selected, "box holds, focuses and selects whole text");
check(box.selection && box.selection[0] === 0 && box.selection[1] === m.LIMITS_PLAIN_TEXT.length, "whole text selected");
check(notified.length === 1 && notified[0][1] === true && notified[0][0].includes("limits text is selected below"),
  "plain fallback message");

// Print calls only the local print page callback; it does not close or read a case.
printButton.fire("click");
check(printed.length === 1 && dialog.open && lines.length === 5, "print button calls local print path only");
closeButton.fire("click");
check(!dialog.open && doc.activeElement === footerLink && lines.length === 6, "close after copy/print returns focus");
console.log("limits panel checks passed");
"""
    assert "limits panel checks passed" in _node(script)
