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


def test_header_controls_and_open_is_atomic_in_static_files():
    html = (ROOT / "web" / "app.html").read_text(encoding="utf-8")
    js = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")
    for needle in ('id="btn-save-case"', 'id="btn-report"', 'id="btn-open-case"', 'id="case-file"',
                   'id="case-save-dlg"', 'id="case-filename"', 'id="case-note"'):
        assert needle in html
    assert 'api("/api/case/save"' in js and 'api("/api/case/open"' in js
    assert "await api(\"/api/case/open\", { text })" in js
    # State changes only after the whole file was validated and rerun.
    assert js.index("await api(\"/api/case/open\", { text })") < js.index("await applyOpenedCase(opened)")
    assert 'caseNote(c.build_note || "", false)' in js
    assert "caseNote(msg, true)" in js
    assert 'download(new Blob([res.text]' in js
    assert "State (.json)" in html  # existing export stays
