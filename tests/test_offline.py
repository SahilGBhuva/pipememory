"""Offline and lab-kit checks: local assets, no outside page requests, install note."""
from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import app
from webapp import selfcheck as SC

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"


@pytest.fixture(scope="module")
def client():
    return TestClient(app)


def test_web_files_have_no_outside_asset_urls():
    for pattern in ("*.html", "*.css", "*.js"):
        for path in WEB.rglob(pattern):
            if "vendor" in path.parts or "fonts" in path.parts:
                continue
            text = path.read_text(encoding="utf-8")
            for token in ("fonts.googleapis.com", "fonts.gstatic.com", "cdn.jsdelivr.net", "unpkg.com",
                          "Special:FilePath", "background:url('http"):
                assert token not in text, (path, token)
    for path in (WEB / "vendor").rglob("*.js"):
        text = path.read_text(encoding="utf-8")
        assert '"/npm/' not in text and "'/npm/" not in text, path
        assert "https://cdn.jsdelivr.net" not in text, path


def test_local_font_and_library_files_are_served(client):
    app_html = client.get("/app").text
    assert '<link rel="stylesheet" href="/css/fonts.css">' in app_html
    assert '"/vendor/three/three.module.js"' in app_html
    assert '"/vendor/three/addons/"' in app_html
    assert '"/vendor/d3.module.js"' in app_html
    landing = client.get("/").text
    assert '<link rel="stylesheet" href="/css/fonts.css">' in landing
    assert '"/vendor/d3.module.js"' in landing
    check = client.get("/selfcheck").text
    assert '<link rel="stylesheet" href="/css/fonts.css">' in check
    fonts_css = client.get("/css/fonts.css")
    assert fonts_css.status_code == 200
    assert "/fonts/" in fonts_css.text and "https://" not in fonts_css.text
    woff = sorted((WEB / "fonts").glob("*.woff2"))
    assert len(woff) >= 17
    r = client.get("/fonts/" + woff[0].name)
    assert r.status_code == 200 and len(r.content) > 1000
    for path in ("/vendor/d3.module.js", "/vendor/three/three.module.js",
                 "/vendor/three/addons/controls/OrbitControls.js",
                 "/vendor/three/addons/environments/RoomEnvironment.js"):
        r = client.get(path)
        assert r.status_code == 200 and len(r.content) > 1000, path
    assert len(list((WEB / "vendor" / "d3").glob("*.js"))) >= 40


def test_selfcheck_has_four_fixed_cases_and_stored_tolerances():
    assert SC.CASE_KEYS == ("epa_fig2b", "custom_example", "plain_fd", "plain_fd_336")
    assert SC.REFERENCE_VALUES["epa_fig2b"]["tolerance_pct"] == 5.0
    assert SC.REFERENCE_VALUES["custom_example"]["tolerance_pct"] == 5.0
    assert SC.REFERENCE_VALUES["plain_fd"]["tolerance_pct"] == 1.0
    assert SC.REFERENCE_VALUES["plain_fd_336"]["tolerance_pct"] == 1.0
    assert SC.REFERENCE_VALUES["plain_fd_336"]["reference"] == 3.499


def test_lab_kit_and_readme_install_note():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "No internet needed after setup" in readme
    assert "lab_kit/INSTALL.md" in readme
    note = (ROOT / "lab_kit" / "INSTALL.md").read_text(encoding="utf-8")
    low = note.lower()
    assert "python 3.12" in low
    assert "no internet" in low
    assert "8000" in note and "8010" in note
    assert "double-click" in low
    assert "https://github.com/SahilGBhuva/pipememory/pull/14" in note
    assert "check this copy" in low
    for name in ("Start PIPEMEMORY.bat", "Start PIPEMEMORY.command", "Start PIPEMEMORY.sh",
                 "run_local.py", "requirements-run.txt"):
        assert (ROOT / "lab_kit" / name).exists(), name
    reqs = (ROOT / "lab_kit" / "requirements-run.txt").read_text(encoding="utf-8")
    assert "../requirements.txt" in reqs and "uvicorn==0.56.0" in reqs
    runner = (ROOT / "lab_kit" / "run_local.py").read_text(encoding="utf-8")
    assert "8010" in runner and "webbrowser" in runner and "127.0.0.1" in runner
