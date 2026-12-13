"""SIMULATED benzene leaving the wall and returning to standing water, for the opening animation.

Run:  .venv/bin/python video/data/release.py   ->  video/data/release.json
Same pipe, D, K and 60-day history as twins.py. Day 0 is the first flush; flushes on days 0, 3 and 10.
"""
import json
from pathlib import Path

import numpy as np

from twins import CADENCE, D, FIRST_UGL, GEOM, K, T_LONG
from src.physics.pipe_wall import PipeGeometry, PipeState, WallModel, cm2s_to_cm2day

HERE = Path(__file__).parent
END = 17.0
FLUSHES = [0.0, 3.0, 3.0 + CADENCE]

twins = json.loads((HERE / "twins.json").read_text())
model = WallModel(PipeGeometry(*GEOM), cm2s_to_cm2day(D), K, n_cells=60, grid_stretch=1.5, outer_bc="sink")
state = PipeState(model)
state.expose(twins["long"]["C_ugL"], T_LONG)
state.flush()

days = sorted({*np.linspace(0, END, 409).round(5).tolist(), *FLUSHES, *(f - 1e-4 for f in FLUSHES[1:])})
now, frames = 0.0, []
for day in days:
    if day > now:
        state.stagnate(day - now)
        now = day
    if day in FLUSHES[1:]:
        state.flush()
    frames.append({"day": round(day, 5), "cw": round(float(state.Cw), 3), "cp": [round(float(v), 1) for v in state.Cp]})

first = [f for f in frames if f["day"] < 3.0][-1]
assert abs(first["cw"] - FIRST_UGL) < 0.5, first["cw"]
(HERE / "release.json").write_text(json.dumps({"label": "SIMULATED", "flushes": FLUSHES, "centres_cm": twins["centres_cm"], "frames": frames}))
print("frames", len(frames), "| water before the day-3 flush", first["cw"], "ug/L | peak wall day 0", max(frames[0]["cp"]))
