"""The Custom-investigation larger-ensemble option: simulated coverage with the option off and on, alone and with the noise-scale option.

Follow-up to `results/plan_control_drop.md`: in the control case the fixed 300x90 prior ensemble under-resolved the
posterior after two planned results (90% coverage 0.856), and refitting the same data with a 900x270 ensemble gave
0.874. This script measures the option as wired into the app: Custom investigation has the checkbox "Use a larger
history ensemble (900x270 instead of 300x90)", the web API field `large_ensemble` (default false) and the service
function `custom_analyze(..., large_ensemble=True)`. With the option on, the forecast, the sampling plan and the
diagnostics all use the same 900x270 ensemble (243,000 scenarios). The default stays 300x90 (27,000 scenarios).

Four configurations, measured through the app's own service path (`webapp.service.custom_analyze`):

  base   adaptive_sigma off, large_ensemble off  (300x90; the default)
  large  adaptive_sigma off, large_ensemble on   (900x270)
  sigma  adaptive_sigma on,  large_ensemble off  (300x90 + residual noise scale)
  both   adaptive_sigma on,  large_ensemble on   (900x270 + residual noise scale; sigma is estimated and fitted on
                                                  the larger ensemble, and the plan uses the fitted sigma with it)

Same cases, truths, data, seed and target as the L19 study and `scripts/adaptive_sigma_option.py` part A:
seed 20261212, 100 in-prior truths per scenario, seven scenarios (well_specified, wall_thicker, sealed_outer,
batch_exposure, flow_between, noise_2x, mismatch_all); the six L19 tests plus the benchmark's day-51 evaluation
flush as an executed but unsampled row; budget 0 (forecast only); target = 72-h stagnation starting on day 57.
**All truths simulated [SYN].**
"""
from __future__ import annotations

import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from adaptive_sigma_option import DAY51, KW, _lg, _truth_and_rows  # noqa: E402
from mismatch_coverage import N_TRUTHS, SCENARIOS, SEED  # noqa: E402
from src.validation import benchmark as bm  # noqa: E402
from webapp import service as S  # noqa: E402

CONFIGS = (("base", False, False), ("large", False, True), ("sigma", True, False), ("both", True, True))
CONFIG_LABEL = {
    "base": "noise option off, 300x90 (default)",
    "large": "noise option off, 900x270",
    "sigma": "noise option on, 300x90",
    "both": "noise option on, 900x270",
}
EXPECT = {"base": (300, 90, 27000, "300x90"), "large": (900, 270, 243000, "900x270"),
          "sigma": (300, 90, 27000, "300x90"), "both": (900, 270, 243000, "900x270")}


def run_forecast(args):
    k, scenario = args
    tr, tests, rows, chain = _truth_and_rows(k, scenario)
    tq = float(chain[bm.QOI])
    rows = rows + [DAY51]
    out = []
    for name, sig, big in CONFIGS:
        t0 = time.perf_counter()
        r = S.custom_analyze(rows, **{**KW, "budget": 0, "adaptive_sigma": sig, "large_ensemble": big})
        dt = time.perf_counter() - t0
        q, d = r["qoi"]["quantiles"], r["diagnostics"]
        out.append(dict(truth=k, scenario=scenario, config=name,
                        adaptive_sigma=bool(r["adaptive_sigma"]), large_ensemble=bool(r["large_ensemble"]),
                        flag_ok=bool(r["adaptive_sigma"] == sig and r["large_ensemble"] == big),
                        n_phys=int(d["n_phys"]), n_conc=int(d["n_conc"]), n_scenarios=int(d["n_scenarios"]),
                        ensemble=str(d["ensemble"]),
                        covered50=bool(q["q25"] <= tq <= q["q75"]),
                        covered90=bool(q["q05"] <= tq <= q["q95"]),
                        width90_log=float(_lg(q["q95"]) - _lg(q["q05"])),
                        abs_err_log_qoi=float(abs(_lg(q["q50"]) - _lg(tq))),
                        signed_log_err=float(_lg(q["q50"]) - _lg(tq)),
                        sigma_used=float(d["sigma"]), plan_sigma=float(d["plan_sigma"]),
                        sigma_raised=any("Noise level estimated" in w for w in d["warnings"]),
                        option_assumption=any("larger history ensemble" in a.lower() for a in r["assumptions"]),
                        mismatch_flag=bool(d["mismatch"]), ess=float(d["ess"]), analysis_s=float(dt)))
    return out


def benchmark_runtime():
    """Single-process timing (ms per call) on one noise_2x truth: forecast only (budget 0, median of 5) and with the
    default sampling plan (budget 3, median of 2)."""
    _, _, rows, _ = _truth_and_rows(0, "noise_2x")
    out = {}
    for budget, reps, tag in ((0, 5, "budget0_ms"), (3, 2, "budget3_ms")):
        for name, sig, big in CONFIGS:
            times = []
            for _ in range(reps):
                t0 = time.perf_counter()
                S.custom_analyze(rows, **{**KW, "budget": budget, "adaptive_sigma": sig, "large_ensemble": big})
                times.append(time.perf_counter() - t0)
            out[f"{name}_{tag}"] = 1000.0 * float(np.median(times))
    return out


def _paired(df, a, b, value="covered90"):
    pv = df.pivot(index=["scenario", "truth"], columns="config", values=value)
    ca, cb = pv[a].astype(bool), pv[b].astype(bool)
    g = ((~ca) & cb).groupby(level="scenario").sum().reindex(list(SCENARIOS)).astype(int)
    l = (ca & (~cb)).groupby(level="scenario").sum().reindex(list(SCENARIOS)).astype(int)
    bo = (ca & cb).groupby(level="scenario").sum().reindex(list(SCENARIOS)).astype(int)
    ne = ((~ca) & (~cb)).groupby(level="scenario").sum().reindex(list(SCENARIOS)).astype(int)
    out = pd.DataFrame({"n": g + l + bo + ne, "both_covered": bo, "gained_b": g, "lost_b": l, "neither_covered": ne})
    disc = out["gained_b"] + out["lost_b"]
    out["mcnemar_z"] = (out["gained_b"] - out["lost_b"]).abs() / np.sqrt(disc.where(disc > 0))
    out.insert(0, "pair", f"{a} -> {b}")
    return out.reset_index()


def main():
    t0 = time.time()
    out = ROOT / "results"
    rt = None
    if "--reuse" in sys.argv[1:]:
        df = pd.read_csv(out / "large_ensemble_option_rows.csv")
        old = json.loads((out / "large_ensemble_option.json").read_text()) if (out / "large_ensemble_option.json").exists() else {}
        t_forecast = float(old.get("runtime_forecast_s", 0.0))
        rt = float(old.get("runtime_s", 0.0))
        runtime = old.get("runtime_ms") or benchmark_runtime()
    else:
        jobs = [(k, sc) for sc in SCENARIOS for k in range(N_TRUTHS)]
        rows = []
        with ProcessPoolExecutor(max_workers=4) as ex:
            for r in ex.map(run_forecast, jobs, chunksize=8):
                rows.extend(r)
        t_forecast = time.time() - t0
        runtime = benchmark_runtime()
        df = pd.DataFrame(rows)
        df.to_csv(out / "large_ensemble_option_rows.csv", index=False)

    agg = df.groupby(["scenario", "config"]).agg(
        n=("truth", "size"), covered50=("covered50", "mean"), covered90=("covered90", "mean"),
        mean_width90_log=("width90_log", "mean"), mean_abs_err_log_qoi=("abs_err_log_qoi", "mean"),
        mean_sigma_used=("sigma_used", "mean"), sigma_raised=("sigma_raised", "mean"),
        mismatch_flag=("mismatch_flag", "mean"), mean_ess=("ess", "mean"),
        mean_analysis_ms=("analysis_s", lambda s: 1000.0 * s.mean())).reset_index()
    w = {c: agg[agg.config == c].set_index("scenario").reindex(list(SCENARIOS)) for c, _, _ in CONFIGS}

    cov = pd.DataFrame({
        "covered90_base": w["base"].covered90, "covered90_large": w["large"].covered90,
        "covered90_sigma": w["sigma"].covered90, "covered90_both": w["both"].covered90,
        "large_minus_base": w["large"].covered90 - w["base"].covered90,
        "sigma_minus_base": w["sigma"].covered90 - w["base"].covered90,
        "both_minus_base": w["both"].covered90 - w["base"].covered90,
        "covered50_base": w["base"].covered50, "covered50_both": w["both"].covered50,
    })
    widths = pd.DataFrame({
        "width90_log_base": w["base"].mean_width90_log, "width90_log_large": w["large"].mean_width90_log,
        "width90_log_sigma": w["sigma"].mean_width90_log, "width90_log_both": w["both"].mean_width90_log,
        "width_ratio_large_over_base": w["large"].mean_width90_log / w["base"].mean_width90_log,
        "mean_sigma_sigma": w["sigma"].mean_sigma_used, "mean_sigma_both": w["both"].mean_sigma_used,
        "raised_frac_sigma": w["sigma"].sigma_raised, "raised_frac_both": w["both"].sigma_raised,
        "mean_ess_base": w["base"].mean_ess, "mean_ess_large": w["large"].mean_ess,
        "mean_ess_sigma": w["sigma"].mean_ess, "mean_ess_both": w["both"].mean_ess,
    })
    pairs = ["base -> large", "base -> sigma", "base -> both", "sigma -> both", "large -> both"]
    pt = pd.concat([_paired(df, a, b) for a, b in
                    (("base", "large"), ("base", "sigma"), ("base", "both"), ("sigma", "both"), ("large", "both"))],
                   ignore_index=True)
    # totals over all 7 scenarios
    tot = pt.groupby("pair", sort=False).agg(n=("n", "sum"), both_covered=("both_covered", "sum"),
                                             gained_b=("gained_b", "sum"), lost_b=("lost_b", "sum"),
                                             neither_covered=("neither_covered", "sum")).reset_index()
    disc = tot["gained_b"] + tot["lost_b"]
    tot["mcnemar_z"] = (tot["gained_b"] - tot["lost_b"]).abs() / np.sqrt(disc.where(disc > 0))
    tot.insert(1, "scenario", "ALL 7")

    # diagnostics / flag checks
    check = df.groupby("config").agg(n=("truth", "size"), flag_ok=("flag_ok", "mean"),
                                     option_assumption=("option_assumption", "mean"),
                                     phys=("n_phys", lambda s: sorted(int(x) for x in s.unique())),
                                     conc=("n_conc", lambda s: sorted(int(x) for x in s.unique())),
                                     scen=("n_scenarios", lambda s: sorted(int(x) for x in s.unique())),
                                     ens=("ensemble", lambda s: sorted(str(x) for x in s.unique()))).reset_index()
    check_disp = check.copy()
    for col in ("phys", "conc", "scen", "ens"):
        check_disp[col] = check_disp[col].map(lambda v: ", ".join(map(str, v)))
    ok = bool(df.flag_ok.all())
    for _, r in check.iterrows():
        exp = EXPECT[r["config"]]
        ok = ok and bool(list(r["phys"]) == [exp[0]] and list(r["conc"]) == [exp[1]] and
                         list(r["scen"]) == [exp[2]] and list(r["ens"]) == [exp[3]])
        if r["config"] in ("base", "sigma"):
            ok = ok and float(r["option_assumption"]) == 0.0
        else:
            ok = ok and float(r["option_assumption"]) == 1.0

    if rt is None:
        rt = time.time() - t0
    (out / "large_ensemble_option.json").write_text(json.dumps(
        dict(coverage=cov.reset_index().to_dict(orient="records"), widths=widths.reset_index().to_dict(orient="records"),
             paired=pt.to_dict(orient="records"), paired_totals=tot.to_dict(orient="records"),
             diagnostics_check=check.to_dict(orient="records"), runtime_ms=runtime, runtime_s=rt,
             runtime_forecast_s=t_forecast, seed=SEED, n_truths=N_TRUTHS,
             configs=[dict(config=n, adaptive_sigma=s, large_ensemble=b, label=CONFIG_LABEL[n])
                      for n, s, b in CONFIGS], scenarios=list(SCENARIOS)),
        indent=1, default=float))

    c = cov
    l = lambda a, b: pt[(pt.scenario == a) & (pt.pair == b)].iloc[0]  # noqa: E731
    def cov_txt(sc, key):
        return f"{c.loc[sc, key]:.2f}"

    def pair_txt(sc, pair):
        r = l(sc, pair)
        return f"{int(r.gained_b)} gained, {int(r.lost_b)} lost"

    # dynamic summary sentences
    ctrl = ("well_specified", "base")
    ctrl_sig = ("well_specified", "sigma")
    weak = ["noise_2x", "flow_between", "mismatch_all"]
    L = ["# The Custom-investigation larger-ensemble option: simulated coverage across the seven L19 cases (option off and on, alone and with the noise-scale option)",
         "",
         f"Generated by `scripts/large_ensemble_option.py` (seed {SEED}, {N_TRUTHS} truths per scenario, total "
         f"runtime {rt:.0f} s, forecast calls {t_forecast:.0f} s). **All truths simulated [SYN].**", "",
         "> **Adaptive-sigma note:** the `sigma` and `both` columns in this study use the earlier in-sample "
         "residual-SD estimator. The current wired `adaptive_sigma` option uses leave-one-out residuals "
         "(`results/noise_case_study.md`); final matrix coverage (`results/summary_matrix.json`): control "
         "0.88 -> 0.90, 2x noise 0.63 -> 0.85, flowing use 0.27 -> 0.76, all five 0.37 -> 0.78. The `base` "
         "and `large` columns (large ensemble alone) still match the final matrix: control 0.88 -> 0.91, "
         "batch 0.86 -> 0.90, wall 0.83 -> 0.86, sealed 0.80 -> 0.81, flow 0.27 -> 0.38, noise 0.63 -> 0.63, "
         "all five 0.37 -> 0.38.", "",
         "## What this measures", "",
         "- **This is the wired option in Custom investigation**: the checkbox \"Use a larger history ensemble "
         "(900×270 instead of 300×90)\" sits next to the wall-uncertainty and noise-scale checkboxes and sends "
         "`large_ensemble=true` to `/api/custom/analyze` (default false) and calls "
         "`custom_analyze(..., large_ensemble=True)`. With it on, the forecast, the sampling plan and the "
         "diagnostics all use the same 900×270 ensemble (243,000 scenarios). Off keeps the default 300×90 ensemble "
         "(27,000 scenarios).", "",
         "- **Same method as L19 and `results/adaptive_sigma_option.md` part A**: seed 20261212, 100 in-prior truths "
         "per scenario, seven scenarios, the six L19 tests plus the benchmark's day-51 evaluation flush as an "
         "executed but unsampled row, budget 0 (forecast only), target = 72-h stagnation starting on day 57.", "",
         "| config | noise option (`adaptive_sigma`) | history ensemble (`large_ensemble`) |", "|---|---|---|",
         "| `base` | off | 300×90 (default) |", "| `large` | off | 900×270 |", "| `sigma` | on | 300×90 |",
         "| `both` | on | 900×270 |", "",
         "## 90% forecast coverage", "",
         cov.round(3).to_markdown(), "",
         "## Interval width, sigma used and effective sample size", "",
         widths.round(3).to_markdown(), "",
         "## Paired changes (same truths)", "",
         "`a -> b`: `gained_b` = not covered under a but covered under b; `lost_b` = the reverse. `mcnemar_z` = "
         "|gained - lost| / sqrt(gained + lost); above about 1.96 is significant at 5% (two-sided, approximate). "
         "The 500-truth control study in `results/plan_control_drop.md` found the same direction with more truths.", "",
         pd.concat([pt, tot], ignore_index=True).round(3).to_markdown(index=False), "",
         "## Diagnostics and flag reporting", "",
         f"All four configurations reported the chosen flags, ensemble size and scenario count in every one of the "
         f"{len(df)} analyses: **{'yes' if ok else 'NO'}**. `large_ensemble` is reported at the top level and the "
         "ensemble size in `diagnostics` as `n_phys`, `n_conc`, `n_scenarios` and `ensemble` (\"300x90\" or "
         "\"900x270\"). The larger-ensemble assumption text appears only when the option is on.", "",
         check_disp.to_markdown(index=False), "",
         "## Single-process run time", "",
         "Median milliseconds per `custom_analyze` call on one 2× noise truth: forecast only (budget 0, 5 calls) and "
         "with the default sampling plan (budget 3, 2 calls). The prior ensemble is built once per size and cached "
         "per process (about 0.2 s for 300×90, 0.6 s for 900×270).", "",
         pd.DataFrame([dict(config=n, label=CONFIG_LABEL[n], budget0_ms=runtime[f"{n}_budget0_ms"],
                            budget3_ms=runtime[f"{n}_budget3_ms"]) for n, _, _ in CONFIGS]).round(1).to_markdown(index=False), "",
         "## What happens when both options are on", "",
         "The two options act on different things, so they do not conflict. `adaptive_sigma` changes the lab error "
         "scale (sigma) and `large_ensemble` changes the resolution of the prior history ensemble. With both on, "
         "`custom_analyze` builds the 900×270 ensemble first and runs the same sigma-estimation rule on it: a first "
         "fit at sigma = 0.15, the residual SD over the detected results (at least 3, sigma is never lowered), then "
         "a second fit on the same 900×270 ensemble. The forecast uses that fitted sigma and the 900×270 posterior; "
         "the plan scores candidate tests with the fitted sigma (`diagnostics.plan_sigma`) and the same 900×270 "
         "ensemble. `diagnostics` reports all of it (`sigma`, `plan_sigma`, `n_phys = 900`, `n_conc = 270`, "
         "`ensemble = \"900x270\"`), and the result carries both assumption texts.", "",
         f"- Control case: 90% coverage {cov_txt('well_specified', 'covered90_base')} (base, 300×90) → "
         f"{cov_txt('well_specified', 'covered90_large')} (large) / {cov_txt('well_specified', 'covered90_sigma')} "
         f"(sigma) / {cov_txt('well_specified', 'covered90_both')} (both); paired sigma -> both: "
         f"{pair_txt('well_specified', 'sigma -> both')}; base -> both: {pair_txt('well_specified', 'base -> both')}.",
         f"- 2× noise: {cov_txt('noise_2x', 'covered90_base')} → {cov_txt('noise_2x', 'covered90_large')} / "
         f"{cov_txt('noise_2x', 'covered90_sigma')} / {cov_txt('noise_2x', 'covered90_both')} (base / large / sigma / "
         f"both); paired sigma -> both: {pair_txt('noise_2x', 'sigma -> both')}.",
         f"- Flowing use between tests: {cov_txt('flow_between', 'covered90_base')} → "
         f"{cov_txt('flow_between', 'covered90_large')} / {cov_txt('flow_between', 'covered90_sigma')} / "
         f"{cov_txt('flow_between', 'covered90_both')}; paired base -> large: {pair_txt('flow_between', 'base -> large')}, "
         f"sigma -> both: {pair_txt('flow_between', 'sigma -> both')}.",
         f"- All five changes: {cov_txt('mismatch_all', 'covered90_base')} → "
         f"{cov_txt('mismatch_all', 'covered90_large')} / {cov_txt('mismatch_all', 'covered90_sigma')} / "
         f"{cov_txt('mismatch_all', 'covered90_both')}; paired sigma -> both: {pair_txt('mismatch_all', 'sigma -> both')}.",
         f"- Mean sigma used in the 2× noise case: {widths.loc['noise_2x', 'mean_sigma_sigma']:.3f} (sigma) vs "
         f"{widths.loc['noise_2x', 'mean_sigma_both']:.3f} (both), against true 0.30; in the control case: "
         f"{widths.loc['well_specified', 'mean_sigma_sigma']:.3f} (sigma) vs "
         f"{widths.loc['well_specified', 'mean_sigma_both']:.3f} (both).", "",
         "## Label wording", "",
         f"The checkbox says the option is slower (about 0.6 s to build and 66 ms per refit) and gives a better "
         f"calibrated 90% interval. The measured mean interval width ratio (900×270 over 300×90) is "
         f"{widths.loc['well_specified', 'width_ratio_large_over_base']:.3f} in the control case, "
         f"{widths.loc['noise_2x', 'width_ratio_large_over_base']:.3f} with 2× noise, "
         f"{widths.loc['flow_between', 'width_ratio_large_over_base']:.3f} with flowing use and "
         f"{widths.loc['mismatch_all', 'width_ratio_large_over_base']:.3f} with all five changes. The label "
         "therefore says \"better calibrated\", not \"narrower\": the interval is slightly wider in the control "
         "case and more so when the model is wrong, where the extra width is part of why coverage improves. In the "
         "control case the 90% interval moves from 0.88 to 0.91 coverage (3 gained, 0 lost on 100 truths).", "",
         "## How to read", "",
         "- `base` is the default: 300×90 ensemble, fixed sigma = 0.15. The default forecast, plan and ensemble size "
         "are unchanged by this option.",
         "- `large` turns on only the larger prior ensemble: more physics draws (900 instead of 300) and more "
         "concentration levels (270 instead of 90). It does not change sigma or the model.",
         "- `sigma` turns on only the existing noise-scale option (residual sigma, never lowered): it raises sigma "
         "when the detected results scatter more than the assumed 0.15.",
         "- `both` turns on both; see the section above. The sigma estimate can differ slightly between `sigma` and "
         "`both` because the residuals are measured against the 900×270 posterior median prediction.",
         "- `results/plan_control_drop.md` (500 control truths, noise option off) gives the after-plan control "
         "result: 90% coverage 0.890 with planned flushes only, 0.856 with the planned results using the 300×90 "
         "ensemble, and 0.874 with the 900×270 ensemble on the same data.",
         "- All numbers are simulated, not field or lab evidence; none of this changes the default behaviour.", ""]
    (out / "large_ensemble_option.md").write_text("\n".join(L) + "\n")
    print(cov.round(3).to_string())
    print(widths.round(3).to_string())
    print(pt.round(3).to_string())
    print(tot.round(3).to_string())
    print(check.to_string())
    print(pd.Series(runtime).round(1).to_string())
    print(f"ok={ok} done in {rt:.0f} s")


if __name__ == "__main__":
    main()
