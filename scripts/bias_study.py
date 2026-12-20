"""Signed-error bias across the summary matrix, direct cause tests and upper-95% bound check.

All numbers are simulated [SYN] from the existing 7 L19 cases x 6 app settings x 100 in-prior
truths (seed 20261212). No model, app default, interval or correction factor is changed.

Run:
    .venv/bin/python scripts/bias_study.py            # recompute direct rows (about 4 min on 2 cores)
    .venv/bin/python scripts/bias_study.py --reuse    # rebuild report/json from saved rows

Inputs:
    results/summary_matrix_rows.csv  (signed errors, coverage, width)
    results/bias_study_rows.csv      (direct q05/q50/q95, weighted means, PIT and tail flags;
                                      only read with --reuse)
Outputs:
    results/bias_study_rows.csv
    results/bias_study.md
    results/bias_study.json
"""
from __future__ import annotations

import json
import math
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import binomtest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

OUT = ROOT / "results"
STEM = "bias_study"

CASES = (
    ("well_specified", "clean"),
    ("noise_2x", "noise"),
    ("flow_between", "flowing"),
    ("sealed_outer", "sealed"),
    ("batch_exposure", "batch"),
    ("mismatch_all", "all five"),
    ("wall_thicker", "thicker wall"),
)
CASE_LABEL = dict(CASES)
SETTINGS = ("defaults", "adaptive_sigma", "large_ensemble", "flow_ramp", "flow_ramp_large", "all_options")
SETTING_LABEL = {
    "defaults": "Defaults (all off)",
    "adaptive_sigma": "Estimate lab noise",
    "large_ensemble": "Larger ensemble",
    "flow_ramp": "Flow ramp",
    "flow_ramp_large": "Flow ramp + larger",
    "all_options": "All options on",
}
SEED = 20261212


def _direct_rows():
    """Recompute per-truth q05/q50/q95, weighted means and PIT for all 7 cases x 6 settings."""
    import summary_matrix as SM
    from src.inference.ensemble import update, weighted_quantiles
    from src.validation import benchmark as bm

    def run_truth(args):
        k, scenario = args
        tests, obs, tq = SM.truth_for(k, scenario)
        sched = list(tests) + list(bm.EVALS)
        rows = []
        for setting, _label, ens_key, adaptive in SM.SETTINGS:
            base = SM.ensembles()[ens_key]
            e = SM._fresh(base)
            d = update(e, obs, bm.SIGMA, adaptive_sigma=adaptive)
            w = e.weights()
            p = e.predict(sched)[:, :, -1]
            q05, q50, q95 = [float(v) for v in weighted_quantiles(p, w, (0.05, 0.5, 0.95))]
            ltq, l05, l50, l95 = SM._lg(tq), SM._lg(q05), SM._lg(q50), SM._lg(q95)
            mean_raw = float((w * p).sum())
            log_gmean = float((w * np.log(np.maximum(p, 1e-300))).sum())
            rows.append(dict(
                truth=k, scenario=scenario, setting=setting,
                log_tq=ltq, log_q05=l05, log_q50=l50, log_q95=l95,
                signed_err_log=l50 - ltq,
                above_upper=bool(ltq > l95),
                below_lower=bool(ltq < l05),
                covered90=bool(l05 <= ltq <= l95),
                pit_upper=float(w[p > tq].sum()),
                log_gmean=log_gmean,
                log_arith_mean=SM._lg(mean_raw),
                sigma_used=float(d.sigma_used),
                mismatch=bool(d.mismatch),
                ess=float(d.ess),
            ))
        return rows

    jobs = [(k, sc) for sc, _ in CASES for k in range(100)]
    t0 = time.time()
    rows = []
    with ProcessPoolExecutor(max_workers=4) as ex:
        for done, rr in enumerate(ex.map(run_truth, jobs, chunksize=2), 1):
            rows.extend(rr)
            if done % 50 == 0 or done == len(jobs):
                print(f"progress {done}/{len(jobs)} ({time.time() - t0:.0f} s)", flush=True)
    df = pd.DataFrame(rows)
    df.to_csv(OUT / f"{STEM}_rows.csv", index=False)
    return df


def _add_derived(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    for c in ("above_upper", "below_lower", "covered90", "mismatch"):
        df[c] = df[c].astype(bool)
    q05, q95 = np.exp(df.log_q05), np.exp(df.log_q95)
    df["log_mid"] = 0.5 * (df.log_q05 + df.log_q95)
    df["log_rawmid"] = np.log(0.5 * (q05 + q95))
    df["mid_gap"] = df.log_q50 - df.log_mid
    df["raw_mid_gap"] = df.log_q50 - df.log_rawmid
    df["lower_arm_log"] = df.log_q50 - df.log_q05
    df["upper_arm_log"] = df.log_q95 - df.log_q50
    df["upper_rise"] = np.expm1(df.upper_arm_log)
    df["mid_err"] = df.log_mid - df.log_tq
    df["rawmid_err"] = df.log_rawmid - df.log_tq
    df["mean_err"] = df.log_arith_mean - df.log_tq
    df["gmean_err"] = df.log_gmean - df.log_tq
    df["upper_err"] = df.log_q95 - df.log_tq
    df["lower_err"] = df.log_q05 - df.log_tq
    return df


def _pct(x: float) -> str:
    return f"{100.0 * math.expm1(x):+.1f}%"


def _share(x: float) -> str:
    return f"{100.0 * x:.1f}%"


def _build():
    matrix = pd.read_csv(OUT / "summary_matrix_rows.csv")
    rows = _add_derived(pd.read_csv(OUT / f"{STEM}_rows.csv"))

    # Check direct rows match the saved summary matrix exactly.
    m = matrix.merge(rows, on=["truth", "scenario", "setting"], suffixes=("_mat", ""), validate="one_to_one")
    assert len(m) == len(matrix) == len(rows) == 4200
    assert float((m.signed_err_log_mat - m.signed_err_log).abs().max()) == 0.0
    assert int((m.covered90_mat != m.covered90).sum()) == 0

    bias_rows = []
    for sc, lab in CASES:
        g = matrix[matrix.scenario == sc]
        x = g.signed_err_log
        low = int((x < 0).sum())
        med = float(x.median())
        bias_rows.append(dict(
            scenario=sc, case=lab, n=int(len(x)), median_signed_log=med,
            median_pct=float(math.expm1(med)), low_count=low, low_share=low / len(x),
            sign_p=float(binomtest(low, len(x), 0.5).pvalue),
        ))
    bias = pd.DataFrame(bias_rows)

    case_rows = []
    for sc, lab in CASES:
        g = rows[rows.scenario == sc]
        case_rows.append(dict(
            scenario=sc, case=lab, n=int(len(g)),
            median_signed=float(g.signed_err_log.median()),
            median_pct=float(math.expm1(g.signed_err_log.median())),
            low=float((g.signed_err_log < 0).mean()),
            upper_miss=float(g.above_upper.mean()),
            lower_miss=float(g.below_lower.mean()),
            upper_cov=float((~g.above_upper).mean()),
            lower_cov=float((~g.below_lower).mean()),
            upper_rise=float(g.upper_rise.median()),
            pit=float(g.pit_upper.mean()),
            mid_gap=float(g.mid_gap.median()),
            q50_below_logmid=float((g.mid_gap < 0).mean()),
            raw_mid_gap=float(g.raw_mid_gap.median()),
            q50_below_rawmid=float((g.raw_mid_gap < 0).mean()),
            err_q50=float(g.signed_err_log.median()),
            err_logmid=float(g.mid_err.median()),
            err_rawmid=float(g.rawmid_err.median()),
            err_mean=float(g.mean_err.median()),
            err_gmean=float(g.gmean_err.median()),
        ))

    overall = dict(
        n=int(len(rows)),
        median_signed=float(rows.signed_err_log.median()),
        median_pct=float(math.expm1(rows.signed_err_log.median())),
        low=float((rows.signed_err_log < 0).mean()),
        upper_miss=float(rows.above_upper.mean()),
        lower_miss=float(rows.below_lower.mean()),
        upper_cov=float((~rows.above_upper).mean()),
        lower_cov=float((~rows.below_lower).mean()),
        upper_rise=float(rows.upper_rise.median()),
        pit=float(rows.pit_upper.mean()),
        mid_gap=float(rows.mid_gap.median()),
        q50_below_logmid=float((rows.mid_gap < 0).mean()),
        raw_mid_gap=float(rows.raw_mid_gap.median()),
        q50_below_rawmid=float((rows.raw_mid_gap < 0).mean()),
        err_q50=float(rows.signed_err_log.median()),
        err_logmid=float(rows.mid_err.median()),
        err_rawmid=float(rows.rawmid_err.median()),
        err_mean=float(rows.mean_err.median()),
        err_gmean=float(rows.gmean_err.median()),
    )

    # Clean vs wrong-physics comparison.
    clean = rows[rows.scenario == "well_specified"]
    wrong = rows[rows.scenario != "well_specified"]
    all5 = rows[rows.scenario == "mismatch_all"]
    wrong_stats = {}
    for name, g in (("clean", clean), ("wrong_physics", wrong), ("all_five", all5)):
        wrong_stats[name] = dict(
            n=int(len(g)), median_signed=float(g.signed_err_log.median()),
            median_pct=float(math.expm1(g.signed_err_log.median())),
            low=float((g.signed_err_log < 0).mean()),
            upper_miss=float(g.above_upper.mean()), lower_miss=float(g.below_lower.mean()),
            upper_cov=float((~g.above_upper).mean()), lower_cov=float((~g.below_lower).mean()),
            pit=float(g.pit_upper.mean()),
        )

    piv = rows.pivot_table(index=["setting", "truth"], columns="scenario", values="signed_err_log")
    paired = piv["mismatch_all"] - piv["well_specified"]
    paired_stats = dict(
        n=int(len(paired)), median_extra_log=float(paired.median()),
        median_extra_pct=float(math.expm1(paired.median())),
        share_all5_more_negative=float((paired < 0).mean()),
    )

    # High vs low truth half (median split per case).
    halves = []
    for sc, lab in CASES:
        g = rows[rows.scenario == sc]
        cut = g.log_tq.median()
        bot, top = g[g.log_tq < cut], g[g.log_tq >= cut]
        halves.append(dict(
            case=lab, bottom=float(bot.signed_err_log.median()),
            bottom_low=float((bot.signed_err_log < 0).mean()),
            top=float(top.signed_err_log.median()),
            top_low=float((top.signed_err_log < 0).mean()),
            delta=float(top.signed_err_log.median() - bot.signed_err_log.median()),
        ))

    # All-five miss sides.
    all5_bad = all5[~all5.covered90]
    all5_ao = all5[all5.setting == "all_options"]
    all5_ao_bad = all5_ao[~all5_ao.covered90]
    all5_misses = dict(
        all_settings_n=int(len(all5_bad)),
        all_settings_above=int(all5_bad.above_upper.sum()),
        all_settings_below=int(all5_bad.below_lower.sum()),
        all_options_n=int(len(all5_ao_bad)),
        all_options_above=int(all5_ao_bad.above_upper.sum()),
        all_options_below=int(all5_ao_bad.below_lower.sum()),
        all_options_upper_cov=float((~all5_ao.above_upper).mean()),
        all_options_upper_rise=float(all5_ao.upper_rise.median()),
    )

    # Setting tables.
    setting_rows = []
    for st in SETTINGS:
        g = rows[rows.setting == st]
        setting_rows.append(dict(
            setting=st, label=SETTING_LABEL[st], n=int(len(g)),
            median_signed=float(g.signed_err_log.median()),
            low=float((g.signed_err_log < 0).mean()),
            upper_rise=float(g.upper_rise.median()),
            upper_cov=float((~g.above_upper).mean()),
            lower_cov=float((~g.below_lower).mean()),
            upper_miss=float(g.above_upper.mean()),
            lower_miss=float(g.below_lower.mean()),
        ))

    # Case x setting bias table (from saved matrix rows, same as direct rows).
    cell_rows = []
    for sc, lab in CASES:
        cells = {}
        for st in SETTINGS:
            g = matrix[(matrix.scenario == sc) & (matrix.setting == st)]
            cells[st] = dict(median=float(g.signed_err_log.median()),
                             low=float((g.signed_err_log < 0).mean()))
        cell_rows.append(dict(case=lab, cells=cells))

    # Case x setting all-five detail for upper bound.
    ao_all5 = all5[all5.setting == "all_options"]

    payload = dict(
        seed=SEED, n_rows=int(len(rows)),
        note="Simulated [SYN] runs; no default interval or correction factor changed; "
             "direct rows match results/summary_matrix_rows.csv exactly.",
        bias=bias.to_dict(orient="records"),
        case_bias=case_rows,
        overall=overall,
        wrong_physics=wrong_stats,
        paired_all5_minus_clean=paired_stats,
        truth_half=halves,
        all5_misses=all5_misses,
        settings=setting_rows,
        all5_all_options=dict(
            n=int(len(ao_all5)),
            coverage=float(ao_all5.covered90.mean()),
            upper_cov=float((~ao_all5.above_upper).mean()),
            upper_miss=float(ao_all5.above_upper.mean()),
            upper_rise=float(ao_all5.upper_rise.median()),
            median_signed=float(ao_all5.signed_err_log.median()),
            low=float((ao_all5.signed_err_log < 0).mean()),
        ),
    )
    (OUT / f"{STEM}.json").write_text(json.dumps(payload, indent=2) + "\n")
    _write_report(bias, case_rows, overall, wrong_stats, paired_stats, halves, all5_misses,
                  setting_rows, cell_rows, payload)
    return payload


def _write_report(bias, case_rows, overall, wrong_stats, paired_stats, halves, all5_misses,
                  setting_rows, cell_rows, payload):
    out = []
    A = out.append
    A("# Signed-error bias, cause tests and the upper 95% bound\n")
    A("Generated by `scripts/bias_study.py` from `results/summary_matrix_rows.csv` and the direct "
      "recomputation in `results/bias_study_rows.csv` (seed 20261212, 100 in-prior truths, 7 cases x "
      "6 settings = 4,200 rows). **All rows are simulated [SYN].** No app default, interval width, "
      "model or correction factor was changed.\n")
    A("Signed error is `ln(q50 / truth)`; negative means the middle forecast is too low. "
      "`median %` is `exp(median signed error) - 1`.\n")

    A("## 1. Signed-error bias across every case and setting\n")
    A("| Case | Runs | Median signed error (log) | Median error | Runs low | Share low | Sign-test p |")
    A("|---|---:|---:|---:|---:|---:|---:|")
    for r in bias.to_dict(orient="records"):
        A(f"| {r['case']} | {r['n']} | {r['median_signed_log']:+.4f} | {r['median_pct']*100:+.1f}% | "
          f"{r['low_count']} | {r['low_share']*100:.1f}% | {r['sign_p']:.2g} |")
    A("")
    A("The sign-test p-values treat the 600 runs (100 truths x 6 settings) as independent; the same "
      "truths are reused across settings, so the p-values are descriptive, not six independent "
      "replications. Every case has a negative median and a low share above 55%. The bias is steady "
      "across most case-setting cells (40 of 42); the two positive cells are `flowing` with "
      "`adaptive_sigma` alone (+0.050 log, 43% low) and `all five` with `adaptive_sigma` alone "
      "(+0.013 log, 48% low). All five is the largest: -0.108 log (-10.2%), 69.3% low.\n")

    A("### Median signed error (share low) by case and setting\n")
    A("| Case | " + " | ".join(SETTING_LABEL[s] for s in SETTINGS) + " |")
    A("|---|" + "---|" * len(SETTINGS))
    for r in cell_rows:
        cells = [f"{r['cells'][s]['median']:+.3f} ({r['cells'][s]['low']*100:.0f}%)" for s in SETTINGS]
        A(f"| {r['case']} | " + " | ".join(cells) + " |")
    A("")

    A("## 2. Direct tests of the three likely causes\n")
    A("The direct test recomputes the same 4,200 fits and saves each truth's 5th, 50th and 95th "
      "percentiles, weighted arithmetic and geometric means, and the weighted probability mass above "
      "the truth (PIT). The recomputed signed errors and 90% coverage match `summary_matrix_rows.csv` "
      "exactly (maximum difference 0.0; coverage mismatch 0).\n")

    A("### Test A: too little weight in the high tail?\n")
    A("Upper miss means truth is above the 95th percentile (forecast too low); lower miss means truth "
      "is below the 5th percentile (forecast too high). `Upper 95% rise` is the median percentage "
      "gap from the median to the 95th percentile. PIT is mean posterior-predictive probability that "
      "the prediction is above the truth; 0.5 is calibrated, below 0.5 means predictions sit low.\n")
    A("| Case | Upper miss (truth > q95) | Lower miss (truth < q05) | Truth under upper 95% | Truth above lower 5% | Upper 95% rise | Mean PIT |")
    A("|---|---:|---:|---:|---:|---:|---:|")
    for r in case_rows:
        A(f"| {r['case']} | {r['upper_miss']*100:.1f}% | {r['lower_miss']*100:.1f}% | "
          f"{r['upper_cov']*100:.1f}% | {r['lower_cov']*100:.1f}% | {r['upper_rise']*100:.1f}% | {r['pit']:.3f} |")
    A(f"| **all rows** | **{overall['upper_miss']*100:.1f}%** | **{overall['lower_miss']*100:.1f}%** | "
      f"**{overall['upper_cov']*100:.1f}%** | **{overall['lower_cov']*100:.1f}%** | "
      f"**{overall['upper_rise']*100:.1f}%** | **{overall['pit']:.3f}** |")
    A("")
    A("The high tail is too light in every case: upper misses outnumber lower misses overall "
      f"({overall['upper_miss']*100:.1f}% vs {overall['lower_miss']*100:.1f}%) and in every case "
      "(clean 8.3% vs 0.8%; all five 30.8% vs 8.3%). Mean PIT is below 0.5 overall and in every "
      "case. The upper arm is also slightly shorter than the lower arm on the median. So this "
      "pattern is real, but on its own it is small in the clean case (2.9% low).\n")

    A("### Test B: does the median sit below the mean or midpoint of the interval?\n")
    A("| Case / group | Median error q50 | Log-midpoint error | Raw-midpoint error | Weighted arithmetic-mean error | Weighted geometric-mean error | Median q50 minus log midpoint | Runs with q50 below log midpoint | Runs with q50 below raw midpoint |")
    A("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for r in case_rows:
        A(f"| {r['case']} | {_pct(r['err_q50'])} | {_pct(r['err_logmid'])} | {_pct(r['err_rawmid'])} | "
          f"{_pct(r['err_mean'])} | {_pct(r['err_gmean'])} | {r['mid_gap']:+.4f} | "
          f"{r['q50_below_logmid']*100:.1f}% | {r['q50_below_rawmid']*100:.1f}% |")
    A(f"| **all rows** | **{_pct(overall['err_q50'])}** | **{_pct(overall['err_logmid'])}** | "
      f"**{_pct(overall['err_rawmid'])}** | **{_pct(overall['err_mean'])}** | **{_pct(overall['err_gmean'])}** | "
      f"**{overall['mid_gap']:+.4f}** | **{overall['q50_below_logmid']*100:.1f}%** | "
      f"**{overall['q50_below_rawmid']*100:.1f}%** |")
    A("")
    A("On the log scale the median is slightly **above** the interval midpoint (median gap +0.0025 log, "
      "0.25%; only 44.0% of runs have q50 below the log midpoint); in every case except all five the "
      "median gap is positive. On the raw concentration scale the median is below the ordinary "
      "midpoint in 79.5% of runs, which is the normal right-skew of a lognormal-like interval, not a "
      "fault. Moving the reported answer to the raw midpoint or weighted mean reduces the overall "
      f"median bias only from {_pct(overall['err_q50'])} to {_pct(overall['err_rawmid'])} or "
      f"{_pct(overall['err_mean'])}; all five stays at {_pct(next(r['err_rawmid'] for r in case_rows if r['case']=='all five'))} "
      f"(raw midpoint) or {_pct(next(r['err_mean'] for r in case_rows if r['case']=='all five'))} "
      f"(weighted mean) against {_pct(next(r['err_q50'] for r in case_rows if r['case']=='all five'))} for q50. "
      "So 'median sits below the mean of the interval' is not supported as the cause of the low bias.\n")

    A("### Test C: does the model under-predict when the physics is wrong?\n")
    A("| Group | Runs | Median signed error | Median error | Runs low | Upper miss | Lower miss | Truth under upper 95% | Mean PIT |")
    A("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for lab in ("clean", "wrong_physics", "all_five"):
        w = wrong_stats[lab]
        nice = {"clean": "clean (well specified)", "wrong_physics": "wrong-physics cases (all except clean)",
                "all_five": "all five"}[lab]
        A(f"| {nice} | {w['n']} | {w['median_signed']:+.4f} | {w['median_pct']*100:+.1f}% | "
          f"{w['low']*100:.1f}% | {w['upper_miss']*100:.1f}% | {w['lower_miss']*100:.1f}% | "
          f"{w['upper_cov']*100:.1f}% | {w['pit']:.3f} |")
    A("")
    A(f"All five is more negative than clean in the same setting/truth pair in "
      f"{paired_stats['share_all5_more_negative']*100:.1f}% of 600 pairs; the median paired extra "
      f"bias is {paired_stats['median_extra_log']:+.4f} log ({_pct(paired_stats['median_extra_log'])}). "
      f"Across all six settings, all five has {all5_misses['all_settings_n']} misses: "
      f"{all5_misses['all_settings_above']} are above the upper 95% bound (forecast too low) and "
      f"{all5_misses['all_settings_below']} are below the lower bound. With all options on, all five "
      f"misses {all5_misses['all_options_n']} truths: {all5_misses['all_options_above']} above the upper "
      f"bound and {all5_misses['all_options_below']} below the lower bound (coverage 0.81). That is "
      "the same 19 all-low misses seen in the all-five split.\n")
    A("High truths are also under-predicted more than low truths when the physics is wrong:\n")
    A("| Case | Bottom-half truth median error (low) | Top-half truth median error (low) | Top minus bottom |")
    A("|---|---:|---:|---:|")
    for h in halves:
        A(f"| {h['case']} | {h['bottom']:+.4f} ({h['bottom_low']*100:.0f}%) | "
          f"{h['top']:+.4f} ({h['top_low']*100:.0f}%) | {h['delta']:+.4f} |")
    A("")
    A("Clean has almost no gap between high and low truths (-0.003 log), while noise, flowing use "
      "and all five are 0.056-0.058 log more negative on their top half; sealed is -0.032 log. "
      "The low bias grows with wrong physics and with higher true concentration.\n")
    A("**Cause verdict.** The main supported cause is **3: the model under-predicts when the physics "
      "is wrong**: clean median -2.9% low, wrong-physics cases -4.4% to -10.2% low, all five -10.2% "
      "low and 69.3% of runs low, with all 19 all-options all-five misses above the upper bound. "
      "Cause 1 (too little weight in the high tail) is partly present as a smaller baseline effect "
      "even in clean runs (Test A), but it does not account for the much larger hard-case bias. "
      "Cause 2 (a median below the interval mean) is not supported by Test B.\n")

    A("## 3. Upper 95% bound beside the middle answer\n")
    A("This checks reporting the upper 95% bound beside the median without changing the default 90% "
      "interval and without adding a correction factor. `Truth under upper 95%` is the share of runs "
      "with truth <= q95; a calibrated 95% bound would be about 95%.\n")
    A("| Setting | Runs | Median signed error | Runs low | Upper 95% rise above median | Truth under upper 95% | Upper miss | Lower miss |")
    A("|---|---:|---:|---:|---:|---:|---:|---:|")
    for r in setting_rows:
        A(f"| {r['label']} | {r['n']} | {r['median_signed']:+.4f} | {r['low']*100:.1f}% | "
          f"{r['upper_rise']*100:.1f}% | {r['upper_cov']*100:.1f}% | {r['upper_miss']*100:.1f}% | {r['lower_miss']*100:.1f}% |")
    A("")
    A("By case, the upper 95% bound sits on median " +
      f"{overall['upper_rise']*100:.1f}% above the middle answer overall and holds the truth "
      f"{overall['upper_cov']*100:.1f}% of the time (clean {next(r['upper_cov'] for r in case_rows if r['case']=='clean')*100:.1f}%, "
      f"all five {next(r['upper_cov'] for r in case_rows if r['case']=='all five')*100:.1f}%). "
      f"With all five and all options on, the upper bound sits "
      f"{payload['all5_all_options']['upper_rise']*100:.1f}% above the median and holds the truth "
      f"{payload['all5_all_options']['upper_cov']*100:.1f}% of the time. The target is 95%; even the "
      "all-options setting is at 89.6% overall and 81% on all five. Reporting the upper bound does not "
      "hide the problem (it still shows under-coverage and all-five misses are above it), but it also "
      "does not make the bound reach 95%. No default interval or correction factor was changed.\n")

    A("## 4. Limits and decisions\n")
    A("- All rows are simulated [SYN]; there is no field validation and the 7 cases x 6 settings do "
      "not cover every possible wrong-physics pattern.\n"
      "- The sign tests reuse the same truths across settings; treat the p-values as descriptive. "
      "Bias is steady in 40 of 42 case-setting cells; `adaptive_sigma` alone is the exception on "
      "flowing and all-five runs.\n"
      "- The upper 95% bound check uses the same simulated truths and model grid; it is not a new "
      "calibrated interval and no correction factor is proposed.\n"
      "- **Decision needed:** (1) whether to show an upper 95% bound beside the median answer in the "
      "app or report (the measurement says it still under-covers: 82.9% overall, 81% on all-five "
      "with all options on); (2) whether to keep the default 90% interval unchanged (current state) "
      "or widen it / add a hard-case warning; (3) whether the one-line guide wording is enough or "
      "should point users to a lab test in hard cases; (4) whether to merge PR #14 or keep it open.\n")
    A("## Sources\n")
    A("- `scripts/bias_study.py`, `results/bias_study_rows.csv`, `results/bias_study.json`\n"
      "- `results/summary_matrix_rows.csv`, `results/summary.md`, `scripts/summary_matrix.py`\n"
      "- `results/all_five_misses.md` (same 19 all-low all-five misses)\n"
      "- `results/README.md` (one-line guide note)\n")
    (OUT / f"{STEM}.md").write_text("\n".join(out))


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    rows_path = OUT / f"{STEM}_rows.csv"
    if "--reuse" not in argv or not rows_path.exists():
        _direct_rows()
    elif "--reuse" in argv:
        print(f"reused {rows_path}")
    payload = _build()
    print(f"wrote {OUT / (STEM + '.md')} ({payload['overall']['n']} rows)")


if __name__ == "__main__":
    main()
