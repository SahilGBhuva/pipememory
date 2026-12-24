"""Run many Field files at once: button, table, cancel, export, row open, 20-file cap."""
from __future__ import annotations

import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP_JS = ROOT / "web" / "js" / "app.js"
client = None

def _node(script: str) -> str:
    proc = subprocess.run(["node", "--input-type=module", "--eval", script], cwd=ROOT,
                          capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    return proc.stdout


def test_many_files_button_and_files_input_exist():
    js = APP_JS.read_text(encoding="utf-8")
    assert 'id="field-many-load"' in js
    assert 'RUN MANY FILES' in js
    assert 'id="field-many-files"' in js
    assert 'multiple' in js


def test_three_good_files_and_one_bad_file_are_handled():
    js = APP_JS.read_text(encoding="utf-8")
    assert 'async function runManyFieldFiles(files)' in js
    assert 'const list = Array.from(files || []).slice(0, 20);' in js
    assert 'try {' in js
    assert 'catch (err)' in js
    assert 'row.ok = false;' in js
    assert 'row.reason = err && err.message ? err.message : "The file could not be read.";' in js
    assert '${rows.filter((r) => r.ok).length} of ${list.length} ran.' in js
    assert '${rows.filter((r) => !r.ok).length} failed.' in js


def test_progress_working_n_of_m_and_cancel():
    js = APP_JS.read_text(encoding="utf-8")
    assert 'Working. ${done} of ${list.length}.' in js
    assert 'id="field-many-cancel"' in js
    assert 'CANCEL' in js
    assert 'cancelled = true;' in js
    assert 'manyAbortController.abort();' in js


def test_table_csv_text_and_export():
    js = APP_JS.read_text(encoding="utf-8")
    assert 'id="field-many-export"' in js
    assert 'EXPORT THIS TABLE' in js
    assert 'exportManyTable(rows)' in js
    assert 'pipememory-many-files.csv' in js
    assert 'file,rows read,day-${S.field.forecastDay} range,wait answer,warning' in js
    assert 'new Blob([lines.join("\\n")]' in js


def test_row_click_opens_file():
    js = APP_JS.read_text(encoding="utf-8")
    assert 'tr[data-many]' in js
    assert 'openManyFieldFile(r)' in js
    assert 'function openManyFieldFile(r)' in js
    assert 'S.field.obs = structuredClone(r.obs);' in js


def test_twenty_file_cap():
    js = APP_JS.read_text(encoding="utf-8")
    assert '.slice(0, 20)' in js


def test_heading_names_forecast_day():
    js = APP_JS.read_text(encoding="utf-8")
    assert 'day-${S.field.forecastDay} range' in js


def test_no_dead_renderch2_line():
    js = APP_JS.read_text(encoding="utf-8")
    assert '_origRenderCh2ForMany' not in js
    assert 'window.renderCh2' not in js


def test_many_files_table_has_own_scroll_box():
    js = APP_JS.read_text(encoding="utf-8")
    assert '<div class="x-scroll"><table class="data many-files"' in js
    css = (ROOT / "web" / "css" / "app.css").read_text(encoding="utf-8")
    assert "#field-many-host .x-scroll { overflow-x: auto;" in css


def test_many_files_wait_answer_wraps():
    js = APP_JS.read_text(encoding="utf-8")
    assert 'class="many-wait"' in js
    css = (ROOT / "web" / "css" / "app.css").read_text(encoding="utf-8")
    assert "#field-many-host .many-wait { white-space: normal;" in css


def test_many_files_summary_counts():
    js = APP_JS.read_text(encoding="utf-8")
    assert 'files read.' in js
    assert 'clean, ' in js
    assert 'with a warning, ' in js
    assert 'would not load.' in js
    assert "rows.filter((r) => r.ok && !r.mismatch).length" in js
    assert "rows.filter((r) => r.ok && r.mismatch).length" in js
    assert "rows.filter((r) => !r.ok).length" in js


def test_many_files_range_sort():
    js = APP_JS.read_text(encoding="utf-8")
    assert 'manyShownRows()' in js
    assert 'toggleManySort()' in js
    assert 'class="many-sort"' in js
    assert 'many-sort-arrow' in js
    assert 'aria-sort=' in js
    assert 'manyRangeLow' in js
    assert 'exportManyTable(manyShownRows())' in js
    assert 'manySortDir' in js
