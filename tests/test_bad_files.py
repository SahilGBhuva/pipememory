"""Bad field data files give plain messages and never break the next good file."""
from __future__ import annotations

import io
import json
import zipfile

from fastapi.testclient import TestClient

import app as A

ROOT = __import__("pathlib").Path(__file__).resolve().parents[1]
client = TestClient(A.app)
GOOD_CSV = "day,value\n0,1.5\n4,2.5\n8,3.5\n12,4.5\n16,5.5\n20,6.5\n24,7.5\n"


def _post_csv(text):
    return client.post("/api/field/parse_csv", json={"text": text})


def _post_xlsx(data):
    return client.post("/api/field/parse_xlsx", content=data,
                      headers={"Content-Type": "application/octet-stream"})


def _good_after():
    r = _post_csv(GOOD_CSV)
    assert r.status_code == 200, r.text
    assert r.json()["n_points"] == 7


def test_bad_empty_file():
    r = _post_csv("")
    assert r.status_code == 422
    assert r.json()["detail"] == "The field data file is empty."
    _good_after()


def test_bad_header_only():
    r = _post_csv("day,value\n")
    assert r.status_code == 422
    assert r.json()["detail"] == "The field data file has a header but no measurements."
    _good_after()


def test_bad_one_data_row():
    r = _post_csv("day,value\n1,2\n")
    assert r.status_code == 200
    assert "Fewer than 6 measurement points: 1 found." in r.json()["warnings"]
    _good_after()


def test_bad_same_day_thirty_times():
    r = _post_csv("day,value\n" + "1,2\n" * 30)
    assert r.status_code == 200
    assert any("listed 30 times" in w for w in r.json()["warnings"])
    _good_after()


def test_bad_nan_inf_na_blank():
    r = _post_csv("day,value\n1,NaN\n")
    assert r.status_code == 422
    assert "value must be a finite number" in r.json()["detail"]
    r = _post_csv("day,value\n1,inf\n")
    assert r.status_code == 422
    assert "value must be a finite number" in r.json()["detail"]
    r = _post_csv("day,value\n1,n/a\n")
    assert r.status_code == 422
    assert "is not a number, ND or <DL" in r.json()["detail"]
    r = _post_csv("day,value\n1,\n")
    assert r.status_code == 200
    _good_after()


def test_bad_negative_and_zero_values():
    r = _post_csv("day,value\n1,-1\n2,0\n")
    assert r.status_code == 200
    ws = r.json()["warnings"]
    assert any("zero or below zero" in w and "run uses 0" in w for w in ws)
    assert any("zero or below zero" in w for w in ws)
    _good_after()


def test_bad_short_row():
    r = _post_csv("day,value\n1\n")
    assert r.status_code == 200
    _good_after()


def test_bad_thirty_thousand_rows():
    r = _post_csv("day,value\n" + "1,2\n" * 30000)
    assert r.status_code == 200
    assert r.json()["truncated"] is True
    assert r.json()["rows_in_file"] == 30000
    _good_after()


def test_bad_over_900kb():
    r = _post_csv("a" * 900001)
    assert r.status_code == 422
    detail = r.json()["detail"]
    assert "too large" in detail or "at most 900000" in detail
    _good_after()


def test_bad_random_bytes_and_png():
    r = _post_csv("\x80\x81abc")
    assert r.status_code == 422
    assert "header must include" in r.json()["detail"]
    r = _post_csv("\x89PNG\r\n\x1a\nfoo")
    assert r.status_code == 422
    assert "header must include" in r.json()["detail"]
    _good_after()


def test_bad_xlsx_no_data_sheet_and_not_xlsx():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("hello.txt", "not a workbook")
    r = _post_xlsx(buf.getvalue())
    assert r.status_code == 422
    assert "not a real .xlsx" in r.json()["detail"]
    r = _post_xlsx(b"hello world")
    assert r.status_code == 422
    assert "not a real .xlsx" in r.json()["detail"]
    _good_after()


def test_bad_tab_file_trailing_blanks_windows_endings():
    r = _post_csv("day\tvalue\r\n1\t2\r\n\r\n\r\n")
    assert r.status_code == 200
    assert r.json()["n_points"] == 1
    _good_after()
