"""Detection limit units: enter the Field limit in µg/L or mg/L, model and data stay in µg/L.

The output guards compare numbers with a 1e-9 relative tolerance instead of a
word-for-word hash, because numpy and scipy (and Python) versions change the
last digits of the computed output. The words are still compared exactly, so a
wording change fails. The recorded numbers live in tests/golden_*.json and are
re-made with scripts/record_golden.py.
"""
from __future__ import annotations

import copy
import json
import re
import subprocess
from pathlib import Path

from fastapi.testclient import TestClient

import app as A
from webapp import casefile as CF
from webapp import report as RPT
from webapp import service as S

ROOT = Path(__file__).resolve().parents[1]
APP_JS = ROOT / "web" / "js" / "app.js"
FIELD_JS = ROOT / "web" / "js" / "field_file.js"
METHODS_JS = ROOT / "web" / "js" / "methods_note.js"
REPORT_FILE_JS = ROOT / "web" / "js" / "report_file.js"
LIMITS_JS = ROOT / "web" / "js" / "limits.js"
CSS = ROOT / "web" / "css" / "app.css"
CHANGELOG = ROOT / "CHANGELOG.md"
client = TestClient(A.app)

ROWS_CSV = "day,value\n0,1.5\n4,2.5\n8,3.5\n12,4.5\n16,5.5\n20,6.5\n24,7.5\n"
NOTE_UG_BEFORE = (
    "PIPEMEMORY version 0.3. Data source: Field scenario; default rows are simulated unless you entered them "
    "(not verified); no data file. Number of points: 7. Sample wait check: 7 rows used. Sample wait: 72 hours. "
    "Range check: ranges from the same file with one setting changed. Forecast day: day 57. Settings on: none (this mode has no option switches). "
    "Day-57 forecast range: 0.000308–3.02 µg/L (90% range, simulated model output)."
)
# Hashes taken from the code before this change for the same 7-row case with 50 µg/L.
QUANTILES_BEFORE = {"q05": 0.0003079, "q25": 0.002915, "q50": 0.03338, "q75": 0.3845, "q95": 3.019}
PLAN_BEFORE = [(27.0, 3.0), (51.0, 3.0), (48.0, 3.0)]
LIMIT_NOTE = "Data is in µg/L. The limit can be entered in mg/L."


def _node(script: str, payload=None) -> str:
    proc = subprocess.run(
        ["node", "--input-type=module", "--eval", script], cwd=ROOT,
        input=json.dumps(payload or {}), capture_output=True, text=True,
    )
    assert proc.returncode == 0, proc.stderr
    return proc.stdout


def _obs_ug(dl=50.0):
    obs = copy.deepcopy(S.parse_field_csv(ROWS_CSV)["observations"])
    for o in obs:
        o["dl"] = dl
    return obs


def _field_body(dl=50.0):
    return dict(observations=_obs_ug(dl), budget=3, objective="qoi_var", threshold=5,
                geometry="HDPE A 3/4in", forecast_stagnation_hours=72, forecast_day=57)


def _run(obs=None):
    body = _field_body()
    if obs is not None:
        body["observations"] = obs
    return S.field_analyze(body["observations"], budget=body["budget"], objective=body["objective"],
                           threshold=body["threshold"], geometry=body["geometry"],
                           forecast_stagnation_hours=body["forecast_stagnation_hours"],
                           forecast_day=body["forecast_day"])


def _js_unit(raw: str, unit: str) -> float:
    """Same conversion as app.js fieldLimitToUg: 1 mg/L = 1000 µg/L, rounded to 12 digits."""
    factor = 1000.0 if unit == "mg/L" else 1.0
    return float(f"{float(raw) * factor:.12g}")


NUM_RE = re.compile(r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?")


def _assert_text_close(expected: str, actual: str, path: str = "") -> None:
    exp_parts = re.split(r"(" + NUM_RE.pattern + r")", expected)
    act_parts = re.split(r"(" + NUM_RE.pattern + r")", actual)
    if len(exp_parts) != len(act_parts):
        raise AssertionError(f"{path}: text structure changed")
    for i, (a, b) in enumerate(zip(exp_parts, act_parts)):
        if NUM_RE.fullmatch(a) and NUM_RE.fullmatch(b):
            fa, fb = float(a), float(b)
            if abs(fa - fb) > 1e-9 * max(1.0, abs(fa)):
                raise AssertionError(f"{path}: number changed: expected {a}, got {b}")
        elif a != b:
            raise AssertionError(f"{path}: text changed: expected {a!r}, got {b!r}")


def _assert_close(expected, actual, path: str = "") -> None:
    if isinstance(expected, bool) or isinstance(actual, bool):
        if expected != actual:
            raise AssertionError(f"{path}: expected {expected!r}, got {actual!r}")
        return
    if isinstance(expected, (int, float)) and isinstance(actual, (int, float)):
        if abs(expected - actual) > 1e-9 * max(1.0, abs(expected)):
            raise AssertionError(f"{path}: expected {expected}, got {actual}")
        return
    if isinstance(expected, str) and isinstance(actual, str):
        _assert_text_close(expected, actual, path)
        return
    if isinstance(expected, dict) and isinstance(actual, dict):
        if set(expected) != set(actual):
            raise AssertionError(f"{path}: keys changed: expected {sorted(expected)}, got {sorted(actual)}")
        for key in expected:
            _assert_close(expected[key], actual[key], f"{path}.{key}" if path else str(key))
        return
    if isinstance(expected, list) and isinstance(actual, list):
        if len(expected) != len(actual):
            raise AssertionError(f"{path}: length changed: expected {len(expected)}, got {len(actual)}")
        for i, (a, b) in enumerate(zip(expected, actual)):
            _assert_close(a, b, f"{path}[{i}]")
        return
    if expected != actual:
        raise AssertionError(f"{path}: expected {expected!r}, got {actual!r}")


def test_same_limit_in_both_units_gives_the_same_result():
    # 0.05 mg/L typed in the Field limit field becomes 50 µg/L before the run.
    mg_obs = _obs_ug(_js_unit("0.05", "mg/L"))
    ug_obs = _obs_ug(_js_unit("50", "ug/L"))
    assert [o["dl"] for o in mg_obs] == [50.0] * 7 == [o["dl"] for o in ug_obs]
    r_mg = _run(mg_obs)
    r_ug = _run(ug_obs)
    r_mg.pop("runtime_s", None)
    r_ug.pop("runtime_s", None)
    assert r_mg == r_ug
    assert r_mg["qoi"]["quantiles"] == QUANTILES_BEFORE
    assert r_mg["qoi"]["p_exceed"] == 0.02006
    assert [(p["t_start"], p["tau"]) for p in r_mg["plan"]] == PLAN_BEFORE
    assert [o["dl"] for o in r_mg["observations"]] == [50.0] * 7
    assert r_mg["diagnostics"]["dl"] == 0.5  # future-test model assumption stays in µg/L

    # API path: the same limit sent as µg/L gives the same result numbers.
    api_ug = client.post("/api/field/analyze", json=_field_body(50.0)).json()
    api_mg_as_ug = client.post("/api/field/analyze", json=_field_body(_js_unit("0.05", "mg/L"))).json()
    for got in (api_ug, api_mg_as_ug):
        got.pop("runtime_s", None)
    assert api_ug == r_ug and api_mg_as_ug == r_mg

    # The helper text in both units (always a number with its unit).
    assert S.field_limit_unit("mg/L") == "mg/L" and S.field_limit_unit(None) == "ug/L"
    assert S.field_limit_text(50, "ug/L") == "50 µg/L"
    assert S.field_limit_text(50, "mg/L") == "0.05 mg/L"
    assert S.field_limit_text(0.5, "ug/L") == "0.5 µg/L"
    assert S.field_limit_text(0.5, "mg/L") == "0.0005 mg/L"
    assert S.field_limit_text(1790, "mg/L") == "1.79 mg/L"

    # app.js conversion and display helpers (exact code from the page).
    js = APP_JS.read_text(encoding="utf-8")
    helpers = js[js.index("const fieldLimitUnitLabel"):js.index("function commitFieldDlEdit")]
    script = """
const S = { field: { limitUnit: "mg/L", obs: [] }, meta: { custom: { dl_range_ugL: [1e-6, 1.79e6] } } };
const fmt = (v, n = 3) => (v == null || !isFinite(v) ? "–" : Math.abs(v) >= 1e4 || (Math.abs(v) < 1e-2 && v !== 0) ? v.toExponential(1) : (+v.toPrecision(n)).toLocaleString());
""" + helpers + """
const check = (ok, msg) => { if (!ok) throw new Error(msg); };
check(fieldLimitUnitLabel("ug/L") === "µg/L" && fieldLimitUnitLabel("mg/L") === "mg/L", "unit labels");
check(fieldLimitToUg("0.05", "mg/L") === 50 && fieldLimitToUg("0.05", "mg/L") === fieldLimitToUg("50", "ug/L"), "mg/L converts to the same ug/L as ug/L");
check(fieldLimitToUg("0.5", "ug/L") === 0.5 && fieldLimitToUg("50", "ug/L") === 50, "ug/L stays as typed");
check(fieldLimitDisplay(50, "mg/L") === "0.05" && fieldLimitDisplay(50, "ug/L") === "50", "display back in picked unit");
check(fieldLimitDisplay(0.5, "mg/L") === "0.0005" && fieldLimitToUg("0.0005", "mg/L") === 0.5, "round trip mg/L");
check(fieldLimitToUg("garbage", "mg/L") !== fieldLimitToUg("garbage", "mg/L"), "bad text is not a number");
console.log("limit helper checks passed");
"""
    assert "limit helper checks passed" in _node(script)


def test_each_surface_shows_the_unit():
    r = _run()
    api = client.post("/api/field/analyze", json=_field_body()).json()

    # Methods note: mg/L-picked Field case names the entered limit in mg/L and µg/L.
    note_mg = S.methods_note_text(r, version=S.APP_VERSION, limit_unit="mg/L")
    assert "Detection limit: 0.05 mg/L on all 7 sampled rows (50 µg/L in the model unit)." in note_mg
    # µg/L case keeps the old methods note word for word.
    note_ug = S.methods_note_text(r, version=S.APP_VERSION)
    assert note_ug == NOTE_UG_BEFORE
    assert "Detection limit" not in note_ug
    assert S.methods_note_text(r, version=S.APP_VERSION, limit_unit="ug/L") == NOTE_UG_BEFORE
    mixed = _run(_obs_ug(50.0))
    mixed["observations"][1]["dl"] = 500.0
    mixed_note = S.methods_note_text(mixed, version=S.APP_VERSION, limit_unit="mg/L")
    assert "Detection limits (entered in mg/L): row 1: 0.05 mg/L; row 2: 0.5 mg/L" in mixed_note
    assert "row 2: 500 µg/L" in mixed_note
    # EPA and Custom notes do not gain a Field detection-limit line.
    cust = client.post("/api/custom/analyze", json={
        "observations": [dict(t_start=0, tau=3, value=12.5, dl=0.5, sampled=True, source="user")],
        "budget": 0, "objective": "qoi_var", "threshold": 5, "units": "ug/L", "material": "HDPE",
        "inner_radius_cm": 1.028, "wall_cm": 0.308, "forecast_day": 57,
        "forecast_stagnation_hours": 72, "flush_log_confirmed": True,
    }).json()
    assert "Detection limit:" not in S.methods_note_text(cust, version=S.APP_VERSION, limit_unit="mg/L")

    # Print report (µg/L case unchanged, mg/L case shows the picked unit next to the numbers).
    rep_ug = RPT.print_report_html(r, generated="2026-12-23", build="abc1234")
    GOLDEN_LIMIT = json.loads((ROOT / "tests" / "golden_limit_units.json").read_text(encoding="utf-8"))
    _assert_text_close(GOLDEN_LIMIT["report"], rep_ug, "report")
    rep_mg = RPT.print_report_html(r, generated="2026-12-23", build="abc1234", limit_unit="mg/L")
    assert "Detection limit (mg/L)" in rep_mg and "Result (µg/L)" in rep_mg
    assert "<td>0.05</td>" in rep_mg
    assert "Detection limits are shown in mg/L, the unit you entered (1 mg/L = 1000 µg/L)." in rep_mg
    assert "Values are in µg/L, the model unit." in rep_mg
    assert "0.5 µg/L (0.0005 mg/L)" in rep_mg  # detection limit metric: µg/L and picked mg/L
    assert "<dt>Detection limit unit</dt><dd>mg/L (1 mg/L = 1000 µg/L)</dd>" in rep_mg
    assert "Detection limit: 0.05 mg/L on all 7 sampled rows (50 µg/L in the model unit)." in rep_mg
    assert "Detection limit (mg/L)" not in rep_ug and "0.05 mg/L" not in rep_ug

    # Saved report file: same report words plus the chart axis unit and no outside link.
    file_mg = RPT.print_report_html(r, generated="2026-12-23", build="abc1234", report_file=True,
                                     limit_unit="mg/L")
    assert "Detection limit (mg/L)" in file_mg and "<td>0.05</td>" in file_mg
    assert "Detection limit: 0.05 mg/L on all 7 sampled rows (50 µg/L in the model unit)." in file_mg
    assert "Detection limit unit" in file_mg and "µg/L" in file_mg
    assert "http://" not in file_mg and "https://" not in file_mg
    file_ug = RPT.print_report_html(r, generated="2026-12-23", build="abc1234", report_file=True)
    assert "Detection limit (µg/L)" in file_ug and "Detection limit (mg/L)" not in file_ug

    # Local endpoints pass the picked unit to the report, report file and methods note.
    api_rep = client.post("/api/report", json={"state": api, "limit_unit": "mg/L"})
    assert api_rep.status_code == 200 and "Detection limit (mg/L)" in api_rep.text
    assert "Detection limit: 0.05 mg/L on all 7 sampled rows" in api_rep.text
    api_rep_ug = client.post("/api/report", json={"state": api})
    assert api_rep_ug.status_code == 200 and "Detection limit (mg/L)" not in api_rep_ug.text
    assert "Detection limit (µg/L)" in api_rep_ug.text
    api_file = client.post("/api/report-file", json={"state": api, "limit_unit": "mg/L"})
    assert api_file.status_code == 200 and "Detection limit (mg/L)" in api_file.text
    api_note = client.post("/api/methods-note", json={"state": api, "limit_unit": "mg/L"}).json()["text"]
    assert "Detection limit: 0.05 mg/L on all 7 sampled rows (50 µg/L in the model unit)." in api_note
    api_note_ug = client.post("/api/methods-note", json={"state": api}).json()["text"]
    assert api_note_ug == note_ug

    # Page surfaces: the note, unit choice, limits panel, limit fields, result table, chart axis,
    # Data check lines and warning lines all carry a unit (never a bare limit number).
    js = APP_JS.read_text(encoding="utf-8")
    mod = FIELD_JS.read_text(encoding="utf-8")
    mjs = METHODS_JS.read_text(encoding="utf-8")
    rjs = REPORT_FILE_JS.read_text(encoding="utf-8")
    lim = LIMITS_JS.read_text(encoding="utf-8")
    assert js.count(LIMIT_NOTE) == 1, "plain note said once near the unit choice"
    assert 'limitUnit: "ug/L"' in js, "µg/L is the default picked unit"
    panel = js[js.index('id="field-limits"'):js.index('id="obs-table"')]
    for needle in ('role="group" aria-labelledby="field-limits-h"', 'id="field-limits-h"',
                   'id="field-limits-value"', 'for="field-dl-unit"', 'id="field-dl-unit"',
                   'value="ug/L"', 'value="mg/L"', LIMIT_NOTE):
        assert needle in panel, needle
    assert "field-dl-unit\">${dlUnit}</span>" in js and "fi-dl-note-${i + 1}" in js
    assert "fieldLimitDisplay(o.dl, S.field.limitUnit))} ${esc(fieldLimitUnitLabel(S.field.limitUnit))}" in js
    assert 'id="fi-h-dl">DL</th>' in js and '<th id="fi-h-value">µg/L</th>' in js
    assert 'const U = () => (S.mode === "epa" ? "mg/L" : "µg/L");' in js
    assert "data-k=\"dl\" aria-labelledby=\"fi-row-${i + 1} fi-h-dl\"" in js
    assert "value (µg/L)" in mod and "µg/L on day" in mod
    assert "thr-l halo" in js and "5 µg/L federal MCL" in js and "1 µg/L CA MCL" in js
    # Fixed Limits dialog stays fixed words and reads no case or picked unit.
    assert "limit_unit" not in lim and "mg/L" not in lim

    # Unit is sent with print report, saved report file, methods note, case file and last run.
    assert "if (noteSrc.limit_unit) payload.limit_unit = noteSrc.limit_unit;" in js
    assert "limit_unit: noteSrc.limit_unit || null" in js
    assert "limit_unit: limitUnit" in js
    assert "limit_unit: S.field.limitUnit === \"mg/L\" ? \"mg/L\" : \"ug/L\"" in js
    assert "limit_unit: src.limit_unit || null" in mjs
    assert 'if (src.limit_unit === "mg/L") payload.limit_unit = src.limit_unit;' in rjs
    assert "limit_unit=req.limit_unit" in (ROOT / "app.py").read_text(encoding="utf-8")


def test_saved_case_keeps_unit_and_open_restores_it():
    r = _run()
    obs = _obs_ug(50.0)
    inputs = dict(observations=obs, geometry="HDPE A 3/4in", budget=3, objective="qoi_var", threshold=5,
                  forecast_stagnation_hours=72, forecast_day=57, limit_unit="mg/L")
    options = {"flush_log_ok": False, "slow_path": False}
    saved = client.post("/api/case/save", json=dict(scenario="field", inputs=inputs, options=options, results=r))
    assert saved.status_code == 200, saved.text
    text = saved.json()["text"]
    data = json.loads(text)
    assert data["inputs"]["limit_unit"] == "mg/L"
    assert data["inputs"]["observations"][0]["dl"] == 50.0  # rows stay in µg/L

    # One-file case file keeps the unit through save and open.
    cf = client.post("/api/case-file/save", json={
        "case_name": "lab-mg-case.json", "note": "lab reports mg/L",
        "saved_at": "2026-12-23T10:00:00Z", "text": text,
    })
    assert cf.status_code == 200, cf.text
    opened = client.post("/api/case-file/open", json={
        "text": cf.json()["text"], "file_name": cf.json()["filename"], "existing_names": [],
    })
    assert opened.status_code == 200, opened.text
    rec = opened.json()["record"]
    assert json.loads(rec["case_text"])["inputs"]["limit_unit"] == "mg/L"

    # Normal Open case restores the same unit and the same result numbers.
    o = client.post("/api/case/open", json={"text": text})
    assert o.status_code == 200, o.text
    out = o.json()
    assert out["inputs"]["limit_unit"] == "mg/L"
    assert out["results"]["qoi"]["quantiles"] == QUANTILES_BEFORE
    assert [(p["t_start"], p["tau"]) for p in out["results"]["plan"]] == PLAN_BEFORE
    assert [x["dl"] for x in out["inputs"]["observations"]] == [50.0] * 7

    # Run all saved cases accepts the unit and passes with the same numbers.
    run_all = client.post("/api/cases/run-all", json={
        "cases": [{"name": "lab-mg-case.json", "text": text}], "total": 1,
    })
    assert run_all.status_code == 200, run_all.text
    assert run_all.json()["rows"][0]["result"] == "PASS"

    # The case-file report gets the picked unit from the restored case inputs.
    rep = client.post("/api/report", json={"state": out["results"], "limit_unit": out["inputs"]["limit_unit"]})
    assert rep.status_code == 200 and "Detection limit (mg/L)" in rep.text
    note = client.post("/api/methods-note", json={"state": out["results"], "limit_unit": out["inputs"]["limit_unit"]})
    assert "Detection limit: 0.05 mg/L on all 7 sampled rows" in note.json()["text"]

    # Old cases without the field default to µg/L and still work.
    old_inputs = {k: v for k, v in inputs.items() if k != "limit_unit"}
    old_saved = client.post("/api/case/save", json=dict(scenario="field", inputs=old_inputs, options=options, results=r))
    assert old_saved.status_code == 200, old_saved.text
    old_data = json.loads(old_saved.json()["text"])
    assert old_data["inputs"]["limit_unit"] == "ug/L"
    old_open = client.post("/api/case/open", json={"text": old_saved.json()["text"]})
    assert old_open.status_code == 200 and old_open.json()["inputs"]["limit_unit"] == "ug/L"

    # A bad unit is refused with plain words and the existing bad-data words stay the same.
    broken = json.loads(text)
    broken["inputs"]["limit_unit"] = "g/L"
    bad = client.post("/api/case/open", json={"text": json.dumps(broken)})
    assert bad.status_code == 422
    assert bad.json()["detail"] == "Field inputs.limit_unit must be one of ug/L, mg/L; got 'g/L'."
    clean, _ = CF.validate_parts("field", inputs, options)
    assert clean["limit_unit"] == "mg/L"

    # Page restore: opened case and pending Data check both put the saved unit back.
    js = APP_JS.read_text(encoding="utf-8")
    assert 'S.field.limitUnit = inp.limit_unit === "mg/L" ? "mg/L" : "ug/L";' in js
    assert 'S.field.limitUnit = rec.limit_unit === "mg/L" ? "mg/L" : "ug/L";' in js
    assert 'limit_unit: S.field.limitUnit === "mg/L" ? "mg/L" : "ug/L"' in js
    assert 'S.field.limitUnit = e.target.value === "mg/L" ? "mg/L" : "ug/L";' in js
    script = """
import * as m from "./web/js/field_file.js";
const check = (ok, msg) => { if (!ok) throw new Error(msg); };
class MemoryStorage {
  constructor() { this.data = new Map(); }
  getItem(k) { return this.data.has(k) ? this.data.get(k) : null; }
  setItem(k, v) { this.data.set(k, String(v)); }
  removeItem(k) { this.data.delete(k); }
}
const checkObj = { ok: true, name: "good.csv", rows_read: 2, first_day: "0", last_day: "4",
  rows: [{ day: "0", value: "1.5" }] };
const obs = [{ t_start: 0, tau: 1, value: 1.5, dl: 50, sampled: true },
             { t_start: 4, tau: 1, value: 2.5, dl: 50, sampled: true }];
const storage = new MemoryStorage();
const rec = m.pendingDataCheckRecord({ name: "good.csv", check: checkObj, observations: obs,
  forecast_day: 57, limit_unit: "mg/L" });
check(!!rec && rec.limit_unit === "mg/L", "pending record keeps mg/L");
check(!!m.writeDataCheck(storage, rec), "pending record stored");
const raw = storage.getItem(m.DATA_CHECK_KEY);
check(raw.includes('"limit_unit":"mg/L"') && !raw.includes("raw_file"), "stored unit only, no raw text");
const back = m.readDataCheck(storage);
check(!!back && back.limit_unit === "mg/L", "pending unit reloads with the check");
const oldRec = m.pendingDataCheckRecord({ name: "good.csv", check: checkObj, observations: obs });
check(!!oldRec && oldRec.limit_unit === "ug/L", "old pending record defaults to ug/L");
console.log("pending unit checks passed");
"""
    assert "pending unit checks passed" in _node(script)


def test_bad_value_in_mg_l_is_refused_with_old_value_kept():
    js = APP_JS.read_text(encoding="utf-8")
    helpers = js[js.index("const fieldLimitUnitLabel"):js.index("function commitFieldDlEdit")]
    custom = js[js.index("function customProblems()"):js.index("function customWarnings()")]
    # Same plain error words as the Custom detection limit checks.
    for needle in (": the detection limit must be a positive number (for example 0.5).",
                   ": the detection limit must be between ", ". Check the units."):
        assert needle in custom and needle in helpers, needle
    script = """
const S = { field: { limitUnit: "mg/L", obs: [] }, meta: { custom: { dl_range_ugL: [1e-6, 1.79e6] } } };
const fmt = (v, n = 3) => (v == null || !isFinite(v) ? "–" : Math.abs(v) >= 1e4 || (Math.abs(v) < 1e-2 && v !== 0) ? v.toExponential(1) : (+v.toPrecision(n)).toLocaleString());
""" + helpers + """
const check = (ok, msg) => { if (!ok) throw new Error(msg); };
const positive = "Row 1: the detection limit must be a positive number (for example 0.5).";
check(fieldLimitProblem(1, "", "mg/L") === positive, "empty");
check(fieldLimitProblem(1, "0", "mg/L") === positive, "zero");
check(fieldLimitProblem(1, "-0.05", "mg/L") === positive, "negative");
check(fieldLimitProblem(1, "abc", "mg/L") === positive, "text");
check(fieldLimitProblem(1, "0.05 mg/L", "mg/L") === positive, "unit typed into the box is refused");
const big = fieldLimitProblem(1, "2000", "mg/L");
check(big.includes("Row 1: the detection limit must be between ") && big.includes("1,790 mg/L. Check the units."), "too large mg/L: " + big);
const small = fieldLimitProblem(1, "0.0000000001", "mg/L");
check(small.includes("must be between ") && small.includes("mg/L. Check the units."), "too small mg/L: " + small);
const bigUg = fieldLimitProblem(1, "2000000", "ug/L");
check(bigUg.includes("1.8e+6 µg/L. Check the units."), "too large ug/L: " + bigUg);
check(fieldLimitProblem(1, "0.05", "mg/L") === "", "0.05 mg/L accepted");
check(fieldLimitProblem(1, "50", "ug/L") === "", "50 µg/L accepted");
check(fieldLimitProblem(7, "0.5", "mg/L") === "", "row 7 mg/L accepted");
console.log("bad limit checks passed");
"""
    assert "bad limit checks passed" in _node(script)

    # On a refused value the old limit stays and the input goes back to the old number.
    commit = js[js.index("function commitFieldDlEdit"):js.index("function renderFieldRows")]
    refuse = commit[:commit.index("const ug = fieldLimitToUg")]
    assert "row.dl =" not in refuse, "old limit is kept when the value is refused"
    assert "input.value = fieldLimitDisplay(row.dl, unit);" in refuse
    assert 'input.setAttribute("aria-invalid", "true");' in refuse
    assert "note.textContent = problem; note.hidden = false;" in refuse
    assert "fieldLimitError = { row, text: problem };" in refuse
    ok_part = commit[commit.index("const ug = fieldLimitToUg"):]
    assert "row.dl = ug;" in ok_part and "row.source = \"user\";" in ok_part
    assert "input.removeAttribute(\"aria-invalid\");" in ok_part
    assert "if (k === \"dl\") { commitFieldDlEdit(o, +el.dataset.i, el); return; }" in js

    # The server keeps the same bad-limit words when a value arrives out of range.
    bad = _field_body(0.0)
    res = client.post("/api/field/analyze", json=bad)
    assert res.status_code == 422
    assert res.json()["detail"] == "Row 1: the detection limit must be a positive number (for example 0.5)."
    bad = _field_body(2_000_000.0)  # 2000 mg/L in µg/L
    res = client.post("/api/field/analyze", json=bad)
    assert res.status_code == 422
    assert "above the solubility of benzene in water" in res.json()["detail"]


def test_ug_per_l_case_numbers_unchanged_word_for_word():
    GOLDEN = json.loads((ROOT / "tests" / "golden_limit_units.json").read_text(encoding="utf-8"))
    r = _run()
    plain = copy.deepcopy(r)
    plain.pop("runtime_s", None)
    _assert_close(GOLDEN["result"], plain, "result")
    _assert_close(GOLDEN["quantiles"], r["qoi"]["quantiles"], "quantiles")
    _assert_close(GOLDEN["p_exceed"], r["qoi"]["p_exceed"], "p_exceed")
    assert [[p["t_start"], p["tau"]] for p in r["plan"]] == GOLDEN["plan"]
    assert [o["dl"] for o in r["observations"]] == GOLDEN["observations_dl"]
    _assert_text_close(GOLDEN["note"], S.methods_note_text(r, version=S.APP_VERSION), "methods note")
    rep = RPT.print_report_html(r, generated="2026-12-23", build="abc1234")
    _assert_text_close(GOLDEN["report"], rep, "report")
    assert "Detection limit (µg/L)" in rep and "0.05" not in rep
    # API result matches the direct call.
    api = client.post("/api/field/analyze", json=_field_body()).json()
    api.pop("runtime_s", None)
    _assert_close(GOLDEN["result"], api, "api result")


def test_limit_unit_markup_local_and_changelog():
    js = APP_JS.read_text(encoding="utf-8")
    css = CSS.read_text(encoding="utf-8")
    mod = FIELD_JS.read_text(encoding="utf-8")
    mjs = METHODS_JS.read_text(encoding="utf-8")
    rjs = REPORT_FILE_JS.read_text(encoding="utf-8")
    # Local only: no new dependency and no outside request in the changed page modules.
    for text in (mod, mjs, rjs):
        assert not re.search(r"https?://", text), "no outside URL in page modules"
        assert not re.search(r"(?m)^\s*import\s", text), "no dependency in page modules"
    for needle in (".field-limits", ".field-limits-value", ".field-dl-edit input",
                   '.field-dl-edit input[aria-invalid="true"]', ".field-dl-unit"):
        assert needle in css, needle
    # The sentence appears once in the page script and the select is a labelled local control.
    assert js.count(LIMIT_NOTE) == 1
    assert '<label class="field-limits-unit" for="field-dl-unit">Unit <select id="field-dl-unit"' in js
    # The changelog newest entry lists this change and keeps the older required words.
    lines = CHANGELOG.read_text(encoding="utf-8").splitlines()
    first_bullet = next(line for line in lines if line.startswith("- ") and "sorting and filters" in line)
    for needle in ("mg/L", "µg/L", "Data is in µg/L. The limit can be entered in mg/L.",
                   "0.05", "50", "one announcement", "no outside request", "What is new",
                   "Result chart", "Limits", "unchanged", "SAVE CASE FILE", "OPEN CASE FILE",
                   "display options", "saved report file", "DELETE", "Delete this case?",
                   "YES, DELETE", "CANCEL", "Case deleted.", "UNDO", "The case could not be deleted.",
                   "This is not a PipeMemory case file.", "<name> (2)",
                   "pipememory-case-<case name or date>.json"):
        assert needle in first_bullet, needle
