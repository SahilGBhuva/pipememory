"""Screen-reader live region checks for the served app page."""
from __future__ import annotations

import re

from fastapi.testclient import TestClient

from app import app


def test_live_region_exists_in_served_page_and_starts_empty():
    html = TestClient(app).get("/app").text
    assert html.count('id="live-status"') == 1
    match = re.search(r'<div\b[^>]*\bid="live-status"[^>]*>(.*?)</div>', html, re.S)
    assert match, "live region is missing from /app"
    tag = match.group(0)[: match.start(1) - match.start(0)]
    assert 'class="sr-only"' in tag
    assert 'role="status"' in tag
    assert 'aria-live="polite"' in tag
    assert 'aria-atomic="true"' in tag
    assert match.group(1) == "", "live region must start empty"
