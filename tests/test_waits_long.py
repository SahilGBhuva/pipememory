"""Sample wait check on long files: up to 20,000 rows, cut at 20,000, sparse rows and unchanged small answers."""
from __future__ import annotations

import copy
import json
import subprocess
from pathlib import Path

from fastapi.testclient import TestClient

import app as A
from webapp import casefile as CF
from webapp import report as RPT
from webapp import service as S

ROOT = Path(__file__).resolve().parents[1]
WAIT_JS = ROOT / "web" / "js" / "wait_check.js"
client = TestClient(A.app)

# Exact 7-row and 40-row wait check answers recorded before the long-file change.
BEFORE_7 = json.loads(r'''{"title":"Sample wait check","base_wait_hours":72,"unit":"\u00b5g/L","rows":[{"wait_hours":"72","day_forecast_range":"Day 57: 1.15\u20131.47 \u00b5g/L","change":"0.00 / 0.00 \u00b5g/L","is_own_wait":true},{"wait_hours":"96","day_forecast_range":"Day 57: 1.18\u20131.52 \u00b5g/L","change":"+0.03 / +0.05 \u00b5g/L","is_own_wait":false},{"wait_hours":"144","day_forecast_range":"Day 57: 1.21\u20131.57 \u00b5g/L","change":"+0.06 / +0.11 \u00b5g/L","is_own_wait":false},{"wait_hours":"240","day_forecast_range":"Day 57: 1.21\u20131.60 \u00b5g/L","change":"+0.06 / +0.13 \u00b5g/L","is_own_wait":false},{"wait_hours":"2000","day_forecast_range":"Day 57: 0.514\u20130.872 \u00b5g/L","change":"-0.63 / -0.59 \u00b5g/L","is_own_wait":false}],"summary":"Sample wait check: 5 waits checked.","no_real_difference":false,"help":"The change column shows how far the low and high ends of the day forecast range move from the case's own wait, in \u00b5g/L. A shift under 0.05 \u00b5g/L at both ends makes no real difference to these numbers.","csv":"Sample wait (hours),Day forecast range,Change from own wait (low / high)\n72,Day 57: 1.15\u20131.47 \u00b5g/L,0.00 / 0.00 \u00b5g/L\n96,Day 57: 1.18\u20131.52 \u00b5g/L,+0.03 / +0.05 \u00b5g/L\n144,Day 57: 1.21\u20131.57 \u00b5g/L,+0.06 / +0.11 \u00b5g/L\n240,Day 57: 1.21\u20131.60 \u00b5g/L,+0.06 / +0.13 \u00b5g/L\n2000,Day 57: 0.514\u20130.872 \u00b5g/L,-0.63 / -0.59 \u00b5g/L\n"}''')
BEFORE_40 = json.loads(r'''{"title":"Sample wait check","base_wait_hours":72,"unit":"\u00b5g/L","rows":[{"wait_hours":"72","day_forecast_range":"Day 57: 2.26\u20133.32 \u00b5g/L","change":"0.00 / 0.00 \u00b5g/L","is_own_wait":true},{"wait_hours":"96","day_forecast_range":"Day 57: 2.41\u20133.64 \u00b5g/L","change":"+0.15 / +0.32 \u00b5g/L","is_own_wait":false},{"wait_hours":"144","day_forecast_range":"Day 57: 2.62\u20134.13 \u00b5g/L","change":"+0.36 / +0.81 \u00b5g/L","is_own_wait":false},{"wait_hours":"240","day_forecast_range":"Day 57: 2.86\u20134.80 \u00b5g/L","change":"+0.60 / +1.48 \u00b5g/L","is_own_wait":false},{"wait_hours":"2000","day_forecast_range":"Day 57: 2.40\u20136.47 \u00b5g/L","change":"+0.14 / +3.16 \u00b5g/L","is_own_wait":false}],"summary":"Sample wait check: 5 waits checked.","no_real_difference":false,"help":"The change column shows how far the low and high ends of the day forecast range move from the case's own wait, in \u00b5g/L. A shift under 0.05 \u00b5g/L at both ends makes no real difference to these numbers.","csv":"Sample wait (hours),Day forecast range,Change from own wait (low / high)\n72,Day 57: 2.26\u20133.32 \u00b5g/L,0.00 / 0.00 \u00b5g/L\n96,Day 57: 2.41\u20133.64 \u00b5g/L,+0.15 / +0.32 \u00b5g/L\n144,Day 57: 2.62\u20134.13 \u00b5g/L,+0.36 / +0.81 \u00b5g/L\n240,Day 57: 2.86\u20134.80 \u00b5g/L,+0.60 / +1.48 \u00b5g/L\n2000,Day 57: 2.40\u20136.47 \u00b5g/L,+0.14 / +3.16 \u00b5g/L\n"}''')


def make_csv(rows: int, extra_invalid: bool = False) -> str:
    lines = ["day,value,stagnation_hours"]
    big = rows > 6000
    for i in range(rows):
        if extra_invalid and i == 20001:
            lines.append("999.9,not-a-number,1")
        elif big:
            lines.append(f"{i * 0.015:.4f},{2.0 + (i % 17) * 0.03:.3f},0.2")
        else:
            lines.append(f"{i * 0.05:.4f},{2.0 + (i % 17) * 0.03:.3f},1")
    return "\n".join(lines) + "\n"


def make_case(rows: int, budget: int):
    obs = [dict(t_start=float(i), tau=1.0, value=round(2.0 + (i % 17) * 0.03, 3), dl=0.5, sampled=True)
           for i in range(rows)]
    return (dict(observations=obs, geometry="HDPE A 3/4in", budget=budget, objective="qoi_var", threshold=5,
                 forecast_stagnation_hours=72, forecast_day=57),
            {"flush_log_ok": False, "slow_path": False})


def _parse(text: str) -> dict:
    resp = client.post("/api/field/parse_csv", json={"text": text})
    assert resp.status_code == 200, resp.text
    return resp.json()


def test_small_wait_check_answers_match_before_word_for_word():
    inp7, opt7 = make_case(7, 3)
    got7 = CF.sample_wait_check("field", copy.deepcopy(inp7), opt7)
    assert got7 == BEFORE_7 and list(got7) == list(BEFORE_7)
    inp40, opt40 = make_case(40, 0)
    got40 = CF.sample_wait_check("field", copy.deepcopy(inp40), opt40)
    assert got40 == BEFORE_40 and list(got40) == list(BEFORE_40)
    for key in ("rows_used", "rows_in_file", "rows_line", "samples_line"):
        assert key not in got7 and key not in got40

    # Saved-case opening keeps its 40-row limit; only the wait check widens Field to 20,000.
    inp41, opt41 = make_case(41, 0)
    try:
        CF.validate_parts("field", inp41, opt41)
    except ValueError as exc:
        assert "1 to 40 rows" in str(exc)
    else:
        raise AssertionError("saved Field cases must keep the 40-row limit")


def test_wait_check_5000_20000_and_20001_rows_use_the_limit_and_say_so():
    d5 = _parse(make_csv(5000))
    assert d5["n_used"] == 5000 and d5["rows_in_file"] == 5000 and d5["truncated"] is False
    inputs = dict(observations=d5["observations"], geometry="HDPE A 3/4in", budget=0, objective="qoi_var",
                  threshold=5, forecast_stagnation_hours=72, forecast_day=d5["forecast_day"])
    opts = {"flush_log_ok": False, "slow_path": False}
    r5 = client.post("/api/sample-wait-check", json={
        "scenario": "field", "inputs": inputs, "options": opts,
        "rows_read": 5000, "rows_in_file": 5000, "truncated": False,
    })
    assert r5.status_code == 200, r5.text
    a5 = r5.json()
    assert a5["rows_used"] == 5000 and a5["rows_in_file"] == 5000 and a5["truncated"] is False
    assert a5["rows_line"] == "Sample wait check: 5,000 rows used."
    assert a5["samples_line"] == "Enough samples are already in hand."
    assert [r["wait_hours"] for r in a5["rows"]] == ["72", "96", "144", "240", "2000"]
    assert a5["rows"][0]["is_own_wait"] is True
    assert a5["rows"][0]["day_forecast_range"] == "Day 256: 45.5–45.7 µg/L"
    assert len(a5["csv"].splitlines()) == 6 and "limit" not in a5["csv"].lower()

    d20 = _parse(make_csv(20000))
    assert d20["n_used"] == 20000 and d20["rows_in_file"] == 20000 and d20["truncated"] is False
    inputs20 = dict(observations=d20["observations"], geometry="HDPE A 3/4in", budget=0, objective="qoi_var",
                    threshold=5, forecast_stagnation_hours=72, forecast_day=d20["forecast_day"])
    r20 = client.post("/api/sample-wait-check", json={
        "scenario": "field", "inputs": inputs20, "options": opts,
        "rows_read": 20000, "rows_in_file": 20000, "truncated": False,
    })
    assert r20.status_code == 200, r20.text
    a20 = r20.json()
    assert a20["rows_used"] == 20000 and a20["rows_in_file"] == 20000 and a20["truncated"] is False
    assert a20["rows_line"] == "Sample wait check: 20,000 rows used."
    assert a20["samples_line"] == "Enough samples are already in hand."
    assert [r["wait_hours"] for r in a20["rows"]] == ["72", "96", "144", "240", "2000"]
    assert a20["rows"][0]["is_own_wait"] is True
    assert a20["rows"][0]["day_forecast_range"].startswith("Day 306:")

    d6 = _parse(make_csv(20001, extra_invalid=True))
    assert d6["n_used"] == 20000 and d6["rows_in_file"] == 20001 and d6["truncated"] is True
    assert d6["observations"] == d20["observations"]
    inputs6 = dict(inputs20, observations=d6["observations"], forecast_day=d6["forecast_day"])
    r6 = client.post("/api/sample-wait-check", json={
        "scenario": "field", "inputs": inputs6, "options": opts,
        "rows_read": 20000, "rows_in_file": 20001, "truncated": True,
    })
    assert r6.status_code == 200, r6.text
    a6 = r6.json()
    assert a6["rows_used"] == 20000 and a6["rows_in_file"] == 20001 and a6["truncated"] is True
    assert a6["rows_line"] == "Sample wait check: the first 20,000 rows used; the file has 20,001 rows."
    assert "first 20,000 rows" in a6["rows_line"] and "20,001" in a6["rows_line"]
    assert a6["samples_line"] == "Enough samples are already in hand."
    assert a6["rows"] == a20["rows"] and a6["csv"] == a20["csv"]

    # 20,001 rows are refused before any row past the 20,000-row cut is read.
    too_many = list(d20["observations"]) + [dict(t_start=300.0, tau=1 / 24, value=2.0, dl=0.5, sampled=True)]
    bad = client.post("/api/sample-wait-check", json={
        "scenario": "field", "inputs": dict(inputs20, observations=too_many), "options": opts,
    })
    assert bad.status_code == 422
    assert "20001" in bad.json()["detail"] and "20,000" in bad.json()["detail"]

    # Methods note and print report both state how many rows the wait check used.
    state = dict(
        mode="field", units="ug/L", observations=d20["observations"], forecast_day=306.0,
        forecast_stagnation_hours=72, geometry=dict(name="HDPE A 3/4in", inner_radius_cm=1.028, wall_cm=0.308),
        qoi=dict(t_start=306.0, tau=3.0, stagnation_hours=72, threshold=5.0, p_exceed=0.0,
                 quantiles=dict(q05=45.5, q25=45.5, q50=45.6, q75=45.6, q95=45.7),
                 prior_quantiles=dict(q05=1.0, q25=1.0, q50=1.0, q75=1.0, q95=1.0)),
        diagnostics=dict(n_obs=20000, n_scenarios=27000, n_phys=300, n_conc=90, ensemble="300x90",
                         ess=1, ess_grid=1, best_chi2=1, chi2_threshold=1, mismatch=False, warnings=[],
                         sigma=0.15, plan_sigma=0.15, dl=0.5),
        plan=[], budget=0, strategies=[], objective="qoi_var", current_objective=0,
        answer_rests_on=dict(
            title="What this answer rests on",
            forecast_line="Median 45.6 µg/L, 90% range 45.5–45.7 µg/L (day-306 forecast; simulated).",
            options_used_line="Options on: none (this mode has no option switches).",
            options_blocked_line="", warnings_line="Warnings that matter most: none.",
            sensitivity=dict(status="done", line="Option check: ok.")),
    )
    note20 = S.methods_note_text(state, data_file="lab-20000.csv", rows_read=20000, read_seconds=0.8,
                                 rows_in_file=20000, truncated=False)
    assert "Sample wait check: 20,000 rows used." in note20
    assert "File check: 20,000 rows read in 0.8 s; 20,000 rows used." in note20
    note6 = S.methods_note_text(state, data_file="lab-20001.csv", rows_read=20000, read_seconds=0.8,
                                rows_in_file=20001, truncated=True)
    assert "Sample wait check: the first 20,000 rows used; the file has 20,001 rows." in note6
    assert "File check: file has 20,001 rows; the tool reads the first 20,000 rows in 0.8 s; 20,000 rows used." in note6
    page = RPT.print_report_html(state, generated="2026-12-22", build="abc1234",
                                 data_file="lab-20001.csv", rows_read=20000, read_seconds=0.8,
                                 rows_in_file=20001, truncated=True)
    assert "Sample wait check: the first 20,000 rows used; the file has 20,001 rows." in page
    page20 = RPT.print_report_html(state, generated="2026-12-22", build="abc1234",
                                   data_file="lab-20000.csv", rows_read=20000, read_seconds=0.8,
                                   rows_in_file=20000, truncated=False)
    assert "Sample wait check: 20,000 rows used." in page20


def test_wait_check_sparse_rows_say_cannot_say_yet_and_count_needed_samples():
    opts = {"flush_log_ok": False, "slow_path": False}
    # 42 rows: dense for days 0-40, then one 160-day gap (over the 60-day data-check gap rule).
    obs = [dict(t_start=float(i), tau=1 / 24, value=round(2.0 + (i % 17) * 0.03, 3), dl=0.5, sampled=True)
           for i in range(41)]
    obs.append(dict(t_start=200.0, tau=1 / 24, value=2.5, dl=0.5, sampled=True))
    sparse = dict(observations=obs, geometry="HDPE A 3/4in", budget=0, objective="qoi_var", threshold=5,
                  forecast_stagnation_hours=72, forecast_day=300)
    res = CF.sample_wait_check("field", sparse, opts)
    assert res["rows_used"] == 42
    assert res["samples_line"] == "The data cannot say yet."
    assert "cannot say yet" in res["samples_line"]
    assert "rows_line" in res and "42 rows used" in res["rows_line"]

    # 50 rows over days 0-49 but only 2 sampled: a count can be given (6 - 2).
    obs2 = [dict(t_start=float(i), tau=1 / 24, value=(2.0 if i < 2 else None), dl=0.5, sampled=(i < 2))
            for i in range(50)]
    few = dict(observations=obs2, geometry="HDPE A 3/4in", budget=0, objective="qoi_var", threshold=5,
               forecast_stagnation_hours=72, forecast_day=53)
    res2 = CF.sample_wait_check("field", few, opts)
    assert res2["rows_used"] == 50
    assert res2["samples_line"] == "4 more samples are needed."
    assert "Enough samples" in CF.wait_check_samples_line(
        [dict(t_start=float(i), tau=1 / 24, value=2.0, dl=0.5, sampled=True) for i in range(50)])


def test_wait_check_working_line_cancel_keeps_last_result_and_answer():
    script = f"""
const m = await import({json.dumps(WAIT_JS.as_uri())});
const check = (ok, msg) => {{ if (!ok) throw new Error(msg); }};
class El {{
  constructor(id) {{
    this.id = id; this.hidden = false; this.textContent = ""; this.onclick = null;
    this.focused = false;
  }}
  focus() {{ this.focused = true; }}
}}
let els = {{}};
let html = "";
const doc = {{ activeElement: null, getElementById: (id) => (id === "rerun" ? {{ focus() {{ this.focused = true; }}, focused: false }} : null) }};
const host = {{
  listeners: {{}},
  ownerDocument: doc,
  addEventListener(t, fn) {{ (this.listeners[t] ||= []).push(fn); }},
  fire(t, e) {{ for (const fn of this.listeners[t] || []) fn(e); }},
  querySelector(sel) {{ return els[sel] || null; }},
}};
Object.defineProperty(host, "innerHTML", {{
  get() {{ return html; }},
  set(v) {{
    html = String(v);
    els = {{}};
    for (const id of ["wait-check-working", "wait-check-cancel", "wait-check-cancelled", "wait-check-download"]) {{
      if (html.includes('id="' + id + '"')) {{
        const el = new El(id);
        el.hidden = html.includes('id="' + id + '"') && html.split('id="' + id + '"')[1].split(">")[0].includes("hidden");
        els["#" + id] = el;
      }}
    }}
  }},
}});
let now = 0; let nextId = 1; const intervals = new Map();
const setIntervalFn = (fn, ms) => {{ const id = nextId++; intervals.set(id, {{ fn, ms }}); return id; }};
const clearIntervalFn = (id) => {{ intervals.delete(id); }};
const advance = (ms) => {{ now += ms; for (const item of [...intervals.values()]) item.fn(); }};
const replyA = {{ summary: "Sample wait check: 5 waits checked.", help: "Help A.",
  rows: [{{ wait_hours: "72", day_forecast_range: "Day 57: 1.15–1.47 µg/L", change: "0.00 / 0.00 µg/L", is_own_wait: true }}],
  csv: "Sample wait (hours),Day forecast range,Change from own wait (low / high)\\n72,Day 57: 1.15–1.47 µg/L,0.00 / 0.00 µg/L\\n" }};
const replyB = {{ summary: "Sample wait check: 5 waits checked.", help: "Help B.",
  rows_line: "Sample wait check: 20,000 rows used.", samples_line: "Enough samples are already in hand.",
  rows: [{{ wait_hours: "72", day_forecast_range: "Day 256: 45.5–45.7 µg/L", change: "0.00 / 0.00 µg/L", is_own_wait: true }}],
  csv: "Sample wait (hours),Day forecast range,Change from own wait (low / high)\\n72,Day 256: 45.5–45.7 µg/L,0.00 / 0.00 µg/L\\n" }};
const calls = []; const announced = []; const saved = [];
let pendingResolve = null; let lastSignal = null; let aborted = false;
let mode = "A";
const api = m.wireSampleWaitCheck({{
  host, getSource: () => ({{ payload: {{ scenario: "field", inputs: {{ budget: mode === "A" ? 0 : mode === "B" ? 1 : 2 }} }} }}),
  announce: (line) => announced.push(line),
  notify: (line, err) => saved.push([line, err]),
  saveCsv: (csv) => saved.push(["csv", csv]),
  now: () => now, setIntervalFn, clearIntervalFn,
  requestCheck: (payload, opts) => {{
    calls.push(payload);
    if (mode === "A") return Promise.resolve(replyA);
    lastSignal = opts && opts.signal;
    aborted = false;
    if (lastSignal) lastSignal.addEventListener("abort", () => {{ aborted = true; }});
    return new Promise((resolve, reject) => {{
      pendingResolve = resolve;
      if (opts && opts.signal) opts.signal.addEventListener("abort", () => reject(new Error("aborted")));
    }});
  }},
}});
const a = await api.refresh();
check(a.rows.length === 1 && calls.length === 1, "A loaded");
check(api.rows()[0].day_forecast_range === "Day 57: 1.15–1.47 µg/L", "A row stored");
check(announced.length === 1 && announced[0] === replyA.summary, "A announced once");

const tick = () => new Promise((r) => setTimeout(r, 0));

// Slow check: working line and CANCEL appear only after 1 s, with the same wording as a run.
mode = "B";
const pending = api.refresh();
await tick();
check(calls.length === 2, "B request started");
check(host.innerHTML.includes("Checking longer waits..."), "loading line");
const working = els["#wait-check-working"], cancelBtn = els["#wait-check-cancel"];
check(!!working && !!cancelBtn && working.hidden && cancelBtn.hidden, "status hidden at start");
check(working.textContent === "", "no working text before 1 s");
advance(800);
check(working.hidden && cancelBtn.hidden, "no working line before 1 s");
advance(200);
check(!working.hidden && !cancelBtn.hidden, "working and CANCEL at 1 s");
check(working.textContent === "Working. 1 s.", "working line 1 s: " + working.textContent);
advance(1000);
check(working.textContent === "Working. 2 s.", "working line 2 s: " + working.textContent);
check(announced.length === 1, "no announcements while working");

// CANCEL aborts the request and leaves the last good wait answer in place.
doc.activeElement = cancelBtn;
cancelBtn.onclick();
check(aborted === true, "signal aborted on CANCEL");
check(await pending === null, "cancelled request resolves null");
check(api.rows().length === 1 && api.rows()[0].day_forecast_range === "Day 57: 1.15–1.47 µg/L", "last answer rows kept");
check(api.csv() === replyA.csv, "last answer CSV kept");
check(host.innerHTML.includes(replyA.summary) && host.innerHTML.includes("Run cancelled."), "last answer and cancel line shown");
check(announced.length === 2 && announced[1] === "Run cancelled.", "one cancel announcement");
const download = els["#wait-check-download"];
check(!!download && download.focused === true, "focus returns to download when available");

// Retry starts a fresh request; a long answer shows row count and samples line and announces them together.
mode = "B";
const retry = api.refresh();
await tick();
check(calls.length === 3, "retry request started");
check(!!pendingResolve, "retry pending");
pendingResolve(replyB);
const b = await retry;
check(b && b.rows_line === "Sample wait check: 20,000 rows used.", "long answer returned");
check(host.innerHTML.includes("20,000 rows used") && host.innerHTML.includes("Enough samples are already in hand."), "long lines rendered");
check(host.innerHTML.includes("id=\\"wait-check-rows\\"") && host.innerHTML.includes("id=\\"wait-check-samples\\""), "long lines have ids");
check(announced.length === 3 && announced[2].includes("20,000 rows used") &&
  announced[2].includes("Enough samples are already in hand."), "long announcement includes row and samples lines");
check(intervals.size === 0, "timer cleared after finish");

// Cancel with no earlier answer leaves no answer and shows the cancel line.
api.clear();
mode = "C";
const p3 = api.refresh();
await tick();
check(host.innerHTML.includes("Checking longer waits..."), "fresh loading");
advance(1000);
els["#wait-check-cancel"].onclick();
await p3;
check(api.rows().length === 0 && host.innerHTML.includes("Run cancelled."), "no answer after cancel without prior");
check(!host.innerHTML.includes("wait-check-table"), "no invented table");
console.log("wait check status checks passed");
"""
    proc = subprocess.run(["node", "--input-type=module", "--eval", script], cwd=ROOT, capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    assert "wait check status checks passed" in proc.stdout
