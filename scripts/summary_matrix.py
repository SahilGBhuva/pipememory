"""One-table summary matrix for the seven L19 cases across six app settings.

No new model or experiment: this runs the existing options on the same 7 L19 cases, 100 in-prior
truths (seed 20261212), tests, observations, noise stream and day-57 72-h target as
`scripts/mismatch_coverage.py` and `scripts/flow_ramp_study.py`.

Settings (all opt-in app checkboxes; defaults stay off):
  defaults            single stagnant structure, 300x90, fixed sigma 0.15
  adaptive_sigma      defaults + leave-one-out adaptive sigma
  large_ensemble      single stagnant structure, 900x270, fixed sigma 0.15
  flow_ramp           four-structure ramp mixture, 300x90, fixed sigma 0.15
  flow_ramp+large     four-structure ramp mixture, 900x270, fixed sigma 0.15
  all_options         all checkboxes on: wall_uncertain + adaptive_sigma + large_ensemble +
                      flow_uncertain + flow_ramp (flow_ramp takes precedence over flow_uncertain),
                      so four-structure ramp with wall span 0.8-1.25x inside every structure,
                      900x270, leave-one-out adaptive sigma

**All truths, observations and results are simulated [SYN].**
Run:
    .venv/bin/python scripts/summary_matrix.py
    .venv/bin/python scripts/summary_matrix.py --reuse   # rebuild the json/csv summary from saved rows
"""
from __future__ import annotations

import json
import math
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from copy import copy
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from mismatch_coverage import N_TRUTHS, SCENARIOS, SEED, make_truth  # noqa: E402
from src.inference.ensemble import (Prior, WALL_UNCERTAINTY_SPAN, build_ensemble,  # noqa: E402
                                    build_structural_ensemble, update, weighted_quantiles)
from src.optimization.design import baseline_uniform  # noqa: E402
from src.validation import benchmark as bm  # noqa: E402

OUT = ROOT / "results"
STEM = "summary_matrix"
SCENARIO_ORDER = tuple(SCENARIOS)  # well_specified, wall_thicker, sealed_outer, batch_exposure, flow_between, noise_2x, mismatch_all

BASE = dict(mode="held", outer_bc="sink", wall_factor=1.0)
RAMP_STRUCTURES = (
    dict(name="stagnant gaps (default)", **BASE),
    dict(name="full-gap flowing use", between="flow", **BASE),
    dict(name="partial flowing use (fraction of each gap)", flow_fraction_range=(0.0, 1.0), flow_order="last",
         **BASE),
    dict(name="steady rising flow ramp (start fraction and slope per gap)", flow_fraction_range=(0.0, 0.30),
         flow_slope_range=(0.05, 0.28), flow_order="first", **BASE),
)
RAMP_WEIGHTS = (1.0 / 6.0, 1.0 / 6.0, 1.0 / 6.0, 0.5)

SETTINGS = (
    ("defaults", "Defaults (all off)", "default", False),
    ("adaptive_sigma", "adaptive_sigma", "default", True),
    ("large_ensemble", "large_ensemble", "large", False),
    ("flow_ramp", "flow_ramp", "ramp", False),
    ("flow_ramp_large", "flow_ramp + large_ensemble", "ramp_large", False),
    ("all_options", "All options on", "all_wall_ramp_large", True),
)
SETTING_LABEL = {s: lab for s, lab, _, _ in SETTINGS}

_ENS: dict = {}


def _fresh(base):
    e = copy(base)
    e.log_w = np.zeros_like(base.log_w)
    e.observations = []
    return e


def ensembles() -> dict:
    """Build each prior ensemble once per worker process (same geometry, prior and seed as L19)."""
    if not _ENS:
        g, pr = bm.GEOM_ASSUMED, Prior()
        _ENS["default"] = build_ensemble(g, pr, n_phys=300, n_conc=90, seed=SEED)
        _ENS["large"] = build_ensemble(g, pr, n_phys=900, n_conc=270, seed=SEED)
        _ENS["ramp"] = build_structural_ensemble(
            g, pr, structures=list(RAMP_STRUCTURES), n_phys_per=75, n_conc=90, seed=SEED,
            structure_weights=RAMP_WEIGHTS)
        _ENS["ramp_large"] = build_structural_ensemble(
            g, pr, structures=list(RAMP_STRUCTURES), n_phys_per=225, n_conc=270, seed=SEED,
            structure_weights=RAMP_WEIGHTS)
        _ENS["all_wall_ramp_large"] = build_structural_ensemble(
            g, pr, structures=[dict(s, wall_span=WALL_UNCERTAINTY_SPAN) for s in RAMP_STRUCTURES],
            n_phys_per=225, n_conc=270, seed=SEED, structure_weights=RAMP_WEIGHTS)
    return _ENS


def truth_for(k: int, scenario: str):
    """Same truth k, tests, noise stream and day-57 target as the L19 mismatch study."""
    prior = Prior()
    rng = np.random.default_rng([SEED, k, 0])
    tr = make_truth(bm.draw_truth(rng, "in_prior", prior), scenario)
    tests = [bm.INITIAL] + baseline_uniform(bm.candidate_tests(48.0), 5, bm.WINDOW[0], 48.0, past=[bm.INITIAL])
    chain = bm.truth_chain(tr, tests + bm.EVALS)
    nrng = np.random.default_rng([SEED, k, 99])
    obs = []
    for t in tests:
        y = chain[t] * math.exp(tr.sigma * nrng.standard_normal())
        obs.append((t, None if y < bm.DL else float(y), bm.DL))
    return tests, obs, float(chain[bm.QOI])


def _lg(x: float) -> float:
    return math.log(max(float(x), bm.QOI_FLOOR))


def run_truth(args):
    k, scenario = args
    tests, obs, tq = truth_for(k, scenario)
    sched = list(tests) + list(bm.EVALS)
    rows = []
    for setting, _label, ens_key, adaptive in SETTINGS:
        base = ensembles()[ens_key]
        e = _fresh(base)
        d = update(e, obs, bm.SIGMA, adaptive_sigma=adaptive)
        w = e.weights()
        p = e.predict(sched)[:, :, -1]
        q05, q50, q95 = [float(v) for v in weighted_quantiles(p, w, (0.05, 0.5, 0.95))]
        rows.append(dict(
            truth=k, scenario=scenario, setting=setting,
            covered90=bool(q05 <= tq <= q95),
            width90_log=float(_lg(q95) - _lg(q05)),
            abs_err_log=float(abs(_lg(q50) - _lg(tq))),
            signed_err_log=float(_lg(q50) - _lg(tq)),
            sigma_used=float(d.sigma_used), mismatch=bool(d.mismatch), ess=float(d.ess),
        ))
    return rows


def _aggregate(df: pd.DataFrame) -> pd.DataFrame:
    agg = df.groupby(["scenario", "setting"], sort=False).agg(
        n=("truth", "size"),
        cov90=("covered90", "mean"),
        width90=("width90_log", "mean"),
        abs_err=("abs_err_log", "mean"),
        bias=("signed_err_log", "mean"),
        sigma_used=("sigma_used", "mean"),
        mismatch=("mismatch", "mean"),
        ess=("ess", "mean"),
    ).reset_index()
    agg["_s"] = agg["scenario"].map({s: i for i, s in enumerate(SCENARIO_ORDER)})
    agg["_t"] = agg["setting"].map({s: i for i, (s, _, _, _) in enumerate(SETTINGS)})
    return agg.sort_values(["_t", "_s"]).drop(columns=["_s", "_t"]).reset_index(drop=True)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    rows_path = OUT / f"{STEM}_rows.csv"
    t0 = time.time()
    if "--reuse" in argv and rows_path.exists():
        df = pd.read_csv(rows_path)
        prev = json.loads((OUT / f"{STEM}.json").read_text()) if (OUT / f"{STEM}.json").exists() else {}
        rt = float(prev.get("runtime_s", 0.0))
        print(f"reused {len(df)} rows from {rows_path}", flush=True)
    else:
        jobs = [(k, sc) for sc in SCENARIO_ORDER for k in range(N_TRUTHS)]
        rows = []
        with ProcessPoolExecutor(max_workers=4) as ex:
            for done, rr in enumerate(ex.map(run_truth, jobs, chunksize=2), 1):
                rows.extend(rr)
                if done % 25 == 0 or done == len(jobs):
                    print(f"progress {done}/{len(jobs)} ({time.time() - t0:.0f} s)", flush=True)
        df = pd.DataFrame(rows)
        rt = time.time() - t0
        OUT.mkdir(exist_ok=True)
        df.to_csv(rows_path, index=False)
    agg = _aggregate(df)
    payload = dict(
        seed=SEED, n_truths=N_TRUTHS, scenarios={k: SCENARIOS[k] for k in SCENARIO_ORDER},
        settings=[dict(key=s, label=lab, ensemble=ens, adaptive_sigma=ad) for s, lab, ens, ad in SETTINGS],
        note="All truths and observations are simulated [SYN]. Same data, noise stream and target as L19. "
             "all_options = wall_uncertain + adaptive_sigma + large_ensemble + flow_uncertain + flow_ramp "
             "(flow_ramp takes precedence over flow_uncertain; wall span 0.8-1.25x inside all four structures).",
        runtime_s=rt, aggregate=agg.to_dict(orient="records"),
    )
    (OUT / f"{STEM}.json").write_text(json.dumps(payload, indent=1, default=float))
    print(agg.round(3).to_string(index=False))
    print(f"rows={len(df)} runtime_s={rt:.1f} wrote {OUT / f'{STEM}.json'}")
    return df, agg


if __name__ == "__main__":
    main()
