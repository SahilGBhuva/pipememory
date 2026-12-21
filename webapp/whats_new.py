"""Read the top section of the app's local CHANGELOG.md for the What is new panel."""
from __future__ import annotations

import re
from pathlib import Path


def _plain(text: str) -> str:
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    text = text.replace("**", "").replace("`", "")
    return " ".join(text.split())


def _blocks(lines: list[str]) -> list[dict[str, str]]:
    blocks: list[dict[str, str]] = []
    para: list[str] = []

    def flush() -> None:
        if para:
            blocks.append({"kind": "text", "text": _plain(" ".join(para))})
            para.clear()

    for raw in lines:
        stripped = raw.strip()
        if not stripped:
            flush()
            continue
        if stripped.startswith("###"):
            flush()
            text = _plain(stripped.lstrip("#").strip())
            if text:
                blocks.append({"kind": "sub", "text": text})
            continue
        match = re.match(r"^(?:[-*+]|\d+[.)])\s+(.*)$", stripped)
        if match:
            flush()
            text = _plain(match.group(1))
            if text:
                blocks.append({"kind": "item", "text": text})
            continue
        para.append(stripped)
    flush()
    return blocks


def latest_section(path: Path) -> dict:
    """Return the first `##` section of the changelog, or available=False if missing/empty."""
    empty = {"available": False, "heading": "", "blocks": []}
    try:
        text = Path(path).read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        return empty
    if not text.strip():
        return empty
    lines = text.splitlines()

    start = None
    heading = ""
    for index, raw in enumerate(lines):
        if raw.startswith("## "):
            start = index + 1
            heading = _plain(raw[3:].strip())
            break

    if start is None:
        # No topic or release heading: show any prose or list after the document title.
        body = [line for line in lines if not line.lstrip().startswith("# ")]
        if not any(line.strip() for line in body):
            return empty
        blocks = _blocks(body)
        if not blocks and not heading:
            return empty
        return {"available": True, "heading": "", "blocks": blocks}

    section: list[str] = []
    for raw in lines[start:]:
        if raw.startswith("## ") or raw.startswith("# "):
            break
        section.append(raw)
    blocks = _blocks(section)
    if not heading and not blocks:
        return empty
    return {"available": True, "heading": heading, "blocks": blocks}
