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

from webapp import casefile as CF
from webapp.service import (APP_VERSION, FIG2_CSV, MCL_FED_UGL, OPTION_SPECS, SAMPLE_WAIT_LABEL,
                            SAMPLE_WAIT_MODEL_LIMIT, _build_answer_rests_on, _methods_data_file,
                            _plain_meaning, _plain_num, _plain_range, field_limit_unit, methods_note_text)

P_EXCEED_MISSING_REASON = (
    "EPA lab evidence has no drinking-water threshold and uses the lab-soak mg/L scale, "
    "so it does not give p_exceed."
)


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
        ("Model mismatch:", "Model mismatch:"),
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


def _report_rows_html(state: dict, limit_unit=None) -> tuple[str, str]:
    mode = state.get("mode")
    field_mg = field_limit_unit(limit_unit) == "mg/L"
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
            if o.get("dl") is None:
                dl = "–"
            elif field_mg:
                dl = _report_num(float(o.get("dl")) / 1000.0)
            else:
                dl = _report_num(o.get("dl"))
        else:
            result, dl = "flush only", "–"
        rows.append(f"<tr><td>{_report_num(o['t_start'])}</td><td>{_report_num(o['tau'] * 24)}</td>"
                    f"<td>{'yes' if sampled else 'no'}</td><td>{result}</td><td>{dl}</td></tr>")
    dl_unit = "mg/L" if field_mg else "µg/L"
    table = ('<table class="data cols-field"><colgroup><col class="c-day"><col class="c-stag">'
             '<col class="c-sampled"><col class="c-result"><col class="c-dl"></colgroup>'
             '<thead><tr><th>Flush day</th><th>Stagnation (h)</th><th>Sampled</th><th>Result (µg/L)</th>'
             f'<th>Detection limit ({dl_unit})</th></tr></thead>'
             f'<tbody>{"".join(rows)}</tbody></table>')
    if field_mg:
        note = ("Values are in µg/L, the model unit. Detection limits are shown in mg/L, the unit you entered "
                "(1 mg/L = 1000 µg/L). Default rows are simulated unless you entered them.")
    else:
        note = "Values are in µg/L, the model unit. Default rows are simulated unless you entered them."
    return table, note


def _report_detection_limit(state: dict, limit_unit=None) -> str:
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
    elif state.get("mode") == "field" and field_limit_unit(limit_unit) == "mg/L":
        try:
            text += f" ({_report_num(float(raw) / 1000.0)} mg/L)"
        except (TypeError, ValueError, ZeroDivisionError):
            pass
    return text


def _report_facts_html(state: dict, limit_unit=None) -> str:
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
                  ("Units", "µg/L")]
        if field_limit_unit(limit_unit) == "mg/L":
            facts.append(("Detection limit unit", "mg/L (1 mg/L = 1000 µg/L)"))
        facts += [("Forecast day", f"day {_report_num((state.get('qoi') or {}).get('t_start'))}"),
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


LIMITS_TITLE = "Limits"
LIMITS_SECTIONS = (
    {"heading": "What the tool does", "kind": "p",
     "text": "It reads the Field rows and shows the day forecast range in µg/L for the chosen forecast day and sample wait. "
             "It also ranks the next test to run and explains why."},
    {"heading": "What it assumes", "kind": "list", "items": (
        "The rows are from the same water and use the same lab method.",
        "Flow and mixing do not change in a way the Field rows do not show.",
        "The detection limit on each row is correct. A result below the detection limit is a non-detect, not zero.",
        "The Field table is complete and the flush log is confirmed when you tick the flush log box.",
    )},
    {"heading": "What it cannot tell you", "kind": "list", "items": (
        "It cannot tell you about a sample from another place or another lab method.",
        "It cannot tell you anything when there are fewer than 6 points.",
        "It cannot tell you the cause of a change in the day forecast range.",
        "It cannot tell you the true benzene level outside the day forecast range in µg/L.",
    )},
    {"heading": "When to look again", "kind": "p",
     "text": "A day forecast range, a sample wait or a value near the detection limit needs more samples before a decision. "
             "The Data warnings under the Field table say when the data is thin."},
)


def limits_plain_text() -> str:
    """Fixed limits words as plain text, shared by copy and print."""
    blocks = [LIMITS_TITLE]
    for section in LIMITS_SECTIONS:
        if section["kind"] == "list":
            body = "\n".join("- " + item for item in section["items"])
        else:
            body = section["text"]
        blocks.append(f"{section['heading']}\n{body}")
    return "\n\n".join(blocks)


def print_limits_html() -> str:
    """Self-contained print page with only the fixed Limits text, using the report print path."""
    sections = []
    for index, section in enumerate(LIMITS_SECTIONS, 1):
        heading_id = f"limits-print-{index}-heading"
        if section["kind"] == "list":
            body = '<ul>' + "".join(f"<li>{_html.escape(item)}</li>" for item in section["items"]) + '</ul>'
        else:
            body = f'<p>{_html.escape(section["text"])}</p>'
        sections.append(f'<section aria-labelledby="{heading_id}">'
                        f'<h2 id="{heading_id}">{_html.escape(section["heading"])}</h2>{body}</section>')
    css = """
@page { size: auto; margin: 14mm 16mm; }
* { box-sizing: border-box; }
html, body { margin: 0; padding: 0; background: #fff; color: #000; }
body { font-family: "Helvetica Neue", Arial, "Liberation Sans", sans-serif; font-size: 10.5pt; line-height: 1.35; }
.sheet { max-width: 21cm; width: 100%; min-height: 297mm; margin: 12px auto; padding: 14mm 16mm; background: #fff; box-shadow: 0 0 0 1px #888; }
h1 { font-size: 20pt; line-height: 1.15; margin: 0 0 4pt; font-weight: 700; }
section { margin: 0 0 12pt; break-inside: avoid; page-break-inside: avoid; }
h2 { font-size: 12pt; line-height: 1.2; margin: 0 0 3pt; padding-bottom: 1pt; border-bottom: .6pt solid #555; }
p { margin: 0; }
ul { margin: 0; padding-left: 16pt; }
li { margin: 0 0 3pt; }
li:last-child { margin-bottom: 0; }
@media screen and (max-width: 820px) {
  body { font-size: 12pt; line-height: 1.4; }
  .sheet { width: auto; min-height: 0; margin: 0; padding: 14px 14px 20px; box-shadow: none; }
}
@media print {
  html, body { background: #fff; }
  .sheet { width: auto; min-height: 0; margin: 0; padding: 0; box-shadow: none; }
  h1, h2 { break-after: avoid; page-break-after: avoid; }
}
"""
    return f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>PIPEMEMORY limits</title>
<style>{css}</style>
</head>
<body>
<main class="sheet">
  <h1 id="limits-print-h">{_html.escape(LIMITS_TITLE)}</h1>
  {"".join(sections)}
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


def _report_chart_num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(float(v))


def _report_chart_model(state: dict) -> dict | None:
    """Chart data from the same result fields the on-screen chart reads."""
    if not isinstance(state, dict):
        return None
    mode = state.get("mode")
    epa = mode == "epa"
    qoi = state.get("qoi") if isinstance(state.get("qoi"), dict) else {}
    quant = qoi.get("quantiles") if isinstance(qoi.get("quantiles"), dict) else {}
    q05, q95 = quant.get("q05"), quant.get("q95")
    if not (_report_chart_num(q05) and _report_chart_num(q95)):
        return None
    unit = "mg/L" if state.get("units") == "mg/L" else "µg/L"
    if epa:
        if _report_chart_num(qoi.get("day")):
            forecast_day = float(qoi["day"])
        elif _report_chart_num(qoi.get("t_start")):
            forecast_day = float(qoi["t_start"])
        else:
            forecast_day = 27.0
    else:
        raw_day = qoi.get("t_start") if _report_chart_num(qoi.get("t_start")) else state.get("forecast_day")
        if not _report_chart_num(raw_day):
            return None
        forecast_day = float(raw_day)
    points = []
    if epa:
        rows = state.get("points") if isinstance(state.get("points"), list) else []
        for p in rows:
            if not isinstance(p, dict) or p.get("role") != "observed":
                continue
            if _report_chart_num(p.get("day")) and _report_chart_num(p.get("value")):
                points.append({"x": float(p["day"]), "y": float(p["value"]), "nd": False})
        if _report_chart_num(qoi.get("measured")):
            for p in rows:
                if isinstance(p, dict) and p.get("role") == "target" and _report_chart_num(p.get("day")):
                    points.append({"x": float(p["day"]), "y": float(qoi["measured"]), "nd": False})
    else:
        obs = state.get("observations") if isinstance(state.get("observations"), list) else []
        for o in obs:
            if not isinstance(o, dict) or o.get("sampled", True) is False:
                continue
            if not (_report_chart_num(o.get("t_start")) and _report_chart_num(o.get("tau"))):
                continue
            nd = o.get("value") is None
            y = o.get("dl") if nd else o.get("value")
            if not _report_chart_num(y):
                continue
            points.append({"x": float(o["t_start"]) + float(o["tau"]), "y": float(y), "nd": nd})
    if epa:
        xs_raw = state.get("days") if isinstance(state.get("days"), list) else []
        xs = [float(x) if _report_chart_num(x) else None for x in xs_raw]
    else:
        disp = state.get("display") if isinstance(state.get("display"), list) else []
        xs = []
        for d in disp:
            if isinstance(d, dict) and _report_chart_num(d.get("t_start")) and _report_chart_num(d.get("tau")):
                xs.append(float(d["t_start"]) + float(d["tau"]))
            else:
                xs.append(None)
    bands = state.get("bands") if isinstance(state.get("bands"), dict) else {}
    q50 = bands.get("q50") if isinstance(bands.get("q50"), list) else []
    line = []
    for x, y in zip(xs, q50):
        if _report_chart_num(x) and _report_chart_num(y):
            line.append({"x": float(x), "y": float(y)})
    if not line:
        return None
    rng = _plain_range(q05, q95)
    return {
        "mode": str(mode or ""), "unit": unit, "forecast_day": forecast_day,
        "q05": float(q05), "q95": float(q95), "range_text": rng,
        "summary": f"Forecast: day {_report_num(forecast_day)} · 90% range {rng} {unit} (simulated).",
        "points": points, "line": line,
        "x_label": "Time (days)", "y_label": f"Benzene in water ({unit})",
    }


def _chart_nice_step(span: float, count: int) -> float:
    raw = span / max(1, count)
    if not raw > 0:
        return 1.0
    mag = 10.0 ** math.floor(math.log10(raw))
    f = raw / mag
    nice = 1.0 if f <= 1 else 2.0 if f <= 2 else 2.5 if f <= 2.5 else 5.0 if f <= 5 else 10.0
    return nice * mag


def _chart_linear_ticks(lo: float, hi: float, count: int) -> list[float]:
    step = _chart_nice_step(hi - lo, count)
    start = math.ceil((lo - step * 1e-9) / step) * step
    out = []
    v = start
    while v <= hi + step * 1e-6 and len(out) < 16:
        out.append(round(v, 10))
        v += step
    return out


def _chart_log_ticks(lo: float, hi: float) -> list[float]:
    lo_pow, hi_pow = math.floor(math.log10(lo)), math.ceil(math.log10(hi))
    vals = []
    for p in range(lo_pow, hi_pow + 1):
        for mul in (1, 2, 5):
            v = mul * (10.0 ** p)
            if lo * 0.999 <= v <= hi * 1.001:
                vals.append(float(f"{v:.12g}"))
    if len(vals) < 2:
        return [float(f"{10 ** (math.log10(lo) + (math.log10(hi) - math.log10(lo)) * i / 3):.3g}")
                for i in range(4)]
    if len(vals) <= 5:
        return vals
    keep = []
    for v in vals:
        if not keep or v / keep[-1] > 1.8:
            keep.append(v)
    if keep and vals[-1] / keep[-1] > 1.15:
        keep.append(vals[-1])
    return keep[:6]


def _chart_fmt_tick(v) -> str:
    if not _report_chart_num(v):
        return ""
    a = abs(float(v))
    if a == 0:
        return "0"
    if a >= 1000 or a < 0.01:
        mant, exp = f"{float(v):.0e}".split("e")
        return f"{mant}e{int(exp)}"
    return f"{float(v):.3g}"


def _report_chart_svg(state: dict) -> str:
    """Plain inline SVG chart, dark ink on white, dashed forecast line, no outside file."""
    model = _report_chart_model(state)
    if not model:
        return ""
    W, H = 680.0, 300.0
    x0, x1, y0, y1 = 64.0, 662.0, 16.0, 218.0
    pw, ph = x1 - x0, y1 - y0
    all_x = [p["x"] for p in model["line"]] + [p["x"] for p in model["points"]] + [model["forecast_day"]]
    x_min, x_max = min(all_x), max(all_x)
    if x_min >= 0:
        x_min = 0.0
    if x_max <= x_min:
        x_max = x_min + 1.0
    x_max += max(1.0, x_max - x_min) * 0.05

    def sx(v):
        return x0 + ((v - x_min) / (x_max - x_min)) * pw

    ys = [p["y"] for p in model["line"]] + [p["y"] for p in model["points"]] + [model["q05"], model["q95"]]
    ymin_raw, ymax_raw = min(ys), max(ys)
    use_log = bool(ys) and all(v > 0 for v in ys) and (ymin_raw == ymax_raw or ymax_raw / ymin_raw > 1.12)
    if use_log:
        y_min, y_max = ymin_raw * 0.8, ymax_raw * 1.25
        if y_max / y_min < 1.2:
            y_min, y_max = ymin_raw * 0.7, ymax_raw * 1.4
        lmin, lmax = math.log10(y_min), math.log10(y_max)

        def sy(v):
            return y1 - ((math.log10(max(v, y_min)) - lmin) / (lmax - lmin)) * ph

        y_ticks = _chart_log_ticks(y_min, y_max)
    else:
        pad = max(abs(ymax_raw) * 0.08, 0.01)
        y_min = max(0.0, ymin_raw - pad) if ymin_raw >= 0 else ymin_raw - pad
        y_max = ymax_raw + pad
        if y_max <= y_min:
            y_max = y_min + 1.0

        def sy(v):
            return y1 - ((v - y_min) / (y_max - y_min)) * ph

        y_ticks = _chart_linear_ticks(y_min, y_max, 4)

    def clamp_x(v):
        return max(x0, min(x1, sx(v)))

    def clamp_y(v):
        return max(y0, min(y1, sy(v)))

    x_ticks = _chart_linear_ticks(x_min, x_max, 6)
    font = ' font-family="Helvetica, Arial, sans-serif"'
    parts = [
        f'<svg viewBox="0 0 {int(W)} {int(H)}" role="img" aria-labelledby="report-chart-title report-chart-desc" style="display:block;width:100%;max-width:100%;height:auto;background:#fff">',
        '<title id="report-chart-title">Result chart</title>',
        f'<desc id="report-chart-desc">{_html.escape(model["summary"])} Measured results as dots; the simulated forecast curve is a dashed line.</desc>',
        f'<rect x="0" y="0" width="{int(W)}" height="{int(H)}" fill="#fff"/>',
    ]
    for tv in y_ticks:
        yy = clamp_y(tv)
        parts.append(f'<line x1="{x0:.1f}" y1="{yy:.1f}" x2="{x1:.1f}" y2="{yy:.1f}" stroke="#d8d5cd" stroke-width="1"/>')
    parts.append(f'<line x1="{x0:.1f}" y1="{y0:.1f}" x2="{x0:.1f}" y2="{y1:.1f}" stroke="#2b302d" stroke-width="1"/>')
    parts.append(f'<line x1="{x0:.1f}" y1="{y1:.1f}" x2="{x1:.1f}" y2="{y1:.1f}" stroke="#2b302d" stroke-width="1"/>')
    for tv in y_ticks:
        yy = clamp_y(tv)
        parts.append(f'<line x1="{x0 - 4:.1f}" y1="{yy:.1f}" x2="{x0:.1f}" y2="{yy:.1f}" stroke="#2b302d" stroke-width="1"/>')
        parts.append(f'<text x="{x0 - 7:.1f}" y="{yy:.1f}" text-anchor="end" dominant-baseline="middle" font-size="11" fill="#1b1f1c"{font}>{_html.escape(_chart_fmt_tick(tv))}</text>')
    for tv in x_ticks:
        xx = clamp_x(tv)
        parts.append(f'<line x1="{xx:.1f}" y1="{y1:.1f}" x2="{xx:.1f}" y2="{y1 + 4:.1f}" stroke="#2b302d" stroke-width="1"/>')
        parts.append(f'<text x="{xx:.1f}" y="{y1 + 8:.1f}" text-anchor="middle" dominant-baseline="hanging" font-size="11" fill="#1b1f1c"{font}>{_html.escape(_chart_fmt_tick(tv))}</text>')
    parts.append(f'<text x="{x0 + pw / 2:.1f}" y="{H - 22:.1f}" text-anchor="middle" font-size="11.5" fill="#1b1f1c"{font}>{_html.escape(model["x_label"])}</text>')
    parts.append(f'<text x="0" y="0" transform="translate(15 {y0 + ph / 2:.1f}) rotate(-90)" text-anchor="middle" dominant-baseline="middle" font-size="11.5" fill="#1b1f1c"{font}>{_html.escape(model["y_label"])}</text>')
    pts = " ".join(f"{clamp_x(p['x']):.1f},{clamp_y(p['y']):.1f}" for p in model["line"])
    parts.append(f'<polyline class="forecast-line" fill="none" stroke="#1b1f1c" stroke-width="2" stroke-linejoin="round" stroke-linecap="round" stroke-dasharray="7 4" points="{pts}"/>')
    for p in model["points"]:
        cx, cy = clamp_x(p["x"]), clamp_y(p["y"])
        if p["nd"]:
            parts.append(f'<circle class="non-detect-point" cx="{cx:.1f}" cy="{cy:.1f}" r="4" fill="#ffffff" stroke="#1b1f1c" stroke-width="1.8"/>')
        else:
            parts.append(f'<circle class="measured-point" cx="{cx:.1f}" cy="{cy:.1f}" r="4" fill="#1b1f1c"/>')
    parts.append("</svg>")
    return "".join(parts)


def _report_chart_html(state: dict) -> str:
    model = _report_chart_model(state)
    svg = _report_chart_svg(state)
    if not model or not svg:
        return ""
    return (
        '  <section id="report-chart" aria-labelledby="report-chart-heading">\n'
        '    <h2 id="report-chart-heading">Forecast chart</h2>\n'
        f'    {svg}\n'
        f'    <p class="chart-summary">{_html.escape(model["summary"])}</p>\n'
        '    <p class="chart-key">Measured result: filled circle. Non-detect: open circle at the detection limit. '
        'Forecast: dashed line (simulated).</p>\n'
        '  </section>\n'
    )


def _report_data_source_line(state: dict, data_file: str | None, sample: bool) -> str:
    name = _methods_data_file(data_file)
    if name:
        text = f"<b>Data came from:</b> {_html.escape(name)}"
    elif state.get("mode") == "epa":
        text = f"<b>Data came from:</b> {_html.escape(FIG2_CSV.name)} (EPA lab data file)"
    elif sample:
        text = "<b>Data came from:</b> built-in sample case (no data file)"
    else:
        text = "<b>Data came from:</b> no data file (values entered or simulated in the app)"
    return f'<p class="data-source" id="data-source-line">{text}</p>'


def _range_check_html(range_check) -> str:
    if not isinstance(range_check, dict):
        return ""
    rows = range_check.get("rows")
    if not isinstance(rows, list) or not rows:
        return ""
    made_on = range_check.get("madeOn") or range_check.get("made_on")
    settings_changed = bool(range_check.get("settingsChanged") or range_check.get("settings_changed"))
    cells = []
    lows = []
    highs = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        label = _html.escape(str(row.get("label", "")))
        low = row.get("low", row.get("q05"))
        high = row.get("high", row.get("q95"))
        try:
            lows.append(float(low)); highs.append(float(high))
        except (TypeError, ValueError):
            pass
        cells.append(f"<tr><td>{label}</td><td>{_html.escape(_plain_num(low))}</td><td>{_html.escape(_plain_num(high))}</td></tr>")
    if not cells:
        return ""
    html = ['<section id="range-check" aria-labelledby="range-check-heading">',
            '<h2 id="range-check-heading">How solid is this range?</h2>',
            '<table class="data"><thead><tr><th>case</th><th>low</th><th>high</th></tr></thead><tbody>',
            *cells, '</tbody></table>']
    if made_on:
        html.append(f'<p class="note">Range check on {_html.escape(str(made_on))}.</p>')
    if settings_changed:
        html.append('<p class="note">Settings changed since this check.</p>')
    if lows and highs:
        html.append(f'<p class="note">The range moves from {_html.escape(_plain_num(min(lows)))} to '
                    f'{_html.escape(_plain_num(max(highs)))} µg/L when these change.</p>')
    html.append('</section>')
    return "\n".join(html)


def print_report_html(state: dict, generated: str | None = None, version: str = APP_VERSION,
                      build: str | None = None, case_build: str | None = None,
                      case_note: str | None = None, data_file: str | None = None,
                      sample: bool = False, rows_read=None, read_seconds=None,
                      rows_in_file=None, truncated: bool = False, report_file: bool = False,
                      limit_unit: str | None = None, range_check=None) -> str:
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
    range_check_html = _range_check_html(range_check)
    what_this_means = _plain_meaning(state, range_check)
    pe_raw = qoi.get("p_exceed")
    pe_why = ""
    if pe_raw is None:
        pe_label = "Chance of exceeding the limit (p_exceed)"
        pe_text = "Not provided in this result."
        pe_note = ""
        if mode == "epa":
            pe_why = P_EXCEED_MISSING_REASON
    else:
        threshold = qoi.get("threshold")
        if threshold is None:
            threshold = (state.get("thresholds") or {}).get("federal_mcl", MCL_FED_UGL)
        pe_label = f"Chance of exceeding {_report_num(threshold)} {unit} (p_exceed)"
        pe_text = _report_prob(pe_raw)
        pe_note = _report_prob_note(pe_raw)
    dl_text = _report_detection_limit(state, limit_unit=limit_unit)
    source = {
        "custom": "Custom investigation. Measurements were entered by the user (not verified). "
                  "Forecast and option check are simulated model output.",
        "epa": "EPA lab evidence. Measurements are public-domain EPA laboratory data (Haupert et al., 2023). "
               "The forecast is simulated model output.",
        "field": "Field scenario. Default rows are simulated unless you entered them (not verified). "
                 "The forecast is simulated model output.",
    }.get(mode, "Research prototype. The forecast is simulated model output.")
    methods_note = methods_note_text(state, version=version, data_file=data_file, sample=sample,
                                     rows_read=rows_read, read_seconds=read_seconds,
                                     rows_in_file=rows_in_file, truncated=truncated, limit_unit=limit_unit)
    rows_html, table_note = _report_rows_html(state, limit_unit=limit_unit)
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
.sheet { max-width: 21cm; width: 100%; min-height: 297mm; margin: 12px auto; padding: 7mm 9mm 6mm; background: #fff; box-shadow: 0 0 0 1px #888; }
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
@media screen and (max-width: 820px) {
  body { font-size: 10pt; line-height: 1.3; }
  .sheet { width: auto; min-height: 0; margin: 0; padding: 12px 12px 18px; box-shadow: none; }
  .facts { grid-template-columns: 1fr; }
  .quantiles { grid-template-columns: repeat(2, 1fr); }
  .foot-row { flex-direction: column; gap: 2pt; }
  table.data { table-layout: auto; font-size: 9pt; }
  table.data th, table.data td { overflow-wrap: break-word; }
}
@media print {
  html, body { background: #fff; }
  .sheet { width: auto; min-height: 0; margin: 0; padding: 0; box-shadow: none; }
  h2 { break-after: avoid; page-break-after: avoid; }
  .report-head { break-after: avoid; page-break-after: avoid; }
}
"""
    page = f'''<!doctype html>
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
    {_report_facts_html(state, limit_unit=limit_unit)}
    {rows_html}
    <p class="note">{table_note}</p>
  </section>
  <section id="answer" aria-labelledby="answer-heading">
    <h2 id="answer-heading">The answer</h2>
    <dl class="answer quantiles">{"".join(q_rows)}</dl>
    <p class="range-line"><b>90% range</b> {_html.escape(rng)} {_html.escape(unit)} (5th to 95th percentile).</p>{range_check_html and (chr(10) + "    " + range_check_html) or ""}
    <section id="what-this-means" aria-labelledby="what-this-means-heading">
      <h2 id="what-this-means-heading">WHAT THIS MEANS</h2>
      <p>{_html.escape(_report_units(what_this_means))}</p>
    </section>
    <dl class="metrics">
      <div id="p-exceed"><dt>{_html.escape(pe_label)}</dt>
        <dd><span class="p-val">{_html.escape(pe_text)}</span>{_html.escape(pe_note)}</dd></div>
      <div id="detection-limit"><dt>Detection limit</dt><dd>{_html.escape(dl_text)}</dd></div>
    </dl>
    {f'<p class="note" id="p-exceed-why">{_html.escape(pe_why)}</p>' if pe_why else ''}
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
  <section id="methods-note" aria-labelledby="methods-note-heading">
    <h2 id="methods-note-heading">Methods note</h2>
    <p class="methods-note-text">{_report_prose(methods_note)}</p>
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
    if report_file:
        extra_css = """
.data-source { border: .8pt solid #000; padding: 2pt 3pt; margin: 2pt 0 2.5pt; font-size: 8pt; }
#report-chart svg { border: .6pt solid #000; background: #fff; }
.chart-summary { font-size: 7.6pt; margin: 1.2pt 0 .8pt; }
.chart-key { font-size: 7.2pt; margin: .6pt 0 1.2pt; }
@media print { #report-chart, .data-source { break-inside: avoid; page-break-inside: avoid; } }
"""
        page = page.replace("</style>", extra_css + "</style>", 1)
        top_line = _report_data_source_line(state, data_file, sample)
        page = page.replace("  </header>\n", "  </header>\n  " + top_line + "\n", 1)
        chart_html = _report_chart_html(state)
        if chart_html:
            page = page.replace('  <section id="plan-section"', chart_html + '  <section id="plan-section"', 1)
        page = re.sub(r"\n<script>.*?</script>\n", "\n", page, flags=re.S)
    return page


# --------------------------------------------------------------------------- case comparison

_COMPARE_OBJECTIVES = {
    "qoi_var": "forecast uncertainty (qoi_var)",
    "exceed": "chance of exceeding the threshold (exceed)",
    "eig": "history information (eig)",
    "history_var": "exposure history (history_var)",
}


def _compare_filename(obj, label: str) -> str:
    raw = obj.get("name") if isinstance(obj, dict) else ""
    if not raw and isinstance(obj, dict):
        raw = obj.get("filename", "")
    name = str(raw or "").strip().replace("\\", "/").split("/")[-1]
    name = re.sub(r"[\x00-\x1f]", "", name).strip()[:120]
    return name or f"Case {label}"


def _open_compare_case(label: str, obj, opened_build: str) -> dict:
    obj = obj if isinstance(obj, dict) else {}
    name = _compare_filename(obj, label)
    text = obj.get("text", "")
    if not isinstance(text, str):
        text = ""
    try:
        case = CF.parse_case_text(text)
        result = CF.run_case(case)
    except ValueError as e:
        detail = str(e)
        if not detail.startswith(("Case file", "Field ")):
            detail = "Case not opened. " + detail
        return dict(label=label, name=name, ok=False, error=detail)
    except Exception:
        return dict(label=label, name=name, ok=False, error="Case not opened. The case could not be read.")
    return dict(
        label=label, name=name, ok=True, case=case, result=result,
        saved_build=case["build"], opened_build=opened_build,
        build_note=CF.build_note(case["build"], opened_build, case["results"], result),
    )


def _compare_build_line(entry: dict) -> str:
    return (f"Case file made with build {entry['saved_build']}; "
            f"opened and forecast rerun with build {entry['opened_build']}.")


def _compare_stay(tau) -> str:
    try:
        hours = float(tau or 0) * 24.0
    except (TypeError, ValueError):
        return "–"
    if abs(hours - round(hours)) < 1e-6:
        whole = int(round(hours))
        if whole and whole % 24 == 0:
            days = whole // 24
            return f"{days} day{'s' if days != 1 else ''}"
        return f"{whole} hour{'s' if whole != 1 else ''}"
    return f"{_report_num(hours)} hours"


def _compare_measurement(o: dict) -> str:
    if o.get("sampled", True) is False:
        return "flush only"
    if o.get("value") is None:
        text = "ND"
    else:
        text = _report_num(o.get("value"))
    if o.get("dl") is not None:
        text += f" (DL {_report_num(o.get('dl'))})"
    return text


def _compare_fields(entry: dict) -> list[tuple[str, str]]:
    case = entry["case"]
    state = entry["result"]
    mode = case["scenario"]
    inp = case["inputs"]
    opt = case["options"]
    qoi = state.get("qoi") or {}
    fields: list[tuple[str, str]] = [("Scenario", _SCENARIOS.get(mode, str(mode)))]
    if mode == "epa":
        c = state.get("case") or {}
        points = [p for p in (state.get("points") or []) if p.get("role") == "observed"]
        days = state.get("observed_days") or inp.get("observed_days") or []
        stags = []
        for p in points:
            if p.get("day") not in days:
                continue
            if p.get("stagnation_days") is None:
                stags.append("end of soak")
            else:
                stags.append(_compare_stay(float(p["stagnation_days"])))
        measurements = "; ".join(
            f"day {p.get('day')}: {_report_num(p.get('value'))}" for p in points if p.get("day") in days
        )
        fields += [
            ("Units", "mg/L (lab-soak scale)"),
            ("Pipe", f"EPA {state.get('sheet', '')}: {c.get('label', '')} (Table 1 row {c.get('row', '')})"),
            ("Inner radius", f"{_report_num(c.get('inner_radius_cm'))} cm (measured, SI Table S1)"),
            ("Wall thickness", f"{_report_num(c.get('wall_cm'))} cm (measured, SI Table S1)"),
            ("Test days", "observation days " + ", ".join(str(d) for d in days)),
            ("Stagnation per test", ", ".join(stags) if stags else "–"),
            ("Forecast day", "Day 27 extraction"),
            ("Sample wait", "3 days (72 hours), fixed for the day-27 extraction"),
            ("Measurements", (measurements + " (mg/L)") if measurements else "none"),
            ("Lab budget", f"{_report_num(state.get('budget', inp.get('budget')))} archived analyses"),
            ("Threshold", "No threshold in this mode"),
            ("Objective", "day-27 extraction forecast (fixed by the paper)"),
            ("Options on", f"reveal target {'on' if opt.get('reveal_target') else 'off'}; "
                            f"show holdout {'on' if opt.get('show_holdout') else 'off'}"),
            ("Flush log confirmed", "not in this mode"),
            ("Slow path", "on" if opt.get("slow_path") else "off"),
        ]
        return fields

    geom = state.get("geometry") or {}
    obs = state.get("observations") or []
    unit = _report_units(state.get("units", "ug/L"))
    if mode == "custom":
        material = geom.get("material_label") or geom.get("material") or inp.get("material") or "polyethylene"
        iu = _report_units(state.get("input_units", inp.get("units", "ug/L")))
        units_text = f"Entered in {iu}; forecast in {unit}"
        pipe = str(material)
    else:
        units_text = unit
        pipe = str(geom.get("name") or inp.get("geometry") or "polyethylene pipe")
    radius = geom.get("inner_radius_cm", inp.get("inner_radius_cm"))
    wall = geom.get("wall_cm", inp.get("wall_cm"))
    days = ", ".join(_report_num(o.get("t_start")) for o in obs) or "none"
    stags = ", ".join(_compare_stay(o.get("tau")) for o in obs) or "–"
    measurements = "; ".join(
        f"day {_report_num(o.get('t_start'))}: {_compare_measurement(o)}" for o in obs
    )
    qday = state.get("forecast_day")
    if qday is None:
        qday = qoi.get("t_start")
    wait_hours = state.get("forecast_stagnation_hours")
    if wait_hours is None:
        wait_hours = int(round(float(qoi.get("tau", 3.0)) * 24))
    threshold = qoi.get("threshold")
    if threshold is None:
        threshold = (state.get("thresholds") or {}).get("federal_mcl", MCL_FED_UGL)
    objective = state.get("objective") or inp.get("objective")
    objective_text = _COMPARE_OBJECTIVES.get(objective, str(objective))
    flush_key = "flush_log_confirmed" if mode == "custom" else "flush_log_ok"
    fields += [
        ("Units", units_text),
        ("Pipe", pipe),
        ("Inner radius", f"{_report_num(radius)} cm"),
        ("Wall thickness", f"{_report_num(wall)} cm"),
        ("Test days", days),
        ("Stagnation per test", stags),
        ("Forecast day", f"Day {_report_num(qday)}"),
        ("Sample wait", _report_duration(wait_hours / 24.0)),
        ("Measurements", (measurements + f" ({unit})") if measurements else "none"),
        ("Lab budget", f"{_report_num(state.get('budget', inp.get('budget')))} additional tests"),
        ("Threshold", f"{_report_num(threshold)} µg/L"),
        ("Objective", objective_text),
        ("Options on", _report_options_on(state)),
        ("Flush log confirmed", "on" if opt.get(flush_key) else "off"),
        ("Slow path", "on" if opt.get("slow_path") else "off"),
    ]
    return fields


def _compare_results(entry: dict) -> list[tuple[str, str]]:
    state = entry["result"]
    qoi = state.get("qoi") or {}
    q = qoi.get("quantiles") or {}
    unit = _report_units(state.get("units", ""))
    rows = []
    for key, label in (("q05", "5th percentile"), ("q25", "25th percentile"), ("q50", "Median"),
                       ("q75", "75th percentile"), ("q95", "95th percentile")):
        rows.append((label, f"{_plain_num(q.get(key))} {unit}"))
    pe_raw = qoi.get("p_exceed")
    if pe_raw is None:
        pe_text = "Not provided in this result."
    else:
        threshold = qoi.get("threshold")
        if threshold is None:
            threshold = (state.get("thresholds") or {}).get("federal_mcl")
        pe_text = _report_prob(pe_raw) + _report_prob_note(pe_raw)
        if threshold is not None:
            pe_text += f" at {_report_num(threshold)} {unit}"
    rows.append(("Chance of exceeding the threshold (p_exceed)", pe_text))
    rows.append(("Detection limit", _report_detection_limit(state)))
    return rows


def compare_difference_line(a_state: dict, b_state: dict) -> str:
    """One plain line about the two middle values (q50), computed from the numbers themselves."""
    qa = ((a_state or {}).get("qoi") or {}).get("quantiles") or {}
    qb = ((b_state or {}).get("qoi") or {}).get("quantiles") or {}
    va, vb = qa.get("q50"), qb.get("q50")
    fa, fb = _plain_num(va), _plain_num(vb)
    unit_a = _report_units((a_state or {}).get("units", ""))
    unit_b = _report_units((b_state or {}).get("units", ""))
    mode_a = (a_state or {}).get("mode")
    mode_b = (b_state or {}).get("mode")
    if mode_a != mode_b or unit_a != unit_b:
        if unit_a != unit_b:
            return (f"A's middle is {fa} {unit_a} and B's is {fb} {unit_b}. The cases have different units or "
                    "different scenarios, so the app does not treat them as a match.")
        return (f"A's middle is {fa} {unit_a} and B's is {fb} {unit_b}. The cases have different scenarios, "
                "so the app does not treat them as a match.")
    try:
        xa, xb = float(va), float(vb)
        if not (math.isfinite(xa) and math.isfinite(xb)):
            raise ValueError
        if xb == 0:
            return (f"A's middle is {fa} {unit_a} and B's is {fb} {unit_b}. "
                    "The app cannot compute a percent change from zero.")
        pct = 100.0 * (xa - xb) / abs(xb)
    except (TypeError, ValueError):
        return "The middle values are not available, so the app cannot compare them."
    tol = CF.DIFF_TOL_PCT
    if abs(pct) <= tol + 1e-12:
        return f"A and B match in the middle within the {tol:g}% this app treats as a match."
    direction = "higher" if pct > 0 else "lower"
    return (f"A is {abs(pct):.3g}% {direction} in the middle than B. "
            f"That is more than the {tol:g}% this app treats as a match.")


def _compare_warnings_list(entry: dict) -> tuple[list[str], str]:
    warnings = _report_warnings(entry["result"])
    if not warnings:
        return warnings, '<p class="no-warn">No warnings.</p>'
    html_list = ('<ol class="warnings">' +
                 "".join(f"<li>{_report_prose(w)}</li>" for w in warnings) + "</ol>")
    return warnings, html_list


def _compare_both_html(a: dict, b: dict) -> str:
    fields_b = dict(_compare_fields(b))
    input_rows = []
    for label, va in _compare_fields(a):
        vb = fields_b.get(label, "")
        differs = str(va) != str(vb)
        cls = ' class="diff" data-diff="yes"' if differs else ""
        mark = ' <span class="diff-mark">Differs</span>' if differs else ""
        input_rows.append(f"<tr{cls}><th>{_html.escape(label)}{mark}</th>"
                          f"<td>{_report_prose(va)}</td><td>{_report_prose(vb)}</td></tr>")
    results_b = dict(_compare_results(b))
    result_rows = []
    for label, va in _compare_results(a):
        result_rows.append(f"<tr><th>{_html.escape(label)}</th><td>{_report_prose(va)}</td>"
                           f"<td>{_report_prose(results_b.get(label, ''))}</td></tr>")

    def header(entry):
        return (f'<span class="case-label">Case {entry["label"]}</span>'
                f'<span class="file-name">{_html.escape(entry["name"])}</span>'
                f'<span class="build-inline">{_html.escape(_compare_build_line(entry))}</span>')

    def short_header(entry):
        return (f'<span class="col-tag">Case {entry["label"]}</span>'
                f'<span class="col-name">{_html.escape(entry["name"])}</span>')

    checks = "".join(
        f'<p class="case-check" id="case-check-{entry["label"].lower()}"><b>Case {entry["label"]} opened check:</b> '
        f'{_report_prose(entry["build_note"])}</p>'
        for entry in (a, b) if entry.get("build_note")
    )
    why = ""
    if any((entry["result"].get("qoi") or {}).get("p_exceed") is None for entry in (a, b)):
        why = f'<p class="note" id="p-exceed-why">{_html.escape(P_EXCEED_MISSING_REASON)}</p>'
    warns_a, list_a = _compare_warnings_list(a)
    warns_b, list_b = _compare_warnings_list(b)
    return f'''<section id="comparison" aria-labelledby="comparison-heading">
    <h2 id="comparison-heading">Inputs and options</h2>
    <table class="data inputs" id="inputs-compare">
      <colgroup><col class="c-label"><col><col></colgroup>
      <thead><tr><th>Input</th><th>{header(a)}</th><th>{header(b)}</th></tr></thead>
      <tbody>{"".join(input_rows)}</tbody>
    </table>
    <p class="note">A row marked <span class="diff-mark">Differs</span> has a different value in Case A and Case B. Rows without the mark match.</p>
    {checks}
    <h2>The answer</h2>
    <table class="data results" id="results-compare">
      <colgroup><col class="c-result"><col><col></colgroup>
      <thead><tr><th>Result</th><th>{short_header(a)}</th><th>{short_header(b)}</th></tr></thead>
      <tbody>{"".join(result_rows)}</tbody>
    </table>
    {why}
    <p class="note">Simulated model output. It is not a measurement and does not certify water as safe.</p>
    <h2>Warnings</h2>
    <div class="warning-cols">
      <div class="warning-col" id="warnings-a">
        <h3>Case A warnings · {_html.escape(a["name"])} ({len(warns_a)})</h3>{list_a}
      </div>
      <div class="warning-col" id="warnings-b">
        <h3>Case B warnings · {_html.escape(b["name"])} ({len(warns_b)})</h3>{list_b}
      </div>
    </div>
  </section>'''


def _compare_good_card(entry: dict) -> str:
    side = entry["label"]
    inp_rows = "".join(
        f"<tr><th>{_html.escape(label)}</th><td>{_report_prose(value)}</td></tr>"
        for label, value in _compare_fields(entry)
    )
    res_rows = "".join(
        f"<tr><th>{_html.escape(label)}</th><td>{_report_prose(value)}</td></tr>"
        for label, value in _compare_results(entry)
    )
    warns, warn_list = _compare_warnings_list(entry)
    why = ""
    if (entry["result"].get("qoi") or {}).get("p_exceed") is None:
        why = f'<p class="note" id="p-exceed-why">{_html.escape(P_EXCEED_MISSING_REASON)}</p>'
    check = ""
    if entry.get("build_note"):
        check = (f'<p class="case-check"><b>Case {side} opened check:</b> '
                 f'{_report_prose(entry["build_note"])}</p>')
    return f'''<section class="case-col good" id="case-{side.lower()}" aria-label="Case {side}">
      <h2>Case {side} · <span class="card-file">{_html.escape(entry["name"])}</span></h2>
      <p class="card-build">Case file made with build <b>{_html.escape(str(entry["saved_build"]))}</b>; opened and forecast rerun with build <b>{_html.escape(str(entry["opened_build"]))}</b>.</p>
      {check}
      <h3>Inputs — Case {side}</h3>
      <table class="data single inputs" id="case-{side.lower()}-inputs"><tbody>{inp_rows}</tbody></table>
      <h3>The answer — Case {side}</h3>
      <table class="data single results" id="case-{side.lower()}-results"><tbody>{res_rows}</tbody></table>
      {why}
      <p class="note">Simulated model output. It is not a measurement and does not certify water as safe.</p>
      <h3>Warnings — Case {side} ({len(warns)})</h3>
      <div id="warnings-{side.lower()}">{warn_list}</div>
    </section>'''


def _compare_refused_card(entry: dict) -> str:
    side = entry["label"]
    return f'''<section class="case-col refused" id="case-{side.lower()}" aria-label="Case {side} refused">
      <h2>Case {side} · <span class="card-file">{_html.escape(entry["name"])}</span></h2>
      <div class="refusal-box" id="refusal-{side.lower()}">
        <p class="refusal-head"><b>Case {side} could not be opened.</b></p>
        <p>{_report_prose(entry["error"])}</p>
      </div>
    </section>'''


def _compare_footer_builds(a: dict, b: dict, opened_build: str) -> str:
    opened = _html.escape(str(opened_build))
    if a["ok"] and b["ok"]:
        return (f'Case A made with build <b>{_html.escape(str(a["saved_build"]))}</b>; '
                f'Case B made with build <b>{_html.escape(str(b["saved_build"]))}</b>; '
                f'both forecasts rerun and this page made with build <b>{opened}</b>.')
    if a["ok"]:
        return (f'Case A made with build <b>{_html.escape(str(a["saved_build"]))}</b>; '
                f'Case B was refused; this page made with build <b>{opened}</b>.')
    if b["ok"]:
        return (f'Case A was refused; Case B made with build <b>{_html.escape(str(b["saved_build"]))}</b>; '
                f'this page made with build <b>{opened}</b>.')
    return f'Case A and Case B were refused; this page made with build <b>{opened}</b>.'


def compare_report_html(a_obj, b_obj, generated: str | None = None, version: str = APP_VERSION,
                        build: str | None = None) -> str:
    """Build a self-contained one-page side-by-side comparison of two saved case files."""
    if not build:
        from webapp.selfcheck import build_commit
        build = build_commit()
    build = str(build or "unknown")
    a = _open_compare_case("A", a_obj, build)
    b = _open_compare_case("B", b_obj, build)
    if a["ok"] and b["ok"]:
        line = compare_difference_line(a["result"], b["result"])
        body = _compare_both_html(a, b)
    else:
        if not a["ok"] and not b["ok"]:
            line = "Both cases could not be opened. No comparison is made."
        elif not a["ok"]:
            line = "Case A could not be opened. Case B is shown on its own."
        else:
            line = "Case B could not be opened. Case A is shown on its own."
        cards = "".join(_compare_good_card(e) if e["ok"] else _compare_refused_card(e) for e in (a, b))
        body = f'<section id="comparison"><div class="single-grid">{cards}</div></section>'
    date = generated or time.strftime("%Y-%m-%d")
    footer_builds = _compare_footer_builds(a, b, build)
    css = """
@page { size: auto; margin: 7mm 9mm 6mm 9mm; }
* { box-sizing: border-box; }
html, body { margin: 0; padding: 0; background: #fff; color: #000; }
body { font-family: "Helvetica Neue", Arial, "Liberation Sans", sans-serif; font-size: 8.3pt; line-height: 1.16; }
.sheet { max-width: 21cm; width: 100%; min-height: 297mm; margin: 12px auto; padding: 7mm 9mm 6mm; background: #fff; box-shadow: 0 0 0 1px #888; }
.toolbar { text-align: right; margin: 0 0 2pt; }
.print-btn { font: inherit; font-size: 8pt; padding: 3pt 8pt; background: #fff; color: #000; border: .8pt solid #000; border-radius: 2pt; cursor: pointer; }
.report-head { border-bottom: 1.1pt solid #000; padding-bottom: 2pt; margin-bottom: 3pt; }
.kicker { font-size: 6.8pt; letter-spacing: .08em; text-transform: uppercase; margin: 0 0 .8pt; }
h1 { font-size: 12.2pt; line-height: 1.13; margin: 0 0 1.6pt; font-weight: 700; }
.verdict { margin: 0; font-size: 9.6pt; font-weight: 700; line-height: 1.18; }
h2 { font-size: 9.4pt; line-height: 1.18; margin: 3pt 0 1.2pt; padding-bottom: .6pt; border-bottom: .6pt solid #555; }
h3 { font-size: 8.6pt; line-height: 1.18; margin: 2.2pt 0 .8pt; }
p { margin: 1.2pt 0; }
.note { font-size: 7pt; margin: .6pt 0 1.2pt; }
table.data { width: 100%; table-layout: fixed; border-collapse: collapse; margin: .8pt 0; font-size: 7.6pt; }
table.data th, table.data td { border-bottom: .5pt solid #777; padding: .6pt 2.2pt; text-align: left; vertical-align: top; overflow-wrap: anywhere; line-height: 1.11; }
table.data thead th { border-bottom: .8pt solid #000; font-weight: 700; vertical-align: bottom; }
table.data tr { break-inside: avoid; page-break-inside: avoid; }
table.data thead { display: table-header-group; }
table.inputs .c-label { width: 25%; }
table.results .c-result { width: 31%; }
.case-label { display: block; font-size: 6.8pt; letter-spacing: .05em; text-transform: uppercase; }
.file-name { display: block; font-size: 9pt; font-weight: 700; line-height: 1.13; }
.build-inline { display: block; font-size: 6.8pt; font-weight: 400; line-height: 1.13; margin-top: .5pt; }
.col-tag { display: block; font-size: 6.6pt; letter-spacing: .05em; text-transform: uppercase; }
.col-name { display: block; font-size: 7.8pt; font-weight: 700; line-height: 1.12; }
tr.diff th, tr.diff td { border-top: .8pt solid #000; border-bottom: .8pt solid #000; font-weight: 600; }
.diff-mark { display: inline-block; border: .6pt solid #000; padding: 0 2.5pt; margin-left: 3pt; font-size: 6.2pt; line-height: 1.25; text-transform: uppercase; letter-spacing: .03em; font-weight: 700; white-space: nowrap; }
.case-check { font-size: 7.2pt; margin: .6pt 0; }
.warning-cols, .single-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 9pt; align-items: start; }
.warning-col, .case-col { min-width: 0; }
.warning-col h3, .case-col h3 { font-size: 7.9pt; margin: 0 0 1pt; }
.warnings { margin: .4pt 0 0; padding-left: 12pt; font-size: 7.6pt; line-height: 1.14; }
.warnings li { margin: 0 0 .7pt; break-inside: avoid; page-break-inside: avoid; }
.no-warn { font-size: 7.6pt; margin: .4pt 0; }
.case-col h2 { font-size: 8.8pt; margin-top: 0; border-bottom: .6pt solid #000; padding-bottom: .8pt; }
.card-file { font-weight: 700; overflow-wrap: anywhere; }
.card-build { font-size: 7pt; margin: 1pt 0 1.5pt; }
table.data.single { font-size: 7.3pt; margin: .5pt 0 1.5pt; }
table.data.single th { width: 36%; font-weight: 700; }
.refusal-box { border: 1pt solid #000; padding: 5pt 6pt; font-size: 8.2pt; line-height: 1.25; }
.refusal-head { margin: 0 0 2pt; font-size: 8.8pt; }
.report-foot { border-top: 1pt solid #000; margin-top: 3pt; padding-top: 1.5pt; font-size: 7.2pt; line-height: 1.16; }
.foot-row { display: flex; justify-content: space-between; gap: 8pt; }
.build-origin { margin: .8pt 0 0; font-size: 7pt; }
@media screen and (max-width: 820px) {
  body { font-size: 10pt; line-height: 1.28; }
  .sheet { width: auto; min-height: 0; margin: 0; padding: 12px 12px 18px; box-shadow: none; }
  .warning-cols, .single-grid { grid-template-columns: 1fr; }
  .foot-row { flex-direction: column; gap: 2pt; }
  table.data { table-layout: auto; font-size: 9pt; }
  table.data th, table.data td { overflow-wrap: break-word; }
}
@media print {
  html, body { background: #fff; }
  .sheet { width: auto; min-height: 0; margin: 0; padding: 0; box-shadow: none; }
  .toolbar { display: none; }
  h2, h3, .report-head { break-after: avoid; page-break-after: avoid; }
}
"""
    return f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>PIPEMEMORY case comparison</title>
<style>{css}</style>
</head>
<body>
<main class="sheet">
  <div class="toolbar"><button class="print-btn" type="button" onclick="window.print()">Print / Save as PDF</button></div>
  <header class="report-head">
    <p class="kicker">PIPEMEMORY · case comparison</p>
    <h1>Two cases side by side</h1>
    <p class="verdict" id="difference-line">{_report_prose(line)}</p>
  </header>
  {body}
  <footer class="report-foot">
    <div class="foot-row">
      <span>PIPEMEMORY version {_html.escape(str(version))}</span>
      <span>Generated {_html.escape(date)}</span>
    </div>
    <p class="build-origin" id="foot-builds">{footer_builds}</p>
  </footer>
</main>
</body>
</html>
'''
