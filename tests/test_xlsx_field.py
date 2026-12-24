"""Excel .xlsx Field files: first sheet, CSV parity, refusals, 20,000-row cut, example sheet."""
from __future__ import annotations

import copy
import io
import json
import re
import subprocess
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

from fastapi.testclient import TestClient

import app as A

ROOT = Path(__file__).resolve().parents[1]
client = TestClient(A.app)


def _attr(text: str) -> str:
    return escape(str(text), {'"': "&quot;", "'": "&apos;"})


def _col(index: int) -> str:
    s = ""
    n = index + 1
    while n:
        n, rem = divmod(n - 1, 26)
        s = chr(65 + rem) + s
    return s


def _sheet_xml(rows, shared_map=None):
    out = []
    for r_idx, row in enumerate(rows, 1):
        cells = []
        for c_idx, spec in enumerate(row):
            if spec is None or spec == "":
                continue
            ref = f"{_col(c_idx)}{r_idx}"
            if isinstance(spec, (int, float)) and not isinstance(spec, bool):
                cells.append(f'<c r="{ref}"><v>{spec}</v></c>')
            elif isinstance(spec, tuple) and spec and spec[0] == "formula":
                cached = "" if len(spec) < 3 or spec[2] is None else f"<v>{spec[2]}</v>"
                cells.append(f'<c r="{ref}"><f>{_attr(spec[1])}</f>{cached}</c>')
            elif isinstance(spec, tuple) and spec and spec[0] == "text":
                text = "" if len(spec) < 2 else str(spec[1])
                cells.append(f'<c r="{ref}" t="inlineStr"><is><t>{_attr(text)}</t></is></c>')
            elif isinstance(spec, str):
                if shared_map is not None:
                    if spec not in shared_map:
                        shared_map[spec] = len(shared_map)
                    cells.append(f'<c r="{ref}" t="s"><v>{shared_map[spec]}</v></c>')
                else:
                    cells.append(f'<c r="{ref}" t="inlineStr"><is><t>{_attr(spec)}</t></is></c>')
            else:
                cells.append(f'<c r="{ref}"><v>{spec}</v></c>')
        if cells:
            out.append(f'<row r="{r_idx}">' + "".join(cells) + "</row>")
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        "<sheetData>" + "".join(out) + "</sheetData></worksheet>"
    )


def _xlsx_bytes(rows, sheet_name="Data", shared=False, extra=None, extra_bad=False):
    shared_map = {} if shared else None
    first_xml = _sheet_xml(rows, shared_map)
    names = [sheet_name] + ([extra[0]] if extra else [])
    sheet_tags = "".join(
        f'<sheet name="{_attr(name)}" sheetId="{i}" r:id="rId{i}"/>'
        for i, name in enumerate(names, 1)
    )
    workbook = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        f"<sheets>{sheet_tags}</sheets></workbook>"
    )
    rels = "".join(
        f'<Relationship Id="rId{i}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" '
        f'Target="worksheets/sheet{i}.xml"/>'
        for i in range(1, len(names) + 1)
    )
    workbook_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        f"{rels}</Relationships>"
    )
    overrides = "".join(
        f'<Override PartName="/xl/worksheets/sheet{i}.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        for i in range(1, len(names) + 1)
    )
    content_types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/xl/workbook.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
        f"{overrides}</Types>"
    )
    root_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
        'Target="xl/workbook.xml"/></Relationships>'
    )
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", root_rels)
        zf.writestr("xl/workbook.xml", workbook)
        zf.writestr("xl/_rels/workbook.xml.rels", workbook_rels)
        zf.writestr("xl/worksheets/sheet1.xml", first_xml)
        if shared:
            items = "".join(f"<si><t>{_attr(text)}</t></si>" for text in shared_map)
            zf.writestr(
                "xl/sharedStrings.xml",
                '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                '<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
                f"{items}</sst>",
            )
        if extra:
            second = extra[1] if extra_bad else _sheet_xml(extra[1], None)
            zf.writestr("xl/worksheets/sheet2.xml", second)
    return buf.getvalue()


def _post_xlsx(data: bytes):
    return client.post("/api/field/parse_xlsx", content=data,
                       headers={"Content-Type": "application/octet-stream"})


def _post_csv(text: str):
    return client.post("/api/field/parse_csv", json={"text": text})


def _example_csv() -> str:
    mod = (ROOT / "web" / "js" / "example_data.js").read_text(encoding="utf-8")
    return re.search(r"export const EXAMPLE_CSV = `(.*?)`;", mod, re.S).group(1)


def _analyze(obs):
    body = dict(observations=obs, budget=3, objective="qoi_var", threshold=5,
                geometry="HDPE A 3/4in", forecast_stagnation_hours=72, forecast_day=300)
    resp = client.post("/api/field/analyze", json=body)
    assert resp.status_code == 200, resp.text
    return resp.json()


def _without_runtime(result):
    out = copy.deepcopy(result)
    out.pop("runtime_s", None)
    return out


def _node(script: str, payload=None) -> str:
    proc = subprocess.run(["node", "--input-type=module", "--eval", script], cwd=ROOT,
                          input=json.dumps(payload or {}), capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    return proc.stdout


def test_xlsx_reads_a_sheet_made_in_the_test_and_matches_csv():
    csv_text = (
        "sample_day,result,stand_hours,dl\n"
        "0,2.5,72,0.5\n"
        "3,ND,72,0.5\n"
        "6,<0.5,72,0.5\n"
        "9,1.25,48,0.25\n"
        "12,0.75,48,0.25\n"
        "15,1.5,48,0.25\n"
    )
    rows = [
        ["sample_day", "result", "stand_hours", "dl"],
        [0, 2.5, 72, 0.5],
        [3, "ND", 72, 0.5],
        [6, "<0.5", 72, 0.5],
        [9, 1.25, 48, 0.25],
        [12, 0.75, 48, 0.25],
        [15, 1.5, 48, 0.25],
    ]
    csv_resp = _post_csv(csv_text)
    assert csv_resp.status_code == 200, csv_resp.text
    xlsx_resp = _post_xlsx(_xlsx_bytes(rows, sheet_name="Lab July", shared=True))
    assert xlsx_resp.status_code == 200, xlsx_resp.text
    csv_data, xlsx_data = csv_resp.json(), xlsx_resp.json()
    assert xlsx_data["sheet"] == "Lab July"
    assert xlsx_data["columns"] == {"day": "sample_day", "value": "result"}
    assert xlsx_data["observations"] == csv_data["observations"]
    assert xlsx_data["warnings"] == csv_data["warnings"]
    for key in ("n_points", "n_used", "forecast_day", "rows_in_file", "truncated"):
        assert xlsx_data[key] == csv_data[key], key
    assert xlsx_data["data_check"] == {**csv_data["data_check"], "sheet": "Lab July"}
    assert _without_runtime(_analyze(xlsx_data["observations"])) == \
        _without_runtime(_analyze(csv_data["observations"]))


def test_xlsx_reads_the_first_sheet_only():
    rows = [["day", "value"], [0, 1.5], [3, 2.5], [6, 3.5]]
    data = _xlsx_bytes(rows, sheet_name="First sheet",
                       extra=("Broken second", "<worksheet><sheetData><row"), extra_bad=True)
    resp = _post_xlsx(data)
    assert resp.status_code == 200, resp.text
    out = resp.json()
    assert out["sheet"] == "First sheet"
    assert out["n_points"] == 3
    assert [o["t_start"] for o in out["observations"]] == [0.0, 3.0, 6.0]
    assert [o["value"] for o in out["observations"]] == [1.5, 2.5, 3.5]


def test_xlsx_refusals_each_give_one_line_with_what_to_do():
    zip_only = io.BytesIO()
    with zipfile.ZipFile(zip_only, "w") as zf:
        zf.writestr("hello.txt", "not a workbook")
    cases = [
        (b"day,value\n0,1\n", ["not a real .xlsx", "Save the sheet again as .xlsx"]),
        (zip_only.getvalue(), ["not a real .xlsx", "Save the sheet again as .xlsx"]),
        (_xlsx_bytes([], sheet_name="Empty sheet"),
         ["Sheet 'Empty sheet' has no rows.", "Add a header row and data rows"]),
        (_xlsx_bytes([["value"], [1.5]], sheet_name="No day"),
         ["Sheet 'No day': line 1: the header must include day", "Add a day column"]),
        (_xlsx_bytes([["day"], [1.5]], sheet_name="No value"),
         ["Sheet 'No value': line 1: the header must include value", "Add a value column"]),
        (_xlsx_bytes([["day", "value"], [("formula", "1+1", 2), 1.5]], sheet_name="Formula"),
         ["Sheet 'Formula', line 2: cell A2 is a formula.",
          "Type the number in the cell instead of a formula"]),
        (_xlsx_bytes([["day", "value"], ["three", 1.5]], sheet_name="Text day"),
         ["Sheet 'Text day', line 2: cell A2 is text in a numeric column.",
          "Type day as a number, not text"]),
        (_xlsx_bytes([["day", "value"], [0, "not a number"]], sheet_name="Text value"),
         ["Sheet 'Text value', line 2: cell B2 is text in a numeric column.",
          "Type value as a number, or use ND or <DL for a non-detect"]),
    ]
    for data, needles in cases:
        resp = _post_xlsx(data)
        assert resp.status_code == 422, resp.text
        detail = resp.json()["detail"]
        assert isinstance(detail, str) and "\n" not in detail, detail
        for needle in needles:
            assert needle in detail, (needle, detail)
        assert "try again" in detail, detail


def test_xlsx_long_sheet_has_same_20000_row_limit_and_message_as_csv():
    count = 20001
    csv_text = "day,value\n" + "".join(f"{i % 366},{1 + (i % 5)}\n" for i in range(count))
    rows = [["day", "value"]] + [[i % 366, 1 + (i % 5)] for i in range(count)]
    csv_resp = _post_csv(csv_text)
    assert csv_resp.status_code == 200, csv_resp.text
    xlsx_resp = _post_xlsx(_xlsx_bytes(rows, sheet_name="Long sheet"))
    assert xlsx_resp.status_code == 200, xlsx_resp.text
    csv_data, xlsx_data = csv_resp.json(), xlsx_resp.json()
    assert xlsx_data["n_points"] == 20000 and xlsx_data["rows_in_file"] == count
    assert xlsx_data["truncated"] is True and xlsx_data["data_check"]["rows_read"] == 20000
    assert xlsx_data["data_check"]["sheet"] == "Long sheet"
    assert xlsx_data["observations"] == csv_data["observations"]
    assert xlsx_data["warnings"] == csv_data["warnings"]
    script = """
import fs from "node:fs";
const m = await import("./web/js/field_file.js");
const d = JSON.parse(fs.readFileSync(0, "utf8"));
const check = (ok, msg) => { if (!ok) throw new Error(msg); };
const x = m.dataCheckFromParse("long.xlsx", d.xlsx);
const c = m.dataCheckFromParse("long.csv", d.csv);
check(x && x.ok === true && x.cut === true, "xlsx cut check");
check(m.dataCheckCutAnnouncement(x) === m.FIELD_FILE_LONG_LINE, "xlsx long line");
check(m.dataCheckCutAnnouncement(x) === m.dataCheckCutAnnouncement(c), "same long message as CSV");
console.log(m.dataCheckCutAnnouncement(x));
"""
    line = _node(script, {"xlsx": xlsx_data, "csv": csv_data}).strip()
    assert line == "This file is long. The tool reads the first 20,000 rows."


def test_example_xlsx_endpoint_matches_csv_and_analysis_exactly():
    csv_text = _example_csv()
    csv_resp = _post_csv(csv_text)
    assert csv_resp.status_code == 200, csv_resp.text
    example = client.get("/api/field/example.xlsx")
    assert example.status_code == 200
    assert example.headers["content-type"].startswith(
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    assert 'filename="pipememory-example.xlsx"' in example.headers["content-disposition"]
    xlsx_resp = _post_xlsx(example.content)
    assert xlsx_resp.status_code == 200, xlsx_resp.text
    csv_data, xlsx_data = csv_resp.json(), xlsx_resp.json()
    assert xlsx_data["sheet"] == "Example data"
    assert xlsx_data["columns"] == {"day": "day", "value": "value"}
    assert xlsx_data["observations"] == csv_data["observations"]
    assert xlsx_data["warnings"] == csv_data["warnings"]
    for key in ("n_points", "n_used", "forecast_day", "rows_in_file", "truncated"):
        assert xlsx_data[key] == csv_data[key], key
    assert xlsx_data["data_check"] == {**csv_data["data_check"], "sheet": "Example data"}
    assert _without_runtime(_analyze(xlsx_data["observations"])) == \
        _without_runtime(_analyze(csv_data["observations"]))
    script = """
import fs from "node:fs";
const m = await import("./web/js/field_file.js");
const d = JSON.parse(fs.readFileSync(0, "utf8"));
const check = (ok, msg) => { if (!ok) throw new Error(msg); };
const chk = m.dataCheckFromParse("pipememory-example.xlsx", d.xlsx);
check(chk && chk.ok === true && chk.sheet === "Example data", "sheet kept in check");
const html = m.fieldFileHtml({ name: "pipememory-example.xlsx", check: chk, warnings: [] });
check(html.includes("Sheet read: <b>Example data</b>"), "sheet line in Data check");
check(m.dataCheckAnnouncement(chk).includes("on sheet Example data"), "sheet in announcement");
check(m.dataCheckAfterAdd(chk, d.xlsx.observations).sheet === "Example data", "sheet after add");
check(m.dataCheckAfterValueChange(chk, d.xlsx.observations, 0, "12").sheet === "Example data", "sheet after edit");
class Storage {
  constructor() { this.map = new Map(); }
  getItem(k) { return this.map.has(k) ? this.map.get(k) : null; }
  setItem(k, v) { this.map.set(k, String(v)); }
  removeItem(k) { this.map.delete(k); }
}
const store = new Storage();
const rec = m.pendingDataCheckRecord({ name: "pipememory-example.xlsx", check: chk,
  warnings: d.xlsx.warnings, observations: d.xlsx.observations, forecast_day: d.xlsx.forecast_day });
check(m.writeDataCheck(store, rec), "pending stored");
const back = m.readDataCheck(store);
check(back && back.check.sheet === "Example data", "sheet survives pending storage");
console.log("xlsx sheet wiring ok");
"""
    assert _node(script, {"xlsx": xlsx_data}).strip() == "xlsx sheet wiring ok"


def test_xlsx_ui_docs_help_and_example_sheet_link_are_in_place():
    html = (ROOT / "web" / "app.html").read_text(encoding="utf-8")
    js = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")
    mod = (ROOT / "web" / "js" / "field_file.js").read_text(encoding="utf-8")
    example_mod = (ROOT / "web" / "js" / "example_data.js").read_text(encoding="utf-8")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    docs = (ROOT / "docs" / "Using PipeMemory.md").read_text(encoding="utf-8")
    panel = re.search(r'<section class="first-run" id="first-run".*?</section>', html, re.S).group(0)
    step = re.search(r'<li class="first-run-step" data-first-step="load">(.*?)</li>', panel, re.S).group(1)
    example_pos = step.index('data-first-go="example">TRY AN EXAMPLE</button>')
    load_pos = step.index('data-first-go="load">LOAD A FILE</button>')
    xlsx_pos = step.index("MAKE A SHEET FROM THE EXAMPLE")
    assert example_pos < load_pos < xlsx_pos
    assert 'id="example-xlsx" href="/api/field/example.xlsx" download="pipememory-example.xlsx"' in step
    assert "Saves pipememory-example.xlsx." in step
    assert 'EXAMPLE_XLSX_TEXT = "MAKE A SHEET FROM THE EXAMPLE"' in example_mod
    assert 'EXAMPLE_XLSX_NAME = "pipememory-example.xlsx"' in example_mod
    assert 'EXAMPLE_XLSX_SHEET = "Example data"' in example_mod
    assert 'FIELD_XLSX_URL = "/api/field/parse_xlsx"' in mod
    assert 'FIELD_EXAMPLE_XLSX_URL = "/api/field/example.xlsx"' in mod
    assert "Sheet read: <b>" in mod and "data-check-sheet" in mod
    assert 'accept=".csv,.txt,.xlsx,text/csv,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"' in js
    assert "XLSX reads the first sheet" in js and "field-file-bar" in js
    assert "dragover" in js and "drop" in js
    assert "loadFieldXlsxFile" in js and "fieldFileInput.dispatchEvent(new Event(\"change\"))" in js
    assert "api(FIELD_FILE_URL, { text, date_order: S.field.dateOrder })" in js
    assert "help-xlsx" in html and ".xlsx" in html and "Example data" in html
    for doc in (readme, docs):
        for needle in (".xlsx", "first sheet", "MAKE A SHEET FROM THE EXAMPLE",
                       "pipememory-example.xlsx", "Sheet read"):
            assert needle in doc, needle
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    top = next(line for line in changelog.splitlines() if line.startswith("- ") and ".xlsx" in line)
    for needle in (".xlsx", "MAKE A SHEET FROM THE EXAMPLE", "pipememory-example.xlsx",
                   "first sheet", "no new dependency", "no outside request", "What is new"):
        assert needle in top, needle
    assert 'id="cases-import-file" accept=".csv,text/csv"' in html
    assert 'id="case-file" accept=".json,.txt,application/json,text/plain"' in html
