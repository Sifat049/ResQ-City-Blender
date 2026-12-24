"""
Builds the inside of the UIU main building: six floors you can walk through.

    pip install bpy numpy pillow opencv-python-headless
    npm install gltfpack
    git clone https://github.com/mdanikhasan-me/UIU-3D-Packs
    python tools/blender/make_uiu_inside.py UIU-3D-Packs node_modules/gltfpack/cli.js [floor ...]

Rooms and furniture are our own work. The brick, stone, steel and notice-board pictures come from "UIU 3D Packs"
by MD Anik Hasan (mdanikhasan.com), CC BY-NC 4.0. The plan of the rooms is invented; it is not the real plan of UIU.

Every floor is written as models/uiu_in_<n>.glb, and one file, data/uiu_inside.json, tells the game where walls, doors,
furniture, chairs and things to do are. So the picture and the walls you bump into always come from the same script.

The light is real light: Blender (Cycles) lets lamps and windows shine, light bounces, and the result is stored:
  - for floor, walls and ceiling in a picture (light map),
  - for furniture in the corners of the shapes (vertex colours).
The game only shows it, so it costs nothing while playing.
"""
import json
import math
import os
import struct
import subprocess
import sys

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
WEB = os.path.join(HERE, "..", "..", "src", "main", "resources", "static")
TMP = "/tmp/resq-inside"
CS, NX, NY, H, T = 2.8, 13, 9, 3.2, 0.16          # cell size, cells, room height, wall thickness (m)
PPM = 13                                           # light map: pixels per metre
LMW, LMH = 2048, 512
rng = np.random.default_rng(7)

# r: first and last cell (i0, j0, i1, j1). Row 4 is the corridor. The stairs are at 11-12, 5-6.
FLOORS = [
    dict(n="Ground floor", s="G", what="lobby, library, canteen", rooms=[
        dict(r=(0, 0, 3, 8), k="lobby", t="Lobby"), dict(r=(4, 5, 10, 8), k="canteen", t="Canteen"), dict(r=(4, 0, 12, 3), k="library", t="Library")]),
    dict(n="Floor 2", s="2", what="auditorium, study room", rooms=[
        dict(r=(0, 5, 10, 8), k="hall", t="Auditorium"), dict(r=(0, 0, 6, 3), k="study", t="Study room"), dict(r=(7, 0, 12, 3), k="office", t="Teachers")]),
    dict(n="Floor 4", s="4", what="classrooms", rooms=[
        dict(r=(0, 5, 4, 8), k="class", t="Room 401"), dict(r=(5, 5, 10, 8), k="class", t="Room 402"),
        dict(r=(0, 0, 6, 3), k="class", t="Room 403"), dict(r=(7, 0, 12, 3), k="class", t="Room 404")]),
    dict(n="Floor 6", s="6", what="student clubs, seminar", rooms=[
        dict(r=(0, 5, 5, 8), k="seminar", t="Seminar room"), dict(r=(6, 5, 10, 8), k="club", t="Student clubs"),
        dict(r=(0, 0, 6, 3), k="lounge", t="Student lounge"), dict(r=(7, 0, 12, 3), k="class", t="Room 604")]),
    dict(n="Floor 8", s="8", what="computer lab, robotics", rooms=[
        dict(r=(0, 5, 10, 8), k="lab", t="Computer lab"), dict(r=(0, 0, 6, 3), k="robot", t="Robotics lab"), dict(r=(7, 0, 12, 3), k="class", t="Room 804")]),
    dict(n="Floor 10", s="10", what="offices, data lab", rooms=[
        dict(r=(0, 5, 5, 8), k="office", t="CSE Department"), dict(r=(6, 5, 10, 8), k="meeting", t="Meeting room"),
        dict(r=(0, 0, 6, 3), k="data", t="Data lab"), dict(r=(7, 0, 12, 3), k="study", t="Quiet room")]),
]
FLOOR_MAT = dict(way="stone", lobby="stone", canteen="stone2", hall="carpet_red", library="carpet_blue", study="carpet_blue", office="carpet_grey", seminar="carpet_grey",
                 club="wood_floor", lounge="wood_floor", lab="stone2", robot="stone2", data="stone2", meeting="carpet_grey", stairs="stone2")
FLOOR_MAT["class"] = "stone2"
WALL_MAT = dict(lobby="plaster", canteen="cream", hall="dark_wood", library="cream", club="green", lounge="blue", robot="plaster", stairs="plaster")


# ------------------------------------------------------------------ pictures
def font(size, bold=True):
    for f in (["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"] if bold else []) + ["/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]:
        if os.path.exists(f):
            return ImageFont.truetype(f, size)
    return ImageFont.load_default(size)


def noise(w, h, amount, blur=0, seed=1):
    a = np.random.default_rng(seed).normal(0, 1, (h, w)).astype(np.float32)
    if blur:
        a = cv2.GaussianBlur(np.pad(a, 32, mode="wrap"), (0, 0), blur)[32:-32, 32:-32]
        a /= a.std() + 1e-6
    return a[:, :, None] * amount


def flat(rgb, n=256, amount=2.5, blur=0, seed=1):
    return np.clip(np.full((n, n, 3), rgb, np.float32) + noise(n, n, amount, blur, seed), 0, 255)


def wood(rgb, n=512, seed=3, planks=0):
    y = np.arange(n)[:, None] / n
    x = np.arange(n)[None, :] / n
    r = np.random.default_rng(seed)
    a = np.zeros((n, n), np.float32)
    rows = planks or 1
    for p in range(rows):
        s = slice(p * n // rows, (p + 1) * n // rows)
        w = sum(np.sin(2 * np.pi * (k * y[s] * 3 + 0.25 * np.sin(2 * np.pi * x * r.integers(1, 3) + r.uniform(0, 6)) + r.uniform(0, 6))) / k for k in (3, 7, 13, 23))
        a[s] = w * 5 + r.uniform(-9, 9) * (planks > 0)
    a += cv2.GaussianBlur(r.normal(0, 1, (n, n)).astype(np.float32), (41, 1), 9) * 26
    out = np.array(rgb, np.float32) + a[:, :, None] * np.array([1, 0.85, 0.65])
    for p in range(planks):
        out[p * n // rows] *= 0.62
        q = int(r.uniform(0.1, 0.9) * n)
        out[p * n // rows:(p + 1) * n // rows, q] *= 0.62
    return np.clip(out, 0, 255)


def ceiling_tex(n=512):
    a = flat((226, 226, 221), n, 3.5, 0, 5)
    a -= (np.random.default_rng(9).random((n, n, 1)) > 0.985) * 26
    for k in (0, n // 2):
        a[k:k + 4] = (190, 192, 192)
        a[:, k:k + 4] = (190, 192, 192)
        a[(k + 4) % n:(k + 6) % n or n] *= 0.94
    return np.clip(a, 0, 255)


def draw(w, h, bg, fn):
    im = Image.new("RGB", (w, h), bg)
    fn(ImageDraw.Draw(im), w, h)
    return np.array(im, np.float32)


def centre(d, xy, text, f, fill):
    d.text(xy, text, font=f, fill=fill, anchor="mm")


def pic_plate(text, sub=""):
    def f(d, w, h):
        d.rectangle((0, 0, 14, h), fill=(179, 38, 30))
        d.text((34, h * (0.36 if sub else 0.5)), text, font=font(44), fill=(30, 34, 40), anchor="lm")
        d.text((34, h * 0.74), sub, font=font(24, False), fill=(95, 100, 108), anchor="lm")
    return draw(420, 128, (244, 244, 240), f)


def pic_board(kind):
    ink, red, green = (30, 48, 92), (176, 44, 40), (32, 110, 70)

    def f(d, w, h):
        if kind == 0:                                                           # the classes of this very project
            centre(d, (w / 2, 40), "Inheritance", font(36), ink)
            for x, y, t in ((w / 2, 120, "Unit"), (w * 0.2, 250, "FireTruck"), (w / 2, 250, "Ambulance"), (w * 0.8, 250, "PoliceCar")):
                d.rectangle((x - 105, y - 30, x + 105, y + 30), outline=ink, width=4)
                centre(d, (x, y), t, font(28), ink)
                if y > 200:
                    d.line((x, y - 30, w / 2, 154), fill=red, width=4)
            d.text((40, 330), "abstract void step(double dt);", font=font(24, False), fill=green)
        elif kind == 1:
            centre(d, (w / 2, 40), "Threads", font(36), ink)
            for i, t in enumerate(("simulation", "route-worker", "fire-worker", "crowd-worker")):
                y = 110 + i * 62
                d.text((40, y), t, font=font(26, False), fill=ink)
                d.line((290, y + 16, w - 60, y + 16), fill=[red, green, ink, (150, 90, 20)][i], width=6)
                d.ellipse((w - 80 - i * 90, y + 4, w - 56 - i * 90, y + 28), fill=[red, green, ink, (150, 90, 20)][i])
            d.text((40, 350), "synchronized / BlockingQueue", font=font(22, False), fill=red)
        else:
            centre(d, (w / 2, 40), "Client - Server", font(36), ink)
            for x, t in ((w * 0.2, "Browser"), (w * 0.8, "Java server")):
                d.rectangle((x - 110, 130, x + 110, 250), outline=ink, width=4)
                centre(d, (x, 190), t, font(28), ink)
            d.line((w * 0.2 + 112, 170, w * 0.8 - 112, 170), fill=red, width=5)
            d.line((w * 0.2 + 112, 212, w * 0.8 - 112, 212), fill=green, width=5)
            centre(d, (w / 2, 148), "WebSocket", font(22), red)
            d.text((40, 320), "The server decides. The browser draws.", font=font(24, False), fill=green)
    return draw(800, 400, (246, 247, 245), f)


def pic_slide():
    def f(d, w, h):
        for y in range(h):
            d.line((0, y, w, y), fill=(16 + y // 14, 34 + y // 10, 70 + y // 7))
        centre(d, (w / 2, h * 0.3), "Emergency response", font(52), (255, 255, 255))
        centre(d, (w / 2, h * 0.46), "simulated together", font(38, False), (190, 210, 240))
        d.rectangle((w * 0.3, h * 0.62, w * 0.7, h * 0.64), fill=(226, 75, 74))
        centre(d, (w / 2, h * 0.76), "Team Krypton  ·  CSE  ·  UIU", font(28, False), (220, 228, 240))
    return draw(960, 540, (0, 0, 0), f)


def pic_screen(kind):
    r = np.random.default_rng(kind + 40)

    def code(d, w, h):
        d.rectangle((0, 0, w, 20), fill=(52, 56, 66))
        d.rectangle((0, 20, 60, h), fill=(33, 37, 45))
        for i in range(12):
            x = 78 + int(r.integers(0, 4)) * 16
            for _ in range(int(r.integers(1, 4))):
                l = int(r.integers(18, 70))
                d.rectangle((x, 32 + i * 16, x + l, 39 + i * 16), fill=[(198, 120, 221), (97, 175, 239), (152, 195, 121), (229, 192, 123), (171, 178, 191)][int(r.integers(0, 5))])
                x += l + 9

    def chart(d, w, h):
        d.rectangle((0, 0, w, 24), fill=(24, 95, 165))
        for i in range(8):
            v = int(r.integers(30, 130))
            d.rectangle((30 + i * 42, h - 30 - v, 58 + i * 42, h - 30), fill=[(29, 158, 117), (226, 75, 74), (55, 138, 221)][i % 3])
        d.line([(30 + i * 42, int(60 + r.integers(0, 50))) for i in range(9)], fill=(232, 160, 0), width=4)

    def city(d, w, h):
        for i in range(6):
            d.line((0, 20 + i * 42, w, 34 + i * 38), fill=(255, 255, 255), width=5)
            d.line((20 + i * 70, 0, 38 + i * 66, h), fill=(255, 255, 255), width=4)
        for _ in range(9):
            x, y = int(r.integers(10, w - 10)), int(r.integers(10, h - 10))
            d.ellipse((x - 6, y - 6, x + 6, y + 6), fill=[(226, 75, 74), (24, 95, 165), (232, 160, 0)][int(r.integers(0, 3))])
    return draw(384, 224, [(40, 44, 52), (248, 248, 246), (214, 206, 190)][kind % 3], [code, chart, city][kind % 3])


def pic_poster(i):
    P = [((190, 48, 42), "FIRE DRILL", "Stairs, not the lift"), ((24, 95, 165), "ROBOTICS", "Club meeting Sunday"), ((29, 128, 95), "PLANT A TREE", "Green campus week"),
         ((83, 74, 183), "HACKATHON", "24 hours, 5 people"), ((186, 117, 23), "CULTURE NIGHT", "Song, dance, food"), ((44, 62, 80), "CHESS", "Open tournament")]
    c, a, b = P[i % len(P)]

    def f(d, w, h):
        d.rectangle((0, h * 0.62, w, h), fill=tuple(int(v * 0.72) for v in c))
        for k in range(5):
            x, y, s = 40 + k * 52, h * 0.36 + (k * 37 + i * 23) % 60, 22 + (k * 13 + i * 7) % 26
            d.ellipse((x - s, y - s, x + s, y + s), fill=tuple(min(255, int(v + 40 + k * 10)) for v in c))
        centre(d, (w / 2, 52), a, font(30), (255, 255, 255))
        centre(d, (w / 2, h * 0.8), b, font(19, False), (255, 255, 255))
    return draw(300, 420, c, f)


def pic_banner(i):
    c, a, b, t = [((179, 38, 30), "PROJECT", "SHOW", ["Object oriented", "programming", "", "Threads, network,", "database, 3D"]), ((24, 95, 165), "LIBRARY", "OPEN", ["Ground floor", "", "Two books", "on your card", "Read, answer,", "bring them back"]),
                  ((29, 128, 95), "SAFE", "CAMPUS", ["Fire alarm?", "", "Stairs, not", "the lift.", "Meet at the", "green point."])][i % 3]

    def f(d, w, h):
        d.rectangle((0, 0, w, h * 0.34), fill=c)
        centre(d, (w / 2, h * 0.12), a, font(48), (255, 255, 255))
        centre(d, (w / 2, h * 0.21), b, font(48), (255, 255, 255))
        for k, q in enumerate(t):
            centre(d, (w / 2, h * 0.42 + k * 48), q, font(30, False), (40, 44, 50))
        d.rectangle((0, h - 60, w, h), fill=c)
        centre(d, (w / 2, h - 30), "UIU", font(38), (255, 255, 255))
    return draw(330, 740, (246, 246, 242), f)


def pic_books(seed):
    r = np.random.default_rng(seed)

    def f(d, w, h):
        x = 2
        while x < w - 8:
            t, hh = int(r.integers(11, 27)), int(h * r.uniform(0.72, 0.97))
            c = [(140, 47, 46), (45, 84, 130), (52, 104, 72), (176, 137, 60), (92, 66, 122), (120, 118, 112), (38, 46, 60), (196, 188, 168), (150, 88, 48)][int(r.integers(0, 9))]
            c = tuple(int(v * r.uniform(0.85, 1.12)) for v in c)
            if r.random() < 0.06:
                x += t
                continue
            d.rectangle((x, h - hh, x + t, h), fill=c)
            d.line((x, h - hh, x, h), fill=tuple(int(v * 0.6) for v in c), width=2)
            d.rectangle((x + 4, h - hh + 12, x + t - 3, h - hh + 17), fill=(222, 210, 170))
            d.rectangle((x + 4, h - 24, x + t - 3, h - 19), fill=(222, 210, 170))
            x += t + 1
    return draw(640, 128, (32, 26, 21), f)


def pic_menu():
    def f(d, w, h):
        centre(d, (w / 2, 44), "UIU CANTEEN", font(40), (255, 214, 120))
        for i, (a, b) in enumerate((("Cha", "10"), ("Singara", "10"), ("Khichuri", "60"), ("Chicken biryani", "120"), ("Lemon juice", "30"), ("Water", "15"))):
            x, y = 50 + (i % 2) * 420, 110 + (i // 2) * 52
            d.text((x, y), a, font=font(28, False), fill=(240, 240, 236))
            d.text((x + 350, y), b + " tk", font=font(28), fill=(255, 214, 120), anchor="ra")
    return draw(880, 280, (38, 44, 42), f)


def pic_directory():
    def f(d, w, h):
        d.rectangle((0, 0, w, 70), fill=(179, 38, 30))
        centre(d, (w / 2, 36), "WHERE IS WHAT", font(32), (255, 255, 255))
        for i, q in enumerate(reversed(FLOORS)):
            y = 98 + i * 58
            d.rounded_rectangle((26, y, 92, y + 44), 8, fill=(12, 68, 124))
            centre(d, (59, y + 22), q["s"], font(26), (255, 255, 255))
            d.text((112, y + 22), q["what"], font=font(21, False), fill=(36, 40, 46), anchor="lm")
    return draw(480, 460, (246, 246, 242), f)


def pic_sign(text, bg, fg=(255, 255, 255), w=512, h=128, size=62):
    return draw(w, h, bg, lambda d, ww, hh: centre(d, (ww / 2, hh / 2), text, font(size), fg))


def pic_view(n=1024, h=256):
    """What you see through the windows: sky and the houses of the area, out of focus."""
    sky = np.linspace(0, 1, h)[:, None, None]
    a = (1 - sky) * np.array([150, 190, 226], np.float32) + sky * np.array([232, 232, 222], np.float32)
    a = np.repeat(a, n, 1).astype(np.float32)
    r = np.random.default_rng(12)
    for layer, (base, c) in enumerate(((0.55, 208), (0.66, 186))):
        x = 0
        while x < n:
            w, t = int(r.integers(26, 90)), int(h * (base - r.uniform(0, 0.22)))
            col = np.array([c, c - 7, c - 18]) + r.uniform(-16, 12)
            a[t:, x:x + w] = col
            for yy in range(t + 8, h, 14):
                a[yy:yy + 6, x + 5:x + w - 4:9] = col * 0.82
            x += w + int(r.integers(0, 14))
    for x in range(0, n, 7):
        s = int(r.integers(14, 34))
        cv2.circle(a, (x, h - 4), s, tuple(float(v) for v in (104 + r.uniform(-14, 14), 138 + r.uniform(-14, 14), 88)), -1)
    return np.clip(cv2.GaussianBlur(a, (0, 0), 2.6), 0, 255)


def pic_plan(label):
    return pic_sign(label, (12, 68, 124), w=256, h=256, size=130)


# ------------------------------------------------------------------ materials
def load_repo(repo):
    """The pictures that we take from UIU 3D Packs."""
    import bpy
    bpy.ops.wm.open_mainfile(filepath=os.path.join(repo, "models", "United International University - Main Building.blend"))
    out = {}
    for key, name in (("brick", "Surface-8.png"), ("stone", "Surface-18.png"), ("stone2", "Surface-12.png"), ("steel", "Surface-22.png"), ("campus", "Surface-20.png"), ("life", "Surface-21.png")):
        im = bpy.data.images[name]
        w, h = im.size
        a = np.empty(w * h * 4, np.float32)
        im.pixels.foreach_get(a)
        out[key] = np.clip(a.reshape(h, w, 4)[::-1, :, :3] * 255, 0, 255)
    return out


def tint(a, rgb, keep=0.75):
    m = a.mean((0, 1))
    return np.clip((a - m) * keep + np.array(rgb, np.float32), 0, 255)


def materials(repo):
    """name: (picture, size of one picture in metres)"""
    return dict(
        stone=(tint(repo["stone"], (196, 191, 180), 0.85), 2.4), stone2=(tint(repo["stone2"], (168, 168, 162), 1.0), 2.4), brick=(tint(repo["brick"], (158, 88, 68), 1.0), 1.6),
        plaster=(flat((224, 220, 210), 256, 1.0, 1), 2.0), cream=(flat((222, 206, 176), 256, 1.8, 2), 2.0), green=(flat((176, 194, 172), 256, 1.8, 2), 2.0), blue=(flat((172, 188, 204), 256, 1.8, 2), 2.0),
        carpet_red=(flat((116, 40, 42), 256, 9, 0.8, 4), 1.2), carpet_blue=(flat((62, 82, 104), 256, 9, 0.8, 4), 1.2), carpet_grey=(flat((112, 112, 114), 256, 9, 0.8, 4), 1.2),
        wood_floor=(wood((168, 122, 78), 512, 6, 6), 1.8), ceiling=(ceiling_tex(), 1.2),
        wood=(wood((178, 128, 82), 512, 3), 1.6), dark_wood=(wood((104, 70, 48), 512, 4), 1.6), steel=(repo["steel"], 0.8), fabric=(flat((120, 120, 122), 256, 11, 0.7, 8), 0.5))


# ------------------------------------------------------------------ geometry
class Part:
    """Quads of one material. light: 'map' (light map) or 'corner' (vertex colours) or None (shines by itself)."""
    def __init__(self, light):
        self.light, self.p, self.uv, self.lm = light, [], [], []


class Scene:
    def __init__(self, mats):
        self.mats, self.parts, self.pics, self.tf = mats, {}, [], [(0.0, 0.0, 0.0)]
        self.solid, self.seats, self.spots, self.lights, self.charts, self.colours, self.doors, self.free = [], [], [], [], {}, [], [], []

    # --- places: at(x, y, turn) moves what is built inside the "with"
    def at(self, x, y, a=0.0):
        s = self

        class _:
            def __enter__(self):
                ox, oy, oa = s.tf[-1]
                c, n = math.cos(oa), math.sin(oa)
                s.tf.append((ox + x * c - y * n, oy + x * n + y * c, oa + a))

            def __exit__(self, *_):
                s.tf.pop()
        return _()

    def w(self, x, y):
        ox, oy, a = self.tf[-1]
        return ox + x * math.cos(a) - y * math.sin(a), oy + x * math.sin(a) + y * math.cos(a)

    def part(self, name, light):
        return self.parts.setdefault((name, light), Part(light))

    def colour(self, rgb):
        """A plain colour: one small square of the palette picture."""
        c = tuple(int(v) for v in rgb)
        if c not in self.colours:
            self.colours.append(c)
        return self.colours.index(c)

    def quad(self, mat, pts, uv=None, light="corner", lm=None):
        """pts: 4 corners, seen from the front against the clock. mat: a name, a colour (r, g, b) or ('pic', number)."""
        if isinstance(mat, tuple) and mat[0] != "pic":
            i = self.colour(mat)
            uv, mat = [((i % 16 + 0.5) / 16, (i // 16 + 0.5) / 16)] * 4, "palette"
        elif isinstance(mat, tuple):
            x, y, w, h = self.pics[mat[1]][1]
            uv, mat = [(x + w * u, y + h * v) for u, v in (uv or ((0, 1), (1, 1), (1, 0), (0, 0)))], "pics"
        q = self.part(mat, light)
        q.p.append(pts)
        q.uv.append(uv)
        q.lm.append(lm)

    def box(self, mat, x, y, z, sx, sy, sz, a=0.0, tilt=0.0, skip="", light="corner"):
        """A box with its middle at (x, y, z). tilt turns it about its own x axis. skip: faces to leave out (n s e w t b)."""
        size = self.mats[mat][1] if isinstance(mat, str) else 1
        hx, hy, hz = sx / 2, sy / 2, sz / 2
        F = {"s": ((-hx, -hy, -hz), (hx, -hy, -hz), (hx, -hy, hz), (-hx, -hy, hz), sx, sz), "n": ((hx, hy, -hz), (-hx, hy, -hz), (-hx, hy, hz), (hx, hy, hz), sx, sz),
             "e": ((hx, -hy, -hz), (hx, hy, -hz), (hx, hy, hz), (hx, -hy, hz), sy, sz), "w": ((-hx, hy, -hz), (-hx, -hy, -hz), (-hx, -hy, hz), (-hx, hy, hz), sy, sz),
             "t": ((-hx, -hy, hz), (hx, -hy, hz), (hx, hy, hz), (-hx, hy, hz), sx, sy), "b": ((-hx, hy, -hz), (hx, hy, -hz), (hx, -hy, -hz), (-hx, -hy, -hz), sx, sy)}
        ca, sa, ct, st = math.cos(a), math.sin(a), math.cos(tilt), math.sin(tilt)
        for k, (p0, p1, p2, p3, u, v) in F.items():
            if k in skip:
                continue
            pts = []
            for px, py, pz in (p0, p1, p2, p3):
                py, pz = py * ct - pz * st, py * st + pz * ct
                wx, wy = self.w(x + px * ca - py * sa, y + px * sa + py * ca)
                pts.append((wx, wy, z + pz))
            o = (x * 0.37 + y * 0.61) % 1
            uv = [(o, o + v / size), (o + u / size, o + v / size), (o + u / size, o), (o, o)]
            if u < v and k != "t" and k != "b":
                uv = [(b, c) for c, b in uv]                       # the grain runs along the long side
            self.quad(mat, pts, uv, light)

    def tube(self, mat, x, y, z, r, h, n=10, r2=None, top=True):
        r2 = r if r2 is None else r2
        size = self.mats[mat][1] if isinstance(mat, str) else 1
        for i in range(n):
            a, b = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
            P = [self.w(x + math.cos(t) * rr, y + math.sin(t) * rr) for t, rr in ((a, r), (b, r), (b, r2), (a, r2))]
            u = 2 * math.pi * r / n / size
            self.quad(mat, [(*P[0], z), (*P[1], z), (*P[2], z + h), (*P[3], z + h)], [(i * u, h / size), ((i + 1) * u, h / size), ((i + 1) * u, 0), (i * u, 0)])
            if top:
                c = self.w(x, y)
                m = self.w(x + math.cos((a + b) / 2) * r2, y + math.sin((a + b) / 2) * r2)
                self.quad(mat, [(*c, z + h), (*P[3], z + h), (*m, z + h), (*P[2], z + h)], [(0, 0), (0.1, 0), (0.1, 0.1), (0, 0.1)])

    def picture(self, array):
        """Adds a picture to the atlas of this floor and returns its number."""
        for i, (a, _) in enumerate(self.pics):
            if a is array:
                return ("pic", i)
        self.pics.append((array, None))
        return ("pic", len(self.pics) - 1)

    def frame(self, pic, x, y, z, w, h, a, light="corner", edge=(60, 60, 62), depth=0.03):
        """A picture on a wall. a: direction in which it looks (0 = south, against the clock)."""
        with self.at(x, y, a):
            P = [self.w(-w / 2, -depth), self.w(w / 2, -depth)]
            self.quad(pic, [(*P[0], z - h / 2), (*P[1], z - h / 2), (*P[1], z + h / 2), (*P[0], z + h / 2)], None, light)
            if edge:
                e = 0.03
                for bx, bz, sx, sz in ((0, z - h / 2 - e / 2, w + 2 * e, e), (0, z + h / 2 + e / 2, w + 2 * e, e), (-w / 2 - e / 2, z, e, h), (w / 2 + e / 2, z, e, h)):
                    self.box(edge, bx, -depth / 2 - 0.004, bz, sx, depth + 0.008, sz, skip="n")

    def block(self, x0, y0, x1, y1, tall=False):
        """Something you cannot walk through."""
        P = [self.w(*p) for p in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
        X, Y = [p[0] for p in P], [p[1] for p in P]
        self.solid.append([round(min(X), 2), round(min(Y), 2), round(max(X), 2), round(max(Y), 2), int(tall)])

    def seat(self, x, y, a=0.0, look="student", h=0.45):
        """A chair on which a person may sit; a = direction in which they look (0 = north, against the clock)."""
        wx, wy = self.w(x, y)
        self.seats.append([round(wx, 2), round(wy, 2), round(self.tf[-1][2] + a, 3), look, h])

    def stand(self, x, y, a, look, say=None):
        wx, wy = self.w(x, y)
        self.seats.append([round(wx, 2), round(wy, 2), round(self.tf[-1][2] + a, 3), look, 0])

    def spot(self, kind, x, y, r=1.6):
        wx, wy = self.w(x, y)
        self.spots.append([kind, round(wx, 2), round(wy, 2), r])

    def lamp(self, x, y, w=1.2, d=0.6, power=1.0, z=H):
        wx, wy = self.w(x, y)
        P = [(wx - w / 2, wy + d / 2), (wx + w / 2, wy + d / 2), (wx + w / 2, wy - d / 2), (wx - w / 2, wy - d / 2)]
        self.quad((255, 253, 246), [(px, py, z - 0.012) for px, py in P], None, None)
        for sx, sy, bw, bd in ((0, d / 2, w + 0.06, 0.03), (0, -d / 2, w + 0.06, 0.03), (w / 2, 0, 0.03, d), (-w / 2, 0, 0.03, d)):
            ox, oy, oa = self.tf[-1]
            self.tf.append((0, 0, 0))
            self.box((206, 206, 202), wx + sx, wy + sy, z - 0.012, bw, bd, 0.024, skip="t", light=None)
            self.tf.pop()
        self.lights.append((wx, wy, z - 0.03, w, d, power, "down"))


# ------------------------------------------------------------------ furniture (front = -y, unless a chair: it looks to +y)
STEEL, DARK, WHITE, GREY = (150, 154, 158), (44, 47, 52), (232, 232, 228), (120, 124, 128)


def legs(s, w, d, h, mat=DARK, t=0.035):
    for x in (-w / 2 + t, w / 2 - t):
        for y in (-d / 2 + t, d / 2 - t):
            s.box(mat, x, y, h / 2, t, t, h, skip="tb")


def chair(s, x, y, a=0.0, col=(38, 74, 122), look="student", sit=True):
    with s.at(x, y, a):
        s.box(col, 0, 0, 0.45, 0.43, 0.42, 0.035)
        s.box(col, 0, -0.215, 0.71, 0.42, 0.03, 0.3, tilt=0.14)
        for q in (-0.19, 0.19):
            s.box(STEEL, q, 0.17, 0.22, 0.025, 0.025, 0.44, skip="tb")
            s.box(STEEL, q, -0.19, 0.31, 0.025, 0.025, 0.62, skip="tb", tilt=0.06)
        if sit:
            s.seat(0, 0.0, 0, look)


def office_chair(s, x, y, a=0.0, look="staff", sit=True):
    with s.at(x, y, a):
        s.box(DARK, 0, 0, 0.47, 0.48, 0.46, 0.08)
        s.box(DARK, 0, -0.25, 0.84, 0.45, 0.06, 0.56, tilt=0.1)
        s.tube(STEEL, 0, 0, 0.1, 0.03, 0.34, 6, top=False)
        for k in range(5):
            t = k * 2 * math.pi / 5
            s.box(DARK, math.cos(t) * 0.14, math.sin(t) * 0.14, 0.07, 0.28, 0.045, 0.04, a=t)
        for q in (-0.26, 0.26):
            s.box(DARK, q, -0.02, 0.68, 0.05, 0.28, 0.03)
            s.box(DARK, q, -0.06, 0.57, 0.03, 0.04, 0.2, skip="tb")
        if sit:
            s.seat(0, 0.02, 0, look, 0.5)


def monitor(s, x, y, z, a, pic, w=0.54):
    with s.at(x, y, a):
        s.box(DARK, 0, 0.02, z + 0.3, w, 0.03, w * 0.6)
        s.quad(pic, [(*s.w(-w / 2 + 0.012, 0.004), z + 0.3 - w * 0.285), (*s.w(w / 2 - 0.012, 0.004), z + 0.3 - w * 0.285), (*s.w(w / 2 - 0.012, 0.004), z + 0.3 + w * 0.285), (*s.w(-w / 2 + 0.012, 0.004), z + 0.3 + w * 0.285)], None, None)
        s.box(DARK, 0, 0.05, z + 0.08, 0.05, 0.03, 0.16, skip="tb")
        s.box(DARK, 0, 0.05, z + 0.008, 0.22, 0.16, 0.016, skip="b")


def plant(s, x, y, h=1.5, seed=0, solid=True):
    r = np.random.default_rng(seed + 100)
    with s.at(x, y, r.uniform(0, 3)):
        s.tube((196, 190, 178), 0, 0, 0, 0.17, 0.38, 10, 0.22)
        s.tube((60, 46, 34), 0, 0, 0.36, 0.19, 0.01, 8)
        for k in range(17):
            t, up, ln = k * 2.4, h * r.uniform(0.25, 0.62), h * r.uniform(0.3, 0.5)
            g = tuple(int(v * r.uniform(0.75, 1.2)) for v in (58, 112, 58))
            c, n, wd = math.cos(t), math.sin(t), r.uniform(0.05, 0.09)
            P = [(0.03 * c, 0.03 * n, 0.36), (ln * 0.45 * c, ln * 0.45 * n, 0.36 + up), (ln * 0.8 * c, ln * 0.8 * n, 0.36 + up * 0.93)]
            for (ax, ay, az), (bx, by, bz), w0, w1 in ((P[0], P[1], 0.015, wd), (P[1], P[2], wd, 0.008)):
                q = [(*s.w(ax + n * w0, ay - c * w0), az), (*s.w(ax - n * w0, ay + c * w0), az), (*s.w(bx - n * w1, by + c * w1), bz), (*s.w(bx + n * w1, by - c * w1), bz)]
                s.quad(g, q)
                s.quad(g, q[::-1])
        if solid:
            s.block(-0.2, -0.2, 0.2, 0.2)


def sofa(s, x, y, a, w=1.9, col=(140, 58, 48)):
    with s.at(x, y, a):                                                        # looks to +y
        dark = tuple(int(v * 0.85) for v in col)
        s.box(dark, 0, 0, 0.22, w, 0.8, 0.26)
        n = max(1, round(w / 0.7))
        for k in range(n):
            u = -w / 2 + 0.14 + (w - 0.28) * (k + 0.5) / n
            s.box(col, u, 0.06, 0.41, (w - 0.28) / n - 0.02, 0.62, 0.14)
            s.box(col, u, -0.27, 0.64, (w - 0.28) / n - 0.02, 0.16, 0.4, tilt=0.12)
            s.seat(u, 0.02, 0, "student", 0.46)
        for q in (-1, 1):
            s.box(dark, q * (w / 2 - 0.07), 0, 0.4, 0.14, 0.8, 0.36)
        s.box(dark, 0, -0.37, 0.5, w, 0.08, 0.5)
        s.block(-w / 2, -0.42, w / 2, 0.36)


def desk(s, x, y, a=0.0, w=1.1, d=0.48, h=0.74, top="wood", panel=True, solid=True):
    """The user sits on the -y side and looks to +y."""
    with s.at(x, y, a):
        s.box(top, 0, 0, h - 0.015, w, d, 0.03)
        legs(s, w - 0.06, d - 0.04, h - 0.03)
        if panel:
            s.box(GREY, 0, d / 2 - 0.05, h - 0.2, w - 0.12, 0.012, 0.3)
        if solid:
            s.block(-w / 2, -d / 2, w / 2, d / 2)


def shelf(s, x, y, a, books, w=1.9, h=2.05, d=0.42, solid=True):
    """A book shelf with books on both sides."""
    with s.at(x, y, a):
        for q in (-1, 1):
            s.box("dark_wood", q * (w / 2 - 0.02), 0, h / 2, 0.04, d, h, skip="b")
        s.box("dark_wood", 0, 0, h - 0.02, w - 0.08, d, 0.04)
        s.box("dark_wood", 0, 0, 0.06, w - 0.08, d, 0.12, skip="b")
        n = 5
        gap = (h - 0.16) / n
        for k in range(n):
            z = 0.12 + k * gap
            if k:
                s.box("dark_wood", 0, 0, z - 0.012, w - 0.08, d, 0.024)
            for side in (0, math.pi):
                with s.at(0, 0, side):
                    P = [s.w(-w / 2 + 0.04, -d / 2 + 0.06), s.w(w / 2 - 0.04, -d / 2 + 0.06)]
                    top = z + min(gap - 0.05, 0.3)
                    s.quad(books[int(rng.integers(0, len(books)))], [(*P[0], z), (*P[1], z), (*P[1], top), (*P[0], top)])
        if solid:
            s.block(-w / 2, -d / 2, w / 2, d / 2, True)


def board(s, x, y, a, pic, w=3.6, h=1.5, z=1.55, slide=None):
    s.frame(pic, x, y, z, w, h, a, edge=(176, 180, 184))
    with s.at(x, y, a):
        s.box((176, 180, 184), 0, -0.07, z - h / 2 - 0.04, w * 0.6, 0.09, 0.02)


def projector(s, x, y):
    s.box((236, 236, 234), x, y, H - 0.42, 0.34, 0.28, 0.12)
    s.tube(GREY, x, y, H - 0.36, 0.02, 0.36, 6, top=False)


def aircon(s, x, y, a):
    with s.at(x, y, a):
        s.box((238, 238, 236), 0, -0.12, 2.75, 1.05, 0.24, 0.3)
        s.box((190, 194, 196), 0, -0.245, 2.65, 0.9, 0.012, 0.05)


def fan(s, x, y):
    s.tube((226, 226, 222), x, y, H - 0.5, 0.012, 0.5, 6, top=False)
    s.tube((226, 226, 222), x, y, H - 0.56, 0.1, 0.09, 10)
    for k in range(3):
        t = k * 2 * math.pi / 3 + 0.4
        s.box((214, 212, 206), x + math.cos(t) * 0.42, y + math.sin(t) * 0.42, H - 0.52, 0.66, 0.13, 0.012, a=t)


# ------------------------------------------------------------------ rooms: u = along the room, v = from the corridor to the far wall
def far_from_door(u, v, du, r=1.25):
    return math.hypot(u - du, v - 0.3) > r + 0.5


def room_class(s, q, W, D, du, P):
    i = P["count"] = P.get("count", -1) + 1
    board(s, W / 2 - 1.2, D - T / 2, 0, P["boards"][i % 3])
    s.frame(P["slide"], W / 2 + 2.5, D - T / 2, 1.75, 2.4, 1.35, 0, None, (40, 42, 46))
    projector(s, W / 2 + 2.5, D - 3.6)
    desk(s, W / 2 + 2.2, D - 1.75, math.pi, 1.5, 0.65, 0.76, "dark_wood")
    office_chair(s, W / 2 + 2.2, D - 1.1, math.pi, "teacher", False)
    s.stand(W / 2 - 1.6, D - 1.25, math.pi, "teacher", None)
    s.spot("class", W / 2 - 1.6, D - 2.1, 2.2)
    pair, u = 3.2, 0.95
    n = int((W - 1.1) // pair)
    u0 = (W - (n * pair - 1.0)) / 2
    for r in range(4):
        v = D - 3.7 - r * 1.62
        if v < 1.5:
            break
        for k in range(n):
            for e in (0, 1):
                u = u0 + k * pair + 0.55 + e * 1.12
                if not far_from_door(u, v - 0.5, du):
                    continue
                desk(s, u, v, 0, 1.06, 0.46, 0.74)
                chair(s, u, v - 0.5, 0, [(38, 74, 122), (150, 60, 46), (52, 104, 84), (96, 82, 124)][i % 4])
                s.block(u - 0.24, v - 0.72, u + 0.24, v - 0.2)
                if rng.random() < 0.4:
                    s.box((238, 236, 228), u - 0.12, v, 0.75, 0.2, 0.28, 0.02, a=rng.uniform(-0.3, 0.3))
                elif rng.random() < 0.4:
                    s.box((40, 44, 50), u + 0.05, v, 0.75, 0.32, 0.22, 0.018)
    s.spot("class", du, 1.7, 1.5)
    for u in (W * 0.27, W * 0.73):
        for v in (D * 0.3, D * 0.66):
            fan(s, u, v)
    aircon(s, T / 2 + 0.0, D * 0.55, math.pi / 2)
    s.frame(P["posters"][i % 6], W - T / 2, D * 0.42, 1.65, 0.6, 0.84, -math.pi / 2)
    plant(s, W - 0.45, D - 0.5, 1.3, i)
    P["lamps"](W, D, 3, 2)


def room_hall(s, q, W, D, du, P):
    s.box("wood_floor", W / 2, D - 1.35, 0.17, W - T, 2.5, 0.34, skip="bn")
    s.block(0.1, D - 2.6, W - 0.1, D)
    s.frame(P["slide"], W / 2, D - T / 2, 1.95, 3.8, 2.13, 0, None, (28, 28, 30))
    for e in (-1, 1):
        for k in range(7):
            s.box((120, 28, 32), W / 2 + e * (2.35 + k * 0.17), D - 0.2 - 0.05 * (k % 2), 1.75, 0.16, 0.08, 2.8, skip="tb")
    with s.at(W / 2 + 3.9, D - 1.9, 0):
        s.box("dark_wood", 0, 0, 0.34 + 0.55, 0.62, 0.45, 1.1)
        s.box("dark_wood", 0, -0.04, 1.46, 0.72, 0.52, 0.04, tilt=0.2)
        s.tube(DARK, 0.1, 0.1, 1.46, 0.008, 0.3, 5)
    s.spot("class", W / 2 + 2.6, D - 3.1, 1.9)
    for r in range(5):
        v = D - 3.9 - r * 1.05
        if v < 1.3:
            break
        for k in range(int((W - 3.4) // 0.62)):
            u = 0.75 + k * 0.62
            if u > W / 2 - 0.75:
                u += 1.5
            if u > W - 0.7 or not far_from_door(u, v, du):
                continue
            with s.at(u, v):
                s.box((128, 34, 38), 0, 0.02, 0.43, 0.5, 0.46, 0.12)
                s.box((128, 34, 38), 0, -0.24, 0.76, 0.5, 0.1, 0.62, tilt=0.1)
                s.box((52, 34, 28), 0.29, 0, 0.6, 0.06, 0.44, 0.04)
                s.box((52, 34, 28), 0.29, 0, 0.29, 0.05, 0.3, 0.58, skip="tb")
                s.seat(0, 0.0, 0, "student", 0.5)
                s.block(-0.3, -0.3, 0.34, 0.26)
    P["lamps"](W, D - 2, 4, 2, 0.75)
    s.lights.append((*s.w(W / 2, D - 2.0), H - 0.1, 3.5, 0.4, 0.7, "down"))


SHELVES = ("COMPUTER SCIENCE", "NETWORKS", "SAFETY", "STORIES", "BANGLADESH", "MAGAZINES")


def room_library(s, q, W, D, du, P):
    # the way in: two gates that ring when a book was not written on your card
    for u in (du - 0.95, du + 0.95):
        s.box((214, 218, 222), u, 1.55, 0.8, 0.07, 0.62, 1.6, skip="b")
        s.box((24, 95, 165), u, 1.55, 1.63, 0.075, 0.64, 0.06)
        s.block(u - 0.06, 1.2, u + 0.06, 1.9)
    # the desk: here a book is written on your card and brought back
    c = du + 5.0
    s.box("dark_wood", c, 2.3, 0.52, 4.6, 0.7, 1.04, skip="b")
    s.box((214, 210, 202), c, 2.33, 1.07, 4.8, 0.86, 0.06)
    for k in range(18):
        s.box("wood", c - 2.15 + k * 0.253, 2.66, 0.52, 0.12, 0.03, 0.98, skip="tb")
    s.block(c - 2.4, 1.9, c + 2.4, 2.8)
    monitor(s, c - 1.0, 2.2, 1.1, 0, P["screens"][1], 0.46)
    monitor(s, c + 1.3, 2.2, 1.1, 0, P["screens"][2], 0.46)
    for k in range(4):
        s.box([(140, 47, 46), (45, 84, 130), (52, 104, 72), (176, 137, 60)][k], c + 0.2, 2.36, 1.125 + k * 0.045, 0.21, 0.29, 0.042, a=0.2 * k - 0.3)
    s.box((60, 64, 70), c - 0.35, 2.42, 1.13, 0.16, 0.1, 0.06)                 # the scanner
    s.stand(c - 0.6, 1.35, 0, "librarian")
    s.stand(c + 1.5, 1.35, 0, "librarian")
    s.spot("desk", c, 3.45, 2.3)
    s.frame(P["desk"], c, 2.8, 2.55, 3.4, 0.42, math.pi, None, (24, 60, 110))
    for u in (c - 1.65, c + 1.65):
        s.tube(STEEL, u, 2.82, 2.7, 0.012, H - 2.7, 5, top=False)
    # new books, next to the way in
    with s.at(du - 3.4, 2.2, math.pi):
        s.box("dark_wood", 0, 0, 0.45, 2.4, 0.6, 0.9, skip="b")
        s.box("dark_wood", 0, 0.24, 1.3, 2.4, 0.06, 0.9, skip="b")
        s.frame(P["newbooks"], 0, 0.2, 1.62, 2.1, 0.26, 0, edge=None)
        for k in range(7):
            s.box([(190, 60, 50), (44, 92, 140), (240, 200, 90), (52, 104, 84), (120, 80, 150), (230, 120, 60), (70, 76, 84)][k], -0.96 + k * 0.32, 0.12, 1.06, 0.22, 0.03, 0.3, tilt=0.25)
        s.block(-1.2, -0.35, 1.2, 0.35, True)
    s.spot("library", du - 3.4, 3.1, 1.3)
    # two computers to look for a book
    bench(s, 3.0, 1.75, 3, P)
    # shelves on the left, two blocks with a way between them
    n = 0
    for v in (D - 0.75, D - 2.75, D - 4.75):
        for b, u0 in enumerate((1.45, 7.1)):
            for k in range(2):
                shelf(s, u0 + k * 1.92, v, 0, P["books"])
                s.spot("library", u0 + k * 1.92, v - 0.95, 1.05)
            s.frame(P["shelf"][n % 6], u0 + 0.96, v - 0.23, 2.22, 1.9, 0.24, 0, edge=None)
            n += 1
    # tables to read on the right
    for u in np.arange(du + 1.4, W - 1.4, 3.35):
        for v in (D - 5.2, D - 2.4):
            s.box("wood", u, v, 0.735, 2.3, 1.1, 0.04)
            for e in (-1, 1):
                s.box("dark_wood", u + e * 1.0, v, 0.36, 0.07, 0.9, 0.7, skip="tb")
                s.tube(DARK, u + e * 0.55, v, 0.755, 0.05, 0.015, 8)
                s.tube(DARK, u + e * 0.55, v, 0.77, 0.01, 0.3, 5, top=False)
                s.box((32, 104, 72), u + e * 0.55, v, 1.09, 0.34, 0.16, 0.05)
                for y, a in ((v - 0.78, 0), (v + 0.78, math.pi)):
                    chair(s, u + e * 0.55, y, a, (112, 84, 56))
                    if rng.random() < 0.7:                                      # an open book
                        s.box((240, 237, 226), u + e * 0.55, v + (0.3 if y > v else -0.3), 0.768, 0.36, 0.25, 0.022, a=rng.uniform(-0.2, 0.2))
            s.block(u - 1.15, v - 0.56, u + 1.15, v + 0.56)
    for k in range(3):                                                         # soft chairs under the windows
        sofa(s, du + 2.0 + k * 3.6, D - 0.55, math.pi, 1.1, [(52, 104, 84), (186, 117, 23), (38, 74, 122)][k])
    plant(s, W - 0.5, D - 0.5, 1.7, 4)
    plant(s, du - 0.6, D - 0.5, 1.6, 5)
    plant(s, W - 0.5, 0.6, 1.5, 6)
    s.frame(P["posters"][2], T / 2, 3.4, 1.65, 0.6, 0.84, math.pi / 2)
    s.frame(P["quiet"], W - T / 2, D * 0.42, 1.8, 1.7, 0.42, -math.pi / 2)
    P["lamps"](W, D, 5, 3, 0.9)


def room_study(s, q, W, D, du, P):
    for u in np.arange(1.9, W - 1.2, 3.1):
        for v in (D - 1.9, D - 5.2, 2.2):
            if not far_from_door(u, v, du, 1.6):
                continue
            s.tube("wood", u, v, 0.71, 0.62, 0.035, 14)
            s.tube(DARK, u, v, 0.02, 0.04, 0.7, 6, top=False)
            s.tube(DARK, u, v, 0, 0.3, 0.025, 10)
            for k in range(4):
                t = k * math.pi / 2 + 0.5 + u
                chair(s, u - math.sin(t) * -0.85, v - math.cos(t) * 0.85, t, [(52, 104, 84), (186, 117, 23), (38, 74, 122)][int(u) % 3])
            s.box((40, 44, 50), u + 0.2, v + 0.1, 0.755, 0.32, 0.22, 0.018, a=u)
            s.block(u - 0.62, v - 0.62, u + 0.62, v + 0.62)
    for v in (D * 0.35, D * 0.62):
        shelf(s, 0.35, v, math.pi / 2, P["books"], 1.8, 1.5, 0.36)
    s.spot("read", 1.0, D * 0.35, 1.2)
    s.spot("read", 1.0, D * 0.62, 1.2)
    plant(s, W - 0.5, D - 0.5, 1.6, 4)
    plant(s, 0.5, D - 0.5, 1.4, 5)
    s.frame(P["posters"][3], W - T / 2, D * 0.5, 1.65, 0.6, 0.84, -math.pi / 2)
    s.frame(P["posters"][5], W - T / 2, D * 0.5 - 0.9, 1.65, 0.6, 0.84, -math.pi / 2)
    P["lamps"](W, D, 3, 2)


def room_office(s, q, W, D, du, P):
    for u in np.arange(1.7, W - 1.2, 3.0):
        for v in (D - 2.0, D - 5.3):
            if not far_from_door(u, v - 0.8, du, 1.3):
                continue
            desk(s, u, v, 0, 1.6, 0.75, 0.75, "wood")
            s.box("fabric", u, v + 0.42, 0.72, 1.7, 0.05, 1.4, skip="b")
            s.box("fabric", u - 0.86, v, 0.72, 0.05, 0.85, 1.4, skip="b")
            s.block(u - 0.9, v - 0.4, u + 0.85, v + 0.45, True)
            monitor(s, u - 0.15, v + 0.15, 0.75, 0, P["screens"][int(u + v) % 3])
            s.box((70, 74, 80), u - 0.15, v - 0.15, 0.762, 0.4, 0.13, 0.018)
            s.box((240, 238, 230), u + 0.5, v - 0.05, 0.775, 0.22, 0.3, 0.04 + 0.05 * rng.random(), a=0.1)
            s.tube((190, 60, 50), u + 0.62, v + 0.22, 0.75, 0.035, 0.09, 8)
            office_chair(s, u - 0.1, v - 0.72, 0, "teacher")
            s.box((112, 118, 124), u + 0.55, v - 0.0, 0.32, 0.4, 0.5, 0.62, skip="b")
    for k in range(3):
        s.box((146, 150, 154), W - 0.38, D * 0.3 + k * 0.62, 0.67, 0.5, 0.58, 1.34, skip="b")
        for z in (0.3, 0.72, 1.12):
            s.box((206, 208, 210), W - 0.645, D * 0.3 + k * 0.62, z, 0.012, 0.18, 0.03)
    s.block(W - 0.65, D * 0.3 - 0.3, W, D * 0.3 + 1.55, True)
    s.spot("office", W / 2, 2.4, 2.2)
    plant(s, 0.5, D - 0.5, 1.5, 7)
    s.frame(P["life"], W - T / 2, D * 0.72, 1.6, 1.8, 0.9, -math.pi / 2)
    P["lamps"](W, D, 3, 2)


def bench(s, u, v, n, P, seats=True, pcs=True, look="student"):
    w = n * 1.15
    s.box((214, 212, 206), u, v, 0.74, w, 0.72, 0.035)
    for x in (-w / 2 + 0.06, w / 2 - 0.06):
        s.box(GREY, u + x, v, 0.36, 0.04, 0.6, 0.72, skip="tb")
    s.box(GREY, u, v + 0.3, 0.5, w - 0.12, 0.015, 0.42)
    s.block(u - w / 2, v - 0.36, u + w / 2, v + 0.36)
    for k in range(n):
        x = u - w / 2 + (k + 0.5) * 1.15
        if pcs:
            monitor(s, x, v + 0.14, 0.757, 0, P["screens"][(k + int(v)) % 3])
            s.box((58, 62, 68), x, v - 0.16, 0.768, 0.42, 0.14, 0.018)
            s.box((58, 62, 68), x + 0.32, v - 0.15, 0.768, 0.06, 0.1, 0.02)
            s.box(DARK, x + 0.4, v + 0.1, 0.2, 0.17, 0.4, 0.38, skip="b")
        office_chair(s, x, v - 0.68, float(rng.uniform(-0.25, 0.25)), look, seats)


def room_lab(s, q, W, D, du, P):
    for v in np.arange(D - 1.9, 1.7, -2.05):
        for u, n in (((W - 1.3) * 0.25 + 0.2, int((W / 2 - 1.3) // 1.15)), ((W + 1.3) * 0.75 - 0.6, int((W / 2 - 1.3) // 1.15))):
            if v < 3.2 and abs(u - du) < n * 0.6 + 0.9:
                n2 = max(0, n - 2)
                u += 1.25 * (1 if u > du else -1)
                n = n2
            if n:
                bench(s, u, v, n, P)
                s.spot("lab", u, v - 0.85, n * 0.6 + 0.2)
    board(s, W / 2, D - T / 2, 0, P["boards"][1], 3.2, 1.3, 1.95)
    aircon(s, T / 2, D * 0.5, math.pi / 2)
    aircon(s, W - T / 2, D * 0.5, -math.pi / 2)
    P["lamps"](W, D, 5, 3)


def room_robot(s, q, W, D, du, P):
    for u in np.arange(2.4, W - 1.5, 4.4):
        for v in (D - 2.4, D - 6.0):
            if not far_from_door(u, v - 0.6, du, 1.6):
                continue
            s.box("wood", u, v, 0.86, 2.6, 1.2, 0.06)
            for x in (-1.15, 1.15):
                for y in (-0.48, 0.48):
                    s.box(STEEL, u + x, v + y, 0.41, 0.07, 0.07, 0.82, skip="tb")
            s.box(STEEL, u, v, 0.25, 2.3, 0.9, 0.03)
            s.block(u - 1.3, v - 0.6, u + 1.3, v + 0.6)
            k = int(u + v) % 3
            if k == 0:                                                         # a robot arm
                with s.at(u + 0.5, v):
                    s.tube((222, 118, 40), 0, 0, 0.89, 0.14, 0.12, 12)
                    s.tube((222, 118, 40), 0, 0, 1.01, 0.09, 0.2, 10)
                    s.box((222, 118, 40), 0, 0.12, 1.42, 0.11, 0.11, 0.55, tilt=-0.45)
                    s.box((222, 118, 40), 0, 0.02, 1.7, 0.09, 0.5, 0.09, tilt=0.35)
                    s.box(DARK, 0, -0.25, 1.55, 0.05, 0.05, 0.16)
                    s.box(DARK, 0.04, -0.25, 1.46, 0.02, 0.04, 0.1)
                    s.box(DARK, -0.04, -0.25, 1.46, 0.02, 0.04, 0.1)
            else:                                                              # little rovers
                for e in (0.2, 0.85):
                    with s.at(u + e, v - 0.1 + 0.2 * k, e + v):
                        s.box([(48, 120, 190), (60, 150, 90), (200, 70, 60)][int(e * 10 + v) % 3], 0, 0, 1.0, 0.34, 0.24, 0.09)
                        s.box((230, 230, 226), 0.05, 0, 1.09, 0.12, 0.12, 0.09)
                        for x in (-0.12, 0.12):
                            for y in (-0.13, 0.13):
                                s.box((30, 30, 32), x, y, 0.94, 0.11, 0.04, 0.11)
            monitor(s, u - 0.8, v + 0.2, 0.89, 0, P["screens"][k])
            s.box((40, 90, 60), u - 0.2, v - 0.3, 0.9, 0.24, 0.16, 0.02, a=0.3)
            for x in (-0.7, 0.5):
                s.tube(STEEL, u + x, v - 0.95, 0.02, 0.025, 0.6, 6, top=False)
                s.tube((60, 64, 70), u + x, v - 0.95, 0.62, 0.17, 0.05, 12)
                s.seat(u + x, v - 0.95, 0, "student", 0.67)
                s.block(u + x - 0.17, v - 1.12, u + x + 0.17, v - 0.78)
    s.spot("lab", W * 0.5, D - 4.2, 2.6)
    with s.at(0.45, D * 0.55, math.pi / 2):                                    # shelves with boxes
        for z in (0.15, 0.7, 1.25, 1.8):
            s.box(STEEL, 0, 0, z, 3.4, 0.5, 0.03)
            for k in range(5):
                if z < 1.7 and rng.random() < 0.8:
                    s.box([(196, 160, 110), (70, 110, 160), (190, 80, 60), (150, 150, 150)][int(rng.integers(0, 4))], -1.35 + k * 0.67, 0, z + 0.18, 0.5, 0.36, 0.33, skip="b")
        for x in (-1.7, 0, 1.7):
            s.box(STEEL, x, -0.23, 0.95, 0.04, 0.04, 1.9, skip="tb")
            s.box(STEEL, x, 0.23, 0.95, 0.04, 0.04, 1.9, skip="tb")
        s.block(-1.75, -0.28, 1.75, 0.28, True)
    board(s, W / 2, D - T / 2, 0, P["boards"][2], 3.0, 1.4)
    s.frame(P["posters"][1], W - T / 2, D * 0.45, 1.65, 0.6, 0.84, -math.pi / 2)
    P["lamps"](W, D, 3, 2)


def room_data(s, q, W, D, du, P):
    for k in range(5):
        u = W - 0.9 - k * 0.75
        s.box((34, 37, 42), u, D - 0.75, 1.02, 0.68, 0.95, 2.04, skip="b")
        s.quad(P["rack"], [(*s.w(u - 0.3, D - 1.232), 0.1), (*s.w(u + 0.3, D - 1.232), 0.1), (*s.w(u + 0.3, D - 1.232), 1.96), (*s.w(u - 0.3, D - 1.232), 1.96)], None, None)
    s.block(W - 4.3, D - 1.25, W, D, True)
    for v in (D - 2.6, D - 5.0, D - 7.4):
        for u in (4.4, 11.6):
            bench(s, u, v, 5, P)
            s.spot("lab", u, v - 0.85, 3)
    for v in (D - 4.4, D - 6.4):                                               # a corner to talk about the results
        sofa(s, W - 0.75, v, math.pi / 2, 1.9, (38, 74, 122))
    s.box("wood", W - 2.4, D - 5.4, 0.4, 0.7, 1.5, 0.04)
    with s.at(W - 2.4, D - 5.4, math.pi / 2):
        legs(s, 1.4, 0.6, 0.38)
        s.block(-0.75, -0.35, 0.75, 0.35)
    plant(s, W - 0.5, D - 8.2, 1.5, 3)
    s.frame(P["screens"][2], T / 2, D * 0.55, 1.7, 2.2, 1.28, math.pi / 2, None, (30, 32, 36))
    P["lamps"](W, D, 3, 2)


def table_ring(s, u, v, w, d, n, look="staff"):
    s.box("dark_wood", u, v, 0.735, w, d, 0.05)
    for x in (-w / 2 + 0.5, w / 2 - 0.5):
        s.box(DARK, u + x, v, 0.36, 0.1, d * 0.5, 0.71, skip="tb")
    s.block(u - w / 2, v - d / 2, u + w / 2, v + d / 2)
    for k in range(n):
        x = u - w / 2 + (k + 0.5) * w / n
        office_chair(s, x, v - d / 2 - 0.35, 0, look)
        office_chair(s, x, v + d / 2 + 0.35, math.pi, look)
        for e in (-1, 1):
            if rng.random() < 0.6:
                s.box((240, 238, 230), x, v + e * (d / 2 - 0.25), 0.765, 0.21, 0.29, 0.01, a=rng.uniform(-0.2, 0.2))


def room_meeting(s, q, W, D, du, P):
    table_ring(s, W / 2, D * 0.52, min(6.0, W - 5), 1.5, 5)
    s.frame(P["slide"], W - T / 2, D * 0.52, 1.7, 2.6, 1.46, -math.pi / 2, None, (30, 32, 36))
    s.spot("office", W / 2, D * 0.52 - 1.9, 2.2)
    plant(s, 0.5, D - 0.5, 1.7, 11)
    plant(s, W - 0.5, D - 0.5, 1.7, 12)
    s.box("dark_wood", 0.4, 3.2, 0.4, 0.5, 1.8, 0.8, skip="b")
    s.block(0.1, 2.3, 0.65, 4.1)
    s.tube((230, 230, 226), 0.4, 3.0, 0.8, 0.07, 0.24, 10, 0.05)
    P["lamps"](W, D, 3, 2)


def room_seminar(s, q, W, D, du, P):
    s.frame(P["slide"], W / 2, D - T / 2, 1.8, 3.2, 1.8, 0, None, (30, 32, 36))
    projector(s, W / 2, D - 4)
    s.stand(W / 2 - 2.2, D - 1.2, math.pi - 0.2, "teacher")
    s.spot("class", W / 2 - 2.0, D - 2.2, 2.2)
    for r in range(3):
        v = D - 3.7 - r * 1.9
        for u in (W * 0.26, W * 0.74):
            if not far_from_door(u, v - 0.4, du, 2.2) and v < 3:
                continue
            s.box("wood", u, v, 0.735, 4.2, 0.55, 0.035)
            for x in (-1.9, 0, 1.9):
                s.box(DARK, u + x, v, 0.36, 0.05, 0.45, 0.72, skip="tb")
            s.block(u - 2.1, v - 0.28, u + 2.1, v + 0.28)
            for k in range(5):
                chair(s, u - 1.68 + k * 0.84, v - 0.55, 0, (72, 76, 82))
                if rng.random() < 0.35:
                    s.box((40, 44, 50), u - 1.68 + k * 0.84, v, 0.76, 0.32, 0.22, 0.018)
    aircon(s, W - T / 2, D * 0.5, -math.pi / 2)
    P["lamps"](W, D, 3, 2)


def room_club(s, q, W, D, du, P):
    for u, v, a, c in ((1.5, D - 1.2, math.pi, (186, 117, 23)), (4.0, D - 1.2, math.pi, (52, 104, 84)), (W - 1.1, D * 0.5, math.pi / 2, (83, 74, 160))):
        sofa(s, u, v, a, 1.9, c)
    s.box("wood", 2.7, D - 2.7, 0.4, 1.3, 0.7, 0.04)
    with s.at(2.7, D - 2.7):
        legs(s, 1.2, 0.6, 0.38)
    s.block(2.05, D - 3.05, 3.35, D - 2.35)
    with s.at(W * 0.62, D * 0.62, 0.0):                                        # table tennis
        s.box((30, 84, 120), 0, 0, 0.75, 2.74, 1.52, 0.03)
        s.box((236, 236, 232), 0, 0, 0.767, 2.74, 0.02, 0.003, skip="b")
        for y in (-0.75, 0.75):
            s.box((236, 236, 232), 0, y, 0.767, 2.74, 0.02, 0.003, skip="b")
        s.box((236, 236, 232), 0, 0, 0.84, 0.01, 1.7, 0.14, skip="b")
        legs(s, 2.3, 1.2, 0.74)
        s.box((190, 50, 44), 1.1, 0.4, 0.78, 0.16, 0.15, 0.01)
        s.box((40, 40, 44), -1.1, -0.3, 0.78, 0.16, 0.15, 0.01)
        s.block(-1.37, -0.76, 1.37, 0.76)
    for i, (u, v) in enumerate(((3.6, D * 0.45), (W - 2.6, 2.6), (3.2, 2.4))):         # chess and carrom
        s.box((120, 44, 40) if i % 2 else (38, 74, 122), u, v, 0.008, 2.9, 2.9, 0.014, skip="b")
        s.box("wood", u, v, 0.72, 0.95, 0.95, 0.04)
        with s.at(u, v):
            legs(s, 0.85, 0.85, 0.7)
            if i < 2:
                for x in range(8):
                    for y in range(8):
                        if (x + y) % 2:
                            s.box((60, 40, 28), (x - 3.5) * 0.07, (y - 3.5) * 0.07, 0.743, 0.07, 0.07, 0.004, skip="b")
                        if y in (0, 1, 6, 7) and (x * 3 + y + i) % 4:
                            s.tube((238, 232, 216) if y < 4 else (44, 34, 30), (x - 3.5) * 0.07, (y - 3.5) * 0.07, 0.745, 0.02, 0.05 + 0.03 * (y in (0, 7)), 6, 0.011)
            else:
                s.box((214, 178, 120), 0, 0, 0.75, 0.74, 0.74, 0.02, skip="b")
                for x, y, a, b in ((0, 0.39, 0.82, 0.05), (0, -0.39, 0.82, 0.05), (0.39, 0, 0.05, 0.74), (-0.39, 0, 0.05, 0.74)):
                    s.box((70, 38, 24), x, y, 0.76, a, b, 0.045, skip="b")
                for k in range(9):
                    s.tube([(240, 236, 224), (40, 34, 32), (190, 50, 44)][k % 3], rng.uniform(-0.25, 0.25), rng.uniform(-0.25, 0.25), 0.76, 0.02, 0.008, 8)
            s.block(-0.5, -0.5, 0.5, 0.5)
            for k in range(2 if i < 2 else 4):
                t = k * (math.pi if i < 2 else math.pi / 2)
                chair(s, math.sin(t) * 0.88, -math.cos(t) * 0.88, t, [(52, 104, 84), (186, 117, 23), (38, 74, 122)][i])
        s.spot("chess" if i < 2 else "carrom", u, v, 1.5)
    s.stand(W * 0.62 - 1.9, D * 0.62, -math.pi / 2, "student")
    s.stand(W * 0.62 + 1.9, D * 0.62, math.pi / 2, "student")
    s.spot("club", W * 0.62, D * 0.62 - 1.2, 2.0)
    for k in range(5):
        s.frame(P["posters"][k], T / 2, 2.2 + k * 0.85, 1.65 + 0.08 * (k % 2), 0.6, 0.84, math.pi / 2)
    s.box("wood", W * 0.32, 0.35, 0.45, 2.2, 0.4, 0.9, skip="b")
    s.block(W * 0.32 - 1.1, 0.1, W * 0.32 + 1.1, 0.55)
    for k in range(5):
        s.tube((206, 164, 60), W * 0.32 - 0.85 + k * 0.42, 0.35, 0.9, 0.06, 0.05, 8)
        s.tube((206, 164, 60), W * 0.32 - 0.85 + k * 0.42, 0.35, 0.95, 0.02, 0.1 + 0.04 * (k % 3), 6, top=False)
        s.tube((206, 164, 60), W * 0.32 - 0.85 + k * 0.42, 0.35, 1.05 + 0.04 * (k % 3), 0.03, 0.12, 8, 0.07)
    P["lamps"](W, D, 3, 2)


def room_lounge(s, q, W, D, du, P):
    for u in np.arange(2.6, W - 2, 5.4):
        sofa(s, u, D - 1.3, math.pi, 2.4, (70, 96, 122))
        sofa(s, u, D - 4.1, 0, 2.4, (70, 96, 122))
        s.box("wood", u, D - 2.7, 0.38, 1.3, 0.7, 0.04)
        with s.at(u, D - 2.7):
            legs(s, 1.2, 0.6, 0.36)
            s.block(-0.65, -0.35, 0.65, 0.35)
            s.box((186, 60, 50), 0.2, 0.05, 0.41, 0.21, 0.28, 0.012, a=0.4)
            s.tube((236, 236, 232), -0.3, 0, 0.4, 0.04, 0.08, 8)
        plant(s, u + 1.75, D - 0.5, 1.6, int(u))
    for u in (2.0, W - 2.0):
        if abs(u - du) < 1.8:
            continue
        s.tube("wood", u, 2.2, 0.98, 0.42, 0.04, 14)
        s.tube(DARK, u, 2.2, 0, 0.04, 0.98, 6, top=False)
        s.block(u - 0.4, 1.8, u + 0.4, 2.6)
        s.stand(u - 0.75, 2.3, -math.pi / 2, "student")
        s.stand(u + 0.75, 2.1, math.pi / 2, "student")
    s.spot("machine", W - 1.1, D * 0.45, 1.7)
    with s.at(W - 0.5, D * 0.45, -math.pi / 2):                                # drinks machine
        s.box((168, 34, 38), 0, 0, 0.95, 0.95, 0.75, 1.9, skip="b")
        s.quad(P["vend"], [(*s.w(-0.42, -0.381), 0.25), (*s.w(0.42, -0.381), 0.25), (*s.w(0.42, -0.381), 1.8), (*s.w(-0.42, -0.381), 1.8)], None, None)
        s.block(-0.5, -0.4, 0.5, 0.45, True)
    s.frame(P["life"], T / 2, D * 0.5, 1.6, 2.4, 1.2, math.pi / 2)
    P["lamps"](W, D, 3, 2, 0.9)


def room_canteen(s, q, W, D, du, P):
    c = W / 2 + 0.6
    s.box("dark_wood", c, D - 1.75, 0.5, 7.4, 0.7, 1.0, skip="b")
    s.box((206, 202, 194), c, D - 1.75, 1.02, 7.6, 0.84, 0.05)
    s.block(c - 3.8, D - 2.2, c + 3.8, D - 1.3)
    for k in range(5):                                                         # food under glass
        u = c - 2.4 + k * 1.2
        s.box(STEEL, u, D - 1.7, 1.08, 0.9, 0.5, 0.07)
        s.box([(206, 128, 52), (176, 78, 44), (226, 196, 104), (120, 150, 70), (196, 156, 116)][k], u, D - 1.7, 1.12, 0.82, 0.42, 0.05)
    s.quad("glass", [(*s.w(c - 3.0, D - 2.1), 1.05), (*s.w(c + 3.0, D - 2.1), 1.05), (*s.w(c + 3.0, D - 1.95), 1.45), (*s.w(c - 3.0, D - 1.95), 1.45)], [(0, 0)] * 4, None)
    s.frame(P["menu"], c, D - T / 2, 2.2, 3.8, 1.2, 0, None, (30, 34, 34))
    s.box("dark_wood", c, D - 0.35, 0.45, 7.4, 0.5, 0.9, skip="b")
    for k in range(4):
        s.tube(STEEL, c - 2.6 + k * 1.7, D - 0.38, 0.9, 0.17, 0.26, 12)
    s.box((224, 226, 226), c + 4.5, D - 0.5, 0.95, 0.75, 0.7, 1.9, skip="b")
    s.block(c + 4.1, D - 0.9, c + 4.9, D, True)
    s.stand(c - 0.6, D - 1.0, math.pi, "cook")
    s.stand(c + 1.8, D - 1.0, math.pi, "cook")
    s.stand(c + 3.0, D - 1.0, math.pi, "cook")
    s.spot("canteen", c - 0.6, D - 2.7, 2.3)
    for k in range(3):                                                         # people who wait
        s.stand(c + 2.0 + k * 0.95, D - 2.95 - 0.12 * (k % 2), 0 if k == 0 else 1.45, "student")
    with s.at(c - 5.3, D - 1.6):                                               # used trays go here
        for x in (-0.42, 0.42):
            for y in (-0.25, 0.25):
                s.box(STEEL, x, y, 0.8, 0.04, 0.04, 1.6, skip="b")
        for k in range(6):
            s.box((168, 172, 176), 0, 0, 0.3 + k * 0.24, 0.8, 0.5, 0.02)
            if k % 2 == 0:
                s.tube((236, 236, 232), 0.12, 0, 0.31 + k * 0.24, 0.11, 0.02, 10)
        s.block(-0.5, -0.35, 0.5, 0.35, True)
        s.frame(P["trays"], 0, -0.02, 1.86, 1.2, 0.3, 0, edge=(52, 104, 84))
        s.spot("trays", 0, -0.95, 1.4)
    with s.at(0.55, D - 2.6, math.pi / 2):                                      # drinking water
        s.box((224, 228, 230), 0, 0, 0.55, 0.9, 0.5, 1.1, skip="b")
        s.box((90, 150, 200), 0, 0.05, 1.32, 0.7, 0.36, 0.42)
        for x in (-0.22, 0.22):
            s.tube(STEEL, x, -0.29, 0.86, 0.02, 0.1, 6)
        s.block(-0.5, -0.3, 0.5, 0.3, True)
        s.spot("water", 0, -0.95, 1.2)
    for u in np.arange(1.7, W - 1.2, 3.15):
        for v in (D - 4.3, D - 7.1, 1.75):
            if not far_from_door(u, v, du, 1.9):
                continue
            s.box("wood", u, v, 0.735, 1.5, 0.8, 0.04)
            for x in (-0.55, 0.55):
                s.box(DARK, u + x, v, 0.36, 0.05, 0.6, 0.71, skip="tb")
            s.block(u - 0.75, v - 0.62, u + 0.75, v + 0.62)
            for x in (-0.38, 0.38):
                for e in (-1, 1):
                    chair(s, u + x, v + e * 0.66, 0 if e < 0 else math.pi, [(186, 117, 23), (150, 60, 46)][int(u) % 2])
                    if rng.random() < 0.5:
                        s.tube((236, 236, 232), u + x, v + e * 0.2, 0.757, 0.1, 0.012, 10)
                        s.tube([(206, 128, 52), (226, 196, 104)][int(e > 0)], u + x, v + e * 0.2, 0.77, 0.06, 0.02, 8, 0.03)
            s.tube((190, 60, 50), u, v, 0.757, 0.03, 0.12, 8)
    P["lamps"](W, D, 4, 3, 0.85)


def room_lobby(s, q, W, D, du, P):
    """World coordinates: the lobby goes over the whole depth of the building. The main door is in the west wall, in the middle."""
    cy = 4.5 * CS
    # brick wall behind the reception, with the letters UIU
    s.box("brick", W - T / 2 - 0.12, cy + 6.2, H / 2, 0.24, 6.4, H, skip="tbe")
    with s.at(W - 0.36, cy + 6.2, -math.pi / 2):
        red, t = (196, 40, 32), 0.17
        for x0 in (-1.5, 0.68):
            s.box(red, x0 + t / 2, 0, 1.98, t, 0.1, 0.95)
            s.box(red, x0 + 0.82 - t / 2, 0, 1.98, t, 0.1, 0.95)
            s.box(red, x0 + 0.41, 0, 1.59, 0.82 - 2 * t, 0.1, t)
        s.box(red, 0, 0, 1.98, t, 0.1, 0.95)
        s.lights.append((*s.w(0, -0.9), H - 0.1, 3.4, 0.25, 0.8, "down"))
    with s.at(W - 2.35, cy + 6.2, -math.pi / 2):                               # the reception looks west
        s.box("dark_wood", 0, 0, 0.52, 4.4, 0.7, 1.04, skip="b")
        for k in range(22):
            s.box("wood", -2.1 + k * 0.2, -0.36, 0.52, 0.09, 0.03, 0.98, skip="tb")
        s.box((214, 210, 202), 0, -0.05, 1.07, 4.6, 0.86, 0.06)
        monitor(s, -1.1, 0.12, 1.1, math.pi, P["screens"][1], 0.46)
        monitor(s, 1.2, 0.12, 1.1, math.pi, P["screens"][2], 0.46)
        s.block(-2.3, -0.5, 2.3, 0.4)
        s.stand(-0.5, 0.75, math.pi, "staff")
        s.stand(1.1, 0.8, math.pi, "staff")
        s.spot("lobby", 0, -1.1, 2.4)
    for x, y in ((2.2, cy + 3.2), (2.2, cy - 3.2), (W - 2.4, cy - 3.2)):        # columns
        s.box((198, 194, 186), x, y, H / 2, 0.6, 0.6, H, skip="tb")
        s.box("steel", x, y, 0.05, 0.63, 0.63, 0.1, skip="b")
        s.block(x - 0.32, y - 0.32, x + 0.32, y + 0.32, True)
    for y, a in ((cy - 6.0, math.pi), (cy - 9.0, 0)):
        sofa(s, 3.4, y, a, 2.6, (128, 48, 44))
        sofa(s, 7.0, y, a, 2.6, (128, 48, 44))
    for x in (3.4, 7.0):
        s.box("wood", x, cy - 7.5, 0.4, 1.4, 0.75, 0.04)
        with s.at(x, cy - 7.5):
            legs(s, 1.3, 0.65, 0.38)
            s.block(-0.7, -0.38, 0.7, 0.38)
            s.box((44, 92, 140), 0.25, 0.1, 0.43, 0.21, 0.28, 0.012, a=0.3)
            s.box((186, 60, 50), -0.2, -0.1, 0.43, 0.21, 0.28, 0.012, a=-0.4)
    for k, (x, y) in enumerate(((0.6, cy + 2.2), (0.6, cy - 2.2), (0.6, D - 0.6), (W - 0.6, 0.6), (0.6, 0.6), (5.2, cy - 7.5))):
        plant(s, x, y, 1.9 if k < 2 else 1.6, k)
    s.frame(P["campus"], W - T / 2, cy - 4.6, 1.62, 2.4, 1.2, -math.pi / 2)
    s.frame(P["life"], W - T / 2, cy - 7.4, 1.62, 2.4, 1.2, -math.pi / 2)
    with s.at(3.6, cy + 2.6, 0.0):                                              # "where is what", a free standing board
        s.box((60, 62, 66), 0, 0, 1.02, 1.36, 0.08, 1.9, skip="b")
        s.frame(P["directory"], 0, -0.03, 1.15, 1.2, 1.15, 0, edge=None)
        with s.at(0, 0, math.pi):
            s.frame(P["directory"], 0, -0.03, 1.15, 1.2, 1.15, 0, edge=None)
        s.block(-0.7, -0.12, 0.7, 0.12, True)
    s.box((92, 42, 36), 1.5, cy, 0.012, 1.8, 1.7, 0.02, skip="b")              # door mat
    with s.at(0.45, cy - 5.6, math.pi / 2):                                     # what UIU has won
        s.box("dark_wood", 0, 0, 0.4, 3.0, 0.5, 0.8, skip="b")
        s.box("dark_wood", 0, 0.22, 1.45, 3.0, 0.06, 1.3)
        s.frame(P["won"], 0, 0.18, 1.92, 2.0, 0.24, 0, edge=None)
        for k in range(7):
            x, z = -1.26 + k * 0.42, 0.8 + (0.42 if k % 2 else 0)
            if k % 2:
                s.box((190, 196, 200), x, 0, z - 0.012, 0.4, 0.42, 0.02)
            s.box((40, 34, 30), x, 0, z + 0.04, 0.16, 0.16, 0.08, skip="b")
            s.tube((206, 164, 60), x, 0, z + 0.08, 0.018, 0.12, 6, top=False)
            s.tube((206, 164, 60), x, 0, z + 0.19, 0.035, 0.14, 10, 0.085)
        s.block(-1.5, -0.3, 1.5, 0.3, True)
    # the project show: a small model of the city, a computer with the game, a robot
    with s.at(4.6, cy + 7.6, math.pi / 2):
        s.box("wood", 0, 0, 0.8, 2.6, 1.5, 0.05)
        with s.at(0, 0):
            legs(s, 2.4, 1.3, 0.78, t=0.06)
        s.box((206, 186, 146), 0, 0, 0.837, 2.62, 1.52, 0.024, skip="b")
        for x, y, w, d in ((0, 0.12, 2.4, 0.12), (-0.45, 0, 0.09, 1.3), (0.55, 0, 0.09, 1.3), (0, -0.42, 2.4, 0.07)):
            s.box((92, 92, 96), x, y, 0.848, w, d, 0.006, skip="b")
        for k in range(26):
            x, y = -1.08 + (k % 7) * 0.36, [-0.55, -0.25, 0.32, 0.54][k // 7]
            if min(abs(x + 0.45), abs(x - 0.55)) < 0.12 or abs(x) > 0.95 and abs(y) > 0.4 or k == 20:          # not on the roads; the corners give the plate its light
                continue
            h = float(rng.uniform(0.06, 0.24))
            s.box([(186, 120, 96), (206, 196, 176), (150, 160, 172), (196, 160, 92)][k % 4], x, y, 0.846 + h / 2, 0.17, 0.13, h, skip="b")
        s.box((168, 72, 58), 0.9, 0.42, 1.0, 0.3, 0.24, 0.3, skip="b")            # UIU
        s.block(-1.3, -0.75, 1.3, 0.75)
        s.spot("show", 0, -1.45, 1.9)
    with s.at(7.6, cy + 10.3, math.pi):
        desk(s, 0, 0, 0, 2.0, 0.7, 0.76, "wood")
        monitor(s, -0.5, 0.1, 0.76, 0, P["screens"][2], 0.6)
        s.box((90, 150, 200), 0.5, 0.05, 0.98, 0.26, 0.2, 0.26)
        s.box((90, 150, 200), 0.5, 0.05, 1.2, 0.18, 0.16, 0.14)
        for q in (-0.05, 0.05):
            s.box((250, 240, 160), 0.5 + q, -0.035, 1.21, 0.035, 0.01, 0.035)
        for q in (-0.17, 0.17):
            s.box((60, 64, 70), 0.5 + q, 0.05, 0.98, 0.05, 0.06, 0.24)
    for x, y, a in ((2.7, cy + 6.9, -1.4), (2.6, cy + 8.4, -1.8), (6.6, cy + 7.2, 1.6), (7.2, cy + 9.1, 0.2)):
        s.stand(x, y, a, "student")
    for k, (x, y, a) in enumerate(((4.7, cy - 4.4, math.pi / 2), (0.5, cy + 4.6, math.pi / 2), (0.5, cy + 6.4, math.pi / 2), (0.5, cy + 8.2, math.pi / 2))):   # roll-up banners
        with s.at(x, y, a):
            s.box((60, 62, 66), 0, 0, 0.03, 0.95, 0.24, 0.06, skip="b")
            s.box((236, 236, 232), 0, 0.02, 1.05, 0.88, 0.02, 1.98)
            s.quad(P["banner"][k % 3], [(*s.w(-0.42, 0.005), 0.1), (*s.w(0.42, 0.005), 0.1), (*s.w(0.42, 0.005), 2.0), (*s.w(-0.42, 0.005), 2.0)], None, None)
            s.block(-0.48, -0.12, 0.48, 0.12)
    for x, y, a in ((5.6, cy - 1.7, 1.2), (2.6, cy + 4.6, -1.9), (W - 1.2, cy - 6.0, -1.57), (W - 1.4, cy - 7.0, -1.2)):
        s.stand(x, y, a, "student")
    s.stand(6.0, cy + 1.9, 2.2, "student")
    s.stand(6.9, cy + 1.6, -1.0, "student")
    s.stand(4.6, cy - 2.6, 0.6, "student")
    for y in np.arange(1.6, D, 3.1):
        for x in (W * 0.27, W * 0.72):
            s.lamp(x, y, 1.2, 0.6, 1.1)


def stairs(s, P):
    x0, y0 = 11 * CS, 5 * CS                                                   # 5.6 x 5.6 m; the first step is next to the corridor
    w, n, rise, run = 1.9, 9, 0.178, 0.3
    for k in range(n):                                                         # up, on the left side, to the north
        s.box((186, 182, 172), x0 + 0.35 + w / 2, y0 + 1.2 + (k + 0.5) * run, (k + 1) * rise / 2, w, run, (k + 1) * rise, skip="bn")
        s.box((60, 62, 66), x0 + 0.35 + w / 2, y0 + 1.2 + k * run + 0.02, (k + 1) * rise + 0.002, w, 0.04, 0.006, skip="b")
    ly, lz = y0 + 1.2 + n * run, n * rise
    s.box((186, 182, 172), x0 + 2.8, ly + 0.8, lz - 0.09, 5.4, 1.6, 0.18)
    s.box((206, 202, 192), x0 + 2.8, ly + 0.02, lz / 2 - 0.09, 5.4, 0.1, lz - 0.18, skip="tb")
    for k in range(n):                                                         # the second half, back to the south
        s.box((186, 182, 172), x0 + 3.35 + w / 2, ly - (k + 0.5) * run, lz + (k + 1) * rise - 0.12, w, run, 0.24)
    s.block(x0 + 0.2, y0 + 1.25, x0 + 5.5, y0 + 5.6, True)
    for x in (x0 + 0.32, x0 + 0.35 + w + 0.03):                                 # hand rails
        for k in range(0, n + 1, 2):
            s.box(STEEL, x, y0 + 1.25 + k * run, k * rise + 0.5, 0.03, 0.03, 0.95, skip="tb")
        L = math.hypot(n * run, n * rise)
        s.box((150, 100, 60), x, y0 + 1.25 + n * run / 2, n * rise / 2 + 0.98, 0.05, L, 0.05, tilt=math.atan2(rise, run))
    s.frame(P["stairs"], x0 + 4.6, y0 + 1.19, 1.75, 1.5, 0.38, 0, None, None)
    s.box((206, 202, 192), x0 + 4.55, y0 + 1.27, 1.2, 2.1, 0.1, 2.4, skip="b")
    s.lamp(x0 + 2.8, y0 + 0.65, 1.2, 0.3, 1.0)
    s.spot("stairs", x0 + 1.3, y0 + 0.6, 1.7)


ROOMS = {k[5:]: f for k, f in list(globals().items()) if k.startswith("room_")}


# ------------------------------------------------------------------ floor, walls, doors, windows
DOOR_W, DOOR_H, WIN_W, SILL, WIN_H = 1.5, 2.25, 2.1, 0.9, 2.65
GLASS_ROOMS = {"library", "lab", "meeting", "club", "lounge", "data"}          # glass to the corridor
STAIRS, SHUT = (11, 5, 12, 6), (11, 7, 12, 8)


class Plan:
    def __init__(self, floor):
        self.rooms = [dict(q) for q in floor["rooms"]] + [dict(r=STAIRS, k="stairs", t="Stairs")]
        self.of = {}
        for n, q in enumerate(self.rooms):
            i0, j0, i1, j1 = q["r"]
            for i in range(i0, i1 + 1):
                for j in range(j0, j1 + 1):
                    self.of[i, j] = n
            q["door"] = (i0 + i1) >> 1

    def kind(self, i, j):
        """Name of the room of a cell: "way" = corridor, None = outside or shut."""
        if not (0 <= i < NX and 0 <= j < NY) or (SHUT[0] <= i <= SHUT[2] and SHUT[1] <= j <= SHUT[3]):
            return None
        return self.rooms[self.of[i, j]]["k"] if (i, j) in self.of else "way"

    def number(self, i, j):
        return self.of.get((i, j), -1)

    def behind_board(self, out, cell):
        """No windows behind the board and the screen, so that people can read them."""
        q = self.rooms[self.number(*cell)] if self.number(*cell) >= 0 else None
        if not q or q["k"] not in BOARD_WALL or out[1] not in (-1, NY):
            return False
        i0, _, i1, _ = q["r"]
        mid = (i1 - i0 + 1) * CS / 2
        u = (cell[0] - i0) * CS if out[1] == NY else (i1 - cell[0]) * CS        # rooms south of the corridor are turned round
        a, b = BOARD_WALL[q["k"]]
        return u + CS > mid + a and u < mid + b

    def edge(self, a, b):
        """What stands between two neighbour cells: open, door, glass, window, wall, gate (main door)."""
        ka, kb = self.kind(*a), self.kind(*b)
        if ka is None and kb is None:
            return "none"
        if ka is None or kb is None:
            o = b if ka is None else a
            c = a if ka is None else b
            if 0 <= c[0] < NX and 0 <= c[1] < NY:
                return "wall"
            return "gate" if self.ground and c == (-1, 4) else "lift" if c == (NX, 4) else "wall" if self.kind(*o) == "stairs" and c[0] >= NX or self.behind_board(c, o) else "window"
        if self.number(*a) == self.number(*b):
            return "open"
        pair = {ka, kb}
        if "way" in pair and ("stairs" in pair or "lobby" in pair) and (a[1] == b[1] or "stairs" in pair):
            return "open"
        if "way" in pair and a[0] == b[0]:
            n = max(self.number(*a), self.number(*b))
            if self.rooms[n]["door"] == a[0]:
                return "door"
            if self.rooms[n]["k"] in GLASS_ROOMS:
                return "glass"
        return "wall"


BOARD_WALL = {"class": (-2.9, 3.6), "lab": (-1.5, 1.5), "robot": (-1.4, 1.4), "seminar": (-1.5, 1.5)}     # from the middle of the far wall


def shell(s, plan, P):
    W, D = NX * CS, NY * CS
    for i in range(NX):                                                        # floor and ceiling
        for j in range(NY):
            k = plan.kind(i, j)
            if k is None:
                continue
            x, y, m = i * CS, j * CS, FLOOR_MAT[k]
            z = s.mats[m][1]
            q = [(x, y), (x + CS, y), (x + CS, y + CS), (x, y + CS)]
            s.quad(m, [(a, b, 0) for a, b in q], [(a / z, -b / z) for a, b in q], "map", ("floor", [(a, b) for a, b in q]))
            c = "dark_wood" if k == "hall" else "ceiling"
            z = s.mats[c][1]
            s.quad(c, [(a, b, H) for a, b in q[::-1]], [(a / z, b / z) for a, b in q[::-1]], "map", ("ceil", [(a, b) for a, b in q[::-1]]))
    # every wall is seen from one side: place(t, depth) gives the point t metres to the right and depth metres behind the surface
    for axis in "xy":
        for line in range((NX if axis == "y" else NY) + 1):
            for side in (0, 1):
                n = NX if axis == "x" else NY
                for c in range(n):
                    if axis == "x":                                            # wall along x, seen from the south (0) or north (1)
                        a, b = (c, line - 1), (c, line)
                        me = a if side == 0 else b
                        place = (lambda t, d, Y=line * CS: (t, Y - T / 2 + d)) if side == 0 else (lambda t, d, Y=line * CS: (W - t, Y + T / 2 - d))
                        k0 = c if side == 0 else n - 1 - c
                        turn = 0 if side == 0 else math.pi
                    else:                                                      # wall along y, seen from the west (0) or east (1)
                        a, b = (line - 1, c), (line, c)
                        me = a if side == 0 else b
                        place = (lambda t, d, X=line * CS: (X - T / 2 + d, D - t)) if side == 0 else (lambda t, d, X=line * CS: (X + T / 2 - d, t))
                        k0 = n - 1 - c if side == 0 else c
                        turn = -math.pi / 2 if side == 0 else math.pi / 2
                    kind, room = plan.edge(a, b), plan.kind(*me)
                    if room is None or kind in ("open", "none"):
                        continue
                    t0, mat = k0 * CS, WALL_MAT.get(room, "plaster")
                    size = s.mats[mat][1]
                    key = (axis, line, side)

                    def face(u0, u1, z0, z1):
                        q = [(u0, z0), (u1, z0), (u1, z1), (u0, z1)]
                        s.quad(mat, [(*place(t0 + u, 0), z) for u, z in q], [((t0 + u) / size, -z / size) for u, z in q], "map", (key, [(t0 + u, z) for u, z in q]))

                    def bar(m, u, z, sx, sz, depth, dy=0.0):
                        x, y = place(t0 + u, dy)
                        with s.at(x, y, turn):
                            s.box(m, 0, 0, z, sx, depth, sz)

                    hole = {"door": (DOOR_W, 0, DOOR_H), "gate": (2.2, 0, 2.6), "window": (WIN_W, SILL, WIN_H), "glass": (CS - 0.12, 0.12, 2.6), "lift": (1.3, 0, 2.2)}.get(kind)
                    first = side == 0
                    if not hole:
                        face(0, CS, 0, H)
                    else:
                        w, z0, z1 = hole
                        u0, u1 = (CS - w) / 2, (CS + w) / 2
                        for r in ((0, u0, 0, H), (u1, CS, 0, H), (u0, u1, z1, H)) + (((u0, u1, 0, z0),) if z0 else ()):
                            face(*r)
                    trim = (92, 74, 58) if room != "hall" else (52, 34, 26)
                    for r in ([(0, CS)] if kind in ("wall", "window", "glass") else [(0, u0), (u1, CS)]):       # skirting
                        bar(trim, sum(r) / 2, 0.05, r[1] - r[0], 0.1, 0.03)
                    mid = CS / 2
                    if kind == "door":
                        if first:
                            for u in (u0 + 0.03, u1 - 0.03):
                                bar("dark_wood", u, DOOR_H / 2, 0.06, DOOR_H, T + 0.06, T / 2)
                            bar("dark_wood", mid, DOOR_H + 0.03, DOOR_W + 0.06, 0.07, T + 0.06, T / 2)
                        if room != "way":                                      # two leaves, open into the room
                            for u in (u0 + 0.05, u1 - 0.05):
                                x, y = place(t0 + u, -0.36)
                                with s.at(x, y, turn):
                                    s.box("wood", 0, 0, 1.1, 0.045, 0.68, 2.18)
                                    e = 1 if u < mid else -1
                                    s.box(STEEL, e * 0.045, -0.26, 1.02, 0.05, 0.13, 0.025)
                                    s.quad("glass", [(*s.w(e * 0.024, 0.12 * e), 1.3), (*s.w(e * 0.024, -0.12 * e), 1.3), (*s.w(e * 0.024, -0.12 * e), 1.9), (*s.w(e * 0.024, 0.12 * e), 1.9)], [(0, 0)] * 4, None)
                                    s.block(-0.03, -0.34, 0.03, 0.34, True)
                        else:
                            q = plan.rooms[max(plan.number(*a), plan.number(*b))]
                            x, y = place(t0 + u1 + 0.42, 0)
                            s.frame(P["plate"](q["t"]), x, y, 1.62, 0.62, 0.19, turn, edge=None, depth=0.012)
                    elif kind == "window":
                        off = ((t0 + (line * 7.3 if axis == "y" else 0)) / 22) % 0.86
                        v = [(*place(t0 + u, T + 0.05), z) for u, z in ((u0 - 0.1, SILL - 0.1), (u1 + 0.1, SILL - 0.1), (u1 + 0.1, WIN_H + 0.1), (u0 - 0.1, WIN_H + 0.1))]
                        s.quad(P["view"], v, [(off, 1), (off + 0.13, 1), (off + 0.13, 0), (off, 0)], None)
                        frame = (226, 228, 228)
                        for u, z, sx, sz in ((mid, SILL + 0.03, WIN_W, 0.06), (mid, WIN_H - 0.03, WIN_W, 0.06), (u0 + 0.03, 1.775, 0.06, 1.75), (u1 - 0.03, 1.775, 0.06, 1.75), (mid, 1.775, 0.05, 1.75)):
                            bar(frame, u, z, sx, sz, 0.06, T * 0.7)
                        bar((214, 212, 206), mid, SILL - 0.02, WIN_W + 0.16, 0.04, 0.26, 0.05)
                        for u in (u0 - 0.005, u1 + 0.005):                      # sides of the opening
                            bar((206, 202, 192), u, 1.775, 0.01, 1.75, T, T / 2)
                        bar((206, 202, 192), mid, WIN_H + 0.005, WIN_W, 0.01, T, T / 2)
                        x, y = place(t0 + mid, 0.02)
                        s.lights.append((x, y, 1.78, WIN_W, 1.7, 1.0, turn))
                    elif kind == "glass" and first:
                        for u, z, sx, sz in ((0.06, 1.36, 0.08, 2.5), (CS - 0.06, 1.36, 0.08, 2.5), (mid, 0.14, CS, 0.06), (mid, 2.6, CS, 0.06), (mid, 1.36, 0.05, 2.5)):
                            bar((70, 74, 80), u, z, sx, sz, 0.09, T / 2)
                        g = [(*place(t0 + u, T / 2), z) for u, z in ((0.1, 0.15), (CS - 0.1, 0.15), (CS - 0.1, 2.58), (0.1, 2.58))]
                        s.quad("glass", g, [(0, 0)] * 4, None)
                        s.quad("glass", g[::-1], [(0, 0)] * 4, None)
                    elif kind == "lift":
                        for u in (mid - 0.32, mid + 0.32):
                            bar("steel", u, 1.1, 0.635, 2.2, 0.04, 0.06)
                        for u, z, sx, sz in ((mid - 0.69, 1.13, 0.1, 2.3), (mid + 0.69, 1.13, 0.1, 2.3), (mid, 2.26, 1.48, 0.12)):
                            bar((84, 88, 94), u, z, sx, sz, 0.1)
                        x, y = place(t0 + mid, 0)
                        s.frame(P["floor"], x, y, 2.62, 0.5, 0.42, turn, edge=None, depth=0.02)
                        x, y = place(t0 + mid + 1.0, 0)
                        with s.at(x, y, turn):
                            s.box(STEEL, 0, -0.01, 1.15, 0.14, 0.02, 0.34)
                            s.box((240, 170, 60), 0, -0.022, 1.21, 0.045, 0.012, 0.045)
                            s.box((240, 170, 60), 0, -0.022, 1.1, 0.045, 0.012, 0.045)
                    elif kind == "gate":
                        v = [(*place(t0 + u, T + 0.05), z) for u, z in ((u0 - 0.1, 0), (u1 + 0.1, 0), (u1 + 0.1, 2.65), (u0 - 0.1, 2.65))]
                        s.quad(P["view"], v, [(0.3, 1.0), (0.45, 1.0), (0.45, 0.05), (0.3, 0.05)], None)
                        for u, z, sx, sz in ((u0 + 0.04, 1.3, 0.08, 2.6), (u1 - 0.04, 1.3, 0.08, 2.6), (mid, 2.56, 2.2, 0.08), (mid, 1.3, 0.09, 2.6), (mid, 0.03, 2.2, 0.06)):
                            bar((70, 74, 80), u, z, sx, sz, 0.08, T / 2)
                        x, y = place(t0 + mid, 0)
                        s.frame(P["exit"], x, y, 2.86, 1.1, 0.28, turn, None, None, 0.04)
                        s.lights.append((*place(t0 + mid, 0.02), 1.4, 2.0, 2.3, 1.3, turn))


def corridor(s, plan, P, ground):
    y = 4.5 * CS
    i0 = 4 if ground else 0
    for x in np.arange(i0 * CS + 1.6, NX * CS - 0.6, 3.0):
        s.lamp(x, y, 1.2, 0.3, 0.75)
    lo, hi = 4 * CS + T / 2, 5 * CS - T / 2
    x = 11 * CS - 0.55
    with s.at(x, lo, math.pi):                                                 # fire corner: extinguisher and alarm button
        s.box((196, 34, 30), 0.12, -0.1, 0.62, 0.15, 0.13, 0.44)
        s.box(DARK, 0.12, -0.1, 0.9, 0.05, 0.05, 0.12)
        s.box((206, 40, 34), -0.18, -0.03, 1.4, 0.16, 0.06, 0.16)
        s.box((240, 240, 236), -0.18, -0.064, 1.4, 0.09, 0.01, 0.09)
    s.frame(P["fire"], x, lo, 1.95, 0.42, 0.42, math.pi, "corner", None, 0.012)
    s.frame(P["exitside"], 10.9 * CS, y, 2.86, 1.0, 0.27, math.pi / 2, None, None, 0.02)
    s.frame(P["exitside2"], 10.9 * CS, y, 2.86, 1.0, 0.27, -math.pi / 2, None, None, 0.02)
    free = [i for i in range(i0 + (1 if ground else 0), 11) if plan.edge((i, 3), (i, 4)) == "wall"]
    for n, i in enumerate(free[::2][:3]):                                      # benches and notice boards
        u = (i + 0.5) * CS
        s.frame([P["campus"], P["life"], P["posters"][n]][n % 3], u, lo, 1.68, 1.7, 0.85, math.pi)
        with s.at(u, lo + 0.26):
            s.box("wood", 0, 0, 0.44, 1.7, 0.38, 0.05)
            for e in (-0.7, 0.7):
                s.box(DARK, e, 0, 0.21, 0.05, 0.34, 0.42, skip="tb")
            s.seat(-0.4, 0.05, 0, "student", 0.47)
            s.seat(0.4, 0.05, 0, "student", 0.47)
            s.block(-0.85, -0.25, 0.85, 0.2)
    if not ground:
        s.frame(P["directory"], T / 2, y, 1.6, 1.25, 1.2, math.pi / 2)
        plant(s, 0.45, lo + 0.4, 1.5, 21)
        plant(s, 0.45, hi - 0.4, 1.5, 22)
    s.spot("lift", NX * CS - 1.1, y, 1.7)


# ------------------------------------------------------------------ light
def bake(s, n):
    """Lets the lamps and windows shine and stores the light. Returns the light map and one brightness per corner."""
    import bpy
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    quick = bool(os.environ.get("QUICK"))                                       # QUICK=1: grainy light, only to look at the rooms
    sc.cycles.samples, sc.cycles.use_denoising = 4 if quick else 200, False
    sc.cycles.max_bounces = sc.cycles.diffuse_bounces = 4
    sc.world = bpy.data.worlds.new("w")
    sc.world.color = (0, 0, 0)
    sc.view_settings.view_transform = "Standard"
    lin = lambda c: tuple((v / 255) ** 2.2 for v in c)
    mats = {}

    def material(name, rgb):
        if name not in mats:
            m = bpy.data.materials.new(name)
            m.use_nodes = True
            b = m.node_tree.nodes["Principled BSDF"]
            b.inputs["Base Color"].default_value = (*[min(0.86, v) for v in lin(rgb)], 1)
            b.inputs["Roughness"].default_value = 1
            b.inputs["Specular IOR Level"].default_value = 0
            mats[name] = m
        return mats[name]

    def mesh(name, items, layer):
        """items: [(points, colour name, colour, light map place)]"""
        me = bpy.data.meshes.new(name)
        me.from_pydata([p for q in items for p in q[0]], [], [tuple(range(i * 4, i * 4 + 4)) for i in range(len(items))])
        names = sorted({q[1] for q in items})
        cols = {q[1]: q[2] for q in items}
        for k in names:
            me.materials.append(material(k, cols[k]))
        me.polygons.foreach_set("material_index", [names.index(q[1]) for q in items])
        if layer:
            me.uv_layers.new(name="lm").data.foreach_set("uv", [v for q in items for (a, b) in q[3] for v in (a, 1 - b)])
        else:
            me.color_attributes.new("light", "FLOAT_COLOR", "CORNER")
            me.color_attributes.active_color_index = 0
        me.update()
        o = bpy.data.objects.new(name, me)
        sc.collection.objects.link(o)
        return o

    mean = {k: v[0].mean((0, 1)) for k, v in s.mats.items()}
    shellq, itemq = [], []
    for (name, light), p in s.parts.items():
        for i, pts in enumerate(p.p):
            if light == "map":
                shellq.append((pts, name, mean[name], s.place_lm(p.lm[i])))
            elif light == "corner":
                if name == "palette":
                    u, v = p.uv[i][0]
                    c = s.colours[int(v * 16) * 16 + int(u * 16)]
                elif name == "pics":
                    c = (150, 150, 145)
                else:
                    c = mean[name]
                itemq.append((pts, "%d_%d_%d" % tuple(int(v) // 12 for v in c), c, None))
    # laptops and papers throw no shadow: with one light value per corner the whole table under them would turn black
    def paper(q):
        p = np.array(q)
        return np.ptp(p[:, 2]) < 1e-6 and np.hypot(*np.ptp(p[:, :2], 0)) < 0.42
    a, _ = mesh("shell", shellq, True), mesh("things", [i for i in itemq if not paper(i[0])], False)
    # The light of a corner is measured a little inside its face and just above it. At the corner itself it would be
    # black wherever two things touch. These small faces only measure; they throw no shadow.
    q = np.array([i[0] for i in itemq])
    mid, side = q.mean(1, keepdims=True), np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 1])
    side /= np.maximum(np.linalg.norm(side, axis=1, keepdims=True), 1e-9)
    d = mid - q
    q = q + d * np.minimum(0.45, 0.2 / np.maximum(np.linalg.norm(d, axis=2, keepdims=True), 1e-6)) + side[:, None] * 0.012
    b = mesh("items", [(pts.tolist(), *i[1:]) for pts, i in zip(q, itemq)], False)
    b.visible_diffuse = b.visible_glossy = b.visible_transmission = b.visible_shadow = b.visible_camera = False
    for x, y, z, w, d, power, how in s.lights:
        l = bpy.data.lights.new("l", "AREA")
        l.shape, l.size, l.size_y = "RECTANGLE", w, d
        o = bpy.data.objects.new("l", l)
        o.location = (x, y, z)
        if how == "down":
            l.energy, l.color = 62 * power * (w * d / 0.72) ** 0.35, (1, 0.93, 0.82)
        else:
            l.energy, l.color = 150 * power, (0.80, 0.90, 1.0)
            o.rotation_euler = (math.pi / 2, 0, how + math.pi)                 # shines away from the wall, into the room
            o.location = (x - math.sin(how) * -0.12, y - math.cos(how) * 0.12, z)
        sc.collection.objects.link(o)
    im = bpy.data.images.new("lm", LMW, LMH, float_buffer=True)
    for m in mats.values():
        t = m.node_tree.nodes.new("ShaderNodeTexImage")
        t.image = im
        m.node_tree.nodes.active = t
    sc.render.bake.margin = 4
    bpy.context.view_layer.objects.active = a
    a.select_set(True)
    bpy.ops.object.bake(type="DIFFUSE", pass_filter={"DIRECT", "INDIRECT"}, target="IMAGE_TEXTURES")
    L = np.empty(LMW * LMH * 4, np.float32)
    im.pixels.foreach_get(L)
    L = L.reshape(LMH, LMW, 4)[::-1, :, :3]
    a.select_set(False)
    sc.cycles.samples = 4 if quick else 160
    bpy.context.view_layer.objects.active = b
    b.select_set(True)
    bpy.ops.object.bake(type="DIFFUSE", pass_filter={"DIRECT", "INDIRECT"}, target="VERTEX_COLORS")
    me = b.data
    C = np.empty(len(me.loops) * 4, np.float32)
    me.color_attributes[0].data.foreach_get("color", C)
    return L, C.reshape(-1, 4, 4)[:, :, :3]


def tone(L):
    """Real light -> brightness on the screen: dark corners stay visible, bright spots do not burn out."""
    L = np.maximum(L, 0) * 1.05
    return np.clip((L * (1 + L / 5.5) / (0.55 + L)) ** (1 / 2.2), 0, 1)


# ------------------------------------------------------------------ files
def jpg(a, q=84):
    return cv2.imencode(".jpg", np.clip(a, 0, 255).astype(np.uint8)[:, :, ::-1], [cv2.IMWRITE_JPEG_QUALITY, q])[1].tobytes()


def write_glb(path, prims, images, normals=False):
    """prims: [(material name, image or None, light image or None, points, uv, uv2, colours)] -> a plain glTF file."""
    blob, views, acc, mats, meshes, nodes = bytearray(), [], [], [], [], []

    def view(b, target=None):
        while len(blob) % 4:
            blob.append(0)
        views.append(dict(buffer=0, byteOffset=len(blob), byteLength=len(b), **({"target": target} if target else {})))
        blob.extend(b)
        return len(views) - 1

    def accessor(a, kind, ctype, limits=False, target=34962, norm=False):
        d = dict(bufferView=view(a.tobytes(), target), componentType=ctype, count=len(a), type=kind)
        if limits:
            d["min"], d["max"] = a.min(0).tolist(), a.max(0).tolist()
        if norm:
            d["normalized"] = True
        acc.append(d)
        return len(acc) - 1

    names = list(images)
    for name, img, light, p, uv, uv2, col in prims:
        n = len(p)
        idx = (np.arange(n)[:, None] * 4 + np.array([0, 1, 2, 0, 2, 3])).astype(np.uint32).reshape(-1)
        at = dict(POSITION=accessor(np.stack([p[..., 0], p[..., 2], -p[..., 1]], -1).reshape(-1, 3).astype(np.float32), "VEC3", 5126, True))
        if normals:                                                        # only for houses that stand in the sun; inside, the light is already in the file
            f = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
            f /= np.maximum(np.linalg.norm(f, axis=1, keepdims=True), 1e-9)
            f = np.repeat(np.stack([f[:, 0], f[:, 2], -f[:, 1]], -1), 4, 0)
            at["NORMAL"] = accessor(f.astype(np.float32), "VEC3", 5126)
        if img:
            at["TEXCOORD_0"] = accessor(uv.reshape(-1, 2).astype(np.float32), "VEC2", 5126)
        if uv2 is not None:
            at["TEXCOORD_1"] = accessor(uv2.reshape(-1, 2).astype(np.float32), "VEC2", 5126)
        if col is not None:
            c = np.concatenate([col.reshape(-1, 3), np.ones((n * 4, 1))], 1)
            at["COLOR_0"] = accessor((c * 255).round().astype(np.uint8), "VEC4", 5121, norm=True)
        m = dict(name=name, pbrMetallicRoughness=dict(metallicFactor=0))
        if img:
            m["pbrMetallicRoughness"]["baseColorTexture"] = dict(index=names.index(img))
        if light:
            m["occlusionTexture"] = dict(index=names.index(light), texCoord=1)
        mats.append(m)
        meshes.append(dict(primitives=[dict(attributes=at, indices=accessor(idx, "SCALAR", 5125, target=34963), material=len(mats) - 1)]))
        nodes.append(dict(mesh=len(meshes) - 1))
    ims = [dict(bufferView=view(b), mimeType="image/png" if b[1:4] == b"PNG" else "image/jpeg") for b in images.values()]
    doc = dict(asset=dict(version="2.0"), scene=0, scenes=[dict(nodes=list(range(len(nodes))))], nodes=nodes, meshes=meshes, materials=mats, accessors=acc, bufferViews=views,
               buffers=[dict(byteLength=len(blob))], images=ims, samplers=[dict(wrapS=10497, wrapT=10497)], textures=[dict(source=i, sampler=0) for i in range(len(ims))])
    j = json.dumps(doc, separators=(",", ":")).encode()
    j += b" " * (-len(j) % 4)
    blob.extend(b"\0" * (-len(blob) % 4))
    with open(path, "wb") as f:
        f.write(struct.pack("<4sII", b"glTF", 2, 28 + len(j) + len(blob)) + struct.pack("<I4s", len(j), b"JSON") + j + struct.pack("<I4s", len(blob), b"BIN\0") + bytes(blob))


def atlas(s):
    """Puts all pictures of a floor side by side; called before anything uses them."""
    order = sorted(range(len(s.pics)), key=lambda i: -s.pics[i][0].shape[0])
    size, x, y, row = 2048, 0, 0, 0
    for i in order:
        h, w = s.pics[i][0].shape[:2]
        if x + w + 4 > size:
            x, y, row = 0, y + row + 4, 0
        s.pics[i] = (s.pics[i][0], (x, y, w, h))
        x, row = x + w + 4, max(row, h)
    H2 = y + row
    H2 = int(math.ceil(H2 / 256) * 256)
    out = np.zeros((H2, size, 3), np.float32)
    for i, (a, (x, y, w, h)) in enumerate(s.pics):
        out[y:y + h, x:x + w] = a
        out[y + h:y + h + 2, x:x + w] = a[-1:]
        out[y:y + h, x + w:x + w + 2] = a[:, -1:]
        s.pics[i] = (a, ((x + 0.7) / size, (y + 0.7) / H2, (w - 1.4) / size, (h - 1.4) / H2))
    return out


def smooth(L, s):
    """Takes the grain out of the light map, wall by wall, so that no light leaks from one wall to the next."""
    out = L.copy()
    for key, runs in s.charts.items():
        for a, b, x, y in runs:
            h = NY * CS if key in ("floor", "ceil") else H
            w, hh = int((b - a) * PPM) + 1, int(h * PPM) + 1
            out[y - 2:y + hh + 2, x - 2:x + w + 2] = cv2.copyMakeBorder(cv2.GaussianBlur(cv2.bilateralFilter(L[y:y + hh, x:x + w], 7, 0.35, 2.2), (0, 0), 0.8), 2, 2, 2, 2, cv2.BORDER_REPLICATE)
    return out


def place_charts(s):
    """Gives every wall its place in the light map."""
    runs = {}
    for (_, light), p in s.parts.items():
        if light == "map":
            for key, q in p.lm:
                runs.setdefault(key, []).append((min(a for a, _ in q), max(a for a, _ in q)))
    charts = []
    for key, r in runs.items():
        if key in ("floor", "ceil"):
            charts.append((key, 0, NX * CS, NY * CS))
            continue
        r.sort()
        a, b = r[0]
        for u, v in r[1:]:
            if u > b + 0.3:
                charts.append((key, a, b, H))
                a, b = u, v
            b = max(b, v)
        charts.append((key, a, b, H))
    charts.sort(key=lambda c: (-c[3], -(c[2] - c[1])))
    x = y = row = 0
    for key, a, b, h in charts:
        w, hh = int((b - a) * PPM) + 6, int(h * PPM) + 6
        if x + w > LMW:
            x, y, row = 0, y + row, 0
        s.charts.setdefault(key, []).append((a, b, x + 3, y + 3))
        x, row = x + w, max(row, hh)
    assert y + row <= LMH, f"light map too small: {y + row}"

    def place(lm):
        key, q = lm
        m = sum(a for a, _ in q) / 4
        a0, b0, px, py = next(c for c in s.charts[key] if c[0] - 0.01 <= m <= c[1] + 0.01)
        return [((px + (u - a0) * PPM) / LMW, (py + v * PPM) / LMH) for u, v in q]
    s.place_lm = place


def floor_file(n, mats, repo, packer):
    global rng
    rng = np.random.default_rng(100 + n)
    F, s = FLOORS[n], Scene(mats)
    plan = Plan(F)
    plan.ground = n == 0
    pic = s.picture
    P = dict(boards=[pic(pic_board(k)) for k in range(3)], slide=pic(pic_slide()), screens=[pic(pic_screen(k)) for k in range(3)], posters=[pic(pic_poster(k)) for k in range(6)],
             campus=pic(repo["campus"]), life=pic(repo["life"]), directory=pic(pic_directory()), view=pic(pic_view()), floor=pic(pic_plan(F["s"])),
             exit=pic(pic_sign("EXIT", (24, 140, 84))), exitside=pic(pic_sign("EXIT  <", (24, 140, 84))), exitside2=pic(pic_sign("STAIRS  ^", (24, 140, 84))),
             stairs=pic(pic_sign("STAIRS", (24, 140, 84))), fire=pic(pic_sign("FIRE", (196, 34, 30), w=256, h=256, size=72)))
    plates = {q["t"]: pic(pic_plate(q["t"], F["n"])) for q in F["rooms"]}
    P["plate"] = lambda t: plates[t]
    kinds = {q["k"] for q in F["rooms"]}
    if kinds & {"library", "study"}:
        P["books"] = [pic(pic_books(k)) for k in range(6)]
    if "canteen" in kinds:
        P["menu"], P["trays"] = pic(pic_menu()), pic(pic_sign("USED TRAYS", (52, 104, 84), w=512, h=128, size=60))
    if "library" in kinds:
        P["shelf"] = [pic(pic_sign(t, (24, 60, 110), w=640, h=80, size=44)) for t in SHELVES]
        P["desk"], P["newbooks"] = pic(pic_sign("BORROW  AND  RETURN", (24, 60, 110), w=1024, h=126, size=70)), pic(pic_sign("NEW BOOKS", (190, 60, 50), w=640, h=80, size=50))
        P["quiet"] = pic(pic_sign("Please be quiet", (246, 246, 242), (24, 60, 110), w=768, h=190, size=80))
    if "lobby" in kinds:
        P["won"], P["banner"] = pic(pic_sign("OUR TROPHIES", (52, 36, 26), (232, 196, 110), w=640, h=80, size=50)), [pic(pic_banner(k)) for k in range(3)]
    if "data" in kinds:
        def rack(d, w, h):
            for i in range(20):
                d.rectangle((8, 8 + i * 25, w - 8, 28 + i * 25), fill=(44, 48, 54))
                for k in range(9):
                    d.ellipse((18 + k * 15, 14 + i * 25, 25 + k * 15, 21 + i * 25), fill=[(60, 220, 120), (60, 160, 240), (30, 34, 38)][(i * 7 + k * 5) % 3])
        P["rack"] = pic(draw(192, 512, (22, 24, 28), rack))
    if "lounge" in kinds:
        def vend(d, w, h):
            for r in range(5):
                for k in range(6):
                    d.rounded_rectangle((14 + k * 40, 16 + r * 84, 44 + k * 40, 84 + r * 84), 8, fill=[(226, 75, 74), (55, 138, 221), (239, 159, 39), (99, 153, 34), (240, 240, 236)][(r * 2 + k) % 5])
                d.rectangle((0, 90 + r * 84, w, 96 + r * 84), fill=(90, 96, 104))
        P["vend"] = pic(draw(256, 448, (20, 30, 46), vend))
    picture = atlas(s)
    shell(s, plan, P)
    corridor(s, plan, P, n == 0)
    stairs(s, P)
    for q in plan.rooms:
        if q["k"] == "stairs":
            continue
        i0, j0, i1, j1 = q["r"]
        W, D = (i1 - i0 + 1) * CS, (j1 - j0 + 1) * CS
        du = (q["door"] - i0 + 0.5) * CS

        def lamps(w, d, nx, ny, power=1.0):
            for a in range(nx):
                for b in range(ny):
                    s.lamp((a + 0.5) * w / nx, (b + 0.5) * d / ny, 1.2, 0.6, power)
        P["lamps"] = lamps
        if j0 > 4 or q["k"] == "lobby":
            with s.at(i0 * CS, j0 * CS):
                ROOMS[q["k"]](s, q, W, D, du, P)
        else:
            with s.at((i1 + 1) * CS, 4 * CS, math.pi):
                ROOMS[q["k"]](s, q, W, D, W - du, P)
    place_charts(s)
    L, C = bake(s, n)
    light = tone(smooth(L, s))
    C = tone(C)
    pal = np.zeros((64, 64, 3), np.float32)
    for i, c in enumerate(s.colours):
        pal[i // 16 * 4:i // 16 * 4 + 4, i % 16 * 4:i % 16 * 4 + 4] = c
    assert len(s.colours) <= 256
    images, prims, k = {"light": jpg(light * 255, 88), "pics": jpg(picture, 82), "palette": cv2.imencode(".png", pal.astype(np.uint8)[:, :, ::-1])[1].tobytes()}, [], 0
    order = []
    for (name, lt), p in s.parts.items():
        if lt == "corner":
            order += [(name, i) for i in range(len(p.p))]
    cof = {o: C[i] for i, o in enumerate(order)}
    for (name, lt), p in s.parts.items():
        if name in mats and name not in images:
            images[name] = jpg(mats[name][0], 80)
        prims.append(((lt or "glow") + ":" + name, None if name == "glass" else name, "light" if lt == "map" else None, np.array(p.p, np.float64), np.array(p.uv, np.float64),
                      np.array([s.place_lm(q) for q in p.lm]) if lt == "map" else None, np.array([cof[name, i] for i in range(len(p.p))]) if lt == "corner" else None))
    raw, out = os.path.join(TMP, f"in{n}.glb"), os.path.join(WEB, "models", f"uiu_in_{n}.glb")
    write_glb(raw, prims, images)
    subprocess.run(["node", packer, "-i", raw, "-o", out, "-c", "-km", "-vp", "14", "-vt", "15", "-vc", "8"], check=True)
    print(f"{F['n']}: {sum(len(p.p) for p in s.parts.values()) * 2} triangles, {len(prims)} materials, {len(s.colours)} colours, {len(s.seats)} seats, {os.path.getsize(out) // 1024} KB", flush=True)
    cells = []
    for j in range(NY):                                                        # per cell: room number (-1 corridor, -2 shut) and open sides (e w n s)
        for i in range(NX):
            if plan.kind(i, j) is None:
                cells.append([-2, 0])
                continue
            o = 0
            for bit, (a, b) in enumerate(((1, 0), (-1, 0), (0, 1), (0, -1))):
                if plan.edge((i, j), (i + a, j + b)) in ("open", "door", "gate"):
                    o |= 1 << bit
            cells.append([plan.number(i, j), o])
    walls = []                                                                 # walls as boxes: between the cells, with holes for the doors
    for axis in "xy":
        for line in range((NX if axis == "y" else NY) + 1):
            for c in range(NX if axis == "x" else NY):
                a, b = ((c, line - 1), (c, line)) if axis == "x" else ((line - 1, c), (line, c))
                kind = plan.edge(a, b)
                if kind in ("open", "none"):
                    continue
                gap = {"door": DOOR_W, "gate": 2.2}.get(kind, 0)
                for u, v in [(0, CS)] if not gap else [(0, (CS - gap) / 2), ((CS + gap) / 2, CS)]:
                    r = (c * CS + u, line * CS - T / 2, c * CS + v, line * CS + T / 2) if axis == "x" else (line * CS - T / 2, c * CS + u, line * CS + T / 2, c * CS + v)
                    walls.append([round(v, 2) for v in r] + [1])
    return dict(n=F["n"], s=F["s"], what=F["what"], rooms=[dict(r=q["r"], k=q["k"], t=q["t"]) for q in plan.rooms], cells=cells, solid=walls + s.solid, seats=s.seats, spots=s.spots)


if __name__ == "__main__":
    os.makedirs(TMP, exist_ok=True)
    path = os.path.join(WEB, "data", "uiu_inside.json")
    data = json.load(open(path)) if os.path.exists(path) else dict(floors=[None] * len(FLOORS))
    repo = load_repo(sys.argv[1])
    mats = materials(repo)
    data.update(cs=CS, nx=NX, ny=NY, h=H)
    for n in [int(v) for v in sys.argv[3:]] or range(len(FLOORS)):
        data["floors"][n] = floor_file(n, mats, repo, sys.argv[2])
        json.dump(data, open(path, "w"), separators=(",", ":"))
