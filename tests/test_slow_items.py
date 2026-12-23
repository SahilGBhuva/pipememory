"""Slow first-run walk items: shared words, honest first-run count, focus return, note focus, panel title."""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP_JS = ROOT / "web" / "js" / "app.js"
IMPORT_JS = ROOT / "web" / "js" / "cases_import.js"
LIMITS_JS = ROOT / "web" / "js" / "limits.js"
GLOSSARY_JS = ROOT / "web" / "js" / "glossary.js"
FIRST_RUN_JS = ROOT / "web" / "js" / "first_run.js"
HTML = ROOT / "web" / "app.html"
REPORT_PY = ROOT / "webapp" / "report.py"
README = ROOT / "README.md"
DOCS = ROOT / "docs" / "Using PipeMemory.md"


def _node(script: str) -> str:
    proc = subprocess.run(["node", "--input-type=module", "--eval", script], cwd=ROOT,
                          capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    return proc.stdout


LIMITS_PHRASES = (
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


def test_limits_wording_matches_field_words_in_page_print_and_copy():
    from webapp import report as RPT

    html_doc = HTML.read_text(encoding="utf-8")
    limits_js = LIMITS_JS.read_text(encoding="utf-8")
    report_src = REPORT_PY.read_text(encoding="utf-8")
    readme = README.read_text(encoding="utf-8")
    docs = DOCS.read_text(encoding="utf-8")

    panel = re.search(r'<dialog[^>]*id="limits-dlg".*?</dialog>', html_doc, re.S).group(0)
    panel_text = " ".join(re.sub(r"<[^>]+>", " ", panel).split())
    plain = RPT.limits_plain_text()

    for phrase in LIMITS_PHRASES:
        assert phrase in panel_text, phrase
        assert phrase in plain, phrase
        assert phrase in limits_js, phrase

    # The print/copy source in Python carries the same new Field words.
    for term in ("Field rows", "day forecast range", "sample wait", "detection limit", "µg/L", "next test", "Field table"):
        assert term in report_src, term
        assert term in limits_js, term
        assert term in panel_text, term
    for old in (
        "when the forecast reaches the limit",
        "The second and third samples are honest repeats.",
        "near a limit needs more samples",
        "outside the range it reports",
        "data warnings under the results",
    ):
        assert old not in panel_text, old
        assert old not in plain, old
        assert old not in limits_js, old
    for phrase in ("day forecast range", "sample wait", "detection limit", "µg/L"):
        assert phrase in readme and phrase in docs, phrase


def test_first_run_starts_at_one_of_four_after_field_auto_preview():
    js = APP_JS.read_text(encoding="utf-8")
    assert "res: null, pending: false, dataChanged: false, userRan: false" in js
    assert "if (!f.userRan || !f.res || f.pending || f.dataChanged) return false;" in js
    assert "if (!(opts && opts.auto)) S.field.userRan = true;" in js
    assert 'refresh(seq, m === "field" ? { auto: true } : {})' in js
    assert "S.field.res = c.results; S.field.pending = false; S.field.dataChanged = false; S.field.userRan = true;" in js
    assert "S.field.pending = false;\n  S.field.dataChanged = true;\n  S.field.userRan = false;" in js
    assert "S.field.res = null; S.field.pending = false; S.field.dataChanged = false; S.field.userRan = false;" in js
    assert "runCurrent: fieldRunMatchesCurrent()" in js

    script = r"""
const m = await import(@FIRST_RUN_JS@);
const check = (ok, msg) => { if (!ok) throw new Error(msg); };
// A fresh Field start has valid default limits and an automatic preview result, but no user run yet.
const state = { file: null, obs: [{ dl: 0.5 }], dlRange: [1e-6, 1790000], res: { preview: true }, pending: false, runCurrent: false };
const done = m.firstRunStepDone(state);
check(JSON.stringify(done) === JSON.stringify([false, false, true, false]), "only the valid default limit is done: " + JSON.stringify(done));
check(m.firstRunCountLine(done) === "1 of 4 done", "start count is 1 of 4 done");
// A real user run or a restored/open case sets runCurrent true and adds the run tick.
state.runCurrent = true;
check(m.firstRunCountLine(m.firstRunStepDone(state)) === "2 of 4 done", "user run adds the run tick");
console.log("first run start checks passed");
""".replace("@FIRST_RUN_JS@", json.dumps(FIRST_RUN_JS.as_uri()))
    assert "first run start checks passed" in _node(script)


def test_three_panels_return_focus_to_their_own_opener():
    js = APP_JS.read_text(encoding="utf-8")
    mod = GLOSSARY_JS.read_text(encoding="utf-8")

    # Help opened from a glossary ? link: wireGlossary passes that link, app stores it, close returns to it.
    assert "openAt(key, link)" in mod
    assert "const trigger = arguments[1] || null;" in js
    assert "helpOpener = helpOpenerTarget(trigger);" in js
    help_focus = js[js.index("function helpReturnFocus()"):js.index("function openHelp(")]
    assert "const target = helpOpener;" in help_focus and "target.focus()" in help_focus
    assert '$("#help-dlg").addEventListener("close", helpReturnFocus);' in js
    close_block = js[js.index("function closeHelp()"):js.index("function openHelp(")]
    assert 'helpReturnFocus();' in close_block

    # Save case and Compare keep explicit openers too.
    assert "saveOpener = document.activeElement" in js
    assert 'const target = saveOpener || $("#btn-save-case");' in js
    assert "compareOpener = document.activeElement" in js
    assert 'const target = compareOpener || $("#btn-compare");' in js

    script = r"""
const glossary = await import(@GLOSSARY_JS@);
const limits = await import(@LIMITS_JS@);
const imp = await import(@IMPORT_JS@);
const check = (ok, msg) => { if (!ok) throw new Error(msg); };

// Help: a ? link passes itself as the opener for Help.
const listeners = {};
const gdoc = { addEventListener(t, fn) { (listeners[t] ||= []).push(fn); } };
const link = { getAttribute(k) { return k === "data-glossary-target" ? "glossary-stagnation" : null; },
  closest(sel) { return sel === ".glossary-link" ? this : null; } };
const calls = [];
glossary.wireGlossary({ doc: gdoc, openAt: (key, trigger) => calls.push([key, trigger]) });
listeners.click[0]({ target: link, preventDefault() {} });
check(calls.length === 1 && calls[0][0] === "glossary-stagnation" && calls[0][1] === link,
  "glossary ? link passes itself as the opener for Help");

class El {
  constructor(tag, doc = null) {
    this.tag = tag.toLowerCase(); this.ownerDocument = doc; this.attrs = {}; this.listeners = {};
    this.children = []; this.textContent = ""; this.className = ""; this.hidden = false;
    this.open = false; this.value = ""; this.children;
  }
  getAttribute(n) { return Object.prototype.hasOwnProperty.call(this.attrs, n) ? String(this.attrs[n]) : null; }
  setAttribute(n, v) { this.attrs[n] = String(v); if (n === "hidden") this.hidden = true; if (n === "open") this.open = true; }
  removeAttribute(n) { delete this.attrs[n]; if (n === "hidden") this.hidden = false; if (n === "open") this.open = false; }
  addEventListener(t, fn) { (this.listeners[t] ||= []).push(fn); }
  fire(t, e) { for (const fn of this.listeners[t] || []) fn(e); }
  focus() { if (this.ownerDocument) this.ownerDocument.activeElement = this; }
  appendChild(k) { this.children.push(k); return k; }
  replaceChildren(...kids) { this.children = []; for (const k of kids) this.appendChild(k); }
  showModal() { this.open = true; }
  close() { if (!this.open) return; this.open = false; this.fire("close"); }
  click() { this.clicked = (this.clicked || 0) + 1; }
}
const doc = { activeElement: null, createElement(tag) { return new El(tag, doc); } };
const mk = (tag) => new El(tag, doc);

// Limits panel: footer link and Help link each get focus back on close.
const ldoc = { activeElement: null };
const lel = (tag) => { const e = new El(tag, ldoc); return e; };
const ldlg = lel("dialog"), footer = lel("a"), help = lel("a"), lclose = lel("button");
ldlg.querySelectorAll = () => [];
ldlg.querySelector = () => null;
limits.wireLimits({ dialog: ldlg, openers: [footer, help], closeButton: lclose,
  announce: () => {}, notify: () => {}, copyText: async () => {}, printPage: () => {},
  setTimeoutFn: () => 1, clearTimeoutFn: () => {} });
footer.fire("click", { preventDefault() {} });
check(ldlg.open && ldoc.activeElement === ldlg, "Limits opens on footer link");
ldlg.fire("keydown", { key: "Escape", preventDefault() {} });
check(!ldlg.open && ldoc.activeElement === footer, "Limits Escape returns focus to footer link");
help.fire("click", { preventDefault() {} });
lclose.fire("click");
check(!ldlg.open && ldoc.activeElement === help, "Limits Close returns focus to Help link");

// Saved cases panel: the header Saved cases button and Import cases CSV opener each get focus back.
const store = new Map();
const storage = { getItem: (k) => (store.has(k) ? store.get(k) : null), setItem: (k, v) => store.set(k, String(v)) };
const dialog = mk("dialog"); const savedList = mk("ul"); const fileInput = mk("input");
const openButton = mk("button"); const savedButton = mk("button");
const api = imp.wireImportCases({
  dialog, summary: mk("p"), note: mk("p"), filled: mk("p"), skipped: mk("ul"), skippedWrap: mk("div"),
  savedList, savedCount: mk("span"), emptyNote: mk("p"), closeButton: mk("button"),
  openButton, savedButton, fileInput, storage, announce: () => {}, notify: () => {},
  requestImport: async () => ({ cases: [], skipped: [], filled: [], summary: "0 cases imported, 0 skipped" }),
});
check(api, "saved cases panel wires");
savedButton.fire("click", { preventDefault() {} });
check(dialog.open && doc.activeElement === dialog, "Saved cases opens on the Saved cases header button");
dialog.fire("keydown", { key: "Escape", preventDefault() {} });
check(!dialog.open && doc.activeElement === savedButton, "Saved cases Escape returns focus to Saved cases");
openButton.fire("click", { preventDefault() {} });
check(fileInput.clicked === 1 && !dialog.open, "Import cases header button is still the CSV picker");
console.log("panel focus checks passed");
""".replace("@GLOSSARY_JS@", json.dumps(GLOSSARY_JS.as_uri())) \
   .replace("@LIMITS_JS@", json.dumps(LIMITS_JS.as_uri())) \
   .replace("@IMPORT_JS@", json.dumps(IMPORT_JS.as_uri()))
    assert "panel focus checks passed" in _node(script)


def test_saving_a_case_note_focuses_the_saved_note():
    mod = IMPORT_JS.read_text(encoding="utf-8")
    assert "focusSavedNote(origIndex);" in mod
    assert 'setAttr(noteEl, "tabindex", "-1");' in mod

    script = r"""
const imp = await import(@IMPORT_JS@);
const check = (ok, msg) => { if (!ok) throw new Error(msg); };
const all = (node, out = []) => { for (const c of node.children) { out.push(c); all(c, out); } return out; };
const byClass = (node, cls) => all(node).find((n) => String(n.className).split(/\s+/).includes(cls));
const store = new Map();
const saved = [{ case_name: "alpha.json", note: "old note", saved_at: "2026-12-20T10:00:00Z", pipe_material: "HDPE" }];
store.set(imp.SAVED_CASES_KEY, JSON.stringify(saved));
const storage = { getItem: (k) => (store.has(k) ? store.get(k) : null), setItem: (k, v) => store.set(k, String(v)) };
class El {
  constructor(tag, doc = null) {
    this.tag = tag.toLowerCase(); this.ownerDocument = doc; this.attrs = {}; this.listeners = {};
    this.children = []; this.textContent = ""; this.className = ""; this.hidden = false;
    this.open = false; this.value = "";
  }
  getAttribute(n) { return Object.prototype.hasOwnProperty.call(this.attrs, n) ? String(this.attrs[n]) : null; }
  setAttribute(n, v) { this.attrs[n] = String(v); if (n === "hidden") this.hidden = true; if (n === "open") this.open = true; }
  removeAttribute(n) { delete this.attrs[n]; if (n === "hidden") this.hidden = false; if (n === "open") this.open = false; }
  addEventListener(t, fn) { (this.listeners[t] ||= []).push(fn); }
  fire(t, e) { for (const fn of this.listeners[t] || []) fn(e); }
  focus() { if (this.ownerDocument) this.ownerDocument.activeElement = this; }
  appendChild(k) { this.children.push(k); return k; }
  replaceChildren(...kids) { this.children = []; for (const k of kids) this.appendChild(k); }
  showModal() { this.open = true; }
  close() { if (!this.open) return; this.open = false; this.fire("close"); }
  click() { this.clicked = (this.clicked || 0) + 1; }
  querySelector(sel) {
    const m = /^\.import-case\[data-case-index="(\d+)"\] \.([\w-]+)$/.exec(sel);
    if (!m) return null;
    const card = this.children.find((c) => c.attrs && c.attrs["data-case-index"] === m[1]);
    if (!card) return null;
    return all(card).find((n) => String(n.className).split(/\s+/).includes(m[2])) || null;
  }
}
const doc = { activeElement: null, createElement(tag) { return new El(tag, doc); } };
const mk = (tag) => new El(tag, doc);
const savedList = mk("ul");
let api = null;
api = imp.wireImportCases({
  dialog: mk("dialog"), summary: mk("p"), note: mk("p"), filled: mk("p"), skipped: mk("ul"),
  skippedWrap: mk("div"), savedList, savedCount: mk("span"), emptyNote: mk("p"),
  closeButton: mk("button"), openButton: mk("button"), fileInput: mk("input"), storage,
  announce: () => {}, notify: () => {},
  requestImport: async () => ({ cases: [], skipped: [], filled: [], summary: "0 cases imported, 0 skipped" }),
});
api.open();
const card = savedList.children[0];
const edit = byClass(card, "import-case-edit");
edit.fire("click", { preventDefault() {} });
const input = all(savedList).find((n) => n.attrs.id === "case-note-edit-input");
const saveNote = all(savedList).find((n) => n.attrs.id === "case-note-edit-save");
input.value = "new note";
saveNote.fire("click", { preventDefault() {} });
const note = byClass(savedList.children[0], "import-case-note");
check(note && note.textContent === "new note", "edited note is shown");
check(note.attrs.tabindex === "-1", "saved note can take focus");
check(doc.activeElement === note, "saving a note moves focus to the saved note");
check(doc.activeElement !== savedList && doc.activeElement !== doc, "focus does not fall to the list or body");
console.log("note focus checks passed");
""".replace("@IMPORT_JS@", json.dumps(IMPORT_JS.as_uri()))
    assert "note focus checks passed" in _node(script)


def test_saved_cases_panel_title_and_import_cases_picker_wording():
    html_doc = HTML.read_text(encoding="utf-8")
    readme = README.read_text(encoding="utf-8")
    docs = DOCS.read_text(encoding="utf-8")

    assert 'id="cases-import-dlg" class="help-dlg import-dlg" aria-labelledby="cases-import-h" tabindex="-1"' in html_doc
    assert '<h2 id="cases-import-h">Saved cases</h2>' in html_doc
    assert '<h2 id="cases-import-h">Import cases</h2>' not in html_doc
    assert 'id="cases-import-h">Import cases' not in html_doc
    assert '<h3 class="import-sub">Saved cases on this device (<span id="cases-import-count">0</span>)</h3>' in html_doc
    assert 'id="btn-import-cases" title="Import saved cases from an Export all cases CSV file">Import cases</button>' in html_doc
    assert 'id="btn-saved-cases" aria-haspopup="dialog" aria-controls="cases-import-dlg"' in html_doc
    assert '>Saved cases</button>' in html_doc
    assert "Press <strong>Saved cases</strong> in the header to open the <strong>Saved cases</strong> panel" in html_doc
    assert "The <strong>Import cases</strong> button in the header is only the CSV picker" in html_doc

    for text in (readme, docs):
        assert "open the **Saved cases** panel" in text
        assert "**Import cases** button in the header picks a CSV file" in text
        assert "same **Saved cases** panel lists the cases" in text
