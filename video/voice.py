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
ap.add_argument("--reflow", action="store_true", help="let a line start up to 0.4 s early or 0.45 s late, and speed it up by at most 8%%, so it fits before the next")
args = ap.parse_args()


def take(name):
    found = sorted(p for p in Path(args.voice_dir).glob(name + ".*") if p.suffix.lower() in (".m4a", ".wav", ".mp3", ".aiff", ".aif"))
    return found[0] if found else None


def duration(path):
    out = subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)])
    return float(out)


def trimmed(path):
    """The take cut to the speech itself: the record/stop clicks at either end are left out.

    Activity is found on 10 ms windows above -38 dB; bursts of 50 ms or less before the first word or
    after the last one are clicks (the phone's start and stop taps), so they are dropped. The cut keeps
    60 ms before the first word and 120 ms after the last, with short fades so no new click is made.
    """
    import numpy as np
    out = ROOT / "build" / "voice_trim" / (path.stem + ".wav")
    out.parent.mkdir(parents=True, exist_ok=True)
    sr, hop = 48000, 480
    x = np.frombuffer(subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(path), "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"],
                                     check=True, capture_output=True).stdout, np.float32)
    n = len(x) // hop
    level = 20 * np.log10(np.sqrt((x[:n * hop].reshape(n, hop) ** 2).mean(1)) + 1e-9)
    active, runs, j = level > -38, [], 0
    while j < n:                       # runs of activity, bridging gaps under 80 ms
        if not active[j]:
            j += 1
            continue
        k, gap = j, 0
        while k < n and gap < 8:
            gap = 0 if active[k] else gap + 1
            k += 1
        runs.append((j, k - gap))
        j = k
    speech = [r for r in runs if r[1] - r[0] > 5]
    if not speech:
        sys.exit(f"{path.name}: no speech found above the noise floor; check the microphone and record it again")
    a = max(speech[0][0] / 100 - 0.06, 0)
    b = min(speech[-1][1] / 100 + 0.12, n / 100)
    clicks = [r for r in runs if r[1] - r[0] <= 5 and (r[1] <= speech[0][0] or r[0] >= speech[-1][1])]
    if clicks:
        print(f"{path.stem}: cut {len(clicks)} click(s) at " + ", ".join(f"{r[0] / 100:.2f} s" for r in clicks))
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(path), "-af",
                    f"atrim={a:.3f}:{b:.3f},asetpts=PTS-STARTPTS,afade=t=in:d=0.015,afade=t=out:st={b - a - 0.08:.3f}:d=0.08",
                    "-ar", "48000", str(out)], check=True)
    return out


segments = json.loads((ROOT / "narration/script.json").read_text())["segments"]
full = take("full")
tempos = [1.0]
if full:
    placed = [(full, args.offset)]
else:
    missing = [s["id"] for s in segments if not take(s["id"])]
    if missing:
        sys.exit(f"missing takes in video/voice/: {', '.join(missing)} (or record one full.m4a)")
    placed = [(trimmed(take(s["id"])), s["start"]) for s in segments]
    tempos = [1.0] * len(placed)
    if args.reflow:
        # each line keeps to its cue where it can: up to 0.4 s early into a pause, or a little late,
        # and only if it still runs into the next line's cue is it sped up (at most 8%, pitch kept)
        film_end = duration(Path(args.video))
        prev, moved = 0.0, []
        for i, (path, cue) in enumerate(placed):
            nxt = segments[i + 1]["start"] if i + 1 < len(segments) else film_end - 1.4
            d = duration(path)
            start = max(cue, prev + 0.15)
            if start + d > nxt + 0.1:          # only start early when the line would otherwise run long
                start = max(cue - 0.4, prev + 0.15)
            tempos[i] = max(1.0, min(1.08, d / max(nxt + 0.1 - start, 0.1)))
            prev = start + d / tempos[i]
            moved.append((path, start))
            print(f"{segments[i]['id']}: {start - cue:+.2f} s from its cue, speed x{tempos[i]:.2f}, ends {prev:.1f}")
        if prev > film_end - 1.3:
            sys.exit(f"the last line ends at {prev:.1f} s, inside the closing fade of a {film_end:.1f} s film")
        placed = moved
    for s, (path, _), k in zip(segments, placed, tempos):
        d = duration(path) / k
        room = s["end"] - s["start"]
        if d > room + 0.3 and not args.reflow:
            print(f"warning: {s['id']} is {d:.1f} s but its slot is {room:.1f} s; re-record a little faster")

# the music drops by --duck-db under every line (from the takes' real lengths) and comes back between lines
import numpy as np
import wave
SR = 48000
raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", args.music, "-af", "loudnorm=I=-24:TP=-3:LRA=14", "-ar", str(SR), "-ac", "2", "-f", "f32le", "-"],
                     check=True, capture_output=True).stdout
music = np.frombuffer(raw, np.float32).reshape(-1, 2).astype(float)
spans = [(start, start + duration(path) / k) for (path, start), k in zip(placed, tempos if not full else [1.0])]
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
    k = tempos[i - 2] if not full else 1.0
    speed = f"atempo={k:.4f}," if k > 1.0005 else ""
    # adeclip repairs the flat tops where the recording clipped; then high-pass, speed, compression
    chains.append(f"[{i}:a]{trim}aformat=sample_rates=48000:channel_layouts=mono,adeclip,{speed}aformat=channel_layouts=stereo,highpass=f=80,"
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
