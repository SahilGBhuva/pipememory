"""Saved-setup checks: read, write, invalid field skipped, no results stored."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HELPER = ROOT / "web" / "js" / "setup_store.js"


def test_saved_setup_read_write_keeps_invalid_field_out_and_stores_no_results():
    html = (ROOT / "web" / "app.html").read_text(encoding="utf-8")
    assert 'id="live-status"' in html
    js = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")
    helper = HELPER.read_text(encoding="utf-8")
    assert 'from "./setup_store.js"' in js
    assert "maybeSaveCustomSetup" in js and "S.caseBuild" in js
    assert 'Form filled from your last setup' in helper and 'Start fresh. Form reset to its starting values.' in helper
    assert 'id="cu-start-fresh"' in js and ">Start fresh</button>" in js
    assert 'announce(SETUP_RESTORED_TEXT)' in js and 'announce(SETUP_START_FRESH_TEXT)' in js
    assert "readSavedSetup" in js and "writeSavedSetup" in js and "clearSavedSetup" in js

    script = f"""
const m = await import({json.dumps(HELPER.as_uri())});
const check = (ok, msg) => {{ if (!ok) throw new Error(msg); }};
class MemoryStorage {{
  constructor() {{ this.data = new Map(); }}
  getItem(k) {{ return this.data.has(k) ? this.data.get(k) : null; }}
  setItem(k, v) {{ this.data.set(k, String(v)); }}
  removeItem(k) {{ this.data.delete(k); }}
}}
const limits = {{ inner_radius_cm: [0.3, 3.0], wall_cm: [0.1, 1.0], forecast_day: [1, 365], forecast_stagnation_hours: [1, 2000] }};
const materials = ["HDPE", "PEX"];
const C = {{
  material: "PEX", ra: "1.05", wall: "0.24", forecastDay: "90", waitHours: "120", budget: "4",
  wallUnc: true, sigmaEst: false, largeEns: true, flowUnc: false, flowRamp: false, wideRange: false,
  units: "mg/L", objective: "eig", threshold: 1, flushLogOk: true, notes: ["from a file"],
  obs: [
    {{ t_start: "0", hours: "24", sampled: true, result: "12.5", dl: "0.5", source: "user" }},
    {{ t_start: "10", hours: "72", sampled: false, result: "", dl: "" }},
  ],
}};
const storage = new MemoryStorage();
const saved = m.writeSavedSetup(storage, C, limits, materials);
check(saved && saved.version === 1, "setup must be saved");
const raw = storage.getItem(m.SETUP_KEY);
const parsed = JSON.parse(raw);
check(Object.keys(parsed).sort().join(",") === "budget,forecastDay,options,pipeSize,sampleDays,version,waitHours", "top-level keys");
check(Object.keys(parsed.pipeSize).sort().join(",") === "innerRadiusCm,material,wallCm", "pipe size keys");
check(Object.keys(parsed.sampleDays[0]).sort().join(",") === "flushDay,sampled,standHours", "sample day keys");
check(Object.keys(parsed.options).sort().join(",") === "flowRamp,flowUnc,largeEns,sigmaEst,wallUnc,wideRange", "option keys");
for (const leaked of ["result", "dl", "12.5", "from a file", "notes", "units", "threshold", "objective"]) {{
  check(!raw.includes(leaked), "stored setup must not contain " + leaked);
}}
const read = m.readSavedSetup(storage, limits, materials);
check(read.pipeSize.material === "PEX" && read.pipeSize.innerRadiusCm === "1.05" && read.pipeSize.wallCm === "0.24", "pipe read");
check(read.sampleDays.length === 2 && read.sampleDays[0].flushDay === "0" && read.sampleDays[0].standHours === "24", "sample day read");
check(read.sampleDays[1].sampled === false, "sampled flag read");
check(read.budget === "4" && read.forecastDay === "90" && read.waitHours === "120", "budget and days read");
check(read.options.wallUnc === true && read.options.largeEns === true && read.options.sigmaEst === false, "options read");

const before = storage.getItem(m.SETUP_KEY);
check(m.writeSavedSetup(storage, {{ ...C, wall: "9" }}, limits, materials) === null, "invalid wall must be skipped");
check(storage.getItem(m.SETUP_KEY) === before, "invalid wall must not change the saved setup");
check(m.writeSavedSetup(storage, {{ ...C, budget: "11" }}, limits, materials) === null, "invalid budget must be skipped");
check(m.writeSavedSetup(storage, {{ ...C, obs: [
  {{ t_start: "0", hours: "72", sampled: true }},
  {{ t_start: "1", hours: "24", sampled: true }},
] }}, limits, materials) === null, "overlapping sample days must be skipped");
check(storage.getItem(m.SETUP_KEY) === before, "invalid fields must not overwrite the saved setup");
const empty = new MemoryStorage();
check(m.writeSavedSetup(empty, {{ ...C, ra: "0.1" }}, limits, materials) === null, "invalid first write must be skipped");
check(empty.getItem(m.SETUP_KEY) === null, "invalid first write must not store anything");
check(m.readSavedSetup(empty, limits, materials) === null, "missing setup must read as null");
const corrupt = new MemoryStorage();
corrupt.setItem(m.SETUP_KEY, "{{not json");
check(m.readSavedSetup(corrupt, limits, materials) === null, "corrupt setup must read as null");

const ramp = m.setupFromCustom({{ ...C, flowUnc: true, flowRamp: true }}, limits, materials);
check(ramp.options.flowRamp === true && ramp.options.flowUnc === false, "ramp must override flowing use");
check(m.clearSavedSetup(storage) === true && storage.getItem(m.SETUP_KEY) === null, "clear must remove the setup");
console.log("saved setup checks passed");
"""
    proc = subprocess.run(
        ["node", "--input-type=module", "--eval", script],
        cwd=ROOT, capture_output=True, text=True,
    )
    assert proc.returncode == 0, proc.stderr
    assert "saved setup checks passed" in proc.stdout
