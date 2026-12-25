"""Version 0.4 must agree across APP_VERSION, CHANGELOG, README and the Help WHAT IS NEW block."""
from __future__ import annotations

import re
from pathlib import Path

from fastapi.testclient import TestClient

import app as A
from webapp import service as S

ROOT = Path(__file__).resolve().parents[1]
client = TestClient(A.app)

NEW_LINES = [
    "You can now use it with no internet.",
    "You can install it on your phone or computer home screen.",
    "A SEND THIS RESULT button copies a short summary you can paste anywhere.",
    "The phone layout fits small screens.",
    "You can use it with the keyboard.",
    "A TRY A SAMPLE button runs a built-in sample so you can see a full result.",
    "Your last run is saved more safely and is not overwritten by a sample.",
]


def test_version_0_4_agrees_across_help_changelog_readme_and_app_version():
    assert S.APP_VERSION == "0.4"

    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    first_heading = next(line for line in changelog.splitlines() if line.startswith("## "))
    m = re.search(r"Version\s+(\S+)", first_heading)
    assert m and m.group(1) == S.APP_VERSION

    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    readme_versions = re.findall(r"version\s+(\d+\.\d+)", readme, re.I)
    assert readme_versions and all(v == S.APP_VERSION for v in readme_versions)

    html = client.get("/app").text
    help_match = re.search(r'<dialog[^>]*id="help-dlg".*?</dialog>', html, re.S)
    assert help_match, "Help panel is missing"
    help_html = help_match.group(0)
    assert "WHAT IS NEW" in help_html
    for line in NEW_LINES:
        assert line in help_html, line
