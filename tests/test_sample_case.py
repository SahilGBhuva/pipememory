"""Try a sample case: start-state and Help buttons, built-in sample, normal run, SAMPLE CASE note, saved cases, Reset."""
from __future__ import annotations

import copy
import json
import re
import subprocess
from functools import lru_cache
from pathlib import Path

from fastapi.testclient import TestClient

import app as A
from webapp import selfcheck as SC

ROOT = Path(__file__).resolve().parents[1]
SAMPLE_JS = ROOT / "web" / "js" / "sample_case.js"
SETUP_JS = ROOT / "web" / "js" / "setup_store.js"
client = TestClient(A.app)


def _node(script: str) -> str:
    proc = subprocess.run(["node", "--input-type=module", "--eval", script], cwd=ROOT, capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    return proc.stdout


def _sample_module_data() -> dict:
    script = (
        f"const m = await import({json.dumps(SAMPLE_JS.as_uri())});"
        "console.log(JSON.stringify({fields: m.sampleFields(), tag: m.SAMPLE_TAG, note: m.SAMPLE_NOTE_TEXT,"
        " reset: m.SAMPLE_RESET_TEXT, case: m.SAMPLE_CASE}));"
    )
    return json.loads(_node(script))


def _request_from_form(fields: dict) -> dict:
    """Build the request the app builds from the filled Custom form (buildCustomRequest)."""
    observations = []
    for o in fields["obs"]:
        if o["sampled"] is False:
            observations.append(dict(t_start=float(o["t_start"]), tau=float(o["hours"]) / 24.0, value=None,
                                     dl=None, sampled=False, source="user"))
        else:
            value = None if o["result"] in ("", None) else float(o["result"])
            observations.append(dict(t_start=float(o["t_start"]), tau=float(o["hours"]) / 24.0, value=value,
                                     dl=float(o["dl"]), sampled=True, source="user"))
    return dict(
        observations=observations, budget=int(fields["budget"]), objective=fields["objective"],
        threshold=float(fields["threshold"]), units=fields["units"], material=fields["material"],
        inner_radius_cm=float(fields["ra"]), wall_cm=float(fields["wall"]),
        forecast_day=float(fields["forecastDay"]), forecast_stagnation_hours=int(fields["waitHours"]),
        flush_log_confirmed=bool(fields["flushLogOk"]), wall_uncertain=False, adaptive_sigma=False,
        large_ensemble=False, flow_uncertain=False, flow_ramp=False,
        defer_wall_check=True, defer_sensitivity=True, slow_path=False,
    )


@lru_cache(maxsize=1)
def _sample_result() -> dict:
    body = _request_from_form(_sample_module_data()["fields"])
    response = client.post("/api/custom/analyze", json=body)
    assert response.status_code == 200, response.text
    return response.json()


def test_sample_buttons_on_start_state_and_in_help_are_local():
    html = client.get("/app").text
    assert html.count('id="live-status"') == 1
    help_match = re.search(r'<dialog[^>]*id="help-dlg".*?</dialog>', html, re.S)
    assert help_match, "Help panel is missing"
    help_html = help_match.group(0)
    assert 'id="help-sample"' in help_html
    assert ">Try a sample case</button>" in help_html
    assert 'id="help-sample"' in help_html and help_html.index('id="help-sample"') < help_html.index('class="help-steps"')
    assert not re.search(r"https?://", help_html)

    js = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")
    mod = SAMPLE_JS.read_text(encoding="utf-8")
    css = (ROOT / "web" / "css" / "app.css").read_text(encoding="utf-8")

    # Start-state button sits in the Custom "How to start" box before the other example buttons.
    assert 'id="cu-sample"' in js and ">Try a sample case</button>" in js
    assert js.index('id="cu-sample"') < js.index('id="cu-example"') < js.index('id="cu-epa2b"')
    assert 'class="cu-start"' in js
    assert js.index('class="cu-start"') < js.index('id="cu-sample"')

    # Both buttons run the same sample flow, which uses the normal run path (same checks and API call).
    assert 'from "./sample_case.js"' in js
    assert '$("#cu-sample").onclick = trySampleCase;' in js
    assert '$("#help-sample")?.addEventListener("click"' in js
    assert "trySampleCase();" in js
    assert '${C.sample ? sampleNoteHtml(esc) : ""}' in js
    assert 'id="cu-result-panel"' in js and 'aria-labelledby="cu-result-h"' in js
    assert '<h3 class="sr-only" id="cu-result-h">Analysis result</h3>' in js
    assert js.index('${C.sample ? sampleNoteHtml(esc) : ""}') < js.index('id="cu-result-panel"') < js.index('<div id="cu-status"></div>')
    assert "if (!shouldSaveSetup({ mode: S.mode, caseBuild: S.caseBuild, sample: S.custom.sample })) return null;" in js
    assert "run: () => runCustom()," in js

    try_start = js.index("async function trySampleCase()")
    try_body = js[try_start:js.index("function resetSampleCase()", try_start)]
    assert "/api/custom/analyze" not in try_body and "writeSavedSetup" not in try_body
    assert "clearSavedSetup" not in try_body and "downloadCase" not in try_body

    reset_start = js.index("function resetSampleCase()")
    reset_body = js[reset_start:js.index("async function loadCustomExample()", reset_start)]
    assert "resetCustomFields(C)" in reset_body and "renderCh2(); renderEmptyCustom();" in reset_body
    assert "clearSavedSetup" not in reset_body and "writeSavedSetup" not in reset_body and "downloadCase" not in reset_body
    assert "announce(SAMPLE_RESET_TEXT)" in reset_body

    run_start = js.index("async function runCustom(")
    run_body = js[run_start:try_start]
    assert run_body.index("customProblems()") < run_body.index('api("/api/custom/analyze"')

    # Module stays local and has no dependency; the note carries the tag and a Reset button.
    assert not re.search(r"https?://", mod)
    assert not re.search(r"(?m)^\s*import\s", mod)
    assert 'export const SAMPLE_TAG = "SAMPLE CASE";' in mod
    assert 'role="region" aria-labelledby="${SAMPLE_NOTE_HEADING_ID}"' in mod
    assert '<h3 class="cu-sample-tag" id="${SAMPLE_NOTE_HEADING_ID}">${SAMPLE_TAG}</h3>' in mod
    assert 'id="cu-sample-reset"' in mod and ">Reset</button>" in mod
    for cls in (".cu-sample-note", ".cu-sample-tag", ".help-try"):
        assert cls in css, cls
    assert not re.search(r"https?://|url\([\"']?//", css)


def test_sample_case_is_builtin_marked_sample_and_passes_the_same_input_rules():
    data = _sample_module_data()
    fields = data["fields"]
    assert data["tag"] == "SAMPLE CASE"
    assert "not real measurements" in data["note"] and "Save case" in data["note"]
    assert "cleared" in data["reset"]

    # Same measured pipe as the EPA geometry preset; same placeholder rows as the local CSV template.
    meta = client.get("/api/meta").json()
    assert [float(fields["ra"]), float(fields["wall"])] == meta["geometry_presets"]["HDPE A 3/4in"]
    limits = meta["custom"]["limits"]
    for key, field in (("inner_radius_cm", "ra"), ("wall_cm", "wall")):
        lo, hi = limits[key]
        assert lo <= float(fields[field]) <= hi, (field, fields[field])
    assert limits["forecast_day"][0] <= float(fields["forecastDay"]) <= limits["forecast_day"][1]
    assert limits["forecast_stagnation_hours"][0] <= float(fields["waitHours"]) <= limits["forecast_stagnation_hours"][1]
    assert fields["flushLogOk"] is True
    template = client.get("/api/custom/template.csv").text
    for row in ("0,72,12.5,0.5,yes", "4,24,6.0,0.5,yes", "6,24,,,no", "8,72,9.0,0.5,yes"):
        assert row in template, row
    assert [(o["t_start"], o["hours"], o["sampled"]) for o in fields["obs"]] == [
        ("0", "72", True), ("4", "24", True), ("6", "24", False), ("8", "72", True)]

    # The sample runs through the normal API and lands on the stored /selfcheck custom_example answer.
    result = _sample_result()
    assert result["mode"] == "custom"
    q = result["qoi"]["quantiles"]
    assert 0 < q["q05"] < q["q50"] < q["q95"]
    ref = SC.REFERENCE_VALUES["custom_example"]
    assert abs(q["q50"] - ref["reference"]) <= ref["reference"] * ref["tolerance_pct"] / 100.0
    assert len(result["plan"]) == 3 and all(p["t_start"] + p["tau"] <= result["qoi"]["t_start"] for p in result["plan"])
    assert isinstance(result["diagnostics"]["mismatch"], bool)

    # Same bad-input rules as any other case: edited bad values are refused by the same endpoint.
    bad_wall = dict(_request_from_form(fields), wall_cm=9.0)
    refused = client.post("/api/custom/analyze", json=bad_wall)
    assert refused.status_code == 422
    assert "wall" in refused.json()["detail"].lower()
    unconfirmed = dict(_request_from_form(fields), flush_log_confirmed=False)
    refused = client.post("/api/custom/analyze", json=unconfirmed)
    assert refused.status_code == 422
    assert "confirm" in refused.json()["detail"].lower()
    overlap_rows = copy.deepcopy(_request_from_form(fields)["observations"])
    overlap_rows[1]["t_start"] = 1.0
    refused = client.post("/api/custom/analyze", json=dict(_request_from_form(fields), observations=overlap_rows))
    assert refused.status_code == 422
    assert "overlap" in refused.json()["detail"].lower()


def test_sample_fills_form_shows_result_and_note_keeps_saved_cases_and_reset_clears():
    result = _sample_result()
    script = r"""
const sample = await import(__SAMPLE_URI__);
const store = await import(__SETUP_URI__);
const check = (ok, msg) => { if (!ok) throw new Error(msg); };
const result = __RESULT__;
class MemoryStorage {
  constructor() { this.data = new Map(); }
  getItem(k) { return this.data.has(k) ? this.data.get(k) : null; }
  setItem(k, v) { this.data.set(k, String(v)); }
  removeItem(k) { this.data.delete(k); }
}
const limits = { inner_radius_cm: [0.3, 3.0], wall_cm: [0.1, 1.0], forecast_day: [1, 365],
  forecast_stagnation_hours: [1, 2000], budget: [0, 10] };
const materials = ["HDPE", "PEX"];

// A saved case setup on this device must stay unchanged by the sample.
const storage = new MemoryStorage();
const savedCase = { material: "PEX", ra: "1.05", wall: "0.24", forecastDay: "90", waitHours: "120", budget: "4",
  wallUnc: false, sigmaEst: false, largeEns: true, flowUnc: false, flowRamp: false, wideRange: false,
  obs: [{ t_start: "4", hours: "48", sampled: true }] };
check(store.writeSavedSetup(storage, savedCase, limits, materials), "saved setup must exist first");
const savedRaw = storage.getItem(store.SETUP_KEY);

// Existing Custom state with old values and an old result.
const C = { material: "PEX", ra: "9", wall: "0.2", forecastDay: "30", waitHours: "24", budget: "0",
  objective: "eig", threshold: 1, units: "mg/L", flushLogOk: false, wallUnc: true, sigmaEst: true,
  largeEns: true, flowUnc: true, flowRamp: false, wideRange: false, sample: false,
  obs: [{ t_start: "0", hours: "24", sampled: true, result: "1", dl: "1" }],
  res: { old: true }, stale: true, err: "old", notes: ["old"], wallCheckSeq: 3 };
const status = { innerHTML: "" };
const esc = (v) => String(v).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const steps = [];

// Press Try a sample case: switch to Custom, fill the form, run the normal analysis path.
const ok = await sample.startSampleCase({
  C,
  replaceRows: () => { steps.push("replace"); return true; },
  switchToCustom: async () => { steps.push("switch"); },
  showFilled: () => { steps.push("filled"); },
  run: async () => {
    steps.push("run");
    check(C.sample === true, "sample flag must be set before the normal run");
    check(C.res === null && C.stale === false && C.err === null && C.notes.length === 0, "old result must be cleared");
    C.res = result;
    const q = result.qoi.quantiles;
    // What the result panel renders after the run: the SAMPLE CASE note, then the normal result.
    status.innerHTML = sample.sampleNoteHtml(esc) +
      `<div class="callout ok cu-result">Day-${result.qoi.t_start} first-draw forecast: ${q.q05}–${q.q95} µg/L (90% interval, simulated).</div>`;
    return true;
  },
});
check(ok === true, "the sample flow must finish");
check(JSON.stringify(steps) === JSON.stringify(["replace", "switch", "filled", "run"]), "order: " + JSON.stringify(steps));

// The form is filled with the built-in sample values and four rows.
check(C.material === "HDPE" && C.units === "ug/L", "pipe material and units");
check(C.ra === "1.028" && C.wall === "0.308", "measured pipe size: " + C.ra + "/" + C.wall);
check(C.forecastDay === "57" && C.waitHours === "72" && C.budget === "3", "forecast day, wait and budget");
check(C.objective === "qoi_var" && C.threshold === 5 && C.flushLogOk === true, "focus, threshold and confirmation");
check(C.wallUnc === false && C.sigmaEst === false && C.largeEns === false && C.flowUnc === false && C.flowRamp === false,
  "option switches must be off");
check(C.obs.length === 4, "four rows");
const rows = C.obs.map((o) => [o.t_start, o.hours, o.sampled, o.result, o.dl].join("|"));
check(rows.join(",") === "0|72|true|12.5|0.5,4|24|true|6.0|0.5,6|24|false||,8|72|true|9.0|0.5", "rows: " + rows.join(","));
check(C.obs.every((o) => o.source === "sample"), "row source");

// The result panel shows the normal result and one short SAMPLE CASE note.
const q = result.qoi.quantiles;
check(status.innerHTML.includes('class="cu-sample-note"'), "note element");
check(status.innerHTML.includes('id="cu-sample-note" role="region" aria-labelledby="cu-sample-heading"'), "note group");
check(status.innerHTML.includes('<h3 class="cu-sample-tag" id="cu-sample-heading">SAMPLE CASE</h3>'), "SAMPLE CASE heading");
check(status.innerHTML.includes(sample.SAMPLE_NOTE_TEXT), "note text");
check(status.innerHTML.includes('id="cu-sample-reset"') && status.innerHTML.includes(">Reset</button>"), "Reset button");
check(status.innerHTML.includes(`Day-${result.qoi.t_start} first-draw forecast: ${q.q05}–${q.q95} µg/L`), "normal result");
check(status.innerHTML.indexOf("SAMPLE CASE") < status.innerHTML.indexOf("first-draw forecast"), "note sits above the result");
check(!/https?:/.test(status.innerHTML), "note must be local");

// Saved cases stay unchanged: the sample never auto-saves, and the edit path is guarded too.
check(sample.shouldSaveSetup({ mode: "custom", caseBuild: null, sample: C.sample }) === false,
  "the sample must not write the saved setup");
if (sample.shouldSaveSetup({ mode: "custom", caseBuild: null, sample: C.sample })) store.writeSavedSetup(storage, C, limits, materials);
check(storage.getItem(store.SETUP_KEY) === savedRaw, "saved setup unchanged after the sample");
check(sample.shouldSaveSetup({ mode: "custom", caseBuild: null, sample: false }) === true, "normal Custom case still saves");
check(sample.shouldSaveSetup({ mode: "custom", caseBuild: { saved: "abc1234" }, sample: false }) === false,
  "an opened case still skips auto-save");
check(sample.shouldSaveSetup({ mode: "epa", caseBuild: null, sample: false }) === false, "other mode skips auto-save");

// The sample can be edited like any case (fields are plain editable state, no shared copies).
C.obs[0].result = "20";
C.wall = "0.32";
check(C.obs[0].result === "20" && C.wall === "0.32", "sample fields are editable");
check(sample.SAMPLE_CASE.obs[0].result === "12.5" && sample.SAMPLE_CASE.wall === "0.308", "built-in sample must not change");
if (sample.shouldSaveSetup({ mode: "custom", caseBuild: null, sample: C.sample })) store.writeSavedSetup(storage, C, limits, materials);
check(storage.getItem(store.SETUP_KEY) === savedRaw, "saved setup unchanged after editing the sample");

// Reset clears the form, rows, result and note; the saved case is still unchanged.
sample.resetCustomFields(C);
status.innerHTML = C.sample ? sample.sampleNoteHtml(esc) : "";
check(C.obs.length === 0, "Reset must clear the rows");
check(C.ra === "" && C.wall === "" && C.material === "HDPE" && C.units === "ug/L", "Reset must clear the pipe fields");
check(C.forecastDay === 57 && C.waitHours === "72" && C.budget === 3 && C.objective === "qoi_var" && C.threshold === 5,
  "Reset must restore starting values");
check(C.flushLogOk === false && C.wallUnc === false && C.sigmaEst === false && C.largeEns === false &&
  C.flowUnc === false && C.flowRamp === false, "Reset must clear confirmation and switches");
check(C.res === null && C.stale === false && C.err === null && C.sample === false && C.notes.length === 0,
  "Reset must clear the result and the sample flag");
check(status.innerHTML === "", "the SAMPLE CASE note must be gone after Reset");
check(storage.getItem(store.SETUP_KEY) === savedRaw, "saved setup unchanged after Reset");

// Cancelling the replace question leaves the form as it was and does not run.
const guarded = { obs: [{ t_start: "0", hours: "24", sampled: true, result: "1", dl: "1" }], sample: false };
let ranCancel = false;
const cancelled = await sample.startSampleCase({
  C: guarded, replaceRows: () => false,
  run: async () => { ranCancel = true; return true; },
});
check(cancelled === false && !ranCancel && guarded.obs.length === 1 && !guarded.sample, "cancel keeps the form");
console.log("sample case checks passed");
"""
    script = (script.replace("__SAMPLE_URI__", json.dumps(SAMPLE_JS.as_uri()))
              .replace("__SETUP_URI__", json.dumps(SETUP_JS.as_uri()))
              .replace("__RESULT__", json.dumps(result)))
    out = _node(script)
    assert "sample case checks passed" in out
