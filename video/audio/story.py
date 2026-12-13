"""Sound for the two-minute film: the helicopter's own audio, then synthesised wind and a quiet score.

  .venv/bin/python video/audio/story.py video/build/story.wav
Everything except the helicopter (public-domain footage A6) is generated here, so there are no music licences.
"""
import json
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np
from scipy.signal import butter, sosfilt

# cue times below are written for the 117 s cut; this maps them onto the picture as it is now.
# The walkthrough starts at 40.2 s and lasts as long as the recording (compose/opening.html does the same).
REC = Path(__file__).parent.parent / "build/walk/rec.json"
WALK = json.loads(REC.read_text()) if REC.exists() else None
L = int(WALK["frames"][-1]["t"] * 10) / 10 if WALK else 60.0
W0 = 39.6
SR, DURATION = 48000, round(W0 + L + 19.8, 2)
OLD = [0, 8.6, 14.8, 16.8, 30, 38, 98, 106, 111, 117]
NEW = [0, 8.6, 17.0, 19.0, 33.0, W0, W0 + L, W0 + L + 8.8, W0 + L + 13.6, DURATION]
A6 = Path(__file__).parent.parent / "build/footage/A6/DOD_106225831.webm"
rng = np.random.default_rng(7)
mix = np.zeros((int(DURATION * SR), 2))


def t_(d):
    return np.arange(int(d * SR)) / SR


def filt(x, kind, f):
    return sosfilt(butter(2, f, kind, fs=SR, output="sos"), x, axis=0)


def env(d, attack, release):
    t = t_(d)
    up = np.clip(t / attack, 0, 1)
    down = np.clip((d - t) / release, 0, 1)
    return (np.sin(up * np.pi / 2) * np.sin(down * np.pi / 2)) ** 2


def add(sig, at, gain=1.0, film_time=False):
    if sig.ndim == 1:
        sig = np.stack([sig, sig], 1)
    i = int((at if film_time else np.interp(at, OLD, NEW)) * SR)
    sig = sig[: len(mix) - i]
    mix[i:i + len(sig)] += gain * sig


def note(midi):
    return 440.0 * 2 ** ((midi - 69) / 12)


def pad(midis, at, dur, gain):
    t = t_(dur)
    out = np.zeros((len(t), 2))
    for m in midis:
        for ch, detune in ((0, -0.05), (1, 0.05)):
            f = note(m + detune)
            out[:, ch] += sum(np.sin(2 * np.pi * f * h * t + rng.random() * 6.28) / h ** 1.6 for h in range(1, 6))
    out = filt(out, "lowpass", 2200) / len(midis)
    add(out * env(dur, 1.8, 2.2)[:, None], at, gain)


def chime(midi, at, gain=0.09, dur=2.4, film_time=False):
    t = t_(dur)
    f = note(midi)
    s = (np.sin(2 * np.pi * f * t) + 0.35 * np.sin(2 * np.pi * f * 2.76 * t) * np.exp(-t * 5)) * np.exp(-t * 2.4)
    add(s * np.minimum(t / 0.004, 1), at, gain, film_time)


# the helicopter's sound fades and darkens into the quiet of the aftermath, over two and a half seconds
raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-ss", "57", "-t", "4.6", "-i", str(A6), "-f", "f32le", "-ac", "2", "-ar", str(SR), "-"],
                     check=True, capture_output=True).stdout
heli = np.frombuffer(raw, np.float32).reshape(-1, 2).astype(float)
heli /= np.abs(heli).max()
t = np.arange(len(heli)) / SR
dark = np.clip((t - 1.6) / 1.4, 0, 1)[:, None]
heli = heli * (1 - dark) + filt(heli, "lowpass", 500) * dark
fade = np.clip(t / 0.6, 0, 1) * np.cos(np.clip((t - 1.8) / (t[-1] - 1.8), 0, 1) * np.pi / 2) ** 2
add(heli * fade[:, None], 0.0, 0.34)

# wind: two bands, so it survives small laptop speakers
wind = rng.standard_normal((int(15.2 * SR), 2))
tw = np.arange(len(wind)) / SR
low = filt(wind, "lowpass", 420)
air = filt(wind, "bandpass", [500, 1400])
gust = (1 + 0.45 * np.sin(2 * np.pi * 0.13 * tw) * np.sin(2 * np.pi * 0.31 * tw + 1))[:, None]
add((low * 0.55 + air * 0.16) * gust * env(15.2, 2.6, 4.0)[:, None], 1.8, 0.20)

# D major, warm and unhurried; it thins to near silence for the limits
pad([50, 57, 66, 69], 5.0, 5.0, 0.11)
pad([43, 55, 62, 71], 8.8, 6.8, 0.11)
pad([50, 62, 66, 69, 76], 14.4, 3.8, 0.15)
pad([47, 54, 62, 69], 16.8, 7.4, 0.10)
pad([43, 55, 62, 66], 23.0, 8.0, 0.10)
pad([45, 57, 64, 69], 29.8, 9.4, 0.10)
for i, at in enumerate(np.arange(37.8, 98.0, 8.0)):
    pad([[50, 57, 66], [47, 54, 62], [43, 55, 62], [45, 57, 64]][i % 4], at, 9.6, 0.065)
pad([43, 55, 62, 71], 97.6, 9.0, 0.10)
pad([50, 62], 105.8, 5.8, 0.05)
pad([50, 57, 62, 66, 69, 74], 110.8, 6.2, 0.14)

chime(74, 3.75)             # eight months later
chime(69, 5.6, 0.11, 3.0)   # the statistic
chime(78, 15.0, 0.10, 3.0)  # the name
chime(74, 22.4)             # two identical first results
chime(74, 22.7)
chime(69, 27.4)             # two different ones
chime(81, 27.7)
for i in range(3):          # the three rows of results
    chime(76 - 3 * i, 98.4 + 1.5 * i, 0.06)
chime(74, 112.4, 0.08, 3.5)

# a soft tick on every real click in the recorded session, placed in film time
if WALK:
    for c in WALK["clicks"]:
        chime(93, W0 + c["t"], 0.035, 0.25, film_time=True)

mix = filt(mix, "highpass", 35)
mix *= np.clip((DURATION - t_(DURATION)) / 1.2, 0, 1)[:, None]
mix *= 0.7 / np.abs(mix).max()
with wave.open(sys.argv[1], "wb") as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes((mix * 32767).astype("<i2").tobytes())
print("wrote", sys.argv[1], round(len(mix) / SR, 2), "s")
