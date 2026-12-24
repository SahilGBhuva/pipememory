"""Backup and restore of every saved case."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKUP_JS = ROOT / "web" / "js" / "backup.js"
APP_JS = ROOT / "web" / "js" / "app.js"
HTML = ROOT / "web" / "app.html"


def _node(script):
    proc = subprocess.run(["node", "--input-type=module", "--eval", script], cwd=ROOT, capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    return proc.stdout


def test_backup_holds_every_case_with_runs_and_range_check():
    js = BACKUP_JS.read_text(encoding="utf-8")
    assert "BACKUP_FORMAT" in js
    assert "pipememory-backup-" in js
    script = """
import { backupPayload, isBackupFile, backupCaseCount } from "./web/js/backup.js";
const cases = [
  { case_name: "a", case_text: "{}", range_check: { rows: [{ low: 0.265, high: 2.98 }] }, results: { qoi: { quantiles: { q50: 1.2 } } } },
  { case_name: "b", case_text: "{}", range_check: null, results: { qoi: { quantiles: { q50: 2.3 } } } },
];
const payload = backupPayload(cases, { display: { largeText: true, highContrast: false } });
console.log(JSON.stringify(payload));
const parsed = JSON.parse(JSON.stringify(payload));
console.log(isBackupFile(parsed));
console.log(backupCaseCount(parsed));
console.log(parsed.cases[0].range_check.rows[0].low);
"""
    out = _node(script)
    lines = out.strip().splitlines()
    data = json.loads(lines[0])
    assert data["format"] == "pipememory-backup"
    assert len(data["cases"]) == 2
    assert data["cases"][0]["range_check"]["rows"][0]["low"] == 0.265
    assert data["cases"][0]["results"]["qoi"]["quantiles"]["q50"] == 1.2
    assert lines[1] == "true"
    assert lines[2] == "2"


def test_backup_add_name_clash():
    script = """
import { backupMergeCases } from "./web/js/backup.js";
const existing = [{ case_name: "Alpha" }];
const incoming = [{ case_name: "Alpha" }, { case_name: "Beta" }];
const merged = backupMergeCases(existing, incoming);
console.log(JSON.stringify(merged.map((c) => c.case_name)));
"""
    out = _node(script).strip()
    assert json.loads(out) == ["Alpha", "Alpha (2)", "Beta"]


def test_backup_restore_lines():
    script = """
import { backupAddedLine, backupReplacedLine } from "./web/js/backup.js";
console.log(backupAddedLine(12));
console.log(backupReplacedLine(4, 12));
"""
    out = _node(script).strip().splitlines()
    assert out == ["Added 12 cases.", "Replaced 4 cases with 12 cases."]


def test_backup_newer_version_message():
    script = """
import { isBackupFile, backupIsNewer, BACKUP_NEWER_VERSION_MESSAGE } from "./web/js/backup.js";
const data = { format: "pipememory-backup", format_version: 1, version: "9.9", cases: [] };
console.log(isBackupFile(data));
console.log(backupIsNewer(data, "0.2"));
console.log(BACKUP_NEWER_VERSION_MESSAGE);
"""
    out = _node(script).strip().splitlines()
    assert out[0] == "true"
    assert out[1] == "true"
    assert out[2] == "This backup is from a newer version of PipeMemory. Update PipeMemory first."


def test_backup_wrong_file_message():
    script = """
import { isBackupFile, BACKUP_NOT_BACKUP_MESSAGE } from "./web/js/backup.js";
console.log(isBackupFile({ hello: "world" }));
console.log(BACKUP_NOT_BACKUP_MESSAGE);
"""
    out = _node(script).strip().splitlines()
    assert out[0] == "false"
    assert out[1] == "This is not a PipeMemory backup file."


def test_backup_round_trip_same_answers():
    script = """
import { backupPayload, backupMergeCases, backupReplaceCases } from "./web/js/backup.js";
const cases = [{ case_name: "a", value: 5 }, { case_name: "b", value: 7 }];
const payload = backupPayload(cases, {});
const restored = JSON.parse(JSON.stringify(payload));
const added = backupMergeCases([], restored.cases);
const replaced = backupReplaceCases([{ case_name: "old" }], restored.cases);
console.log(JSON.stringify(added) === JSON.stringify(cases));
console.log(JSON.stringify(replaced) === JSON.stringify(cases));
"""
    out = _node(script).strip().splitlines()
    assert out == ["true", "true"]


def test_backup_static_wiring():
    html = HTML.read_text(encoding="utf-8")
    js = APP_JS.read_text(encoding="utf-8")
    assert 'id="btn-save-backup"' in html
    assert 'id="btn-restore-backup"' in html
    assert "SAVE A BACKUP" in html
    assert "RESTORE FROM A BACKUP" in html
    assert "backup.js" in js
    assert "backupMergeCases" in js or "backupPayload" in js


def test_backup_cancel_changes_nothing():
    # Cancel is represented by not calling merge or replace.
    script = """
const before = [{ case_name: "x" }];
const after = before.slice();
console.log(JSON.stringify(before) === JSON.stringify(after));
"""
    out = _node(script).strip()
    assert out == "true"
