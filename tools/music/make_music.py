# The music of the website: one soft loop, composed and played by this script (no samples, no other people's music).
#   python3 make_music.py ../../web/music      needs numpy, scipy and ffmpeg
import os, sys, subprocess, numpy as np
from scipy.signal import lfilter, butter, sosfilt, fftconvolve
SR = 44100; rng = np.random.default_rng(7)
N = dict(C=0, D=2, E=4, F=5, G=7, A=9, B=11)
def hz(n):                                     # 'F#4'
    k = N[n[0]] + (n[1] == '#') - (n[1] == 'b'); return 440 * 2 ** ((k + 12 * (int(n[-1]) + 1) - 69) / 12)
def filt(x, kind, f, o=2): return sosfilt(butter(o, np.array(f) / (SR / 2), kind, output='sos'), x)
def env(n, a, d, s=0.0, r=0.05):
    t = np.arange(n) / SR; e = np.minimum(1, t / max(a, 1e-4)) * (s + (1 - s) * np.exp(-t / d)); k = min(n, int(r * SR)); e[-k:] *= np.linspace(1, 0, k) ** 1.5; return e
T = lambda n: np.arange(n) / SR
# ---- instruments: (frequency, seconds) -> sound
def pluck(f, d, bright=.6, ring=.996):           # a string, like a dotara
    n = int((d + .6) * SR); p = int(SR / f); x = np.zeros(n); b = rng.uniform(-1, 1, p); x[:p] = lfilter([bright], [1, bright - 1], b) - b.mean()
    a = np.zeros(p + 2); a[0] = 1; a[p] = -.5 * ring; a[p + 1] = -.5 * ring; y = lfilter([1], a, x)
    return filt(y, 'high', 90) * env(n, .001, 1.4, 0, .1) * .9
def flute(f, d, soft=1.0):                       # a bansuri: breath, slow vibrato, a small slide into the note
    n = int((d + .12) * SR); t = T(n); vib = 1 + .006 * np.sin(2 * np.pi * 5.1 * t) * np.clip((t - .22) / .35, 0, 1); g = 1 - .028 * np.exp(-t / .045); ph = 2 * np.pi * np.cumsum(f * vib * g) / SR
    y = np.sin(ph) + .32 * np.sin(2 * ph + .4) + .10 * np.sin(3 * ph) + .03 * np.sin(4 * ph); br = filt(rng.normal(0, 1, n), 'band', [max(300, f * .9), min(9000, f * 4)]) * .07
    a = np.clip(t / .07, 0, 1) ** 1.3 * np.clip((d + .12 - t) / .13, 0, 1); return (y * .5 + br) * a * (1 + .08 * np.sin(2 * np.pi * 5.1 * t)) * soft
def keys(f, d):                                  # a soft electric piano
    n = int((d + .5) * SR); t = T(n); m = np.sin(2 * np.pi * f * t) * 1.3 * np.exp(-t / .7) + .35 * np.sin(2 * np.pi * 14 * f * t) * np.exp(-t / .06)
    return (np.sin(2 * np.pi * f * t + m) + .4 * np.sin(2 * np.pi * f * 1.003 * t)) * env(n, .004, 1.3, .05, .4) * .55
def pad(f, d, cut=1400):
    n = int((d + .9) * SR); t = T(n); y = sum(((f * k * t + p) % 1) * 2 - 1 for k, p in ((1, 0), (1.004, .3), (.996, .6), (2.003, .1))) / 4
    a = np.clip(t / .55, 0, 1) * np.clip((d + .9 - t) / .9, 0, 1); return filt(y, 'low', cut) * a * .5
def bass(f, d, dirty=0.0):
    n = int((d + .06) * SR); t = T(n); y = np.sin(2 * np.pi * f * t) + .35 * np.sin(4 * np.pi * f * t) * np.exp(-t / .25)
    if dirty: y += dirty * filt(((f * t) % 1) * 2 - 1, 'low', 900)
    return np.tanh(1.3 * y) * env(n, .004, .8, .35, .05) * .8
def pizz(f, d=.25):
    n = int(.5 * SR); t = T(n); return (np.sin(2 * np.pi * f * t) + .45 * np.sin(4 * np.pi * f * t) * np.exp(-t / .05) + .2 * np.sin(6 * np.pi * f * t) * np.exp(-t / .03)) * env(n, .002, .13) * .9
def vibes(f, d):
    n = int((d + 1.2) * SR); t = T(n); return (np.sin(2 * np.pi * f * t) + .25 * np.sin(2 * np.pi * 4 * f * t) * np.exp(-t / .12)) * env(n, .002, .8) * (1 + .18 * np.sin(2 * np.pi * 4.6 * t)) * .6
def strings(f, d):
    n = int((d + .12) * SR); t = T(n); y = sum(((f * k * t + p) % 1) * 2 - 1 for k, p in ((1, 0), (1.006, .2), (.994, .7), (.5, .4))) / 4; return filt(y, 'low', 2600) * env(n, .02, .35, .5, .08) * .7
def skin(f, d, bend=.25, slap=.5, ring=.22):     # tabla and dhol
    n = int(d * SR); t = T(n); ph = 2 * np.pi * np.cumsum(f * (1 + bend * np.exp(-t / .035))) / SR
    y = np.sin(ph) + .4 * np.sin(2.02 * ph) * np.exp(-t / .08) + .22 * np.sin(3.01 * ph) * np.exp(-t / .05); return (y * np.exp(-t / ring) + slap * filt(rng.normal(0, 1, n), 'band', [900, 6500]) * np.exp(-t / .012)) * .8
def kick(): n = int(.3 * SR); t = T(n); return np.sin(2 * np.pi * np.cumsum(48 + 95 * np.exp(-t / .028)) / SR) * np.exp(-t / .12)
def snare(): n = int(.22 * SR); t = T(n); return (.5 * np.sin(2 * np.pi * 190 * t) * np.exp(-t / .05) + .8 * filt(rng.normal(0, 1, n), 'band', [1200, 8000]) * np.exp(-t / .07)) * .7
def rim(): n = int(.08 * SR); t = T(n); return (np.sin(2 * np.pi * 1650 * t) + .5 * np.sin(2 * np.pi * 820 * t)) * np.exp(-t / .012) * .5
def hat(d=.045): n = int(.16 * SR); t = T(n); return filt(rng.normal(0, 1, n), 'high', 7000) * np.exp(-t / d) * .5
def shaker(): n = int(.09 * SR); t = T(n); return filt(rng.normal(0, 1, n), 'band', [4500, 11000]) * np.sin(np.pi * np.clip(t / .09, 0, 1)) ** 2 * .4
def snap(): n = int(.12 * SR); t = T(n); return filt(rng.normal(0, 1, n), 'band', [1400, 4200]) * (np.exp(-t / .012) + .5 * np.exp(-np.abs(t - .012) / .006)) * .9
# ---- a loop: everything that rings over the end comes back at the start
class Loop:
    def __init__(s, bpm, bars, beats=4): s.b = 60 / bpm; s.n = int(round(bars * beats * s.b * SR)); s.dry = np.zeros((2, s.n)); s.wet = np.zeros((2, s.n)); s.beats = beats; s.sw = 0
    def put(s, beat, x, vol=1.0, pan=0.0, rev=.2):
        if s.sw and abs((beat * 2) % 1) > .4: beat += s.sw
        i = int((beat * s.b + rng.normal(0, .002)) * SR) % s.n; k = (np.arange(len(x)) + i) % s.n; g = np.array([np.cos((pan + 1) * np.pi / 4), np.sin((pan + 1) * np.pi / 4)]) * vol * 1.2
        for c in (0, 1): np.add.at(s.dry[c], k, x * g[c] * (1 - rev * .4)); np.add.at(s.wet[c], k, x * g[c] * rev)
    def line(s, inst, start, notes, vol, pan=0, rev=.25, legato=.95):   # 'A4:1 B4:.5 -:1'
        t = start
        for q in notes.split():
            n, d = q.split(':'); d = float(d)
            if n != '-': s.put(t, inst(hz(n), d * s.b * legato), vol * rng.uniform(.9, 1.05), pan, rev)
            t += d
        return t
    def done(s, name, loud, out, tone=None):
        L = int(1.9 * SR); t = T(L); ir = np.array([filt(rng.normal(0, 1, L) * np.exp(-t / .42) * np.clip(t / .012, 0, 1), 'band', [220, 6000]) for _ in (0, 1)]); ir /= np.sqrt((ir ** 2).sum(1))[:, None]
        y = s.dry.copy()
        for c in (0, 1): w = fftconvolve(np.concatenate([s.wet[c], s.wet[c]]), ir[c])[s.n:2 * s.n]; y[c] += w * 1.1
        z = np.concatenate([y, y, y], 1); z = np.array([filt(c, 'high', 32) for c in z]); z = np.tanh(z / np.sqrt((z ** 2).mean()) * .16 * 1.25) ; z *= loud / np.sqrt((z ** 2).mean()); z = np.clip(z, -.97, .97)
        pre = int(.25 * SR); y = z[:, s.n - pre:2 * s.n + pre]          # a bit more on both sides, so the cut of the loop is exact although mp3 adds silence
        p = subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'f32le', '-ar', str(SR), '-ac', '2', '-i', '-', '-codec:a', 'libmp3lame', '-b:a', '96k', f'{out}/{name}.mp3'], input=y.T.astype('<f4').tobytes(), check=True)
        print(name, round(s.n / SR, 4), 's', 'peak', round(float(np.abs(y).max()), 2)); return s.n / SR
CH = {'D': 'D3 F#3 A3 D4', 'G': 'G2 B3 D4 G4', 'Bm': 'B2 F#3 B3 D4', 'A': 'A2 E3 A3 C#4', 'Em': 'E3 G3 B3 D4', 'C': 'C3 G3 B3 E4', 'F#m': 'F#2 C#3 F#3 A3', 'Dm': 'D3 F3 A3 D4', 'Bb': 'Bb2 F3 Bb3 D4', 'Gm': 'G2 D3 G3 Bb3', 'A7': 'A2 E3 G3 C#4', 'Am': 'A2 E3 A3 C4', 'F': 'F2 C3 F3 A3', 'E7': 'E2 B2 E3 G#3'}
root = lambda c: (c[:2] if len(c) > 1 and c[1] in '#b' else c[0])
def stroll(out):        # the piece of the website: slow and light, no drums. Strings like a dotara, soft piano, warm pad, a far bansuri
    L = Loop(74, 20); L.sw = .02
    for i, c in enumerate('D G D A Bm G Em A D F#m G D Em Bm G A D G A D'.split()):
        o = i * 4; no = CH[c].split()
        for n in no[1:]: L.put(o, pad(hz(n), 4 * L.b, 900), .15, rng.uniform(-.5, .5), .5)
        L.put(o, pad(hz(no[0]), 4 * L.b, 500), .13, 0, .3)
        for k, j in enumerate([0, 2, 3, 1, 2, 3, 1, 2]):
            if (i * 5 + k) % 7 != 3: L.put(o + k * .5, pluck(hz(no[j]) * (2 if j == 0 else 1), .8, .42), (.24 if k % 4 else .32) * rng.uniform(.85, 1.05), -.35, .35)
        for n in no[1:3]: L.put(o + (0 if i % 2 else 2), keys(hz(n) * 2, 2.4 * L.b), .10, .3, .5)
        L.put(o, bass(hz(root(c) + '2'), 2.6 * L.b), .24, 0, .05)
    f = lambda f, d: flute(f, d, .9)
    L.line(f, 8, '-:1 F#5:1 E5:1 D5:1 E5:3 -:1 D5:1 C#5:1 B4:2 A4:3 -:1', .17, .2, .8)
    L.line(f, 32, 'F#5:2 A5:1 F#5:1 E5:3 C#5:1 D5:2 B4:1 A4:1 F#4:3 -:1', .17, .2, .8)
    L.line(f, 56, 'B4:1 D5:1 E5:2 C#5:2 A4:2 D5:3 B4:1 A4:4', .17, .2, .8)
    L.line(vibes, 0, 'A5:1 -:3 B5:1 -:3', .10, .4, .6); L.line(vibes, 24, 'G5:1 B5:1 -:2 E5:1 A5:1 -:2', .10, .4, .6); L.line(vibes, 48, 'E5:1 G5:1 -:2 F#5:1 D5:1 -:2', .10, .4, .6); L.line(vibes, 72, 'E5:1 A5:1 -:2 D5:1 F#5:1 -:2', .10, .4, .6)
    return L.done('stroll', .10, out)
if __name__ == '__main__':
    os.makedirs(sys.argv[1], exist_ok=True); print('seconds', stroll(sys.argv[1]))
