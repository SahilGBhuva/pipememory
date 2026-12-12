"""Choreography of the twin-pipe sequence: seconds -> simulated day, camera, flush.

Shared by the Blender plates and exported to the compositor (python timeline.py -> ../build/timeline.json),
so overlays and 3D can never disagree about what day it is.
"""
import json
import math
from pathlib import Path

FPS = 24
PLATE_END = 16.0   # last second rendered in 3D
DURATION = 21.0    # proof length: 3D, match cut, live application
# Wall colour scale, shared with the on-screen legend (sRGB).
COLORMAP = [(0.0, "1a1d27"), (0.18, "34206b"), (0.38, "85207a"), (0.58, "d63d63"), (0.78, "ff7a3c"), (1.0, "ffd277")]


def wall_value(cp, cp_max):
    return (max(cp, 0.0) / cp_max) ** 0.42


def ease(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * x * (x * (x * 6 - 15) + 10)


def lerp(a, b, f):
    return a + (b - a) * f


def keys(t, pts):
    """Piecewise ease between (time, value) keys; value may be a tuple."""
    if t <= pts[0][0]:
        return pts[0][1]
    for (t0, a), (t1, b) in zip(pts, pts[1:]):
        if t <= t1:
            f = ease((t - t0) / (t1 - t0))
            if isinstance(a, tuple):
                return tuple(lerp(x, y, f) for x, y in zip(a, b))
            return lerp(a, b, f)
    return pts[-1][1]


# (seconds, simulated day); linear between keys so the clock reads honestly
CLOCK = [(0.0, -60.0), (2.6, -60.0), (5.4, -1.0), (6.8, 0.0), (7.5, 0.0), (8.5, 3.0), (10.4, 3.0),
         (13.4, 57.0), (14.0, 60.0), (16.0, 60.0)]


def sim_day(t):
    if t <= CLOCK[0][0]:
        return CLOCK[0][1]
    for (t0, a), (t1, b) in zip(CLOCK, CLOCK[1:]):
        if t <= t1:
            return lerp(a, b, (t - t0) / (t1 - t0))
    return CLOCK[-1][1]


def flush_sweep(t):
    """0..1 while the first flush washes the water (and its molecules) out."""
    if t < 6.8 or t >= 7.6:
        return 0.0
    return ease((t - 6.8) / 0.55)


def water_level(h, day, times):
    """Simulated water concentration (ug/L) at `day` for the history dict from twins.json."""
    cw = h["cw"]
    if day < -h["T_days"]:
        return 0.0
    if day < 0:
        return h["C_ugL"] * ease((day + h["T_days"]) / (0.12 * h["T_days"]))
    if day == 0:
        return 0.0
    for i in range(1, len(times)):
        if times[i] >= day:
            f = (day - times[i - 1]) / (times[i] - times[i - 1])
            return max(lerp(cw[i - 1], cw[i], f) if times[i - 1] > 0 else cw[i] * f, 0.0)
    return cw[-1]


def camera(t, s):
    """pos / target / focus / lens / fstop. Pipes sit at x=-s and x=+s, cut faces at y=0."""
    pos = keys(t, [(0.0, (-7.8, -7.0, 2.3)), (3.0, (-0.9, -15.6, 4.3)), (6.8, (-0.3, -15.9, 4.2)),
                   (10.4, (0.2, -15.4, 4.0)), (14.3, (0.6, -14.9, 3.8)), (16.0, (s, -12.8, 0.0))])
    tgt = keys(t, [(0.0, (-s - 0.35, 1.5, -0.1)), (3.0, (0.0, 1.2, -0.15)), (14.3, (0.05, 1.15, -0.12)),
                   (16.0, (s, 0.0, 0.0))])
    foc = keys(t, [(0.0, (-s - 1.2, 0.3, 0.4)), (3.0, (0.0, 0.2, 0.3)), (14.3, (0.2, 0.2, 0.3)),
                   (16.0, (s, 0.0, 1.0))])
    lens = keys(t, [(0.0, 68.0), (3.0, 72.0), (14.3, 73.0), (16.0, 70.0)])
    fstop = keys(t, [(0.0, 0.16), (3.0, 0.26), (14.3, 0.26), (16.0, 0.8)])
    return {"pos": pos, "target": tgt, "focus": foc, "lens": lens, "fstop": fstop}


def project(t, s, p):
    """World point -> (x, y) pixel in the 1920x1080 frame, for overlays that track the 3D."""
    c = camera(t, s)
    sub = lambda a, b: [x - y for x, y in zip(a, b)]
    dot = lambda a, b: sum(x * y for x, y in zip(a, b))
    norm = lambda a: [x / math.sqrt(dot(a, a)) for x in a]
    cross = lambda a, b: [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]
    fwd = norm(sub(c["target"], c["pos"]))
    right = norm(cross(fwd, [0, 0, 1]))
    up = cross(right, fwd)
    d = sub(p, c["pos"])
    f = c["lens"] / 36 * 1920
    z = dot(d, fwd)
    return (960 + f * dot(d, right) / z, 540 - f * dot(d, up) / z)


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    geo = json.loads((root / "data/twins.json").read_text())["geometry_cm"]
    ro, s = sum(geo), 1.72
    out = root / "build"
    out.mkdir(exist_ok=True)
    frames = []
    for i in range(int(round(PLATE_END * FPS))):
        t = i / FPS
        row = {"day": sim_day(t), "sweep": flush_sweep(t)}
        for name, x in (("short", -s), ("long", s)):
            row[name] = {"c": project(t, s, (x, 0, 0)), "top": project(t, s, (x, 0, ro)),
                         "bottom": project(t, s, (x, 0, -ro))}
        frames.append(row)
    (out / "timeline.json").write_text(json.dumps({"fps": FPS, "duration": DURATION, "plate_end": PLATE_END,
                                                   "colormap": COLORMAP, "frames": frames}))
    f = frames[int(9.5 * FPS)]
    print(len(frames), "plate frames; rings at t=9.5:", {k: [round(v) for v in f[k]["top"] + f[k]["bottom"]] for k in ("short", "long")})
