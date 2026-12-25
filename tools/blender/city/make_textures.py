"""
Stage 2, step 2: paints every picture (texture) of the city. All pictures are our own work, nothing is downloaded.

    pip install numpy opencv-python-headless cairocffi pillow
    python make_textures.py          writes assets/textures/*.jpg

facade_*.jpg   one big picture (atlas) with 64 pieces of wall. A piece is 3.2 m wide and one floor (3 m) high.
               facade_col: colours.  facade_nrm: bumps.  facade_mat: red = how much the colour of the house is mixed in,
               green = roughness, blue = metal
signs.jpg      shop signs with general words (no real shop names), and the names of the landmarks
the others     can be repeated without a seam: asphalt, pavers, ground, grass, soil, roof, tin
"""
import math
import os
import random

import cairocffi as cairo
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "assets", "textures")
FONT = os.path.join(HERE, "assets", "fonts")
S, N = 512, 8                                                       # pixels of one piece, pieces in a row
W, H = 3.2, 3.0                                                     # metres of one piece
rng = np.random.default_rng(5)
rnd = random.Random(5)

# rows of the atlas. building_generator.py uses the same numbers
ROWS = dict(modern=0, plain=1, old=2, brick=3, glass=4, office=5, ground=6, misc=7)


def noise(n, scale, seed=None, stretch=(1, 1)):
    """Soft random pattern from 0 to 1 that repeats without a seam. scale: size of the spots in pixels."""
    r = np.random.default_rng(seed) if seed is not None else rng
    f = np.fft.fft2(r.standard_normal((n, n)))
    k = np.fft.fftfreq(n)
    kx, ky = np.meshgrid(k * stretch[0], k * stretch[1])
    f *= np.exp(-((kx ** 2 + ky ** 2) * (scale * 2.2) ** 2))
    a = np.real(np.fft.ifft2(f))
    a = (a - a.mean()) / (a.std() + 1e-9)
    return np.clip(a * 0.22 + 0.5, 0, 1).astype(np.float32)


def normal_map(h, strength, wrap=True):
    b = cv2.BORDER_WRAP if wrap else cv2.BORDER_REPLICATE
    pad = cv2.copyMakeBorder(h.astype(np.float32), 2, 2, 2, 2, b)
    dx, dy = cv2.Sobel(pad, cv2.CV_32F, 1, 0, ksize=3)[2:-2, 2:-2], cv2.Sobel(pad, cv2.CV_32F, 0, 1, ksize=3)[2:-2, 2:-2]
    n = np.dstack([-dx * strength, dy * strength, np.ones_like(h)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    return n * 0.5 + 0.5


def save(name, a, q=92):
    a = (np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8)
    Image.fromarray(a).save(os.path.join(OUT, name + ".jpg"), quality=q, subsampling=0)


# ------------------------------------------------------------------ one piece of wall

class Piece:
    """Draws in three pictures at the same time: colour, height, and (mix, rough, metal). Metres, y goes up."""

    def __init__(self, col=(0.93, 0.93, 0.92), mix=1.0, rough=0.86, h=0.5):
        self.s = [cairo.ImageSurface(cairo.FORMAT_RGB24, S, S) for _ in range(3)]
        self.c = [cairo.Context(s) for s in self.s]
        for c in self.c:
            c.translate(0, S)
            c.scale(S / W, -S / H)
        self.stain = np.zeros((S, S), np.float32)
        self.rect(0, 0, W, H, col, h, mix, rough, 0)

    def rect(self, x, y, w, h, col, z=0.5, mix=0.0, rough=0.6, metal=0.0):
        for c, v in zip(self.c, (col, (z, z, z), (mix, rough, metal))):
            c.rectangle(x, y, w, h)
            c.set_source_rgb(*v)
            c.fill()

    def line(self, pts, width, col, z=0.5, mix=0.0, rough=0.6, metal=0.0):
        for c, v in zip(self.c, (col, (z, z, z), (mix, rough, metal))):
            c.set_line_width(width)
            c.move_to(*pts[0])
            for p in pts[1:]:
                c.line_to(*p)
            c.set_source_rgb(*v)
            c.stroke()

    def shade(self, x, y, w, h, top, bottom):
        """A soft shadow (0 = none, 1 = black) from top to bottom."""
        g = cairo.LinearGradient(0, y + h, 0, y)
        g.add_color_stop_rgba(0, 0, 0, 0, top)
        g.add_color_stop_rgba(1, 0, 0, 0, bottom)
        self.c[0].rectangle(x, y, w, h)
        self.c[0].set_source(g)
        self.c[0].fill()

    def drip(self, x, y, w, long, k):
        """Rain marks below an edge."""
        a, b = int(x / W * S), max(int(x / W * S) + 2, int((x + w) / W * S))
        t = int((H - y) / H * S)
        n = min(S - t, int(long / H * S))
        if n < 4:
            return
        r = [cv2.GaussianBlur(rng.random((1, b - a)).astype(np.float32), (0, 0), q, borderType=cv2.BORDER_REPLICATE) for q in (1.6, 5, 16)]
        streak = np.clip(0.42 + sum((v - v.mean()) / (v.std() + 1e-6) for v in r) * 0.13, 0, 1)
        self.stain[t:t + n, a:b] = np.maximum(self.stain[t:t + n, a:b], streak * np.linspace(k, 0, n)[:, None])

    def arrays(self, dirt=1.0, seed=0):
        out = []
        for s in self.s:
            s.flush()
            out.append(np.frombuffer(s.get_data(), np.uint8).reshape(S, S, 4)[:, :, 2::-1].astype(np.float32) / 255)
        col, h, mat = out[0].copy(), out[1][:, :, 0].copy(), out[2].copy()
        ao = np.clip((cv2.GaussianBlur(h, (0, 0), 9) - h) * 1.5, 0, 0.5) + np.clip((cv2.GaussianBlur(h, (0, 0), 28) - h) * 0.6, 0, 0.3)
        wall = mat[:, :, 0:1]
        big, fine = noise(S, 55, 100 + seed)[:, :, None], noise(S, 2, 200 + seed)[:, :, None]
        col *= 1 - ao[:, :, None]
        col *= 1 - wall * dirt * (0.10 * big + 0.05 * (fine - 0.5))
        dark = np.array([0.36, 0.35, 0.31], np.float32)
        k = (self.stain * dirt)[:, :, None] * np.clip(wall + 0.25, 0, 1)
        col = col * (1 - k) + col * dark * k
        mat[:, :, 1] = np.clip(mat[:, :, 1] + wall[:, :, 0] * 0.06 * (fine[:, :, 0] - 0.5), 0, 1)
        h += wall[:, :, 0] * 0.012 * (fine[:, :, 0] - 0.5)
        return col, h, mat


ALU, DARK, GLASS = (0.72, 0.74, 0.75), (0.16, 0.17, 0.18), (0.10, 0.145, 0.165)
CURTAIN = [(0.72, 0.66, 0.55), (0.55, 0.62, 0.62), (0.74, 0.60, 0.52), (0.80, 0.78, 0.72), (0.45, 0.52, 0.42)]


def slab(p, col=(0.90, 0.90, 0.89), mix=0.8, h=0.62, tall=0.24):
    p.rect(0, 0, W, tall, col, h, mix, 0.85)
    p.rect(0, tall, W, 0.03, tuple(0.7 * c for c in col), 0.42, mix, 0.9)


def glass(p, x, y, w, h, frame=ALU, panes=2, curtain=None, deep=0.22, bars=None, tint=GLASS):
    """A window with frame, panes, curtain behind the glass and (often in Dhaka) a steel grill in front."""
    p.rect(x - 0.05, y - 0.05, w + 0.10, h + 0.10, (0.80, 0.80, 0.79), 0.40, 0.6, 0.85)
    p.rect(x, y, w, h, tint, deep, 0, 0.07)
    if curtain:
        cw = w * rnd.uniform(0.28, 0.48)
        for a in ([x] if rnd.random() < 0.5 else [x, x + w - cw]):
            n = max(3, int(cw / 0.10))
            for i in range(n):
                f = 0.42 + 0.12 * (i % 2)
                p.rect(a + i * cw / n, y, cw / n, h, tuple(c * f for c in curtain), deep, 0, 0.16)
    p.shade(x, y + h * 0.55, w, h * 0.45, 0.55, 0.0)
    f = 0.055
    for i in range(panes + 1):
        p.rect(x + (w - f) * i / panes, y, f, h, frame, deep + 0.10, 0, 0.38, 0.5)
    for q in (y, y + h - f):
        p.rect(x, q, w, f, frame, deep + 0.10, 0, 0.38, 0.5)
    if bars:
        n = int(h / 0.16)
        for i in range(1, n):
            p.rect(x, y + i * h / n, w, 0.014, bars, deep + 0.18, 0, 0.5, 0.3)
        for i in range(1, 6):
            p.rect(x + i * w / 6, y, 0.014, h, bars, deep + 0.18, 0, 0.5, 0.3)


def ac(p, x, y):
    p.shade(x - 0.02, y - 0.30, 0.86, 0.32, 0.35, 0.0)
    p.rect(x, y, 0.82, 0.55, (0.86, 0.86, 0.84), 0.92, 0, 0.45)
    for c, v in zip(p.c, ((0.25, 0.26, 0.27), (0.80,) * 3, (0, 0.5, 0.2))):
        c.arc(x + 0.30, y + 0.275, 0.21, 0, 7)
        c.set_source_rgb(*v)
        c.fill()
    for i in range(5):
        p.rect(x + 0.58, y + 0.10 + i * 0.08, 0.17, 0.03, (0.6, 0.6, 0.6), 0.86, 0, 0.5)
    p.drip(x + 0.1, y, 0.6, 0.9, 0.6)


def pipe(p, x, col=(0.75, 0.75, 0.73)):
    p.rect(x, 0, 0.09, H, col, 0.75, 0.2, 0.5)
    p.rect(x - 0.02, 1.4, 0.13, 0.05, (0.5, 0.5, 0.5), 0.8, 0, 0.5)
    p.rect(x + 0.09, 0, 0.05, H, (0.6, 0.6, 0.6), 0.45, 0.8, 0.9)


def rail(p, x, w, kind, col):
    """A painted balcony for houses that are far away."""
    p.rect(x, 0.0, w, 0.16, (0.88, 0.88, 0.87), 0.95, 0.8, 0.85)
    if kind == "wall":
        p.rect(x, 0.16, w, 0.80, (0.92, 0.92, 0.91), 0.90, 1.0, 0.85)
        p.rect(x, 0.96, w, 0.07, (0.80, 0.80, 0.79), 0.97, 0.7, 0.8)
        for i in range(4):
            p.rect(x + 0.2 + i * (w - 0.3) / 4, 0.36, (w - 0.7) / 5, 0.36, DARK, 0.62, 0, 0.7)
    else:
        for i in range(int(w / 0.12)):
            p.rect(x + 0.03 + i * 0.12, 0.16, 0.025, 0.82, col, 0.9, 0, 0.45, 0.4)
        p.rect(x, 0.95, w, 0.06, col, 0.95, 0, 0.45, 0.4)
        p.rect(x, 0.52, w, 0.03, col, 0.92, 0, 0.45, 0.4)


def bricks(p, y0=0.0, y1=H):
    c0 = np.array([0.60, 0.31, 0.22])
    for j in range(int(y0 / 0.075), int(math.ceil(y1 / 0.075))):
        for i in range(-1, 14):
            x = i * 0.246 + (0.123 if j % 2 else 0)
            k = rnd.uniform(0.80, 1.14)
            p.rect(x + 0.006, j * 0.075 + 0.006, 0.234, 0.063, tuple(np.clip(c0 * k + rnd.uniform(-0.02, 0.02), 0, 1)), 0.56 + rnd.uniform(-0.02, 0.02), 0.12, 0.88)


def house_row(kind):
    """Eight pieces: 0 window, 1 window + curtain, 2 window + AC, 3 painted balcony, 4 balcony door, 5 bathroom window, 6 wide window, 7 wall + pipe."""
    out = []
    for k in range(8):
        if kind == "brick":
            p = Piece((0.42, 0.36, 0.32), 0.1, 0.9, 0.48)
            bricks(p)
            slab(p, (0.72, 0.70, 0.67), 0.2, 0.62, 0.26)
        elif kind == "old":
            p = Piece((0.86, 0.85, 0.81), 1.0, 0.9)
            slab(p, (0.80, 0.79, 0.75), 0.9, 0.58, 0.18)
        else:
            p = Piece()
            slab(p)
            if kind == "modern":                                      # a coloured band next to the windows
                p.rect(0, 0.27, 0.40, H - 0.27, (0.70, 0.70, 0.69), 0.56, 1.0, 0.85)
                for y in (0.95, 1.63, 2.31):
                    p.rect(0, y, 0.40, 0.02, (0.5, 0.5, 0.5), 0.46, 1.0, 0.9)
        fr = {"modern": DARK, "plain": ALU, "old": (0.36, 0.42, 0.36), "brick": (0.86, 0.86, 0.84)}[kind]
        gr = {"modern": None, "plain": (0.82, 0.82, 0.80), "old": (0.30, 0.33, 0.31), "brick": (0.20, 0.20, 0.20)}[kind]
        x, w = (0.95, 1.65) if kind == "modern" else (0.80, 1.55) if kind != "old" else (1.0, 1.15)
        cur = rnd.choice(CURTAIN)
        if k in (0, 1, 2):
            y, h = 0.95, 1.38
            p.shade(x - 0.2, y + h, w + 0.4, 0.12, 0.35, 0.10)
            glass(p, x, y, w, h, fr, 2, cur if k else None, 0.2, gr)
            p.rect(x - 0.12, y - 0.09, w + 0.24, 0.07, (0.84, 0.84, 0.83), 0.72, 0.7, 0.8)
            p.drip(x - 0.1, y - 0.09, w + 0.2, 0.75, 0.55 if kind == "old" else 0.32)
            p.rect(x - 0.18, y + h + 0.10, w + 0.36, 0.08, (0.88, 0.88, 0.87), 0.82, 0.8, 0.85)
            if kind == "old":                                         # open wooden shutters
                for a in (x - 0.52, x + w + 0.04):
                    p.rect(a, y, 0.48, h, (0.26, 0.40, 0.36), 0.66, 0, 0.7)
                    for i in range(12):
                        p.rect(a + 0.05, y + 0.06 + i * 0.105, 0.38, 0.045, (0.18, 0.30, 0.27), 0.60, 0, 0.7)
            if k == 2:
                ac(p, 2.25 if kind != "modern" else 1.3, 0.30)
        elif k in (3, 4):
            p.rect(0.42, 0.24, 2.36, 2.36, (0.80, 0.80, 0.79), 0.36, 1.0, 0.86)
            glass(p, 0.95, 0.26, 1.75, 2.14, fr, 3, cur, 0.16)
            p.shade(0.42, 1.6, 2.36, 1.0, 0.45, 0.0)
            if k == 3:
                rail(p, 0.32, 2.56, "wall" if kind in ("plain", "brick") else "bars", gr or DARK)
        elif k == 5:
            glass(p, 1.25, 1.62, 0.66, 0.60, fr, 1, None, 0.24, None, (0.42, 0.48, 0.48))
            for i in range(4):
                p.rect(1.28, 1.70 + i * 0.13, 0.60, 0.03, (0.62, 0.68, 0.68), 0.36, 0, 0.2)
            p.drip(1.2, 1.6, 0.8, 1.1, 0.5)
            pipe(p, 2.45)
            pipe(p, 2.62, (0.55, 0.55, 0.53))
        elif k == 6:
            glass(p, 0.45, 0.62, 2.35, 1.78, fr, 4, cur, 0.18, gr if kind != "brick" else None)
            p.rect(0.30, 2.48, 2.65, 0.09, (0.88, 0.88, 0.87), 0.84, 0.8, 0.85)
            p.drip(0.45, 0.55, 2.3, 0.5, 0.3)
        else:
            pipe(p, 2.3)
            p.drip(0.2, 2.9, 2.6, 2.2, 0.55 if kind == "old" else 0.25)
        out.append(p.arrays({"modern": 0.5, "plain": 1.0, "old": 1.9, "brick": 0.9}[kind], ROWS[kind] * 8 + k))
    return out


def glass_row():
    out = []
    for k in range(8):
        tint = [(0.10, 0.17, 0.20), (0.11, 0.19, 0.21), (0.08, 0.14, 0.18), (0.12, 0.20, 0.20)][k % 4]
        p = Piece((0.30, 0.33, 0.35), 0.0, 0.4, 0.5)
        for i in range(2):
            for j, (y, h) in enumerate(((0.05, 0.72), (0.82, 1.28), (2.15, 0.80))):
                f = rnd.uniform(0.80, 1.25)
                p.rect(i * W / 2 + 0.03, y, W / 2 - 0.06, h, tuple(min(1, c * f * (0.8 if j == 0 else 1)) for c in tint), 0.44, 0.0, 0.05, 0.25)
        if k in (2, 5):
            for i in range(9):
                p.rect(0.06, 0.95 + i * 0.13, W / 2 - 0.12, 0.05, (0.55, 0.56, 0.54), 0.44, 0, 0.3)
        for x in (0, W / 2 - 0.03, W - 0.03):
            p.rect(x, 0, 0.06, H, (0.68, 0.70, 0.71), 0.72, 0, 0.32, 0.7)
        for y in (0.0, 0.77, 2.10):
            p.rect(0, y, W, 0.05, (0.62, 0.64, 0.65), 0.66, 0, 0.32, 0.7)
        if k in (3, 7):
            p.rect(0, 0, W, 0.77, (0.80, 0.81, 0.81), 0.60, 0.7, 0.45, 0.1)
        out.append(p.arrays(0.3, 32 + k))
    return out


def office_row():
    out = []
    for k in range(8):
        p = Piece((0.90, 0.90, 0.89), 1.0, 0.7)
        for x in np.arange(0, W, 0.8):
            p.rect(x, 0, 0.012, H, (0.6, 0.6, 0.6), 0.44, 1.0, 0.8)
        p.rect(0, 0.95, W, 1.45, GLASS, 0.24, 0, 0.06, 0.1)
        for i in range(4):
            if rnd.random() < 0.55:
                q = rnd.uniform(0.3, 1.1)
                for j in range(int(q / 0.06)):
                    p.rect(i * 0.8 + 0.05, 2.36 - j * 0.06, 0.70, 0.032, (0.66, 0.66, 0.62), 0.24, 0, 0.25)
        p.shade(0, 1.7, W, 0.70, 0.5, 0.0)
        for i in range(5):
            p.rect(i * 0.8 - 0.03, 0.95, 0.06, 1.45, ALU, 0.40, 0, 0.35, 0.6)
        p.rect(0, 0.88, W, 0.08, (0.80, 0.80, 0.79), 0.70, 0.6, 0.7)
        p.rect(0, 2.40, W, 0.10, (0.84, 0.84, 0.83), 0.86, 0.8, 0.7)
        p.drip(0, 0.88, W, 0.6, 0.25)
        if k in (3, 6):
            for i in range(9):                                        # sun blades
                p.rect(0, 1.0 + i * 0.155, W, 0.05, (0.75, 0.55, 0.40), 0.80, 0.0, 0.6)
        if k == 5:
            ac(p, 0.5, 0.20)
            ac(p, 1.9, 0.20)
        out.append(p.arrays(0.6, 40 + k))
    return out


def goods(p, x, y, w, h, cold=False):
    """Shelves full of things."""
    p.rect(x, y, w, h, (0.36, 0.32, 0.27) if not cold else (0.50, 0.56, 0.56), 0.10, 0, 0.7)
    n = 5
    for j in range(n):
        yy = y + 0.10 + j * (h - 0.1) / n
        p.rect(x, yy - 0.03, w, 0.03, (0.62, 0.54, 0.42) if not cold else (0.85, 0.87, 0.87), 0.18, 0, 0.6)
        a = x + 0.03
        while a < x + w - 0.08:
            b = rnd.uniform(0.05, 0.15)
            c = rnd.choice([(0.72, 0.22, 0.16), (0.85, 0.62, 0.18), (0.20, 0.42, 0.60), (0.26, 0.50, 0.30), (0.88, 0.86, 0.80), (0.62, 0.40, 0.58), (0.86, 0.45, 0.20)])
            p.rect(a, yy, b, rnd.uniform(0.15, (h - 0.1) / n - 0.07), c, 0.15, 0, 0.55)
            a += b + 0.012
    p.shade(x, y, w, h, 0.50, 0.10)


def ground_row():
    """0 closed shutter, 1 grocery, 2 pharmacy, 3 glass shop, 4 garage gate, 5 house door, 6 plain wall, 7 tea shop."""
    out = []
    for k in range(8):
        p = Piece((0.88, 0.88, 0.86), 1.0, 0.86)
        p.rect(0, 0, W, 0.18, (0.55, 0.54, 0.52), 0.62, 0.0, 0.9)
        if k == 0:
            c = (0.42, 0.52, 0.58)
            p.rect(0.25, 0.06, 2.70, 2.42, c, 0.34, 0, 0.45, 0.4)
            for i in range(30):
                p.rect(0.25, 0.06 + i * 0.08, 2.70, 0.03, tuple(v * 0.72 for v in c), 0.27, 0, 0.5, 0.4)
            p.rect(0.25, 0.06, 2.70, 0.10, (0.3, 0.3, 0.3), 0.45, 0, 0.5, 0.4)
            p.rect(1.5, 0.45, 0.22, 0.06, (0.8, 0.8, 0.8), 0.5, 0, 0.3, 0.8)
        elif k in (1, 2, 7):
            goods(p, 0.22, 0.10, 2.76, 2.38, k == 2)
            if k == 7:
                p.rect(0.22, 0.10, 2.76, 2.38, (0.20, 0.15, 0.11), 0.10, 0, 0.8)
                goods(p, 0.4, 1.35, 2.4, 0.9)
                p.rect(0.5, 0.10, 0.75, 1.55, (0.75, 0.16, 0.14), 0.25, 0, 0.3)
                p.rect(0.57, 0.35, 0.61, 1.10, (0.62, 0.70, 0.72), 0.22, 0, 0.1)
            p.rect(0.22, 0.10, 2.76, 0.86, {1: (0.62, 0.46, 0.30), 2: (0.80, 0.84, 0.84), 7: (0.45, 0.32, 0.22)}[k], 0.40, 0, 0.5)
            p.rect(0.18, 0.94, 2.84, 0.07, (0.85, 0.84, 0.80), 0.50, 0, 0.35)
            p.rect(0.22, 2.32, 2.76, 0.18, (0.50, 0.54, 0.56), 0.45, 0, 0.4, 0.5)
        elif k == 3:
            glass(p, 0.20, 0.20, 2.80, 2.28, ALU, 3, None, 0.20, None, (0.16, 0.19, 0.20))
            goods(p, 0.30, 0.30, 0.72, 1.4, True)
            p.rect(1.15, 0.2, 0.9, 2.2, (0.20, 0.24, 0.25), 0.2, 0, 0.06)
            p.rect(1.92, 1.0, 0.04, 0.5, (0.85, 0.85, 0.85), 0.45, 0, 0.2, 0.9)
        elif k == 4:
            p.rect(0.18, 0.04, 2.84, 2.42, (0.12, 0.12, 0.12), 0.10, 0, 0.9)
            for i in range(24):
                p.rect(0.20 + i * 0.12, 0.04, 0.035, 2.42, (0.24, 0.28, 0.30), 0.42, 0, 0.45, 0.6)
            for y in (0.10, 0.90, 1.70, 2.38):
                p.rect(0.18, y, 2.84, 0.07, (0.24, 0.28, 0.30), 0.48, 0, 0.45, 0.6)
            p.rect(1.58, 0.04, 0.06, 2.42, (0.18, 0.2, 0.22), 0.52, 0, 0.45, 0.6)
        elif k == 5:
            p.rect(0.85, 0.05, 1.50, 2.35, (0.75, 0.74, 0.72), 0.62, 0.5, 0.8)
            p.rect(1.02, 0.05, 1.16, 2.18, (0.36, 0.22, 0.14), 0.28, 0, 0.55)
            for a in (1.08, 1.64):
                for y in (0.22, 1.22):
                    p.rect(a, y, 0.46, 0.85, (0.30, 0.18, 0.11), 0.22, 0, 0.55)
            p.rect(0.6, 2.48, 2.0, 0.10, (0.86, 0.86, 0.85), 0.9, 0.7, 0.8)
            glass(p, 0.15, 1.3, 0.45, 0.8, ALU, 1, None, 0.24, (0.8, 0.8, 0.8))
        else:
            glass(p, 0.55, 1.75, 0.80, 0.55, ALU, 2, None, 0.24, (0.3, 0.3, 0.3))
            glass(p, 1.95, 1.75, 0.80, 0.55, ALU, 2, None, 0.24, (0.3, 0.3, 0.3))
            p.drip(0, 1.7, W, 1.2, 0.35)
        if k != 5:
            p.rect(0, 2.62, W, 0.14, (0.84, 0.84, 0.82), 0.66, 0.8, 0.85)
        out.append(p.arrays(1.1, 48 + k))
    return out


def misc_row():
    """0 plain wall, 1 brick wall, 2 tin wall, 3 stained wall, 4 staircase with holes, 5 roof edge, 6 bare concrete, 7 tin wall with window."""
    out = []
    for k in range(8):
        p = Piece()
        if k == 1:
            p = Piece((0.42, 0.36, 0.32), 0.1, 0.9, 0.48)
            bricks(p)
        elif k in (2, 7):
            c = (0.58, 0.60, 0.60)
            p = Piece(c, 0.75, 0.55)
            for i in range(32):
                p.rect(i * 0.1, 0, 0.05, H, tuple(v * 1.12 for v in c), 0.60, 0.75, 0.5, 0.35)
            for x in (0.8, 2.4):
                p.rect(x, 0, 0.02, H, (0.35, 0.33, 0.31), 0.5, 0.5, 0.6)
            if k == 7:
                glass(p, 0.5, 1.2, 0.9, 0.9, (0.35, 0.26, 0.18), 2, None, 0.2, (0.25, 0.2, 0.15))
                p.rect(1.9, 0.0, 0.85, 2.05, (0.42, 0.30, 0.20), 0.55, 0, 0.7)
                p.rect(1.97, 0.1, 0.71, 1.85, (0.34, 0.24, 0.16), 0.48, 0, 0.7)
            p.drip(0, 2.95, W, 2.2, 0.6)
        elif k == 3:
            p.drip(0, 2.98, W, 2.6, 0.6)
            slab(p)
        elif k == 4:
            slab(p)
            p.rect(0.65, 0.35, 1.9, 2.45, (0.75, 0.75, 0.74), 0.6, 1, 0.85)
            for i in range(7):
                for j in range(9):
                    p.rect(0.74 + i * 0.26, 0.44 + j * 0.26, 0.17, 0.17, (0.07, 0.07, 0.07), 0.15, 0, 0.9)
        elif k == 5:
            p.rect(0, 2.55, W, 0.45, (0.80, 0.80, 0.79), 0.75, 0.7, 0.8)
            p.rect(0, 0, W, 0.20, (0.86, 0.86, 0.85), 0.62, 0.8, 0.85)
            p.drip(0, 2.55, W, 2.2, 0.5)
        elif k == 6:
            p = Piece((0.60, 0.59, 0.56), 0.15, 0.9)
            p.rect(0, 0, W, 0.35, (0.55, 0.54, 0.51), 0.66, 0.1, 0.9)
            p.rect(0, 0, 0.35, H, (0.55, 0.54, 0.51), 0.66, 0.1, 0.9)
            bricks(p, 0.38, 1.2)
            p.rect(0.35, 1.2, W, 1.8, (0.14, 0.14, 0.13), 0.1, 0, 0.9)
        out.append(p.arrays({3: 1.8, 0: 1.2}.get(k, 1.4), 56 + k))
    return out


def facade():
    rows = [house_row("modern"), house_row("plain"), house_row("old"), house_row("brick"), glass_row(), office_row(), ground_row(), misc_row()]
    col = np.concatenate([np.concatenate([t[0] for t in r], 1) for r in rows])
    mat = np.concatenate([np.concatenate([t[2] for t in r], 1) for r in rows])
    nrm = np.concatenate([np.concatenate([normal_map(t[1], 1.5, False) for t in r], 1) for r in rows])
    save("facade_col", col, 93)
    save("facade_mat", mat, 90)
    save("facade_nrm", cv2.resize(nrm, (2048, 2048), interpolation=cv2.INTER_AREA), 93)


# ------------------------------------------------------------------ signs

SHOPS = [("ফার্মেসি", "PHARMACY", "1d7a4f", "ffffff"), ("মুদি দোকান", "GROCERY", "b3261e", "ffe9a8"), ("রেস্টুরেন্ট", "RESTAURANT", "8a1c1c", "ffd54a"), ("মোবাইল সার্ভিস", "MOBILE", "1b4f9c", "ffffff"),
         ("চা ঘর", "TEA STALL", "5b3a1e", "ffe0b0"), ("বেকারি", "BAKERY", "c9772b", "fff4dc"), ("লাইব্রেরি", "BOOKS", "23395d", "f4e3b2"), ("টেইলার্স", "TAILORS", "5a2d6e", "ffffff"),
         ("হার্ডওয়্যার", "HARDWARE", "2e2e2e", "ffb52e"), ("সেলুন", "SALOON", "15616d", "ffffff"), ("কাপড় বিতান", "FABRICS", "9c1f52", "ffe6ef"), ("ফটোকপি", "PHOTOCOPY", "f0c419", "1c1c1c"),
         ("ইলেকট্রনিক্স", "ELECTRONICS", "0d3b66", "faf0ca"), ("মিষ্টান্ন ভান্ডার", "SWEETS", "d8482b", "fff3d6"), ("চশমা ঘর", "OPTICS", "e9ecef", "1b4f9c"), ("ডেন্টাল কেয়ার", "DENTAL CARE", "e8f3f1", "0f766e")]
PLACES = [("ভাটারা থানা", "VATARA POLICE STATION", "1d3f8a", "ffffff"), ("ফায়ার সার্ভিস ও সিভিল ডিফেন্স", "BARIDHARA FIRE STATION", "b5121b", "ffffff"),
          ("মাদানী হাসপাতাল", "MADANI HOSPITAL", "f4f6f6", "b5121b"), ("ইউনিমার্ট মেট্রো", "UNIMART METRO", "f6f4ee", "c0261c"),
          ("ফরাজী হাসপাতাল", "FARAZY HOSPITAL", "0f5c4d", "ffffff"), ("ডেসকো", "DESCO", "0b4f8a", "ffe14a"),
          ("জামিয়া মাদানিয়া বারিধারা", "JAMIA MADANIA BARIDHARA", "0f5132", "f5f0dc"), ("আশরাফ টাওয়ার", "ASHRAF TOWER", "3b3b3b", "f2d27a"),
          ("মা ও শিশু ক্লিনিক", "MA O SHISHU CLINIC", "f3f6f8", "9c1f52"), ("ইউআইটিএস", "UITS", "23395d", "ffffff")]
ROADS = [("মাদানী এভিনিউ", "Madani Avenue", "ইউনাইটেড সিটি ও ইউআইইউ", "United City, UIU"), ("নতুন বাজার", "Notun Bazar", "প্রগতি সরণি", "Pragati Sarani")]


def hexa(h):
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def text(dr, box_, s, font, colour, bangla):
    x0, y0, x1, y1 = box_
    size = int((y1 - y0) * 1.0)
    while size > 8:
        f = ImageFont.truetype(os.path.join(FONT, font), size)
        kw = dict(features=None, language="bn") if bangla else {}
        a = dr.textbbox((0, 0), s, font=f, **kw)
        if a[2] - a[0] <= x1 - x0 and a[3] - a[1] <= y1 - y0:
            break
        size -= 2
    dr.text(((x0 + x1) / 2 - (a[0] + a[2]) / 2, (y0 + y1) / 2 - (a[1] + a[3]) / 2), s, font=f, fill=colour, **kw)


def signs():
    """4 x 8 fields of 512 x 128 (a sign of 3.2 x 0.8 m). Rows 0 to 3: shops. Rows 4 to 6: places. Row 7: road signs."""
    im = Image.new("RGB", (2048, 1024), (60, 60, 60))
    dr = ImageDraw.Draw(im)
    bn, la = "HindSiliguri-Bold-bn.ttf", "HindSiliguri-Bold-lat.ttf"
    for k, (b, e, bg, fg) in enumerate(SHOPS + PLACES):
        k = k if k < 16 else k
        x, y = (k % 4) * 512, (k // 4) * 128
        dr.rectangle([x, y, x + 511, y + 127], hexa(bg))
        dr.rectangle([x + 5, y + 5, x + 506, y + 122], outline=hexa(fg), width=2)
        text(dr, (x + 20, y + 14, x + 492, y + 78), b, bn, hexa(fg), True)
        text(dr, (x + 20, y + 86, x + 492, y + 114), e, la, hexa(fg), False)
    for k, (a, b, c, d) in enumerate(ROADS):
        x, y = k * 1024, 7 * 128
        dr.rectangle([x, y, x + 1023, y + 127], (16, 92, 60))
        dr.rectangle([x + 5, y + 5, x + 1018, y + 122], outline=(255, 255, 255), width=3)
        for q, (s, t) in enumerate(((a, b), (c, d))):
            text(dr, (x + 24 + q * 500, y + 16, x + 492 + q * 500, y + 72), s, bn, (255, 255, 255), True)
            text(dr, (x + 24 + q * 500, y + 80, x + 492 + q * 500, y + 112), t, la, (255, 255, 255), False)
    y = 6 * 128                                                     # small signs, 128 x 128: speed 60, speed 80, crossing, bus stop, parking, hospital, no parking, keep left
    la_ = lambda q: ImageFont.truetype(os.path.join(FONT, la), q)
    for k in range(8):
        x = 1024 + k * 128
        c = (x + 64, y + 64)
        round_ = k in (0, 1, 6, 7)
        dr.rectangle([x, y, x + 127, y + 127], (240, 240, 240) if round_ else (24, 84, 160))
        if k in (0, 1):
            dr.ellipse([x + 4, y + 4, x + 123, y + 123], (200, 24, 28))
            dr.ellipse([x + 20, y + 20, x + 107, y + 107], (250, 250, 250))
            dr.text(c, ("60", "80")[k], font=la_(58), fill=(20, 20, 20), anchor="mm")
        elif k in (3, 4, 5):
            dr.text(c, ("BUS", "P", "H")[k - 3], font=la_(52 if k == 3 else 96), fill=(255, 255, 255), anchor="mm")
        elif k == 2:
            dr.polygon([(x + 64, y + 16), (x + 114, y + 104), (x + 14, y + 104)], (255, 255, 255))
            dr.ellipse([x + 57, y + 40, x + 71, y + 54], (20, 20, 20))
            dr.line([(x + 64, y + 54), (x + 62, y + 76)], (20, 20, 20), 8)
            dr.line([(x + 62, y + 74), (x + 50, y + 96)], (20, 20, 20), 6)
            dr.line([(x + 62, y + 74), (x + 76, y + 96)], (20, 20, 20), 6)
        elif k == 6:
            dr.ellipse([x + 4, y + 4, x + 123, y + 123], (200, 24, 28))
            dr.ellipse([x + 18, y + 18, x + 109, y + 109], (28, 74, 150))
            dr.line([(x + 30, y + 30), (x + 98, y + 98)], (200, 24, 28), 14)
        else:
            dr.ellipse([x + 4, y + 4, x + 123, y + 123], (24, 84, 160))
            dr.line([(x + 92, y + 34), (x + 42, y + 84)], (255, 255, 255), 12)
            dr.polygon([(x + 30, y + 96), (x + 36, y + 58), (x + 68, y + 90)], (255, 255, 255))
    im.save(os.path.join(OUT, "signs.jpg"), quality=94, subsampling=0)


def landmark_signs():
    """Eight rows of 1536 x 192 (8 : 1). The words are from photos; emblems and logos are left out on purpose."""
    bn, la, W_ = "HindSiliguri-Bold-bn.ttf", "HindSiliguri-Bold-lat.ttf", 1536
    im = Image.new("RGB", (W_, 1536), (40, 40, 40))
    dr = ImageDraw.Draw(im)
    def row(k, bg):
        dr.rectangle([0, k * 192, W_, k * 192 + 191], hexa(bg))
        return k * 192
    y = row(0, "eeeeea")                                             # gate of the police station
    text(dr, (60, y + 18, 760, y + 116), "ভাটারা থানা", bn, hexa("1d4a86"), True)
    text(dr, (60, y + 126, 760, y + 172), "ঢাকা মেট্রোপলিটন পুলিশ ঢাকা", bn, hexa("1d4a86"), True)
    dr.rectangle([776, y + 20, 780, y + 172], fill=hexa("3b7fc4"))
    text(dr, (800, y + 28, 1480, y + 104), "VATARA POLICE STATION", la, hexa("1d5a46"), False)
    text(dr, (800, y + 122, 1480, y + 164), "Dhaka Metropolitan Police, Dhaka", la, hexa("1d5a46"), False)
    y = row(1, "1d5c46")                                             # porch
    text(dr, (40, y + 10, 1496, y + 62), "বাংলাদেশ পুলিশ ঢাকা মেট্রোপলিটন পুলিশ", bn, (255, 255, 255), True)
    text(dr, (40, y + 68, 1496, y + 142), "ভাটারা থানা", bn, (255, 255, 255), True)
    text(dr, (40, y + 150, 1496, y + 182), "VATARA POLICE STATION", la, (255, 255, 255), False)
    y = row(2, "f3f1e4")                                             # hospital
    text(dr, (80, y + 12, 1456, y + 128), "মাদানী হসপিটাল লি", bn, hexa("0f8a43"), True)
    dr.rectangle([330, y + 140, 1206, y + 180], fill=hexa("0f8a43"))
    text(dr, (350, y + 143, 1186, y + 177), "মাদানী এভিনিউ সংলগ্ন নতুন বাজার ঢাকা", bn, (255, 255, 255), True)
    y = row(3, "b3201c")
    text(dr, (40, y + 14, 1496, y + 112), "ফায়ার সার্ভিস ও সিভিল ডিফেন্স স্টেশন বারিধারা", bn, (255, 255, 255), True)
    text(dr, (40, y + 126, 1496, y + 170), "BARIDHARA FIRE STATION", la, hexa("ffe9a8"), False)
    y = row(4, "4a4d4e")                                             # Unimart: orange and white letters on the grey band, in a plain font (not the logo)
    text(dr, (150, y + 26, 900, y + 166), "UNIMART", la, hexa("f08a24"), False)
    text(dr, (930, y + 40, 1386, y + 156), "METRO", la, (255, 255, 255), False)
    y = row(5, "20262b")
    text(dr, (30, y + 24, 1506, y + 168), "মাদানী হসপিটাল", bn, (255, 255, 255), True)
    y = row(6, "f2f1ec")                                             # name board at the gate of UIU
    text(dr, (40, y + 14, 1496, y + 112), "ইউনাইটেড ইন্টারন্যাশনাল ইউনিভার্সিটি", bn, hexa("14532f"), True)
    text(dr, (40, y + 124, 1496, y + 176), "UNITED INTERNATIONAL UNIVERSITY", la, hexa("d9731a"), False)
    y = row(7, "14663c")                                             # small boards: IN, OUT, GUARD ROOM, PARKING (384 wide each)
    for k, t in enumerate(("IN", "OUT", "GUARD ROOM", "PARKING")):
        dr.rectangle([k * 384 + 8, y + 8, k * 384 + 375, y + 183], outline=(255, 255, 255), width=6)
        text(dr, (k * 384 + 34, y + 34, k * 384 + 350, y + 158), t, la, (255, 255, 255), False)
    im.save(os.path.join(OUT, "signs_landmarks.jpg"), quality=94, subsampling=0)


# ------------------------------------------------------------------ surfaces that repeat

def grey(a, c):
    return a[:, :, None] * np.array(c, np.float32)


def surfaces():
    n = 1024
    f1, f2, f3, f4 = noise(n, 0.7, 1), noise(n, 3, 2), noise(n, 40, 3), noise(n, 140, 4)
    # asphalt, 8 x 8 m: fine stones, soft patches, a few filled cracks
    a = 0.27 + 0.18 * (f1 - 0.5) + 0.06 * (f2 - 0.5) + 0.09 * (f3 - 0.5) + 0.05 * (f4 - 0.5)
    ridge = np.abs(noise(n, 26, 8) - 0.5)
    crack = np.clip(1 - ridge / 0.006, 0, 1) * (noise(n, 90, 9) > 0.60)
    a = a * (1 - 0.40 * crack)
    save("asphalt_col", grey(a, (1.0, 1.0, 1.03)) + 0.012)
    save("asphalt_nrm", normal_map(f1 * 0.6 + f2 * 0.8 - crack * 0.5, 0.9))
    # pavers of the footpath, 4 x 4 m
    col, h = np.zeros((n, n, 3), np.float32), np.zeros((n, n), np.float32)
    bw, bh = n // 16, n // 32
    for j in range(32):
        for i in range(-1, 16):
            x = i * bw + (bw // 2 if j % 2 else 0)
            red = (j // 4) % 4 != 0
            c = np.array((0.52, 0.30, 0.24) if red else (0.55, 0.53, 0.49)) * rnd.uniform(0.86, 1.12)
            for xx in (x, x + n):
                cv2.rectangle(col, (xx + 2, j * bh + 2), (xx + bw - 2, j * bh + bh - 2), c.tolist(), -1)
                cv2.rectangle(h, (xx + 2, j * bh + 2), (xx + bw - 2, j * bh + bh - 2), 0.8 + rnd.uniform(-0.1, 0.1), -1)
    joint = (h == 0)[:, :, None]
    col = np.where(joint, np.array((0.30, 0.28, 0.25), np.float32), col)
    col *= (0.80 + 0.22 * f3 + 0.12 * (f1 - 0.5) + 0.12 * f4)[:, :, None]
    save("pavers_col", col)
    save("pavers_nrm", normal_map(cv2.GaussianBlur(h, (3, 3), 0) + 0.1 * f1, 0.8))
    # calm grey paving in front of the big buildings, 4 x 4 m: blocks of 25 x 12.5 cm, a warm line every 2 m
    col, h = np.zeros((n, n, 3), np.float32), np.zeros((n, n), np.float32)
    r_ = random.Random(11)
    for j in range(32):
        for i in range(-1, 16):
            x = i * bw + (bw // 2 if j % 2 else 0)
            c = np.array((0.50, 0.40, 0.34) if j % 16 == 0 else (0.56, 0.555, 0.54)) * r_.uniform(0.90, 1.08)
            for xx in (x, x + n):
                cv2.rectangle(col, (xx + 1, j * bh + 1), (xx + bw - 2, j * bh + bh - 2), c.tolist(), -1)
                cv2.rectangle(h, (xx + 1, j * bh + 1), (xx + bw - 2, j * bh + bh - 2), 0.8 + r_.uniform(-0.05, 0.05), -1)
    col = np.where((h == 0)[:, :, None], np.array((0.36, 0.355, 0.34), np.float32), col) * (0.84 + 0.18 * f3 + 0.08 * f4)[:, :, None]
    save("paving_col", col)
    save("paving_nrm", normal_map(cv2.GaussianBlur(h, (3, 3), 0) + 0.1 * f1, 0.6))
    # concrete ground between the houses, 8 x 8 m
    g = 0.50 + 0.10 * (f2 - 0.5) + 0.16 * (f3 - 0.5) + 0.12 * (f4 - 0.5) + 0.06 * (f1 - 0.5)
    c = grey(g, (1.0, 0.955, 0.875))
    for q in range(0, n, n // 4):
        c[q:q + 3] *= 0.72
        c[:, q:q + 3] *= 0.72
    save("ground_col", c * (1 - 0.35 * crack)[:, :, None])
    save("ground_nrm", normal_map(f2 * 0.6 + f1 * 0.4, 0.5))
    # grass and soil, 8 x 8 m
    blades = noise(n, 1.0, 11, (1, 2.6))
    gr = np.dstack([0.300 + 0.18 * (blades - 0.5) + 0.07 * (f3 - 0.5), 0.352 + 0.20 * (blades - 0.5) + 0.07 * (f3 - 0.5) + 0.04 * (f4 - 0.5), 0.175 + 0.11 * (blades - 0.5)])
    save("grass_col", gr)
    save("grass_nrm", normal_map(blades + f2 * 0.6, 1.3))
    so = grey(0.42 + 0.16 * (f1 - 0.5) + 0.18 * (f2 - 0.5) + 0.14 * (f3 - 0.5), (1.0, 0.83, 0.62))
    save("soil_col", so)
    # roofs of concrete, 10 x 10 m: lighter lines, water stains
    r = 0.50 + 0.12 * (f2 - 0.5) + 0.05 * (f1 - 0.5)
    stain = np.clip((noise(n, 60, 14) - 0.50) * 3.2, 0, 1) * (0.6 + 0.4 * noise(n, 10, 15))
    r = r * (1 - 0.24 * stain) + 0.05 * (f4 - 0.5)
    c = grey(r, (1.0, 0.965, 0.90))
    save("roof_col", c)
    save("roof_nrm", normal_map(f2 * 0.5 + f1 * 0.4, 0.5))
    # tin roof, 4 x 4 m
    x = np.arange(n) / n * 2 * np.pi * 26
    wave = np.tile((np.sin(x) * 0.5 + 0.5).astype(np.float32), (n, 1))
    rust = np.clip((noise(n, 45, 21, (0.35, 1)) - 0.48) * 3.0, 0, 1) * (0.5 + 0.5 * noise(n, 4, 22))
    base = 0.50 + 0.14 * (wave - 0.5) + 0.08 * (f3 - 0.5)
    c = grey(base, (0.97, 1.0, 1.02)) * (1 - rust[:, :, None] * 0.8) + grey(0.55 + 0.3 * (wave - 0.5), (0.62, 0.36, 0.22)) * rust[:, :, None] * 0.8
    c[: n // 256 * 2] *= 0.6
    c[n // 2: n // 2 + 8] *= 0.6
    save("tin_col", c)
    save("tin_nrm", normal_map(wave, 0.35))
    # yellow and black kerb of the divider, 2 m long
    k = np.zeros((64, 512, 3), np.float32)
    k[:, :256], k[:, 256:] = (0.78, 0.60, 0.10), (0.10, 0.10, 0.10)
    k *= (0.78 + 0.35 * cv2.resize(f2, (512, 64)))[:, :, None]
    save("kerb_col", k)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    facade()
    signs()
    landmark_signs()
    surfaces()
    for f in sorted(os.listdir(OUT)):
        print(f"{f:20}{os.path.getsize(os.path.join(OUT, f)) // 1024:6} KB")
