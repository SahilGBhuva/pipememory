"""PIPEMEMORY web app: FastAPI JSON API over the scientific modules + static frontend (web/).

Run:  .venv/bin/python -m uvicorn app:app --port 8000
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from webapp import service as S

ROOT = Path(__file__).resolve().parent
WEB = ROOT / "web"
RESULTS = ROOT / "results"

app = FastAPI(title="PIPEMEMORY", version="0.1", docs_url="/api/docs")


@app.middleware("http")
async def revalidate_static(request, call_next):
    """Pages, styles and scripts are revalidated on every load so visitors never run a stale mix of files."""
    resp = await call_next(request)
    if not request.url.path.startswith("/api/"):
        resp.headers["Cache-Control"] = "no-cache"
    return resp


def _guard(fn, *a, **kw):
    try:
        return fn(*a, **kw)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


class EpaReq(BaseModel):
    sheet: str = "Fig2a"
    observed_days: list[int] | None = None
    budget: int = Field(3, ge=0, le=10)
    reveal_target: bool = False


class Obs(BaseModel):
    t_start: float
    tau: float
    value: float | None = None
    dl: float | None = None
    source: str | None = None
    sampled: bool = True


class FieldReq(BaseModel):
    observations: list[Obs] | None = None
    budget: int = Field(3, ge=0, le=10)
    objective: str = "qoi_var"
    threshold: float = 5.0
    geometry: str | None = None


class RevealReq(BaseModel):
    t_start: float
    tau: float
    observations: list[Obs] = []
    geometry: str | None = None


class EpaFramesReq(BaseModel):
    sheet: str = "Fig2a"
    D_cm2_s: float
    K: float
    C_exp: float
    T_exp_days: float
    upto_day: int = 27


class FieldFramesReq(BaseModel):
    D_cm2_s: float
    K: float
    C_exp: float
    T_exp_days: float
    tests: list[dict] = []
    geometry: str | None = None


class ExportReq(BaseModel):
    state: dict[str, Any]


@app.get("/api/health")
def health():
    return {"ok": True}


@app.get("/api/meta")
def meta():
    return dict(epa_cases=S.epa_cases_meta(), sigma=S.SIGMA, lab_dl_mgL=S.LAB_DL_MGL, field_dl_ugL=S.FIELD_DL_UGL,
                thresholds=dict(federal_mcl_ugL=S.MCL_FED_UGL, california_mcl_ugL=S.MCL_CA_UGL),
                field_geometry=S.FIELD_GEOMETRY, geometry_presets=S.GEOMETRY_PRESETS,
                field_default_observations=S.field_default_observations(),
                field_candidate_grid=dict(starts=list(S.FIELD_STARTS), taus=list(S.FIELD_TAUS)),
                field_qoi=dict(t_start=S.FIELD_QOI.t_start, tau=S.FIELD_QOI.tau),
                limitations=S.LIMITATIONS, references=S.REFERENCES,
                strategies=[dict(key=k, name=n, desc=d) for k, n, d in S.STRATEGIES])


@app.post("/api/epa/analyze")
def epa_analyze(req: EpaReq):
    return _guard(S.epa_analyze, req.sheet, req.observed_days, req.budget, reveal_target=req.reveal_target)


@app.get("/api/epa/benchmark")
def epa_benchmark(budget: int = 2):
    return _guard(S.epa_benchmark, budget)


@app.post("/api/epa/frames")
def epa_frames(req: EpaFramesReq):
    return _guard(S.epa_scenario_frames, req.sheet, req.D_cm2_s, req.K, req.C_exp, req.T_exp_days, req.upto_day)


@app.post("/api/field/analyze")
def field_analyze(req: FieldReq):
    obs = None if req.observations is None else [o.model_dump() for o in req.observations]
    return _guard(S.field_analyze, obs, req.budget, req.objective, req.threshold, req.geometry)


@app.post("/api/field/reveal")
def field_reveal(req: RevealReq):
    return _guard(S.field_reveal, req.t_start, req.tau, [o.model_dump() for o in req.observations], req.geometry)


@app.post("/api/field/frames")
def field_frames(req: FieldFramesReq):
    return _guard(S.field_scenario_frames, req.D_cm2_s, req.K, req.C_exp, req.T_exp_days, req.tests, req.geometry)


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


@app.get("/")
def index():
    return FileResponse(WEB / "index.html")


@app.get("/app")
def app_page():
    return FileResponse(WEB / "app.html")


app.mount("/", StaticFiles(directory=WEB), name="web")
