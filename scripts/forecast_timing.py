"""Measure forecast speed before/after the fast path, profile stages, and check answers.

Run from the repository root:
    .venv/bin/python scripts/forecast_timing.py

Writes results/forecast_timing.json, results/forecast_timing.md and results/forecast_timing.csv.
Browser times come from results/browser_timing_slow.json and results/browser_timing_fast.json
(Playwright headless Chromium against a fresh local server; time from action to answer on screen).
"""
from __future__ import annotations

import csv
import functools
import json
import os
import platform
import statistics
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from src.inference.ensemble import Ensemble  # noqa: E402
from src.optimization.design import Designer  # noqa: E402
from webapp import service as S  # noqa: E402
import src.physics.pipe_wall as PW  # noqa: E402

RESULTS = REPO / "results"
ROWS = [
    dict(t_start=0, tau=3, value=12.5, dl=0.5, sampled=True),
    dict(t_start=4, tau=1, value=6.0, dl=0.5, sampled=True),
    dict(t_start=6, tau=1, value=None, dl=None, sampled=False),
    dict(t_start=8, tau=3, value=9.0, dl=0.5, sampled=True),
]
CUSTOM_BASE = dict(units="ug/L", material="HDPE", inner_radius_cm=1.028, wall_cm=0.308,
                   forecast_day=57.0, flush_log_confirmed=True, defer_wall_check=True, defer_sensitivity=True)
WAITS = [24, 72, 168, 336, 720, 2000]
SEEDS = [0, 1]
SCENARIOS = ["EPA", "Custom", "Field"]

CACHE_NAMES = [
    "_epa_analyze_cached", "_epa_ensemble", "_custom_ensemble", "_field_ensemble",
    "_option_sensitivity_cached", "_wall_sensitivity_medians_cached", "epa_benchmark",
]


def clear_caches() -> None:
    for name in CACHE_NAMES:
        fn = getattr(S, name, None)
        if fn is not None and hasattr(fn, "cache_clear"):
            fn.cache_clear()
    for name in dir(PW):
        fn = getattr(PW, name)
        if hasattr(fn, "cache_clear"):
            fn.cache_clear()


def run_scenario(name: str, slow: bool, seed: int = 0, wait_hours: int = 72) -> dict:
    if name == "EPA":
        return S.epa_analyze("Fig2a", [0, 1, 2, 3], budget=3, seed=seed, reveal_target=False, slow_path=slow)
    if name == "Custom":
        kw = dict(CUSTOM_BASE)
        kw["forecast_stagnation_hours"] = wait_hours
        return S.custom_analyze(ROWS, budget=3, seed=seed, large_ensemble=False, slow_path=slow, **kw)
    return S.field_analyze(budget=3, seed=seed, forecast_stagnation_hours=wait_hours, slow_path=slow)


def measure_times(repeats: int = 3) -> dict:
    out = {}
    for name in SCENARIOS:
        out[name] = {}
        for label, slow in (("before", True), ("after", False)):
            colds, warms = [], []
            for _ in range(repeats):
                clear_caches()
                t0 = time.perf_counter()
                run_scenario(name, slow)
                colds.append(time.perf_counter() - t0)
                t0 = time.perf_counter()
                run_scenario(name, slow)
                warms.append(time.perf_counter() - t0)
            out[name][label] = {
                "cold_s": round(statistics.median(colds), 4),
                "warm_s": round(statistics.median(warms), 4),
                "cold_runs_s": [round(x, 4) for x in colds],
                "warm_runs_s": [round(x, 4) for x in warms],
            }
    return out


class StageTimer:
    def __init__(self) -> None:
        self.times: dict[str, float] = {}
        self.depth: dict[str, int] = {}

    def patch(self, obj, attr: str, label: str, outer: tuple[str, ...] = ()) -> list[tuple[object, str, object]]:
        if not hasattr(obj, attr):
            return []
        orig = getattr(obj, attr)
        timer = self

        @functools.wraps(orig)
        def wrapped(*args, **kwargs):
            if outer and any(timer.depth.get(key, 0) > 0 for key in outer):
                return orig(*args, **kwargs)
            t0 = time.perf_counter()
            timer.depth[label] = timer.depth.get(label, 0) + 1
            try:
                return orig(*args, **kwargs)
            finally:
                timer.depth[label] -= 1
                timer.times[label] = timer.times.get(label, 0.0) + (time.perf_counter() - t0)

        setattr(obj, attr, wrapped)
        return [(obj, attr, orig)]

    def run(self, fn) -> tuple[dict, float]:
        self.times, self.depth = {}, {}
        saved: list[tuple[object, str, object]] = []
        try:
            saved += self.patch(Designer, "greedy", "Greedy plan search")
            saved += self.patch(Designer, "expected_objective", "Strategy and expected scores", ("Greedy plan search",))
            saved += self.patch(Designer, "_forward", "Other Designer calls",
                                ("Greedy plan search", "Strategy and expected scores"))
            saved += self.patch(S, "build_ensemble", "Prior ensemble build")
            saved += self.patch(S, "build_structural_ensemble", "Prior ensemble build")
            saved += self.patch(S, "update", "Data fit update")
            saved += self.patch(S, "_bands_from", "Forecast bands and quantiles")
            saved += self.patch(S, "_histories", "Histories and marginal summaries")
            saved += self.patch(S, "_marginal_hists", "Histories and marginal summaries")
            saved += self.patch(S, "parameter_marginals", "Histories and marginal summaries")
            saved += self.patch(S, "_option_sensitivity_payload", "Option sensitivity (deferred)")
            saved += self.patch(S, "_wall_check", "Wall check")
            saved += self.patch(Ensemble, "unit_predict", "Forecast propagation (display)",
                                ("Data fit update", "Greedy plan search", "Strategy and expected scores",
                                 "Other Designer calls", "Prior ensemble build", "Forecast bands and quantiles"))
            t0 = time.perf_counter()
            fn()
            total = time.perf_counter() - t0
        finally:
            for obj, attr, orig in saved:
                setattr(obj, attr, orig)
        return dict(self.times), total


def profile_stages(runs: int = 3) -> dict:
    out = {}
    for name in SCENARIOS:
        out[name] = {}
        for label, slow in (("before", True), ("after", False)):
            trials = []
            for _ in range(runs):
                clear_caches()
                timer = StageTimer()
                times, total = timer.run(lambda: run_scenario(name, slow))
                trials.append((total, times))
            # Keep the run with the median total so shares and total stay one coherent run.
            trials.sort(key=lambda item: item[0])
            total, times = trials[len(trials) // 2]
            measured = sum(times.values())
            other = max(0.0, total - measured)
            parts = [{"name": k, "seconds": round(v, 4), "share_pct": round(100.0 * v / total, 1)}
                     for k, v in sorted(times.items(), key=lambda kv: -kv[1]) if v > 0.0005]
            if other > 0.0005:
                parts.append({"name": "Other and wrapper overhead", "seconds": round(other, 4),
                              "share_pct": round(100.0 * other / total, 1)})
            out[name][label] = {
                "total_s": round(total, 4),
                "parts": parts,
                "top3": parts[:3],
            }
    return out


def max_relative_change(a, b, path: str = "") -> tuple[float, list[str]]:
    """Largest relative numeric change between two result objects, ignoring runtime_s."""
    worst = 0.0
    mismatches: list[str] = []
    if isinstance(a, dict) and isinstance(b, dict):
        ka, kb = set(a) - {"runtime_s"}, set(b) - {"runtime_s"}
        if ka != kb:
            mismatches.append(f"{path}: keys differ")
        for key in sorted(ka & kb):
            rel, bad = max_relative_change(a[key], b[key], f"{path}.{key}" if path else key)
            worst = max(worst, rel)
            mismatches.extend(bad)
    elif isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            mismatches.append(f"{path}: lengths differ")
        for i, (x, y) in enumerate(zip(a, b)):
            rel, bad = max_relative_change(x, y, f"{path}[{i}]")
            worst = max(worst, rel)
            mismatches.extend(bad)
    elif isinstance(a, bool) or isinstance(b, bool):
        if a != b:
            mismatches.append(f"{path}: {a!r} != {b!r}")
    elif isinstance(a, (int, float)) and isinstance(b, (int, float)):
        if a != b:
            rel = abs(a - b) / max(abs(a), abs(b), 1e-12)
            worst = max(worst, rel)
    elif a != b:
        mismatches.append(f"{path}: {a!r} != {b!r}")
    return worst, mismatches


def equivalence() -> dict:
    cases = []
    overall = 0.0
    all_mismatches: list[str] = []
    for name in SCENARIOS:
        for seed in SEEDS:
            a = run_scenario(name, True, seed=seed)
            b = run_scenario(name, False, seed=seed)
            rel, bad = max_relative_change(a, b)
            cases.append({"case": f"{name} default", "seed": seed, "wait_hours": 72,
                          "max_relative_change": rel, "mismatches": len(bad)})
            overall = max(overall, rel)
            all_mismatches.extend(f"{name} seed {seed}: {m}" for m in bad[:5])
    for wait in WAITS:
        for seed in SEEDS:
            a = run_scenario("Custom", True, seed=seed, wait_hours=wait)
            b = run_scenario("Custom", False, seed=seed, wait_hours=wait)
            rel, bad = max_relative_change(a, b)
            cases.append({"case": "Custom wait sweep", "seed": seed, "wait_hours": wait,
                          "max_relative_change": rel, "mismatches": len(bad)})
            overall = max(overall, rel)
            all_mismatches.extend(f"Custom wait {wait} seed {seed}: {m}" for m in bad[:5])
    return {
        "waits_hours": WAITS,
        "seeds": SEEDS,
        "cases_checked": len(cases),
        "max_relative_change": overall,
        "largest_answer_change_pct": round(100.0 * overall, 4),
        "all_bit_identical": overall == 0.0 and not all_mismatches,
        "mismatches": all_mismatches[:20],
        "cases": cases,
    }


def load_browser_timings() -> dict:
    slow_path = RESULTS / "browser_timing_slow.json"
    fast_path = RESULTS / "browser_timing_fast.json"
    if not (slow_path.exists() and fast_path.exists()):
        return {}
    before = json.loads(slow_path.read_text())
    after = json.loads(fast_path.read_text())
    out = {"method": "Playwright headless Chromium, local server, fresh server per path; "
                      "cold = first forecast on a fresh server, warm = median of 3 repeats; "
                      "time from action to answer visible in the page (EPA cold from API request start); "
                      "continuous 3D draw calls disabled during timing to remove software-GL noise.",
           "raw": {"before": "results/browser_timing_slow.json", "after": "results/browser_timing_fast.json"},
           "scenarios": {}}
    for name, key in (("EPA", "epa"), ("Custom", "custom"), ("Field", "field")):
        e0, e1 = before[key], after[key]
        cold0 = e0.get("cold_from_api_start_ms", e0.get("cold_ms"))
        cold1 = e1.get("cold_from_api_start_ms", e1.get("cold_ms"))
        warm0 = statistics.median(e0["warm_ms"])
        warm1 = statistics.median(e1["warm_ms"])
        rec = {
            "before": {"cold_ms": round(cold0, 1), "warm_ms": round(warm0, 1),
                       "cold_nav_ms": round(e0.get("cold_nav_ms", cold0), 1),
                       "cold_api_ms": round(e0.get("cold_api_ms", 0), 1), "warm_runs_ms": e0["warm_ms"]},
            "after": {"cold_ms": round(cold1, 1), "warm_ms": round(warm1, 1),
                      "cold_nav_ms": round(e1.get("cold_nav_ms", cold1), 1),
                      "cold_api_ms": round(e1.get("cold_api_ms", 0), 1), "warm_runs_ms": e1["warm_ms"]},
        }
        rec["speedup_cold"] = round(cold0 / cold1, 2) if cold1 else None
        rec["speedup_warm"] = round(warm0 / warm1, 2) if warm1 else None
        rec["reduction_cold_pct"] = round(100.0 * (cold0 - cold1) / cold0, 1) if cold0 else None
        rec["reduction_warm_pct"] = round(100.0 * (warm0 - warm1) / warm0, 1) if warm0 else None
        out["scenarios"][name] = rec
    out["answer_snapshot"] = {"before": before.get("snapshot"), "after": after.get("snapshot")}
    return out


def write_markdown(payload: dict) -> None:
    lines = [
        "# Forecast timing study",
        "",
        "All forecast numbers are **simulated model runs [SYN]**, not lab or field evidence.",
        "Before = old slow path (`slow_path=True`, the 3D optimisation and scoring code).",
        "After = default fast path (`slow_path=False`).",
        "",
        "## Time to first answer on screen (browser)",
        "",
        "Measured in headless Chromium against a fresh local server. Cold = first forecast on a fresh server.",
        "Warm = repeated forecast on the same server, median of 3 runs. EPA warm is memoised (same inputs).",
        "3D pipe draw calls were disabled during timing to remove software-GL noise; answer rendering was live.",
        "",
        "| Scenario | Cold before (ms) | Cold after (ms) | Cold change | Warm before (ms) | Warm after (ms) | Warm change |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    b = payload.get("browser", {}).get("scenarios", {})
    def change(pct: float, speedup: float) -> str:
        return f"{pct:.0f}% faster ({speedup:.2f}x)" if pct >= 3 else f"same ({speedup:.2f}x)"

    for name in SCENARIOS:
        if name not in b:
            continue
        r = b[name]
        lines.append(
            f"| {name} | {r['before']['cold_ms']:.0f} | {r['after']['cold_ms']:.0f} | "
            f"{change(r['reduction_cold_pct'], r['speedup_cold'])} | "
            f"{r['before']['warm_ms']:.0f} | {r['after']['warm_ms']:.0f} | "
            f"{change(r['reduction_warm_pct'], r['speedup_warm'])} |"
        )
    lines += [
        "",
        "## Server-side timing (no browser rendering)",
        "",
        "Cold clears all cached ensembles and solvers. Warm repeats the same request. Median of 3 runs.",
        "",
        "| Scenario | Cold before (s) | Cold after (s) | Warm before (s) | Warm after (s) |",
        "|---|---:|---:|---:|---:|",
    ]
    st = payload["server_timings"]
    for name in SCENARIOS:
        lines.append(
            f"| {name} | {st[name]['before']['cold_s']:.3f} | {st[name]['after']['cold_s']:.3f} | "
            f"{st[name]['before']['warm_s']:.3f} | {st[name]['after']['warm_s']:.3f} |"
        )
    lines += [
        "",
        "## Where the time goes (cold run, before)",
        "",
        "Parts are non-overlapping wall-time stages from the profiler wrapper. Shares are of total scenario time.",
        "",
    ]
    for name in SCENARIOS:
        prof = payload["stages"][name]["before"]
        lines.append(f"**{name}** (total {prof['total_s']:.3f} s):")
        lines.append("")
        lines.append("| Part | Seconds | Share |")
        lines.append("|---|---:|---:|")
        for part in prof["top3"]:
            lines.append(f"| {part['name']} | {part['seconds']:.3f} | {part['share_pct']:.1f}% |")
        lines.append("")
    lines += [
        "## Where the time goes (cold run, after)",
        "",
        "| Scenario | Total (s) | Top part | Share | Second part | Share | Third part | Share |",
        "|---|---:|---|---:|---|---:|---|---:|",
    ]
    for name in SCENARIOS:
        prof = payload["stages"][name]["after"]
        top = prof["top3"]
        while len(top) < 3:
            top.append({"name": "—", "share_pct": 0.0})
        lines.append(
            f"| {name} | {prof['total_s']:.3f} | {top[0]['name']} | {top[0]['share_pct']:.1f}% | "
            f"{top[1]['name']} | {top[1]['share_pct']:.1f}% | {top[2]['name']} | {top[2]['share_pct']:.1f}% |"
        )
    eq = payload["equivalence"]
    lines += [
        "",
        "## Answer change: fast path vs slow path",
        "",
        f"Checked {eq['cases_checked']} case pairs: EPA, Custom and Field defaults at seeds 0 and 1, plus the",
        f"Custom example at waits {', '.join(str(w) for w in eq['waits_hours'])} h for seeds 0 and 1.",
        f"Largest relative change in any output number (ignoring `runtime_s`): "
        f"**{eq['largest_answer_change_pct']:.4f}%** ({eq['max_relative_change']:.3e}).",
        f"All outputs bit-identical: **{'yes' if eq['all_bit_identical'] else 'no'}**.",
        "The test tolerance is 0.1% (`tests/test_forecast_fast_path.py`).",
        "",
    ]
    (RESULTS / "forecast_timing.md").write_text("\n".join(lines))


def write_csv(payload: dict) -> None:
    b = payload.get("browser", {}).get("scenarios", {})
    st = payload["server_timings"]
    with open(RESULTS / "forecast_timing.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["scenario", "browser_cold_before_ms", "browser_cold_after_ms",
                    "browser_warm_before_ms", "browser_warm_after_ms",
                    "server_cold_before_s", "server_cold_after_s",
                    "server_warm_before_s", "server_warm_after_s"])
        for name in SCENARIOS:
            br = b.get(name, {})
            w.writerow([
                name,
                br.get("before", {}).get("cold_ms"),
                br.get("after", {}).get("cold_ms"),
                br.get("before", {}).get("warm_ms"),
                br.get("after", {}).get("warm_ms"),
                st[name]["before"]["cold_s"], st[name]["after"]["cold_s"],
                st[name]["before"]["warm_s"], st[name]["after"]["warm_s"],
            ])


def main() -> None:
    payload = {
        "generated_by": "scripts/forecast_timing.py",
        "date": "2026-12-20",
        "evidence": "[SYN] simulated model runs; browser times measured with Playwright headless Chromium",
        "environment": {
            "platform": platform.platform(),
            "python": platform.python_version(),
            "cpus": os.cpu_count(),
            "numpy": __import__("numpy").__version__,
        },
    }
    payload["browser"] = load_browser_timings()
    payload["server_timings"] = measure_times(repeats=3)
    payload["stages"] = profile_stages()
    payload["equivalence"] = equivalence()
    payload["largest_answer_change_pct"] = payload["equivalence"]["largest_answer_change_pct"]
    (RESULTS / "forecast_timing.json").write_text(json.dumps(payload, indent=2))
    write_markdown(payload)
    write_csv(payload)
    print("wrote results/forecast_timing.{json,md,csv}")
    print("browser:", {k: (v["before"]["cold_ms"], v["after"]["cold_ms"], v["before"]["warm_ms"], v["after"]["warm_ms"])
                       for k, v in payload.get("browser", {}).get("scenarios", {}).items()})
    print("server:", {k: (v["before"]["cold_s"], v["after"]["cold_s"], v["before"]["warm_s"], v["after"]["warm_s"])
                      for k, v in payload["server_timings"].items()})
    print("equivalence:", payload["equivalence"]["cases_checked"], "cases, max",
          payload["equivalence"]["largest_answer_change_pct"], "%")


if __name__ == "__main__":
    main()
