"""Failure cases for every custom-mode switch/option, with before/after behaviour and exact messages.

Run (repo root):
    .venv/bin/python scripts/option_not_used_check.py
Writes results/option_not_used_check.json and results/option_not_used_check.md. Deterministic.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from webapp import service as S  # noqa: E402

OUT_JSON = ROOT / "results" / "option_not_used_check.json"
OUT_MD = ROOT / "results" / "option_not_used_check.md"

OBS = [dict(t_start=0, tau=3, value=12.0, dl=0.5),
       dict(t_start=4, tau=1, value=None, dl=0.5),
       dict(t_start=7, tau=3, value=6.1, dl=0.5)]
ONE = [dict(t_start=0, tau=3, value=12.0, dl=0.5)]
BASE = dict(inner_radius_cm=0.95, wall_cm=0.22, forecast_day=40, flush_log_confirmed=True)
FALLING_SOAK = [dict(t_start=0, tau=3, value=12.0, dl=0.5), dict(t_start=3, tau=3, value=6.0, dl=0.5),
                dict(t_start=6, tau=3, value=3.0, dl=0.5), dict(t_start=9, tau=3, value=1.8, dl=0.5)]
FALLING_GAPS = [dict(t_start=0, tau=3, value=20.0, dl=0.5), dict(t_start=4, tau=3, value=10.0, dl=0.5),
                dict(t_start=8, tau=3, value=5.0, dl=0.5), dict(t_start=12, tau=3, value=2.5, dl=0.5)]


def _base(kw=None, **over):
    d = dict(BASE)
    if kw:
        d.update(kw)
    d.update(over)
    return d


def _summary(rows, kw, flags, key):
    r = S.custom_analyze(rows, budget=0, **kw, **flags)
    d = r["diagnostics"]
    md = S.export_markdown(r)
    msg = r.get("options_not_used", {}).get(key)
    return dict(
        blocked=bool(r.get("wall_blocked") if key == "wall_uncertain" else
                     r.get("adaptive_sigma_blocked") if key == "adaptive_sigma" else
                     r.get("large_ensemble_blocked") if key == "large_ensemble" else
                     r.get("flow_blocked") if key == "flow" else None),
        switch_on=bool(r.get(key, flags.get(key, False))),
        used=bool(r.get("geometry", {}).get("wall_uncertain_used") if key == "wall_uncertain" else
                  r.get("adaptive_sigma_used") if key == "adaptive_sigma" else
                  r.get("large_ensemble_used") if key == "large_ensemble" else
                  (not r.get("flow_blocked", False)) if key == "flow" else None),
        message=msg,
        message_in_step3=bool(msg and msg in d["warnings"]),
        message_in_export=bool(msg and f"- WARNING: {msg}" in md),
        n_phys=d["n_phys"], n_conc=d["n_conc"], n_scenarios=d["n_scenarios"], ensemble=d["ensemble"],
        sigma=d["sigma"], plan_sigma=d["plan_sigma"],
        flow_blocked=bool(r.get("flow_blocked")),
        has_structures="structures" in d,
        q05=r["qoi"]["quantiles"]["q05"], q50=r["qoi"]["quantiles"]["q50"],
        q95=r["qoi"]["quantiles"]["q95"],
        plan_keys=[(p["t_start"], p["tau"]) for p in r["plan"]],
        warnings_extra=[w for w in d["warnings"] if w and not w.startswith(("OUTSIDE", "Only "))],
        export_has_message=bool(msg and msg in md),
    )


def run():
    t0 = time.perf_counter()
    out = dict(generated_by="scripts/option_not_used_check.py", messages={})

    # Exact strings from the service.
    out["messages"]["wall"] = S.WALL_OPTION_NOT_USED.format(
        wall=0.6, lo=S.MEASURED_RANGE["wall_cm"][0], hi=S.MEASURED_RANGE["wall_cm"][1],
        blo=0.6 * S.WALL_UNCERTAINTY_SPAN[0], bhi=0.6 * S.WALL_UNCERTAINTY_SPAN[1])
    out["messages"]["noise_1"] = S.ADAPTIVE_SIGMA_NOT_USED.format(
        count=S._count_line(1, "detected result"), sigma=S.SIGMA)
    out["messages"]["noise_2"] = S.ADAPTIVE_SIGMA_NOT_USED.format(
        count=S._count_line(2, "detected result"), sigma=S.SIGMA)
    out["messages"]["large_1"] = S.LARGE_ENSEMBLE_NOT_USED.format(
        count=S._count_line(1, "test", "tests"))
    out["messages"]["large_2"] = S.LARGE_ENSEMBLE_NOT_USED.format(
        count=S._count_line(2, "test", "tests"))
    out["messages"]["flow"] = S.STAGNANT_PROTOCOL_WARNING
    out["messages"]["ramp_limit"] = S.RAMP_FALLING_FLOW_WARNING

    # 1. Wall switch: far-off wall (blocked), thin far-off wall (blocked), edge wall (still used), missing wall (refused).
    kw_far = _base(wall_cm=0.6)
    off = S.custom_analyze(OBS, budget=0, **kw_far)
    far = _summary(OBS, kw_far, dict(wall_uncertain=True), "wall_uncertain")
    far["equals_option_off"] = (far["q05"] == off["qoi"]["quantiles"]["q05"] and
                                far["q50"] == off["qoi"]["quantiles"]["q50"] and
                                far["q95"] == off["qoi"]["quantiles"]["q95"] and
                                far["plan_keys"] == [(p["t_start"], p["tau"]) for p in off["plan"]])
    far["before"] = ("Ran the wall check and forecast with the wall drawn over 0.8-1.25x the entered 0.6 cm "
                     "(0.48-0.75 cm), around a wall far from the measured lab pipes; assumptions claimed the wall "
                     "was treated as uncertain; no option-specific warning.")
    thin = _summary(OBS, _base(wall_cm=0.12), dict(wall_uncertain=True), "wall_uncertain")
    edge = _summary(OBS, _base(wall_cm=0.34), dict(wall_uncertain=True), "wall_uncertain")
    missing_error = None
    try:
        S.custom_analyze(OBS, budget=0, wall_cm=None, inner_radius_cm=0.95, forecast_day=40,
                         flush_log_confirmed=True, wall_uncertain=True)
    except ValueError as e:
        missing_error = str(e)
    out["wall"] = dict(
        far_off=far, thin_far_off=thin, edge_still_used=edge, missing_wall_refused=missing_error,
        before="0.6 cm: wall check and forecast used the 0.8-1.25x band; assumptions claimed wall uncertain. "
               "0.12 cm: same. Missing wall: refused before run with the existing wall-geometry message.",
        after="0.6 cm and 0.12 cm: switch stays on, option blocked, fixed entered wall used, exact warning in "
              "step 3 and export. 0.34 cm: band reaches the measured range, option still used. Missing wall: "
              "refused before run; no run or step 3 exists.",
    )

    # 2. Noise switch: one detected result (OBS has two detected results and one non-detect).
    off1 = S.custom_analyze(ONE, budget=0, **_base())
    noise_one = _summary(ONE, _base(), dict(adaptive_sigma=True), "adaptive_sigma")
    noise_one["equals_option_off"] = (noise_one["q05"] == off1["qoi"]["quantiles"]["q05"] and
                                      noise_one["q50"] == off1["qoi"]["quantiles"]["q50"] and
                                      noise_one["q95"] == off1["qoi"]["quantiles"]["q95"] and
                                      noise_one["plan_keys"] == [(p["t_start"], p["tau"]) for p in off1["plan"]])
    noise_two = _summary(OBS, _base(), dict(adaptive_sigma=True), "adaptive_sigma")
    out["noise"] = dict(
        one_detected=noise_one, two_detected=noise_two, before=(
            "With one detected result the run still completed with sigma 0.15, but the assumptions claimed the "
            "lab noise level was estimated from the residuals; only the generic 'Only 1 detected result(s)' "
            "warning appeared, with no option-specific warning."),
        after=("Switch stays on; with fewer than 3 detected results the noise option is blocked, sigma stays at "
               "0.15 for forecast and plan, and an exact warning appears in step 3 and the export."),
    )

    # 3. Larger ensemble: one test and two tests (OBS has 3 tests with 2 detected + 1 non-detect).
    off_l1 = S.custom_analyze(ONE, budget=0, **_base())
    large_one = _summary(ONE, _base(), dict(large_ensemble=True), "large_ensemble")
    large_one["equals_option_off"] = (large_one["q05"] == off_l1["qoi"]["quantiles"]["q05"] and
                                      large_one["q50"] == off_l1["qoi"]["quantiles"]["q50"] and
                                      large_one["q95"] == off_l1["qoi"]["quantiles"]["q95"] and
                                      large_one["plan_keys"] == [(p["t_start"], p["tau"]) for p in off_l1["plan"]])
    two_tests = [dict(t_start=0, tau=3, value=12.0, dl=0.5), dict(t_start=4, tau=3, value=6.0, dl=0.5)]
    large_two = _summary(two_tests, _base(), dict(large_ensemble=True), "large_ensemble")
    out["large_ensemble"] = dict(
        one_test=large_one, two_tests=large_two,
        before=("With one or two tests the run still switched to the larger 900x270 ensemble (243,000 scenarios) "
                "and reported it; no option-specific warning."),
        after=("Switch stays on; with fewer than 3 tests the larger ensemble option is blocked, the default "
               "300x90 ensemble (27,000 scenarios) is used for forecast and plan, and an exact warning appears "
               "in step 3 and the export."),
    )

    # 4. Flow switch on a soak and ramp switch on falling data with idle gaps.
    off_soak = S.custom_analyze(FALLING_SOAK, budget=0, **_base())
    flow_soak = _summary(FALLING_SOAK, _base(), dict(flow_uncertain=True), "flow")
    flow_soak["equals_option_off"] = (flow_soak["q05"] == off_soak["qoi"]["quantiles"]["q05"] and
                                      flow_soak["q50"] == off_soak["qoi"]["quantiles"]["q50"] and
                                      flow_soak["q95"] == off_soak["qoi"]["quantiles"]["q95"] and
                                      flow_soak["plan_keys"] == [(p["t_start"], p["tau"]) for p in off_soak["plan"]])
    ramp_on_soak = _summary(FALLING_SOAK, _base(), dict(flow_ramp=True), "flow")
    out["flow_soak"] = dict(
        flow_uncertain_on_soak=flow_soak, flow_ramp_on_soak=ramp_on_soak, before=(
            "Before the earlier block, a flow switch on a back-to-back soak ran the flow mixture and produced a "
            "false flow picture (e.g. real EPA all-five ramp weight 0.57 with no flow present; see "
            "results/stagnant_flow_check.md). No block and no stagnant-protocol warning."),
        after=("Switch stays on; the flow option is blocked, the stagnant answer is used (equal to the run with the "
               "flow switch off), and STAGNANT SOAK PROTOCOL: FLOW ANSWER BLOCKED appears in step 3 and export. "
               "Both flow switches are blocked on the same soak protocol."),
    )

    ramp = S.custom_analyze(FALLING_GAPS, budget=0, **_base(), flow_ramp=True)
    ramp_d = ramp["diagnostics"]
    ramp_md = S.export_markdown(ramp)
    ramp_scatter = S.custom_analyze(ONE, budget=0, **_base(), flow_ramp=True)
    out["ramp_falling"] = dict(
        rows=FALLING_GAPS,
        flow_blocked=bool(ramp.get("flow_blocked")),
        has_structures="structures" in ramp_d,
        message=S.RAMP_FALLING_FLOW_WARNING,
        message_in_step3=S.RAMP_FALLING_FLOW_WARNING in ramp_d["warnings"],
        message_in_export=f"- WARNING: {S.RAMP_FALLING_FLOW_WARNING}" in ramp_md,
        not_in_options_not_used=not any("RAMP OPTION" in v for v in ramp.get("options_not_used", {}).values()),
        warning_absent_on_short_series=S.RAMP_FALLING_FLOW_WARNING not in ramp_scatter["diagnostics"]["warnings"],
        before=("The ramp switch ran the four-case mixture on a falling series with idle gaps and gave no warning "
                "that its rising-ramp case does not model falling flow (in a simulated falling-ramp truth case the "
                "ramp structure still got posterior weight 0.39)."),
        after=("The four-case mixture still runs (not blocked), and RAMP OPTION LIMIT appears in step 3 and export "
               "to say the ramp option does not model falling flow. The run is not added to options_not_used."),
    )

    # 5. Batch and sealed: no switch exists in the app; record saved simulated matrix numbers.
    matrix = json.loads((ROOT / "results" / "summary_matrix.json").read_text())
    agg = {(r["scenario"], r["setting"]): r for r in matrix["aggregate"]}
    appjs = (ROOT / "web" / "js" / "app.js").read_text()
    switch_ids = ["cu-wallunc", "cu-sigmaest", "cu-largeens", "cu-flowunc", "cu-flowramp"]
    out["batch_sealed"] = dict(
        app_switches=switch_ids,
        batch_switch_found=any(k in appjs.lower() for k in ("cu-batch", "batch switch", "batchexposure")),
        sealed_switch_found=any(k in appjs.lower() for k in ("cu-sealed", "cu-outer", "sealed switch")),
        default_model="held exposure concentration + sink outer wall (no batch, no sealed wall)",
        batch_default_cov90=agg[("batch_exposure", "defaults")]["cov90"],
        batch_all_options_cov90=agg[("batch_exposure", "all_options")]["cov90"],
        sealed_default_cov90=agg[("sealed_outer", "defaults")]["cov90"],
        sealed_all_options_cov90=agg[("sealed_outer", "all_options")]["cov90"],
        n=agg[("batch_exposure", "defaults")]["n"],
        before=("No batch switch and no sealed-wall switch existed. The default held-exposure + sink-wall model ran "
                "without a warning naming batch exposure or a sealed wall. In saved simulated runs, defaults covered "
                f"{agg[('batch_exposure', 'defaults')]['cov90']:.0%} of batch truths and "
                f"{agg[('sealed_outer', 'defaults')]['cov90']:.0%} of sealed-wall truths; all options on covered "
                f"{agg[('batch_exposure', 'all_options')]['cov90']:.0%} and "
                f"{agg[('sealed_outer', 'all_options')]['cov90']:.0%}."),
        after=("No switch was removed and no switch was added. Still no batch or sealed option; every run now shows "
               "the general MODEL LIMIT line in step 3 and the export, which says no switch adds batch exposure or a "
               "sealed outer pipe wall. Batch/sealed remain limitations, not app switches."),
    )

    out["runtime_s"] = round(time.perf_counter() - t0, 2)
    OUT_JSON.write_text(json.dumps(out, indent=2) + "\n")
    OUT_MD.write_text(_markdown(out))
    print(f"wrote {OUT_JSON.relative_to(ROOT)} and {OUT_MD.relative_to(ROOT)} in {out['runtime_s']} s")
    return out


def _yn(b):
    return "yes" if b else "no"


def _markdown(o):
    m = o["messages"]
    L = []
    A = L.append
    A("# Option not used: failure cases and plain warnings")
    A("")
    A("Generated by `scripts/option_not_used_check.py` (deterministic). No switch was removed and no default was "
      "changed. All app runs below use `custom_analyze` with lab budget 0; messages are the exact service strings.")
    A("")
    A("## Before and after table")
    A("")
    A("| Switch or option | Failure case | Before this change | After this change | Step 3 / export line |")
    A("|---|---|---|---|---|")
    w = o["wall"]
    A(f"| Wall thickness is uncertain | Wall 0.6 cm, far from measured 0.16-0.337 cm | {w['far_off']['before'] if False else w['before'].split(' 0.12')[0]} | "
      f"Blocked: fixed wall used, equals option-off run: {_yn(w['far_off']['equals_option_off'])}; edge 0.34 cm still used: "
      f"{_yn(not w['edge_still_used']['blocked'])}; missing wall refused: {_yn(bool(w['missing_wall_refused']))} | WALL OPTION NOT USED |")
    A(f"| Wall thickness is uncertain | Wall missing | Refused by existing geometry check: `{w['missing_wall_refused']}` | "
      f"Still refused before run; no step 3 or export exists. | No run; existing geometry error |")
    n = o["noise"]
    A(f"| Estimate the lab noise level | One detected result | {n['before']} | Blocked: sigma {n['one_detected']['sigma']} (plan sigma "
      f"{n['one_detected']['plan_sigma']}), equals option-off run: {_yn(n['one_detected']['equals_option_off'])}; also blocked with 2 detected results: "
      f"{_yn(n['two_detected']['blocked'])} | NOISE OPTION NOT USED |")
    g = o["large_ensemble"]
    A(f"| Larger history ensemble (900x270) | One test | {g['before']} | Blocked: ensemble {g['one_test']['ensemble']} "
      f"({g['one_test']['n_scenarios']} scenarios), equals option-off run: {_yn(g['one_test']['equals_option_off'])}; also blocked with 2 tests: "
      f"{_yn(g['two_tests']['blocked'])} | LARGER ENSEMBLE OPTION NOT USED |")
    f = o["flow_soak"]
    A(f"| Flow may have flowed / Flow may ramp up | Back-to-back soak (no idle gap) | {f['before']} | Blocked on both flow switches: "
      f"flow answer equals stagnant option-off run: {_yn(f['flow_uncertain_on_soak']['equals_option_off'])}; no flow structures: "
      f"{_yn(not f['flow_uncertain_on_soak']['has_structures'])} | STAGNANT SOAK PROTOCOL: FLOW ANSWER BLOCKED |")
    r = o["ramp_falling"]
    A(f"| Flow may ramp up steadily | Falling results with idle gaps | {r['before']} | Not blocked: mixture still runs "
      f"(structures: {_yn(r['has_structures'])}); warning added in step 3: {_yn(r['message_in_step3'])} and export: "
      f"{_yn(r['message_in_export'])}; absent on short series: {_yn(r['warning_absent_on_short_series'])} | RAMP OPTION LIMIT |")
    b = o["batch_sealed"]
    A(f"| Batch exposure | Batch soak truth (no switch exists) | {b['before']} | {b['after']} | MODEL LIMIT |")
    A(f"| Sealed outer wall | Sealed outer wall truth (no switch exists) | Same as above: no sealed switch; default model ran. | "
      f"{b['after']} | MODEL LIMIT |")
    A("")
    A("Batch and sealed simulated coverage is from the saved `results/summary_matrix.json` (100 truths per scenario): "
      f"batch default {b['batch_default_cov90']:.2f}, all options {b['batch_all_options_cov90']:.2f}; sealed default "
      f"{b['sealed_default_cov90']:.2f}, all options {b['sealed_all_options_cov90']:.2f}.")
    A("")
    A("## Exact words of each message")
    A("")
    A("Each line below is one warning in step 3 and one `- WARNING: ...` line in the export.")
    A("")
    A("**Soak block (flow switches):**")
    A("")
    A(f"> {m['flow']}")
    A("")
    A("**Wall switch, 0.6 cm:**")
    A("")
    A(f"> {m['wall']}")
    A("")
    A("**Noise switch, one detected result:**")
    A("")
    A(f"> {m['noise_1']}")
    A("")
    A("**Noise switch, two detected results:**")
    A("")
    A(f"> {m['noise_2']}")
    A("")
    A("**Larger ensemble switch, one test:**")
    A("")
    A(f"> {m['large_1']}")
    A("")
    A("**Larger ensemble switch, two tests:**")
    A("")
    A(f"> {m['large_2']}")
    A("")
    A("**Ramp limit on falling data (warning only; the run still runs):**")
    A("")
    A(f"> {m['ramp_limit']}")
    A("")
    A("**General model limit (every run):**")
    A("")
    A(f"> {S.MODEL_LIMIT_LINE}")
    A("")
    A("## Export and live browser check")
    A("")
    A("The earlier live browser run used 2 back-to-back rows (`0 d / 72 h / 12.0 ug/L`, `3 d / 72 h / 6.0 ug/L`), wall "
      "0.6 cm, wall/noise/large/ramp switches on, budget 0 and forecast day 40. Step 3 showed all six option warnings "
      "together, including the soak block, wall, noise and larger-ensemble messages. The UI export was triggered "
      "and the returned Markdown contained the soak, wall, noise and larger-ensemble lines. Screenshots: "
      "`screenshots/option-messages-390.png` (390 px), `screenshots/option-messages-1280.png` (1280 px) and "
      "`screenshots/option-messages-export-1280.png` (export at 1280 px). The ramp-limit line was checked through "
      "the service/API and tests, not in those three pictures. Every run now also shows the general MODEL LIMIT "
      "line in step 3 and the export (checked through the service/API and tests).")
    A("")
    A("## Case details from this script")
    A("")
    A(f"- Wall 0.6 cm: blocked {_yn(w['far_off']['blocked'])}, message in step 3 {_yn(w['far_off']['message_in_step3'])}, "
      f"in export {_yn(w['far_off']['message_in_export'])}; thin 0.12 cm blocked {_yn(w['thin_far_off']['blocked'])}.")
    A(f"- Noise one result: blocked {_yn(n['one_detected']['blocked'])}, in step 3 {_yn(n['one_detected']['message_in_step3'])}, "
      f"in export {_yn(n['one_detected']['message_in_export'])}.")
    A(f"- Larger ensemble one test: blocked {_yn(g['one_test']['blocked'])}, in step 3 {_yn(g['one_test']['message_in_step3'])}, "
      f"in export {_yn(g['one_test']['message_in_export'])}; two tests blocked {_yn(g['two_tests']['blocked'])}.")
    A(f"- Flow on soak: blocked {_yn(f['flow_uncertain_on_soak']['blocked'])}, in step 3 "
      f"{_yn(f['flow_uncertain_on_soak']['message_in_step3'])}, in export {_yn(f['flow_uncertain_on_soak']['message_in_export'])}; "
      f"ramp switch on soak blocked {_yn(f['flow_ramp_on_soak']['blocked'])}.")
    A(f"- Ramp on falling gaps: flow blocked {_yn(r['flow_blocked'])}, structures {_yn(r['has_structures'])}, "
      f"in step 3 {_yn(r['message_in_step3'])}, in export {_yn(r['message_in_export'])}; "
      f"not in options_not_used {_yn(r['not_in_options_not_used'])}.")
    A(f"- Runtime: {o['runtime_s']} s.")
    A("")
    return "\n".join(L)


if __name__ == "__main__":
    run()
