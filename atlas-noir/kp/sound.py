"""Procedural music bed and sound effects (no samples, no licences needed).

This is a stand-in until a licensed track is chosen: swap it in the episode with
    music: {src: assets/music/track.mp3, gain_db: -18}
instead of
    music: {src: procedural, bpm: 100, hit: <shot id>, gain_db: -18}

The procedural bed is a calm, pulse-driven minor progression in the register of
business explainers: a soft pad, an eighth-note bass pulse, quiet hats, and from
the `hit` shot onwards a light kick. A riser leads into the hit and an impact lands on it.
"""
import numpy as np

SR = 48000


def _env(n, a, r):
    e = np.ones(n, np.float32)
    na, nr = min(int(a * SR), n // 2), min(int(r * SR), n // 2)   # short final segments: scale the ramps down
    if na:
        e[:na] = np.linspace(0, 1, na)
    if nr:
        e[-nr:] *= np.linspace(1, 0, nr)
    return e


def _saw(f, n, phase=0.0):
    t = np.arange(n) / SR
    return (2 * ((f * t + phase) % 1.0) - 1).astype(np.float32)


def note_hz(n):
    return 440.0 * 2 ** ((n - 69) / 12)


# A minor: Am, F, C, G (MIDI notes)
PROG = [(57, 60, 64), (53, 57, 60), (48, 52, 55), (55, 59, 62)]
ROOTS = [45, 41, 36, 43]


def _pad(total, bar):
    n = int(total * SR)
    out = np.zeros(n, np.float32)
    chord_len = 2 * bar
    i = 0
    rng = np.random.default_rng(1)
    while i * chord_len < total:
        c = PROG[i % 4]
        s0 = int(i * chord_len * SR)
        m = min(int((chord_len + 0.6) * SR), n - s0)
        if m <= 0:
            break
        seg = np.zeros(m, np.float32)
        for note in c:
            for det in (-0.06, 0.0, 0.07):
                seg += _saw(note_hz(note) * 2 ** (det / 12), m, rng.random()) * 0.06
        seg *= _env(m, 0.5, 0.8)
        out[s0:s0 + m] += seg
        i += 1
    return _lowpass_fast(out, 900)


def _lowpass_fast(x, fc):
    # FFT brick-ish low-pass with a soft knee: fast and adequate for pads
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    X *= 1 / (1 + (f / fc) ** 4)
    return np.fft.irfft(X, len(x)).astype(np.float32)


def _highpass_fast(x, fc):
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    X *= 1 - 1 / (1 + (f / max(fc, 1)) ** 4)
    return np.fft.irfft(X, len(x)).astype(np.float32)


def _bass(total, bar):
    n = int(total * SR)
    out = np.zeros(n, np.float32)
    step = bar / 8
    t = 0.0
    k = 0
    while t < total:
        root = ROOTS[int(t // (2 * bar)) % 4]
        f = note_hz(root)
        m = int(step * 0.9 * SR)
        s0 = int(t * SR)
        m = min(m, n - s0)
        if m <= 0:
            break
        tt = np.arange(m) / SR
        tone = np.sin(2 * np.pi * f * tt) + 0.3 * np.sin(2 * np.pi * 2 * f * tt)
        e = np.exp(-tt / 0.12).astype(np.float32) * (1.0 if k % 2 == 0 else 0.7)
        out[s0:s0 + m] += np.tanh(1.5 * tone).astype(np.float32) * e * 0.22
        t += step
        k += 1
    return out


def _hats(total, bar, start=0.0):
    n = int(total * SR)
    out = np.zeros(n, np.float32)
    rng = np.random.default_rng(7)
    step = bar / 8
    t = start + step  # offbeats
    while t < total:
        s0 = int(t * SR)
        m = min(int(0.035 * SR), n - s0)
        if m <= 0:
            break
        out[s0:s0 + m] += rng.standard_normal(m).astype(np.float32) * np.exp(-np.arange(m) / (0.008 * SR)) * 0.05
        t += 2 * step
    return _highpass_fast(out, 7000)


def _kicks(total, bar, start):
    n = int(total * SR)
    out = np.zeros(n, np.float32)
    t = start
    while t < total:
        s0 = int(t * SR)
        m = min(int(0.35 * SR), n - s0)
        if m <= 0:
            break
        tt = np.arange(m) / SR
        f = 48 + 70 * np.exp(-tt / 0.03)
        ph = 2 * np.pi * np.cumsum(f) / SR
        out[s0:s0 + m] += (np.sin(ph) * np.exp(-tt / 0.16)).astype(np.float32) * 0.45
        t += bar / 2
    return out


def riser(dur=2.4):
    n = int(dur * SR)
    rng = np.random.default_rng(3)
    x = rng.standard_normal(n).astype(np.float32)
    out = np.zeros(n, np.float32)
    # sweep a band upwards in blocks
    blk = n // 24
    for b in range(24):
        seg = x[b * blk:(b + 1) * blk]
        fc = 300 * (2 ** (b / 4.5))
        seg = _highpass_fast(_lowpass_fast(seg, fc * 1.6), fc)
        out[b * blk:(b + 1) * blk] = seg * (0.15 + 0.85 * b / 23)
    return out * np.linspace(0.05, 1.0, n).astype(np.float32) ** 2 * 0.35


def impact(dur=2.2):
    n = int(dur * SR)
    tt = np.arange(n) / SR
    f = 38 + 60 * np.exp(-tt / 0.05)
    boom = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt / 0.55)
    rng = np.random.default_rng(5)
    noise = _lowpass_fast(rng.standard_normal(n).astype(np.float32), 2500) * np.exp(-tt / 0.09)
    tail = _lowpass_fast(rng.standard_normal(n).astype(np.float32), 1200) * np.exp(-tt / 0.7) * 0.25
    return (np.tanh(1.3 * boom) * 0.8 + noise * 0.5 + tail).astype(np.float32) * 0.8


def whoosh(dur=0.55):
    n = int(dur * SR)
    rng = np.random.default_rng(11)
    x = rng.standard_normal(n).astype(np.float32)
    x = _lowpass_fast(_highpass_fast(x, 500), 5000)
    e = np.sin(np.linspace(0, np.pi, n)) ** 2
    return (x * e * 0.22).astype(np.float32)


def tick(dur=0.06):
    n = int(dur * SR)
    tt = np.arange(n) / SR
    return (np.sin(2 * np.pi * 1800 * tt) * np.exp(-tt / 0.012) * 0.25).astype(np.float32)


SFX = {"whoosh": whoosh, "impact": impact, "tick": tick, "riser": riser}


def music_bed(total, bpm=100, hit=None):
    """Stereo float32 (n, 2). `hit` = seconds where the title lands: riser before,
    impact on it, a 0.3 s drop before it, and kick drum from then on."""
    bar = 4 * 60.0 / bpm
    pad = _pad(total, bar)
    bass = _bass(total, bar)
    hats = _hats(total, bar)
    mono = pad * 1.0 + bass * 0.9 + hats
    if hit is not None:
        # drop everything for 0.3 s before the hit, then kick in
        a, b = int((hit - 0.3) * SR), int(hit * SR)
        mono[a:b] *= np.linspace(1, 0.1, b - a)
        mono += _kicks(total, bar, hit)
    n = len(mono)
    # light stereo width: pad slightly delayed on the right
    d = int(0.012 * SR)
    left = mono
    right = np.concatenate([np.zeros(d, np.float32), mono[:-d]]) * 0.92 + mono * 0.08
    st = np.stack([left, right], 1)
    # 1.5 s fade in, 2 s fade out
    fi, fo = int(1.5 * SR), int(2.0 * SR)
    st[:fi] *= np.linspace(0.3, 1, fi)[:, None]
    st[-fo:] *= np.linspace(1, 0, fo)[:, None]
    peak = np.abs(st).max() or 1
    return (st / peak * 0.7).astype(np.float32)


def sfx_track(total, events):
    """events: [(seconds, kind)] -> stereo float32."""
    n = int(total * SR)
    out = np.zeros(n, np.float32)
    for t, kind in events:
        x = SFX[kind]()
        s0 = int(t * SR) - (len(x) if kind == "riser" else 0)  # risers END at t
        s0 = max(0, s0)
        m = min(len(x), n - s0)
        if m > 0:
            out[s0:s0 + m] += x[:m]
    return np.stack([out, out], 1)


def write_wav(path, st):
    import wave
    a = np.clip(st, -1, 1)
    pcm = (a * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(pcm.shape[1])
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
