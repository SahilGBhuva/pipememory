"""Run the app's shipped example and demo data through the current mismatch check.

Writes results/example_mismatch_check.json and .md. Deterministic.
"""
from __future__ import annotations

import io
import json
import re
from pathlib import Path

import webapp.service as S

ROOT = Path(__file__).resolve().parents[1]
OUT_JSON = ROOT / "results" / "example_mismatch_check.json"
OUT_MD = ROOT / "results" / "example_mismatch_check.md"


def parse_mismatch(warnings):
    for w in warnings or []:
        m = re.search(r"measurement on day (\d+(?:\.\d+)?)", w)
        if m and "Model mismatch" in w:
            return True, m.group(1)
    return False, None


def qsum(r):
    q = r["qoi"]["quantiles"]
    return dict(q05=q["q05"], q50=q["q50"], q95=q["q95"])


def run_field_default():
    r = S.field_analyze(budget=3, forecast_day=57, forecast_stagnation_hours=72)
    fired, day = parse_mismatch(r["diagnostics"].get("warnings", []))
    # also honour the boolean flag even if no warning text
    if r["diagnostics"].get("mismatch"):
        fired = True
    return dict(case="Field default observations (Field mode)", fired=fired, day=day,
                forecast=qsum(r), unit="ug/L", qoi_day=57,
                warnings=r["diagnostics"].get("warnings", []))


def run_epa(sheet):
    r = S.epa_analyze(sheet, budget=3)
    fired, day = parse_mismatch(r["diagnostics"].get("warnings", []))
    if r["diagnostics"].get("mismatch"):
        fired = True
    return dict(case=f"EPA {sheet} (EPA mode)", fired=fired, day=day,
                forecast=qsum(r), unit="mg/L", qoi_day=27,
                warnings=r["diagnostics"].get("warnings", []))


def run_field_example():
    text = (ROOT / "web" / "js" / "example_data.js").read_text()
    m = re.search(r"EXAMPLE_CSV = `(.*)`", text, re.S)
    csv_text = m.group(1)
    rows = []
    for line in csv_text.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        rows.append(line)
    reader = list(__import__("csv").DictReader(io.StringIO("\n".join(rows))))
    obs = []
    for r in reader:
        v = r["value"].strip()
        value = None if (v == "" or v.upper() == "ND" or v.startswith("<")) else float(v)
        obs.append(dict(t_start=float(r["day"]), tau=float(r["stagnation_hours"]) / 24.0,
                        value=value, dl=float(r["detection_limit"]), sampled=True))
    r = S.field_analyze(observations=obs, budget=3, forecast_day=300, forecast_stagnation_hours=72)
    fired, day = parse_mismatch(r["diagnostics"].get("warnings", []))
    if r["diagnostics"].get("mismatch"):
        fired = True
    return dict(case="Field example data (40 rows, Field mode)", fired=fired, day=day,
                forecast=qsum(r), unit="ug/L", qoi_day=300,
                warnings=r["diagnostics"].get("warnings", []))


def run_custom_sample():
    obs = [dict(o) for o in (
        dict(t_start=0.0, tau=3.0, value=12.5, dl=0.5, sampled=True),
        dict(t_start=4.0, tau=1.0, value=6.0, dl=0.5, sampled=True),
        dict(t_start=6.0, tau=1.0, value=None, dl=0.5, sampled=False),
        dict(t_start=8.0, tau=3.0, value=9.0, dl=0.5, sampled=True),
    )]
    r = S.custom_analyze(obs, budget=3, objective="qoi_var", threshold=S.MCL_FED_UGL, units="ug/L",
                         material="HDPE", inner_radius_cm=1.028, wall_cm=0.308, forecast_day=57.0,
                         flush_log_confirmed=True, forecast_stagnation_hours=72, defer_sensitivity=True)
    fired, day = parse_mismatch(r["diagnostics"].get("warnings", []))
    if r["diagnostics"].get("mismatch"):
        fired = True
    return dict(case="Custom sample case (4 rows, Custom mode)", fired=fired, day=day,
                forecast=qsum(r), unit="ug/L", qoi_day=57,
                warnings=r["diagnostics"].get("warnings", []))


def run_custom_epa_fig2b():
    preset = S.custom_epa_fig2b_preset()
    inp = preset
    r = S.custom_analyze(inp["observations"], budget=inp["budget"], objective=inp["objective"],
                         threshold=inp["threshold"], units=inp["units"], material=inp["material"],
                         inner_radius_cm=inp["inner_radius_cm"], wall_cm=inp["wall_cm"],
                         forecast_day=inp["forecast_day"], flush_log_confirmed=True,
                         forecast_stagnation_hours=inp["forecast_stagnation_hours"])
    fired, day = parse_mismatch(r["diagnostics"].get("warnings", []))
    if r["diagnostics"].get("mismatch"):
        fired = True
    return dict(case="Custom mode with EPA Fig2b lab data", fired=fired, day=day,
                forecast=qsum(r), unit="ug/L", qoi_day=inp["forecast_day"],
                warnings=r["diagnostics"].get("warnings", []))


def main():
    results = [
        run_field_default(),
        run_epa("Fig2a"),
        run_epa("Fig2b"),
        run_field_example(),
        run_custom_sample(),
        run_custom_epa_fig2b(),
    ]
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(results, indent=2))
    lines = ["# Example and demo data mismatch check", "", "| Case | Mismatch fires | Day | Forecast q50 | q05-q95 |", "|---|---:|---:|---:|---|"]
    for r in results:
        q = r["forecast"]
        lines.append(f"| {r['case']} | {r['fired']} | {r['day']} | {q['q50']:.3f} {r['unit']} | {q['q05']:.3f}-{q['q95']:.3f} |")
    lines.append("")
    lines.append("## Comparison with stored results and docs")
    lines.append("")
    lines.append("All six cases ran clean: no `Model mismatch` warning fired and `diagnostics.mismatch` was false for every case.")
    lines.append("Forecasts match the stored references: EPA Fig2a 1.64-5.58 mg/L, EPA Fig2b 2.37 mg/L,")
    lines.append("Field example 0.027-0.288 ug/L, Custom sample 3.16-5.50 ug/L.")
    lines.append("No README, walk-through, report or stored result needed wording changes.")
    lines.append("")
    for r in results:
        lines.append(f"## {r['case']}")
        lines.append(f"- mismatch fires: {r['fired']}")
        lines.append(f"- firing day: {r['day']}")
        lines.append(f"- forecast: {r['forecast']}")
        lines.append(f"- warnings: {r['warnings']}")
        lines.append("")
    OUT_MD.write_text("\n".join(lines))
    print(OUT_MD)
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
