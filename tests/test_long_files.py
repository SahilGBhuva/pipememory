"""Long Field data files: 5,000 rows, cut above 5,000, time line, notes and unchanged small numbers."""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

from fastapi.testclient import TestClient

import app as A
from webapp import report as RPT
from webapp import service as S

ROOT = Path(__file__).resolve().parents[1]
FIELD_JS = ROOT / "web" / "js" / "field_file.js"
APP_JS = ROOT / "web" / "js" / "app.js"
CSS = ROOT / "web" / "css" / "app.css"
client = TestClient(A.app)

SMALL_CSV = "day,value\n0,1.5\n4,2.5\n8,3.5\n12,4.5\n16,5.5\n20,6.5\n24,7.5\n"

# Exact small-case result numbers recorded before the long-file change (7-row Field file, budget 3).
SMALL_BEFORE = dict(
    qoi=dict(
        t_start=57.0, tau=3.0, stagnation_hours=72, threshold=5.0, p_exceed=7.338e-62,
        quantiles=dict(q05=1.536, q25=1.792, q50=1.842, q75=2.042, q95=2.045),
        prior_quantiles=dict(q05=0.0005079, q25=0.01492, q50=0.8755, q75=51.64, q95=1547.0),
    ),
    plan=[(48.0, 3.0, 0.003517, 0.006839, 0.3187), (51.0, 2.0, 0.002027, 0.004514, 0.3109),
          (39.0, 3.0, 0.001067, 0.003572, 0.193)],
    strategies=[("optimizer", 0.004621), ("conventional", 0.006356), ("uniform", 0.005428),
                ("random", 0.006213), ("max_variance", 0.005037), ("max_conc", 0.006361)],
    bands_q50=[2.137, 2.207, 2.216, 2.199, 2.167, 2.124, 2.075, 2.018, 1.961, 1.901, 1.842],
    prior_q50=[0.8033, 0.8297, 0.8538, 0.8673, 0.8785, 0.8836, 0.8832, 0.8837, 0.884, 0.8823, 0.8755],
    obs_fit_q50=[8.463, 6.152, 4.835, 3.962, 3.334, 2.855, 2.475],
    diagnostics=dict(n_obs=7, ess=2.233, best_chi2=11.53, mismatch=True, n_scenarios=27000,
                     sigma=0.15, dl=0.5),
)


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


def test_field_csv_5000_20000_and_20001_rows_cut_line_rows_used_and_time():
    csv5 = make_csv(5000)
    r5 = client.post("/api/field/parse_csv", json={"text": csv5})
    assert r5.status_code == 200, r5.text
    d5 = r5.json()
    assert d5["n_points"] == d5["n_used"] == 5000
    assert d5["rows_in_file"] == 5000 and d5["truncated"] is False
    assert isinstance(d5["read_seconds"], float) and d5["read_seconds"] > 0
    assert d5["data_check"]["rows_read"] == 5000
    assert d5["data_check"]["first_day"] == "0"
    assert d5["data_check"]["last_day"] == "249.95"
    assert len(d5["observations"]) == 5000
    assert d5["forecast_day"] == 256.0
    assert d5["warnings"] == []

    csv20 = make_csv(20000)
    r20 = client.post("/api/field/parse_csv", json={"text": csv20})
    assert r20.status_code == 200, r20.text
    d20 = r20.json()
    assert d20["n_points"] == d20["n_used"] == 20000
    assert d20["rows_in_file"] == 20000 and d20["truncated"] is False
    assert d20["data_check"]["rows_read"] == 20000
    assert d20["data_check"]["first_day"] == "0" and d20["data_check"]["last_day"] == "299.985"
    assert len(d20["observations"]) == 20000
    assert d20["forecast_day"] == 306.0
    assert d20["warnings"] == []

    csv6 = make_csv(20001, extra_invalid=True)
    r6 = client.post("/api/field/parse_csv", json={"text": csv6})
    assert r6.status_code == 200, r6.text
    d6 = r6.json()
    assert d6["n_points"] == d6["n_used"] == 20000
    assert d6["rows_in_file"] == 20001 and d6["truncated"] is True
    assert isinstance(d6["read_seconds"], float) and d6["read_seconds"] > 0
    assert d6["data_check"]["rows_read"] == 20000
    assert d6["data_check"]["first_day"] == "0" and d6["data_check"]["last_day"] == "299.985"
    assert len(d6["observations"]) == 20000
    assert d6["observations"] == d20["observations"]
    assert d6["forecast_day"] == d20["forecast_day"]
    assert d6["warnings"] == []

    # All 20,000 parsed rows run through the ordinary Field analysis; all 20,000 are used.
    body = dict(observations=d20["observations"], budget=0, objective="qoi_var", threshold=5,
                geometry="HDPE A 3/4in", forecast_stagnation_hours=72, forecast_day=d20["forecast_day"])
    run = client.post("/api/field/analyze", json=body)
    assert run.status_code == 200, run.text
    result = run.json()
    assert len(result["observations"]) == 20000
    assert result["diagnostics"]["n_obs"] == 20000
    assert len(result["histories"][0]["curve"]) == 20000
    assert len(result["obs_fit"]["q50"]) == 20000
    assert result["qoi"]["t_start"] == 306.0

    # Methods note and print report show the row count, real time and cut statement.
    note = client.post("/api/methods-note", json={
        "state": result, "data_file": "lab-20000.csv", "rows_read": 20000, "read_seconds": 0.8,
        "rows_in_file": 20000, "truncated": False,
    }).json()["text"]
    assert "Number of points: 20000." in note
    assert "File check: 20,000 rows read in 0.8 s; 20,000 rows used." in note
    cut_note = client.post("/api/methods-note", json={
        "state": result, "data_file": "lab-20001.csv", "rows_read": 20000, "read_seconds": 0.8,
        "rows_in_file": 20001, "truncated": True,
    }).json()["text"]
    assert "File check: file has 20,001 rows; the tool reads the first 20,000 rows in 0.8 s; 20,000 rows used." in cut_note
    page = RPT.print_report_html(result, generated="2026-12-22", build="abc1234",
                                 data_file="lab-20001.csv", rows_read=20000, read_seconds=0.8,
                                 rows_in_file=20001, truncated=True)
    assert "the tool reads the first 20,000 rows in 0.8 s; 20,000 rows used." in page
    # Old callers without the new optional fields keep the exact prior note wording.
    old_note = S.methods_note_text(result, data_file="lab-20000.csv")
    assert "File check:" not in old_note
    assert "Data source: Field scenario; field data file lab-20000.csv (values not verified)." in old_note


def test_long_file_ui_time_cut_announcements_storage_and_chunked_rendering():
    d5 = client.post("/api/field/parse_csv", json={"text": make_csv(5000)}).json()
    d6 = client.post("/api/field/parse_csv", json={"text": make_csv(20001)}).json()
    script = """
import fs from "node:fs";
const m = await import("./web/js/field_file.js");
const data = JSON.parse(fs.readFileSync(0, "utf8"));
const check = (ok, msg) => { if (!ok) throw new Error(msg); };
const c5 = m.dataCheckFromParse("lab-5000.csv", data.d5);
const c6 = m.dataCheckFromParse("lab-20001.csv", data.d6);
check(c5.ok === true && c5.rows_read === 5000 && c5.cut !== true, "5000 check");
check(c6.ok === true && c6.rows_read === 20000 && c6.cut === true && c6.rows_in_file === 20001, "20001 cut check");
check(typeof c5.seconds === "number" && c5.seconds >= 0, "real time kept on check");
check(/^Read 5,000 rows in [0-9.]+ s\\.$/.test(m.dataCheckTimeText(c5)), "time line format: " + m.dataCheckTimeText(c5));
check(m.dataCheckTimeText({ ok: true, rows_read: 5000, seconds: 0.8 }) === "Read 5,000 rows in 0.8 s.", "exact 0.8 s line");
const html5 = m.fieldFileHtml({ name: "lab-5000.csv", check: c5, warnings: [] });
const html6 = m.fieldFileHtml({ name: "lab-20001.csv", check: c6, warnings: [] });
check(html5.includes("Read 5,000 rows in "), "time line shown for 5000");
check(!html5.includes("This file is long. The tool reads the first 20,000 rows.") && !html5.includes("This file is long. The tool reads the first 5,000 rows."), "no cut line for 5000");
check(html6.includes("Read 20,000 rows in "), "time line shown for 20001");
check(html6.includes(">This file is long. The tool reads the first 20,000 rows.</p>"), "exact cut line for 20001");
check(html6.indexOf('id="data-check-summary"') < html6.indexOf('id="data-check-time"') &&
      html6.indexOf('id="data-check-time"') < html6.indexOf('id="data-check-cut"') &&
      html6.indexOf('id="data-check-cut"') < html6.indexOf('id="data-check-table"'), "time and cut under check");
check(m.dataCheckAnnouncement(c6).startsWith("Data check: 20000 rows read from lab-20001.csv."), "one read announcement");
check(m.dataCheckCutAnnouncement(c6) === "This file is long. The tool reads the first 20,000 rows.", "one cut announcement");
check(m.dataCheckCutAnnouncement(c5) === "", "no cut announcement for 5000");
class MemoryStorage {
  constructor() { this.data = new Map(); }
  getItem(k) { return this.data.has(k) ? this.data.get(k) : null; }
  setItem(k, v) { this.data.set(k, String(v)); }
  removeItem(k) { this.data.delete(k); }
}
const storage = new MemoryStorage();
const rec = m.pendingDataCheckRecord({
  name: "lab-20001.csv", check: c6, warnings: data.d6.warnings,
  observations: data.d6.observations, forecast_day: data.d6.forecast_day,
});
check(!!rec && rec.observations.length === 20000 && rec.check.cut === true && rec.check.rows_in_file === 20001, "pending keeps 20000 rows and cut");
check(typeof rec.check.seconds === "number" && rec.check.seconds >= 0, "pending keeps time");
check(m.writeDataCheck(storage, rec), "stored");
const raw = storage.getItem(m.DATA_CHECK_KEY);
check(!raw.includes("day,value") && !raw.includes("not-a-number"), "raw file text not stored");
const back = m.readDataCheck(storage);
check(back && back.observations.length === 20000 && back.check.cut === true && back.check.rows_in_file === 20001, "read back cut");
check(m.fieldFileHtml({ name: back.name, check: back.check, warnings: back.warnings }).includes("This file is long. The tool reads the first 20,000 rows."), "cut line after refresh");
console.log("long file UI checks passed");
"""
    proc = subprocess.run(["node", "--input-type=module", "--eval", script], cwd=ROOT,
                          input=json.dumps({"d5": d5, "d6": d6}), capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    assert "long file UI checks passed" in proc.stdout

    mod = FIELD_JS.read_text(encoding="utf-8")
    js = APP_JS.read_text(encoding="utf-8")
    css = CSS.read_text(encoding="utf-8")
    assert not re.search(r"https?://", mod)
    assert not re.search(r"(?m)^\s*import\s", mod)
    assert "FIELD_FILE_MAX_ROWS = 20000" in mod
    assert "FIELD_FILE_MAX_BYTES = 900000" in mod
    assert "This file is long. The tool reads the first 20,000 rows." in mod
    field_handler = js[js.index("if (fieldFileInput) fieldFileInput.onchange"):js.index('body.querySelector("#data-check-clear")', js.index("if (fieldFileInput) fieldFileInput.onchange"))]
    assert "f.size > 50000" not in field_handler and "limit 50 kB" not in field_handler
    assert "FIELD_FILE_MAX_BYTES" in field_handler
    assert "FIELD_EDITABLE_LIMIT = 200" in js and "renderFieldRows" in js and "requestAnimationFrame" in js
    assert "fieldObsPlainRowHtml" in js and "Long record: all " in js
    assert "announceCutCheck(check)" in js and "dataCheckCutAnnouncement" in js
    assert "rows_read" in js and "read_seconds" in js and "rows_in_file" in js and "truncated" in js
    assert ".data-check-time" in css and ".data-check-cut" in css
    assert "overflow-wrap: anywhere" in css[css.index(".data-check-time"):css.index(".data-check-clear")]
    # Custom CSV limits stay unchanged.
    cust = "flush_day,stagnation_hours,result,detection_limit\n" + "".join(f"{i},24,1,0.5\n" for i in range(41))
    assert client.post("/api/custom/parse_csv", json={"text": cust}).status_code == 422
    assert "At most 40" in client.post("/api/custom/parse_csv", json={"text": cust}).json()["detail"]


def test_small_case_numbers_unchanged_after_long_file_change():
    r = client.post("/api/field/parse_csv", json={"text": SMALL_CSV})
    assert r.status_code == 200, r.text
    p = r.json()
    assert p["n_points"] == p["n_used"] == 7 and p["rows_in_file"] == 7 and p["truncated"] is False
    assert p["read_seconds"] > 0
    body = dict(observations=p["observations"], budget=3, objective="qoi_var", threshold=5,
                geometry="HDPE A 3/4in", forecast_stagnation_hours=72, forecast_day=p["forecast_day"])
    run = client.post("/api/field/analyze", json=body)
    assert run.status_code == 200, run.text
    res = run.json()
    before = SMALL_BEFORE
    assert res["qoi"]["quantiles"] == before["qoi"]["quantiles"]
    assert res["qoi"]["prior_quantiles"] == before["qoi"]["prior_quantiles"]
    assert res["qoi"]["p_exceed"] == before["qoi"]["p_exceed"]
    assert res["qoi"]["t_start"] == before["qoi"]["t_start"]
    assert res["qoi"]["tau"] == before["qoi"]["tau"]
    assert res["qoi"]["threshold"] == before["qoi"]["threshold"]
    assert [(x["t_start"], x["tau"], x["reduction"], x["expected_objective_after"], x["eig_bits"])
            for x in res["plan"]] == before["plan"]
    assert [(x["key"], x["expected_objective"]) for x in res["strategies"]] == before["strategies"]
    assert res["bands"]["q50"] == before["bands_q50"]
    assert res["prior_bands"]["q50"] == before["prior_q50"]
    assert res["obs_fit"]["q50"] == before["obs_fit_q50"]
    assert {k: res["diagnostics"][k] for k in before["diagnostics"]} == before["diagnostics"]
    assert len(res["observations"]) == 7 and len(res["histories"]) == 4
    # Existing default/sample Field and the doc-guard paths are unchanged.
    assert S.field_analyze(budget=0)["diagnostics"]["n_obs"] == 1
    assert "Methods note" in RPT.print_report_html(res, generated="2026-12-22", build="abc1234")
