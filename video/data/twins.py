"""The centrepiece: two physically identical pipes, one identical first lab result, different futures.

Run:  .venv/bin/python video/data/twins.py   ->  video/data/twins.json   (all SIMULATED)

Choices, each taken from something that already existed in the repo (not tuned to a ratio):
  pipe      3/4" HDPE A, measured geometry (SI Table S1)
  D, K      Haupert et al. (2023) pooled mean D = 2.31e-9 cm^2/s, K = 24
  histories exposure of 1 day or 60 days: the two ends of the inference prior's duration range
  sample 1  first draw after a 72-h stagnation following the first flush (the field protocol)
  later     a 72-h stagnation starting on day 57 (the benchmark's existing target), weekly flushing between
Only the exposure concentration of each pipe is solved for, so that sample 1 is identical
(exact, because the model is linear in concentration).
The ratio depends on D and on the flushing cadence, so the whole sensitivity grid is exported too.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from src.physics.pipe_wall import PipeGeometry, PipeState, WallModel, cm2s_to_cm2day  # noqa: E402

GEOM = (1.028, 0.308)
D, K, T_SHORT, T_LONG = 2.31e-9, 24.0, 1.0, 60.0
FIRST_UGL, LATE_DAY, CADENCE = 50.0, 57.0, 7.0
MCL = 5.0


def run(C, T, D=D, K=K, cadence=CADENCE, late=LATE_DAY, n_cells=60, record=None, outer_bc="sink"):
    """Investigation clock: day 0 = first flush. Returns (sample1, late sample, frames)."""
    m = WallModel(PipeGeometry(*GEOM), cm2s_to_cm2day(D), K, n_cells=n_cells, grid_stretch=1.5, outer_bc=outer_bc)
    s = PipeState(m)
    frames, record = [], record or []
    # exposure: contaminated water held at C (negative investigation time)
    t = -T
    for tr in [x for x in record if x <= 0]:
        if tr <= -T:
            frames.append((tr, 0.0, np.zeros(n_cells)))
            continue
        s.expose(C, tr - t)
        t = tr
        frames.append((tr, C, s.Cp.copy()))
    if t < 0:
        s.expose(C, -t)
    s.flush()
    flushes = [0.0, 3.0]
    if cadence:
        x = 3.0 + cadence
        while x < late:
            flushes.append(x)
            x += cadence
    flushes += [late, late + 3.0]
    pending = sorted(x for x in record if x > 0)
    now, first, value = 0.0, None, None
    for f in flushes:
        if f == 0.0:
            continue
        while pending and pending[0] < f:
            tr = pending.pop(0)
            s.stagnate(tr - now)
            now = tr
            frames.append((tr, s.Cw, s.Cp.copy()))
        s.stagnate(f - now)
        now = f
        if f == 3.0:
            first = s.Cw
        if f == late + 3.0:
            value = s.Cw
            while pending:  # frames at or after the late sample show the state at the sample
                frames.append((pending.pop(0), s.Cw, s.Cp.copy()))
            break
        s.flush()
    return first, value, frames


def pair(**kw):
    """Concentrations that make sample 1 identical, and the two later values."""
    out = {}
    for name, T in (("short", T_SHORT), ("long", T_LONG)):
        u1, u2, _ = run(1.0, T, **kw)
        C = FIRST_UGL / u1
        out[name] = {"T_days": T, "C_ugL": C, "first_ugL": C * u1, "late_ugL": C * u2}
    out["ratio"] = out["long"]["late_ugL"] / out["short"]["late_ugL"]
    return out


def main():
    base = pair()
    times = np.round(np.r_[np.linspace(-T_LONG, 0, 121), np.linspace(0.25, LATE_DAY + 3.0, 240)], 4)
    for name in ("short", "long"):
        h = base[name]
        first, late, frames = run(h["C_ugL"], h["T_days"], record=list(times))
        assert abs(first - FIRST_UGL) < 1e-6 and abs(late - h["late_ugL"]) < 1e-6
        h["cw"] = [round(float(f[1]), 3) for f in frames]
        h["cp"] = [[round(float(v), 1) for v in f[2]] for f in frames]
    grid = []
    for d in (1e-9, D, 4e-9):
        for cad in (1.0, CADENCE, None):
            grid.append({"D_cm2_s": d, "flush_every_days": cad, "ratio": pair(D=d, cadence=cad)["ratio"]})
    checks = {"finer_grid_ratio": pair(n_cells=120)["ratio"], "sealed_outer_wall_ratio": pair(outer_bc="noflux")["ratio"]}
    m = WallModel(PipeGeometry(*GEOM), cm2s_to_cm2day(D), K, n_cells=60, grid_stretch=1.5)
    out = {"label": "SIMULATED", "geometry_cm": GEOM, "D_cm2_s": D, "K": K, "first_ugL": FIRST_UGL,
           "late_day": LATE_DAY, "flush_every_days": CADENCE, "mcl_ugL": MCL, "times": times.tolist(),
           "centres_cm": [round(float(v), 4) for v in PipeState(m).d.centres], **base,
           "sensitivity": grid, "checks": checks}
    (ROOT / "video/data/twins.json").write_text(json.dumps(out, separators=(",", ":")))
    for name in ("short", "long"):
        h = base[name]
        print(f"{name:5s} T={h['T_days']:>4}d  C={h['C_ugL']:8.1f} ug/L  first={h['first_ugL']:.3f}  late={h['late_ugL']:.3f}")
    print("ratio", base["ratio"], "checks", checks)
    print("sensitivity", min(g["ratio"] for g in grid), max(g["ratio"] for g in grid))


if __name__ == "__main__":
    main()
