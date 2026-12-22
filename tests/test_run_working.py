"""Run working line, CANCEL, blocked second press, fast-run no flash and unchanged numbers."""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

from fastapi.testclient import TestClient

import app as A
from webapp import service as S

ROOT = Path(__file__).resolve().parents[1]
APP_JS = ROOT / "web" / "js" / "app.js"
RUN_JS = ROOT / "web" / "js" / "run_status.js"
CSS = ROOT / "web" / "css" / "app.css"
client = TestClient(A.app)

SMALL_CSV = "day,value\n0,1.5\n4,2.5\n8,3.5\n12,4.5\n16,5.5\n20,6.5\n24,7.5\n"
# Same 7-row Field case before the run-working change (budget 3, 72 h, day 57).
BEFORE_QUANTILES = dict(q05=1.536, q25=1.792, q50=1.842, q75=2.042, q95=2.045)
BEFORE_P_EXCEED = 7.338e-62
BEFORE_PLAN = [(48.0, 3.0, 0.003517, 0.006839, 0.3187), (51.0, 2.0, 0.002027, 0.004514, 0.3109),
               (39.0, 3.0, 0.001067, 0.003572, 0.193)]


def _node(script: str) -> str:
    proc = subprocess.run(["node", "--input-type=module", "--eval", script], cwd=ROOT,
                          capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    return proc.stdout


def test_normal_run_gives_the_same_numbers_as_before():
    parsed = client.post("/api/field/parse_csv", json={"text": SMALL_CSV})
    assert parsed.status_code == 200, parsed.text
    p = parsed.json()
    body = dict(observations=p["observations"], budget=3, objective="qoi_var", threshold=5,
                geometry="HDPE A 3/4in", forecast_stagnation_hours=72, forecast_day=p["forecast_day"])
    run = client.post("/api/field/analyze", json=body)
    assert run.status_code == 200, run.text
    res = run.json()
    assert res["qoi"]["quantiles"] == BEFORE_QUANTILES
    assert res["qoi"]["p_exceed"] == BEFORE_P_EXCEED
    assert [(x["t_start"], x["tau"], x["reduction"], x["expected_objective_after"], x["eig_bits"])
            for x in res["plan"]] == BEFORE_PLAN
    assert len(res["observations"]) == 7 and len(res["histories"]) == 4
    assert S.field_analyze(budget=0)["diagnostics"]["n_obs"] == 1


def test_run_status_controller_delays_working_line_cancels_and_blocks_second_press():
    script = f"""
const m = await import({json.dumps(RUN_JS.as_uri())});
const check = (ok, msg) => {{ if (!ok) throw new Error(msg); }};
class El {{
  constructor() {{
    this.hidden = true; this.textContent = ""; this.attrs = {{}}; this.classes = new Set();
    this.classList = {{
      add: (c) => this.classes.add(c),
      remove: (c) => this.classes.delete(c),
      contains: (c) => this.classes.has(c),
    }};
  }}
  setAttribute(k, v) {{ this.attrs[k] = String(v); }}
  removeAttribute(k) {{ delete this.attrs[k]; }}
}}
let now = 0; let nextId = 1; const intervals = new Map();
const setIntervalFn = (fn, ms) => {{ const id = nextId++; intervals.set(id, {{ fn, ms }}); return id; }};
const clearIntervalFn = (id) => {{ intervals.delete(id); }};
const advance = (ms) => {{ now += ms; for (const item of [...intervals.values()]) item.fn(); }};
const make = () => {{
  const els = {{ button: new El(), working: new El(), cancel: new El(), cancelled: new El(), reason: new El() }};
  const out = {{ announced: [], cancelled: 0 }};
  const status = m.wireRunStatus({{
    ...els, announce: (line) => out.announced.push(line), onCancel: () => out.cancelled++,
    now: () => now, setIntervalFn, clearIntervalFn,
  }});
  return {{ els, out, status }};
}};

check(m.RUN_WORKING_DELAY_MS === 1000, "delay constant");
check(m.RUN_CANCEL_TEXT === "CANCEL", "cancel label");
check(m.RUN_ALREADY_LINE === "A run is already going.", "already line");
check(m.RUN_CANCELLED_LINE === "Run cancelled.", "cancelled line");
check(m.workingLine(3) === "Working. 3 s.", "working line format");

// Fast run: the working line and CANCEL never show; finish clears the timer.
{{
  const {{ els, out, status }} = make();
  const start = performance.now;
  check(status.start() === true, "start");
  check(els.button.classes.has("is-running"), "button shows busy");
  check(els.button.attrs["aria-busy"] === "true", "button aria-busy");
  check(els.working.hidden && els.cancel.hidden && els.cancelled.hidden && els.reason.hidden, "hidden at start");
  advance(800);
  check(els.working.hidden && els.cancel.hidden, "no working line before 1 s");
  check(els.working.textContent === "", "empty working text before 1 s");
  status.finish();
  check(intervals.size === 0, "timer stopped on finish");
  check(!els.button.classes.has("is-running") && !("aria-busy" in els.button.attrs), "button restored");
  check(els.working.hidden && els.cancel.hidden, "fast run never flashes");
  check(out.announced.length === 0, "no extra announcement for fast run");
}}

// Slow run: shows after 1 s, counts real seconds, never announces each second.
{{
  now = 0; intervals.clear(); nextId = 1;
  const {{ els, out, status }} = make();
  status.start();
  advance(800);
  check(els.working.hidden, "slow run still hidden at 0.8 s");
  advance(200);
  check(!els.working.hidden && !els.cancel.hidden, "working line and CANCEL appear at 1 s");
  check(els.working.textContent === "Working. 1 s.", "first second: " + els.working.textContent);
  check(out.announced.length === 0, "no tick announcement");
  advance(1000);
  check(els.working.textContent === "Working. 2 s.", "second second: " + els.working.textContent);
  advance(1000);
  check(els.working.textContent === "Working. 3 s.", "third second: " + els.working.textContent);
  check(out.announced.length === 0, "still no tick announcements");
  status.finish();
  check(els.working.hidden && els.cancel.hidden && els.cancelled.hidden, "finish hides working and cancel");
  check(intervals.size === 0, "timer cleared at result");
  check(out.announced.length === 0 && out.cancelled === 0, "finish adds no cancel action");
}}

// CANCEL: stops the timer, calls onCancel once, hides the working line, keeps one line and one announcement.
{{
  now = 0; intervals.clear(); nextId = 1;
  const {{ els, out, status }} = make();
  status.start();
  advance(1000);
  check(els.working.textContent === "Working. 1 s." && !els.cancel.hidden, "working before cancel");
  els.cancel.onclick();
  check(out.cancelled === 1, "onCancel called once");
  check(els.working.hidden && els.cancel.hidden, "working and CANCEL removed");
  check(!els.cancelled.hidden && els.cancelled.textContent === "Run cancelled.", "cancel line stays");
  check(!els.button.classes.has("is-running") && !("aria-busy" in els.button.attrs), "button restored after cancel");
  check(intervals.size === 0, "timer stopped after cancel");
  check(JSON.stringify(out.announced) === JSON.stringify(["Run cancelled."]), "one cancel announcement");
  advance(1000);
  check(els.working.hidden && els.cancelled.textContent === "Run cancelled.", "no further updates after cancel");
  check(JSON.stringify(out.announced) === JSON.stringify(["Run cancelled."]), "still one cancel announcement");
  check(status.cancel() === false && out.cancelled === 1, "second cancel does nothing");
}}

// Second press: stays running, shows the reason, does not start another job; next start clears the old line.
{{
  now = 0; intervals.clear(); nextId = 1;
  const {{ els, out, status }} = make();
  status.start();
  check(status.repeat() === true, "repeat blocked");
  check(!els.reason.hidden && els.reason.textContent === "A run is already going.", "repeat reason shown");
  check(status.isRunning() && els.button.classes.has("is-running"), "first run stays active");
  check(JSON.stringify(out.announced) === JSON.stringify(["A run is already going."]), "repeat reason announced once");
  status.cancel();
  check(!els.cancelled.hidden && els.cancelled.textContent === "Run cancelled.", "cancel line after blocked repeat");
  check(status.start() === true, "new run can start after cancel");
  check(els.cancelled.hidden && els.reason.hidden && els.working.hidden && els.cancel.hidden, "new run clears old lines");
  status.finish();
}}
console.log("run status checks passed");
"""
    out = _node(script)
    assert "run status checks passed" in out


def test_run_working_wiring_and_old_features_stay_local():
    js = APP_JS.read_text(encoding="utf-8")
    mod = RUN_JS.read_text(encoding="utf-8")
    css = CSS.read_text(encoding="utf-8")

    assert not re.search(r"https?://", mod)
    assert not re.search(r"(?m)^\s*import\s", mod)
    assert "fetch(" not in mod and "XMLHttpRequest" not in mod
    assert 'RUN_WORKING_DELAY_MS = 1000' in mod
    assert 'RUN_WORKING_TICK_MS = 200' in mod
    assert 'RUN_ALREADY_LINE = "A run is already going."' in mod
    assert 'RUN_CANCELLED_LINE = "Run cancelled."' in mod
    assert 'RUN_CANCEL_TEXT = "CANCEL"' in mod
    assert "`Working. ${s} s.`" in mod
    assert "announce(RUN_CANCELLED_LINE)" in mod
    assert 'from "./run_status.js"' in js
    assert "new AbortController()" in js and js.count("signal: run.controller.signal") == 2
    assert 'id="run-working"' in js and 'id="run-cancel"' in js and 'id="run-cancelled"' in js and 'id="run-reason"' in js
    assert '>CANCEL</button>' in js

    # Active-run guard runs before a new sequence starts, so a second press cannot invalidate or duplicate the first job.
    refresh_body = js[js.index("async function refresh("):js.index("async function setMode(")]
    run_body = js[js.index("async function runCustom("):js.index("async function trySampleCase(")]
    for body, first_update in ((refresh_body, "S.field.res = res"), (run_body, "C.res = res")):
        guard = body.index("activeRun.status.repeat()")
        assert guard < body.index("seq = ++viewSeq"), "guard before seq"
        assert guard < body.index(first_update), "guard before result write"
        assert body.index("if (run.cancelled) return false") < body.index(first_update), "cancelled before write"
        assert body.index("finishRun(run)") < body.index(first_update), "working stops before result shows"
    assert "renderCh2() {\n  if (activeRun) abortActiveRunSilently();" in js
    assert "async function setMode(m) {\n  if (activeRun) abortActiveRunSilently();" in js
    assert "btn.disabled = P.length > 0;" in js
    assert 'btn.classList.add("is-running")' in js and 'btn.setAttribute("aria-busy", "true")' in js
    assert "announce(opts.startLine || \"Run started\")" in js
    assert "announce(\"Run started\")" in js
    assert css.count(".btn.is-running") >= 1 and "cursor: not-allowed" in css
    assert ".run-working" in css and ".run-cancel" in css and ".run-cancelled" in css and ".run-reason" in css
    assert ".run-status [hidden]" in css
    # The run working line is not a live region: updates never announce every second.
    assert 'id="run-working"' in js and 'aria-live' not in js[js.index('id="run-working"'):js.index('id="run-cancelled"')]
