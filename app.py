"""PIPEMEMORY web app: FastAPI JSON API over the scientific modules + static frontend (web/).

Run:  .venv/bin/python -m uvicorn app:app --port 8000
"""
from __future__ import annotations

import json
import mimetypes
import re
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from webapp import casefile as CF
from webapp import report as RPT
from webapp import selfcheck as SC
from webapp import service as S
from webapp import whats_new as WN

# Slim serverless images may lack these in their MIME table.
mimetypes.add_type("image/webp", ".webp")
mimetypes.add_type("text/javascript", ".js")

ROOT = Path(__file__).resolve().parent
WEB = ROOT / "web"
RESULTS = ROOT / "results"
CHANGELOG = ROOT / "CHANGELOG.md"

app = FastAPI(title="PIPEMEMORY", version=S.APP_VERSION, docs_url="/api/docs")


@app.middleware("http")
async def revalidate_static(request, call_next):
    """Pages, styles and scripts are revalidated on every load so visitors never run a stale mix of files."""
    resp = await call_next(request)
    if not request.url.path.startswith("/api/"):
        resp.headers["Cache-Control"] = "no-cache"
    return resp


MAX_BODY = 16_000_000  # bytes; a 20,000-row Field case save or analyze request is a few MB


@app.middleware("http")
async def limit_body(request, call_next):
    n = request.headers.get("content-length")
    if n is not None and n.isdigit() and int(n) > MAX_BODY:
        return JSONResponse({"detail": "Request too large."}, status_code=413)
    return await call_next(request)


_FIELD = {"t_start": "Test start (day)", "tau": "Stagnation (days)", "value": "Measured value", "dl": "Detection limit",
          "budget": "Lab budget", "threshold": "Threshold", "observations": "Measurements", "tests": "Tests",
          "wall_cm": "Wall thickness", "inner_radius_cm": "Inner radius", "forecast_day": "Forecast day",
          "forecast_stagnation_hours": S.SAMPLE_WAIT_LABEL,
          "units": "Units", "material": "Pipe material", "sampled": "Sampled", "source": "Source",
          "D_cm2_s": "Diffusivity D", "K": "Partition coefficient K", "C_exp": "Exposure concentration",
          "T_exp_days": "Exposure duration", "observed_days": "Observed days", "note": "Note"}


def _plain_error(raw: str) -> str:
    raw = raw or "invalid"
    if raw.startswith("Input should be a valid number"):
        return "must be a number"
    if raw.startswith("Input should be a valid integer"):
        return "must be a whole number"
    if raw.startswith("Input should be a valid list"):
        return "must be a list"
    if raw.startswith("Input should be a valid dictionary or instance"):
        return "must be a row object"
    if raw == "Field required":
        return "is missing. Enter a value"
    return raw.replace("Input should be", "must be")


@app.exception_handler(RequestValidationError)
async def invalid_input(request, exc):
    msgs = []
    for e in exc.errors()[:3]:
        loc = [str(x) for x in e.get("loc", []) if x != "body"]
        key = next((x for x in reversed(loc) if x in _FIELD), loc[-1] if loc else "")
        name = _FIELD.get(key, " ".join(loc) or "Input")
        row = next((int(x) + 1 for x in loc if x.isdigit()), None)
        msg = _plain_error(e.get("msg", "invalid"))
        if key == "budget":
            msg = "must be a whole number from 0 to 10"
        elif key == "forecast_day":
            msg = "must be a whole day from 1 to 365"
        elif key == "forecast_stagnation_hours":
            msg = "must be a whole number of hours from 1 to 2000"
        msgs.append(f"{name}{f' (row {row})' if row else ''}: {msg}")
    return JSONResponse({"detail": "Invalid input. " + "; ".join(msgs) + "."}, status_code=422)


@app.exception_handler(Exception)
async def unexpected(request, exc):
    # Never leak a traceback; the client shows this message as a toast.
    return JSONResponse({"detail": "The solver could not complete this request. Please check the inputs and try again."}, status_code=500)


def _guard(fn, *a, **kw):
    try:
        return fn(*a, **kw)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


# Input limits. Generous enough for any real investigation, tight enough that one request cannot
# exhaust a serverless function (every list is bounded, every number finite and in a physical range).
MAX_OBS = 60
FIELD_MAX_OBS = S.FIELD_FILE_MAX_ROWS
Fin = dict(allow_inf_nan=False)


class EpaReq(BaseModel):
    sheet: str = Field("Fig2a", max_length=16)
    observed_days: list[int] | None = Field(None, max_length=40)
    budget: int = Field(3, ge=0, le=10)
    reveal_target: bool = False
    slow_path: bool = False
    wide_range: bool = False


class Obs(BaseModel):
    t_start: float = Field(ge=0, le=365, **Fin)
    tau: float = Field(ge=0, le=30, **Fin)
    value: float | None = Field(None, **Fin)
    dl: float | None = Field(None, **Fin)
    source: str | None = Field(None, max_length=40)
    sampled: bool = True


class TestSpec(BaseModel):
    t_start: float = Field(ge=0, le=365, **Fin)
    tau: float = Field(ge=0, le=30, **Fin)


class FieldReq(BaseModel):
    observations: list[Obs] | None = Field(None, max_length=FIELD_MAX_OBS)
    budget: int = Field(3, ge=0, le=10)
    objective: str = Field("qoi_var", max_length=24)
    threshold: float = Field(5.0, gt=0, le=1e6, **Fin)
    geometry: str | None = Field(None, max_length=40)
    forecast_day: float = Field(S.FIELD_QOI.t_start, ge=1, le=365, **Fin)
    forecast_stagnation_hours: int = Field(S.SAMPLE_WAIT_DEFAULT_HOURS, ge=1, le=2000)
    slow_path: bool = False
    dl_multiplier: float = Field(1.0, ge=0.1, le=10, **Fin)
    wide_range: bool = False


class RevealReq(BaseModel):
    t_start: float = Field(ge=0, le=365, **Fin)
    tau: float = Field(ge=0, le=30, **Fin)
    observations: list[Obs] = Field([], max_length=MAX_OBS)
    geometry: str | None = Field(None, max_length=40)


class _FramesBase(BaseModel):
    D_cm2_s: float = Field(gt=0, le=1e-6, **Fin)
    K: float = Field(gt=0, le=1e4, **Fin)
    C_exp: float = Field(ge=0, le=1e9, **Fin)
    T_exp_days: float = Field(gt=0, le=400, **Fin)


class EpaFramesReq(_FramesBase):
    sheet: str = Field("Fig2a", max_length=16)
    upto_day: int = Field(27, ge=0, le=60)


class FieldFramesReq(_FramesBase):
    tests: list[TestSpec] = Field([], max_length=MAX_OBS)
    geometry: str | None = Field(None, max_length=40)


class CustomReq(BaseModel):
    observations: list[Obs] = Field([], max_length=MAX_OBS)
    budget: int = Field(3, ge=0, le=10)
    objective: str = Field("qoi_var", max_length=24)
    threshold: float = Field(5.0, gt=0, le=1e6, **Fin)
    units: str = Field("ug/L", max_length=8)
    material: str = Field("HDPE", max_length=8)
    inner_radius_cm: float | str | None = None
    wall_cm: float | str | None = None
    forecast_day: float = Field(57.0, **Fin)
    forecast_stagnation_hours: int = Field(S.SAMPLE_WAIT_DEFAULT_HOURS, ge=1, le=2000)
    flush_log_confirmed: bool = False
    wall_uncertain: bool = False
    adaptive_sigma: bool = False
    large_ensemble: bool = False
    flow_uncertain: bool = False
    flow_ramp: bool = False
    defer_wall_check: bool = False
    defer_sensitivity: bool = False
    slow_path: bool = False
    wide_range: bool = False


class CustomFramesReq(_FramesBase):
    tests: list[TestSpec] = Field([], max_length=MAX_OBS)
    material: str = Field("HDPE", max_length=8)
    inner_radius_cm: float | str | None = None
    wall_cm: float | str | None = None


class ExportReq(BaseModel):
    state: dict[str, Any]


class ReportReq(BaseModel):
    state: dict[str, Any]
    case_build: str | None = Field(default=None, max_length=64)
    case_note: str | None = Field(default=None, max_length=800)
    data_file: str | None = Field(default=None, max_length=200)
    sample: bool = False
    rows_read: int | None = Field(default=None, ge=1, le=FIELD_MAX_OBS)
    read_seconds: float | None = Field(default=None, ge=0, le=3600, **Fin)
    rows_in_file: int | None = Field(default=None, ge=1, le=10_000_000)
    truncated: bool = False
    limit_unit: str | None = Field(default=None, max_length=8)
    data_unit: str | None = Field(default=None, max_length=8)
    range_check: dict | None = None


class MethodsNoteReq(BaseModel):
    state: dict[str, Any]
    data_file: str | None = Field(default=None, max_length=200)
    sample: bool = False
    rows_read: int | None = Field(default=None, ge=1, le=FIELD_MAX_OBS)
    read_seconds: float | None = Field(default=None, ge=0, le=3600, **Fin)
    rows_in_file: int | None = Field(default=None, ge=1, le=10_000_000)
    truncated: bool = False
    limit_unit: str | None = Field(default=None, max_length=8)
    data_unit: str | None = Field(default=None, max_length=8)
    limit_source: str | None = Field(default=None, max_length=8)
    detection_limit_source: str | None = Field(default=None, max_length=8)
    rows_with_own_limit: int | None = Field(default=None, ge=0, le=10_000_000)
    own_limit_count: int | None = Field(default=None, ge=0, le=10_000_000)
    has_own_limits: bool | None = None


class CaseSaveReq(BaseModel):
    scenario: str = Field(max_length=16)
    inputs: dict[str, Any]
    options: dict[str, Any]
    results: dict[str, Any]
    note: str | None = Field(default=None, max_length=CF.CASE_NOTE_MAX)


class CaseOpenReq(BaseModel):
    text: str = Field(max_length=CF.MAX_FILE_BYTES + 10_000)


class CompareCaseReq(BaseModel):
    name: str = Field(default="", max_length=200)
    text: str = ""


class CompareReq(BaseModel):
    a: CompareCaseReq
    b: CompareCaseReq


class ExportCaseReq(BaseModel):
    name: str = Field(default="", max_length=200)
    text: str = Field(default="", max_length=CF.MAX_FILE_BYTES + 10_000)
    saved_at: str | None = Field(default=None, max_length=64)
    note: str | None = Field(default=None, max_length=CF.CASE_NOTE_MAX)


class ExportCasesReq(BaseModel):
    cases: list[ExportCaseReq] = Field(default_factory=list, max_length=100)


class ImportExistingCase(BaseModel):
    case_name: str = Field(default="", max_length=200)
    saved_at: str = Field(default="", max_length=64)


class ImportCasesReq(BaseModel):
    text: str = Field(max_length=CF.MAX_FILE_BYTES + 10_000)
    existing: list[ImportExistingCase] = Field(default_factory=list, max_length=2000)


class RunAllCaseReq(BaseModel):
    name: str = Field(default="", max_length=200)
    text: str = Field(default="", max_length=CF.MAX_FILE_BYTES + 10_000)


class RunAllCasesReq(BaseModel):
    cases: list[RunAllCaseReq] = Field(default_factory=list, max_length=200)
    total: int | None = Field(default=None, ge=0, le=100000)
    filtered: bool = False


class SampleWaitCheckReq(BaseModel):
    scenario: str = Field(max_length=16)
    inputs: dict[str, Any]
    options: dict[str, Any]
    rows_read: int | None = Field(default=None, ge=1, le=S.FIELD_FILE_MAX_ROWS)
    rows_in_file: int | None = Field(default=None, ge=1, le=10_000_000)
    truncated: bool = False


class CaseFileSaveReq(BaseModel):
    case_name: str = Field(default="", max_length=CF.CASE_FILE_NAME_MAX)
    note: str | None = Field(default=None, max_length=CF.CASE_NOTE_MAX)
    saved_at: str | None = Field(default=None, max_length=64)
    text: str = Field(default="", max_length=CF.MAX_FILE_BYTES + 10_000)


class CaseFileOpenReq(BaseModel):
    text: str = Field(default="", max_length=CF.MAX_FILE_BYTES + 10_000)
    file_name: str = Field(default="", max_length=200)
    existing_names: list[str] = Field(default_factory=list, max_length=1000)


@app.get("/api/health")
def health():
    return {"ok": True}


@app.get("/api/selfcheck")
def selfcheck_run():
    return SC.run_selfcheck()


@app.get("/api/selfcheck/case/{key}")
def selfcheck_case(key: str):
    """One fixed self-check case, for the in-app Check this copy panel."""
    if key not in SC.CASE_KEYS:
        raise HTTPException(status_code=404, detail="Unknown self-check case")
    return SC.run_case(key)


@app.get("/api/whats-new")
def whats_new():
    """Top section of this copy's local CHANGELOG.md; no outside request."""
    return JSONResponse(WN.latest_section(CHANGELOG))


@app.get("/api/meta")
def meta():
    return dict(version=S.APP_VERSION, build=SC.build_commit(),
                epa_cases=S.epa_cases_meta(), sigma=S.SIGMA, lab_dl_mgL=S.LAB_DL_MGL, field_dl_ugL=S.FIELD_DL_UGL,
                thresholds=dict(federal_mcl_ugL=S.MCL_FED_UGL, california_mcl_ugL=S.MCL_CA_UGL),
                field_geometry=S.FIELD_GEOMETRY, geometry_presets=S.GEOMETRY_PRESETS,
                field_default_observations=S.field_default_observations(),
                field_candidate_grid=dict(starts=list(S.FIELD_STARTS), taus=list(S.FIELD_TAUS)),
                field_qoi=dict(t_start=S.FIELD_QOI.t_start, tau=S.FIELD_QOI.tau),
                sample_wait=dict(label=S.SAMPLE_WAIT_LABEL, default_hours=S.SAMPLE_WAIT_DEFAULT_HOURS,
                                 warn_above_hours=S.SAMPLE_WAIT_WARN_ABOVE_HOURS,
                                 checked_up_to_hours=S.SAMPLE_WAIT_CHECK_UP_TO_HOURS,
                                 limits=list(S.SAMPLE_WAIT_LIMITS)),
                custom=dict(materials=S.CUSTOM_MATERIALS, units=list(S.CUSTOM_UNITS), limits=S.CUSTOM_LIMITS,
                            sample_wait_label=S.SAMPLE_WAIT_LABEL,
                            default_forecast_stagnation_hours=S.SAMPLE_WAIT_DEFAULT_HOURS,
                            forecast_stagnation_warn_above_hours=S.SAMPLE_WAIT_WARN_ABOVE_HOURS,
                            measured_range=S.MEASURED_RANGE, assumptions=S.CUSTOM_ASSUMPTIONS,
                            taus=list(S.FIELD_TAUS), solubility_ugL=S.BENZENE_SOLUBILITY_UGL,
                            dl_range_ugL=[S.MIN_DL_UGL, S.BENZENE_SOLUBILITY_UGL]),
                limitations=S.LIMITATIONS, references=S.REFERENCES,
                strategies=[dict(key=k, name=n, desc=d) for k, n, d in S.STRATEGIES])


@app.post("/api/case/save")
def case_save(req: CaseSaveReq):
    try:
        build = SC.build_commit()
        case = CF.make_case(req.scenario, req.inputs, req.options, req.results, S.APP_VERSION, build, note=req.note)
        text = json.dumps(case, indent=2, ensure_ascii=False) + "\n"
        filename = f"pipememory-{req.scenario}-case.json"
        saved_case = CF.case_summary_row(filename, case)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    return dict(text=text, filename=filename, version=S.APP_VERSION, build=build, saved_case=saved_case)


@app.post("/api/cases/export")
def cases_export(req: ExportCasesReq):
    text, exported, skipped = CF.export_cases_csv([c.model_dump() for c in req.cases])
    return PlainTextResponse(text, media_type="text/csv; charset=utf-8", headers={
        "Content-Disposition": 'attachment; filename="pipememory_saved_cases.csv"',
        "X-Cases-Exported": str(exported),
        "X-Cases-Skipped": str(skipped),
    })


@app.post("/api/cases/import")
def cases_import(req: ImportCasesReq):
    try:
        return CF.import_cases_csv(req.text, [c.model_dump() for c in req.existing])
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@app.post("/api/cases/run-all")
def cases_run_all(req: RunAllCasesReq):
    return CF.run_all_cases([c.model_dump() for c in req.cases], total=req.total, filtered=req.filtered)


@app.post("/api/sample-wait-check")
def sample_wait_check(req: SampleWaitCheckReq):
    return _guard(CF.sample_wait_check, req.scenario, req.inputs, req.options,
                  rows_in_file=req.rows_in_file, truncated=req.truncated)


@app.post("/api/case-file/save")
def case_file_save(req: CaseFileSaveReq):
    return _guard(CF.case_file_save, req.case_name, req.note, req.saved_at, req.text)


@app.post("/api/case-file/open")
def case_file_open(req: CaseFileOpenReq):
    return _guard(CF.case_file_open, req.text, req.file_name, req.existing_names)


@app.post("/api/case/open")
def case_open(req: CaseOpenReq):
    try:
        case = CF.parse_case_text(req.text)
        result = CF.run_case(case)
    except ValueError as e:
        detail = str(e)
        if not detail.startswith(("Case file", "Field ")):
            detail = "Case not opened. " + detail
        raise HTTPException(status_code=422, detail=detail)
    opened = SC.build_commit()
    return dict(scenario=case["scenario"], inputs=case["inputs"], options=case["options"],
                version=case["version"], saved_build=case["build"], opened_build=opened,
                build_note=CF.build_note(case["build"], opened, case["results"], result), results=result)


@app.post("/api/epa/analyze")
def epa_analyze(req: EpaReq):
    return _guard(S.epa_analyze, req.sheet, req.observed_days, req.budget, reveal_target=req.reveal_target,
                  slow_path=req.slow_path, wide_range=req.wide_range)


@app.get("/api/epa/benchmark")
def epa_benchmark(budget: int = 2):
    return _guard(S.epa_benchmark, budget)


@app.post("/api/epa/frames")
def epa_frames(req: EpaFramesReq):
    return _guard(S.epa_scenario_frames, req.sheet, req.D_cm2_s, req.K, req.C_exp, req.T_exp_days, req.upto_day)


@app.post("/api/field/analyze")
def field_analyze(req: FieldReq):
    obs = None if req.observations is None else [o.model_dump() for o in req.observations]
    return _guard(S.field_analyze, obs, req.budget, req.objective, req.threshold, req.geometry,
                  forecast_stagnation_hours=req.forecast_stagnation_hours, forecast_day=req.forecast_day,
                  slow_path=req.slow_path, dl_multiplier=req.dl_multiplier, wide_range=req.wide_range)


@app.post("/api/field/reveal")
def field_reveal(req: RevealReq):
    return _guard(S.field_reveal, req.t_start, req.tau, [o.model_dump() for o in req.observations], req.geometry)


@app.post("/api/field/frames")
def field_frames(req: FieldFramesReq):
    return _guard(S.field_scenario_frames, req.D_cm2_s, req.K, req.C_exp, req.T_exp_days, [t.model_dump() for t in req.tests], req.geometry)


@app.post("/api/custom/analyze")
def custom_analyze(req: CustomReq):
    return _guard(S.custom_analyze, [o.model_dump() for o in req.observations], req.budget, req.objective,
                  req.threshold, req.units, req.material, req.inner_radius_cm, req.wall_cm, req.forecast_day,
                  req.flush_log_confirmed, forecast_stagnation_hours=req.forecast_stagnation_hours,
                  wall_uncertain=req.wall_uncertain, adaptive_sigma=req.adaptive_sigma,
                  large_ensemble=req.large_ensemble, flow_uncertain=req.flow_uncertain,
                  flow_ramp=req.flow_ramp, defer_wall_check=req.defer_wall_check,
                  defer_sensitivity=req.defer_sensitivity, slow_path=req.slow_path, wide_range=req.wide_range)


@app.post("/api/custom/sensitivity")
def custom_sensitivity(req: CustomReq):
    return _guard(S.custom_option_sensitivity, [o.model_dump() for o in req.observations], req.units,
                  req.material, req.inner_radius_cm, req.wall_cm, req.forecast_day, req.flush_log_confirmed,
                  forecast_stagnation_hours=req.forecast_stagnation_hours)


@app.get("/api/custom/epa_fig2b")
def custom_epa_fig2b():
    return _guard(S.custom_epa_fig2b_preset)


@app.post("/api/custom/wall_check")
def custom_wall_check(req: CustomReq):
    return {"wall_check": _guard(S.custom_wall_check, [o.model_dump() for o in req.observations], req.units,
                                 req.material, req.inner_radius_cm, req.wall_cm, req.forecast_day,
                                 req.flush_log_confirmed, forecast_stagnation_hours=req.forecast_stagnation_hours,
                                 wall_uncertain=req.wall_uncertain,
                                 adaptive_sigma=req.adaptive_sigma, flow_uncertain=req.flow_uncertain,
                                 flow_ramp=req.flow_ramp)}


class CsvReq(BaseModel):
    text: str = Field(max_length=900_000)
    date_order: str | None = Field(default=None, max_length=8)


@app.post("/api/custom/parse_csv")
def custom_parse_csv(req: CsvReq):
    return _guard(S.parse_custom_csv, req.text)


@app.post("/api/field/parse_csv")
def field_parse_csv(req: CsvReq):
    return _guard(S.parse_field_csv, req.text, date_order=req.date_order)


@app.post("/api/field/parse_xlsx")
async def field_parse_xlsx(request: Request):
    return _guard(S.parse_field_xlsx, await request.body())


def _example_field_csv() -> str:
    text = (WEB / "js" / "example_data.js").read_text(encoding="utf-8")
    found = re.search(r"export const EXAMPLE_CSV = `(.*?)`;", text, re.S)
    if not found:
        raise HTTPException(500, "The built-in example data is missing.")
    return found.group(1)


@app.get("/api/field/example.xlsx")
def field_example_xlsx():
    data = S.make_field_xlsx(_example_field_csv(), sheet_name="Example data")
    return Response(content=data, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": 'attachment; filename="pipememory-example.xlsx"'})


@app.get("/api/custom/template.csv")
def custom_template():
    return PlainTextResponse(S.CSV_TEMPLATE, media_type="text/csv",
                    headers={"Content-Disposition": 'attachment; filename="pipememory_custom_template.csv"'})


@app.post("/api/custom/frames")
def custom_frames(req: CustomFramesReq):
    return _guard(S.custom_scenario_frames, req.D_cm2_s, req.K, req.C_exp, req.T_exp_days,
                  [t.model_dump() for t in req.tests], req.material, req.inner_radius_cm, req.wall_cm)


@app.get("/api/benchmark/synthetic")
def synthetic_benchmark():
    b = S.synthetic_benchmark()
    if b is None:
        raise HTTPException(404, "The synthetic benchmark has not been generated yet.")
    return b


@app.get("/api/results/{name}")
def results_file(name: str):
    """Executed results from scripts (e.g. benchmark.json, epa_validation.json), if present."""
    if "/" in name or ".." in name or not name.endswith(".json"):
        raise HTTPException(404)
    p = RESULTS / name
    if not p.exists():
        raise HTTPException(404, f"{name} has not been generated yet.")
    return JSONResponse(json.loads(p.read_text()))


@app.post("/api/export")
def export(req: ExportReq):
    try:
        md = S.export_markdown(req.state)
    except (KeyError, TypeError, ValueError) as e:
        raise HTTPException(422, f"Cannot export this state: {e}")
    return PlainTextResponse(md, media_type="text/markdown",
                             headers={"Content-Disposition": 'attachment; filename="pipememory_investigation_plan.md"'})


@app.post("/api/report")
def report(req: ReportReq):
    try:
        page = RPT.print_report_html(req.state, build=SC.build_commit(), case_build=req.case_build,
                                     case_note=req.case_note, data_file=req.data_file, sample=req.sample,
                                     rows_read=req.rows_read, read_seconds=req.read_seconds,
                                     rows_in_file=req.rows_in_file, truncated=req.truncated,
                                     limit_unit=req.limit_unit, range_check=req.range_check)
    except (KeyError, TypeError, ValueError) as e:
        raise HTTPException(422, f"Cannot build this report: {e}")
    return HTMLResponse(page)


@app.get("/api/limits/print")
def limits_print():
    """Fixed Limits text only: no case, no result numbers and no outside files."""
    return HTMLResponse(RPT.print_limits_html())


@app.post("/api/report-file")
def report_file(req: ReportReq):
    """One self-contained offline report file with the same report words and an inline SVG chart."""
    try:
        page = RPT.print_report_html(req.state, build=SC.build_commit(), case_build=req.case_build,
                                     case_note=req.case_note, data_file=req.data_file, sample=req.sample,
                                     rows_read=req.rows_read, read_seconds=req.read_seconds,
                                     rows_in_file=req.rows_in_file, truncated=req.truncated,
                                     report_file=True, limit_unit=req.limit_unit, range_check=req.range_check)
    except (KeyError, TypeError, ValueError) as e:
        raise HTTPException(422, f"Cannot build this report file: {e}")
    return HTMLResponse(page)


@app.post("/api/methods-note")
def methods_note(req: MethodsNoteReq):
    return {"text": _guard(S.methods_note_text, req.state, data_file=req.data_file, sample=req.sample,
                               rows_read=req.rows_read, read_seconds=req.read_seconds,
                               rows_in_file=req.rows_in_file, truncated=req.truncated,
                               limit_unit=req.limit_unit, limit_source=req.limit_source,
                               data_unit=req.data_unit,
                               detection_limit_source=req.detection_limit_source,
                               rows_with_own_limit=req.rows_with_own_limit,
                               own_limit_count=req.own_limit_count,
                               has_own_limits=req.has_own_limits)}


@app.post("/api/compare")
def compare(req: CompareReq):
    page = RPT.compare_report_html(req.a.model_dump(), req.b.model_dump(), build=SC.build_commit())
    return HTMLResponse(page)


@app.get("/")
def index():
    return FileResponse(WEB / "index.html")


@app.get("/app")
def app_page():
    return FileResponse(WEB / "app.html")


@app.get("/selfcheck")
def selfcheck_page():
    html = (WEB / "selfcheck.html").read_text(encoding="utf-8")
    return HTMLResponse(html.replace("__APP_VERSION__", S.APP_VERSION))


@app.get("/docs/Using PipeMemory.md")
def using_pipe_memory_doc():
    """Serve the plain-text guide linked from README and Help, with no outside request."""
    return PlainTextResponse((ROOT / "docs" / "Using PipeMemory.md").read_text(encoding="utf-8"))


app.mount("/", StaticFiles(directory=WEB), name="web")
