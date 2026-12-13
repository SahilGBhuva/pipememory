"""Lay your recorded takes onto the picture and mix them over the music.

  python video/voice.py --video out/silent.mp4 --music build/music.wav --out out/pipememory_final.mp4

Takes go in video/voice/ as s01.m4a ... s12.m4a (wav, mp3 or aiff also work), or as a single
take called full.m4a that you read while watching the preview.
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parent
ap = argparse.ArgumentParser()
ap.add_argument("--video", required=True)
ap.add_argument("--music", required=True)
ap.add_argument("--out", required=True)
ap.add_argument("--offset", type=float, default=0.0, help="shift a single full take by this many seconds")
args = ap.parse_args()


def take(name):
    found = sorted(p for p in (ROOT / "voice").glob(name + ".*") if p.suffix.lower() in (".m4a", ".wav", ".mp3", ".aiff", ".aif"))
    return found[0] if found else None


def duration(path):
    out = subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)])
    return float(out)


segments = json.loads((ROOT / "narration/script.json").read_text())["segments"]
full = take("full")
if full:
    placed = [(full, args.offset)]
else:
    missing = [s["id"] for s in segments if not take(s["id"])]
    if missing:
        sys.exit(f"missing takes in video/voice/: {', '.join(missing)} (or record one full.m4a)")
    placed = [(take(s["id"]), s["start"]) for s in segments]
    for s in segments:
        d = duration(take(s["id"]))
        room = s["end"] - s["start"]
        if d > room + 0.3:
            print(f"warning: {s['id']} is {d:.1f} s but its slot is {room:.1f} s; re-record a little faster")

# high-pass, gentle compression, then each take delayed to its slot
inputs, chains, labels = [], [], []
for i, (path, start) in enumerate(placed, start=2):
    inputs += ["-i", str(path)]
    trim = f"atrim=start={-start},asetpts=PTS-STARTPTS," if start < 0 else ""
    chains.append(f"[{i}:a]{trim}aformat=sample_rates=48000:channel_layouts=stereo,highpass=f=80,"
                  f"acompressor=threshold=-20dB:ratio=2.5:attack=8:release=160:makeup=2,"
                  f"adelay={max(int(start * 1000), 0)}:all=1[v{i}]")
    labels.append(f"[v{i}]")
chains.append(f"{''.join(labels)}amix=inputs={len(labels)}:normalize=0:duration=longest,apad,asplit[voice][key]")
chains.append("[1:a]aformat=sample_rates=48000:channel_layouts=stereo,volume=0.55[bed]")
chains.append("[bed][key]sidechaincompress=threshold=0.02:ratio=5:attack=40:release=500[duck]")
chains.append("[duck][voice]amix=inputs=2:normalize=0:duration=first,loudnorm=I=-16:TP=-1.5:LRA=11[mix]")

subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", args.video, "-i", args.music, *inputs,
                "-filter_complex", ";".join(chains), "-map", "0:v", "-map", "[mix]", "-c:v", "copy",
                "-c:a", "aac", "-b:a", "256k", "-ar", "48000", "-shortest", "-movflags", "+faststart", args.out], check=True)
print("wrote", args.out, f"({duration(args.out):.1f} s)")
