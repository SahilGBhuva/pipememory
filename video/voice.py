"""Lay your recorded takes onto the picture and mix them over the music.

  python video/voice.py --video out/silent.mp4 --music build/music.wav --out out/pipememory_final.mp4

Takes go in video/voice/ as s01.m4a ... s20.m4a (wav, mp3 or aiff also work), or as a single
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
ap.add_argument("--voice-dir", default=str(ROOT / "voice"), help="folder of takes (default video/voice)")
ap.add_argument("--duck-db", type=float, default=16.0, help="how far the music drops under each line")
args = ap.parse_args()


def take(name):
    found = sorted(p for p in Path(args.voice_dir).glob(name + ".*") if p.suffix.lower() in (".m4a", ".wav", ".mp3", ".aiff", ".aif"))
    return found[0] if found else None


def duration(path):
    out = subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)])
    return float(out)


def trimmed(path):
    """The take with the silence at both ends removed, so each line starts exactly on its cue."""
    out = ROOT / "build" / "voice_trim" / (path.stem + ".wav")
    out.parent.mkdir(parents=True, exist_ok=True)
    cut = "silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.05"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(path), "-af", f"{cut},areverse,{cut},areverse", "-ar", "48000", str(out)], check=True)
    if duration(out) < 0.3:
        sys.exit(f"{path.name}: almost nothing above the noise floor; check the microphone and record it again")
    return out


segments = json.loads((ROOT / "narration/script.json").read_text())["segments"]
full = take("full")
if full:
    placed = [(full, args.offset)]
else:
    missing = [s["id"] for s in segments if not take(s["id"])]
    if missing:
        sys.exit(f"missing takes in video/voice/: {', '.join(missing)} (or record one full.m4a)")
    placed = [(trimmed(take(s["id"])), s["start"]) for s in segments]
    for s, (path, _) in zip(segments, placed):
        d = duration(path)
        room = s["end"] - s["start"]
        if d > room + 0.3:
            print(f"warning: {s['id']} is {d:.1f} s but its slot is {room:.1f} s; re-record a little faster")

# the music drops by --duck-db under every line (from the takes' real lengths) and comes back between lines
import numpy as np
import wave
SR = 48000
raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", args.music, "-af", "loudnorm=I=-24:TP=-3:LRA=14", "-ar", str(SR), "-ac", "2", "-f", "f32le", "-"],
                     check=True, capture_output=True).stdout
music = np.frombuffer(raw, np.float32).reshape(-1, 2).astype(float)
spans = [(start, start + duration(path)) for path, start in placed]
tt = np.arange(len(music)) / SR
depth = np.zeros(len(music))
for a0, a1 in spans:   # 0.35 s down before each line, 0.6 s back up after it
    depth = np.maximum(depth, np.clip(np.minimum((tt - (a0 - 0.35)) / 0.35, ((a1 + 0.6) - tt) / 0.6), 0, 1))
music *= (10 ** (-args.duck_db * depth / 20))[:, None]
bed = Path(args.out).with_suffix(".bed.wav")
with wave.open(str(bed), "wb") as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((np.clip(music, -1, 1) * 32767).astype("<i2").tobytes())

# voice: high-pass, gentle compression, each take delayed to its slot, then brought to a steady -16 LUFS
inputs, chains, labels = [], [], []
for i, (path, start) in enumerate(placed, start=2):
    inputs += ["-i", str(path)]
    trim = f"atrim=start={-start},asetpts=PTS-STARTPTS," if start < 0 else ""
    chains.append(f"[{i}:a]{trim}aformat=sample_rates=48000:channel_layouts=stereo,highpass=f=80,"
                  f"acompressor=threshold=-20dB:ratio=2.5:attack=8:release=160:makeup=2,"
                  f"adelay={max(int(start * 1000), 0)}:all=1[v{i}]")
    labels.append(f"[v{i}]")
chains.append(f"{''.join(labels)}amix=inputs={len(labels)}:normalize=0:duration=longest,loudnorm=I=-16:TP=-2:LRA=9,apad[voice]")
chains.append("[1:a]aformat=sample_rates=48000:channel_layouts=stereo[bed]")
chains.append("[bed][voice]amix=inputs=2:normalize=0:duration=first,loudnorm=I=-15:TP=-1.5:LRA=11[mix]")
args.music = str(bed)

subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", args.video, "-i", args.music, *inputs,
                "-filter_complex", ";".join(chains), "-map", "0:v", "-map", "[mix]", "-c:v", "copy",
                "-c:a", "aac", "-b:a", "256k", "-ar", "48000", "-shortest", "-movflags", "+faststart", args.out], check=True)
print("wrote", args.out, f"({duration(args.out):.1f} s)")
