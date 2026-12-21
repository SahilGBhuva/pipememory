"""Case files: save one readable JSON file, reopen it with the same numbers, refuse damage."""
from __future__ import annotations

import copy
import json
import re
from functools import lru_cache
from html import unescape
from pathlib import Path

from fastapi.testclient import TestClient

import app as A
from webapp import report as RPT
from webapp import selfcheck as SC
from webapp import service as S

ROOT = Path(__file__).resolve().parents[1]
client = TestClient(A.app)

ROWS = [
    dict(t_start=0, tau=3, value=12.5, dl=0.5, sampled=True, source="user"),
    dict(t_start=4, tau=1, value=6.0, dl=0.5, sampled=True, source="user"),
    dict(t_start=6, tau=1, value=None, dl=None, sampled=False, source="user"),
    dict(t_start=8, tau=3, value=9.0, dl=0.5, sampled=True, source="user"),
]


def _custom_request(**overrides):
    body = dict(
        observations=copy.deepcopy(ROWS), budget=3, objective="qoi_var", threshold=5,
        units="ug/L", material="HDPE", inner_radius_cm=1.028, wall_cm=0.308,
        forecast_day=57, forecast_stagnation_hours=72, flush_log_confirmed=True,
        wall_uncertain=False, adaptive_sigma=True, large_ensemble=False,
        flow_uncertain=False, flow_ramp=False, slow_path=False,
    )
    body.update(overrides)
    return body


def _parts(body):
    inputs = {k: body[k] for k in (
        "units", "material", "inner_radius_cm", "wall_cm", "forecast_day",
        "forecast_stagnation_hours", "budget", "objective", "threshold", "observations",
    )}
    options = {k: body[k] for k in (
        "flush_log_confirmed", "wall_uncertain", "adaptive_sigma", "large_ensemble",
        "flow_uncertain", "flow_ramp", "slow_path",
    )}
    return inputs, options


def _close(a, b, tol=1e-3):
    return abs(a - b) <= tol * max(abs(a), abs(b), 1e-12)


@lru_cache(maxsize=1)
def _saved_custom_case():
    body = _custom_request()
    analyzed = client.post("/api/custom/analyze", json=body)
    assert analyzed.status_code == 200, analyzed.text
    inputs, options = _parts(body)
    saved = client.post("/api/case/save", json=dict(
        scenario="custom", inputs=inputs, options=options, results=analyzed.json(),
    ))
    assert saved.status_code == 200, saved.text
    return saved.json()


def test_saved_case_is_one_readable_file_with_all_parts():
    saved = _saved_custom_case()
    assert saved["filename"] == "pipememory-custom-case.json"
    text = saved["text"]
    assert text.endswith("\n") and len(text.encode("utf-8")) < 20_000
    assert text.replace("\n", "").isprintable()  # plain printable text, no binary
    data = json.loads(text)
    assert data["format"] == "pipememory-case" and data["format_version"] == 1
    assert data["scenario"] == "custom"
    assert data["version"] == S.APP_VERSION
    assert data["build"] == SC.build_commit()
    assert data["inputs"]["inner_radius_cm"] == 1.028 and data["inputs"]["wall_cm"] == 0.308
    assert data["inputs"]["forecast_day"] == 57 and data["inputs"]["forecast_stagnation_hours"] == 72
    assert len(data["inputs"]["observations"]) == 4
    assert data["inputs"]["observations"][2]["sampled"] is False
    assert data["inputs"]["observations"][2]["value"] is None
    assert data["options"]["adaptive_sigma"] is True
    assert data["options"]["large_ensemble"] is False
    assert data["options"]["flush_log_confirmed"] is True
    assert set(data["results"]) >= {"qoi", "plan", "diagnostics"}
    assert 0 < data["results"]["qoi"]["quantiles"]["q50"] < 100


def test_saved_case_reopens_with_same_numbers_inside_0_1_percent():
    saved = _saved_custom_case()
    data = json.loads(saved["text"])
    opened = client.post("/api/case/open", json={"text": saved["text"]})
    assert opened.status_code == 200, opened.text
    out = opened.json()
    assert out["scenario"] == "custom" and out["version"] == S.APP_VERSION
    assert out["build_note"] is None
    # The inputs and every option come back exactly.
    assert out["inputs"] == data["inputs"]
    assert out["options"] == data["options"]
    assert out["options"]["adaptive_sigma"] is True
    # The forecast numbers and plan numbers agree inside 0.1%.
    saved_q = data["results"]["qoi"]["quantiles"]
    live_q = out["results"]["qoi"]["quantiles"]
    for key in ("q05", "q25", "q50", "q75", "q95"):
        assert _close(saved_q[key], live_q[key]), (key, saved_q[key], live_q[key])
    assert _close(data["results"]["qoi"]["p_exceed"], out["results"]["qoi"]["p_exceed"])
    saved_plan, live_plan = data["results"]["plan"], out["results"]["plan"]
    assert len(saved_plan) == len(live_plan) == 3
    for sp, lp in zip(saved_plan, live_plan):
        assert sp["rank"] == lp["rank"]
        assert sp["t_start"] == lp["t_start"] and sp["tau"] == lp["tau"]
        assert _close(sp["reduction"], lp["reduction"])
        assert _close(sp["eig_bits"], lp["eig_bits"])
    assert out["results"]["qoi"]["quantiles"] == saved_q


def test_different_build_with_same_numbers_shows_no_build_line():
    saved = _saved_custom_case()
    data = json.loads(saved["text"])
    current = SC.build_commit()
    data["build"] = "other99" if current != "other99" else "build00"
    out = client.post("/api/case/open", json={"text": json.dumps(data)})
    assert out.status_code == 200, out.text
    body = out.json()
    assert body["saved_build"] == data["build"] and body["opened_build"] == current
    assert body["build_note"] is None
    assert body["results"]["qoi"]["quantiles"] == data["results"]["qoi"]["quantiles"]


def test_saved_quantile_changed_by_2_percent_shows_one_line_with_q50_and_difference():
    path = ROOT / "results" / "lab-a-to-lab-b-custom-case.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    quantiles = data["results"]["qoi"]["quantiles"]
    original_q50 = quantiles["q50"]
    quantiles["q50"] = round(original_q50 / 1.02, 6)
    out = client.post("/api/case/open", json={"text": json.dumps(data)})
    assert out.status_code == 200, out.text
    body = out.json()
    current = SC.build_commit()
    assert body["build_note"] == (
        f"Made with build {data['build']}; opened with build {current}. "
        "The q50 is 2.0% higher on this build.")
    assert "\n" not in body["build_note"]
    assert body["results"]["qoi"]["quantiles"]["q50"] == original_q50


def test_damaged_file_is_refused_and_shows_no_build_line():
    saved = _saved_custom_case()
    text = saved["text"]
    bad = client.post("/api/case/open", json={"text": text[: len(text) // 2]})
    assert bad.status_code == 422
    body = bad.json()
    assert set(body) == {"detail"} and "build_note" not in body
    assert "damaged" in body["detail"] and "JSON" in body["detail"]

    data = json.loads(text)
    data["build"] = "other99"
    data["inputs"]["inner_radius_cm"] = 9
    bad = client.post("/api/case/open", json={"text": json.dumps(data)})
    assert bad.status_code == 422
    body = bad.json()
    assert set(body) == {"detail"} and "build_note" not in body
    detail = body["detail"]
    assert "inputs.inner_radius_cm" in detail and "0.3" in detail and "3 cm" in detail


def test_damaged_or_out_of_range_file_is_refused_with_field_and_range():
    saved = _saved_custom_case()
    text = saved["text"]

    bad = client.post("/api/case/open", json={"text": "{not json"})
    assert bad.status_code == 422
    assert "damaged" in bad.json()["detail"] and "JSON" in bad.json()["detail"]

    data = json.loads(text)
    data["inputs"]["inner_radius_cm"] = 9
    bad = client.post("/api/case/open", json={"text": json.dumps(data)})
    assert bad.status_code == 422
    detail = bad.json()["detail"]
    assert "inputs.inner_radius_cm" in detail and "0.3" in detail and "3 cm" in detail

    data = json.loads(text)
    data["inputs"]["forecast_stagnation_hours"] = 0
    bad = client.post("/api/case/open", json={"text": json.dumps(data)})
    assert bad.status_code == 422
    detail = bad.json()["detail"]
    assert "inputs.forecast_stagnation_hours" in detail and "1 to 2000" in detail

    data = json.loads(text)
    del data["options"]["large_ensemble"]
    bad = client.post("/api/case/open", json={"text": json.dumps(data)})
    assert bad.status_code == 422
    detail = bad.json()["detail"]
    assert "options.large_ensemble" in detail and "true or false" in detail

    data = json.loads(text)
    data["inputs"]["observations"][0]["value"] = 1e9
    bad = client.post("/api/case/open", json={"text": json.dumps(data)})
    assert bad.status_code == 422
    detail = bad.json()["detail"]
    assert "inputs.observations[0].value" in detail and "1.79e+06" in detail and "µg/L" in detail

    data = json.loads(text)
    data["format"] = "something-else"
    bad = client.post("/api/case/open", json={"text": json.dumps(data)})
    assert bad.status_code == 422
    assert "format" in bad.json()["detail"] and "pipememory-case" in bad.json()["detail"]


def test_saved_example_file_reopens_inside_0_1_percent_on_this_build():
    path = ROOT / "results" / "lab-a-to-lab-b-custom-case.json"
    text = path.read_text(encoding="utf-8")
    data = json.loads(text)
    assert data["format"] == "pipememory-case" and data["format_version"] == 1
    assert data["scenario"] == "custom"
    assert data["version"] == S.APP_VERSION
    opened = client.post("/api/case/open", json={"text": text})
    assert opened.status_code == 200, opened.text
    out = opened.json()
    current = SC.build_commit()
    assert out["saved_build"] == data["build"] and out["opened_build"] == current
    assert out["build_note"] is None
    assert out["inputs"] == data["inputs"]
    assert out["options"] == data["options"]
    saved_q = data["results"]["qoi"]["quantiles"]
    live_q = out["results"]["qoi"]["quantiles"]
    for key in ("q05", "q25", "q50", "q75", "q95"):
        assert _close(saved_q[key], live_q[key]), (key, saved_q[key], live_q[key])
    assert _close(data["results"]["qoi"]["p_exceed"], out["results"]["qoi"]["p_exceed"])
    saved_plan, live_plan = data["results"]["plan"], out["results"]["plan"]
    assert len(saved_plan) == len(live_plan) == 3
    for sp, lp in zip(saved_plan, live_plan):
        assert sp["rank"] == lp["rank"]
        assert sp["t_start"] == lp["t_start"] and sp["tau"] == lp["tau"]
        assert _close(sp["reduction"], lp["reduction"])
        assert _close(sp["eig_bits"], lp["eig_bits"])


def _report_text(page: str) -> str:
    body = page.split("<body", 1)[1].split("</body>", 1)[0]
    body = re.sub(r"<script.*?</script>", " ", body, flags=re.S)
    body = re.sub(r"<[^>]+>", " ", body)
    return re.sub(r"\s+", " ", unescape(body)).strip()


def test_report_for_opened_case_uses_rerun_numbers_and_names_both_builds():
    path = ROOT / "results" / "lab-a-to-lab-b-custom-case.json"
    raw = path.read_text(encoding="utf-8")
    data = json.loads(raw)
    opened = client.post("/api/case/open", json={"text": raw})
    assert opened.status_code == 200, opened.text
    out = opened.json()
    r = out["results"]
    current = SC.build_commit()
    resp = client.post("/api/report", json={"state": r, "case_build": out["saved_build"],
                                             "case_note": out["build_note"]})
    assert resp.status_code == 200 and resp.headers["content-type"].startswith("text/html")
    text = _report_text(resp.text)
    # The opened case carries its inputs, scenario, quantiles, p_exceed, detection limit and full plan.
    assert "Custom investigation" in text
    assert "Inner radius 1.028 cm" in text and "Wall thickness 0.308 cm" in text
    assert "Options on" in text
    for key in ("q05", "q25", "q50", "q75", "q95"):
        assert f"{RPT._plain_num(r['qoi']['quantiles'][key])} µg/L" in text
    assert f"Chance of exceeding {RPT._report_num(r['qoi']['threshold'])} µg/L (p_exceed)" in text
    assert RPT._report_detection_limit(r) in text
    assert len(r["plan"]) == 3 and resp.text.count("<li data-rank=") == len(r["plan"])
    for p in r["plan"]:
        assert f"Day {RPT._report_num(p['t_start'])}:" in text
        assert RPT._report_duration(p["tau"]) in text
    for warning in RPT._report_warnings(r):
        assert warning in text
    # The foot names the build that made the case file and the build that reran and printed it.
    assert f"PIPEMEMORY version {S.APP_VERSION}" in text
    assert f"Made with build {current}" in text
    assert f"Case file made with build {data['build']}" in text
    assert f"opened and forecast rerun with build {current}" in text
    # A saved-to-reopened difference line is carried onto the report when present.
    note = f"Made with build {data['build']}; opened with build {current}. The q50 is 2.0% higher on this build."
    resp2 = client.post("/api/report", json={"state": r, "case_build": out["saved_build"], "case_note": note})
    assert resp2.status_code == 200
    text2 = _report_text(resp2.text)
    assert "Opened case check:" in text2 and note in text2


def _open_results(text: str) -> dict:
    opened = client.post("/api/case/open", json={"text": text})
    assert opened.status_code == 200, opened.text
    return opened.json()["results"]


def _diff_labels(page: str) -> list[str]:
    return [unescape(re.sub(r"<[^>]+>", "", m)).strip()
            for m in re.findall(r'<tr class="diff"[^>]*><th>(.*?)</th>', page, re.S)]


def test_compare_two_good_cases_side_by_side_shows_every_field_and_marks_differences():
    saved_a = _saved_custom_case()
    data_b = json.loads(saved_a["text"])
    data_b["inputs"]["forecast_day"] = 60
    data_b["inputs"]["budget"] = 2
    data_b["inputs"]["threshold"] = 6
    data_b["inputs"]["observations"][0]["value"] = 13.5
    text_b = json.dumps(data_b)
    text_a = saved_a["text"]
    resp = client.post("/api/compare", json={
        "a": {"name": "north-line.json", "text": text_a},
        "b": {"name": "south-line.json", "text": text_b},
    })
    assert resp.status_code == 200 and resp.headers["content-type"].startswith("text/html")
    page = resp.text
    text = _report_text(page)
    ra, rb = _open_results(text_a), _open_results(text_b)
    current = SC.build_commit()

    # Both files, scenarios, builds and day/wait rows are shown for each case.
    for needle in ("north-line.json", "south-line.json", "Case A", "Case B", "Custom investigation",
                   "Test days", "Sample wait", "Forecast day", "Detection limit", "p_exceed"):
        assert needle in text, needle
    assert "Sample wait" in text  # one shared row label, two value columns
    assert f"Day {RPT._report_num(data_b['inputs']['forecast_day'])}" in text
    assert RPT._report_duration(data_b["inputs"]["forecast_stagnation_hours"] / 24.0) in text
    assert f"build {saved_a['build']}" in text and f"build {current}" in text
    assert f"Case A made with build {saved_a['build']}" in text
    assert f"Case B made with build {data_b['build']}" in text

    # All five quantiles, p_exceed and detection limit match the rerun results for both cases.
    for r in (ra, rb):
        for key in ("q05", "q25", "q50", "q75", "q95"):
            assert f"{RPT._plain_num(r['qoi']['quantiles'][key])} µg/L" in text, key
        assert RPT._report_detection_limit(r) in text
        assert RPT._report_prob(r["qoi"]["p_exceed"]) + RPT._report_prob_note(r["qoi"]["p_exceed"]) in text
    assert "Chance of exceeding the threshold (p_exceed)" in text

    # Every warning is printed in full for both cases, never shortened or hidden.
    for r in (ra, rb):
        for w in RPT._report_warnings(r):
            assert w in text, w
    assert f"Case A warnings · north-line.json ({len(RPT._report_warnings(ra))})" in text
    assert f"Case B warnings · south-line.json ({len(RPT._report_warnings(rb))})" in text

    # Changed inputs are marked; unchanged inputs are not.
    labels = _diff_labels(page)
    for want in ("Forecast day", "Lab budget", "Threshold", "Measurements"):
        assert any(label.startswith(want) for label in labels), (want, labels)
    for same in ("Scenario", "Pipe", "Inner radius", "Wall thickness", "Units", "Test days",
                 "Sample wait", "Objective", "Options on", "Slow path"):
        assert not any(label.startswith(same) for label in labels), (same, labels)
    assert 'class="diff-mark">Differs</span>' in page
    assert '<tr class="diff"' in page

    # The difference line is computed from the rerun middle values, not from a label.
    qa, qb = ra["qoi"]["quantiles"]["q50"], rb["qoi"]["quantiles"]["q50"]
    pct = 100.0 * (qa - qb) / abs(qb)
    assert abs(pct) > RPT.CF.DIFF_TOL_PCT
    direction = "higher" if pct > 0 else "lower"
    expected = (f"A is {abs(pct):.3g}% {direction} in the middle than B. "
                f"That is more than the {RPT.CF.DIFF_TOL_PCT:g}% this app treats as a match.")
    assert f'id="difference-line">{expected}</p>' in page
    assert "@page" in page and "@media print" in page and "window.print()" in page


def test_compare_refuses_damaged_second_file_without_breaking_first():
    saved = _saved_custom_case()
    text_a = saved["text"]
    bad_b = text_a[: len(text_a) // 2]
    open_bad = client.post("/api/case/open", json={"text": bad_b})
    assert open_bad.status_code == 422
    refused_detail = open_bad.json()["detail"]
    resp = client.post("/api/compare", json={
        "a": {"name": "good-line.json", "text": text_a},
        "b": {"name": "broken-line.json", "text": bad_b},
    })
    assert resp.status_code == 200 and resp.headers["content-type"].startswith("text/html")
    page = resp.text
    text = _report_text(page)
    assert "Case B could not be opened. Case A is shown on its own." in text
    assert "good-line.json" in text and "broken-line.json" in text
    assert refused_detail in text and "damaged" in text and "JSON" in text
    ra = _open_results(text_a)
    for key in ("q05", "q25", "q50", "q75", "q95"):
        assert f"{RPT._plain_num(ra['qoi']['quantiles'][key])} µg/L" in text
    assert RPT._report_detection_limit(ra) in text
    for w in RPT._report_warnings(ra):
        assert w in text
    assert f"Case A made with build {saved['build']}" in text
    assert "Case B was refused" in text
    assert 'id="refusal-b"' in page and 'id="case-a-results"' in page

    # The reverse case: a damaged first file leaves the second case readable.
    rev = client.post("/api/compare", json={
        "a": {"name": "broken-line.json", "text": "{not json"},
        "b": {"name": "good-line.json", "text": text_a},
    })
    assert rev.status_code == 200
    rev_text = _report_text(rev.text)
    assert "Case A could not be opened. Case B is shown on its own." in rev_text
    assert "Case A was refused" in rev_text
    for key in ("q05", "q25", "q50", "q75", "q95"):
        assert f"{RPT._plain_num(ra['qoi']['quantiles'][key])} µg/L" in rev_text
    assert 'id="refusal-a"' in rev.text and 'id="case-b-results"' in rev.text


def test_compare_difference_line_comes_from_the_middle_numbers():
    def fake(q50, mode="custom", units="ug/L"):
        return {"mode": mode, "units": units, "qoi": {"quantiles": {"q50": q50}}}

    assert RPT.compare_difference_line(fake(112.0), fake(100.0)) == (
        "A is 12% higher in the middle than B. That is more than the 0.1% this app treats as a match.")
    assert RPT.compare_difference_line(fake(88.0), fake(100.0)) == (
        "A is 12% lower in the middle than B. That is more than the 0.1% this app treats as a match.")
    assert RPT.compare_difference_line(fake(100.05), fake(100.0)) == (
        "A and B match in the middle within the 0.1% this app treats as a match.")
    assert RPT.compare_difference_line(fake(100.2), fake(100.0)) == (
        "A is 0.2% higher in the middle than B. That is more than the 0.1% this app treats as a match.")
    other = RPT.compare_difference_line(fake(112.0, units="mg/L"), fake(100.0))
    assert "different units" in other and "higher in the middle" not in other
    other_mode = RPT.compare_difference_line(fake(112.0, mode="field"), fake(100.0))
    assert "different scenarios" in other_mode and "higher in the middle" not in other_mode

    # End to end: two real case files that differ by a known amount get a line that matches their numbers.
    saved = _saved_custom_case()
    data = json.loads(saved["text"])
    data["inputs"]["forecast_day"] = 60
    data["inputs"]["observations"][0]["value"] = 13.5
    resp = client.post("/api/compare", json={
        "a": {"name": "a.json", "text": saved["text"]},
        "b": {"name": "b.json", "text": json.dumps(data)},
    })
    assert resp.status_code == 200
    ra, rb = _open_results(saved["text"]), _open_results(json.dumps(data))
    qa, qb = ra["qoi"]["quantiles"]["q50"], rb["qoi"]["quantiles"]["q50"]
    pct = 100.0 * (qa - qb) / abs(qb)
    assert abs(pct) > RPT.CF.DIFF_TOL_PCT
    direction = "higher" if pct > 0 else "lower"
    line = (f"A is {abs(pct):.3g}% {direction} in the middle than B. "
            f"That is more than the {RPT.CF.DIFF_TOL_PCT:g}% this app treats as a match.")
    assert f'id="difference-line">{line}</p>' in resp.text
    assert line in _report_text(resp.text)

    # Two identical cases match in the middle.
    same = client.post("/api/compare", json={
        "a": {"name": "a.json", "text": saved["text"]},
        "b": {"name": "b.json", "text": saved["text"]},
    })
    same_text = _report_text(same.text)
    assert "A and B match in the middle within the 0.1% this app treats as a match." in same_text
    assert not _diff_labels(same.text)


def test_epa_missing_p_exceed_states_why_in_report_and_compare():
    analyzed = client.post("/api/epa/analyze", json={"sheet": "Fig2a", "observed_days": [0, 1, 2, 3], "budget": 0})
    assert analyzed.status_code == 200, analyzed.text
    r = analyzed.json()
    assert r["qoi"].get("p_exceed") is None
    rep = client.post("/api/report", json={"state": r})
    assert rep.status_code == 200
    rep_text = _report_text(rep.text)
    assert "Not provided in this result." in rep_text
    assert RPT.P_EXCEED_MISSING_REASON in rep_text
    saved_epa = client.post("/api/case/save", json={
        "scenario": "epa",
        "inputs": {"sheet": "Fig2a", "observed_days": [0, 1, 2, 3], "budget": 0},
        "options": {"reveal_target": False, "show_holdout": False, "slow_path": False},
        "results": r,
    })
    assert saved_epa.status_code == 200, saved_epa.text
    compared = client.post("/api/compare", json={
        "a": {"name": "epa-line.json", "text": saved_epa.json()["text"]},
        "b": {"name": "custom-line.json", "text": _saved_custom_case()["text"]},
    })
    assert compared.status_code == 200
    comp_text = _report_text(compared.text)
    assert "Not provided in this result." in comp_text
    assert RPT.P_EXCEED_MISSING_REASON in comp_text
    assert "EPA lab evidence" in comp_text and "Custom investigation" in comp_text
    assert "different units or different scenarios" in comp_text
    assert "No threshold in this mode" in comp_text


def test_header_controls_and_open_is_atomic_in_static_files():
    html = (ROOT / "web" / "app.html").read_text(encoding="utf-8")
    js = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")
    for needle in ('id="btn-save-case"', 'id="btn-compare"', 'id="btn-report"', 'id="btn-open-case"',
                   'id="case-file"', 'id="case-save-dlg"', 'id="case-filename"', 'id="case-note"',
                   'id="compare-dlg"', 'id="compare-form"', 'id="compare-file-a"', 'id="compare-file-b"',
                   'id="compare-msg"'):
        assert needle in html
    assert 'api("/api/case/save"' in js and 'api("/api/case/open"' in js
    assert "await api(\"/api/case/open\", { text })" in js
    # State changes only after the whole file was validated and rerun.
    assert js.index("await api(\"/api/case/open\", { text })") < js.index("await applyOpenedCase(opened)")
    assert 'caseNote(c.build_note || "", false)' in js
    assert "caseNote(msg, true)" in js
    assert 'download(new Blob([res.text]' in js
    assert "State (.json)" in html  # existing export stays
    # Compare sits beside Save case, asks for two files, and uses the compare endpoint.
    assert html.index('id="btn-save-case"') < html.index('id="btn-compare"') < html.index('id="btn-report"')
    assert 'id="btn-compare"' in html and ">Compare</button>" in html
    assert '/api/compare' in js and 'compare-file-a' in js and 'compare-file-b' in js
    assert 'window.open(' in js and 'Comparison opened' in js
    assert 'compare-dlg' in js and 'openCompareDialog' in js
