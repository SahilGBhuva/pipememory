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
SR, DURATION = 48000, round(W0 + L + 22.2, 2)
OLD = [0, 8.6, 14.8, 16.8, 30, 38, 98, 106, 111, 117]
NEW = [0, 8.6, 17.0, 19.0, 33.0, W0, W0 + L, W0 + L + 11.2, W0 + L + 16.0, DURATION]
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


def piano(midi, at, dur=3.5, gain=0.1, film_time=False):
    """A soft felt-piano note: slightly stretched partials, brighter ones die faster, three strings beating gently."""
    t = t_(dur)
    f0 = note(midi)
    out = np.zeros(len(t))
    for detune in (-0.0006, 0.0, 0.0007):
        for k in range(1, 11):
            fk = f0 * k * np.sqrt(1 + 0.0004 * k * k) * (1 + detune)
            if fk > 6000:
                break
            out += np.sin(2 * np.pi * fk * t + rng.random() * 6.28) * np.exp(-t * (0.9 + 0.55 * k)) / k ** 1.5
    out *= np.minimum(t / 0.006, 1) * np.clip((dur - t) / 0.4, 0, 1)
    thump = filt(rng.standard_normal(len(t)), "lowpass", 300) * np.exp(-t * 60) * 0.15
    sig = filt(out / 3 + thump, "lowpass", 3200)
    add(np.stack([sig * 0.92, sig], 1) if midi < 60 else np.stack([sig, sig * 0.92], 1), at, gain, film_time)


def strings(midis, at, dur, gain):
    """A low string section: detuned sawtooth voices with slow vibrato, filtered warm, slow to swell and fade."""
    t = t_(dur)
    out = np.zeros((len(t), 2))
    for m in midis:
        for v in range(5):
            cents = (v - 2) * 6 + rng.uniform(-2, 2)
            f = note(m) * 2 ** (cents / 1200)
            vib = 1 + 0.0018 * np.sin(2 * np.pi * (4.6 + 0.3 * v) * t + v)
            phase = 2 * np.pi * np.cumsum(f * vib) / SR
            saw = sum(np.sin(k * phase) / k for k in range(1, 14) if f * k < 5000)
            out[:, v % 2] += saw * (0.8 if v == 2 else 0.5)
    out = filt(filt(out, "lowpass", 1300), "highpass", 70) / (len(midis) * 3)
    add(out * env(dur, min(1.8, dur / 3), min(2.4, dur / 3))[:, None], at, gain)


def arpeggio(chords, start, bars, bar, gain):
    """A quiet eighth-note piano figure that keeps the demo moving."""
    for i in range(bars):
        c = chords[i % len(chords)]
        pattern = [c[0], c[2], c[1] + 12, c[2], c[0] + 12, c[2], c[1] + 12, c[2]]
        for j, m in enumerate(pattern):
            piano(m, start + i * bar + j * bar / 8, 1.6, gain * (1.0 if j % 4 == 0 else 0.7))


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

# warm and unhurried, in D: sombre B minor for the aftermath, lifting to D major for the tool and the close
Bm, G, D, A, Em = [47, 54, 62], [43, 50, 59], [50, 57, 66], [45, 52, 61], [40, 52, 59]
strings(Bm, 2.0, 7.0, 0.20)                     # after the headlines
piano(38, 5.6, 5.0, 0.16); piano(59, 5.6, 4.0, 0.07); piano(62, 5.7, 4.0, 0.06)   # the statistic
strings(G, 8.6, 6.6, 0.18)                      # under the ash
for k, m in enumerate([66, 64, 62]):
    piano(m, 10.2 + 1.7 * k, 3.0, 0.06)
strings(D, 14.6, 4.2, 0.22)                     # the name
piano(50, 14.8, 4.5, 0.10); piano(66, 14.8, 4.0, 0.08); piano(69, 14.9, 4.0, 0.07); piano(74, 15.0, 4.0, 0.06)
for k, c in enumerate([Bm, G, D, A]):           # two pipes
    strings(c, 16.8 + 3.3 * k, 3.9, 0.16)
piano(62, 22.4, 3.0, 0.08); piano(62, 22.7, 3.0, 0.06)       # identical first results
piano(57, 27.4, 3.0, 0.08); piano(69, 27.7, 3.0, 0.08)       # different later
strings(Em, 30.0, 4.2, 0.15); strings(A, 34.0, 4.4, 0.15)    # still open
# the tool: D, A, B minor, G, a bar every 2.86 s (84 bpm), quiet enough to sit under the voice
BAR = 60 / 84 * 4
arpeggio([D, A, Bm, G], 38.0, 21, BAR, 0.045)
for i in range(21):
    strings([D, A, Bm, G][i % 4][:2], 38.0 + i * BAR, BAR + 0.6, 0.09)
strings(G, 98.0, 4.2, 0.13); strings(A, 102.0, 4.2, 0.13)   # results
for k in range(3):
    piano(66 - 2 * k, 98.4 + 1.5 * k, 2.5, 0.06)
strings([50, 57], 106.0, 5.2, 0.08)             # limits: thin and quiet
strings(D + [62, 69], 110.8, 6.4, 0.22)         # the close
piano(38, 111.0, 6.0, 0.12)
for k, m in enumerate([78, 76, 74]):
    piano(m, 111.6 + 1.1 * k, 4.0 if k == 2 else 2.4, 0.07)

mix = filt(mix, "highpass", 35)
mix *= np.clip((DURATION - t_(DURATION)) / 1.2, 0, 1)[:, None]
mix *= 0.7 / np.abs(mix).max()
with wave.open(sys.argv[1], "wb") as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes((mix * 32767).astype("<i2").tobytes())
print("wrote", sys.argv[1], round(len(mix) / SR, 2), "s")
