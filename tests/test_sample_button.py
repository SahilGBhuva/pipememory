"""TRY A SAMPLE button: built-in sample file, notice, no save/last-run, reload-safe."""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

from fastapi.testclient import TestClient

import app as A

ROOT = Path(__file__).resolve().parents[1]
HTML = ROOT / "web" / "app.html"
APP_JS = ROOT / "web" / "js" / "app.js"
SAMPLE_JS = ROOT / "web" / "js" / "sample_file.js"
SAMPLE_CSV_PATH = ROOT / "tests" / "data" / "many_files_fit" / "fit-01-clean-24rows.csv"

client = TestClient(A.app)


def _node(script: str) -> str:
    proc = subprocess.run(["node", "--input-type=module", "--eval", script], cwd=ROOT,
                          capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    return proc.stdout


def test_sample_button_words_and_location_in_first_run_panel():
    html = HTML.read_text(encoding="utf-8")
    panel_start = html.index('<section class="first-run" id="first-run"')
    panel_end = html.index("</section>", panel_start) + len("</section>")
    panel = html[panel_start:panel_end]
    assert 'id="try-sample"' in panel
    assert 'data-first-go="sample">TRY A SAMPLE</button>' in panel
    assert 'class="btn primary first-run-go"' in panel


def test_sample_file_module_is_local_and_names_the_repo_file():
    mod = SAMPLE_JS.read_text(encoding="utf-8")
    for banned in ("fetch(", "XMLHttpRequest", "WebSocket", "sendBeacon", "localStorage",
                   "sessionStorage", "/api/", "import "):
        assert banned not in mod, banned
    assert not re.search(r"https?://", mod)
    assert 'SAMPLE_FILE_NAME = "fit-01-clean-24rows.csv"' in mod
    assert 'SAMPLE_FILE_PATH = "tests/data/many_files_fit/fit-01-clean-24rows.csv"' in mod
    assert "SAMPLE_FILE_ROWS = 24" in mod
    assert 'SAMPLE_FILE_LINE = "This is sample data from the test set. It is not your own data."' in mod
    rows = [l for l in SAMPLE_CSV_PATH.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert len(rows) - 1 == 24


def test_sample_loader_blocks_save_and_last_run_and_reloads_clean():
    js = APP_JS.read_text(encoding="utf-8")
    assert 'async function loadSampleData()' in js
    loader = js[js.index("async function loadSampleData()"):js.index("async function goToFirstRunStep")]
    assert "api(FIELD_FILE_URL, { text: SAMPLE_FILE_CSV })" in loader
    assert 'S.field.file = { name: SAMPLE_FILE_NAME, example: true, sample: true' in loader
    assert "clearDataCheck(lastRunStorage());" in loader
    for banned in ("storePendingFieldCheck(", "writeDataCheck(", "writeLastRun(", "localStorage",
                   "sessionStorage", "fetch(", "http://"):
        assert banned not in loader, banned
    assert "if (stepId === \"load\" && arguments[1] === \"sample\")" in js
    go_start = js.index("function goToFirstRunStep(stepId)")
    go_block = js[go_start:js.index("function customSetupLimits()", go_start)]
    assert "await loadSampleData();" in go_block
    assert "if (S.mode !== \"field\") await setMode(\"field\");" in go_block
    assert "if (m === \"field\" && exampleBlocksCaseFiles()) return null;" in js
    assert "function resultIsSample()" in js


def test_sample_parses_to_24_rows():
    text = SAMPLE_CSV_PATH.read_text(encoding="utf-8")
    resp = client.post("/api/field/parse_csv", json={"text": text})
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["n_used"] == 24
    assert len(data["observations"]) == 24


def test_sample_file_module_is_pure():
    script = (
        "const m = await import(" + json.dumps(SAMPLE_JS.as_uri()) + ");\n"
        "console.log(JSON.stringify({\n"
        "  name: m.SAMPLE_FILE_NAME,\n"
        "  path: m.SAMPLE_FILE_PATH,\n"
        "  rows: m.SAMPLE_FILE_ROWS,\n"
        "  line: m.SAMPLE_FILE_LINE,\n"
        "}));\n"
    )
    out = json.loads(_node(script))
    assert out["name"] == "fit-01-clean-24rows.csv"
    assert out["path"] == "tests/data/many_files_fit/fit-01-clean-24rows.csv"
    assert out["rows"] == 24
    assert out["line"] == "This is sample data from the test set. It is not your own data."
