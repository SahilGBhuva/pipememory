"""Calibrate the model-mismatch threshold against clean simulated data.

This script reproduces the numbers in reports/mismatch_flag.md. It simulates
clean data from the prior, computes the largest single-point miss used by the
mismatch check, and records its 99th and 99.9th percentiles. Run:

    .venv/bin/python scripts/mismatch_calibration.py
"""
from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import numpy as np

from src.inference.ensemble import Prior, build_ensemble, update
from src.validation import benchmark as bm
from mismatch_coverage import SEED, make_truth

N_CLEAN = 500
N_CASE = 100
THRESHOLD_99 = 2.558

def gen_obs(k, scenario):
    rng = np.random.default_rng([SEED, k, 0])
    prior = Prior()
    tr = make_truth(bm.draw_truth(rng, "in_prior", prior), scenario)
    cands = bm.candidate_tests(48.0)
    tests = [bm.INITIAL] + bm.baseline_uniform(cands, 5, bm.WINDOW[0], 48.0, past=[bm.INITIAL])
    chain = bm.truth_chain(tr, tests + bm.EVALS)
    nrng = np.random.default_rng([SEED, k, 99])
    obs = []
    for t in tests:
        y = chain[t] * math.exp(tr.sigma * nrng.standard_normal())
        obs.append((t, None if y < bm.DL else float(y), bm.DL))
    return tests, obs

def run_one(k, scenario, base):
    tests, obs = gen_obs(k, scenario)
    sched = list(tests) + list(bm.EVALS)
    from copy import copy
    ens = copy(base)
    ens.log_w = np.zeros_like(base.log_w)
    ens.observations = []
    d = update(ens, obs, bm.SIGMA)
    # Largest single-point miss for the best-fitting history.
    P = ens.predict(sched)
    sigma = bm.SIGMA
    nphys, nconc, nobs = P.shape
    chi = np.zeros((nphys, nconc))
    maxsq = np.zeros((nphys, nconc))
    for oi, (t, v, dl) in enumerate(obs):
        p = P[:, :, oi]
        lp = np.log(np.maximum(p, 1e-300))
        if v is not None:
            z = (math.log(v) - lp) / sigma
            chi = chi + z * z
            maxsq = np.maximum(maxsq, z * z)
        else:
            ldl = math.log(dl)
            z = (lp - ldl) / sigma
            sq = np.where(z > 0, z * z, 0.0)
            chi = chi + sq
            maxsq = np.maximum(maxsq, sq)
    best_idx = int(np.argmin(chi))
    max_point_miss = float(np.sqrt(maxsq.flat[best_idx]))
    return d.best_chi2, max_point_miss, d.mismatch

def main():
    prior = Prior()
    base = build_ensemble(bm.GEOM_ASSUMED, prior, n_phys=300, n_conc=90, seed=SEED)
    clean_best = []
    clean_maxz = []
    t0 = time.time()
    for k in range(N_CLEAN):
        b, mz, _ = run_one(k, "well_specified", base)
        clean_best.append(b)
        clean_maxz.append(mz)
    clean_best = np.array(clean_best)
    clean_maxz = np.array(clean_maxz)
    thr_best_99 = float(np.percentile(clean_best, 99))
    thr_best_999 = float(np.percentile(clean_best, 99.9))
    thr_maxz_99 = float(np.percentile(clean_maxz, 99))
    from scipy.stats import chi2 as real_chi2
    textbook_99 = float(real_chi2.ppf(0.99, 6))
    textbook_999 = float(real_chi2.ppf(0.999, 6))

    scenarios = ["well_specified", "flow_between", "noise_2x"]
    out = {}
    for s in scenarios:
        bests = []
        maxzs = []
        mis_now = []
        for k in range(N_CASE):
            b, mz, mm = run_one(k, s, base)
            bests.append(b)
            maxzs.append(mz)
            mis_now.append(mm)
        bests = np.array(bests)
        maxzs = np.array(maxzs)
        out[s] = {
            "n": N_CASE,
            "current_mismatch_rate": float(np.mean(mis_now)),
            "best_chi2_gt_cal99": float(np.mean(bests > thr_best_99)),
            "maxz_gt_cal99": float(np.mean(maxzs > thr_maxz_99)),
        }

    result = {
        "seed": SEED,
        "n_clean": N_CLEAN,
        "n_case": N_CASE,
        "clean_best_chi2_99": thr_best_99,
        "clean_best_chi2_999": thr_best_999,
        "clean_maxz_99": thr_maxz_99,
        "textbook_chi2_99": textbook_99,
        "textbook_chi2_999": textbook_999,
        "threshold_used": THRESHOLD_99,
        "scenarios": out,
        "runtime_s": time.time() - t0,
    }
    out_path = ROOT / "results" / "mismatch_calibration.json"
    out_path.write_text(json.dumps(result, indent=1))
    print(json.dumps(result, indent=1))

if __name__ == "__main__":
    main()