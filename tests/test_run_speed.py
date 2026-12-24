"""Run speed: stage timing setting, exact before output on 7/40/5,000 rows and the faster wait check."""
from __future__ import annotations

import copy
import hashlib
import json
import re
from pathlib import Path

import numpy as np
from fastapi.testclient import TestClient

import app as A
from webapp import casefile as CF
from webapp import report as RPT
from webapp import service as S

ROOT = Path(__file__).resolve().parents[1]
APP_JS = ROOT / "web" / "js" / "app.js"
CSS = ROOT / "web" / "css" / "app.css"
CHANGELOG = ROOT / "CHANGELOG.md"
client = TestClient(A.app)

# Output hashes captured from the code at commit 7fda340 (the run before this change); methods note
# and report HTML were recaptured for APP_VERSION 0.2, which only changes their version text.
# Key: result JSON without runtime_s/debug_timing; chart data; methods note; report HTML; wait check JSON.
BEFORE = {
    "7row": {
        "result": "44ced90baa0b42a853d9b75ef2c8bb5ddd3af37a030e1e3b8ce11bafa77b1cb1",
        "chart": "609dc4d8accf9ba547c7e3b85068610f9341be21346704a6c5f746bb8b7d8d1d",
        "note": "52c718e0c4e7c74a5d8338ff52a1a3ad81fa8f29bf5a9403b5f63cf3998e9bc9",
        "report": "ffeeb6521e8d9c57b987d1c05d5132cc683828210e4fcee0f33074c5530d4bd3",
        "wait": "062fda4ebdc086126b72015b74934675e8d7ddde7498b2e6ab470aa465c188d6",
    },
    "40row": {
        "result": "7f3fbf67bd08e64ad43164fe5c815be86e55b9fb94c46443173d6ad14cf2f722",
        "chart": "f9e898d18b9da0c901a2c5277aaaad689fc2d96cc8956779eca900745730681c",
        "note": "a42fc360de19b7cda50c764b7092ded291ac25099c938f4800bf5c0ef4086541",
        "report": "fd85776c962fc5108b0174b83b56151bebe68342767a475206661a8e98b79e02",
        "wait": "40ba8604b4628f1b3ad021f711b16aac6a4cd47c73a4cbe5f77b72d22a21526e",
    },
    "5000row": {
        "result": "c93054a0043e52e376cfb0ce3b29214cf705f9bd6b3664f57c6260e21d97f7a2",
        "chart": "62a3335254f72ef99b8d2ff96adc3061740a0d82646ae7d4c880d3fd5ceeeb12",
        "note": "e66a32e7980db138ede652748ed41c0fec168a7f152cc58dad52357b2086d606",
        "report": "d3af484f0885b3a437e7979ca6f29853eb38e3a9cd3ca50b6d5d2a6a0f1874c3",
        "wait": "9d22fd7dc7ecf9e5a8f1d05f5171f977a075548eb4e37c37167907fc9057894b",
    },
}
CHART_KEYS = ("display", "bands", "prior_bands", "obs_fit", "qoi", "marginals", "marginal_hists", "histories")
STAGE_RE = re.compile(
    r"^Stage times \(s\): data check \d+\.\d{3}; fit \d+\.\d{3}; forecasts \d+\.\d{3}; "
    r"strategies \d+\.\d{3}; chart data \d+\.\d{3}; writing the answer \d+\.\d{3}; total \d+\.\d{3}\.$")


def make_csv(rows: int) -> str:
    lines = ["day,value,stagnation_hours"]
    for i in range(rows):
        lines.append(f"{i * 0.05:.4f},{2.0 + (i % 17) * 0.03:.3f},1")
    return "\n".join(lines) + "\n"


def make_obs(rows: int) -> list[dict]:
    return [dict(t_start=float(i), tau=1.0, value=round(2.0 + (i % 17) * 0.03, 3), dl=0.5, sampled=True)
            for i in range(rows)]


def canon(value) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def run_case(obs, budget, qday, data_file, note_kwargs, wait_budget):
    res = S.field_analyze(copy.deepcopy(obs), budget=budget, objective="qoi_var", threshold=5.0,
                          geometry="HDPE A 3/4in", forecast_stagnation_hours=72, forecast_day=qday)
    clean = {k: v for k, v in res.items() if k not in ("runtime_s", "debug_timing")}
    chart = {k: res[k] for k in CHART_KEYS}
    note = S.methods_note_text(res, data_file=data_file, **note_kwargs)
    report = RPT.print_report_html(res, generated="2026-12-23", build="abc1234", data_file=data_file,
                                   **note_kwargs)
    wait_inputs = dict(observations=copy.deepcopy(obs), geometry="HDPE A 3/4in", budget=wait_budget,
                       objective="qoi_var", threshold=5.0, forecast_stagnation_hours=72, forecast_day=qday)
    wait = CF.sample_wait_check("field", wait_inputs, {"flush_log_ok": False, "slow_path": False})
    return dict(result=res, result_sha=sha(canon(clean)), chart_sha=sha(canon(chart)),
                note_sha=sha(note), report_sha=sha(report), wait=wait, wait_sha=sha(canon(wait)))


NUM_RE = re.compile(r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?")


def _assert_text_close(expected: str, actual: str, path: str = "") -> None:
    exp_parts = re.split(r"(" + NUM_RE.pattern + r")", expected)
    act_parts = re.split(r"(" + NUM_RE.pattern + r")", actual)
    if len(exp_parts) != len(act_parts):
        raise AssertionError(f"{path}: text structure changed")
    for a, b in zip(exp_parts, act_parts):
        if NUM_RE.fullmatch(a) and NUM_RE.fullmatch(b):
            fa, fb = float(a), float(b)
            if abs(fa - fb) > 1e-9 * max(1.0, abs(fa)):
                raise AssertionError(f"{path}: number changed: expected {a}, got {b}")
        elif a != b:
            raise AssertionError(f"{path}: text changed: expected {a!r}, got {b!r}")


def _assert_close(expected, actual, path: str = "") -> None:
    if isinstance(expected, bool) or isinstance(actual, bool):
        if expected != actual:
            raise AssertionError(f"{path}: expected {expected!r}, got {actual!r}")
        return
    if isinstance(expected, (int, float)) and isinstance(actual, (int, float)):
        if abs(expected - actual) > 1e-9 * max(1.0, abs(expected)):
            raise AssertionError(f"{path}: expected {expected}, got {actual}")
        return
    if isinstance(expected, str) and isinstance(actual, str):
        _assert_text_close(expected, actual, path)
        return
    if isinstance(expected, dict) and isinstance(actual, dict):
        if set(expected) != set(actual):
            raise AssertionError(f"{path}: keys changed: expected {sorted(expected)}, got {sorted(actual)}")
        for key in expected:
            _assert_close(expected[key], actual[key], f"{path}.{key}" if path else str(key))
        return
    if isinstance(expected, list) and isinstance(actual, list):
        if len(expected) != len(actual):
            raise AssertionError(f"{path}: length changed: expected {len(expected)}, got {len(actual)}")
        for i, (a, b) in enumerate(zip(expected, actual)):
            _assert_close(a, b, f"{path}[{i}]")
        return
    if expected != actual:
        raise AssertionError(f"{path}: expected {expected!r}, got {actual!r}")


def test_three_cases_match_before_output_word_for_word(monkeypatch):
    monkeypatch.delenv(S.DEBUG_TIMING_ENV, raising=False)
    cases = [
        ("7row", make_obs(7), 3, 57.0, "lab-7.csv", {}, 3),
        ("40row", make_obs(40), 3, 57.0, "lab-40.csv", {}, 0),
    ]
    d5 = S.parse_field_csv(make_csv(5000))
    cases.append(("5000row", d5["observations"], 3, 256.0, "lab-5000.csv",
                  dict(rows_read=5000, read_seconds=0.8, rows_in_file=5000, truncated=False), 3))
    expected_n = {"7row": 7, "40row": 40, "5000row": 5000}
    expected_q = {
        "7row": dict(q05=1.147, q25=1.285, q50=1.312, q75=1.313, q95=1.465),
        "40row": dict(q05=2.259, q25=3.315, q50=3.316, q75=3.317, q95=3.317),
        "5000row": dict(q05=45.54, q25=45.59, q50=45.65, q75=45.65, q95=45.66),
    }
    GOLDEN = json.loads((ROOT / "tests" / "golden_run_speed.json").read_text(encoding="utf-8"))
    for name, obs, budget, qday, dfile, nkw, wb in cases:
        got = run_case(obs, budget, qday, dfile, nkw, wb)
        before = GOLDEN[name]
        res = got["result"]
        clean = {k: v for k, v in res.items() if k not in ("runtime_s", "debug_timing")}
        chart = {k: res[k] for k in CHART_KEYS}
        note = S.methods_note_text(res, data_file=dfile, **nkw)
        report = RPT.print_report_html(res, generated="2026-12-23", build="abc1234", data_file=dfile, **nkw)
        wait = got["wait"]
        _assert_close(before["result"], clean, f"{name} result")
        _assert_close(before["chart"], chart, f"{name} chart")
        _assert_text_close(before["note"], note, f"{name} methods note")
        _assert_text_close(before["report"], report, f"{name} report")
        _assert_close(before["wait"], wait, f"{name} wait")
        assert "debug_timing" not in res
        assert isinstance(res["runtime_s"], float)
        assert res["diagnostics"]["n_obs"] == before["n_obs"]
        _assert_close(before["quantiles"], res["qoi"]["quantiles"], f"{name} quantiles")
        assert wait["summary"] == "Sample wait check: 5 waits checked."


def test_stage_timing_line_only_shows_with_the_setting_on(monkeypatch):
    obs = make_obs(40)
    body = dict(observations=obs, budget=0, objective="qoi_var", threshold=5.0, geometry="HDPE A 3/4in",
                forecast_stagnation_hours=72, forecast_day=57.0)
    monkeypatch.delenv(S.DEBUG_TIMING_ENV, raising=False)
    plain = S.field_analyze(copy.deepcopy(obs), budget=0, objective="qoi_var", threshold=5.0,
                            geometry="HDPE A 3/4in", forecast_stagnation_hours=72, forecast_day=57.0)
    assert "debug_timing" not in plain
    # The API leaves the normal answer untouched with the setting off.
    off = client.post("/api/field/analyze", json=body)
    assert off.status_code == 200 and "debug_timing" not in off.json()

    for value in ("0", "off", "no", ""):
        monkeypatch.setenv(S.DEBUG_TIMING_ENV, value)
        assert not S.debug_timing_on()
        r = S.field_analyze(copy.deepcopy(obs), budget=0, objective="qoi_var", threshold=5.0,
                            geometry="HDPE A 3/4in", forecast_stagnation_hours=72, forecast_day=57.0)
        assert "debug_timing" not in r

    for value in ("1", "true", "YES", "on"):
        monkeypatch.setenv(S.DEBUG_TIMING_ENV, value)
        assert S.debug_timing_on()
        r = S.field_analyze(copy.deepcopy(obs), budget=0, objective="qoi_var", threshold=5.0,
                            geometry="HDPE A 3/4in", forecast_stagnation_hours=72, forecast_day=57.0)
        line = r.get("debug_timing")
        assert isinstance(line, str) and STAGE_RE.match(line), line
        for stage in S.DEBUG_TIMING_STAGES:
            assert f"{stage} " in line
        # Same answer with the setting on, apart from the added debug line and the run time.
        a = {k: v for k, v in plain.items() if k != "runtime_s"}
        b = {k: v for k, v in r.items() if k not in ("runtime_s", "debug_timing")}
        assert canon(a) == canon(b)
        # Methods note and print report words do not change when the debug line is on.
        assert S.methods_note_text(r, data_file="lab-40.csv") == S.methods_note_text(plain, data_file="lab-40.csv")
        assert (RPT.print_report_html(r, generated="2026-12-23", build="abc1234", data_file="lab-40.csv")
                == RPT.print_report_html(plain, generated="2026-12-23", build="abc1234", data_file="lab-40.csv"))
        # The wait check never adds the debug key, even with the setting on.
        wait_body = dict(observations=obs, budget=0, objective="qoi_var", threshold=5.0, geometry="HDPE A 3/4in",
                         forecast_stagnation_hours=72, forecast_day=57.0)
        wait = CF.sample_wait_check("field", wait_body, {"flush_log_ok": False, "slow_path": False})
        assert "debug_timing" not in wait and sha(canon(wait)) == BEFORE["40row"]["wait"]

    monkeypatch.setenv(S.DEBUG_TIMING_ENV, "1")
    on = client.post("/api/field/analyze", json=body)
    assert on.status_code == 200
    data = on.json()
    assert STAGE_RE.match(data.get("debug_timing", ""))
    assert {k: v for k, v in data.items() if k not in ("runtime_s", "debug_timing")} == {
        k: v for k, v in plain.items() if k != "runtime_s"}

    # The page shows the line only when the result carries it; CSS keeps it local and wrapping.
    js = APP_JS.read_text(encoding="utf-8")
    assert 'const dbg = r.debug_timing ?' in js
    assert 'id="debug-timing"' in js
    css = CSS.read_text(encoding="utf-8")
    assert ".debug-timing {" in css and "overflow-wrap: anywhere" in css
    page = client.get("/app").text
    assert "debug-timing" not in page and "Stage times (s):" not in page


def test_long_path_helpers_are_exact_and_local(monkeypatch):
    # unit_predict_and_state matches unit_predict + state_after bit for bit; precomputed_unit matches plain update.
    monkeypatch.delenv(S.DEBUG_TIMING_ENV, raising=False)
    obs = make_obs(45)
    tests = [S.StagnationTest(o["t_start"], o["tau"]) for o in obs]
    ens = S._copy_ens(S._field_ensemble("HDPE A 3/4in", 300, 0))
    U, state = ens.unit_predict_and_state(tests)
    assert np.array_equal(U, ens.unit_predict(tests))
    ref_state = ens.state_after(tests)
    assert np.array_equal(state[0], ref_state[0]) and state[1] == ref_state[1] and state[2] == ref_state[2]

    fit_obs = [(t, o["value"], o["dl"]) for t, o in zip(tests, obs)]
    e1 = S._copy_ens(S._field_ensemble("HDPE A 3/4in", 300, 0))
    d1 = S.update(e1, fit_obs, S.SIGMA, executed=tests)
    e2 = S._copy_ens(S._field_ensemble("HDPE A 3/4in", 300, 0))
    d2 = S.update(e2, fit_obs, S.SIGMA, executed=tests, precomputed_unit=(tests, U))
    assert np.array_equal(e1.log_w, e2.log_w)
    assert np.array_equal(e1.weights(), e2.weights())
    assert d1 == d2
    # The observation-band helper gives the same rounded bands as the old tensor path.
    w = e1.weights()
    U5 = U[:, :5]
    assert (S._obs_fit_bands(U5, ens.conc, w)
            == S._bands_from(U5[:, None, :] * ens.conc[None, :, None], w))
    # The worker-thread path (J >= 256) gives the same values as the plain path.
    many = np.tile(U[:, :5], (1, 60))
    b_many = S._obs_fit_bands(many, ens.conc, w)
    for k in S.QKEYS:
        assert b_many[k] == S._obs_fit_bands(U[:, :5], ens.conc, w)[k] * 60

    # No new dependency and no outside URL in the changed files.
    for rel in ("src/inference/ensemble.py", "webapp/service.py"):
        text = (ROOT / rel).read_text(encoding="utf-8")
        assert not re.search(r"https?://", text), rel
        assert "multiprocessing" not in text
    assert "from concurrent.futures import ThreadPoolExecutor" in (ROOT / "webapp/service.py").read_text(encoding="utf-8")
    js_text = APP_JS.read_text(encoding="utf-8")
    assert "multiprocessing" not in js_text and "concurrent.futures" not in js_text
    assert 'id="debug-timing"' in js_text and "http" not in js_text[js_text.index("const dbg = r.debug_timing"):][:120]
    # Changelog: the newest bullet lists the speed work and keeps all shared required words.
    lines = CHANGELOG.read_text(encoding="utf-8").splitlines()
    first_bullet = next(line for line in lines if line.startswith("- ") and "sorting and filters" in line)
    for needle in (
        "PIPEMEMORY_DEBUG_TIMING", "Stage times (s):", "data check", "fit", "forecasts", "strategies",
        "chart data", "writing the answer", "5,000-row", "8 s", "mg/L", "µg/L",
        "Data is in µg/L. The limit can be entered in mg/L.", "0.05", "50", "one announcement",
        "no outside request", "What is new", "Result chart", "Limits", "unchanged", "SAVE CASE FILE",
        "OPEN CASE FILE", "display options", "saved report file", "DELETE", "Delete this case?",
        "YES, DELETE", "CANCEL", "Case deleted.", "UNDO", "The case could not be deleted.",
        "This is not a PipeMemory case file.", "<name> (2)", "pipememory-case-<case name or date>.json",
    ):
        assert needle in first_bullet, needle
    assert "SAVE REPORT FILE" not in first_bullet
    assert "pipememory-report-" not in first_bullet.replace("pipememory-report-pack-<date>.html", "")
    assert "LARGER TEXT" not in first_bullet and "HIGH CONTRAST" not in first_bullet
