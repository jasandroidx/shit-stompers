"""The train beat for Shit Stompers: a 140 BPM banjo loop, rendered offline.

    python3 drafts/train-beat.py

Writes drafts/train-beat/loop.mp3 and the audition page drafts/train-beat.html.

What changed from the first train-beat draft, all of it synthesis:
  * strings tuned exactly -- the Karplus-Strong period is resampled onto the
    true fractional delay instead of being rounded to a whole sample;
  * banjo head resonances as an EQ curve (1.05 / 2.5 / 4.3 kHz peaks, the
    110-260 Hz mud pulled down) instead of one broad treble lift;
  * chops are hand-muted with their own envelope, not just a short decay;
  * the woodblock is four inharmonic modes plus a click, not two sine tones;
  * a decorrelated room reverb, applied circularly;
  * note tails and reverb tails wrap to the top of the file, so the loop has
    no seam and no fades.

No autoplay anywhere: the page has one big Play button and nothing starts
until a person presses it.
"""
import base64
import pathlib
import subprocess
import wave

import numpy as np

FS = 48000
BPM = 140.0
BARS = 16
BEAT = 60.0 / BPM
TOTAL = BARS * 4 * BEAT
rng = np.random.default_rng(20261129)
OUT = pathlib.Path("drafts/train-beat")
OUT.mkdir(parents=True, exist_ok=True)


def hz(m):
    return 440.0 * 2 ** ((m - 69) / 12.0)


def pluck(freq, dur, damp=0.9975, dark=0.45, pick=0.3, mute=None, vel=1.0):
    """A banjo string. Integer-period Karplus-Strong, then resampled onto the
    exact fractional period so tuning is not rounded to a sample."""
    delay = FS / freq
    n = max(2, int(round(delay)))
    stretch = delay / n                     # >1 means the render is sharp
    exc = rng.uniform(-1, 1, n)
    k = max(1, int(round(n * pick)))
    exc = exc - 0.55 * np.roll(exc, k)      # pluck position notch
    a = float(np.clip(0.25 + 0.6 * dark, 0.05, 0.9))
    for _ in range(2):                      # pick softness
        exc = (1 - a) * exc + a * np.roll(exc, 1)
    exc -= exc.mean()

    total = int(dur * FS) + n
    out = np.zeros(total)
    period = exc.copy()
    i = 0
    while i < total:
        j = min(n, total - i)
        out[i:i + j] += period[:j]
        # one trip round the string: damp plus a little high-end loss
        period = damp * 0.5 * (period + np.roll(period, 1))
        period -= period.mean()             # no DC drift down the loop
        i += n

    m = int(round(total * stretch))
    out = np.interp(np.arange(m) * (1.0 / stretch), np.arange(total), out)
    out = out[:int(dur * FS)]
    if mute:
        t = np.arange(len(out)) / FS
        out *= np.exp(-t / mute)
    out[:int(0.0012 * FS)] *= np.linspace(0, 1, int(0.0012 * FS))
    return out * vel


def woodblock(vel):
    """Four inharmonic modes and a click -- a wooden tick, not a beep."""
    dur = 0.12
    t = np.arange(int(dur * FS)) / FS
    s = np.zeros_like(t)
    for ratio, amp, tau in ((1.0, 1.0, 0.030), (2.36, 0.42, 0.016),
                            (3.91, 0.20, 0.009), (5.2, 0.10, 0.005)):
        s += amp * np.sin(2 * np.pi * 1180 * ratio * t + rng.uniform(0, 6.28)) * np.exp(-t / tau)
    s += 0.55 * rng.normal(0, 1, len(t)) * np.exp(-t / 0.0016)
    return s * 0.5 * vel


class Mix:
    """A buffer whose end is the beginning: every note tail wraps, so the loop
    is periodic by construction and needs no fade at the join."""
    def __init__(self, seconds):
        self.n = int(round(seconds * FS))
        self.buf = np.zeros(self.n)

    def add(self, sig, t):
        i = int(round(t * FS)) % self.n
        n = min(len(sig), self.n)
        sig = sig[:n]
        if i + n <= self.n:
            self.buf[i:i + n] += sig
        else:
            k = self.n - i
            self.buf[i:] += sig[:k]
            self.buf[:n - k] += sig[k:]


CHORDS = {
    "G": dict(bass=43, fifth=50, voicing=[50, 55, 59, 62]),
    "C": dict(bass=48, fifth=55, voicing=[48, 55, 60, 64]),
    "D": dict(bass=50, fifth=57, voicing=[50, 57, 62, 66]),
}
PROG = ["G", "G", "C", "C", "G", "G", "D", "D"] * 2
BAR = 4 * BEAT

mix = Mix(TOTAL)
for bar, name in enumerate(PROG):
    c = CHORDS[name]
    t0 = bar * BAR
    for b in range(4):
        t = t0 + b * BEAT
        accent = 1.0 if b in (0, 2) else 0.86
        # the chop: a four-string cluster rolled over 14 ms, then hand-muted
        for j, midi in enumerate(c["voicing"]):
            mix.add(pluck(hz(midi), 0.40, damp=0.9972, dark=0.30, pick=0.20,
                          mute=0.085, vel=accent * (1 - 0.07 * j) * rng.uniform(0.96, 1.04)),
                    t + j * 0.0045)
        # the chug between the beats: one muted string, deliberately quiet
        mix.add(pluck(hz(67), 0.20, damp=0.9955, dark=0.22, pick=0.32,
                      mute=0.055, vel=0.30 * rng.uniform(0.9, 1.1)), t + BEAT / 2)
        if b == 0:
            mix.add(pluck(hz(c["bass"]), 0.95, damp=0.9988, dark=0.72, pick=0.28,
                          vel=0.92), t)
        if b == 2:
            mix.add(pluck(hz(c["fifth"]), 0.80, damp=0.9988, dark=0.66, pick=0.28,
                          vel=0.70), t)
        mix.add(woodblock(0.17 if b in (0, 2) else 0.11), t)
    # a short run into the turnaround, every eighth bar
    if bar in (7, 15):
        for j, midi in enumerate((62, 64, 66)):
            mix.add(pluck(hz(midi), 0.26, damp=0.996, dark=0.35, pick=0.25,
                          vel=0.34), t0 + 2.5 * BEAT + j * BEAT / 2)

dry = mix.buf.copy()


def body_eq(x):
    """The banjo head and pot: a couple of resonances, no low-end mud."""
    n = len(x)
    f = np.fft.rfftfreq(n, 1 / FS)

    def bell(fc, q, gain_db):
        w = fc / q
        return gain_db * np.exp(-0.5 * ((f - fc) / w) ** 2)

    db = (bell(110, 1.0, -3.0) + bell(260, 1.1, -2.2)
          + bell(1050, 1.5, 2.8) + bell(2500, 1.8, 2.2)
          + bell(4300, 2.0, 1.5) + bell(7600, 2.6, 0.8))
    hp = 1 / (1 + (78 / np.maximum(f, 1.0)) ** 4)   # banjos have no deep bass
    return np.fft.irfft(np.fft.rfft(x) * hp * 10 ** (db / 20), n)


def room(seed, seconds=1.15):
    """A small wooden room, decorrelated per channel, with early reflections."""
    r = np.random.default_rng(seed)
    n = int(seconds * FS)
    t = np.arange(n) / FS
    noise = r.normal(0, 1, n) * np.exp(-t / 0.33)
    out = np.empty(n)
    y = 0.0
    for i in range(n):
        a = 0.45 + 0.50 * (i / n)       # tail darkens as it decays
        y = a * y + (1 - a) * noise[i]
        out[i] = y
    for d, g in ((0.011, 0.55), (0.019, 0.38), (0.029, 0.30),
                 (0.041, 0.22), (0.057, 0.16), (0.079, 0.11)):
        out[int(d * FS)] += g
    return out / np.abs(out).max()


def circular(x, ir):
    """Convolve, then fold the tail back over the top: still a perfect loop."""
    n, m = len(x), len(ir)
    nfft = 1 << int(np.ceil(np.log2(n + m - 1)))
    y = np.fft.irfft(np.fft.rfft(x, nfft) * np.fft.rfft(ir, nfft), nfft)
    out = y[:n].copy()
    tail = y[n:n + m - 1]
    out[:len(tail)] += tail
    return out


wet_l = circular(dry, room(11))
wet_r = circular(dry, room(29))
# Match the room to the dry level first, so "0.16 wet" means the same thing no
# matter how much energy the impulse response happens to carry.
dry_rms = float(np.sqrt((dry ** 2).mean()))
for w in (wet_l, wet_r):
    w *= dry_rms / max(float(np.sqrt((w ** 2).mean())), 1e-9)
left = body_eq(dry + 0.16 * wet_l)
right = body_eq(dry + 0.16 * wet_r)

# A touch of width in the room only; the dry signal stays centred and the two
# channels stay correlated enough to sum to mono without cancelling.
right = right + 0.03 * np.roll(wet_r - wet_l, int(0.0015 * FS))
stereo = np.stack([left, right], 1)
stereo -= stereo.mean(axis=0)

# Loudness: about -17 dBFS RMS, then a soft knee so nothing is squared off.
rms = float(np.sqrt((stereo ** 2).mean()))
stereo *= 10 ** (-17.0 / 20) / max(rms, 1e-9)
peak = float(np.abs(stereo).max())
if peak > 0.80:
    a = np.abs(stereo)
    over = a > 0.70
    stereo[over] = np.sign(stereo[over]) * (0.70 + 0.30 * np.tanh((a[over] - 0.70) / 0.30))
peak = float(np.abs(stereo).max())
stereo *= 0.891 / peak                      # -1.0 dBFS

pcm = (np.clip(stereo, -1, 1) * 32767).astype("<i2")
wav_path = OUT / "loop.wav"
with wave.open(str(wav_path), "wb") as fh:
    fh.setnchannels(2)
    fh.setsampwidth(2)
    fh.setframerate(FS)
    fh.writeframes(pcm.tobytes())

mp3_path = OUT / "loop.mp3"
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(wav_path),
                "-codec:a", "libmp3lame", "-q:a", "3", str(mp3_path)], check=True)

peak_db = 20 * np.log10(max(float(np.abs(stereo).max()), 1e-9))
rms_db = 20 * np.log10(max(float(np.sqrt((stereo ** 2).mean())), 1e-9))
corr = float(np.corrcoef(stereo[:, 0], stereo[:, 1])[0, 1])
mono = stereo.mean(axis=1)
mono_db = 20 * np.log10(max(float(np.sqrt((mono ** 2).mean())), 1e-9))
f = np.fft.rfftfreq(len(stereo), 1 / FS)
centroid = float((f * np.abs(np.fft.rfft(mono))).sum()
                 / np.abs(np.fft.rfft(mono)).sum())
print(f"loop      {len(stereo) / FS:.3f}s  {BARS} bars at {BPM:.0f} BPM  "
      f"{mp3_path.stat().st_size // 1024} KB")
print(f"peak      {peak_db:.2f} dBFS   rms {rms_db:.2f} dBFS   mono rms {mono_db:.2f} dBFS")
print(f"L/R corr  {corr:.3f}   centroid {centroid:.0f} Hz")
print("first samples L:", np.round(stereo[:6, 0], 5).tolist())
print("last  samples L:", np.round(stereo[-6:, 0], 5).tolist())

cards = f"""
  <section class="card">
    <div class="head"><h2>Train beat, rebuilt</h2><span class="bpm">140 BPM</span></div>
    <p class="meta">G major &middot; hand-muted chops + woodblock &middot; {len(stereo) / FS:.1f}s seamless loop</p>
    <button class="play" id="btn-loop">&#9654; Play</button>
    <audio id="loop" controls preload="metadata" src="data:audio/mpeg;base64,{base64.b64encode(mp3_path.read_bytes()).decode()}"></audio>
    <p class="why">The same tune you picked, re-rendered: strings tuned exactly, banjo-head resonances,
      hand-muted chops, a real wooden tick and a small room around it. Tails wrap into the top of
      the file, so it repeats without a seam or a fade.</p>
    <p class="stat">{peak_db:.1f} dBFS peak &middot; {rms_db:.1f} dBFS RMS &middot; {mp3_path.stat().st_size // 1024} KB</p>
  </section>"""

html = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Train beat for Shit Stompers</title>
<style>
  :root{color-scheme:dark}
  body{margin:0;background:#1b1108;color:#f4e6cb;
       font:16px/1.5 "Trebuchet MS",Verdana,sans-serif;padding:28px 20px 48px}
  .wrap{max-width:640px;margin:0 auto}
  h1{margin:0 0 6px;font:700 30px/1.15 Georgia,serif;color:#ffd47a}
  .lede{margin:0 0 8px;color:#cbb08a;font-size:15px}
  .rule{margin:0 0 22px;color:#8d7554;font-size:13px}
  .card{background:#2a1a0b;border:1px solid #563a1c;border-radius:16px;padding:18px 18px 14px}
  .head{display:flex;align-items:baseline;justify-content:space-between;gap:12px}
  h2{margin:0;font:700 21px/1.2 Georgia,serif;color:#ffd47a}
  .bpm{font-size:13px;color:#1b1108;background:#f0a92b;border-radius:999px;padding:3px 10px;font-weight:700}
  .meta{margin:2px 0 14px;color:#b79a72;font-size:13px}
  button.play{width:100%;padding:14px;border:0;border-radius:12px;background:#f0a92b;color:#241505;
       font:700 17px/1 "Trebuchet MS",sans-serif;cursor:pointer}
  button.play:active{transform:translateY(1px)}
  audio{width:100%;margin-top:12px}
  .why{margin:12px 0 4px;font-size:14px;color:#d9c2a0}
  .stat{margin:0;font-size:12px;color:#8d7554}
</style></head>
<body><div class="wrap">
  <h1>The train beat</h1>
  <p class="lede">Same tune, better instrument. This is the one going into the game.</p>
  <p class="rule">Nothing plays on its own. Press the button.</p>
__CARDS__
</div>
<script>
  var a = document.getElementById('loop');
  var b = document.getElementById('btn-loop');
  b.addEventListener('click', function () {
    if (a.paused) a.play(); else a.pause();
  });
  a.addEventListener('play', function () { b.textContent = '\\\\u23F8 Pause'; });
  a.addEventListener('pause', function () { b.textContent = '\\\\u25B6 Play'; });
</script>
</body></html>"""
html = html.replace("__CARDS__", cards)
page = pathlib.Path("drafts/train-beat.html")
page.write_text(html, encoding="utf-8")
print("page      ", page, round(page.stat().st_size / 1024), "KB")
