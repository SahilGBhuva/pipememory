"""Installable app (home screen) checks."""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app import app

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"


@pytest.fixture(scope="module")
def client():
    return TestClient(app)


def test_manifest_name_and_icon_are_present(client):
    # The manifest must be served and must name the app.
    found = None
    for path in ("/manifest.webmanifest", "/manifest.json", "/site.webmanifest"):
        r = client.get(path)
        if r.status_code == 200:
            try:
                data = r.json()
            except Exception:
                data = json.loads(r.text)
            if isinstance(data, dict) and data.get("name"):
                found = (path, data)
                break
    assert found is not None, "No manifest with a name was served"
    _path, manifest = found
    assert manifest.get("name") == "PIPEMEMORY"
    assert manifest.get("short_name") == "Pipememory"
    assert manifest.get("display") == "standalone"
    assert manifest.get("start_url") == "/app"

    # At least one icon must exist at 192x192 and one at 512x512.
    icons = manifest.get("icons") or []
    sizes = {icon.get("sizes") for icon in icons}
    assert "192x192" in sizes, "Manifest has no 192x192 icon"
    assert "512x512" in sizes, "Manifest has no 512x512 icon"
    for icon in icons:
        src = icon.get("src", "")
        if src.startswith("/"):
            local = WEB / src.lstrip("/")
            assert local.is_file(), src
            with Image.open(local) as im:
                w, h = im.size
            expected = icon["sizes"].split("x")
            assert (w, h) == (int(expected[0]), int(expected[1])), (src, w, h)

    html = client.get("/app").text
    assert 'rel="manifest"' in html


def test_help_panel_has_home_screen_steps(client):
    html = client.get("/app").text
    import re
    m = re.search(r'<dialog[^>]*id="help-dlg".*?</dialog>', html, re.S)
    assert m
    help_html = m.group(0)
    assert "Add to Home Screen" in help_html
    assert "Install app" in help_html or "Create shortcut" in help_html
    assert 'id="help-home-screen"' in help_html
