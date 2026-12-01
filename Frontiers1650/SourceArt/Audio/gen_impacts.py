"""
Handling sounds for dropped / knocked items (neb 2026-11-30: "has sounds when I drop it or move it around").
Modal synthesis, made here (no third-party audio): each impact is a short noise transient exciting a set of damped
resonances, tuned per material. 44.1 kHz mono 16-bit WAV -> SourceArt/Audio/Impact/Impact_<Material>_<n>.wav.

  Wood   hollow knock: low body modes 180-900 Hz, fast decay, woody noise click
  Metal  iron clank: inharmonic partials (bar / bell ratios) 420-4 kHz, long ring
  Soft   sack / leather / cloth thud: low-passed noise, 60 ms, no ring
Run: python3 gen_impacts.py   (numpy, scipy)
"""
import os
import wave

import numpy as np
from scipy.signal import butter, lfilter

SR = 44100
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "Impact")
rng = np.random.default_rng(1650)


def env(n, attack, decay):
    t = np.arange(n) / SR
    return np.minimum(t / attack, 1.0) * np.exp(-t / decay)


def modes(n, freqs, decays, amps):
    t = np.arange(n) / SR
    out = np.zeros(n)
    for f, d, a in zip(freqs, decays, amps):
        out += a * np.sin(2 * np.pi * f * t + rng.uniform(0, 6.28)) * np.exp(-t / d)
    return out


def band(x, lo, hi):
    b, a = butter(2, [lo / (SR / 2), hi / (SR / 2)], btype="band")
    return lfilter(b, a, x)


def low(x, hi):
    b, a = butter(2, hi / (SR / 2), btype="low")
    return lfilter(b, a, x)


def wood(k):
    n = int(SR * 0.35)
    base = rng.uniform(170, 260)
    f = [base, base * 2.31, base * 3.9, base * 5.6, base * 7.1]
    x = modes(n, f, [0.07, 0.045, 0.03, 0.02, 0.012], [1.0, 0.6, 0.4, 0.25, 0.15])
    click = band(rng.normal(size=n), 900, 5000) * env(n, 0.0004, 0.006) * 0.9
    thud = low(rng.normal(size=n), 300) * env(n, 0.001, 0.03) * 1.2
    return x + click + thud


def metal(k):
    n = int(SR * 1.2)
    base = rng.uniform(380, 520)
    ratios = [1.0, 2.76, 5.40, 8.93, 13.34, 1.51 + 0.02 * k]
    x = modes(n, [base * r for r in ratios], [0.45, 0.3, 0.2, 0.12, 0.07, 0.25], [1.0, 0.7, 0.45, 0.3, 0.2, 0.35])
    click = band(rng.normal(size=n), 2000, 9000) * env(n, 0.0003, 0.004) * 0.8
    thud = low(rng.normal(size=n), 250) * env(n, 0.001, 0.04) * 0.9   # the ground it lands on
    return x * 0.8 + click + thud


def soft(k):
    n = int(SR * 0.25)
    x = low(rng.normal(size=n), rng.uniform(500, 800)) * env(n, 0.002, 0.045)
    x += low(rng.normal(size=n), 160) * env(n, 0.002, 0.07) * 1.5
    return x


def write(name, x):
    x = x / (np.max(np.abs(x)) + 1e-9) * 0.89
    fade = np.linspace(1, 0, int(SR * 0.02))
    x[-len(fade):] *= fade
    pcm = (x * 32767).astype(np.int16)
    with wave.open(os.path.join(OUT, name), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


def main():
    os.makedirs(OUT, exist_ok=True)
    for k in range(3):
        write("Impact_Wood_%02d.wav" % (k + 1), wood(k))
        write("Impact_Metal_%02d.wav" % (k + 1), metal(k))
    for k in range(2):
        write("Impact_Soft_%02d.wav" % (k + 1), soft(k))
    print(sorted(os.listdir(OUT)))


if __name__ == "__main__":
    main()
