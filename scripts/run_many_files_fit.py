"""Run tests/data/many_files_fit through the same path as RUN MANY FILES.

This uses webapp.service.parse_field_csv and field_analyze, exactly as the
browser table does for CSV/TXT files. It prints one line per file and the
summary line used above the table.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import webapp.service as S

FOLDER = ROOT / "tests" / "data" / "many_files_fit"

rows = []
SUPPORTED = {".csv", ".txt", ".xlsx"}
for path in sorted(FOLDER.iterdir()):
    if not path.is_file():
        continue
    if path.suffix.lower() not in SUPPORTED:
        continue
    row = {"name": path.name, "ok": False, "rows": None, "range": "-",
           "wait": "-", "mismatch": False, "reason": ""}
    try:
        text = path.read_text(encoding="utf-8")
        parsed = S.parse_field_csv(text)
        obs = parsed["observations"]
        res = S.field_analyze(
            observations=obs, budget=3, objective="qoi_var", threshold=5,
            geometry="HDPE A 3/4in", forecast_stagnation_hours=72, forecast_day=57,
        )
        q = res["qoi"]["quantiles"]
        row["ok"] = True
        row["rows"] = parsed.get("n_used", len(obs))
        row["range"] = f"{q['q05']:.2f}-{q['q95']:.2f} ug/L"
        row["mismatch"] = bool(res["diagnostics"].get("mismatch"))
        row["reason"] = "Model mismatch" if row["mismatch"] else ""
    except Exception as exc:  # noqa: BLE001 - report per-file failures like the table
        row["reason"] = str(exc)
    rows.append(row)

for r in rows:
    status = "would not load" if not r["ok"] else ("warning" if r["mismatch"] else "clean")
    print(f"{r['name']}: rows read={r['rows'] if r['rows'] is not None else '-'}, {status}"
          + (f" ({r['reason']})" if r['reason'] and status != 'clean' else ""))

done = len(rows)
clean_n = sum(r["ok"] and not r["mismatch"] for r in rows)
warn_n = sum(r["ok"] and r["mismatch"] for r in rows)
fail_n = sum(not r["ok"] for r in rows)
print(f"{done} files read. {clean_n} clean, {warn_n} with a warning, {fail_n} would not load.")
