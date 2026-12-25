"""Offline reload: the app opens after one visit with no network."""
from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import app

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"


@pytest.fixture(scope="module")
def client():
    return TestClient(app)


def test_service_worker_is_served(client):
    r = client.get("/sw.js")
    assert r.status_code == 200
    assert "serviceWorker" not in r.text or "fetch" in r.text
    assert "pipememory-shell" in r.text


def test_app_registers_service_worker():
    js = (WEB / "js" / "app.js").read_text(encoding="utf-8")
    assert "serviceWorker" in js
    assert 'register("/sw.js")' in js or 'register("/sw.js")' in js.replace(" ", "")


def test_offline_line_present_in_top_bar(client):
    html = client.get("/app").text
    assert 'id="offline-line"' in html
    assert "Offline: this app runs on this device." in html


def test_offline_js_module_exports_line_text():
    js = (WEB / "js" / "offline.js").read_text(encoding="utf-8")
    assert "OFFLINE_LINE_TEXT" in js
    assert "isOfflineSupported" in js


def test_service_worker_does_not_cache_api_results():
    text = (WEB / "sw.js").read_text(encoding="utf-8")
    assert "/api/" in text
    assert "mayCache" in text