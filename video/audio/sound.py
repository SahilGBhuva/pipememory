"""Original score and sound design, synthesised from scratch (no samples, so no licence questions).

  .venv/bin/python video/audio/sound.py video/build/proof.wav
  .venv/bin/python video/audio/sound.py video/build/music.wav --film
Proof cues are in plate time. --film places the same cues through film.json's time map.
"""
import json
import sys
from pathlib import Path
import wave

import numpy as np
from scipy.signal import butter, fftconvolve, lfilter, sosfilt

SR = 48000
FILM = "--film" in sys.argv
EDIT = json.loads((Path(__file__).parent.parent / "film.json").read_text())
T0, T1 = (0.0, float(EDIT["duration"])) if FILM else (1.0, 21.6)


def at_plate(P):
    """Plate time -> time in the file being written."""
    if not FILM:
        return P
    film, plate = zip(*EDIT["twins"])
    return float(np.interp(P, plate, film))
rng = np.random.default_rng(7)


def tt(d):
    return np.arange(int(d * SR)) / SR


def filt(x, kind, f, order=2):
    return sosfilt(butter(order, f, kind, fs=SR, output="sos"), x, axis=0)


def ar(d, a, r):
    """Attack / release envelope."""
    t = tt(d)
    return np.minimum(t / max(a, 1e-4), 1.0) ** 2 * np.clip((d - t) / max(r, 1e-4), 0, 1) ** 2


mix = np.zeros((int((T1 - T0) * SR) + SR * 4, 2))


def add(sig, at, gain=1.0, pan=0.0):
    i = int((at - T0) * SR)
    if sig.ndim == 1:
        sig = np.stack([sig * np.sqrt((1 - pan) / 2), sig * np.sqrt((1 + pan) / 2)], 1)
    if i < 0:
        sig, i = sig[-i:], 0
    sig = sig[: len(mix) - i]
    mix[i:i + len(sig)] += gain * sig


def note(midi):
    return 440.0 * 2 ** ((midi - 69) / 12)


def pad(midis, at, dur, gain, bright=1400, attack=1.6, release=2.0):
    t = tt(dur)
    out = np.zeros((len(t), 2))
    for m in midis:
        for k, det in enumerate((-0.07, 0.0, 0.08)):
            f = note(m + det)
            ph = rng.random(6) * 6.28
            wob = 1 + 0.12 * np.sin(2 * np.pi * (0.11 + 0.05 * k) * t + ph[0])
            s = sum(np.sin(2 * np.pi * f * h * t + ph[h]) / h ** 1.7 for h in range(1, 6)) * wob
            out[:, k % 2] += s * (0.7 if k == 1 else 1)
            if k == 1:
                out[:, 0] += s * 0.7
    out = filt(out, "lowpass", bright)
    add(out * ar(dur, attack, release)[:, None] / (len(midis) * 3), at, gain)


def boom(at, gain=1.0, f0=62, dur=3.2):
    t = tt(dur)
    f = f0 * (0.55 + 0.45 * np.exp(-t * 7))
    s = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 1.7) * np.minimum(t / 0.006, 1)
    s += filt(rng.standard_normal(len(t)), "lowpass", 180) * np.exp(-t * 9) * 0.6
    add(s, at, gain)


def whoosh(at, dur, gain, lo, hi, peak=0.7, pan=(-0.6, 0.6)):
    t = tt(dur)
    n = rng.standard_normal(len(t))
    out = np.zeros_like(n)
    block = 1024
    zi = None
    for i in range(0, len(n), block):  # swept band-pass
        u = i / len(n)
        fc = lo * (hi / lo) ** (u / peak if u < peak else max(1 - (u - peak) / (1 - peak) * 0.6, 0.1))
        b, a = butter(2, [fc * 0.7, min(fc * 1.5, SR / 2 - 100)], "bandpass", fs=SR)
        zi = np.zeros(max(len(a), len(b)) - 1) if zi is None else zi
        out[i:i + block], zi = lfilter(b, a, n[i:i + block], zi=zi)
    u = t / dur
    env = np.where(u < peak, (u / peak) ** 2.5, np.clip(1 - (u - peak) / (1 - peak), 0, 1) ** 2)
    p = pan[0] + (pan[1] - pan[0]) * u
    add(np.stack([out * env * np.sqrt((1 - p) / 2), out * env * np.sqrt((1 + p) / 2)], 1), at, gain)


def chime(at, midi, gain, dur=2.6, pan=0.0):
    t = tt(dur)
    f = note(midi)
    s = sum(a * np.sin(2 * np.pi * f * r * t) * np.exp(-t * d)
            for r, a, d in ((1, 1, 2.2), (2.756, 0.32, 4.5), (5.404, 0.12, 8)))
    add(s * np.minimum(t / 0.004, 1), at, gain, pan)


def tick(at, gain, pan=0.0):
    t = tt(0.05)
    s = filt(rng.standard_normal(len(t)), "bandpass", [2500, 7000]) * np.exp(-t * 180)
    add(s, at, gain, pan)


def film_cues():
    # act 1: low, uneasy drone under the field evidence
    pad([26, 38], 0.0, 12.0, 0.22, 500, 2.5, 2.0)
    pad([50, 53], 5.0, 6.5, 0.07, 1100, 2.5, 1.5)
    boom(1.6, 0.5, 48)
    tick(1.7, 0.1)
    boom(7.4, 0.3, 58)
    chime(7.4, 63, 0.07)
    # act 2: the twins
    pad([38, 45, 50], 11.0, 16.0, 0.19, 900, 2.0, 2.5)
    pad([53, 57], 18.0, 9.0, 0.08, 1600, 2.5, 2.0)
    pad([43, 50, 58, 62], 27.5, 12.0, 0.15, 1500, 1.0, 2.5)
    pad([34, 46, 53, 61], at_plate(13.4), 6.0, 0.22, 1700, 0.25, 2.0)
    boom(at_plate(1.25), 0.3, 55)
    for k in range(20):
        tick(at_plate(3.1) + k * 0.2, 0.08, 0.4)
    whoosh(at_plate(4.6), 1.6, 0.18, 300, 3200, 0.8, (-0.8, -0.3))
    boom(at_plate(5.45), 0.4, 70)
    whoosh(at_plate(6.55), 1.7, 0.32, 250, 4200, 0.35, (-0.3, 0.5))
    chime(at_plate(8.62), 74, 0.13, pan=-0.45)
    chime(at_plate(8.62), 74, 0.13, pan=0.45)
    for k in range(34):
        tick(at_plate(10.6) + k * 0.175, 0.04 + k * 0.0022, (-1) ** k * 0.5)
    boom(at_plate(13.48), 0.66, 52)
    chime(at_plate(13.5), 62, 0.1, pan=-0.45)
    chime(at_plate(13.55), 68, 0.13, pan=0.45)
    whoosh(at_plate(14.9), 2.6, 0.3, 140, 5200, 0.66)
    boom(at_plate(16.45), 0.34, 66)
    # act 3: the working tool, calmer and brighter; one soft mark per scene
    for start, chord in ((47.6, [38, 50, 57, 64, 66]), (60.0, [43, 55, 59, 62]), (70.0, [36, 48, 55, 64]),
                         (82.5, [41, 53, 57, 60]), (95.5, [38, 50, 57, 62])):
        pad(chord, start, 14.0, 0.135, 2000, 1.8, 2.5)
    for slot in EDIT["app"]:
        chime(slot["from"] + 0.15, 74, 0.045)
    boom(107.5, 0.45, 50)
    pad([38, 50, 57, 66, 69], 107.5, 7.5, 0.24, 2400, 0.8, 3.0)
    chime(108.1, 74, 0.08, pan=-0.3)
    chime(109.1, 81, 0.07, pan=0.3)


def proof_cues():
    # --- score: D minor, sparse; resolves to a wider chord when the real data arrives
    pad([38, 45, 50], 1.0, 8.0, 0.20, 900, 2.0, 2.0)
    pad([53, 57], 3.0, 6.0, 0.085, 1600, 2.2, 1.8)
    pad([43, 50, 58, 62], 8.4, 5.6, 0.16, 1500, 0.9, 1.6)
    pad([34, 46, 53, 61], 13.4, 3.4, 0.24, 1700, 0.25, 1.2)
    pad([38, 50, 57, 64, 66], 16.2, 6.4, 0.20, 2400, 1.0, 2.2)

    # --- picture-locked effects
    boom(1.25, 0.34, 55)
    whoosh(1.0, 2.4, 0.10, 180, 900, 0.75)
    for k in range(14):  # day counter while pipe B loads
        tick(3.1 + k * 0.17, 0.10, 0.4)
    whoosh(4.6, 1.2, 0.20, 300, 3200, 0.8, (-0.8, -0.3))
    boom(5.45, 0.42, 70)  # pipe A: short exposure arrives
    whoosh(6.55, 1.5, 0.34, 250, 4200, 0.35, (-0.3, 0.5))  # flush
    chime(8.62, 74, 0.13, pan=-0.45)  # two identical results: the same note, left and right
    chime(8.62, 74, 0.13, pan=0.45)
    for k in range(18):
        tick(10.6 + k * 0.155, 0.055 + k * 0.004, (-1) ** k * 0.5)
    whoosh(12.2, 1.35, 0.24, 120, 2600, 0.93)
    boom(13.48, 0.72, 52)
    chime(13.5, 62, 0.11, pan=-0.45)
    chime(13.55, 68, 0.14, pan=0.45)  # a tritone apart: no longer the same
    whoosh(14.7, 2.4, 0.33, 140, 5200, 0.66)  # dive into the ring
    boom(16.45, 0.36, 66)
    chime(16.55, 69, 0.08)
    chime(16.62, 76, 0.06, pan=0.3)
    tick(20.07, 0.5, 0.6)  # the click in the app
    chime(20.22, 78, 0.11, pan=0.45)
    chime(20.34, 81, 0.09, pan=0.55)
    whoosh(20.4, 1.2, 0.09, 200, 1500, 0.8, (0.0, 0.6))


film_cues() if FILM else proof_cues()

# --- room: short synthetic plate reverb, gentle saturation, fades
ir_t = tt(2.4)
ir = np.stack([filt(rng.standard_normal(len(ir_t)), "lowpass", 5200) * np.exp(-ir_t * 2.6) for _ in range(2)], 1)
ir[: int(0.018 * SR)] = 0
ir /= np.sqrt((ir ** 2).sum(0))
wet = np.stack([fftconvolve(mix[:, c], ir[:, c])[: len(mix)] for c in range(2)], 1)
out = filt(mix + 0.42 * wet, "highpass", 28)[: int((T1 - T0) * SR)]
n = len(out)
out *= np.minimum(np.arange(n) / (0.4 * SR), 1)[:, None] * np.clip((n - np.arange(n)) / (0.5 * SR), 0, 1)[:, None]
out = np.tanh(out / np.abs(out).max() * 1.35) * 0.82
with wave.open(sys.argv[1], "wb") as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes((out * 32767).astype("<i2").tobytes())
print("wrote", sys.argv[1], round(n / SR, 2), "s")
