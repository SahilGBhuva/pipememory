"""Does a continuous wall-thickness parameter fix the thin-wall under-coverage (limitation L17)?

Limitation L17 (results/structural_uncertainty.md): the structural mixture only has POINT wall thicknesses
(x0.6, x1.0, x1.6 of the measured wall). A pipe whose wall is thinner or thicker than any member is
under-covered: the test `test_structural_mixture_honest_for_thin_wall` measures coverage 0.77 at wall x0.5,
target 0.90, with only 11/30 truths flagged.

This script compares, on the same hidden truths and the same data:
  fixed_walls    : the 7 default structures (walls x0.6, x1.0, x1.6)
  continuous_wall: those 7 plus one member whose wall thickness is a log-uniform continuum, 0.4-2.0 x nominal

Truths are simulated by the benchmark's independent solver (`src/validation/benchmark.py`), with the wall
scaled to 0.35, 0.5 or 2.5 x nominal: all outside the fixed members. Data = the initial 72-h test plus five
evenly spaced 72-h tests over days 3-48. Target = a 72-h stagnation on day 57. **All truths SIMULATED.**
Reported: 90% coverage, interval width, any warning fired, and the posterior weight on the continuous member.
"""
from __future__ import annotations

import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.inference.ensemble import (CONTINUOUS_WALL_STRUCTURES, DEFAULT_STRUCTURES, Prior,  # noqa: E402
                                    build_structural_ensemble, structure_posterior, update)
from src.optimization.design import baseline_uniform  # noqa: E402
from src.physics.pipe_wall import PipeGeometry  # noqa: E402
from src.validation import benchmark as bm  # noqa: E402

SEED, N_TRUTHS = 20261214, 30
WALL_FACTORS = (0.35, 0.5, 2.5)  # relative to the measured wall; no fixed member is this thin or thick
# Optional span override: `python scripts/continuous_wall.py 0.25 3.0`
LO, HI = (float(sys.argv[1]), float(sys.argv[2])) if len(sys.argv) >= 3 else CONTINUOUS_WALL_STRUCTURES[-1]["wall_span"]
STRUCTS = CONTINUOUS_WALL_STRUCTURES[:-1] + [dict(CONTINUOUS_WALL_STRUCTURES[-1],
                                                  name=f"held exposure, outer sink, continuous wall thickness ({LO:g}-{HI:g} x nominal)",
                                                  wall_span=(LO, HI))]
TAG = f"{LO:.2f}-{HI:.2f}"


def run(args):
    wall, k = args
    rng = np.random.default_rng([SEED, k, int(round(wall * 100))])
    prior = Prior()
    tr = bm.draw_truth(rng, "in_prior", prior)
    tr = replace(tr, geometry=PipeGeometry(tr.geometry.inner_radius_cm,
                                           tr.geometry.wall_thickness_cm * wall))
    cands = bm.candidate_tests(48.0)
    tests = [bm.INITIAL] + baseline_uniform(cands, 5, bm.WINDOW[0], 48.0, past=[bm.INITIAL])
    chain = bm.truth_chain(tr, tests + bm.EVALS)
    nrng = np.random.default_rng([SEED, k, 99])
    obs = []
    for t in tests:
        y = chain[t] * np.exp(tr.sigma * nrng.standard_normal())
        obs.append((t, None if y < bm.DL else float(y), bm.DL))
    rows = []
    for name, structs in (("fixed_walls", DEFAULT_STRUCTURES), ("continuous_wall", STRUCTS)):
        ens = build_structural_ensemble(bm.GEOM_ASSUMED, prior, structures=structs, n_phys_per=60, n_conc=90,
                                        seed=SEED)
        d = update(ens, obs, bm.SIGMA)
        m = bm._posterior_metrics(ens, tests, chain)
        sp = structure_posterior(ens)
        rows.append(dict(truth=k, wall=wall, ensemble=name, regime="in_prior",
                         mismatch_flag=d.mismatch,
                         structure_flag=any(w.startswith("STRUCTURE") for w in d.warnings),
                         range_flag=any("edge of the" in w for w in d.warnings),
                         any_flag=bool(d.mismatch or any(w.startswith("STRUCTURE") for w in d.warnings)
                                       or any("edge of the" in w for w in d.warnings)),
                         p_continuous_member=sp.get(structs[-1]["name"]) if name == "continuous_wall" else np.nan,
                         **m))
    return rows


def main():
    t0 = time.time()
    jobs = [(w, k) for w in WALL_FACTORS for k in range(N_TRUTHS)]
    rows = []
    with ProcessPoolExecutor(max_workers=6) as ex:
        for r in ex.map(run, jobs, chunksize=2):
            rows.extend(r)
    df = pd.DataFrame(rows)
    out = ROOT / "results"
    df.to_csv(out / f"continuous_wall_{TAG}_rows.csv", index=False)
    agg = df.groupby(["wall", "ensemble"]).agg(
        n=("truth", "size"), coverage90=("covered90", "mean"), mean_width90_log=("width90_log", "mean"),
        mean_abs_err_log_qoi=("abs_err_log_qoi", "mean"), any_flag=("any_flag", "mean"),
        mismatch_flag=("mismatch_flag", "mean"), structure_flag=("structure_flag", "mean"),
        p_continuous_member=("p_continuous_member", "mean")).reset_index()
    rt = time.time() - t0
    (out / f"continuous_wall_{TAG}.json").write_text(json.dumps(
        dict(aggregate=agg.to_dict(orient="records"), runtime_s=rt, seed=SEED, n_truths=N_TRUTHS,
             wall_factors=list(WALL_FACTORS), wall_span=[LO, HI]), indent=1, default=float))
    base = agg[agg.ensemble == "fixed_walls"].set_index("wall")
    cont = agg[agg.ensemble == "continuous_wall"].set_index("wall")
    L = ["# Continuous wall thickness and the thin-wall under-coverage (L17)", "",
         f"Generated by `scripts/continuous_wall.py` (seed {SEED}, {N_TRUTHS} truths per wall thickness, runtime "
         f"{rt:.0f} s). **All truths simulated [SYN].** Truths are the benchmark's hidden histories with the pipe "
         "wall scaled to 0.35, 0.5 or 2.5 x the measured wall, all outside the fixed members (x0.6, x1.0, x1.6). "
         "Data: initial 72-h test plus five evenly spaced 72-h tests, days 3-48. Target: 72-h stagnation on day 57.",
         "",
         "| ensemble | walls modelled |",
         "|---|---|",
         "| `fixed_walls` | 7 structures; walls x0.6, x1.0, x1.6 (point values) |",
         f"| `continuous_wall` | those 7 plus one member with a log-uniform wall, {LO:g}-{HI:g} x nominal |",
         "", "## Aggregate", "", agg.round(3).to_markdown(index=False), "",
         "## Change from the fixed-wall mixture", "",
         pd.DataFrame({"coverage90_fixed": base.coverage90, "coverage90_continuous": cont.coverage90,
                       "delta_coverage": cont.coverage90 - base.coverage90,
                       "width_fixed": base.mean_width90_log, "width_continuous": cont.mean_width90_log,
                       "flag_fixed": base.any_flag, "flag_continuous": cont.any_flag}).round(3).to_markdown(), ""]
    (out / f"continuous_wall_{TAG}.md").write_text("\n".join(L) + "\n")
    print(agg.round(3).to_string())
    print(f"done in {rt:.0f} s")


if __name__ == "__main__":
    main()
