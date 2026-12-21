"""Self-contained one-page print report for a finished PIPEMEMORY result (black text on white).

The report reuses the same plain answer block as step 3 and reads every number directly from the
forecast result, so the screen answer and the printed answer cannot drift apart. It opens with
no app menus, no 3D stage and no outside files, and can be printed on A4 or Letter or saved as PDF.
"""
from __future__ import annotations

import html as _html
import math
import re
import time

from webapp.service import (APP_VERSION, MCL_FED_UGL, OPTION_SPECS, SAMPLE_WAIT_LABEL,
                            SAMPLE_WAIT_MODEL_LIMIT, _build_answer_rests_on, _plain_num, _plain_range)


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


def _report_prob(v) -> str:
    try:
        pe = float(v)
    except (TypeError, ValueError):
        return "–"
    if not math.isfinite(pe):
        return "–"
    if pe < 1e-3:
        return "< 0.001"
    if pe > 0.999:
        return "> 0.999"
    return f"{pe:.2g}"


def _report_prob_note(v) -> str:
    try:
        pe = float(v)
    except (TypeError, ValueError):
        return ""
    if not math.isfinite(pe):
        return ""
    if pe < 1e-3:
        return " (below 0.1%)"
    if pe > 0.999:
        return " (above 99.9%)"
    return f" (about {100 * pe:.2g}%)"


def _report_duration(tau) -> str:
    """Plain words for a stagnation time: hours, and days when it is a whole number of days."""
    h = float(tau or 0) * 24.0
    if abs(h - round(h)) < 1e-6:
        whole = int(round(h))
        if whole and whole % 24 == 0:
            days = whole // 24
            return f"{days} day{'s' if days != 1 else ''} ({whole} hours)"
        return f"{whole} hour{'s' if whole != 1 else ''}"
    return f"{_report_num(h)} hours"


def _report_plan_html(state: dict) -> str:
    """Full recommended sample plan, with days and stagnation in plain words."""
    plan = state.get("plan") or []
    mode = state.get("mode")
    if plan:
        items = []
        for p in plan:
            if mode == "epa":
                day = p.get("day")
                text = f"Day {_report_num(day)}: analyse the water extracted on day {_report_num(day)}."
            else:
                day = p.get("t_start")
                day_s = _report_num(day)
                text = (f"Day {day_s}: flush the pipe on day {day_s}, let the water stand for "
                        f"{_report_duration(p.get('tau', 3.0))}, then take the first draw.")
            rank = p.get("rank")
            if rank is not None:
                text += f" Rank {_report_num(rank)}; model estimate."
            items.append(f"<li data-rank=\"{_html.escape(str(rank if rank is not None else ''))}\">"
                         f"{_report_prose(text)}</li>")
        return '<ol class="plan">' + "".join(items) + "</ol>"
    warnings = (state.get("diagnostics") or {}).get("warnings") or []
    if any(w.startswith("NO ROOM FOR NEW TESTS") for w in warnings):
        msg = "No test fits before the forecast day. A new test must finish 3 days before the forecast day."
    elif int(state.get("budget") or 0) == 0:
        msg = "No test is recommended: the lab budget is 0."
    elif mode == "epa":
        msg = "No extraction is expected to add information."
    else:
        msg = "No test is expected to add information."
    return f'<p class="plan-empty">{_report_prose(msg)}</p>'


def _report_options_on(state: dict) -> str:
    if state.get("mode") != "custom":
        return "none (this mode has no option switches)."
    short_names = {key: short for key, _, short in OPTION_SPECS}
    selected = [short_names[k] for k in ("wall_uncertain", "adaptive_sigma", "large_ensemble", "flow_uncertain", "flow_ramp")
                if state.get(k)]
    if not selected:
        return "none. All five option switches are off."
    return "; ".join(f"the {name}" for name in selected) + "."


def _report_warning_full(w: str) -> str:
    """Keep every warning sentence in full, with uppercase warning headers in plain words."""
    text = _report_units(w)
    replacements = (
        ("MODEL MISMATCH:", "Model mismatch:"),
        ("STAGNANT SOAK PROTOCOL: FLOW ANSWER BLOCKED.", "Flow answer blocked:"),
        ("WALL OPTION NOT USED.", "Wall option not used:"),
        ("NOISE OPTION NOT USED.", "Lab-noise option not used:"),
        ("LARGER ENSEMBLE OPTION NOT USED.", "Larger-ensemble option not used:"),
        ("RAMP OPTION LIMIT.", "Rising-flow limit:"),
        ("OUTSIDE MEASURED RANGE:", "Outside measured range:"),
        ("LONG HORIZON:", "Long horizon:"),
        ("NO ROOM FOR NEW TESTS:", "No room for new tests:"),
        ("STRUCTURE:", "Structure note:"),
        ("MODEL LIMIT.", "Model limit:"),
    )
    for prefix, plain in replacements:
        if text.startswith(prefix):
            rest = text[len(prefix):].lstrip()
            if rest and rest[0].isupper():
                rest = rest[0].lower() + rest[1:]
            text = plain + (" " + rest if rest else "")
            break
    if text.startswith("Posterior weight piles up at the "):
        m = re.match(r"Posterior weight piles up at the (lower|upper) edge of the (.+?) range(?:\s*\(([^)]*)\))?;(.*)$",
                     text)
        if m:
            side, var, paren, rest = m.groups()
            var = "T_exp_days" if var.startswith("T_exp") else var
            label = {"D": "Wall diffusivity D", "T_exp_days": "Exposure duration",
                     "C_exp": "Exposure concentration", "K": "Partition coefficient K",
                     "partition-coefficient": "Partition coefficient K"}.get(var, var)
            pos = "top" if side == "upper" else "bottom"
            head = f"{label} sits at the {pos} edge of its modelled range"
            if paren:
                head += f" ({paren})"
            text = f"{head};{rest}"
    return text.replace("MODEL MISMATCH", "model mismatch")


def _report_warnings(state: dict) -> list[str]:
    return [_report_warning_full(w) for w in ((state.get("diagnostics") or {}).get("warnings") or [])]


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


def _report_detection_limit(state: dict) -> str:
    raw = (state.get("diagnostics") or {}).get("dl")
    if raw is None:
        return "–"
    unit = _report_units(state.get("units", "ug/L"))
    text = f"{_report_num(raw)} {unit}"
    if state.get("mode") == "custom":
        iu = state.get("input_units", "ug/L")
        if iu and iu != "ug/L":
            factor = float(state.get("unit_factor") or (1000.0 if iu == "mg/L" else 1.0))
            try:
                text += f" ({_report_num(float(raw) / factor)} {_report_units(iu)})"
            except (TypeError, ValueError, ZeroDivisionError):
                pass
    return text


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
                  ("Forecast target", "day 27 extraction (3 days standing)"),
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
        "Research prototype and decision-support tool. It does NOT certify water as safe or replace required "
        "regulatory sampling. Scope: benzene only, polyethylene (HDPE/PEX) pipe walls only; a non-detect is not "
        "proof of absence (it is treated below the detection limit, never as zero).",
        "Physics: Haupert et al. (2023) stagnant-pipe diffusion and partitioning model; lines are assumed stagnant "
        "between flushes. Not validated for flowing networks, fittings, damaged or heat-deformed pipe, or temperature "
        "variation. " + geometry,
        "Predictions are simulated model output, not measurements; histories are generally not identifiable. "
        "Reproduces the paper's published curves and was checked on retrospective EPA lab data; no field validation. "
        "Real decisions require qualified engineers, accredited laboratories and regulators.",
        SAMPLE_WAIT_MODEL_LIMIT,
    ]


_SCENARIOS = {
    "custom": "Custom investigation",
    "epa": "EPA lab evidence",
    "field": "Field scenario",
}


def print_report_html(state: dict, generated: str | None = None, version: str = APP_VERSION,
                      build: str | None = None, case_build: str | None = None,
                      case_note: str | None = None) -> str:
    """Build a self-contained one-page report (black on white, no app menus) for a finished result."""
    if not isinstance(state, dict) or not state.get("mode") or "qoi" not in state or "diagnostics" not in state:
        raise ValueError("The report needs a finished analysis result.")
    if not build:
        from webapp.selfcheck import build_commit
        build = build_commit()
    build = str(build or "unknown")
    mode = state["mode"]
    scenario = _SCENARIOS.get(mode, "Research prototype")
    ro = state.get("answer_rests_on")
    if not isinstance(ro, dict) or not ro.get("forecast_line"):
        ro = _build_answer_rests_on(state)
    sens = ro.get("sensitivity") or {}
    sens_line = sens.get("line") or ro.get("sensitivity_line") or "Option check: not available in this result."
    qoi = state.get("qoi") or {}
    q = qoi.get("quantiles") or {}
    unit = _report_units(state.get("units", ""))
    q_rows = []
    for key, label in (("q05", "5th percentile"), ("q25", "25th percentile"), ("q50", "Median"),
                       ("q75", "75th percentile"), ("q95", "95th percentile")):
        q_rows.append(f'<div data-q="{key}"><dt>{label}</dt><dd>{_html.escape(_plain_num(q.get(key)))} '
                      f'{_html.escape(unit)}</dd></div>')
    rng = _plain_range(q.get("q05"), q.get("q95"))
    pe_raw = qoi.get("p_exceed")
    if pe_raw is None:
        pe_label = "Chance of exceeding the limit (p_exceed)"
        pe_text = "Not provided in this result."
        pe_note = ""
    else:
        threshold = qoi.get("threshold")
        if threshold is None:
            threshold = (state.get("thresholds") or {}).get("federal_mcl", MCL_FED_UGL)
        pe_label = f"Chance of exceeding {_report_num(threshold)} {unit} (p_exceed)"
        pe_text = _report_prob(pe_raw)
        pe_note = _report_prob_note(pe_raw)
    dl_text = _report_detection_limit(state)
    source = {
        "custom": "Custom investigation. Measurements were entered by the user (not verified). "
                  "Forecast and option check are simulated model output.",
        "epa": "EPA lab evidence. Measurements are public-domain EPA laboratory data (Haupert et al., 2023). "
               "The forecast is simulated model output.",
        "field": "Field scenario. Default rows are simulated unless you entered them (not verified). "
                 "The forecast is simulated model output.",
    }.get(mode, "Research prototype. The forecast is simulated model output.")
    rows_html, table_note = _report_rows_html(state)
    plan_html = _report_plan_html(state)
    warnings = _report_warnings(state)
    if warnings:
        warnings_html = ('<ol class="warnings">' +
                         "".join(f"<li>{_report_prose(w)}</li>" for w in warnings) + "</ol>")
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
    origin_html = ""
    if case_build:
        origin_html += (f'<p class="build-origin">Case file made with build <b>{_html.escape(str(case_build))}</b>; '
                        f'opened and forecast rerun with build <b>{_html.escape(build)}</b>.</p>')
    if case_note:
        origin_html += f'<p class="case-diff">Opened case check: {_report_prose(case_note)}</p>'
    css = """
@page { size: auto; margin: 7mm 9mm 6mm 9mm; }
* { box-sizing: border-box; }
html, body { margin: 0; padding: 0; background: #fff; color: #000; }
body { font-family: "Helvetica Neue", Arial, "Liberation Sans", sans-serif; font-size: 8.5pt; line-height: 1.18; }
.sheet { width: 210mm; min-height: 297mm; margin: 12px auto; padding: 7mm 9mm 6mm; background: #fff; box-shadow: 0 0 0 1px #888; }
.report-head { border-bottom: 1.1pt solid #000; padding-bottom: 2pt; margin-bottom: 3pt; }
.kicker { font-size: 6.8pt; letter-spacing: .08em; text-transform: uppercase; margin: 0 0 .8pt; }
h1 { font-size: 12.2pt; line-height: 1.13; margin: 0 0 1.2pt; font-weight: 700; }
.source { margin: 0; font-size: 7.6pt; color: #000; }
h2 { font-size: 9.4pt; line-height: 1.18; margin: 3pt 0 1.2pt; padding-bottom: .6pt; border-bottom: .6pt solid #555; }
section { break-inside: auto; }
p { margin: 1.2pt 0; }
.facts { display: grid; grid-template-columns: 1fr 1fr; gap: .8pt 8pt; margin: 0 0 1.5pt; line-height: 1.15; font-size: 8.2pt; }
.fact { display: flex; gap: 4pt; align-items: baseline; min-width: 0; }
.fact.wide { grid-column: 1 / -1; }
.facts dt { flex: 0 0 32%; font-weight: 700; }
.facts dd { margin: 0; min-width: 0; overflow-wrap: anywhere; }
table.data { width: 100%; table-layout: fixed; border-collapse: collapse; margin: .8pt 0; font-size: 7.5pt; }
table.data th, table.data td { border-bottom: .5pt solid #777; padding: .6pt 2.2pt; text-align: left; vertical-align: top; overflow-wrap: anywhere; line-height: 1.1; }
table.data th { border-bottom: .8pt solid #000; font-weight: 700; line-height: 1.1; }
table.data tr { break-inside: avoid; page-break-inside: avoid; }
table.data thead { display: table-header-group; }
.cols-custom .c-idx { width: 5%; } .cols-custom .c-day { width: 11%; } .cols-custom .c-stag { width: 14%; }
.cols-custom .c-sampled { width: 10%; } .cols-custom .c-result { width: 30%; } .cols-custom .c-dl { width: 30%; }
.cols-epa .c-day { width: 12%; } .cols-epa .c-stag { width: 22%; } .cols-epa .c-result { width: 33%; } .cols-epa .c-dl { width: 33%; }
.cols-field .c-day { width: 14%; } .cols-field .c-stag { width: 16%; } .cols-field .c-sampled { width: 10%; }
.cols-field .c-result { width: 30%; } .cols-field .c-dl { width: 30%; }
.note { font-size: 7pt; margin: .6pt 0 1.2pt; }
.quantiles { display: grid; grid-template-columns: repeat(5, 1fr); gap: 1.2pt 4pt; margin: .8pt 0 1.2pt; }
.quantiles div { border: .6pt solid #000; padding: 1.2pt 3pt; min-width: 0; }
.quantiles dt { font-size: 6.4pt; text-transform: uppercase; letter-spacing: .03em; margin-bottom: .3pt; }
.quantiles dd { margin: 0; font-size: 9.2pt; font-weight: 700; line-height: 1.1; overflow-wrap: anywhere; }
.range-line { font-size: 8.1pt; margin: 1.2pt 0; }
.metrics { display: flex; flex-wrap: wrap; gap: 1pt 14pt; margin: .8pt 0 1.2pt; }
.metrics div { display: flex; gap: 4pt; align-items: baseline; }
.metrics dt { font-size: 8pt; font-weight: 700; }
.metrics dd { margin: 0; font-size: 8.4pt; font-weight: 700; line-height: 1.15; }
.plan { font-size: 8.1pt; line-height: 1.16; margin: .4pt 0 0; padding-left: 12pt; }
.plan li { margin: 0 0 .8pt; break-inside: avoid; page-break-inside: avoid; }
.plan-empty { font-size: 8.1pt; margin: .8pt 0; }
.rests-on { line-height: 1.14; font-size: 8pt; }
.nw { white-space: nowrap; }
.rests-on p { margin: 1pt 0; }
.rests-on .option-check { border-top: .5pt solid #777; padding-top: 1.2pt; margin-top: 1.5pt; }
.warnings { margin: .4pt 0 0; padding-left: 12pt; font-size: 7.8pt; line-height: 1.14; }
.limits { margin: .4pt 0 0; padding-left: 12pt; font-size: 7.5pt; line-height: 1.14; }
.warnings li, .limits li { margin: 0 0 .7pt; break-inside: avoid; page-break-inside: avoid; }
.report-foot { border-top: 1pt solid #000; margin-top: 2.5pt; padding-top: 1.5pt; font-size: 7.2pt; line-height: 1.16; }
.foot-row { display: flex; justify-content: space-between; gap: 8pt; }
.build-origin, .case-diff { margin: .8pt 0 0; font-size: 7pt; }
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
    <p class="kicker">PIPEMEMORY · lab report · {_html.escape(scenario)}</p>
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
    <dl class="answer quantiles">{"".join(q_rows)}</dl>
    <p class="range-line"><b>90% range</b> {_html.escape(rng)} {_html.escape(unit)} (5th to 95th percentile).</p>
    <dl class="metrics">
      <div id="p-exceed"><dt>{_html.escape(pe_label)}</dt>
        <dd><span class="p-val">{_html.escape(pe_text)}</span>{_html.escape(pe_note)}</dd></div>
      <div id="detection-limit"><dt>Detection limit</dt><dd>{_html.escape(dl_text)}</dd></div>
    </dl>
    <p class="note">Simulated model output. It is not a measurement and does not certify water as safe.</p>
  </section>
  <section id="plan-section" aria-labelledby="plan-heading">
    <h2 id="plan-heading">Recommended sample plan</h2>
    {plan_html}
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
    <div class="foot-row">
      <span>PIPEMEMORY version {_html.escape(version)}</span>
      <span id="report-build">Made with build <b>{_html.escape(build)}</b></span>
      <span>Generated {_html.escape(date)}</span>
    </div>
    {origin_html}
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
