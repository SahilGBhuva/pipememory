"""Offline and lab-kit checks: local assets, no outside page requests, install note."""
from __future__ import annotations

import re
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


def test_pipe_scene_stops_and_hides_the_offscreen_webgl_layer():
    js = (WEB / "js" / "pipe3d.js").read_text(encoding="utf-8")
    # On narrow screens the stage scrolls off-screen above the narrative. Keep the
    # WebGL layer hidden and the render loop stopped until the stage is back in view.
    assert "new IntersectionObserver" in js
    assert "this._io.observe(container)" in js
    assert 'this.renderer.domElement.style.display = on ? "block" : "none"' in js
    assert "if (this._disposed || !this._visible) return;" in js
    assert "this._io?.disconnect()" in js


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


def test_help_quick_guide_and_four_pictures_are_served_locally(client):
    from html.parser import HTMLParser

    html = client.get("/app").text
    assert 'id="btn-help" href="#help-dlg" aria-controls="help-dlg" aria-haspopup="dialog">Help</a>' in html
    assert html.index('id="btn-selfcheck"') < html.index('id="btn-help"') < html.index('id="btn-save-case"')
    match = re.search(r'<dialog[^>]*id="help-dlg".*?</dialog>', html, re.S)
    assert match, "Help panel is missing"
    help_html = match.group(0)
    assert 'aria-labelledby="help-h"' in help_html
    assert 'id="help-h">PIPEMEMORY quick guide<' in help_html

    class _HelpParser(HTMLParser):
        def __init__(self):
            super().__init__()
            self.text = []
            self.images = []

        def handle_data(self, data):
            self.text.append(data)

        def handle_starttag(self, tag, attrs):
            if tag == "img":
                self.images.append(dict(attrs))

    parsed = _HelpParser()
    parsed.feed(help_html)
    text = " ".join("".join(parsed.text).split())
    md = (ROOT / "docs" / "QUICK-GUIDE.md").read_text(encoding="utf-8")
    expected_lines = []
    for raw in md.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or line.startswith("|"):
            continue
        line = re.sub(r"^\d+\.\s+", "", line).replace("**", "").replace("`", "")
        expected_lines.append(line)
    assert len(expected_lines) == 11  # intro paragraph + 10 steps
    for line in expected_lines:
        assert line in text, line
    for caption in ("Form", "Answer", "Report", "Comparison"):
        assert caption in text

    expected_images = re.findall(r"!\[([^\]]+)\]\(images/([^)]+)\)", md)
    assert len(expected_images) == 4
    assert len(parsed.images) == 4
    for (alt, filename), image in zip(expected_images, parsed.images):
        assert image.get("src") == f"/img/help/{filename}"
        assert image.get("alt") == alt
        response = client.get(image["src"])
        assert response.status_code == 200, image["src"]
        assert response.headers["content-type"].startswith("image/png")
        assert response.content == (ROOT / "docs" / "images" / filename).read_bytes()
        assert (WEB / "img" / "help" / filename).read_bytes() == response.content

    # No outside URL in the Help panel or its link; the panel and pictures work offline.
    assert not re.search(r"https?://|(?:href|src)\s*=\s*[\"']//", help_html)
    assert not re.search(r"https?://|url\([\"']?//", (WEB / "css" / "app.css").read_text(encoding="utf-8"))
    js = (WEB / "js" / "app.js").read_text(encoding="utf-8")
    for needle in ('$("#btn-help").onclick', '$("#help-dlg")', 'id="help-close"', 'showModal'):
        assert needle in (html if needle.startswith('id=') else js), needle


def test_selfcheck_has_four_fixed_cases_and_stored_tolerances():
    assert SC.CASE_KEYS == ("epa_fig2b", "custom_example", "plain_fd", "plain_fd_336")
    assert SC.REFERENCE_VALUES["epa_fig2b"]["tolerance_pct"] == 5.0
    assert SC.REFERENCE_VALUES["custom_example"]["tolerance_pct"] == 5.0
    assert SC.REFERENCE_VALUES["plain_fd"]["tolerance_pct"] == 1.0
    assert SC.REFERENCE_VALUES["plain_fd_336"]["tolerance_pct"] == 1.0
    assert SC.REFERENCE_VALUES["plain_fd_336"]["reference"] == 3.499


def test_lab_kit_and_readme_install_note(monkeypatch, capsys):
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "No internet needed after setup" in readme
    assert "lab_kit/INSTALL.md" in readme
    note = (ROOT / "lab_kit" / "INSTALL.md").read_text(encoding="utf-8")
    low = note.lower()
    assert "python 3.12" in low
    assert "no internet" in low
    assert "8000" in note and "8010" in note
    assert "double-click" in low
    assert "https://github.com/SahilGBhuva/pipememory" in note
    assert "If pull request #14 is not merged yet" in note
    assert "https://github.com/SahilGBhuva/pipememory/pull/14" in note
    assert "branch `freebuff/real-data-safety-fixes`" in note
    assert "will move to `main` after the merge" not in note
    assert "extracted PIPEMEMORY folder (its name starts with `pipememory-`)" in note
    assert "python3.12 lab_kit/run_local.py" in note and "py -3.12 lab_kit\\run_local.py" in note
    assert "- [ ] System print dialog: not checked yet" in note
    assert "check this copy" in low
    for name in ("Start PIPEMEMORY.bat", "Start PIPEMEMORY.command", "Start PIPEMEMORY.sh",
                 "run_local.py", "requirements-run.txt"):
        assert (ROOT / "lab_kit" / name).exists(), name
    reqs = (ROOT / "lab_kit" / "requirements-run.txt").read_text(encoding="utf-8")
    assert "../requirements.txt" in reqs and "uvicorn==0.56.0" in reqs
    runner = (ROOT / "lab_kit" / "run_local.py").read_text(encoding="utf-8")
    assert "8010" in runner and "webbrowser" in runner and "127.0.0.1" in runner
    assert "PIPEMEMORY_BOOTSTRAPPED" in runner and "requirements-run.txt" in runner
    for name, token in (
        (ROOT / "web" / "vendor" / "LICENSE-d3-ISC.txt", "Permission to use, copy, modify"),
        (ROOT / "web" / "vendor" / "LICENSE-three-MIT.txt", "MIT License"),
        (ROOT / "web" / "fonts" / "LICENSE-newsreader-OFL-1.1.txt", "SIL Open Font License"),
        (ROOT / "web" / "fonts" / "LICENSE-geist-OFL-1.1.txt", "SIL Open Font License"),
        (ROOT / "web" / "fonts" / "LICENSE-geist-mono-OFL-1.1.txt", "SIL Open Font License"),
    ):
        assert name.exists(), name
        assert token in name.read_text(encoding="utf-8"), name
    attribution = (ROOT / "web" / "vendor" / "README.md").read_text(encoding="utf-8")
    assert "LICENSE-three-MIT.txt" in attribution and "LICENSE-d3-ISC.txt" in attribution
    assert ".git_archival.txt export-subst" in (ROOT / ".gitattributes").read_text(encoding="utf-8")
    archival = (ROOT / ".git_archival.txt").read_text(encoding="utf-8")
    # A git checkout keeps the placeholders; a GitHub archive fills the commit hash.
    assert "$Format:%H$" in archival or re.search(r"(?m)^node: [0-9a-f]{40}$", archival)
    import importlib.util
    import sys
    import types

    spec = importlib.util.spec_from_file_location("lab_run_local", ROOT / "lab_kit" / "run_local.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    monkeypatch.setenv("PIPEMEMORY_NO_BROWSER", "1")
    monkeypatch.setitem(sys.modules, "uvicorn", types.SimpleNamespace(run=lambda *a, **k: None))
    monkeypatch.delenv("PIPEMEMORY_PORT", raising=False)
    monkeypatch.setattr(mod, "choose_port", lambda: 8010)
    assert mod.main() == 0
    out = capsys.readouterr().out
    assert "http://127.0.0.1:8010/app" in out
    assert "Port 8000 is busy, so this copy uses port 8010." in out
    monkeypatch.setenv("PIPEMEMORY_PORT", "8024")
    monkeypatch.setattr(mod, "choose_port", lambda: 8024)
    assert mod.main() == 0
    out = capsys.readouterr().out
    assert "Using port 8024." in out and "Port 8000 is busy" not in out


DOC_FILES_WITHOUT_COUNTS = (
    "README.md",
    "lab_kit/INSTALL.md",
    "docs/QUICK-GUIDE.md",
    "docs/Using PipeMemory.md",
    "CLAUDE.md",
    "PROGRESS.md",
    "results/summary.md",
)
# Catch fixed test counts of 3+ digits (four-digit counts included) and 40-character SHAs.
HARD_TEST_COUNT = re.compile(
    r"(?:\b\d{3,}\s+(?:tests?\b|pass(?:es|ed|ing)?\b|fail(?:s|ed|ing)?\b|xfail(?:s|ed)?\b)"
    r"|\b(?:tests?|passed|failed|xfailed)\s*[:=]?\s*\d{3,}\b)",
    re.IGNORECASE,
)
SHA40 = re.compile(r"\b[0-9a-fA-F]{40}\b")


def test_docs_have_no_hard_test_count_or_sha():
    bad = []
    for rel in DOC_FILES_WITHOUT_COUNTS:
        text = (ROOT / rel).read_text(encoding="utf-8")
        for line_no, line in enumerate(text.splitlines(), 1):
            for label, pattern in (
                ("hard test count", HARD_TEST_COUNT),
                ("40-character SHA", SHA40),
            ):
                match = pattern.search(line)
                if match:
                    bad.append(f"{rel}:{line_no} ({label}: {match.group(0)!r})")
    assert not bad, "Hard number in docs: " + "; ".join(bad)


def test_app_version_is_one_place_and_current(client):
    from webapp import service as S

    assert S.APP_VERSION == "0.4"
    assignments = []
    for path in [ROOT / "app.py", *sorted((ROOT / "webapp").glob("*.py"))]:
        for line_no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if re.match(r"^APP_VERSION\s*=", line):
                assignments.append((path.relative_to(ROOT).as_posix(), line_no))
    assert len(assignments) == 1 and assignments[0][0] == "webapp/service.py", assignments
    for path in sorted((WEB / "js").glob("*.js")):
        assert not re.search(r"\bAPP_VERSION\s*=", path.read_text(encoding="utf-8")), path

    assert client.get("/api/meta").json()["version"] == "0.4"
    check = client.get("/api/selfcheck").json()
    assert check["version"] == "0.4"
    assert "version 0.4" in check["fail_message"]
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "PIPEMEMORY version 0.4" in readme and "version 0.1" not in readme and "version 0.2" not in readme and "version 0.3" not in readme


def test_using_pipe_memory_doc_is_linked_from_readme_and_help(client):
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "docs/Using PipeMemory.md" in readme
    assert "docs/Using%20PipeMemory.md" in readme
    help_match = re.search(r'<dialog[^>]*id="help-dlg".*?</dialog>', client.get("/app").text, re.S)
    assert help_match, "Help panel is missing"
    help_html = help_match.group(0)
    assert 'id="using-pipe-memory-link" href="/docs/Using%20PipeMemory.md"' in help_html
    assert ">Using PipeMemory</a>" in help_html
    doc_path = ROOT / "docs" / "Using PipeMemory.md"
    doc = doc_path.read_text(encoding="utf-8")
    for heading in ("## Field table", "## Limits and units", "## Sample wait check",
                    "## Cases, case files and saved cases", "## All cases table", "## Report pack",
                    "## Data check, warnings and problems at a glance", "## Display options",
                    "## What the tool cannot do"):
        assert heading in doc, heading
    response = client.get("/docs/Using%20PipeMemory.md")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/plain")
    assert response.text == doc
    assert not re.search(r"https?://", help_html)


def test_every_picture_named_in_docs_exists():
    checked = 0
    md_files = []
    for path in sorted(ROOT.rglob("*.md")):
        if any(part in (".git", ".venv", "node_modules", ".pytest_cache") for part in path.parts):
            continue
        md_files.append(path)
    for md in md_files:
        text = md.read_text(encoding="utf-8")
        for _alt, target in re.findall(r"!\[([^\]]*)\]\(([^)\s]+)", text):
            assert not target.startswith(("http://", "https://", "//")), (md, target)
            picture = (md.parent / target).resolve()
            assert picture.is_file() and picture.stat().st_size > 0, f"{md}: missing picture {target}"
            checked += 1
    assert checked >= 5, checked
    html = (WEB / "app.html").read_text(encoding="utf-8")
    for src in re.findall(r'<img[^>]+src="([^"]+)"', html):
        assert not src.startswith(("http://", "https://", "//")), src
        assert (WEB / src.lstrip("/")).is_file(), src
