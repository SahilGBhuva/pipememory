"""What is new panel: local changelog section, Escape close, focus return, missing-file line."""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

from fastapi.testclient import TestClient

import app as A
from webapp import whats_new as WN

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "web" / "js" / "whats_new.js"
client = TestClient(A.app)


def _first_section():
    text = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    lines = text.splitlines()
    for index, line in enumerate(lines):
        if line.startswith("## "):
            heading = line[3:].strip()
            section = []
            for raw in lines[index + 1:]:
                if raw.startswith("## ") or raw.startswith("# "):
                    break
                section.append(raw)
            return heading, section
    raise AssertionError("CHANGELOG.md has no section heading")


def _plain(text):
    return " ".join(text.replace("**", "").replace("`", "").split())


def test_whats_new_button_is_in_help_and_reads_the_newest_changelog_section():
    html = client.get("/app").text
    assert html.count('id="live-status"') == 1
    help_match = re.search(r'<dialog[^>]*id="help-dlg".*?</dialog>', html, re.S)
    assert help_match, "Help panel is missing"
    help_html = help_match.group(0)
    assert 'id="btn-whats-new"' in help_html
    assert 'aria-controls="whats-new-dlg"' in help_html
    assert ">What is new</button>" in help_html
    assert html.index('id="btn-whats-new"') < html.index('id="whats-new-dlg"')

    dlg = re.search(r'<dialog[^>]*id="whats-new-dlg".*?</dialog>', html, re.S)
    assert dlg, "What is new panel is missing"
    panel = dlg.group(0)
    assert 'aria-labelledby="whats-new-h"' in panel
    assert 'tabindex="-1"' in panel
    assert 'id="whats-new-h">What is new<' in panel
    assert 'id="whats-new-close"' in panel and ">Close</button>" in panel
    assert 'id="whats-new-body"' in panel
    assert not re.search(r"https?://", panel)

    js = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")
    mod = JS.read_text(encoding="utf-8")
    assert 'from "./whats_new.js"' in js and "wireWhatsNew" in js
    assert 'fetch(WHATS_NEW_URL' in js
    assert "http://" not in mod and "https://" not in mod
    assert 'export const WHATS_NEW_URL = "/api/whats-new";' in mod
    assert 'export const WHATS_NEW_EMPTY = "No change list in this copy.";' in mod
    assert 'announce(WHATS_NEW_OPENED)' in mod

    response = client.get("/api/whats-new")
    assert response.status_code == 200
    data = response.json()
    assert data["available"] is True
    heading, section = _first_section()
    assert data["heading"] == _plain(heading)
    bullets = [line.strip()[2:] for line in section if line.strip().startswith("- ")]
    assert bullets, "newest changelog section has no bullet"
    assert data["blocks"][0] == {"kind": "item", "text": _plain(bullets[0])}
    assert "What is new" in data["blocks"][0]["text"]
    assert "no outside request" in data["blocks"][0]["text"]
    assert "http" not in response.text


def test_whats_new_missing_or_empty_changelog_returns_no_error(tmp_path, monkeypatch):
    monkeypatch.setattr(A, "CHANGELOG", tmp_path / "missing.md")
    missing = client.get("/api/whats-new")
    assert missing.status_code == 200
    assert missing.json() == {"available": False, "heading": "", "blocks": []}

    empty_file = tmp_path / "empty.md"
    empty_file.write_text("  \n\n", encoding="utf-8")
    monkeypatch.setattr(A, "CHANGELOG", empty_file)
    empty = client.get("/api/whats-new")
    assert empty.status_code == 200
    assert empty.json() == {"available": False, "heading": "", "blocks": []}

    title_only = tmp_path / "title-only.md"
    title_only.write_text("# Changelog\n", encoding="utf-8")
    monkeypatch.setattr(A, "CHANGELOG", title_only)
    bare = client.get("/api/whats-new")
    assert bare.status_code == 200
    assert bare.json() == {"available": False, "heading": "", "blocks": []}


def test_whats_new_panel_shows_heading_announces_once_escape_returns_focus_and_handles_missing_file():
    data = client.get("/api/whats-new").json()
    heading, section = _first_section()
    expected_heading = _plain(heading)
    first_bullet = next(line.strip()[2:] for line in section if line.strip().startswith("- "))
    expected_item = _plain(first_bullet)[:60]

    script = f"""
const m = await import({json.dumps(JS.as_uri())});
const check = (ok, msg) => {{ if (!ok) throw new Error(msg); }};
const data = {json.dumps(data)};
class El {{
  constructor(tag, doc) {{
    this.tagName = tag.toUpperCase(); this.ownerDocument = doc;
    this.children = []; this.listeners = {{}}; this.textContent = ""; this.className = "";
    this.open = false;
  }}
  appendChild(child) {{ this.children.push(child); return child; }}
  replaceChildren(...children) {{ this.children = children; }}
  setAttribute(name) {{ if (name === "open") this.open = true; }}
  removeAttribute(name) {{ if (name === "open") this.open = false; }}
  addEventListener(type, fn) {{ (this.listeners[type] ||= []).push(fn); }}
  fire(type, event = {{}}) {{ for (const fn of this.listeners[type] || []) fn(event); }}
  focus() {{ this.ownerDocument.activeElement = this; }}
  showModal() {{ this.open = true; }}
  close() {{ if (!this.open) return; this.open = false; this.fire("close"); }}
  text() {{ return [this.textContent, ...this.children.map((c) => c.text())].filter(Boolean).join(" "); }}
}}
const doc = {{ activeElement: null, createElement(tag) {{ return new El(tag, doc); }} }};
const dialog = new El("dialog", doc);
dialog.setAttribute("open", ""); dialog.open = false;
const body = new El("div", doc);
const openButton = new El("button", doc);
const closeButton = new El("button", doc);
const lines = [];
const panel = m.wireWhatsNew({{
  dialog, body, openButton, closeButton,
  announce: (text) => lines.push(text),
  load: async () => data,
}});
check(panel, "panel wiring");
check(m.WHATS_NEW_URL === "/api/whats-new", "local endpoint only");
check(!/^https?:/.test(m.WHATS_NEW_URL), "endpoint must be local");

// Open: focus on the panel, one announcement, heading and newest entry shown.
openButton.fire("click", {{ preventDefault() {{}} }});
check(dialog.open, "dialog must open");
check(doc.activeElement === dialog, "focus must move to the panel");
await new Promise((r) => setTimeout(r, 0));
check(body.text().includes({json.dumps(expected_heading)}), "newest heading: " + body.text());
check(body.text().includes({json.dumps(expected_item)}), "newest entry: " + body.text());
check(!body.children.some((c) => c.className === "whats-new-empty"), "must not show the empty line with a changelog");
check(lines.length === 1 && lines[0] === m.WHATS_NEW_OPENED, "announce once: " + JSON.stringify(lines));

// Escape closes and returns focus to the button.
let prevented = false;
dialog.fire("keydown", {{ key: "Escape", preventDefault() {{ prevented = true; }} }});
check(prevented, "Escape handled");
check(!dialog.open, "Escape must close the panel");
check(doc.activeElement === openButton, "focus must return to the What is new button");
check(lines.length === 1, "closing must not announce again");

// Close button also closes and returns focus; open again announces once more.
openButton.fire("click", {{ preventDefault() {{}} }});
await new Promise((r) => setTimeout(r, 0));
check(dialog.open && lines.length === 2, "second open announces once");
closeButton.fire("click");
check(!dialog.open && doc.activeElement === openButton, "Close button closes and returns focus");

// Missing or empty changelog data: one short line, no error.
const emptyDialog = new El("dialog", doc);
const emptyBody = new El("div", doc);
const emptyOpen = new El("button", doc);
const emptyClose = new El("button", doc);
m.wireWhatsNew({{
  dialog: emptyDialog, body: emptyBody, openButton: emptyOpen, closeButton: emptyClose,
  announce: () => {{}}, load: async () => ({{ available: false, heading: "", blocks: [] }}),
}});
emptyOpen.fire("click", {{ preventDefault() {{}} }});
await new Promise((r) => setTimeout(r, 0));
check(emptyBody.text() === m.WHATS_NEW_EMPTY, "missing changelog line: " + JSON.stringify(emptyBody.text()));
check(emptyBody.children.length === 1, "one short line only");

// Failed local read also shows the same single line, not an error.
const failDialog = new El("dialog", doc);
const failBody = new El("div", doc);
const failOpen = new El("button", doc);
const failClose = new El("button", doc);
m.wireWhatsNew({{
  dialog: failDialog, body: failBody, openButton: failOpen, closeButton: failClose,
  announce: () => {{}}, load: async () => {{ throw new Error("unavailable"); }},
}});
failOpen.fire("click", {{ preventDefault() {{}} }});
await new Promise((r) => setTimeout(r, 0));
check(failDialog.open, "panel still opens when the read fails");
check(failBody.text() === m.WHATS_NEW_EMPTY, "failed read line: " + JSON.stringify(failBody.text()));
check(failDialog.listeners.keydown && failDialog.listeners.keydown.length === 1, "Escape listener present");
console.log("whats new checks passed");
"""
    proc = subprocess.run(
        ["node", "--input-type=module", "--eval", script],
        cwd=ROOT, capture_output=True, text=True,
    )
    assert proc.returncode == 0, proc.stderr
    assert "whats new checks passed" in proc.stdout


def test_whats_new_blocks_keep_paragraphs_and_subheadings():
    blocks = WN._blocks([
        "### Details", "First line", "second line", "", "- One item", "plain **bold**",
    ])
    assert blocks == [
        {"kind": "sub", "text": "Details"},
        {"kind": "text", "text": "First line second line"},
        {"kind": "item", "text": "One item"},
        {"kind": "text", "text": "plain bold"},
    ]
