"""API-level acceptance tests for the PIPEMEMORY web app (FastAPI, app.py + webapp/service.py)."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from pathlib import Path

from app import app
from webapp import selfcheck as SC
from webapp import service as S

ROOT = Path(__file__).resolve().parents[1]

STRAT_KEYS = {"optimizer", "conventional", "uniform", "random", "max_variance", "max_conc"}
EPA_FRAMES_REQ = dict(sheet="Fig2a", D_cm2_s=2.35e-9, K=26.0, C_exp=272.0, T_exp_days=14.0)
FIELD_FRAMES_REQ = dict(D_cm2_s=2.3e-9, K=24.0, C_exp=1500.0, T_exp_days=21.0)


@pytest.fixture(scope="module")
def client():
    return TestClient(app)


@pytest.fixture(scope="module")
def meta(client):
    r = client.get("/api/meta")
    assert r.status_code == 200
    return r.json()


@pytest.fixture(scope="module")
def epa(client):
    r = client.post("/api/epa/analyze", json={})
    assert r.status_code == 200, r.text
    return r.json()


@pytest.fixture(scope="module")
def epa_repeat(client):
    return client.post("/api/epa/analyze", json={}).json()


@pytest.fixture(scope="module")
def epa_updated(client, epa):
    first = epa["plan"][0]["day"]
    r = client.post("/api/epa/analyze", json={"observed_days": epa["observed_days"] + [first]})
    assert r.status_code == 200, r.text
    return r.json()


@pytest.fixture(scope="module")
def field(client):
    r = client.post("/api/field/analyze", json={})
    assert r.status_code == 200, r.text
    return r.json()


@pytest.fixture(scope="module")
def benchmark(client):
    r = client.get("/api/epa/benchmark", params={"budget": 2})
    assert r.status_code == 200, r.text
    return r.json()


def _width(a):
    return a["qoi"]["quantiles"]["q95"] / a["qoi"]["quantiles"]["q05"]


# 1 ------------------------------------------------------------------ meta
def test_meta(meta):
    assert len(meta["epa_cases"]) == 4
    assert any("not certify" in x.lower() for x in meta["limitations"])
    obs = meta["field_default_observations"]
    assert obs and all(o["source"] == "simulated" for o in obs)


# 2 ------------------------------------------------------------ EPA analyze
def test_epa_default_plan_and_candidates(epa):
    assert epa["observed_days"] == [0, 1, 2, 3]
    assert len(epa["plan"]) == epa["budget"] == 3
    days = set(epa["days"])
    planned = [p["day"] for p in epa["plan"]]
    assert len(set(planned)) == 3
    for d in planned:
        assert d in days and d not in epa["observed_days"] and d != 27
    assert 27 not in [c["day"] for c in epa["candidates"]]
    assert not set(epa["observed_days"]) & {c["day"] for c in epa["candidates"]}


def test_epa_bands_ordered(epa):
    b = epa["bands"]
    assert len(b["q50"]) == len(epa["days"])
    for lo, mid, hi in zip(b["q05"], b["q50"], b["q95"]):
        assert lo <= mid <= hi
    q = epa["qoi"]["quantiles"]
    assert q["q05"] <= q["q50"] <= q["q95"]


def test_epa_target_hidden_unless_revealed(client, epa):
    assert epa["qoi"]["measured"] is None
    assert all(p["role"] != "target" or p["day"] == 27 for p in epa["points"])
    r = client.post("/api/epa/analyze", json={"reveal_target": True}).json()
    assert r["qoi"]["measured"] is not None and r["qoi"]["measured"] > 0


def test_epa_no_mismatch_and_nonidentifiable(epa):
    assert epa["diagnostics"]["mismatch"] is False
    h = epa["histories"]
    assert len(h) >= 2
    assert len({x["T_exp_days"] for x in h}) >= 2


def test_epa_strategies_same_budget_optimizer_best(epa):
    s = {x["key"]: x for x in epa["strategies"]}
    assert set(s) == STRAT_KEYS
    for x in s.values():
        assert len(x["days"]) == 3
        assert 27 not in x["days"] and not set(x["days"]) & set(epa["observed_days"])
    opt = s["optimizer"]["expected_var"]
    for k, x in s.items():
        if k != "optimizer":
            assert opt <= x["expected_var"] + 1e-9, f"optimizer worse than {k}"


# 3 ----------------------------------------------------------- adaptive update
def test_epa_adaptive_update(epa, epa_updated):
    first = epa["plan"][0]["day"]
    assert first in epa_updated["observed_days"]
    assert first not in [c["day"] for c in epa_updated["candidates"]]
    assert first not in [p["day"] for p in epa_updated["plan"]]
    # weights changed: posterior forecast differs and is not wider
    assert epa_updated["qoi"]["quantiles"] != epa["qoi"]["quantiles"]
    assert _width(epa_updated) <= _width(epa) * 1.05


# 4 -------------------------------------------------------------- budget
def test_budget_zero_and_one(client):
    r0 = client.post("/api/epa/analyze", json={"budget": 0})
    assert r0.status_code == 200 and r0.json()["plan"] == []
    r1 = client.post("/api/epa/analyze", json={"budget": 1})
    assert r1.status_code == 200 and len(r1.json()["plan"]) == 1


# 5 -------------------------------------------------------- invalid -> 422
@pytest.mark.parametrize("body", [
    {"sheet": "NoSuchSheet"},
    {"observed_days": [0, 1, 27]},
    {"observed_days": [0, 1, 999]},
    {"budget": 11},
    {"budget": -1},
    {"observed_days": []},
])
def test_epa_invalid_inputs(client, body):
    assert client.post("/api/epa/analyze", json=body).status_code == 422


# 6 -------------------------------------------------------- reproducibility
def test_epa_reproducible(epa, epa_repeat):
    assert epa["plan"] == epa_repeat["plan"]
    assert epa["qoi"]["quantiles"] == epa_repeat["qoi"]["quantiles"]
    assert epa["bands"] == epa_repeat["bands"]


# 7 -------------------------------------------------------- field analyze
def test_field_default(field):
    assert "SIMULATED" in field["kind"]
    assert len(field["plan"]) == 3
    now = field["now"]
    iv = sorted((p["t_start"], p["t_start"] + p["tau"]) for p in field["plan"])
    for a, _ in iv:
        assert a >= now - 1e-9
    for (a0, b0), (a1, b1) in zip(iv, iv[1:]):
        assert b0 <= a1 + 1e-9, "planned tests overlap in time"
    p = field["qoi"]["p_exceed"]
    assert 0.0 <= p <= 1.0
    s = {x["key"]: x for x in field["strategies"]}
    assert set(s) == STRAT_KEYS
    assert all(len(x["tests"]) == 3 for x in s.values())
    b = field["bands"]
    assert all(lo <= m <= hi for lo, m, hi in zip(b["q05"], b["q50"], b["q95"]))


def test_field_nondetect_not_zero(client, meta):
    obs = [dict(o) for o in meta["field_default_observations"]]
    obs[0]["value"] = None  # non-detect
    r = client.post("/api/field/analyze", json={"observations": obs, "budget": 1})
    assert r.status_code == 200, r.text
    got = r.json()["observations"]
    assert got[0]["value"] is None  # kept as censored, not coerced to 0
    assert got[0]["dl"] > 0
    assert 0.0 <= r.json()["qoi"]["p_exceed"] <= 1.0


@pytest.mark.parametrize("body", [
    {"observations": [{"t_start": 0, "tau": 1, "value": -1.0}]},
    {"observations": [{"t_start": 0, "tau": 0, "value": 1.0}]},
    {"objective": "foo"},
])
def test_field_invalid_inputs(client, body):
    assert client.post("/api/field/analyze", json=body).status_code == 422


def test_field_sample_wait_input_outputs_and_warning(client, field):
    label = S.SAMPLE_WAIT_LABEL
    assert field["forecast_stagnation_hours"] == 72
    assert field["qoi"]["tau"] == 3 and field["qoi"]["stagnation_hours"] == 72
    assert label in field["qoi"]["label"]
    assert field["answer_rests_on"]["forecast_line"] == (
        "Median 3.58 ug/L, 90% range 2.21–6.26 ug/L "
        "(day-57 forecast; How long the water stands before you take the sample: 72 hours; simulated).")
    r = client.post("/api/field/analyze", json={"budget": 0, "forecast_stagnation_hours": 336})
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["forecast_stagnation_hours"] == 336
    assert j["qoi"]["tau"] == 14 and j["qoi"]["stagnation_hours"] == 336
    warn = ("The model was checked up to 2000 hours of standing water. Past 168 hours the middle from one "
            "random sample can sit low; the middle across many samples is not low. Treat the range as the answer.")
    assert warn in j["diagnostics"]["warnings"]
    assert label in j["answer_rests_on"]["forecast_line"] and "336 hours" in j["answer_rests_on"]["forecast_line"]
    md = client.post("/api/export", json={"state": j}).text
    assert f"{label}: 336 hours." in md and warn in md
    page = client.post("/api/report", json={"state": j}).text
    assert label in page and "336 hours" in page and warn in page
    assert S.SAMPLE_WAIT_MODEL_LIMIT in md and S.SAMPLE_WAIT_MODEL_LIMIT in page
    default = client.post("/api/field/analyze", json={"budget": 0, "forecast_stagnation_hours": 168})
    assert default.status_code == 200 and default.json()["forecast_stagnation_hours"] == 168
    assert not any("Past 168 hours the middle from one random sample can sit low" in w for w in default.json()["diagnostics"]["warnings"])


@pytest.mark.parametrize("bad", [0, 2001, -1, 12.5, "abc", "", None, 10**9])
def test_field_sample_wait_refused(client, bad):
    detail = ("Invalid input. How long the water stands before you take the sample: "
              "must be a whole number of hours from 1 to 2000.")
    r = client.post("/api/field/analyze", json={"budget": 0, "forecast_stagnation_hours": bad})
    assert r.status_code == 422, (bad, r.text)
    assert r.json()["detail"] == detail
    with pytest.raises(ValueError, match="whole number of hours from 1 to 2000"):
        S.field_analyze(forecast_stagnation_hours=bad, budget=0)


# 8 ---------------------------------------------------------- field reveal
def test_field_reveal(client):
    r = client.post("/api/field/reveal", json={"t_start": 14, "tau": 3})
    assert r.status_code == 200
    j = r.json()
    assert j["source"] == "simulated"
    assert j["value"] is None or j["value"] >= 0
    assert client.post("/api/field/reveal", json={"t_start": 14, "tau": 0}).status_code == 422


# 9 ------------------------------------------------------------ frames
def _check_frames(j):
    assert j["frames"]
    assert "SIMULATED" in j["kind"]
    n = len(j["r_faces"]) - 1
    for f in j["frames"]:
        assert len(f["Cp"]) == n
        assert min(f["Cp"]) >= 0 and f["Cw"] >= 0
    assert j["max_rel_ledger_error"] < 1e-9


def test_epa_frames(client):
    r = client.post("/api/epa/frames", json=EPA_FRAMES_REQ)
    assert r.status_code == 200, r.text
    _check_frames(r.json())


def test_epa_frames_invalid(client):
    assert client.post("/api/epa/frames", json={**EPA_FRAMES_REQ, "sheet": "bad"}).status_code == 422
    assert client.post("/api/epa/frames", json={**EPA_FRAMES_REQ, "K": -1}).status_code == 422


def test_field_frames_rebound(client):
    r = client.post("/api/field/frames", json={**FIELD_FRAMES_REQ, "tests": [{"t_start": 30, "tau": 3}]})
    assert r.status_code == 200, r.text
    j = r.json()
    _check_frames(j)
    fr = j["frames"]
    st = [f for f in fr if f["phase"] == "stagnate"]
    assert len(st) >= 2
    i0 = fr.index(st[0])
    assert fr[i0 - 1]["phase"] == "flush"
    cw_after_flush = fr[i0 - 1]["Cw"]
    assert cw_after_flush == pytest.approx(0.0, abs=1e-12)
    assert st[-1]["Cw"] > cw_after_flush  # rebound from the wall reservoir
    assert all(b["Cw"] >= a["Cw"] - 1e-12 for a, b in zip(st, st[1:]))  # monotone during this stagnation


# 10 ---------------------------------------------------------- benchmark
def test_benchmark(benchmark):
    assert len(benchmark["rows"]) == 4 * 6
    assert {r["sheet"] for r in benchmark["rows"]} == {"Fig2a", "Fig2b", "Fig2c", "Fig2d"}
    assert {r["strategy"] for r in benchmark["rows"]} == STRAT_KEYS
    assert len(benchmark["pooled"]) == 6
    assert benchmark["caveat"]
    assert all(0.0 <= p["coverage90"] <= 1.0 for p in benchmark["pooled"])


def test_benchmark_invalid_budget(client):
    assert client.get("/api/epa/benchmark", params={"budget": 0}).status_code == 422


# 11 ------------------------------------------------------------ export
def test_export_epa(client, epa):
    r = client.post("/api/export", json={"state": epa})
    assert r.status_code == 200
    assert "not certify" in r.text.lower()
    assert "Recommended supplemental measurements" in r.text
    assert "markdown" in r.headers["content-type"]


def test_export_field(client, field):
    r = client.post("/api/export", json={"state": field})
    assert r.status_code == 200
    assert "not certify" in r.text.lower() and "SIMULATED" in r.text
    assert "How long the water stands before you take the sample: 72 hours." in r.text
    assert S.SAMPLE_WAIT_MODEL_LIMIT in r.text


# ------------------------------------------------------------ self check
def test_selfcheck_endpoint_cases_pass_and_fail_line(client):
    r = client.get("/api/selfcheck")
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["version"] == S.APP_VERSION
    assert data["pass_meaning"] == "A check passes when the answer is inside the expected range for this copy."
    assert data["all_passed"] is True
    assert data["build"] and (len(data["build"]) == 7 or data["build"] == "unknown")
    assert [x["key"] for x in data["results"]] == ["epa_fig2b", "custom_example", "plain_fd", "plain_fd_336"]
    by_key = {x["key"]: x for x in data["results"]}
    assert by_key["epa_fig2b"]["line"] == (
        "EPA Fig2b example: answer 2.370 mg/L, reference 2.370 mg/L "
        "(expected range 2.252–2.489 mg/L), PASS, gap +0.00%.")
    assert by_key["custom_example"]["line"] == (
        "Custom example: answer 4.259 µg/L, reference 4.259 µg/L "
        "(expected range 4.046–4.472 µg/L), PASS, gap +0.00%.")
    assert by_key["plain_fd"]["line"] == (
        "Plain finite-difference case (72-hour wait): answer 3.393 µg/L, reference 3.393 µg/L "
        "(expected range 3.359–3.427 µg/L), PASS, gap +0.01%.")
    assert by_key["plain_fd_336"]["line"] == (
        "Plain finite-difference case (336-hour wait): answer 3.499 µg/L, reference 3.499 µg/L "
        "(expected range 3.464–3.534 µg/L), PASS, gap +0.01%.")
    for x in data["results"]:
        assert x["passed"] is True and x["status"] == "PASS" and x["status"] in x["line"]
        assert x["expected_low"] <= x["answer"] <= x["expected_high"]
        assert x["reference"] == SC.REFERENCE_VALUES[x["key"]]["reference"]
    # A broken reference in a scratch copy produces a plain FAIL line and gap.
    bad = SC.evaluate_case("custom_example", 4.259, reference=6.0)
    assert bad["passed"] is False and bad["status"] == "FAIL"
    assert bad["line"] == (
        "Custom example: answer 4.259 µg/L, reference 6.000 µg/L "
        "(expected range 5.700–6.300 µg/L), FAIL, gap -29.02%.")
    assert data["fail_message"] == SC.fail_message(data["version"], data["build"])
    assert f"version {data['version']}" in data["fail_message"]
    assert f"build {data['build']}" in data["fail_message"]
    assert client.post("/api/selfcheck").status_code == 405


def test_selfcheck_build_id_and_fail_message(monkeypatch):
    monkeypatch.setenv("PIPEMEMORY_COMMIT", "ABCDEF1234567890")
    assert SC.build_commit() == "abcdef1"
    assert SC.fail_message("0.1", "abcdef1") == (
        "This copy may be broken. Send back the failing case line, "
        "version 0.1, build abcdef1, and a screenshot of this page.")


def test_selfcheck_build_commit_from_git_archive(tmp_path, monkeypatch):
    (tmp_path / ".git_archival.txt").write_text("node: ABCDEF1234567890ABCDEF1234567890ABCDEF12\n", encoding="utf-8")
    monkeypatch.setattr(SC, "REPO", tmp_path)
    monkeypatch.delenv("PIPEMEMORY_COMMIT", raising=False)
    monkeypatch.delenv("VERCEL_GIT_COMMIT_SHA", raising=False)
    assert SC.build_commit() == "abcdef1"
    (tmp_path / ".git_archival.txt").write_text("node: $Format:%H$\n", encoding="utf-8")
    assert SC.build_commit() == "unknown"


def test_selfcheck_page_header_link_and_no_side_effects(client):
    page = client.get("/selfcheck")
    assert page.status_code == 200 and page.headers["content-type"].startswith("text/html")
    assert "<title>Check this copy — PIPEMEMORY</title>" in page.text
    assert "A check passes when the answer is inside the expected range for this copy." in page.text
    assert "Check this copy" in page.text and "/js/selfcheck.js" in page.text
    app_html = client.get("/app").text
    assert 'id="btn-selfcheck" href="/selfcheck" target="_blank" rel="noopener">Check this copy</a>' in app_html
    landing = client.get("/").text
    assert 'href="/selfcheck" target="_blank" rel="noopener">Check this copy</a>' in landing
    js = (ROOT / "web" / "js" / "selfcheck.js").read_text(encoding="utf-8")
    assert "/api/selfcheck" in js and 'cache: "no-store"' in js
    assert "· build ${data.build}" in js
    assert "/api/report" not in js and "/api/export" not in js and "/api/custom" not in js
    for token in ("localStorage", "sessionStorage", "document.cookie", "history.", "pushState",
                  "replaceState", "location.", "window.location", "URL("):
        assert token not in js, token
    css = client.get("/css/selfcheck.css")
    assert css.status_code == 200
    assert client.get("/js/selfcheck.js").status_code == 200


def test_export_empty_state(client):
    assert client.post("/api/export", json={"state": {}}).status_code == 422


# 12 -------------------------------------------------------------- index
def test_index_html(client):
    r = client.get("/")
    assert r.status_code == 200
    assert "text/html" in r.headers["content-type"]
