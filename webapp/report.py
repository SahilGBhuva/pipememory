"""Self-contained A4 print report for a finished PIPEMEMORY result (black text on white).

The report reuses the same plain answer block as step 3, so the screen answer and the printed
answer cannot drift apart. It opens with no app menus and can be printed or saved as PDF.
"""
from __future__ import annotations

import html as _html
import math
import re
import time

from webapp.service import (APP_VERSION, LIMITATIONS, MCL_FED_UGL, OPTION_SPECS, SAMPLE_WAIT_DEFAULT_HOURS,
                            SAMPLE_WAIT_LABEL, SAMPLE_WAIT_MODEL_LIMIT, _build_answer_rests_on, _plain_num,
                            _plain_range, _plain_warning)


def _report_units(text) -> str:
    return str(text or "").replace("ug/L", "µg/L")


def _report_prose(text) -> str:
    """Escape report prose and keep numeric ranges such as 3.16–5.50 on one line."""
    esc = _html.escape(_report_units(text))
    return re.sub(r"(\d+(?:\.\d+)?–\d+(?:\.\d+)?)", r'<span class="nw">\1</span>', esc)


def _report_num(v) -> str:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return _html.escape(str(v))
    if not math.isfinite(x):
        return "–"
    return f"{x:.4g}"


def _report_tau(tau) -> str:
    t = float(tau or 0)
    if t * 24 < 48:
        return f"{t * 24:.4g} h"
    return f"{t:.4g} d"


def _report_next_test(state: dict) -> str:
    plan = state.get("plan") or []
    mode = state.get("mode")
    if plan:
        p = plan[0]
        if mode == "epa":
            return f"Day {p['day']} extraction (ranked 1; model estimate)."
        day = float(p["t_start"])
        return (f"Day {day:g}: flush on day {day:g}, {_report_tau(p.get('tau', 3.0))} stagnation, "
                "first draw (ranked 1; model estimate).")
    warnings = (state.get("diagnostics") or {}).get("warnings") or []
    if any(w.startswith("NO ROOM FOR NEW TESTS") for w in warnings):
        return "None. No test fits before the forecast day (a test must finish 3 days before it)."
    if int(state.get("budget") or 0) == 0:
        return "None. The lab budget is 0."
    return ("None. No extraction is expected to add information." if mode == "epa"
            else "None. No test is expected to add information.")


def _report_options_on(state: dict) -> str:
    if state.get("mode") != "custom":
        return "none (this mode has no option switches)."
    short_names = {key: short for key, _, short in OPTION_SPECS}
    selected = [short_names[k] for k in ("wall_uncertain", "adaptive_sigma", "large_ensemble", "flow_uncertain", "flow_ramp")
                if state.get(k)]
    if not selected:
        return "none. All five option switches are off."
    return "; ".join(f"the {name}" for name in selected) + "."


def _report_warnings(state: dict) -> list[str]:
    out = []
    for w in (state.get("diagnostics") or {}).get("warnings") or []:
        if w.startswith("MODEL LIMIT"):
            out.append("Model limit: no option adds batch exposure (a one-time spill or soak) or a sealed outer pipe wall.")
        else:
            out.append(_plain_warning(w))
    return out


def _report_rows_html(state: dict) -> tuple[str, str]:
    mode = state.get("mode")
    if mode == "custom":
        iu = _report_units(state.get("input_units", "ug/L"))
        factor = float(state.get("unit_factor") or (1000.0 if state.get("input_units") == "mg/L" else 1.0))
        rows = []
        for i, o in enumerate(state.get("observations") or [], 1):
            sampled = o.get("sampled", True) is not False
            if sampled:
                result = "ND" if o.get("value") is None else _report_num(o["value"] / factor)
                dl = _report_num(o["dl"] / factor) if o.get("dl") is not None else "–"
            else:
                result, dl = "flush only", "–"
            rows.append(f"<tr><td>{i}</td><td>{_report_num(o['t_start'])}</td><td>{_report_num(o['tau'] * 24)}</td>"
                        f"<td>{'yes' if sampled else 'no'}</td><td>{result}</td><td>{dl}</td></tr>")
        table = ('<table class="data cols-custom"><colgroup><col class="c-idx"><col class="c-day"><col class="c-stag">'
                 '<col class="c-sampled"><col class="c-result"><col class="c-dl"></colgroup>'
                 f'<thead><tr><th>Row</th><th>Flush day</th><th>Stagnation (h)</th><th>Sampled</th>'
                 f'<th>Result ({_html.escape(iu)})</th><th>Detection limit ({_html.escape(iu)})</th></tr></thead>'
                 f'<tbody>{"".join(rows)}</tbody></table>')
        note = (f"Rows are shown in the entered unit ({_html.escape(iu)}). The forecast below is in "
                f"{_html.escape(_report_units(state.get('units', 'ug/L')))}.")
        return table, note
    if mode == "epa":
        dl = (state.get("diagnostics") or {}).get("dl")
        rows = []
        for p in state.get("points") or []:
            if p.get("role") != "observed":
                continue
            stag = "end of soak" if p.get("stagnation_days") is None else f"{_report_num(p['stagnation_days'])} d"
            rows.append(f"<tr><td>{p['day']}</td><td>{stag}</td><td>{_report_num(p.get('value'))}</td>"
                        f"<td>{_report_num(dl)}</td></tr>")
        table = ('<table class="data cols-epa"><colgroup><col class="c-day"><col class="c-stag">'
                 '<col class="c-result"><col class="c-dl"></colgroup>'
                 '<thead><tr><th>Day</th><th>Stagnation before</th><th>Measured (mg/L)</th>'
                 '<th>Detection limit (mg/L)</th></tr></thead>'
                 f'<tbody>{"".join(rows)}</tbody></table>')
        note = (f"The {_report_num(dl)} mg/L detection limit is an assumption and is the same for every row. "
                "Measured values are public-domain EPA lab data, converted to mg/L with the paper's fitted "
                "starting concentration (Table 1).")
        return table, note
    rows = []
    for o in state.get("observations") or []:
        sampled = o.get("sampled", True) is not False
        if sampled:
            result = "ND" if o.get("value") is None else _report_num(o.get("value"))
            dl = _report_num(o.get("dl")) if o.get("dl") is not None else "–"
        else:
            result, dl = "flush only", "–"
        rows.append(f"<tr><td>{_report_num(o['t_start'])}</td><td>{_report_num(o['tau'] * 24)}</td>"
                    f"<td>{'yes' if sampled else 'no'}</td><td>{result}</td><td>{dl}</td></tr>")
    table = ('<table class="data cols-field"><colgroup><col class="c-day"><col class="c-stag">'
             '<col class="c-sampled"><col class="c-result"><col class="c-dl"></colgroup>'
             '<thead><tr><th>Flush day</th><th>Stagnation (h)</th><th>Sampled</th><th>Result (µg/L)</th>'
             '<th>Detection limit (µg/L)</th></tr></thead>'
             f'<tbody>{"".join(rows)}</tbody></table>')
    note = "Values are in µg/L, the model unit. Default rows are simulated unless you entered them."
    return table, note


def _report_facts_html(state: dict) -> str:
    mode = state.get("mode")
    geom = state.get("geometry") or {}
    facts = []
    if mode == "custom":
        material = geom.get("material_label") or geom.get("material") or "polyethylene"
        wait_hours = state.get("forecast_stagnation_hours")
        if wait_hours is None:
            wait_hours = int(round(float((state.get("qoi") or {}).get("tau", 3.0)) * 24))
        facts += [("Pipe material", _html.escape(str(material))),
                  ("Inner radius", f"{_report_num(geom.get('inner_radius_cm'))} cm"),
                  ("Wall thickness", f"{_report_num(geom.get('wall_cm'))} cm"),
                  ("Units entered", _html.escape(_report_units(state.get("input_units", "ug/L")))),
                  ("Forecast day", f"day {_report_num(state.get('forecast_day'))}"),
                  (SAMPLE_WAIT_LABEL, f"{_report_num(wait_hours)} hours"),
                  ("Lab budget", f"{_report_num(state.get('budget'))} additional tests"),
                  ("Threshold", f"{_report_num((state.get('thresholds') or {}).get('federal_mcl', MCL_FED_UGL))} µg/L")]
    elif mode == "epa":
        case = state.get("case") or {}
        facts += [("Pipe", _html.escape(f"EPA {state.get('sheet', '')}: {case.get('label', '')} (Table 1 row {case.get('row', '')})")),
                  ("Inner radius", f"{_report_num(case.get('inner_radius_cm'))} cm (measured, SI Table S1)"),
                  ("Wall thickness", f"{_report_num(case.get('wall_cm'))} cm (measured, SI Table S1)"),
                  ("Observation days used", ", ".join(str(d) for d in (state.get("observed_days") or []))),
                  ("Units", "mg/L"),
                  ("Forecast target", "day 27 extraction (3-day stagnation)"),
                  ("Lab budget", f"{_report_num(state.get('budget'))} archived analyses")]
    else:
        wait_hours = state.get("forecast_stagnation_hours")
        if wait_hours is None:
            wait_hours = int(round(float((state.get("qoi") or {}).get("tau", 3.0)) * 24))
        facts += [("Pipe", _html.escape(str(geom.get("name", "polyethylene pipe")))),
                  ("Inner radius", f"{_report_num(geom.get('inner_radius_cm'))} cm"),
                  ("Wall thickness", f"{_report_num(geom.get('wall_cm'))} cm"),
                  ("Units", "µg/L"),
                  ("Forecast day", f"day {_report_num((state.get('qoi') or {}).get('t_start'))}"),
                  (SAMPLE_WAIT_LABEL, f"{_report_num(wait_hours)} hours"),
                  ("Lab budget", f"{_report_num(state.get('budget'))} additional tests"),
                  ("Threshold", f"{_report_num((state.get('qoi') or {}).get('threshold', MCL_FED_UGL))} µg/L")]
    facts.append(("Options on", _html.escape(_report_options_on(state))))
    rows = "".join(f'<div class="fact{" wide" if k == "Options on" else ""}"><dt>{_html.escape(k)}</dt><dd>{v}</dd></div>'
                   for k, v in facts)
    return f'<dl class="facts">{rows}</dl>'


def _report_model_limits(state: dict) -> list[str]:
    geometry = ("Pipe geometry and detection limits were entered by the user; they are not checked against the "
                "actual service line or a laboratory record." if state.get("mode") == "custom" else
                "Pipe geometry is from the paper's SI Table S1 (measured lab pipes); real service lines may differ. "
                "Detection limits are assumptions.")
    return [
        "Research prototype and decision-support tool. It does NOT certify water as safe, does not recommend lifting "
        "advisories, and does not replace required regulatory sampling.",
        "Scope: benzene only, polyethylene (HDPE/PEX) pipe walls only. Benzene does not represent all wildfire "
        "contaminants.",
        "Physics: Haupert et al. (2023) stagnant-pipe diffusion and partitioning model; lines are assumed stagnant "
        "between flushes. Not validated for flowing networks, fittings, damaged or heat-deformed pipe, or temperature "
        "variation.",
        geometry,
        "A non-detect is not proof of absence; it is treated as a result below the detection limit, never as zero.",
        "Predictions are model outputs (simulated), not measurements. The history is generally not identifiable; "
        "several histories fit the same data.",
        "Evidence levels: the model reproduces the paper's published curves, was checked on retrospective EPA lab data "
        "and simulated benchmarks, and has no field validation.",
        SAMPLE_WAIT_MODEL_LIMIT,
        "Real decisions require qualified engineers, accredited laboratories and regulators.",
    ]


def print_report_html(state: dict, generated: str | None = None, version: str = APP_VERSION) -> str:
    """Build a self-contained A4 report page (black on white, no app menus) for a finished result."""
    if not isinstance(state, dict) or not state.get("mode") or "qoi" not in state or "diagnostics" not in state:
        raise ValueError("The report needs a finished analysis result.")
    mode = state["mode"]
    ro = state.get("answer_rests_on")
    if not isinstance(ro, dict) or not ro.get("forecast_line"):
        ro = _build_answer_rests_on(state)
    sens = ro.get("sensitivity") or {}
    sens_line = sens.get("line") or ro.get("sensitivity_line") or "Option check: not available in this result."
    q = (state.get("qoi") or {}).get("quantiles") or {}
    unit = _report_units(state.get("units", ""))
    median = _plain_num(q.get("q50"))
    rng = _plain_range(q.get("q05"), q.get("q95"))
    next_test = _report_next_test(state)
    source = {
        "custom": "Custom investigation. Measurements were entered by the user (not verified). "
                  "Forecast and option check are simulated model output.",
        "epa": "EPA lab evidence. Measurements are public-domain EPA laboratory data (Haupert et al., 2023). "
               "The forecast is simulated model output.",
        "field": "Field scenario. Default rows are simulated unless you entered them (not verified). "
                 "The forecast is simulated model output.",
    }.get(mode, "Research prototype. The forecast is simulated model output.")
    rows_html, table_note = _report_rows_html(state)
    warnings = _report_warnings(state)
    if warnings:
        warnings_html = ('<ol class="warnings">' +
                         "".join(f"<li>{_html.escape(w)}</li>" for w in warnings) + "</ol>")
    else:
        warnings_html = "<p>No warnings.</p>"
    limits_html = ('<ul class="limits">' +
                   "".join(f"<li>{_html.escape(x)}</li>" for x in _report_model_limits(state)) + "</ul>")
    date = generated or time.strftime("%Y-%m-%d")
    block = f'''<p><b>Forecast:</b> {_report_prose(ro["forecast_line"])}</p>
      <p>{_report_prose(ro.get("options_used_line", ""))}</p>
      <p>{_report_prose(ro.get("options_blocked_line", ""))}</p>
      <p>{_report_prose(ro.get("warnings_line", ""))}</p>
      <p class="option-check">{_report_prose(sens_line)}</p>'''
    css = """
@page { size: A4; margin: 13mm 14mm 12mm 14mm; }
* { box-sizing: border-box; }
html, body { margin: 0; padding: 0; background: #fff; color: #000; }
body { font-family: "Helvetica Neue", Arial, "Liberation Sans", sans-serif; font-size: 9pt; line-height: 1.26; }
.sheet { width: 210mm; min-height: 297mm; margin: 12px auto; padding: 14mm 15mm; background: #fff; box-shadow: 0 0 0 1px #888; }
.report-head { border-bottom: 1.2pt solid #000; padding-bottom: 3pt; margin-bottom: 5pt; }
.kicker { font-size: 7.2pt; letter-spacing: .08em; text-transform: uppercase; margin: 0 0 1pt; }
h1 { font-size: 13.8pt; line-height: 1.15; margin: 0 0 2pt; font-weight: 700; }
.source { margin: 0; font-size: 8.1pt; color: #000; }
h2 { font-size: 10.6pt; line-height: 1.2; margin: 6pt 0 2.5pt; padding-bottom: 1pt; border-bottom: .6pt solid #555; }
section { break-inside: auto; }
p { margin: 2pt 0; }
.facts { display: grid; grid-template-columns: 1fr 1fr; gap: 1.4pt 9pt; margin: 0 0 3pt; line-height: 1.22; }
.fact { display: flex; gap: 4pt; align-items: baseline; min-width: 0; }
.fact.wide { grid-column: 1 / -1; }
.facts dt { flex: 0 0 30%; font-weight: 700; }
.facts dd { margin: 0; min-width: 0; overflow-wrap: anywhere; }
table.data { width: 100%; table-layout: fixed; border-collapse: collapse; margin: 2pt 0 1pt; font-size: 8.3pt; }
table.data th, table.data td { border-bottom: .5pt solid #777; padding: 1.7pt 3pt; text-align: left; vertical-align: top; overflow-wrap: anywhere; }
table.data th { border-bottom: .8pt solid #000; font-weight: 700; line-height: 1.2; }
table.data tr { break-inside: avoid; page-break-inside: avoid; }
table.data thead { display: table-header-group; }
.cols-custom .c-idx { width: 5%; } .cols-custom .c-day { width: 11%; } .cols-custom .c-stag { width: 14%; }
.cols-custom .c-sampled { width: 10%; } .cols-custom .c-result { width: 30%; } .cols-custom .c-dl { width: 30%; }
.cols-epa .c-day { width: 12%; } .cols-epa .c-stag { width: 22%; } .cols-epa .c-result { width: 33%; } .cols-epa .c-dl { width: 33%; }
.cols-field .c-day { width: 14%; } .cols-field .c-stag { width: 16%; } .cols-field .c-sampled { width: 10%; }
.cols-field .c-result { width: 30%; } .cols-field .c-dl { width: 30%; }
.note { font-size: 7.6pt; margin: 1pt 0 2pt; }
.answer { display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 2pt 9pt; margin: 1pt 0 2pt; }
.answer div { border: .6pt solid #000; padding: 2.5pt 4pt; }
.answer dt { font-size: 7.2pt; text-transform: uppercase; letter-spacing: .04em; margin-bottom: .5pt; }
.answer dd { margin: 0; font-size: 11.2pt; font-weight: 700; line-height: 1.15; }
.next-test { font-size: 9.2pt; margin: 2.5pt 0 1pt; padding: 3pt 4pt; border-left: 2.5pt solid #000; }
.rests-on { line-height: 1.24; }
.nw { white-space: nowrap; }
.rests-on p { margin: 2pt 0; }
#limits { break-inside: avoid; page-break-inside: avoid; }
.rests-on .option-check { border-top: .5pt solid #777; padding-top: 2pt; margin-top: 3pt; }
.warnings { margin: 1pt 0 0; padding-left: 13pt; font-size: 8.8pt; line-height: 1.24; }
.limits { margin: 1pt 0 0; padding-left: 13pt; font-size: 8.5pt; line-height: 1.24; }
.warnings li, .limits li { margin: 0 0 1.5pt; break-inside: avoid; page-break-inside: avoid; }
.report-foot { display: flex; justify-content: space-between; gap: 10pt; border-top: 1pt solid #000; margin-top: 5pt; padding-top: 2pt; font-size: 7.6pt; }
@media print {
  html, body { background: #fff; }
  .sheet { width: auto; min-height: 0; margin: 0; padding: 0; box-shadow: none; }
  h2 { break-after: avoid; page-break-after: avoid; }
  .report-head { break-after: avoid; page-break-after: avoid; }
}
"""
    return f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>PIPEMEMORY lab report</title>
<style>{css}</style>
</head>
<body>
<main class="sheet">
  <header class="report-head">
    <p class="kicker">PIPEMEMORY · lab report</p>
    <h1>Forecast and next test for benzene in a polyethylene pipe</h1>
    <p class="source">{_html.escape(source)}</p>
  </header>
  <section id="entered" aria-labelledby="entered-heading">
    <h2 id="entered-heading">What was entered</h2>
    {_report_facts_html(state)}
    {rows_html}
    <p class="note">{table_note}</p>
  </section>
  <section id="answer" aria-labelledby="answer-heading">
    <h2 id="answer-heading">The answer</h2>
    <dl class="answer">
      <div><dt>Median</dt><dd>{_html.escape(median)} {_html.escape(unit)}</dd></div>
      <div><dt>90% range</dt><dd>{_html.escape(rng)} {_html.escape(unit)}</dd></div>
      <div><dt>Unit</dt><dd>{_html.escape(unit)}</dd></div>
    </dl>
    <p class="next-test"><b>Next test day:</b> {_html.escape(next_test)}</p>
    <p class="note">Simulated model output. It is not a measurement and does not certify water as safe.</p>
  </section>
  <section id="rests-on" class="rests-on" aria-labelledby="rests-heading">
    <h2 id="rests-heading">{_html.escape(ro.get("title", "What this answer rests on"))}</h2>
    {block}
  </section>
  <section id="warnings" aria-labelledby="warnings-heading">
    <h2 id="warnings-heading">Full warning list</h2>
    {warnings_html}
  </section>
  <section id="limits" aria-labelledby="limits-heading">
    <h2 id="limits-heading">Model limits</h2>
    {limits_html}
  </section>
  <footer class="report-foot">
    <span>PIPEMEMORY version {_html.escape(version)}</span>
    <span>Generated {_html.escape(date)}</span>
  </footer>
</main>
<script>
window.addEventListener("load", function () {{
  if (!String(location.hash || "").includes("noprint")) {{
    setTimeout(function () {{ window.print(); }}, 150);
  }}
}});
</script>
</body>
</html>
'''
