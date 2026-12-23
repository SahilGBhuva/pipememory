"""Plain-text case files for sharing one PIPEMEMORY case between labs.

A case file is one readable JSON document:
  format, format_version, scenario, version, build, inputs, options, results

`parse_case_text` validates the whole file before any state is changed.
`run_case` reruns the forecast from the validated inputs and options.
"""
from __future__ import annotations

import csv
import io
import json
import math
import re
from datetime import datetime, timezone

from webapp import service as S
from webapp.selfcheck import build_commit

CASE_FORMAT = "pipememory-case"
CASE_FORMAT_VERSION = 1
SCENARIOS = ("epa", "field", "custom")
OBJECTIVES = ("qoi_var", "exceed", "eig", "history_var")
QUANTILES = ("q05", "q25", "q50", "q75", "q95")
MAX_FILE_BYTES = 900_000


class CaseFileError(ValueError):
    """A damaged or out-of-range case file. The message is a plain line."""


def _fail(message: str):
    raise CaseFileError(message)


def _is_number(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _show(v) -> str:
    if isinstance(v, bool) or v is None:
        return repr(v)
    if isinstance(v, (int, float)):
        return f"{v:g}"
    text = repr(v)
    return text if len(text) <= 40 else text[:37] + "..."


def _number(obj, key, path, allowed, *, integer=False, lo=None, hi=None, lo_open=False):
    if not isinstance(obj, dict):
        _fail(f"Field {path} must be an object that includes {key}.")
    if key not in obj:
        _fail(f"Field {path} is missing; it must be {allowed}.")
    value = obj[key]
    if not _is_number(value):
        _fail(f"Field {path} must be {allowed}; got {_show(value)}.")
    if integer and abs(value - round(value)) > 1e-9:
        _fail(f"Field {path} must be {allowed}; got {_show(value)}.")
    if lo is not None and (value <= lo if lo_open else value < lo):
        _fail(f"Field {path} must be {allowed}; got {_show(value)}.")
    if hi is not None and value > hi:
        _fail(f"Field {path} must be {allowed}; got {_show(value)}.")
    return int(round(value)) if integer else float(value)


def _boolean(obj, key, path):
    if not isinstance(obj, dict):
        _fail(f"Field {path} must be an object that includes {key}.")
    if key not in obj:
        _fail(f"Field {path} is missing; it must be true or false.")
    value = obj[key]
    if not isinstance(value, bool):
        _fail(f"Field {path} must be true or false; got {_show(value)}.")
    return value


def _text(obj, key, path, allowed, *, max_len=200):
    if not isinstance(obj, dict):
        _fail(f"Field {path} must be an object that includes {key}.")
    if key not in obj:
        _fail(f"Field {path} is missing; it must be {allowed}.")
    value = obj[key]
    if not isinstance(value, str) or not value.strip() or len(value) > max_len:
        _fail(f"Field {path} must be {allowed}; got {_show(value)}.")
    return value.strip()


def _choice(obj, key, path, allowed_values):
    allowed = "one of " + ", ".join(allowed_values)
    if not isinstance(obj, dict):
        _fail(f"Field {path} must be an object that includes {key}.")
    if key not in obj:
        _fail(f"Field {path} is missing; it must be {allowed}.")
    value = obj[key]
    if not isinstance(value, str) or value not in allowed_values:
        _fail(f"Field {path} must be {allowed}; got {_show(value)}.")
    return value


def _row_number(obj, key, path, allowed, *, lo=None, hi=None, lo_open=False, required=True, nullable=False):
    if key not in obj or obj.get(key) is None:
        if nullable:
            return None
        if not required:
            return None
        _fail(f"Field {path} is missing; it must be {allowed}.")
    value = obj[key]
    if not _is_number(value):
        _fail(f"Field {path} must be {allowed}; got {_show(value)}.")
    if lo is not None and (value <= lo if lo_open else value < lo):
        _fail(f"Field {path} must be {allowed}; got {_show(value)}.")
    if hi is not None and value > hi:
        _fail(f"Field {path} must be {allowed}; got {_show(value)}.")
    return float(value)


def _validate_epa(inputs, options):
    if not isinstance(inputs, dict):
        _fail("Field inputs must be an object with sheet, observed_days and budget.")
    if not isinstance(options, dict):
        _fail("Field options must be an object with reveal_target, show_holdout and slow_path.")
    sheets = [c["sheet"] for c in S.epa_cases_meta()]
    sheet = _choice(inputs, "sheet", "inputs.sheet", sheets)
    case = S.epa_case(sheet)
    days = case["days"]
    allowed_days = [d for d in days if d != S.EPA_QOI_DAY]
    allowed_text = ", ".join(str(d) for d in allowed_days)
    raw_days = inputs.get("observed_days")
    if not isinstance(raw_days, list) or not raw_days:
        _fail(f"Field inputs.observed_days must be a list of whole days; allowed days for {sheet} are "
              f"{allowed_text} (day {S.EPA_QOI_DAY} is the held-out target).")
    if len(raw_days) > 40:
        _fail(f"Field inputs.observed_days has {len(raw_days)} days; it must have 1 to 40 days.")
    observed = []
    for i, value in enumerate(raw_days):
        path = f"inputs.observed_days[{i}]"
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not _is_number(value) or abs(value - round(value)) > 1e-9:
            _fail(f"Field {path} must be a whole day; allowed days for {sheet} are {allowed_text} "
                  f"(day {S.EPA_QOI_DAY} is the held-out target); got {_show(value)}.")
        day = int(round(value))
        if day not in allowed_days:
            _fail(f"Field {path} is {day}; allowed days for {sheet} are {allowed_text} "
                  f"(day {S.EPA_QOI_DAY} is the held-out target).")
        observed.append(day)
    budget = _number(inputs, "budget", "inputs.budget", "a whole number from 0 to 10", integer=True, lo=0, hi=10)
    clean_inputs = dict(sheet=sheet, observed_days=sorted(set(observed)), budget=budget)
    clean_options = dict(
        reveal_target=_boolean(options, "reveal_target", "options.reveal_target"),
        show_holdout=_boolean(options, "show_holdout", "options.show_holdout"),
        slow_path=_boolean(options, "slow_path", "options.slow_path"),
    )
    return clean_inputs, clean_options


def _validate_observations(raw_rows, *, custom: bool, qday: float, factor: float, max_rows: int = 40):
    limit_text = "40" if max_rows == 40 else f"{max_rows:,}"
    if not isinstance(raw_rows, list):
        _fail(f"Field inputs.observations must be a list of 1 to {limit_text} rows.")
    if len(raw_rows) > max_rows:
        _fail(f"Field inputs.observations has {len(raw_rows)} rows; it must have 1 to {limit_text} rows.")
    if len(raw_rows) < 1:
        _fail("Field inputs.observations has 0 rows; it must have 1 to " + limit_text + " rows.")
    units = "mg/L" if custom and factor == 1000.0 else "µg/L"
    max_value = S.BENZENE_SOLUBILITY_UGL / factor
    min_dl = S.MIN_DL_UGL / factor
    max_dl = max_value
    rows = []
    for i, row in enumerate(raw_rows):
        base = f"inputs.observations[{i}]"
        if not isinstance(row, dict):
            _fail(f"Field {base} must be a row object with t_start, tau, sampled, value and dl.")
        t_start = _row_number(row, "t_start", f"{base}.t_start", "a number from 0 to 365 days", lo=0, hi=365)
        tau = _row_number(row, "tau", f"{base}.tau", "more than 0 and at most 30 days", lo=0, hi=30, lo_open=True)
        sampled = _boolean(row, "sampled", f"{base}.sampled")
        value_allowed = f"from 0 to {max_value:g} {units} (or null for a non-detect)"
        dl_allowed = f"from {min_dl:g} to {max_dl:g} {units}"
        value = _row_number(row, "value", f"{base}.value", value_allowed, lo=0, hi=max_value, nullable=True, required=False)
        if not sampled and value is not None:
            _fail(f"Field {base}.value must be null when sampled is false; got {_show(value)}.")
        dl = _row_number(row, "dl", f"{base}.dl", dl_allowed, lo=min_dl, hi=max_dl, nullable=True,
                         required=bool(custom and sampled))
        if sampled and custom and dl is None:
            _fail(f"Field {base}.dl is missing; it must be {dl_allowed}.")
        source = row.get("source")
        if source is not None:
            if not isinstance(source, str) or len(source) > 40:
                _fail(f"Field {base}.source must be text of at most 40 characters; got {_show(source)}.")
        clean = dict(t_start=t_start, tau=tau, value=value, dl=dl, sampled=sampled)
        if source is not None:
            clean["source"] = source
        rows.append(clean)
    try:
        if custom:
            S._check_row_order(rows)
            S._check_no_overlap(rows)
        S._parse_field_obs(rows, qoi_start=qday, factor=factor, require_dl=custom, max_rows=max_rows)
    except ValueError as e:
        _fail(f"Field inputs.observations: {e}")
    return rows


def _validate_field(inputs, options, max_rows: int = 40):
    if not isinstance(inputs, dict):
        _fail("Field inputs must be an object with observations, geometry, budget, objective, threshold and forecast_stagnation_hours.")
    if not isinstance(options, dict):
        _fail("Field options must be an object with flush_log_ok and slow_path.")
    geometry = _choice(inputs, "geometry", "inputs.geometry", tuple(S.GEOMETRY_PRESETS.keys()))
    budget = _number(inputs, "budget", "inputs.budget", "a whole number from 0 to 10", integer=True, lo=0, hi=10)
    objective = _choice(inputs, "objective", "inputs.objective", OBJECTIVES)
    threshold = _number(inputs, "threshold", "inputs.threshold", "more than 0 and at most 1,000,000 µg/L",
                        lo=0, hi=1e6, lo_open=True)
    hours = _number(inputs, "forecast_stagnation_hours", "inputs.forecast_stagnation_hours",
                    "a whole number of hours from 1 to 2000", integer=True, lo=1, hi=2000)
    forecast_day = S.FIELD_QOI.t_start if "forecast_day" not in inputs else _number(
        inputs, "forecast_day", "inputs.forecast_day", "a whole number of days from 1 to 365",
        integer=True, lo=1, hi=365)
    limit_unit = (_choice(inputs, "limit_unit", "inputs.limit_unit", S.FIELD_LIMIT_UNITS)
                  if "limit_unit" in inputs else "ug/L")
    rows = _validate_observations(inputs.get("observations"), custom=False, qday=forecast_day, factor=1.0,
                                  max_rows=max_rows)
    clean_inputs = dict(observations=rows, geometry=geometry, budget=budget, objective=objective,
                        threshold=threshold, forecast_stagnation_hours=hours, forecast_day=forecast_day,
                        limit_unit=limit_unit)
    clean_options = dict(
        flush_log_ok=_boolean(options, "flush_log_ok", "options.flush_log_ok"),
        slow_path=_boolean(options, "slow_path", "options.slow_path"),
    )
    return clean_inputs, clean_options


def _validate_custom(inputs, options):
    if not isinstance(inputs, dict):
        _fail("Field inputs must be an object with observations, pipe inputs, forecast day, wait, budget, objective and threshold.")
    if not isinstance(options, dict):
        _fail("Field options must be an object with flush_log_confirmed, wall_uncertain, adaptive_sigma, "
              "large_ensemble, flow_uncertain, flow_ramp and slow_path.")
    units = _choice(inputs, "units", "inputs.units", tuple(S.CUSTOM_UNITS.keys()))
    material = _choice(inputs, "material", "inputs.material", tuple(S.CUSTOM_MATERIALS.keys()))
    ra_lo, ra_hi = S.CUSTOM_LIMITS["inner_radius_cm"]
    wall_lo, wall_hi = S.CUSTOM_LIMITS["wall_cm"]
    inner_radius = _number(inputs, "inner_radius_cm", "inputs.inner_radius_cm",
                           f"from {ra_lo:g} to {ra_hi:g} cm", lo=ra_lo, hi=ra_hi)
    wall = _number(inputs, "wall_cm", "inputs.wall_cm", f"from {wall_lo:g} to {wall_hi:g} cm", lo=wall_lo, hi=wall_hi)
    qday_lo, qday_hi = S.CUSTOM_LIMITS["forecast_day"]
    forecast_day = _number(inputs, "forecast_day", "inputs.forecast_day",
                           f"a whole number of days from {qday_lo:g} to {qday_hi:g}", integer=True,
                           lo=qday_lo, hi=qday_hi)
    hours = _number(inputs, "forecast_stagnation_hours", "inputs.forecast_stagnation_hours",
                    "a whole number of hours from 1 to 2000", integer=True, lo=1, hi=2000)
    budget = _number(inputs, "budget", "inputs.budget", "a whole number from 0 to 10", integer=True, lo=0, hi=10)
    objective = _choice(inputs, "objective", "inputs.objective", OBJECTIVES)
    threshold = _number(inputs, "threshold", "inputs.threshold", "more than 0 and at most 1,000,000", lo=0, hi=1e6, lo_open=True)
    rows = _validate_observations(inputs.get("observations"), custom=True, qday=forecast_day, factor=S.CUSTOM_UNITS[units])
    clean_inputs = dict(
        units=units, material=material, inner_radius_cm=inner_radius, wall_cm=wall,
        forecast_day=forecast_day, forecast_stagnation_hours=hours, budget=budget,
        objective=objective, threshold=threshold, observations=rows,
    )
    clean_options = dict(
        flush_log_confirmed=_boolean(options, "flush_log_confirmed", "options.flush_log_confirmed"),
        wall_uncertain=_boolean(options, "wall_uncertain", "options.wall_uncertain"),
        adaptive_sigma=_boolean(options, "adaptive_sigma", "options.adaptive_sigma"),
        large_ensemble=_boolean(options, "large_ensemble", "options.large_ensemble"),
        flow_uncertain=_boolean(options, "flow_uncertain", "options.flow_uncertain"),
        flow_ramp=_boolean(options, "flow_ramp", "options.flow_ramp"),
        slow_path=_boolean(options, "slow_path", "options.slow_path"),
    )
    if not clean_options["flush_log_confirmed"]:
        _fail("Field options.flush_log_confirmed must be true for a saved Custom case; got false.")
    return clean_inputs, clean_options


def validate_parts(scenario, inputs, options, *, max_rows: int = 40) -> tuple[dict, dict]:
    if scenario not in SCENARIOS:
        _fail(f"Field scenario must be one of {', '.join(SCENARIOS)}; got {_show(scenario)}.")
    if scenario == "epa":
        return _validate_epa(inputs, options)
    if scenario == "field":
        return _validate_field(inputs, options, max_rows=max_rows)
    return _validate_custom(inputs, options)


def _validate_results(results):
    if not isinstance(results, dict):
        _fail("Field results must be an object that holds the saved forecast.")
    qoi = results.get("qoi")
    if not isinstance(qoi, dict):
        _fail("Field results.qoi is missing; it must hold the saved forecast quantiles.")
    quantiles = qoi.get("quantiles")
    if not isinstance(quantiles, dict):
        _fail("Field results.qoi.quantiles is missing; it must hold q05, q25, q50, q75 and q95.")
    for key in QUANTILES:
        value = quantiles.get(key)
        if not _is_number(value):
            _fail(f"Field results.qoi.quantiles.{key} must be a number; got {_show(value)}.")
    plan = results.get("plan")
    if not isinstance(plan, list):
        _fail("Field results.plan must be a list of recommended tests.")
    if "diagnostics" in results and not isinstance(results["diagnostics"], dict):
        _fail("Field results.diagnostics must be an object.")
    return results


def results_summary(result: dict) -> dict:
    """Compact, readable copy of the forecast result stored in the case file."""
    if not isinstance(result, dict):
        _fail("Cannot save a case without a forecast result.")
    _validate_results(result)
    summary = {
        "mode": result.get("mode"),
        "units": result.get("units"),
        "qoi": result["qoi"],
        "plan": result.get("plan", []),
        "diagnostics": result.get("diagnostics", {}),
    }
    hours = result.get("forecast_stagnation_hours")
    if hours is None and isinstance(result.get("qoi"), dict):
        hours = result["qoi"].get("stagnation_hours")
    if hours is not None:
        summary["forecast_stagnation_hours"] = hours
    return summary


CASE_NOTE_MAX = 120


def _clean_note(raw, label="Note") -> str:
    """One line of at most 120 characters; blank means no note."""
    if raw is None:
        return ""
    if not isinstance(raw, str):
        raise ValueError(f"{label} must be text of at most {CASE_NOTE_MAX} characters.")
    note = raw.replace("\r\n", " ").replace("\r", " ").replace("\n", " ").strip()
    if len(note) > CASE_NOTE_MAX:
        raise ValueError(f"{label} must be at most {CASE_NOTE_MAX} characters.")
    return note


def make_case(scenario, inputs, options, results, version, build, saved_at=None, note=None) -> dict:
    clean_inputs, clean_options = validate_parts(scenario, inputs, options)
    summary = results_summary(results)
    if not isinstance(saved_at, str) or not saved_at.strip():
        saved_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    case = {
        "format": CASE_FORMAT,
        "format_version": CASE_FORMAT_VERSION,
        "scenario": scenario,
        "version": version,
        "build": build,
        "saved_at": saved_at.strip()[:64],
        "inputs": clean_inputs,
        "options": clean_options,
        "results": summary,
    }
    note_text = _clean_note(note)
    if note_text:
        case["note"] = note_text
    return case


def save_text(scenario, inputs, options, results, version, build, saved_at=None, note=None) -> str:
    case = make_case(scenario, inputs, options, results, version, build, saved_at=saved_at, note=note)
    return json.dumps(case, indent=2, ensure_ascii=False) + "\n"


def parse_case_text(text: str) -> dict:
    if not isinstance(text, str) or not text.strip():
        _fail("Case file is damaged: the file is empty.")
    if len(text.encode("utf-8")) > MAX_FILE_BYTES:
        _fail(f"Case file is damaged: the file is too large (at most {MAX_FILE_BYTES:,} bytes).")
    try:
        data = json.loads(text)
    except (json.JSONDecodeError, ValueError):
        _fail("Case file is damaged: the text is not valid JSON.")
    if not isinstance(data, dict):
        _fail("Case file is damaged: the top level must be a JSON object with format, format_version, scenario, "
              "version, build, inputs, options and results.")
    fmt = data.get("format")
    if fmt != CASE_FORMAT:
        _fail(f"Field format must be {CASE_FORMAT}; got {_show(fmt)}.")
    fv = data.get("format_version")
    if isinstance(fv, bool) or not isinstance(fv, int) or fv != CASE_FORMAT_VERSION:
        _fail(f"Field format_version must be {CASE_FORMAT_VERSION}; got {_show(fv)}.")
    version = _text(data, "version", "version", "text, for example 0.1", max_len=40)
    build = _text(data, "build", "build", "1 to 64 letters, numbers, dots or hyphens", max_len=64)
    if not re.fullmatch(r"[A-Za-z0-9._-]{1,64}", build):
        _fail(f"Field build must be 1 to 64 letters, numbers, dots or hyphens; got {_show(build)}.")
    scenario = _choice(data, "scenario", "scenario", SCENARIOS)
    if "inputs" not in data or not isinstance(data["inputs"], dict):
        _fail("Field inputs is missing; it must be an object with the case inputs.")
    if "options" not in data or not isinstance(data["options"], dict):
        _fail("Field options is missing; it must be an object with the case options.")
    if "results" not in data:
        _fail("Field results is missing; it must hold the saved forecast.")
    clean_inputs, clean_options = validate_parts(scenario, data["inputs"], data["options"])
    summary = _validate_results(data["results"])
    saved_at = data.get("saved_at")
    if saved_at is not None:
        if not isinstance(saved_at, str) or len(saved_at) > 64:
            _fail(f"Field saved_at must be text of at most 64 characters; got {_show(saved_at)}.")
        saved_at = saved_at.strip()
    out = {
        "format": CASE_FORMAT,
        "format_version": CASE_FORMAT_VERSION,
        "scenario": scenario,
        "version": version,
        "build": build,
        "inputs": clean_inputs,
        "options": clean_options,
        "results": summary,
    }
    if saved_at:
        out["saved_at"] = saved_at
    if "note" in data and data.get("note") is not None:
        note = _clean_note(data.get("note"))
        if note:
            out["note"] = note
    return out


CSV_COLUMNS = (
    "case_name", "pipe_material", "inner_radius_cm", "wall_thickness_cm", "detection_limit", "unit",
    "sample_days_count", "budget", "forecast_day", "sample_wait_hours",
    "fit_q05", "fit_q25", "fit_q50", "fit_q75", "fit_q95",
    "forecast_low", "forecast_high", "status", "saved_at", "note",
)


def _csv_name(raw, index: int) -> str:
    name = str(raw or "").strip().replace("\\", "/").split("/")[-1]
    name = re.sub(r"[\x00-\x1f]", "", name).strip()[:200]
    return name or f"Case {index}"


def _csv_num(value):
    if value is None:
        return ""
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, (int, float)) and math.isfinite(value):
        number = float(value)
        if number.is_integer():
            return str(int(number))
        return format(number, ".10g")
    return str(value)


def _case_status(results: dict) -> str:
    diagnostics = results.get("diagnostics") or {}
    if diagnostics.get("mismatch") or diagnostics.get("flow_blocked") or diagnostics.get("options_not_used"):
        return "warning"
    return "pass"


def _csv_row(name: str, case: dict, saved_at_fallback=None, note=None) -> dict:
    scenario = case["scenario"]
    inputs, results = case["inputs"], case["results"]
    qoi = results["qoi"]
    quantiles = qoi["quantiles"]
    diagnostics = results.get("diagnostics") or {}
    forecast_day = None
    wait_hours = inputs.get("forecast_stagnation_hours")
    if scenario == "epa":
        meta = S.epa_case(inputs["sheet"])
        material = meta.get("material", "")
        radius = meta.get("inner_radius_cm")
        wall = meta.get("wall_cm")
        sample_days = len(inputs.get("observed_days") or [])
        forecast_day = qoi.get("day")
    else:
        radius = inputs.get("inner_radius_cm")
        wall = inputs.get("wall_cm")
        if scenario == "field":
            geometry = inputs.get("geometry", "")
            preset = S.GEOMETRY_PRESETS.get(geometry)
            if preset:
                radius, wall = preset
            material = "PEX" if "PEX" in geometry.upper() else ("HDPE" if "HDPE" in geometry.upper() else geometry)
        else:
            material = inputs.get("material", "")
        sample_days = len(inputs.get("observations") or [])
        forecast_day = inputs.get("forecast_day")
    if forecast_day is None:
        forecast_day = qoi.get("t_start")
    if forecast_day is None:
        forecast_day = qoi.get("day")
    if forecast_day is None and scenario == "epa":
        forecast_day = 27
    if wait_hours is None:
        wait_hours = results.get("forecast_stagnation_hours")
    if wait_hours is None:
        wait_hours = qoi.get("stagnation_hours")
    if wait_hours is None and qoi.get("tau") is not None:
        wait_hours = round(float(qoi["tau"]) * 24.0, 6)
    if wait_hours is None and scenario == "epa":
        wait_hours = 72
    detection_limit = diagnostics.get("dl")
    if detection_limit is None:
        sampled_dl = [o.get("dl") for o in (inputs.get("observations") or [])
                      if o.get("sampled", True) is not False and o.get("dl") is not None]
        detection_limit = sampled_dl[-1] if sampled_dl else None
    saved_at = case.get("saved_at") or saved_at_fallback or ""
    saved_at = str(saved_at).strip()[:64] if saved_at else ""
    note_text = _clean_note(case.get("note") if note is None else note)
    return {
        "case_name": name,
        "pipe_material": material,
        "inner_radius_cm": _csv_num(radius),
        "wall_thickness_cm": _csv_num(wall),
        "detection_limit": _csv_num(detection_limit),
        "unit": results.get("units") or ("mg/L" if scenario == "epa" else "µg/L"),
        "sample_days_count": _csv_num(sample_days),
        "budget": _csv_num(inputs.get("budget")),
        "forecast_day": _csv_num(forecast_day),
        "sample_wait_hours": _csv_num(wait_hours),
        "fit_q05": _csv_num(quantiles.get("q05")),
        "fit_q25": _csv_num(quantiles.get("q25")),
        "fit_q50": _csv_num(quantiles.get("q50")),
        "fit_q75": _csv_num(quantiles.get("q75")),
        "fit_q95": _csv_num(quantiles.get("q95")),
        "forecast_low": _csv_num(quantiles.get("q05")),
        "forecast_high": _csv_num(quantiles.get("q95")),
        "status": _case_status(results),
        "saved_at": saved_at,
        "note": note_text,
    }


def case_summary_row(name: str, case: dict) -> dict:
    """One export-style summary record for a freshly saved case."""
    return _csv_row(_csv_name(name, 1), case)


CASE_FILE_NOT_CASE = "This is not a PipeMemory case file."
CASE_FILE_NAME_MAX = 240


def _case_name_slug(case_name) -> str:
    text = str(case_name or "").strip()
    text = re.sub(r"\.(json|txt)(?=( \(\d+\))?$)", "", text, flags=re.IGNORECASE)
    if text.lower().startswith("pipememory-"):
        text = text[len("pipememory-"):]
    if text.lower().startswith("case-"):
        text = text[len("case-"):]
    text = re.sub(r"[^A-Za-z0-9._-]+", "-", text).strip("-._")
    return text[:60].strip("-._")


def case_file_download_name(case_name, saved_at=None) -> str:
    """Name for the one-file download: pipememory-case-<case name or date>.json."""
    slug = _case_name_slug(case_name)
    if not slug:
        stamp = str(saved_at or "").strip()
        found = re.match(r"(\d{4}-\d{2}-\d{2})", stamp)
        slug = found.group(1) if found else datetime.now(timezone.utc).strftime("%Y-%m-%d")
    return f"pipememory-case-{slug}.json"


def _clean_case_name(raw, fallback="") -> str:
    if raw is None:
        text = ""
    elif not isinstance(raw, str):
        _fail(f"Field case_name must be text of 1 to {CASE_FILE_NAME_MAX} characters; got {_show(raw)}.")
    else:
        text = raw
    text = re.sub(r"[\x00-\x1f]", "", text).strip()
    if len(text) > CASE_FILE_NAME_MAX:
        _fail(f"Field case_name must be at most {CASE_FILE_NAME_MAX} characters.")
    return text or fallback


def uploaded_case_name(file_name) -> str:
    """Fallback case name for an older case file that has no case_name inside."""
    text = str(file_name or "").strip().replace("\\", "/").split("/")[-1]
    text = re.sub(r"[\x00-\x1f]", "", text).strip()
    if len(text) > CASE_FILE_NAME_MAX:
        text = text[:CASE_FILE_NAME_MAX].strip()
    if not text:
        text = case_file_download_name("", None)
    return text


def unique_case_file_name(name: str, existing=None) -> tuple[str, bool]:
    """Keep an existing saved case; a same-name open becomes '<name> (2)', then '(3)'."""
    base = str(name or "").strip()
    names = {str(n or "").strip() for n in (existing or [])}
    if base not in names:
        return base, False
    number = 2
    while f"{base} ({number})" in names:
        number += 1
    return f"{base} ({number})", True


def case_file_save(case_name, note, saved_at, text) -> dict:
    """Build one small plain case file for a saved case.

    The file is the normal pipememory-case JSON plus the saved case name, note and
    saved time, so the same rows, settings and result summary come back on open.
    """
    case = parse_case_text(text)
    raw_saved = saved_at.strip()[:64] if isinstance(saved_at, str) and saved_at.strip() else ""
    if not raw_saved:
        old_saved = case.get("saved_at")
        raw_saved = old_saved.strip()[:64] if isinstance(old_saved, str) and old_saved.strip() else ""
    if not raw_saved:
        raw_saved = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    name = _clean_case_name(case_name, fallback="")
    if not name:
        name = case_file_download_name("", raw_saved)
    clean_note = _clean_note(note)
    out = {
        "format": CASE_FORMAT,
        "format_version": CASE_FORMAT_VERSION,
        "scenario": case["scenario"],
        "version": case["version"],
        "build": case["build"],
        "saved_at": raw_saved,
        "case_name": name,
        "inputs": case["inputs"],
        "options": case["options"],
        "results": case["results"],
    }
    if clean_note:
        out["note"] = clean_note
    body = json.dumps(out, indent=2, ensure_ascii=False) + "\n"
    filename = case_file_download_name(name, raw_saved)
    return {
        "text": body,
        "filename": filename,
        "case_name": name,
        "note": clean_note,
        "saved_at": raw_saved,
        "line": f"Case file saved: {filename}.",
    }


def case_file_open(text, file_name="", existing_names=None) -> dict:
    """Check one chosen case file and return a saved-case record, without rerunning it.

    A file that is not a PipeMemory case file gets one plain line. A real case file
    with bad data gets the same validation words used by Open case. Nothing is added
    when any check fails; a same-name case is kept and the new one gets ' (2)'.
    """
    if not isinstance(text, str) or not text.strip():
        _fail(CASE_FILE_NOT_CASE)
    if len(text.encode("utf-8")) > MAX_FILE_BYTES:
        _fail(f"Case file is damaged: the file is too large (at most {MAX_FILE_BYTES:,} bytes).")
    try:
        data = json.loads(text)
    except (json.JSONDecodeError, ValueError):
        if CASE_FORMAT in text:
            _fail("Case file is damaged: the text is not valid JSON.")
        _fail(CASE_FILE_NOT_CASE)
    if not isinstance(data, dict) or data.get("format") != CASE_FORMAT:
        _fail(CASE_FILE_NOT_CASE)
    case = parse_case_text(text)
    raw_name = data.get("case_name")
    if raw_name is None or raw_name == "":
        base_name = uploaded_case_name(file_name)
    else:
        base_name = _clean_case_name(raw_name, fallback="") or uploaded_case_name(file_name)
    final_name, renamed = unique_case_file_name(base_name, existing_names)
    out = {
        "format": CASE_FORMAT,
        "format_version": CASE_FORMAT_VERSION,
        "scenario": case["scenario"],
        "version": case["version"],
        "build": case["build"],
    }
    if case.get("saved_at"):
        out["saved_at"] = str(case["saved_at"]).strip()[:64]
    out["case_name"] = final_name
    out["inputs"] = case["inputs"]
    out["options"] = case["options"]
    out["results"] = case["results"]
    clean_note = _clean_note(case.get("note"))
    if clean_note:
        out["note"] = clean_note
    body = json.dumps(out, indent=2, ensure_ascii=False) + "\n"
    record = case_summary_row(final_name, out)
    record["case_name"] = final_name
    record["saved_at"] = str(out.get("saved_at") or "").strip()[:64]
    record["note"] = clean_note
    record["case_text"] = body
    if renamed:
        line = f"Case file opened as {final_name}: a case with that name is already saved."
    else:
        line = f"Case file opened: {final_name}."
    return {
        "record": record,
        "case_name": final_name,
        "original_name": base_name,
        "renamed": renamed,
        "line": line,
    }


def export_cases_csv(entries) -> tuple[str, int, int]:
    """One CSV row per valid saved case; invalid entries are counted and left out."""
    rows, skipped = [], 0
    for index, entry in enumerate(entries or [], start=1):
        if not isinstance(entry, dict):
            skipped += 1
            continue
        try:
            name = _csv_name(entry.get("name"), index)
            case = parse_case_text(entry.get("text", ""))
            rows.append(_csv_row(name, case, entry.get("saved_at"), note=entry.get("note")))
        except (ValueError, KeyError, TypeError, AttributeError, IndexError):
            skipped += 1
    buf = io.StringIO(newline="")
    writer = csv.DictWriter(buf, fieldnames=CSV_COLUMNS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue(), len(rows), skipped


# Safe defaults for a missing export column. A default never invents a lab result:
# fit columns and saved_at stay empty, status stays unknown.
IMPORT_DEFAULTS = (
    ("case_name", "", "Case <row number>"),
    ("pipe_material", "HDPE", "HDPE"),
    ("inner_radius_cm", "1.028", "1.028"),
    ("wall_thickness_cm", "0.308", "0.308"),
    ("detection_limit", "", "(empty)"),
    ("unit", "µg/L", "µg/L"),
    ("sample_days_count", "1", "1"),
    ("budget", "0", "0"),
    ("forecast_day", "57", "57"),
    ("sample_wait_hours", "72", "72"),
    ("fit_q05", "", "(empty)"),
    ("fit_q25", "", "(empty)"),
    ("fit_q50", "", "(empty)"),
    ("fit_q75", "", "(empty)"),
    ("fit_q95", "", "(empty)"),
    ("forecast_low", "", "(empty)"),
    ("forecast_high", "", "(empty)"),
    ("status", "unknown", "unknown"),
    ("saved_at", "", "(empty)"),
    ("note", "", "(empty)"),
)
IMPORT_DEFAULT_VALUE = {col: value for col, value, _ in IMPORT_DEFAULTS}
IMPORT_DEFAULT_TEXT = {col: text for col, _, text in IMPORT_DEFAULTS}
IMPORT_RESULT_LABELS = {
    "fit_q05": "Fit q05", "fit_q25": "Fit q25", "fit_q50": "Fit q50", "fit_q75": "Fit q75",
    "fit_q95": "Fit q95", "forecast_low": "Forecast low", "forecast_high": "Forecast high",
}
IMPORT_UNITS = ("µg/L", "ug/L", "mg/L")
IMPORT_MAX_ROWS = 1000


def import_cases_line(cases, skipped) -> str:
    n, m = len(cases), len(skipped)
    return f"{n} case{'s' if n != 1 else ''} imported, {m} skipped"


def _import_text(raw) -> str:
    return "" if raw is None else str(raw).strip()


def _import_number(raw, label: str, allowed: str, *, integer=False, lo=None, hi=None, lo_open=False, blank_ok=False):
    text = _import_text(raw)
    if text == "":
        if blank_ok:
            return None
        _fail(f"{label} is missing; it must be {allowed}.")
    try:
        value = float(text)
    except (TypeError, ValueError):
        _fail(f"{label} must be {allowed}; got {_show(text)}.")
    if not math.isfinite(value):
        _fail(f"{label} must be {allowed}; got {_show(text)}.")
    if integer and abs(value - round(value)) > 1e-9:
        _fail(f"{label} must be {allowed}; got {_show(text)}.")
    if lo is not None and (value <= lo if lo_open else value < lo):
        _fail(f"{label} must be {allowed}; got {_show(text)}.")
    if hi is not None and value > hi:
        _fail(f"{label} must be {allowed}; got {_show(text)}.")
    return int(round(value)) if integer else value


def _import_row(row: dict, data_index: int) -> dict:
    """One checked saved-case record, or a plain ValueError for the whole row."""
    name = _csv_name(row.get("case_name"), data_index)
    material = _import_text(row.get("pipe_material"))
    if material not in S.CUSTOM_MATERIALS:
        _fail(f"Pipe material must be one of {', '.join(S.CUSTOM_MATERIALS)}; got {_show(material)}.")
    unit = _import_text(row.get("unit"))
    if unit not in IMPORT_UNITS:
        _fail(f"Unit must be µg/L or mg/L; got {_show(unit)}.")
    factor = 1000.0 if unit == "mg/L" else 1.0
    ra_lo, ra_hi = S.CUSTOM_LIMITS["inner_radius_cm"]
    radius = _import_number(row.get("inner_radius_cm"), "Inner radius",
                            f"from {ra_lo:g} to {ra_hi:g} cm", lo=ra_lo, hi=ra_hi)
    wall_lo, wall_hi = S.CUSTOM_LIMITS["wall_cm"]
    wall = _import_number(row.get("wall_thickness_cm"), "Wall thickness",
                          f"from {wall_lo:g} to {wall_hi:g} cm", lo=wall_lo, hi=wall_hi)
    qday_lo, qday_hi = S.CUSTOM_LIMITS["forecast_day"]
    forecast_day = _import_number(row.get("forecast_day"), "Forecast day",
                                  f"a whole number from {qday_lo:g} to {qday_hi:g}",
                                  integer=True, lo=qday_lo, hi=qday_hi)
    wait_lo, wait_hi = S.SAMPLE_WAIT_LIMITS
    wait = _import_number(row.get("sample_wait_hours"), "Sample wait",
                          f"a whole number of hours from {wait_lo:g} to {wait_hi:g}",
                          integer=True, lo=wait_lo, hi=wait_hi)
    budget = _import_number(row.get("budget"), "Lab budget", "a whole number from 0 to 10",
                            integer=True, lo=0, hi=10)
    sample_days = _import_number(row.get("sample_days_count"), "Sample days count",
                                 "a whole number from 1 to 40", integer=True, lo=1, hi=40)
    min_dl = S.MIN_DL_UGL / factor
    max_dl = S.BENZENE_SOLUBILITY_UGL / factor
    dl = _import_number(row.get("detection_limit"), "Detection limit",
                        f"from {min_dl:g} to {max_dl:g} {unit} (or empty)",
                        lo=min_dl, hi=max_dl, blank_ok=True)
    results = {}
    for key in ("fit_q05", "fit_q25", "fit_q50", "fit_q75", "fit_q95", "forecast_low", "forecast_high"):
        raw = _import_text(row.get(key))
        if raw == "":
            results[key] = ""
            continue
        try:
            value = float(raw)
        except (TypeError, ValueError):
            _fail(f"{IMPORT_RESULT_LABELS[key]} must be a number; got {_show(raw)}.")
        if not math.isfinite(value):
            _fail(f"{IMPORT_RESULT_LABELS[key]} must be a number; got {_show(raw)}.")
        results[key] = _csv_num(value)
    status = _import_text(row.get("status"))
    if status not in ("pass", "warning", "unknown"):
        _fail(f"Status must be pass, warning or unknown; got {_show(status)}.")
    saved_at = _import_text(row.get("saved_at"))
    if len(saved_at) > 64:
        _fail("Saved time must be at most 64 characters.")
    try:
        note = _clean_note(row.get("note"))
    except ValueError as exc:
        _fail(str(exc))
    return {
        "case_name": name,
        "pipe_material": material,
        "inner_radius_cm": _csv_num(radius),
        "wall_thickness_cm": _csv_num(wall),
        "detection_limit": _csv_num(dl),
        "unit": unit,
        "sample_days_count": _csv_num(sample_days),
        "budget": _csv_num(budget),
        "forecast_day": _csv_num(forecast_day),
        "sample_wait_hours": _csv_num(wait),
        "fit_q05": results["fit_q05"],
        "fit_q25": results["fit_q25"],
        "fit_q50": results["fit_q50"],
        "fit_q75": results["fit_q75"],
        "fit_q95": results["fit_q95"],
        "forecast_low": results["forecast_low"],
        "forecast_high": results["forecast_high"],
        "status": status,
        "saved_at": saved_at,
        "note": note,
    }


def import_cases_csv(text: str, existing=None) -> dict:
    """Read an Export all cases CSV back into saved-case records.

    Every row is checked as one unit with the same input limits as a typed case.
    A bad row is skipped with its reason; a case with the same name and saved time
    as one already in `existing` (or earlier in the file) is skipped as already saved.
    """
    if not isinstance(text, str) or not text.strip():
        _fail("The file is empty.")
    if len(text.encode("utf-8")) > MAX_FILE_BYTES:
        _fail(f"The file is too large (at most {MAX_FILE_BYTES:,} bytes).")
    body = text.lstrip("\ufeff")
    reader = csv.reader(io.StringIO(body, newline=""))
    it = iter(reader)
    try:
        header = next(it)
    except StopIteration:
        _fail("The file is empty.")
    except csv.Error:
        _fail("The file is not valid CSV text.")
    fields = [_import_text(h) for h in header]
    if not any(f in CSV_COLUMNS for f in fields):
        _fail("The file is not a PIPEMEMORY export CSV: it has none of the export columns.")
    present = {}
    for i, field in enumerate(fields):
        if field in CSV_COLUMNS:
            present[field] = i
    missing = [col for col in CSV_COLUMNS if col not in present]
    filled = [{"column": col, "default": IMPORT_DEFAULT_TEXT[col]} for col in missing]
    seen = set()
    for item in existing or []:
        if isinstance(item, dict):
            seen.add((_import_text(item.get("case_name")), _import_text(item.get("saved_at"))))
        elif isinstance(item, (list, tuple)) and len(item) == 2:
            seen.add((_import_text(item[0]), _import_text(item[1])))
    cases, skipped = [], []
    data_index = 0
    while True:
        try:
            record = next(it)
        except StopIteration:
            break
        except csv.Error:
            _fail("The file is not valid CSV text.")
        row_number = reader.line_num
        if not record or not any(str(cell).strip() for cell in record):
            continue
        data_index += 1
        if data_index > IMPORT_MAX_ROWS:
            _fail(f"The file has more than {IMPORT_MAX_ROWS} rows.")
        row = {}
        for col in CSV_COLUMNS:
            if col in present:
                idx = present[col]
                row[col] = record[idx] if idx < len(record) else ""
            else:
                row[col] = IMPORT_DEFAULT_VALUE[col]
        raw_name = _csv_name(row.get("case_name"), data_index)
        try:
            case = _import_row(row, data_index)
        except ValueError as exc:
            skipped.append({"row": row_number, "case_name": raw_name, "reason": str(exc)})
            continue
        key = (case["case_name"], case["saved_at"])
        if key in seen:
            skipped.append({"row": row_number, "case_name": case["case_name"], "reason": "already saved"})
            continue
        seen.add(key)
        cases.append(case)
    return {
        "cases": cases,
        "skipped": skipped,
        "filled": filled,
        "summary": import_cases_line(cases, skipped),
    }


RUN_ALL_LIMIT = 20
RUN_ALL_COLUMNS = ("Case name", "Day forecast range", "Test plan count", "Sample wait (hours)", "Result")
RUN_ALL_KEYS = ("case_name", "day_forecast_range", "test_plan_count", "sample_wait_hours", "result")


def _run_range_text(lo, hi) -> str:
    """Same range text as the screen's fmtR helper."""
    if not _is_number(lo) or not _is_number(hi):
        return "–"

    def places(value) -> int:
        d = max(0, 2 - math.floor(math.log10(max(abs(value), 1e-9))))
        return min(3, d)

    return f"{float(lo):.{places(float(lo))}f}–{float(hi):.{places(float(hi))}f}"


def _run_short_reason(message: str) -> str:
    reason = " ".join(str(message or "").split()) or "The case file could not run."
    if not reason.startswith(("Case file", "Field ", "Could not run")):
        reason = "Could not run: " + reason
    return reason if len(reason) <= 240 else reason[:237] + "..."


def _run_all_ok_row(name: str, case: dict, result: dict) -> dict:
    scenario = case["scenario"]
    inputs = case["inputs"]
    qoi = result.get("qoi") if isinstance(result.get("qoi"), dict) else {}
    quant = qoi.get("quantiles") if isinstance(qoi.get("quantiles"), dict) else {}
    if scenario == "epa":
        day = qoi.get("day")
        if day is None:
            day = 27
    else:
        day = qoi.get("t_start")
        if day is None:
            day = inputs.get("forecast_day")
    wait = result.get("forecast_stagnation_hours")
    if wait is None:
        wait = qoi.get("stagnation_hours")
    if wait is None and _is_number(qoi.get("tau")):
        wait = round(float(qoi["tau"]) * 24.0, 6)
    if wait is None and scenario == "epa":
        wait = 72
    unit = "mg/L" if scenario == "epa" else "µg/L"
    day_text = _csv_num(day)
    range_text = _run_range_text(quant.get("q05"), quant.get("q95"))
    plan = result.get("plan") if isinstance(result.get("plan"), list) else []
    return {
        "case_name": name,
        "day_forecast_range": f"Day {day_text}: {range_text} {unit}".strip(),
        "test_plan_count": str(len(plan)),
        "sample_wait_hours": _csv_num(wait),
        "result": "PASS",
    }


def run_all_csv(rows) -> str:
    """One CSV row per table row, with the same values shown on the screen."""
    buf = io.StringIO(newline="")
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(RUN_ALL_COLUMNS)
    for row in rows or []:
        writer.writerow([str(row.get(key, "")) for key in RUN_ALL_KEYS])
    return buf.getvalue()


def run_all_cases(entries, total=None, filtered=False) -> dict:
    """Check and rerun up to 20 saved case files, one after another.

    A bad file becomes one row with a short reason and never stops the run.
    Rows and the CSV use the same display strings.
    """
    items = list(entries or [])
    listed = len(items)
    if isinstance(total, int) and not isinstance(total, bool) and total > listed:
        listed = total
    batch = items[:RUN_ALL_LIMIT]
    rows, ran, skipped = [], 0, 0
    for index, entry in enumerate(batch, start=1):
        name = _csv_name(entry.get("name") if isinstance(entry, dict) else None, index)
        try:
            if not isinstance(entry, dict):
                raise ValueError("Case file entry is damaged.")
            text = entry.get("text", "")
            case = parse_case_text(text)
            result = run_case(case)
            row = _run_all_ok_row(name, case, result)
            ran += 1
        except Exception as exc:  # one bad case must not stop the rest of the run
            row = {
                "case_name": name,
                "day_forecast_range": "",
                "test_plan_count": "",
                "sample_wait_hours": "",
                "result": _run_short_reason(str(exc)),
            }
            skipped += 1
        rows.append(row)
    limited = listed > RUN_ALL_LIMIT
    unit = "case" if ran == 1 else "cases"
    summary = f"{ran} {unit} run, {skipped} skipped"
    if limited:
        summary = f"Ran {RUN_ALL_LIMIT} of {listed}. {summary}"
    elif filtered:
        summary = f"Ran {len(batch)} of {listed}. {summary}"
    return {
        "rows": rows,
        "summary": summary,
        "total": listed,
        "ran": ran,
        "skipped": skipped,
        "limited": limited,
        "limit": RUN_ALL_LIMIT,
        "csv": run_all_csv(rows),
    }


SAMPLE_WAIT_OFFSETS = (24, 72, 168)
SAMPLE_WAIT_CAP = 2000
SAMPLE_WAIT_NO_DIFF_UGL = 0.05
WAIT_CHECK_TITLE = "Sample wait check"
WAIT_CHECK_COLUMNS = ("Sample wait (hours)", "Day forecast range", "Change from own wait (low / high)")
WAIT_CHECK_KEYS = ("wait_hours", "day_forecast_range", "change")


def wait_check_waits(base_hours: int) -> list[int]:
    """The case's own wait, +24, +72 and +168 hours, and the 2000-hour cap."""
    cap = int(S.SAMPLE_WAIT_LIMITS[1])
    base = int(base_hours)
    waits = {base, cap}
    for offset in SAMPLE_WAIT_OFFSETS:
        waits.add(min(base + offset, cap))
    return sorted(w for w in waits if 1 <= w <= cap)


def _wait_signed(value: float) -> str:
    if abs(value) < 0.005:
        return "0.00"
    return f"{value:+.2f}"


def _wait_day_range(scenario: str, inputs: dict, result: dict) -> str:
    qoi = result.get("qoi") if isinstance(result.get("qoi"), dict) else {}
    quant = qoi.get("quantiles") if isinstance(qoi.get("quantiles"), dict) else {}
    if scenario == "epa":
        day = qoi.get("day", 27)
    else:
        day = qoi.get("t_start", inputs.get("forecast_day"))
    unit = "mg/L" if scenario == "epa" else "µg/L"
    return f"Day {_csv_num(day)}: {_run_range_text(quant.get('q05'), quant.get('q95'))} {unit}".strip()


def wait_check_help(max_abs_change, unit="µg/L", *, has_longer=True) -> str:
    text = ("The change column shows how far the low and high ends of the day forecast range move "
            f"from the case's own wait, in {unit}. A shift under {SAMPLE_WAIT_NO_DIFF_UGL:g} {unit} at "
            "both ends makes no real difference to these numbers.")
    if has_longer and float(max_abs_change) < SAMPLE_WAIT_NO_DIFF_UGL:
        text += " A longer wait makes no real difference for this case."
    return text


def sample_wait_csv(rows) -> str:
    """One CSV row per table row, with the same values shown on the screen."""
    buf = io.StringIO(newline="")
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(WAIT_CHECK_COLUMNS)
    for row in rows or []:
        writer.writerow([str(row.get(key, "")) for key in WAIT_CHECK_KEYS])
    return buf.getvalue()


def wait_check_rows_line(rows_used: int, rows_in_file: int | None = None, truncated: bool = False) -> str:
    """Plain line that says how many rows the sample wait check used."""
    if truncated and rows_in_file and rows_in_file > rows_used:
        return f"Sample wait check: the first {rows_used:,} rows used; the file has {rows_in_file:,} rows."
    return f"Sample wait check: {rows_used:,} rows used."


def wait_check_samples_line(observations) -> str:
    """Plain line on whether the rows support this check, without inventing a count."""
    rows = list(observations or [])
    sampled = sum(1 for o in rows if isinstance(o, dict) and o.get("sampled", True) is not False)
    starts = []
    for o in rows:
        if not isinstance(o, dict):
            continue
        try:
            starts.append(float(o.get("t_start")))
        except (TypeError, ValueError):
            pass
    starts.sort()
    if any(b - a > S.FIELD_FILE_GAP_DAYS + 1e-9 for a, b in zip(starts, starts[1:])):
        return "The data cannot say yet."
    if sampled < S.FIELD_FILE_MIN_POINTS:
        need = S.FIELD_FILE_MIN_POINTS - sampled
        return f"{need} more sample{'s' if need != 1 else ''} {'are' if need != 1 else 'is'} needed."
    return "Enough samples are already in hand."


def sample_wait_check(scenario: str, inputs, options, *, rows_in_file=None, truncated: bool = False) -> dict:
    """Check one Field or Custom case at longer waits and compare with its own wait.

    The case's own wait is the first row and its day forecast range matches the normal
    forecast. Extra waits never change the caller's inputs or the case's own result.
    """
    if scenario == "epa":
        _fail("Sample wait check is not available for EPA lab evidence: its extraction days are fixed.")
    clean_inputs, clean_options = validate_parts(scenario, inputs, options,
                                                   max_rows=S.FIELD_FILE_MAX_ROWS if scenario == "field" else 40)
    if isinstance(inputs, dict):
        if rows_in_file is None:
            rows_in_file = inputs.get("rows_in_file")
        if not truncated:
            truncated = bool(inputs.get("truncated", False))
    rows_used = len(clean_inputs["observations"])
    try:
        total_rows = int(rows_in_file) if rows_in_file is not None else rows_used
    except (TypeError, ValueError):
        total_rows = rows_used
    total_rows = max(total_rows, rows_used)
    cut = bool(total_rows > rows_used or (truncated and total_rows > rows_used))
    base_wait = int(clean_inputs["forecast_stagnation_hours"])
    waits = wait_check_waits(base_wait)
    quants = S.sample_wait_quantiles(scenario, clean_inputs, clean_options, waits)
    rows = []
    base_q = None
    base_unit = "µg/L"
    max_abs_change = 0.0
    for wait, quant in zip(waits, quants):
        wait_inputs = dict(clean_inputs)
        wait_inputs["forecast_stagnation_hours"] = wait
        unit = "mg/L" if scenario == "epa" else "µg/L"
        if base_q is None:
            base_q = quant
            base_unit = unit
        q05, q95 = float(quant["q05"]), float(quant["q95"])
        b05, b95 = float(base_q["q05"]), float(base_q["q95"])
        d05, d95 = q05 - b05, q95 - b95
        max_abs_change = max(max_abs_change, abs(d05), abs(d95))
        rows.append({
            "wait_hours": str(wait),
            "day_forecast_range": _wait_day_range(
                scenario, wait_inputs, {"qoi": {"t_start": clean_inputs.get("forecast_day"), "quantiles": quant}}),
            "change": f"{_wait_signed(d05)} / {_wait_signed(d95)} {unit}",
            "is_own_wait": wait == base_wait,
        })
    has_longer = any(w > base_wait for w in waits)
    no_diff = bool(has_longer and max_abs_change < SAMPLE_WAIT_NO_DIFF_UGL)
    n = len(rows)
    summary = f"Sample wait check: {n} wait{'s' if n != 1 else ''} checked."
    out = {
        "title": WAIT_CHECK_TITLE,
        "base_wait_hours": base_wait,
        "unit": base_unit,
        "rows": rows,
        "summary": summary,
        "no_real_difference": no_diff,
        "help": wait_check_help(max_abs_change, base_unit, has_longer=has_longer),
        "csv": sample_wait_csv(rows),
    }
    if rows_used > 40:
        out.update(rows_used=rows_used, rows_in_file=total_rows, truncated=cut,
                   rows_line=wait_check_rows_line(rows_used, total_rows, cut),
                   samples_line=wait_check_samples_line(clean_inputs["observations"]))
    return out


DIFF_TOL_PCT = 0.1
PLAN_DIFF_KEYS = (
    ("rank", "plan row {i} rank"),
    ("t_start", "plan row {i} start day"),
    ("tau", "plan row {i} stagnation time"),
    ("reduction", "plan row {i} reduction"),
    ("expected_objective_after", "plan row {i} expected objective"),
    ("eig_bits", "plan row {i} eig_bits"),
)


def _signed_pct(live, saved) -> float:
    """Percent change of the reopened number from the saved number."""
    live, saved = float(live), float(saved)
    if saved == 0.0:
        return 0.0 if live == 0.0 else (100.0 if live > 0.0 else -100.0)
    return 100.0 * (live - saved) / abs(saved)


def results_difference(saved_results, live_results, tol_pct: float = DIFF_TOL_PCT) -> str | None:
    """One clause for the largest saved-vs-reopened difference outside tol_pct, else None.

    Compares the five quantiles, p_exceed, the number of plan rows and every
    numeric plan-row value. Percentages are relative to the saved number.
    """
    if not isinstance(saved_results, dict) or not isinstance(live_results, dict):
        return None
    diffs: list[tuple[float, str]] = []

    def add(label: str, live, saved):
        if _is_number(live) and _is_number(saved):
            pct = _signed_pct(live, saved)
            direction = "higher" if pct > 0 else "lower"
            diffs.append((abs(pct), f"The {label} is {abs(pct):.1f}% {direction} on this build."))

    s_qoi = saved_results.get("qoi") if isinstance(saved_results.get("qoi"), dict) else {}
    l_qoi = live_results.get("qoi") if isinstance(live_results.get("qoi"), dict) else {}
    s_quant = s_qoi.get("quantiles") if isinstance(s_qoi.get("quantiles"), dict) else {}
    l_quant = l_qoi.get("quantiles") if isinstance(l_qoi.get("quantiles"), dict) else {}
    for key in QUANTILES:
        add(key, l_quant.get(key), s_quant.get(key))
    add("p_exceed", l_qoi.get("p_exceed"), s_qoi.get("p_exceed"))

    s_plan = saved_results.get("plan") if isinstance(saved_results.get("plan"), list) else []
    l_plan = live_results.get("plan") if isinstance(live_results.get("plan"), list) else []
    if len(s_plan) != len(l_plan):
        add("number of plan rows", len(l_plan), len(s_plan))
    for i, (sp, lp) in enumerate(zip(s_plan, l_plan), start=1):
        if not isinstance(sp, dict) or not isinstance(lp, dict):
            continue
        for key, label in PLAN_DIFF_KEYS:
            add(label.format(i=i), lp.get(key), sp.get(key))

    if not diffs:
        return None
    worst, clause = max(diffs, key=lambda d: d[0])
    if worst <= tol_pct + 1e-12:
        return None
    return clause


def build_note(saved_build: str, opened_build: str, saved_results: dict, live_results: dict) -> str | None:
    """One line only when the reopened numbers differ from the saved numbers by more than 0.1%."""
    clause = results_difference(saved_results, live_results)
    if clause is None:
        return None
    return f"Made with build {saved_build}; opened with build {opened_build}. {clause}"


def run_case(case: dict) -> dict:
    scenario = case["scenario"]
    inp = case["inputs"]
    opt = case["options"]
    if scenario == "epa":
        return S.epa_analyze(inp["sheet"], inp["observed_days"], budget=inp["budget"],
                             reveal_target=opt["reveal_target"], slow_path=opt["slow_path"])
    if scenario == "field":
        return S.field_analyze([dict(o) for o in inp["observations"]], budget=inp["budget"],
                               objective=inp["objective"], threshold=inp["threshold"],
                               geometry=inp["geometry"], forecast_stagnation_hours=inp["forecast_stagnation_hours"],
                               forecast_day=inp.get("forecast_day", S.FIELD_QOI.t_start),
                               slow_path=opt["slow_path"])
    return S.custom_analyze(
        [dict(o) for o in inp["observations"]], budget=inp["budget"], objective=inp["objective"],
        threshold=inp["threshold"], units=inp["units"], material=inp["material"],
        inner_radius_cm=inp["inner_radius_cm"], wall_cm=inp["wall_cm"], forecast_day=inp["forecast_day"],
        flush_log_confirmed=opt["flush_log_confirmed"], forecast_stagnation_hours=inp["forecast_stagnation_hours"],
        wall_uncertain=opt["wall_uncertain"], adaptive_sigma=opt["adaptive_sigma"],
        large_ensemble=opt["large_ensemble"], flow_uncertain=opt["flow_uncertain"],
        flow_ramp=opt["flow_ramp"], slow_path=opt["slow_path"],
    )
