"""Send result summary: short plain-English message, no identifying info, clipboard + box."""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SEND_JS = ROOT / "web" / "js" / "send_result.js"
APP_JS = ROOT / "web" / "js" / "app.js"
CSS = ROOT / "web" / "css" / "app.css"
HTML = ROOT / "web" / "app.html"


def _node(script: str) -> str:
    proc = subprocess.run(["node", "--input-type=module", "--eval", script], cwd=ROOT,
                          capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    return proc.stdout


def _save_epa_result():
    from fastapi.testclient import TestClient
    import app as A
    c = TestClient(A.app)
    r = c.post("/api/epa/analyze", json={"sheet": "Fig2a", "observed_days": [0, 1, 2, 3], "budget": 3, "reveal_target": False})
    assert r.status_code == 200
    (ROOT / "tests" / "data").mkdir(exist_ok=True)
    (ROOT / "tests" / "data" / "epa_msg.json").write_text(r.text, encoding="utf-8")


def _default_message() -> str:
    _save_epa_result()
    data_path = ROOT / "tests" / "data" / "epa_msg.json"
    script = (
        "import fs from 'node:fs';\n"
        "const m = await import(" + json.dumps(SEND_JS.as_uri()) + ");\n"
        "const data = JSON.parse(fs.readFileSync(" + json.dumps(str(data_path)) + ", 'utf8'));\n"
        "console.log(JSON.stringify(m.buildSendResultMessage(data, 'epa', {})));\n"
    )
    out = _node(script)
    return json.loads(out)


def test_send_result_button_and_box_present():
    js = APP_JS.read_text(encoding="utf-8")
    assert "SEND THIS RESULT" in js
    assert "send-result-box" in js
    assert "send-result-btn" in js


def test_send_result_message_no_identifying_info():
    text = _default_message()
    low = text.lower()
    for bad in (".json", ".csv", ".txt", ".xlsx", "fig2", "case", "example.xlsx", "@", "\\"):
        assert bad not in low, bad
    assert not re.search(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", text)
    assert not re.search(r"\b\d{3}[-.]?\d{3}[-.]?\d{4}\b", text)
    assert not re.search(r"\b\d{1,5}\s+(street|st|road|rd|ave|avenue|lane|ln|drive|dr)\b", text, re.I)


def test_send_result_message_under_word_limit():
    text = _default_message()
    assert len(text.split()) <= 120, len(text.split())


def test_send_result_clipboard_equals_box():
    from fastapi.testclient import TestClient
    import app as A
    c = TestClient(A.app)
    r = c.post("/api/epa/analyze", json={"sheet": "Fig2a", "observed_days": [0, 1, 2, 3], "budget": 3, "reveal_target": False})
    assert r.status_code == 200
    data_json = json.dumps(r.json())
    script = f"""
const m = await import({json.dumps(SEND_JS.as_uri())});
const check = (ok, msg) => {{ if (!ok) throw new Error(msg); }};
class El {{
  constructor(tag) {{ this.tag = tag.toUpperCase(); this.children = []; this.listeners = {{}}; this.attrs = {{}}; this.hidden = true; this.disabled = false; this.textContent = ""; this.value = ""; this.focused = false; this.selected = false; this.selection = null; this.open = false; this.parentElement = null; this.parentNode = null; }}
  appendChild(child) {{ child.parentElement = this; child.parentNode = this; this.children.push(child); return child; }}
  setAttribute(name, value) {{ this.attrs[name] = String(value); if (name === "hidden") this.hidden = true; }}
  removeAttribute(name) {{ delete this.attrs[name]; if (name === "hidden") this.hidden = false; }}
  getAttribute(name) {{ return name in this.attrs ? this.attrs[name] : null; }}
  addEventListener(type, fn) {{ (this.listeners[type] ||= []).push(fn); }}
  fire(type, event = {{}}) {{ for (const fn of this.listeners[type] || []) fn(event); }}
  focus() {{ this.focused = true; }}
  select() {{ this.selected = true; }}
  setSelectionRange(a, b) {{ this.selection = [a, b]; }}
}}
const btn = new El("button");
btn.textContent = m.SEND_RESULT_BUTTON_TEXT;
const box = new El("textarea");
box.hidden = true;
const src = {{ result: {data_json}, mode: "epa" }};
const copied = [];
const panel = m.wireSendResult({{
  button: btn, box, getSource: () => src,
  announce: () => {{}}, notify: () => {{}},
  copyText: async (t) => {{ copied.push(t); }},
  setTimeoutFn: (fn) => {{ fn(); return 1; }},
  clearTimeoutFn: () => {{}},
}});
check(panel, "wiring");
btn.fire("click");
await new Promise((r) => setTimeout(r, 0));
check(copied.length === 1, "copied once");
check(box.value === copied[0], "box text equals clipboard text");
check(box.hidden === false, "box shown");
console.log("send result checks passed");
"""
    assert "send result checks passed" in _node(script)
