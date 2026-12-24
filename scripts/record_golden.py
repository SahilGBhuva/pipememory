import copy, json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
import sys
sys.path.insert(0, str(ROOT))

from tests.test_limit_units import _run, _field_body, ROWS_CSV, PLAN_BEFORE, QUANTILES_BEFORE
from tests.test_run_speed import run_case, make_obs, make_csv, CHART_KEYS
import webapp.service as S
from webapp import report as RPT

# limit_units golden
r = _run()
plain = copy.deepcopy(r)
plain.pop("runtime_s", None)
limit_golden = {
    "result": plain,
    "note": S.methods_note_text(r, version=S.APP_VERSION),
    "report": RPT.print_report_html(r, generated="2026-12-23", build="abc1234"),
    "quantiles": r["qoi"]["quantiles"],
    "p_exceed": r["qoi"]["p_exceed"],
    "plan": [(p["t_start"], p["tau"]) for p in r["plan"]],
    "observations_dl": [o["dl"] for o in r["observations"]],
}
(ROOT / "tests" / "golden_limit_units.json").write_text(json.dumps(limit_golden))

# run_speed golden
cases = [
    ("7row", make_obs(7), 3, 57.0, "lab-7.csv", {}, 3),
    ("40row", make_obs(40), 3, 57.0, "lab-40.csv", {}, 0),
]
d5 = S.parse_field_csv(make_csv(5000))
cases.append(("5000row", d5["observations"], 3, 256.0, "lab-5000.csv",
              dict(rows_read=5000, read_seconds=0.8, rows_in_file=5000, truncated=False), 3))
speed_golden = {}
for name, obs, budget, qday, dfile, nkw, wb in cases:
    got = run_case(obs, budget, qday, dfile, nkw, wb)
    res = got["result"]
    clean = {k: v for k, v in res.items() if k not in ("runtime_s", "debug_timing")}
    chart = {k: res[k] for k in CHART_KEYS}
    note = S.methods_note_text(res, data_file=dfile, **nkw)
    report = RPT.print_report_html(res, generated="2026-12-23", build="abc1234", data_file=dfile, **nkw)
    speed_golden[name] = {
        "result": clean,
        "chart": chart,
        "note": note,
        "report": report,
        "wait": got["wait"],
        "quantiles": res["qoi"]["quantiles"],
        "n_obs": res["diagnostics"]["n_obs"],
    }
(ROOT / "tests" / "golden_run_speed.json").write_text(json.dumps(speed_golden))
print("done")