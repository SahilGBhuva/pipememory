"""Lab export number and date formats for Field files."""
import hashlib
import io

import app as A
from fastapi.testclient import TestClient
from webapp import service as S

client = TestClient(A.app)


def test_decimal_comma():
    text = "day;value\n0;1,25\n4;2,50\n"
    r = S.parse_field_csv(text)
    assert r["read_line"] == "Read 2 rows. Decimal comma."
    assert r["observations"][0]["value"] == 1.25


def test_semicolon_file():
    text = "day;value\n0;1.25\n4;2.50\n"
    r = S.parse_field_csv(text)
    assert r["n_points"] == 2
    assert r["read_line"] == "Read 2 rows. Decimal point."


def test_tab_file():
    text = "day\tvalue\n0\t1.25\n4\t2.50\n"
    r = S.parse_field_csv(text)
    assert r["n_points"] == 2


def test_byte_order_mark():
    text = "\ufeffday,value\n0,1.25\n4,2.50\n"
    r = S.parse_field_csv(text)
    assert r["n_points"] == 2


def test_iso_date():
    text = "day,value\n2019-03-04,1.25\n"
    r = S.parse_field_csv(text)
    assert r["observations"][0]["t_start"] == 0.0
    assert "Day first dates." in r["read_line"]


def test_slash_date_day_choice():
    text = "day,value\n04/03/2019,1.25\n05/03/2019,2.50\n"
    r = S.parse_field_csv(text, date_order="day")
    assert r["n_points"] == 2
    assert r["read_line"] == "Read 2 rows. Decimal point. Day first dates."


def test_dotted_date():
    text = "day,value\n4.3.2019,1.25\n"
    r = S.parse_field_csv(text)
    assert r["observations"][0]["t_start"] == 0.0


def test_month_name_date():
    text = "day,value\n4 Mar 2019,1.25\n"
    r = S.parse_field_csv(text)
    assert r["observations"][0]["t_start"] == 0.0


def test_unclear_date_stop():
    text = "day,value\n04/03/2019,1\n05/03/2019,2\n06/03/2019,3\n07/03/2019,4\n"
    try:
        S.parse_field_csv(text)
    except ValueError as e:
        msg = str(e)
        assert msg == ("This file has dates that could be day first or month first. Tell us which one, then try again. "
                       "First three such rows: 2, 3, 4.")
    else:
        raise AssertionError("expected ValueError")


def test_read_line_numeric_day():
    text = "day;value\n0;1,25\n4;2,50\n"
    r = S.parse_field_csv(text)
    assert r["read_line"] == "Read 2 rows. Decimal comma."


def test_plain_file_hash():
    text = "day,value\n0,1.25\n4,2.5\n"
    r = S.parse_field_csv(text)
    expected = [{"t_start": 0.0, "tau": 3.0, "value": 1.25, "dl": 0.5, "sampled": True, "source": "user"},
                {"t_start": 4.0, "tau": 3.0, "value": 2.5, "dl": 0.5, "sampled": True, "source": "user"}]
    assert r["observations"] == expected
    assert r["read_line"] == "Read 2 rows. Decimal point."


def test_api_date_order_none():
    resp = client.post("/api/field/parse_csv", json={"text": "day,value\n0,1.25\n", "date_order": None})
    assert resp.status_code == 200
    assert "read_line" in resp.json()
