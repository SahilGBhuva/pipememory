"""Words used here: Help glossary, question-mark links, focus targets and unchanged wording."""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HTML = ROOT / "web" / "app.html"
CSS = ROOT / "web" / "css" / "app.css"
APP_JS = ROOT / "web" / "js" / "app.js"
GLOSSARY_JS = ROOT / "web" / "js" / "glossary.js"
CHANGELOG = ROOT / "CHANGELOG.md"

TERMS = [
    ("detection-limit", "detection limit"),
    ("budget", "budget"),
    ("sample-wait-check", "sample wait check"),
    ("sigma", "sigma"),
    ("stagnation", "stagnation"),
    ("forecast-day", "forecast day"),
    ("ensemble", "ensemble"),
    ("case", "case"),
    ("data-check", "data check"),
]

# Visible label, screen reader term, focus target id, Field/panel selector.
LINKS = [
    ("flush day", "flush day", "glossary-word-flush-day", "#fi-h-start"),
    ("stagnation", "stagnation", "glossary-stagnation", "#fi-h-tau"),
    ("sampled", "sampled", "glossary-word-sampled", "#fi-h-sampled"),
    ("µg/L", "µg/L", "glossary-word-ugl", "#fi-h-value"),
    ("DL", "detection limit", "glossary-detection-limit", "#fi-h-dl"),
    ("source", "source", "glossary-word-source", "#fi-h-source"),
    ("Detection limits", "detection limit", "glossary-detection-limit", "#field-limits-h"),
    ("Unit", "unit", "glossary-word-unit", "#field-limits .field-limits-unit"),
]


def _node(script: str) -> str:
    proc = subprocess.run(["node", "--input-type=module", "--eval", script], cwd=ROOT,
                          capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    return proc.stdout


def test_glossary_terms_links_names_and_wire_are_local_and_complete():
    script = f"""
const m = await import({json.dumps(GLOSSARY_JS.as_uri())});
const check = (ok, msg) => {{ if (!ok) throw new Error(msg); }};
const same = (a, b, msg) => check(JSON.stringify(a) === JSON.stringify(b), msg + ": " + JSON.stringify(a) + " != " + JSON.stringify(b));
same(m.GLOSSARY_TITLE, "Words used here", "title");
same(m.GLOSSARY_TERMS, {json.dumps([{"key": k, "term": t} for k, t in TERMS])}, "nine glossary terms in order");
same(m.GLOSSARY_LINKS.map((l) => [l.label, l.term, l.target, l.select]), {json.dumps([list(x) for x in LINKS])}, "every Field table and Detection limits label maps to the right term");
for (const l of m.GLOSSARY_LINKS) {{
  same(m.glossaryAriaLabel(l.term), "What is " + l.term + "?", "screen reader name for " + l.label);
  const html = m.glossaryLinkHtml(l.term, l.target);
  check(html.includes('class="glossary-link"'), "link class");
  check(html.includes('aria-label="What is ' + l.term + '?"'), "link aria label " + l.label);
  check(html.includes('data-glossary-target="' + l.target + '"'), "link target " + l.label);
  check(html.includes('href="#' + l.target + '"'), "link href " + l.label);
  check(html.endsWith(">?</a>"), "visible question mark " + l.label);
}}
for (const key of ["detection-limit", "budget", "sample-wait-check", "sigma", "stagnation", "forecast-day", "ensemble", "case", "data-check"]) {{
  check(m.GLOSSARY_TERMS.some((x) => x.key === key), "term key " + key);
}}
// A pressed link cancels the hash jump and asks Help to focus its glossary word.
const listeners = {{}};
const doc = {{ addEventListener(t, fn) {{ (listeners[t] ||= []).push(fn); }} }};
const link = {{ getAttribute(k) {{ return k === "data-glossary-target" ? "glossary-stagnation" : null; }},
  closest(sel) {{ return sel === ".glossary-link" ? this : null; }} }};
const opened = [];
let prevented = false;
m.wireGlossary({{ doc, openAt: (key) => opened.push(key) }});
listeners.click[0]({{ target: link, preventDefault() {{ prevented = true; }} }});
check(prevented, "link press cancels hash jump");
same(opened, ["glossary-stagnation"], "link opens Help at its target word");
let untouched = 0;
m.wireGlossary({{ doc, openAt: () => untouched++ }});
listeners.click[1]({{ target: {{ closest() {{ return null; }} }} }});
same(untouched, 0, "ordinary clicks are ignored");
console.log(JSON.stringify({{ ok: true }}));
"""
    assert json.loads(_node(script))["ok"] is True


def test_glossary_markup_focus_targets_and_existing_wording_are_complete():
    html = HTML.read_text(encoding="utf-8")
    css = CSS.read_text(encoding="utf-8")
    js = APP_JS.read_text(encoding="utf-8")
    mod = GLOSSARY_JS.read_text(encoding="utf-8")

    help_html = re.search(r'<dialog[^>]*id="help-dlg".*?</dialog>', html, re.S).group(0)
    assert '<section class="glossary" id="glossary" aria-labelledby="glossary-h">' in help_html
    assert '<h3 id="glossary-h">Words used here</h3>' in help_html
    assert help_html.index('class="help-figures"') < help_html.index('id="glossary"'), "glossary sits below the current Help text"
    assert help_html.index('id="glossary"') < help_html.rindex("</div>")

    # All nine terms, in order, each with two or three short sentences.
    found = re.findall(r'<dt class="glossary-term" id="glossary-([^"]+)" tabindex="-1">([^<]+)</dt>\s*<dd>(.*?)</dd>', help_html, re.S)
    assert [(k, term) for k, term, _ in found] == TERMS
    for key, term, dd in found:
        plain = re.sub(r"<[^>]+>", "", dd).strip()
        sentences = [s for s in re.split(r"[.!?](?:\s+|$)", plain) if s.strip()]
        assert 2 <= len(sentences) <= 3, (term, len(sentences), plain)
        assert "http" not in plain.lower() and "www." not in plain.lower()
        assert plain and "  " not in plain
    # The nine definitions use the meanings the app already shows.
    joined = " ".join(re.sub(r"<[^>]+>", "", dd) for _, _, dd in found)
    for needle in (
        "non-detect, not zero", "300 physics draws × 90 concentration levels", "900 × 270",
        "0.15", "0.142", "2000 hours", "0.05 µg/L", "first 5 rows", "Data looks ready",
        "This file cannot be used", "plain .json text",
    ):
        assert needle in joined, needle

    # Every ? link has a focusable target word in Help that matches its screen reader term.
    for label, term, target, selector in LINKS:
        m = re.search(rf'<[^>]*id="{re.escape(target)}"[^>]*>(.*?)</[^>]+>', help_html, re.S)
        assert m, target
        word = re.sub(r"<[^>]+>", "", m.group(1)).strip()
        assert word.lower() == term.lower(), (label, term, word)
        assert "glossary-word" in help_html[help_html.index(f'id="{target}"') - 80:help_html.index(f'id="{target}"')] or "glossary-term" in help_html[help_html.index(f'id="{target}"') - 80:help_html.index(f'id="{target}"')]
    for target in {x[2] for x in LINKS}:
        assert f'tabindex="-1"' in help_html[help_html.index(f'id="{target}"'):help_html.index(f'id="{target}"') + 80]

    # Existing Help words, steps and pictures stay as they were.
    assert '<p>A one-page walkthrough for a lab worker using the Custom investigation with real pipe and lab results. Forecasts and plans are simulated model output, not measurements. Decision support only.</p>' in help_html
    steps = re.search(r'<ol class="help-steps">(.*?)</ol>', help_html, re.S).group(1)
    assert len(re.findall(r"<li>", steps)) == 10
    assert len(re.findall(r"<figure>", help_html)) == 4
    for image in ("quick-guide-form.png", "quick-guide-answer.png", "quick-guide-report.png", "quick-guide-compare.png"):
        assert f'src="/img/help/{image}"' in help_html
    assert help_html.index('id="help-sample"') < help_html.index('class="help-steps"') < help_html.index('class="help-figures"') < help_html.index('id="glossary"')
    assert not re.search(r"https?://|(?:href|src)\s*=\s*[\"']//", help_html)

    # Existing Field table labels, Detection limits labels and note keep their exact words in the templates.
    for old in (
        '<th id="fi-h-start">flush day</th>',
        '<th id="fi-h-tau">stagnation</th>',
        '<th id="fi-h-sampled">sampled</th>',
        '<th id="fi-h-value">µg/L</th>',
        '<th id="fi-h-dl">DL</th>',
        '<th id="fi-h-source">source</th>',
        'id="field-limits-h">Detection limits</span>',
        '<label class="field-limits-unit" for="field-dl-unit">Unit <select id="field-dl-unit"',
        'id="field-dl-note">Data is in µg/L. The limit can be entered in mg/L.</span>',
    ):
        assert old in js, old

    # App wiring: decorate the Field table and panel after render, and open Help at a target word.
    assert 'import { decorateGlossaryLinks, wireGlossary } from "./glossary.js";' in js
    render_start = js.index("function renderCh2()")
    field_start = js.index("  } else {\n    $(\"#ch2-title\").textContent = \"A simulated service line you can edit.\"", render_start)
    field_end = js.index("    clearTimeout(fieldRowsTimer);", field_start)
    assert "    decorateGlossaryLinks(body);\n" in js[field_start:field_end]
    assert "wireGlossary({ doc: document, openAt: openGlossaryTerm });" in js
    open_start = js.index("function openGlossaryTerm(targetId)")
    open_end = js.index("wireGlossary({ doc: document, openAt: openGlossaryTerm });", open_start)
    open_block = js[open_start:open_end]
    for needle in ("dlg.showModal()", "document.getElementById(targetId)", "target.scrollIntoView", "target.focus({ preventScroll: true })", "setTimeout("):
        assert needle in open_block, needle
    assert "fetch(" not in open_block and "refresh(" not in open_block and "runCustom(" not in open_block

    # Local module only: no dependency, no fetch, no outside URL.
    assert not re.search(r"https?://", mod)
    assert not re.search(r"(?m)^\s*import\s", mod)
    for banned in ("fetch(", "XMLHttpRequest", "new Image", "WebSocket", "sendBeacon", "/api/"):
        assert banned not in mod, banned

    # The link is a sibling after the label, never inside it, so the label still reaches its input.
    decor_start = mod.index("export function decorateGlossaryLinks")
    decor = mod[decor_start:]
    assert "parent.insertBefore(a, el.nextSibling)" in decor
    assert "el.appendChild(a)" not in decor

    # CSS: small link scales with text, wraps, shows focus, high contrast, phone layout.
    assert ".glossary {" in css and ".glossary-list {" in css and ".glossary-link {" in css
    css_part = css[css.index("/* Words used here"):css.index("/* Keep the extra Help link")]
    assert "var(--display-text-scale, 1)" in css_part
    assert "min-width(0, 1fr)" not in css_part and "minmax(0, 1fr)" in css_part
    assert "overflow-wrap: anywhere" in css_part
    assert "outline: 2px solid var(--teal)" in css_part
    assert "html.display-high-contrast .glossary" in css_part
    assert "@media (max-width: 760px)" in css_part
    assert "grid-template-columns: 1fr" in css_part
    assert "position: fixed" not in css_part and "display: none" not in css_part

    # Changelog: newest text describes the glossary and keeps all older first-bullet words.
    first = next(line for line in CHANGELOG.read_text(encoding="utf-8").splitlines() if line.startswith("- ") and "sorting and filters" in line)
    for needle in ("Words used here", "detection limit", "budget", "sample wait check", "sigma", "stagnation",
                   "forecast day", "ensemble", "case", "data check", "What is <term>?", "Help",
                   "no new setting", "saves nothing", "no new dependency", "no outside request",
                   "Your first run", "All cases", "PIPEMEMORY_DEBUG_TIMING"):
        assert needle in first, needle
    for forbidden in ("SAVE REPORT FILE", "LARGER TEXT", "HIGH CONTRAST"):
        assert forbidden not in first, forbidden
    assert "pipememory-report-" not in first.replace("pipememory-report-pack-<date>.html", "")
