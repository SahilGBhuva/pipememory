"""script.json -> captions.srt (one cue per sentence) and SCRIPT.md (the sheet to read from)."""
import json
import re
from pathlib import Path

HERE = Path(__file__).parent
segments = json.loads((HERE / "script.json").read_text())["segments"]


def stamp(t):
    ms = round(t * 1000)
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def cues(seg):
    """Split a segment into sentences and share its time in proportion to their length."""
    parts = re.split(r"(?<=[.?!])\s+", seg["text"])
    total, t = sum(map(len, parts)), seg["start"]
    for p in parts:
        end = t + (seg["end"] - seg["start"]) * len(p) / total
        yield t, end, p
        t = end


all_cues = [c for s in segments for c in cues(s)]
(HERE / "captions.srt").write_text(
    "".join(f"{i}\n{stamp(a)} --> {stamp(b)}\n{text}\n\n" for i, (a, b, text) in enumerate(all_cues, 1))
)
words = sum(len(s["text"].split()) for s in segments)
rows = "".join(
    f"### {s['id']}  ·  {stamp(s['start'])[3:8]}–{stamp(s['end'])[3:8]}\n\n**{s['text']}**\n\n"
    f"*On screen:* {s['visual']}  \n*Evidence:* {s['claim_source']}\n\n"
    for s in segments
)
(HERE / "SCRIPT.md").write_text(f"# Narration ({words} words)\n\nRecord one file per block, named after its id.\n\n{rows}")
print(f"{len(all_cues)} cues, {words} words")
