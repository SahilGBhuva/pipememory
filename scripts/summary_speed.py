"""Measure clean call time for the Custom investigation options used in results/summary.md.

Single process, same custom example rows for every option. Cold = cache cleared (includes ensemble
build); warm = median of 5 calls after one warm-up. Budget 0 = forecast only; budget 3 = forecast + plan.
No new setting; defaults are not changed. Results are timing only (no simulated coverage claims).
"""
from __future__ import annotations

import json
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from webapp import service as S  # noqa: E402

ROWS = [
    dict(t_start=0, tau=3, value=12.5, dl=0.5, sampled=True),
    dict(t_start=4, tau=1, value=6.0, dl=0.5, sampled=True),
    dict(t_start=6, tau=1, value=None, dl=0.5, sampled=False),
    dict(t_start=8, tau=3, value=9.0, dl=0.5, sampled=True),
]
KW = dict(inner_radius_cm=1.028, wall_cm=0.308, forecast_day=57, flush_log_confirmed=True)
CASES = (
    ("defaults", {}),
    ("wall_uncertain", dict(wall_uncertain=True)),
    ("adaptive_sigma", dict(adaptive_sigma=True)),
    ("large_ensemble", dict(large_ensemble=True)),
    ("flow_uncertain", dict(flow_uncertain=True)),
    ("flow_ramp", dict(flow_ramp=True)),
    ("flow_ramp_large", dict(flow_ramp=True, large_ensemble=True)),
    ("all_options", dict(wall_uncertain=True, adaptive_sigma=True, large_ensemble=True, flow_uncertain=True,
                         flow_ramp=True)),
)


def main():
    out = {}
    for name, flags in CASES:
        rec = {}
        for budget in (0, 3):
            S._custom_ensemble.cache_clear()
            t0 = time.perf_counter()
            S.custom_analyze(ROWS, budget=budget, **KW, **flags)
            cold = (time.perf_counter() - t0) * 1000.0
            S.custom_analyze(ROWS, budget=budget, **KW, **flags)
            warm = []
            for _ in range(5):
                t0 = time.perf_counter()
                S.custom_analyze(ROWS, budget=budget, **KW, **flags)
                warm.append((time.perf_counter() - t0) * 1000.0)
            rec[f"budget{budget}_cold_ms"] = round(cold, 1)
            rec[f"budget{budget}_warm_ms"] = round(float(statistics.median(warm)), 1)
        out[name] = rec
        print(name, rec, flush=True)
    (ROOT / "results" / "summary_speed.json").write_text(json.dumps(out, indent=1) + "\n")
    print("wrote results/summary_speed.json")


if __name__ == "__main__":
    main()
