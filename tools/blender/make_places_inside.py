"""
Builds the inside of the police station, the fire station, the clinics and the big hospital, with the same tools as UIU.

    python tools/blender/make_places_inside.py UIU-3D-Packs node_modules/gltfpack/cli.js [police fire clinic hospital]

Rooms and furniture are our own work; the plans are invented, they are not the real plans of these buildings. The stone and steel
pictures come from "UIU 3D Packs" by MD Anik Hasan (mdanikhasan.com), CC BY-NC 4.0.
Output: models/in_<name>.glb and data/places_inside.json (walls, doors, furniture, chairs, things to do: same form as uiu_inside.json).
"""
import json
import math
import os
import subprocess
import sys

import cv2
import numpy as np

import make_uiu_inside as U
from make_uiu_inside import CS, DARK, GREY, H, STEEL, T, WHITE, chair, desk, draw, centre, flat, font, monitor, office_chair, pic_sign, plant, shelf, sofa, tone

PI = math.pi
BLUE, KHAKI, RED = (24, 60, 116), (120, 112, 78), (196, 40, 32)

# r: cells of a room. side: where its door wall is (s = the room lies north of its door, n = south of it, w = east of it).
# door: the two cells the door joins. Every other cell inside the grid is hall or corridor, unless it is in "shut".
PLACES = dict(
    police=dict(n="Vatara Police Station", nx=9, ny=9, gate=4, wall="w_police", floor="terrazzo",
                shut=[(4, 0, 8, 0), (5, 8, 8, 8)], rooms=[
                    dict(r=(0, 6, 1, 8), k="oc", t="OC room", side="s", door=((1, 5), (1, 6))),
                    dict(r=(2, 6, 4, 8), k="cid", t="Investigation", side="s", door=((3, 5), (3, 6))),
                    dict(r=(5, 5, 8, 7), k="control", t="Control room", side="s", door=((6, 4), (6, 5)), glass=True),
                    dict(r=(4, 1, 8, 3), k="lockup", t="Lockup", side="n", door=((5, 4), (5, 3))),
                    dict(r=(0, 0, 1, 2), k="arms", t="Armoury", side="n", door=((1, 3), (1, 2))),
                    dict(r=(2, 0, 3, 2), k="rest", t="Officers", side="n", door=((3, 3), (3, 2)))]),
    fire=dict(n="Fire Station Baridhara", nx=7, ny=5, gate=2, wall="w_fire", floor="terrazzo", shut=[], rooms=[
        dict(r=(0, 3, 2, 4), k="watch", t="Watch room", side="s", door=((1, 2), (1, 3)), glass=True),
        dict(r=(3, 3, 6, 4), k="gear", t="Gear room", side="s", door=((4, 2), (4, 3))),
        dict(r=(0, 0, 3, 1), k="dorm", t="Dormitory", side="n", door=((2, 2), (2, 1))),
        dict(r=(4, 0, 6, 1), k="mess", t="Kitchen", side="n", door=((5, 2), (5, 1)))]),
    clinic=dict(n="Clinic", nx=5, ny=6, gate=2, wall="w_clinic", floor="vitrified", shut=[], rooms=[
        dict(r=(0, 4, 2, 5), k="er", t="Emergency", side="s", door=((1, 3), (1, 4))),
        dict(r=(0, 0, 1, 1), k="doctor", t="Doctor", side="n", door=((1, 2), (1, 1))),
        dict(r=(2, 0, 2, 1), k="pharmacy", t="Pharmacy", side="n", door=((2, 2), (2, 1)), glass=True),
        dict(r=(3, 0, 4, 3), k="ward", t="Ward", side="w", door=((2, 3), (3, 3))),
        dict(r=(3, 4, 4, 5), k="ot", t="Operation", side="s", door=((3, 3), (3, 4)))]),
    hospital=dict(n="United Medical College Hospital", nx=11, ny=7, gate=3, wall="w_clinic", floor="vitrified", shut=[], rooms=[
        dict(r=(0, 5, 3, 6), k="er", t="Emergency", side="s", door=((1, 4), (1, 5)), glass=True),
        dict(r=(0, 0, 1, 1), k="pharmacy", t="Pharmacy", side="n", door=((1, 2), (1, 1)), glass=True),
        dict(r=(2, 0, 3, 1), k="doctor", t="Doctor", side="n", door=((3, 2), (3, 1))),
        dict(r=(4, 4, 7, 6), k="ward", t="Ward", side="s", door=((6, 3), (6, 4))),
        dict(r=(8, 4, 10, 6), k="icu", t="ICU", side="s", door=((9, 3), (9, 4)), glass=True),
        dict(r=(4, 0, 6, 2), k="ot", t="Operation", side="n", door=((5, 3), (5, 2))),
        dict(r=(7, 0, 10, 2), k="ward", t="Children", side="n", door=((8, 3), (8, 2)))]),
)


class Plan:
    """Answers the same questions as the Plan of UIU, for a free set of rooms."""
    def __init__(self, p):
        self.p, self.rooms, self.of, self.ground = p, [dict(q) for q in p["rooms"]], {}, True
        cells = lambda r: [(i, j) for i in range(r[0], r[2] + 1) for j in range(r[1], r[3] + 1)]
        self.shut = {c for r in p["shut"] for c in cells(r)}
        for n, q in enumerate(self.rooms):
            for c in cells(q["r"]):
                self.of[c] = n

    def kind(self, i, j):
        if not (0 <= i < self.p["nx"] and 0 <= j < self.p["ny"]) or (i, j) in self.shut:
            return None
        return self.rooms[self.of[i, j]]["k"] if (i, j) in self.of else "way"

    def number(self, i, j):
        return self.of.get((i, j), -1)

    def edge(self, a, b):
        ka, kb = self.kind(*a), self.kind(*b)
        if ka is None and kb is None:
            return "none"
        if ka is None or kb is None:
            c, o = (a, b) if ka is None else (b, a)
            if c in self.shut:
                return "wall"
            if c == (-1, self.p["gate"]):
                return "gate"
            q = self.rooms[self.number(*o)] if self.number(*o) >= 0 else dict(k="way", side="s")
            far = c[1] >= self.p["ny"] if q["side"] == "s" else c[1] < 0 if q["side"] == "n" else c[0] >= self.p["nx"]
            return "wall" if q["k"] in ("lockup", "arms", "ot") or far and q["k"] in ("control", "icu", "oc", "cid", "watch", "mess", "pharmacy") else "window"
        n, m = self.number(*a), self.number(*b)
        if n == m:
            return "open"
        for q in self.rooms:
            if {a, b} == set(q["door"]):
                return "door"
        q = self.rooms[max(n, m)]
        return "glass" if q.get("glass") and "way" in (ka, kb) and (a[1] == b[1]) == (q["side"] == "w") else "wall"


# ------------------------------------------------------------------ pictures
def dado(top, low, line):
    """A wall as high as the room: washable paint below, a line, light paint above."""
    a = flat(top, 512, 1.4, 1, 5)
    n = int(512 * (1 - 1.25 / 3.2))
    a[n:] = flat(low, 512, 1.6, 1, 6)[n:]
    a[n - 9:n] = line
    a[-60:] *= np.linspace(1, 0.88, 60)[:, None, None]
    return a


def terrazzo(n=512):
    a, r = flat((172, 168, 158), n, 2, 0, 3), np.random.default_rng(8)
    for _ in range(5200):
        c = [(120, 112, 102), (206, 202, 192), (96, 92, 90), (150, 118, 96)][r.integers(0, 4)]
        cv2.ellipse(a, (int(r.integers(0, n)), int(r.integers(0, n))), (int(r.integers(1, 5)), int(r.integers(1, 3))), float(r.uniform(0, 180)), 0, 360, [float(v) for v in c], -1)
    a = cv2.GaussianBlur(a, (0, 0), 0.6)
    a[:2], a[:, :2] = 118, 118
    return a


def vitrified(n=512):
    a = flat((222, 222, 216), n, 1.2, 0, 3) + 3.0 * cv2.resize(np.random.default_rng(1).normal(0, 1, (8, 8)).astype(np.float32), (n, n), interpolation=cv2.INTER_CUBIC)[:, :, None]
    m = n // 2
    for k in (0, m):
        a[k:k + 2], a[:, k:k + 2] = 176, 176
    return a


def lines(title, rows, bg=(250, 250, 246), fg=(24, 60, 116), w=512, h=384):
    def fn(d, w_, h_):
        d.rectangle((0, 0, w_, 58), fill=fg)
        centre(d, (w_ / 2, 29), title, font(34), (255, 255, 255))
        for i, t in enumerate(rows):
            d.text((22, 78 + i * 42), t, font=font(25, i == 0 and False), fill=(40, 40, 44))
    return draw(w, h, bg, fn)


def pic_wanted(k):
    def fn(d, w, h):
        centre(d, (w / 2, 34), "WANTED", font(48), (170, 30, 24))
        s = [(196, 150, 116), (150, 104, 76), (176, 128, 96)][k]
        d.rectangle((46, 66, w - 46, 268), fill=(206, 204, 196))
        d.ellipse((w / 2 - 44, 96, w / 2 + 44, 206), fill=s)
        d.pieslice((w / 2 - 50, 84, w / 2 + 50, 190), 180, 360, fill=(30, 26, 24))
        d.rectangle((w / 2 - 70, 220, w / 2 + 70, 268), fill=[(60, 70, 90), (120, 50, 46), (70, 90, 60)][k])
        for x in (-18, 18):
            d.ellipse((w / 2 + x - 5, 142, w / 2 + x + 5, 150), fill=(20, 20, 20))
        d.line((w / 2 - 14, 178, w / 2 + 14, 178), fill=(90, 50, 40), width=4)
        centre(d, (w / 2, 296), ["Theft", "Robbery", "Stolen car"][k], font(28), (40, 40, 40))
    return draw(256, 320, (244, 238, 220), fn)


def pic_case():
    """The board of the investigators: photos, notes and a red thread."""
    def fn(d, w, h):
        P = [(150, 110), (400, 80), (660, 130), (860, 90), (250, 330), (520, 350), (800, 340)]
        for a, b in ((0, 1), (1, 2), (2, 3), (0, 4), (4, 5), (5, 2), (5, 6)):
            d.line((*P[a], *P[b]), fill=(200, 40, 36), width=5)
        for i, (x, y) in enumerate(P):
            d.rectangle((x - 70, y - 54, x + 70, y + 54), fill=[(250, 248, 236), (246, 226, 120), (250, 248, 236)][i % 3])
            if i % 3 == 1:
                for k, t in enumerate((["Notun", "Bazar"], ["Who has", "the car?"], ["19:40", "seen here"])[i // 3]):
                    d.text((x - 58, y - 34 + k * 32), t, font=font(24), fill=(40, 40, 44))
            else:
                d.rectangle((x - 60, y - 44, x + 60, y + 34), fill=[(120, 136, 150), (0, 0, 0), (150, 120, 100)][i % 3])
                d.ellipse((x - 20, y - 34, x + 20, y + 14), fill=(196, 150, 116))
            d.ellipse((x - 7, y - 58, x + 7, y - 44), fill=(200, 40, 36))
        d.text((24, h - 50), "OPEN CASES", font=font(34), fill=(255, 255, 255))
    return draw(1024, 512, (150, 112, 76), fn)


def pic_city():
    """The map on the wall of the control room: the real streets of the game."""
    d = json.load(open(os.path.join(U.WEB, "data", "map.json"), encoding="utf-8"))
    im = np.full((512, 1024, 3), (236, 232, 222), np.uint8)
    k = min(1024 / d["W"], 512 / d["H"])
    at = lambda x, y: (int(512 + x * k), int(256 - y * k))
    for r in d["r"]:
        p = np.array([at(r["p"][i], r["p"][i + 1]) for i in range(0, len(r["p"]) - 1, 2)])
        cv2.polylines(im, [p], False, (232, 160, 60) if r["w"] > 9 else (255, 255, 255), 5 if r["w"] > 9 else 2, cv2.LINE_AA)
    for b in d["b"]:
        cv2.circle(im, at(b[3], b[4]), 1, (178, 170, 158), -1)
    for lab in d["l"]:
        if lab["k"] in ("police", "fire", "hospital"):
            cv2.circle(im, at(lab["x"], lab["y"]), 9, {"police": (24, 95, 165), "fire": (226, 75, 74), "hospital": (212, 83, 126)}[lab["k"]], -1, cv2.LINE_AA)
    return im.astype(np.float32)


def pic_camera(k):
    """A camera picture of a street."""
    def fn(d, w, h):
        d.rectangle((0, 0, w, h * 0.4), fill=(150, 168, 180))
        r = np.random.default_rng(k)
        for i in range(9):
            x, t = i * w / 9, h * r.uniform(0.05, 0.3)
            d.rectangle((x, t, x + w / 9 - 2, h * 0.55), fill=tuple(int(v) for v in r.integers(90, 170, 3)))
        d.polygon([(w * 0.42, h * 0.45), (w * 0.58, h * 0.45), (w, h), (0, h)], fill=(74, 76, 80))
        for i in range(5):
            y = h * (0.5 + i * 0.1)
            d.rectangle((w / 2 - 2 - i, y, w / 2 + 2 + i, y + 8), fill=(230, 226, 210))
        for i in range(3):
            x, y, s = w * r.uniform(0.3, 0.7), h * r.uniform(0.55, 0.85), 14 + 10 * r.random()
            d.rectangle((x - s, y - s * 0.6, x + s, y + s * 0.5), fill=[(200, 60, 50), (60, 110, 60), (220, 220, 220)][i])
        d.text((8, 6), f"CAM {k + 1}", font=font(20), fill=(255, 255, 255))
    return draw(320, 200, (60, 60, 60), fn)


def pic_heart():
    def fn(d, w, h):
        for j, (c, a) in enumerate((((70, 230, 120), 1), ((240, 210, 70), 0.5), ((90, 190, 250), 0.35))):
            p, y = [], 40 + j * 56
            for x in range(0, w - 70, 3):
                t = (x % 74) / 74
                p.append((x, y - a * (26 * math.exp(-((t - 0.45) / 0.03) ** 2) - 9 * math.exp(-((t - 0.52) / 0.03) ** 2) + 5 * math.exp(-((t - 0.75) / 0.07) ** 2)) - (4 * math.sin(x / 11) if j else 0)))
            d.line(p, fill=c, width=3)
            d.text((w - 64, y - 26), ["78", "98", "16"][j], font=font(34), fill=c)
    return draw(320, 200, (8, 12, 16), fn)


def pic_cross():
    def fn(d, w, h):
        d.rectangle((w * 0.38, h * 0.14, w * 0.62, h * 0.86), fill=(206, 36, 44))
        d.rectangle((w * 0.14, h * 0.38, w * 0.86, h * 0.62), fill=(206, 36, 44))
    return draw(256, 256, (250, 250, 248), fn)


def pic_flag():
    return draw(320, 192, (0, 106, 78), lambda d, w, h: d.ellipse((w * 0.45 - 60, h / 2 - 60, w * 0.45 + 60, h / 2 + 60), fill=(244, 42, 65)))


def pic_body():
    def fn(d, w, h):
        centre(d, (w / 2, 26), "FIRST AID", font(30), (30, 60, 100))
        for i, (t, c) in enumerate((("1  Is it safe?", (30, 130, 90)), ("2  Call for help", (200, 60, 50)), ("3  Stop the blood", (200, 60, 50)), ("4  Keep him warm", (230, 150, 40)), ("5  Do not move him", (50, 100, 170)))):
            d.rounded_rectangle((18, 58 + i * 62, w - 18, 108 + i * 62), 10, fill=(238, 240, 240), outline=c, width=4)
            d.text((34, 68 + i * 62), t, font=font(24), fill=(40, 40, 44))
    return draw(320, 380, (252, 252, 250), fn)


def pic_medicine(seed):
    r = np.random.default_rng(seed)

    def fn(d, w, h):
        x = 0
        while x < w:
            q, t = int(r.integers(14, 40)), int(r.integers(34, h - 4))
            c = [(236, 238, 238), (70, 140, 200), (210, 70, 60), (90, 170, 110), (240, 190, 70), (236, 238, 238)][r.integers(0, 6)]
            d.rectangle((x, h - t, x + q - 2, h), fill=c)
            d.rectangle((x + 2, h - t * 0.62, x + q - 4, h - t * 0.4), fill=tuple(int(v * 0.72) for v in c))
            x += q
    return draw(512, 80, (74, 84, 92), fn)


# ------------------------------------------------------------------ furniture
def bed(s, x, y, a, P, seed=0, patient=True, screen=True, child=False):
    """Hospital bed; the head is on the +y side, at the wall."""
    ln, w = (1.6, 0.8) if child else (2.0, 0.92)
    with s.at(x, y, a):
        s.box((206, 212, 216), 0, 0, 0.42, w, ln, 0.07)
        s.box((236, 238, 240), 0, -0.02, 0.53, w - 0.06, ln - 0.06, 0.14)
        s.box([(120, 170, 196), (128, 184, 158), (196, 150, 164)][seed % 3], 0, -ln * 0.16, 0.615, w - 0.02, ln * 0.62, 0.035)
        s.box((250, 250, 248), 0, ln / 2 - 0.26, 0.64, w * 0.62, 0.32, 0.1)
        for q in (-1, 1):
            s.box((190, 198, 204), 0, q * ln / 2, 0.62 + 0.13 * (q > 0), w, 0.04, 0.5 + 0.26 * (q > 0))
            s.box(STEEL, q * w / 2, 0.1, 0.78, 0.025, ln * 0.45, 0.025)
            for z in (-ln * 0.12, ln * 0.12, 0.1 + ln * 0.22):
                s.box(STEEL, q * w / 2, z, 0.64, 0.02, 0.02, 0.28, skip="tb")
            for k in (-1, 1):
                s.box(DARK, q * (w / 2 - 0.08), k * (ln / 2 - 0.1), 0.2, 0.04, 0.04, 0.4, skip="tb")
                s.tube(DARK, q * (w / 2 - 0.08), k * (ln / 2 - 0.1), 0, 0.05, 0.08, 8)
        s.block(-w / 2, -ln / 2, w / 2, ln / 2)
        s.tube(STEEL, w / 2 + 0.22, ln / 2 - 0.2, 0, 0.014, 1.85, 6)                                  # drip
        s.box(STEEL, w / 2 + 0.22, ln / 2 - 0.2, 1.84, 0.26, 0.014, 0.014)
        s.box((214, 226, 232), w / 2 + 0.33, ln / 2 - 0.2, 1.68, 0.11, 0.04, 0.2)
        s.tube(DARK, w / 2 + 0.22, ln / 2 - 0.2, 0.0, 0.16, 0.03, 10)
        if screen:
            s.box((226, 230, 232), -w / 2 - 0.32, ln / 2 - 0.24, 0.4, 0.42, 0.4, 0.8, skip="b")
            monitor(s, -w / 2 - 0.32, ln / 2 - 0.2, 0.8, 0, P["heart"], 0.36)
            s.block(-w / 2 - 0.55, ln / 2 - 0.46, -w / 2 - 0.1, ln / 2)
        if patient:
            s.seat(0, 0.0, 0, "child" if child else "patient", 0.66)


def curtain(s, x0, y0, x1, y1, col, z0=0.35, z1=2.15, closed=1.0):
    """A curtain on a rail, in folds."""
    L = math.hypot(x1 - x0, y1 - y0)
    dx, dy = (x1 - x0) / L, (y1 - y0) / L
    s.box((214, 218, 220), (x0 + x1) / 2, (y0 + y1) / 2, z1 + 0.03, L if abs(dx) > 0.5 else 0.025, 0.025 if abs(dx) > 0.5 else L, 0.025)
    n = max(4, int(L * closed / 0.11))
    P = [(x0 + dx * L * closed * i / n - dy * 0.05 * (-1) ** i, y0 + dy * L * closed * i / n + dx * 0.05 * (-1) ** i) for i in range(n + 1)]
    for i, (a, b) in enumerate(zip(P, P[1:])):
        c = tuple(int(v * (1 if i % 2 else 0.86)) for v in col)
        A, B = s.w(*a), s.w(*b)
        s.quad(c, [(*A, z0), (*B, z0), (*B, z1), (*A, z1)])
        s.quad(c, [(*B, z0), (*A, z0), (*A, z1), (*B, z1)])


def cabinet(s, x, y, a, w=0.95, h=1.9, d=0.45, col=(150, 156, 160), doors=2):
    with s.at(x, y, a):
        s.box(col, 0, 0, h / 2, w, d, h, skip="b")
        for i in range(doors):
            u = -w / 2 + w * (i + 0.5) / doors
            s.box(tuple(int(v * 1.08) for v in col), u, -d / 2 - 0.006, h / 2, w / doors - 0.03, 0.012, h - 0.08)
            s.box(DARK, u + w / doors * 0.32, -d / 2 - 0.02, h * 0.55, 0.02, 0.02, 0.14)
            for z in (0.86, 0.89, 0.92):
                s.box(DARK, u, -d / 2 - 0.014, h * z, w / doors * 0.5, 0.004, 0.012)
        s.block(-w / 2, -d / 2, w / 2, d / 2, True)


def bench(s, x, y, a, n=3, look="visitor", col=(60, 104, 150)):
    """Steel bench with n seats (waiting room)."""
    with s.at(x, y, a):
        for k in range(n):
            u = (k - (n - 1) / 2) * 0.56
            s.box(col, u, 0, 0.44, 0.5, 0.46, 0.035)
            s.box(col, u, -0.25, 0.72, 0.5, 0.035, 0.42, tilt=0.12)
            s.seat(u, 0.02, 0, look)
        s.box(STEEL, 0, -0.06, 0.38, n * 0.56, 0.06, 0.05)
        for q in (-1, 1):
            s.box(STEEL, q * (n * 0.28 - 0.18), -0.02, 0.19, 0.05, 0.5, 0.36, skip="b")
        s.block(-n * 0.28, -0.3, n * 0.28, 0.24)


def counter(s, x, y, a, w, P, front="wood", top=(214, 210, 202), sign=None, h=1.08):
    """A long desk; visitors stand on the -y side."""
    with s.at(x, y, a):
        s.box("dark_wood" if front == "wood" else front, 0, 0, h / 2 - 0.02, w, 0.68, h - 0.04, skip="b")
        for k in range(int(w / 0.22) if front == "wood" else 0):
            s.box("wood" if front == "wood" else tuple(int(v * 1.12) for v in front), -w / 2 + 0.11 + k * 0.22, -0.35, h / 2 - 0.02, 0.1, 0.03, h - 0.1, skip="tb")
        s.box(top, 0, -0.04, h, w + 0.16, 0.84, 0.05)
        s.block(-w / 2, -0.44, w / 2, 0.38)
        if sign:
            s.frame(sign, 0, -0.37, h * 0.62, min(w * 0.72, 2.4), min(w * 0.72, 2.4) / 6, 0, None, None, 0.01)


def ceiling_lamps(s, W, D, nx, ny, power=1.0):
    for a in range(nx):
        for b in range(ny):
            s.lamp((a + 0.5) * W / nx, (b + 0.5) * D / ny, 1.2, 0.6, power)


# ------------------------------------------------------------------ rooms: u along the door wall, v away from it. du: where the door is
def room_oc(s, W, D, du, P):
    s.box((116, 36, 40), W / 2, D * 0.55, 0.006, W * 0.72, D * 0.5, 0.012)
    with s.at(W / 2, D - 2.1):
        s.box("dark_wood", 0, 0, 0.4, 2.2, 0.95, 0.76, skip="b")
        s.box("dark_wood", 0, 0, 0.79, 2.36, 1.08, 0.05)
        s.box((36, 80, 60), 0, 0.1, 0.819, 1.1, 0.6, 0.008)
        monitor(s, 0.78, 0.15, 0.815, PI * 0.9, P["screens"][0])
        s.box((240, 238, 230), -0.7, -0.1, 0.84, 0.24, 0.32, 0.05, a=0.2)
        s.box(DARK, -0.72, 0.3, 0.86, 0.22, 0.18, 0.09)
        s.box((210, 180, 90), 0, -0.36, 0.85, 0.5, 0.05, 0.09)
        for k in range(3):                                                 # small flag on the desk
            s.box(STEEL, 0.32, -0.2, 0.95, 0.01, 0.01, 0.3) if k == 0 else None
        s.block(-1.2, -0.55, 1.2, 0.55)
        office_chair(s, 0, 0.95, PI, "police")
        chair(s, -0.55, -1.05, 0, (70, 40, 30), "visitor", True)
        chair(s, 0.55, -1.05, 0, (70, 40, 30), "visitor", False)
    s.frame(P["flag"], W * 0.24, D - T / 2, 1.75, 1.0, 0.6, 0)
    s.frame(P["ranks"], W * 0.74, D - T / 2, 1.75, 1.1, 0.8, 0)
    sofa(s, 0.62, D * 0.42, -PI / 2, 1.9, (62, 52, 46))
    cabinet(s, W - 0.4, D * 0.42, -PI / 2, 1.5, 2.0, 0.42, (112, 74, 46), 3)
    plant(s, 0.45, D - 0.45, 1.5, 4)
    s.spot("oc", W / 2, D - 3.6, 1.5)
    ceiling_lamps(s, W, D, 1, 2)


def room_cid(s, W, D, du, P):
    for u in (1.5, W - 1.6):
        for v in (D - 1.7, D - 4.6):
            desk(s, u, v, 0, 1.5, 0.75, 0.75, "wood")
            monitor(s, u - 0.25, v + 0.15, 0.75, 0, P["screens"][int(u + v) % 3])
            s.box((58, 62, 68), u - 0.25, v - 0.14, 0.762, 0.4, 0.13, 0.018)
            for k in range(4):                                             # files
                s.box([(196, 160, 96), (150, 60, 50), (70, 100, 140), (206, 196, 170)][k], u + 0.48, v + 0.05, 0.77 + k * 0.035, 0.24, 0.33, 0.032, a=0.06 * k)
            office_chair(s, u - 0.1, v - 0.72, 0, "police")
    s.frame(P["case"], W / 2, D - T / 2, 1.65, 2.4, 1.2, 0)
    for k in range(3):
        s.frame(P["wanted"][k], W - T / 2, 1.3 + k * 0.72, 1.6, 0.56, 0.7, -PI / 2)
    for k in range(4):
        cabinet(s, 0.3, 1.0 + k * 0.5, PI / 2, 0.48, 1.34, 0.6, (146, 150, 154), 1)
    s.spot("wanted", W - 0.8, 2.0, 1.4)
    ceiling_lamps(s, W, D, 2, 2)


def room_control(s, W, D, du, P):
    for k in range(6):                                                     # the camera wall
        s.box(DARK, W / 2 - 3.1 + (k % 3) * 1.25, D - 0.14, 2.35 - (k // 3) * 0.8, 1.2, 0.1, 0.76)
        s.frame(P["cams"][k], W / 2 - 3.1 + (k % 3) * 1.25, D - 0.2, 2.35 - (k // 3) * 0.8, 1.12, 0.68, 0, None, None, 0.012)
    s.frame(P["city"], W / 2 + 2.3, D - T / 2, 1.9, 3.0, 1.5, 0)
    for v in (D - 2.3, D - 4.9):
        for u in (W / 2 - 2.9, W / 2, W / 2 + 2.9):
            s.box((196, 192, 184), u, v, 0.73, 2.5, 0.8, 0.045)
            s.box(GREY, u, v + 0.3, 0.45, 2.3, 0.02, 0.5)
            for q in (-1.15, 1.15):
                s.box(GREY, u + q, v, 0.36, 0.05, 0.7, 0.72, skip="tb")
            for q in (-0.62, 0.0, 0.62):
                monitor(s, u + q, v + 0.18, 0.75, -q * 0.25, P["screens"][int(abs(q) * 3) % 3] if q else P["city"], 0.56)
            s.box((58, 62, 68), u, v - 0.16, 0.765, 0.44, 0.14, 0.018)
            s.tube(DARK, u + 0.85, v - 0.1, 0.75, 0.03, 0.22, 6)               # radio
            s.box(DARK, u + 0.85, v - 0.02, 0.8, 0.22, 0.14, 0.1)
            s.block(u - 1.25, v - 0.42, u + 1.25, v + 0.42)
            office_chair(s, u - 0.5, v - 0.75, 0.1, "police")
            office_chair(s, u + 0.6, v - 0.75, -0.1, "police", v > D - 3)
    s.spot("control", du, 1.6, 2.0)
    ceiling_lamps(s, W, D, 3, 2, 0.75)


def bars(s, x0, y0, x1, y1, door=None):
    """Prison bars from (x0, y0) to (x1, y1), with an open sliding gate at door = (from, to) metres along the line."""
    L = math.hypot(x1 - x0, y1 - y0)
    with s.at(x0, y0, math.atan2(y1 - y0, x1 - x0)):
        n = int(L / 0.13)
        for i in range(n + 1):
            u = i * L / n
            if door and door[0] < u < door[1]:
                continue
            s.tube((74, 78, 84), u, 0, 0, 0.014, 2.75, 6, top=False)
        for z in (0.06, 1.05, 2.05, 2.75):
            for a, b in [(0, L)] if not door or z > 2.0 else [(0, door[0]), (door[1], L)]:
                s.box((74, 78, 84), (a + b) / 2, 0, z, b - a, 0.05, 0.06)
        s.box("w_plain", L / 2, 0, (2.78 + H) / 2, L, 0.12, H - 2.78, skip="tb")
        if door:                                                           # the gate itself, pushed aside in front of the bars
            for i in range(9):
                s.tube((112, 96, 60), door[0] - 0.05 - i * 0.13, -0.08, 0.05, 0.015, 2.0, 6, top=False)
            for z in (0.08, 1.0, 2.05):
                s.box((112, 96, 60), door[0] - 0.57, -0.08, z, 1.1, 0.05, 0.06)
            s.box(DARK, door[0] - 0.08, -0.13, 1.05, 0.12, 0.05, 0.18)
        for a, b in [(0, L)] if not door else [(0, door[0]), (door[1], L)]:
            s.block(a, -0.06, b, 0.06)


def room_lockup(s, W, D, du, P):
    """In front the passage with the guard, behind it two cells with bars."""
    y = 3.4
    m = W * 0.5 + 0.6
    x0 = 2.6                                                               # left of the cells: guard desk and property shelf
    for x in (x0, m):
        s.box("w_plain", x, (y + D) / 2, H / 2, 0.16, D - y, H, skip="tb")
        s.block(x - 0.1, y, x + 0.1, D, True)
    bars(s, x0, y, m, y, (1.6, 2.7))
    bars(s, m, y, W, y, (1.6, 2.7))
    for i, (a, b) in enumerate(((x0, m), (m, W))):
        for q, u in ((-1, a + 0.32), (1, b - 0.32)):                       # concrete benches along the walls
            s.box((168, 164, 156), u, (y + D) / 2 + 0.7, 0.22, 0.44, D - y - 1.8, 0.44, skip="b")
            s.block(u - 0.22, y + 1.6, u + 0.22, D - 0.2)
            for k in range(2):
                s.seat(u - q * 0.02, y + 2.2 + k * 1.3, PI / 2 * q, "prisoner", 0.44)
        s.box((110, 104, 96), (a + b) / 2, D - 0.6, 0.02, 1.7, 0.8, 0.03)     # mats, a jug, a small barred window
        s.tube((60, 110, 160), (a + b) / 2 + 1.1, D - 0.35, 0, 0.1, 0.24, 8, 0.07)
        s.frame(P["sky"], (a + b) / 2, D - T / 2, 2.45, 1.1, 0.5, 0, None)
        for k in range(8):
            s.box((74, 78, 84), (a + b) / 2 - 0.5 + k * 0.143, D - T / 2 - 0.06, 2.45, 0.02, 0.02, 0.5, skip="tb")
        s.frame(P["cell"][i], a + 0.75, y - 0.06, 2.42, 0.5, 0.25, 0, None, None, 0.02)
        s.spot("lockup", a + 2.15, y - 0.6, 1.9)
        s.lamp((a + b) / 2, (y + D) / 2, 0.9, 0.6, 1.5)
    desk(s, 1.2, 4.6, PI, 1.5, 0.7, 0.75, "wood")
    s.box((226, 214, 180), 1.1, 4.6, 0.77, 0.5, 0.34, 0.035)
    s.box((210, 180, 90), 1.65, 4.6, 0.76, 0.14, 0.1, 0.02)
    office_chair(s, 1.2, 5.4, PI, "police")
    shelf(s, 1.2, D - 0.35, 0, P["files"], 2.0, 2.05)
    s.stand(W - 0.6, 2.4, PI / 2, "police")
    s.frame(P["rules"], 0.08, 2.0, 1.6, 0.9, 0.7, PI / 2)
    for x in (2.5, W / 2 + 1, W - 2.4):
        s.lamp(x, 1.7, 1.2, 0.3, 1.5)


def room_arms(s, W, D, du, P):
    for k in range(2):                                                     # racks behind a counter
        x = 1.5 + k * 2.6
        s.box((72, 78, 70), x, D - 0.22, 1.15, 2.2, 0.1, 2.0)
        for i in range(8):
            u = x - 0.95 + i * 0.27
            s.box((72, 48, 32), u, D - 0.33, 0.62, 0.05, 0.09, 0.34)
            s.box(DARK, u, D - 0.33, 1.05, 0.035, 0.05, 0.62)
        s.box((52, 56, 52), x, D - 0.34, 0.4, 2.2, 0.16, 0.05)
        s.block(x - 1.1, D - 0.5, x + 1.1, D, True)
    for k in range(4):                                                     # shields, helmets
        s.box((60, 90, 130), W - 0.2, 1.4 + k * 0.72, 0.75, 0.05, 0.56, 1.1)
        s.tube((40, 60, 96), W - 0.3, 1.4 + k * 0.72, 1.62, 0.14, 0.12, 10, 0.08)
        s.box("wood", W - 0.25, 1.4 + k * 0.72, 1.58, 0.4, 0.6, 0.04)
    s.block(W - 0.45, 1.0, W, 4.0, True)
    counter(s, W / 2 - 0.5, D - 2.3, 0, 3.4, P, (86, 92, 88), sign=P["armsign"])
    s.stand(W / 2 - 0.6, D - 1.6, PI, "police")
    for k in range(3):
        cabinet(s, 0.32, 1.5 + k * 0.95, PI / 2, 0.92, 1.9, 0.5, (96, 108, 96))
    s.spot("arms", W / 2 - 0.5, D - 3.2, 1.6)
    ceiling_lamps(s, W, D, 1, 2, 0.9)


def bunk(s, x, y, a, look=None):
    with s.at(x, y, a):
        for z in (0.38, 1.42):
            s.box((70, 82, 96), 0, 0, z, 0.92, 2.0, 0.06)
            s.box((226, 226, 220), 0, 0, z + 0.09, 0.86, 1.94, 0.13)
            s.box((92, 108, 78), 0, -0.3, z + 0.165, 0.89, 1.3, 0.03)
            s.box((246, 246, 242), 0, 0.72, z + 0.19, 0.56, 0.32, 0.09)
        for q in (-0.44, 0.44):
            for k in (-0.98, 0.98):
                s.box((70, 82, 96), q, k, 0.95, 0.05, 0.05, 1.9, skip="b")
        s.box((70, 82, 96), 0.44, 0, 1.68, 0.03, 1.9, 0.04)
        s.block(-0.48, -1.02, 0.48, 1.02, True)


def lockers(s, x, y, a, n, col=(84, 104, 128)):
    with s.at(x, y, a):
        for k in range(n):
            u = (k - (n - 1) / 2) * 0.42
            s.box(col, u, 0, 0.95, 0.4, 0.48, 1.9, skip="b")
            s.box(tuple(int(v * 1.12) for v in col), u, -0.246, 0.95, 0.36, 0.012, 1.8)
            s.box(DARK, u + 0.12, -0.26, 1.0, 0.02, 0.02, 0.12)
            for z in (1.6, 1.64, 1.68):
                s.box(DARK, u, -0.254, z, 0.2, 0.004, 0.012)
        s.block(-n * 0.21, -0.25, n * 0.21, 0.25, True)


def room_rest(s, W, D, du, P):
    bunk(s, 0.7, D - 1.2, 0)
    bunk(s, 2.5, D - 1.2, 0)
    lockers(s, W - 0.35, D * 0.6, -PI / 2, 8)
    s.box("wood", 1.5, 2.9, 0.74, 1.5, 0.9, 0.04)
    U.legs(s, 1.4, 0.8, 0.72)
    with s.at(1.5, 2.9):
        U.legs(s, 1.4, 0.8, 0.72)
        s.block(-0.75, -0.45, 0.75, 0.45)
        for x, y, a in ((-0.4, -0.75, 0), (0.4, 0.75, PI), (0.4, -0.75, 0)):
            chair(s, x, y, a, (60, 90, 70), "police", x < 0 or y > 0)
        for x in (-0.3, 0.35):
            s.tube((240, 238, 230), x, 0.05, 0.76, 0.035, 0.08, 8)
    ceiling_lamps(s, W, D, 1, 2)


def room_watch(s, W, D, du, P):
    s.frame(P["city"], W / 2, D - T / 2, 1.95, 3.0, 1.5, 0)
    s.box((196, 192, 184), W / 2, D - 1.5, 0.73, 4.6, 0.8, 0.045)
    s.box((150, 40, 34), W / 2, D - 1.2, 0.4, 4.4, 0.03, 0.62)
    for u in (-1.7, -0.55, 0.6, 1.7):
        monitor(s, W / 2 + u, D - 1.3, 0.75, -u * 0.12, P["cams"][int(u * 2) % 6] if u in (-1.7, 0.6) else P["screens"][1], 0.6)
    for u in (-1.1, 1.15):
        s.box(DARK, W / 2 + u, D - 1.6, 0.8, 0.24, 0.16, 0.1)
        office_chair(s, W / 2 + u, D - 2.25, 0, "firefighter")
    s.block(W / 2 - 2.3, D - 1.95, W / 2 + 2.3, D - 1.05)
    s.box((150, 34, 30), W - 0.16, D - 1.9, 1.7, 0.16, 0.5, 0.5)               # alarm bell
    s.tube((206, 170, 80), W - 0.24, D - 1.9, 1.95, 0.05, 0.05, 8)
    s.frame(P["roster"], 0.08, D * 0.5, 1.6, 1.3, 1.0, PI / 2)
    s.spot("watch", W / 2, D - 2.6, 2.0)
    s.spot("alarm", W - 0.7, D - 1.9, 1.3)
    plant(s, W - 0.5, 0.6, 1.4, 3)
    ceiling_lamps(s, W, D, 2, 1)


def turnout(s, x, y, a, k):
    """Coat, trousers, boots and helmet of one firefighter on a hook."""
    with s.at(x, y, a):
        s.box((120, 34, 30), 0, 0, 1.0, 0.62, 0.05, 2.0, skip="b")
        for q in (-0.31, 0.31):
            s.box((96, 28, 26), q, -0.2, 1.0, 0.03, 0.42, 2.0, skip="b")
        s.box((96, 28, 26), 0, -0.2, 1.72, 0.6, 0.42, 0.03)
        s.box((64, 62, 54), 0, -0.2, 1.18, 0.44, 0.16, 0.74)
        s.box((226, 226, 90), 0, -0.285, 1.0, 0.45, 0.01, 0.06)
        s.box((226, 226, 90), 0, -0.285, 1.3, 0.45, 0.01, 0.06)
        for q in (-0.27, 0.27):
            s.box((58, 56, 50), q * 0.98, -0.2, 1.2, 0.11, 0.13, 0.62)
            s.box((226, 226, 90), q * 0.98, -0.27, 0.98, 0.115, 0.01, 0.05)
        for q in (-0.12, 0.12):
            s.box((30, 30, 32), q, -0.2, 0.2, 0.11, 0.26, 0.36, skip="b")
            s.box((210, 190, 60), q, -0.2, 0.39, 0.12, 0.2, 0.03)
        s.tube([(206, 42, 34), (232, 196, 60)][k % 2], 0, -0.2, 1.74, 0.17, 0.05, 12, 0.15)
        s.tube([(206, 42, 34), (232, 196, 60)][k % 2], 0, -0.2, 1.79, 0.14, 0.13, 12, 0.05)


def room_gear(s, W, D, du, P):
    n = int((W - 1.0) / 0.66)
    for k in range(n):
        turnout(s, 0.7 + k * 0.66, D - 0.12, 0, k)
    s.block(0.35, D - 0.6, 0.35 + n * 0.66, D, True)
    for k in range(3):                                                     # air bottles
        x = 0.35
        s.box((110, 116, 122), x, 1.0 + k * 0.9, 0.5, 0.45, 0.84, 0.06)
        for j in range(3):
            s.tube((214, 180, 50), x, 0.74 + k * 0.9 + j * 0.27, 0.53, 0.085, 0.5, 10)
            s.tube(DARK, x, 0.74 + k * 0.9 + j * 0.27, 1.03, 0.03, 0.08, 6)
    s.block(0.1, 0.55, 0.6, 3.3, True)
    for k in range(3):                                                     # rolled hoses
        x, y = W - 0.4, 1.0 + k * 0.85
        s.box((110, 116, 122), x, y, 0.32, 0.5, 0.8, 0.05)
        s.box((110, 116, 122), x, y, 1.02, 0.5, 0.8, 0.05)
        for z in (0.35, 1.05):
            for q in (-0.2, 0.2):
                s.tube((200, 178, 120), x, y + q, z, 0.19, 0.09, 14)
                s.tube((170, 60, 46), x, y + q, z + 0.09, 0.08, 0.02, 10)
    s.block(W - 0.66, 0.55, W, 3.2, True)
    with s.at(W / 2 + 0.6, D * 0.42):
        s.box("wood", 0, 0, 0.44, 2.2, 0.42, 0.05)
        for e in (-0.9, 0.9):
            s.box(DARK, e, 0, 0.21, 0.05, 0.36, 0.42, skip="tb")
        s.block(-1.1, -0.22, 1.1, 0.22)
        s.seat(-0.5, 0, 0, "firefighter", 0.47)
        s.seat(0.6, 0, PI, "firefighter", 0.47)
    s.stand(W * 0.3, D - 1.5, 0.4, "firefighter")
    s.spot("gear", W / 2, D - 1.3, 1.9)
    ceiling_lamps(s, W, D, 3, 1)


def room_dorm(s, W, D, du, P):
    for k in range(5):
        x = 0.8 + k * 2.1
        if x < W - 0.6:
            bunk(s, x, D - 1.15, 0)
            if x + 1.05 < W - 0.4:
                s.box("wood", x + 1.05, D - 0.4, 0.3, 0.42, 0.42, 0.6, skip="b")
                s.tube((232, 214, 160), x + 1.05, D - 0.4, 0.6, 0.05, 0.22, 8, 0.1)
                s.block(x + 0.84, D - 0.62, x + 1.26, D)
    lockers(s, 1.5, 0.36, PI, 5, (150, 60, 50)) if du > 3.2 else lockers(s, W - 1.6, 0.36, PI, 6, (150, 60, 50))
    ceiling_lamps(s, W, D, 3, 1, 0.7)


def room_mess(s, W, D, du, P):
    s.box((206, 202, 194), W / 2, D - 0.35, 0.44, W - 0.4, 0.62, 0.86, skip="b")
    s.box((70, 74, 78), W / 2, D - 0.35, 0.89, W - 0.36, 0.66, 0.04)
    s.box("wood", W / 2, D - 0.24, 2.05, W - 0.8, 0.36, 0.7)
    for k in range(4):
        s.tube(DARK, W / 2 - 1.2 + (k % 2) * 0.34, D - 0.5 + (k // 2) * 0.26, 0.91, 0.1, 0.02, 10)
    s.tube((190, 194, 196), W / 2 - 1.03, D - 0.34, 0.93, 0.17, 0.2, 12)
    s.box((160, 166, 170), W / 2 + 1.2, D - 0.35, 0.9, 0.6, 0.4, 0.03)
    s.block(0.2, D - 0.7, W - 0.2, D, True)
    s.box((224, 226, 226), 0.42, 1.2, 0.9, 0.66, 0.66, 1.8, skip="b")
    s.block(0.1, 0.85, 0.76, 1.55, True)
    with s.at(W / 2 + 0.5, D * 0.42):
        s.box("wood", 0, 0, 0.74, 2.8, 0.95, 0.045)
        U.legs(s, 2.7, 0.85, 0.72)
        s.block(-1.4, -0.48, 1.4, 0.48)
        for k in range(4):
            x = -1.0 + k * 0.67
            chair(s, x, -0.78, 0, (150, 60, 50), "firefighter", k in (0, 2))
            chair(s, x, 0.78, PI, (150, 60, 50), "firefighter", k in (1, 2))
            for y in (-0.24, 0.24):
                s.tube((244, 244, 240), x, y, 0.763, 0.12, 0.012, 12)
    s.spot("tea", W / 2 - 1.0, D - 1.1, 1.4)
    ceiling_lamps(s, W, D, 2, 1)


def room_er(s, W, D, du, P):
    n = max(3, int(W / 2.75))
    for k in range(n):
        x = (k + 0.5) * W / n
        bed(s, x, D - 1.12, 0, P, k, k != 1)
        if k:
            curtain(s, k * W / n, D - 0.1, k * W / n, D - 2.5, (150, 194, 206), closed=0.8)
    s.stand(W * 0.5 / n + 0.85, D - 2.35, 0.5, "nurse")
    s.stand(W * (n - 0.5) / n - 0.7, D - 2.55, -0.4, "doctor")
    with s.at(W - 0.5, 1.1, -PI / 2):                                        # trolley with instruments
        s.box((214, 220, 224), 0, 0, 0.85, 0.8, 0.5, 0.04)
        s.box((214, 220, 224), 0, 0, 0.35, 0.8, 0.5, 0.04)
        for q in (-0.37, 0.37):
            for t in (-0.22, 0.22):
                s.box(STEEL, q, t, 0.44, 0.025, 0.025, 0.86, skip="tb")
        s.box((200, 50, 50), -0.2, 0, 0.95, 0.3, 0.3, 0.16)
        s.box((240, 240, 238), 0.2, 0.05, 0.9, 0.24, 0.3, 0.05)
        s.block(-0.42, -0.27, 0.42, 0.27)
    s.frame(P["aid"], 0.08, 1.4, 1.65, 0.8, 0.95, PI / 2)
    s.spot("er", W / 2, D - 2.9, 2.2)
    ceiling_lamps(s, W, D, n, 1, 1.0)


def room_ward(s, W, D, du, P):
    child = P["roomname"] == "Children"
    n = max(2, int((W - 0.4) / 2.6))
    for k in range(n):
        bed(s, (k + 0.5) * W / n + 0.15, D - 1.12, 0, P, k, k % 3 != 1, k % 2 == 0, child)
        curtain(s, k * W / n + 0.06, D - 0.1, k * W / n + 0.06, D - 2.3, (196, 206, 170) if not child else (240, 206, 130), closed=0.5) if k else None
        x = (k + 0.5) * W / n + 0.15
        if D > 7 and abs(x - du) > 1.8 and x > 0.8:
            bed(s, x, 1.25, PI, P, k + 1, k % 2 == 0, False, child)
    s.stand(du + 0.4, D * 0.55, 0.3, "nurse")
    if child:
        for k in range(5):
            s.box([(226, 75, 74), (55, 138, 221), (239, 159, 39), (99, 153, 34), (150, 90, 190)][k], W * 0.5 + k * 0.16 - 0.3, D * 0.5 + (k % 2) * 0.16, 0.08, 0.15, 0.15, 0.15)
    s.spot("ward", du, D * 0.45, 2.2)
    ceiling_lamps(s, W, D, max(1, n // 2 + 1), 2 if D > 7 else 1, 0.8)


def room_icu(s, W, D, du, P):
    for k in range(3):
        x = (k + 0.5) * W / 3
        bed(s, x, D - 1.15, 0, P, k, k != 1)
        s.box((210, 216, 220), x + 1.0, D - 0.4, 0.65, 0.42, 0.42, 1.3, skip="b")        # breathing machine
        monitor(s, x + 1.0, D - 0.35, 1.3, 0, P["heart"], 0.4)
        s.block(x + 0.78, D - 0.62, x + 1.22, D, True)
        s.box((206, 214, 220), x, D - T / 2 - 0.05, 1.5, 1.6, 0.08, 0.18)
    counter(s, W * 0.22, 2.4, 0, 2.6, P, (226, 230, 232))
    monitor(s, W * 0.22, 2.45, 1.1, PI, P["heart"], 0.5)
    office_chair(s, W * 0.22, 3.2, PI, "nurse")
    s.stand(W * 0.7, D - 2.5, 0, "doctor")
    s.spot("ward", W / 2, D * 0.5, 2.0)
    ceiling_lamps(s, W, D, 2, 2, 0.8)


def room_ot(s, W, D, du, P):
    x, y = W / 2, D * 0.55
    s.box((190, 198, 204), x, y, 0.42, 0.5, 0.7, 0.84, skip="b")
    s.box((40, 74, 78), x, y, 0.9, 0.62, 2.0, 0.12)
    s.box((92, 160, 150), x, y - 0.2, 0.975, 0.7, 1.5, 0.03)
    s.seat(x, y, 0, "patient", 0.97)
    s.block(x - 0.36, y - 1.0, x + 0.36, y + 1.0)
    for q in (-0.45, 0.45):                                                # operation lamps
        s.tube((226, 230, 232), x + q, y, 2.16, 0.36, 0.07, 16, 0.26)
        s.tube((255, 252, 236), x + q, y, 2.15, 0.3, 0.008, 16)
        s.box((206, 212, 216), x + q * 0.5, y, 2.66, 0.05, 0.05, 0.9, skip="tb")
    s.lights.append((*s.w(x, y), 2.1, 0.8, 0.6, 0.9, "down"))
    for sx, lk in ((-1, "surgeon"), (1, "surgeon")):
        s.stand(x + sx * 0.72, y + 0.1, -PI / 2 * sx * -1 if sx < 0 else PI / 2, lk)
    s.box((206, 214, 218), x + 1.5, y + 0.9, 0.65, 0.55, 0.5, 1.3, skip="b")
    monitor(s, x + 1.5, y + 0.9, 1.3, 0.3, P["heart"], 0.5)
    s.block(x + 1.2, y + 0.62, x + 1.8, y + 1.18, True)
    s.box((206, 214, 218), x - 1.35, y - 0.6, 0.88, 0.5, 0.9, 0.03)
    for k in range(5):
        s.box((170, 176, 180), x - 1.35, y - 0.9 + k * 0.14, 0.9, 0.24, 0.02, 0.012)
    s.block(x - 1.6, y - 1.05, x - 1.1, y - 0.15)
    for k in range(2):
        cabinet(s, 0.9 + k * 1.0, D - 0.3, 0, 0.95, 1.9, 0.42, (206, 214, 216))
    s.spot("ot", du, 1.2, 1.4)
    ceiling_lamps(s, W, D, 2, 1, 0.8)


def room_doctor(s, W, D, du, P):
    with s.at(W * 0.42, D - 1.9):
        desk(s, 0, 0, PI, 1.7, 0.8, 0.76, "wood")
        monitor(s, 0.5, 0.05, 0.76, PI * 0.88, P["screens"][1])
        s.box((250, 250, 248), -0.35, -0.05, 0.775, 0.22, 0.3, 0.02)
        office_chair(s, 0, 0.8, PI, "doctor")
        chair(s, -0.4, -0.85, 0, (60, 104, 150), "visitor", True)
    with s.at(W - 0.55, D - 1.5, 0):                                         # examination couch
        s.box((70, 80, 88), 0, 0, 0.35, 0.6, 1.8, 0.7, skip="b")
        s.box((60, 130, 130), 0, 0, 0.74, 0.68, 1.9, 0.1)
        s.box((246, 246, 244), 0, 0.72, 0.83, 0.44, 0.3, 0.08)
        s.block(-0.36, -0.96, 0.36, 0.96)
    s.frame(P["eye"], W * 0.42, D - T / 2, 1.75, 0.6, 0.85, 0)
    s.frame(P["aid"], 0.08, D * 0.55, 1.65, 0.75, 0.9, PI / 2)
    cabinet(s, 0.34, D - 0.8, PI / 2, 0.95, 1.8, 0.42, (206, 214, 216))
    s.spot("doctor", W * 0.42, D - 3.0, 1.6)
    ceiling_lamps(s, W, D, 1, 1, 1.2)


def room_pharmacy(s, W, D, du, P):
    for k in range(int((W - 0.2) / 1.25)):
        x = 0.72 + k * 1.28
        s.box((222, 226, 228), x, D - 0.2, 1.1, 1.24, 0.06, 2.2, skip="b")
        for z in range(6):
            s.box((222, 226, 228), x, D - 0.38, 0.2 + z * 0.38, 1.24, 0.36, 0.025)
            q = [s.w(x - 0.6, D - 0.5), s.w(x + 0.6, D - 0.5)]
            s.quad(P["pills"][(k * 3 + z) % 4], [(*q[0], 0.215 + z * 0.38), (*q[1], 0.215 + z * 0.38), (*q[1], 0.5 + z * 0.38), (*q[0], 0.5 + z * 0.38)])
    s.block(0.1, D - 0.6, W - 0.1, D, True)
    w = min(W - 1.0, 3.4)
    counter(s, 0.12 + w / 2, D - 2.0, 0, w, P, (60, 140, 110), sign=P["pharm"])
    s.stand(w * 0.45, D - 1.3, PI, "pharmacist")
    s.spot("pharmacy", w * 0.5, D - 2.8, 1.8)
    ceiling_lamps(s, W, D, 1, 2, 0.8)


ROOMS = {k[5:]: f for k, f in list(globals().items()) if k.startswith("room_")}


# ------------------------------------------------------------------ the halls (world coordinates)
def hall_police(s, P):
    cy = 4.5 * CS
    with s.at(3.35 * CS, cy + 0.15, -PI / 2):
        counter(s, -0.9, 0, 0, 4.6, P, "wood", sign=P["duty"])
        for x in (-2.2, 0.2):
            monitor(s, x, 0.12, 1.1, PI, P["screens"][1], 0.46)
        s.box((226, 214, 180), -1.0, -0.1, 1.12, 0.5, 0.36, 0.04)
        s.stand(-1.0, 0.75, PI, "police")
        s.stand(0.35, 0.8, PI, "police")
    s.spot("duty", 2.95 * CS - 0.35, cy + 1.0, 2.0)
    bench(s, 2.6, 5.5 * CS + 0.9, PI, 4)
    bench(s, 5.6, 5.5 * CS + 0.9, PI, 3)
    bench(s, 2.6, 3 * CS + 0.42, 0, 3)
    for k, a in enumerate((0.6, 2.1, 7.0)):
        s.frame([P["rules"], P["notice"], P["flag"]][k], a + 0.4, 6 * CS - T / 2, 1.75, 0.95 if k < 2 else 1.0, 0.72 if k < 2 else 0.6, 0) if abs(a + 0.4 - 1.5 * CS) > 1.1 else None
    for k in range(3):
        s.frame(P["wanted"][k], 5.7 + k * 0.66, 3 * CS + T / 2, 1.6, 0.54, 0.68, PI)
    s.spot("wanted", 6.4, 3 * CS + 0.9, 1.3)
    plant(s, 0.5, 3 * CS + 0.5, 1.6, 1)
    plant(s, 0.5, 6 * CS - 0.5, 1.6, 2)
    for x in (2.0, 5.6, 9.0):
        for y in (cy - 2.4, cy + 2.4):
            s.lamp(x, y, 1.2, 0.6, 1.0)
    for x in (13.4, 17.2, 21.0, 24.2):
        s.lamp(x, cy, 1.2, 0.3, 0.75)
    s.frame(P["lockdir"], 4 * CS + 1.0, 4 * CS + T / 2, 2.45, 1.3, 0.3, PI, None, None, 0.03)
    s.frame(P["ctrldir"], 5 * CS + 1.4, 5 * CS - T / 2, 2.62, 1.6, 0.3, 0, None, None, 0.03)
    s.frame(P["motto"], 9 * CS - T / 2, cy, 1.7, 1.6, 1.0, -PI / 2)
    bench(s, 22.3, 4 * CS + 0.42, 0, 3, "visitor")


def hall_fire(s, P):
    cy = 2.5 * CS
    s.tube((222, 190, 90), 5.6 * CS, cy, 0, 0.05, H, 12, top=False)            # the pole
    s.tube((190, 44, 36), 5.6 * CS, cy, 0, 0.62, 0.05, 18, 0.58)
    s.tube((60, 62, 66), 5.6 * CS, cy, H - 0.06, 0.6, 0.05, 18, 0.62)
    s.block(5.6 * CS - 0.12, cy - 0.12, 5.6 * CS + 0.12, cy + 0.12)
    s.spot("pole", 5.6 * CS, cy, 1.4)
    for x in (2.2, 6.4, 10.6, 14.4, 18.2):
        s.lamp(x, cy, 1.2, 0.3, 0.9)
    s.frame(P["motto"], 7 * CS - T / 2, cy, 1.7, 1.6, 1.0, -PI / 2)
    bench(s, 1.7, 2 * CS + 0.42, 0, 3)
    s.frame(P["notice"], 1.7, 2 * CS + T / 2, 1.75, 1.0, 0.75, PI)
    for k in range(3):                                                     # extinguishers
        s.tube((200, 36, 30), 9.0 + k * 0.3, 2 * CS + 0.22, 0.1, 0.085, 0.45, 10)
        s.tube(DARK, 9.0 + k * 0.3, 2 * CS + 0.22, 0.55, 0.03, 0.12, 6)


def hall_clinic(s, P):
    big = P["big"]
    cy, w = (3.5 * CS, 4 * CS) if big else (3 * CS, 3 * CS)
    with s.at(w - 1.3 if big else w - 1.0, cy + (0 if not big else 1.3), -PI / 2):
        counter(s, 0 if big else 0.1, 0, 0, 4.0 if big else 2.4, P, (236, 238, 240), sign=P["reception"])
        monitor(s, 0.7, 0.12, 1.1, PI, P["screens"][1], 0.46)
        s.stand(-0.3, 0.7, PI, "nurse")
    s.spot("reception", w - (2.3 if big else 2.0), cy + (1.3 if big else 0), 1.8)
    y0, y1 = (2 * CS, 5 * CS) if big else (2 * CS, 4 * CS)
    bench(s, 1.7 if not big else 5.6, y1 - 0.42, PI, 3 if not big else 4, "visitor", (60, 130, 130)) if big else None
    bench(s, 1.5 if not big else 1.6, y0 + 0.42, 0, 2 if not big else 3, "visitor", (60, 130, 130)) if big else bench(s, 0.45, y1 - 1.4, -PI / 2, 3, "visitor", (60, 130, 130))
    if big:
        bench(s, 5.4, y0 + 2.4, 0, 4, "visitor", (60, 130, 130))
        for x in (13.2, 17.4, 21.6, 25.8, 29.6):
            s.lamp(x, cy, 1.2, 0.3, 0.85)
        s.frame(P["motto"], 11 * CS - T / 2, cy, 1.7, 1.6, 1.0, -PI / 2)
    s.frame(P["cross"], w - 0.1 if not big else 4 * CS - 0.4, y1 - T / 2 if big else cy - 1.7, 1.9, 0.7, 0.7, 0 if big else -PI / 2)
    plant(s, 0.45, y0 + 0.45, 1.5, 5)
    for x in ((1.6, 4.4, 7.0) if not big else (1.8, 5.4, 9.2)):
        for y in ((y0 + 1.4, y1 - 1.4) if not big else (y0 + 1.6, y1 - 1.6)):
            s.lamp(x, y, 1.2, 0.6, 0.9)


# ------------------------------------------------------------------ one building
def build(name, mats, packer):
    p = PLACES[name]
    U.NX, U.NY, U.rng = p["nx"], p["ny"], np.random.default_rng(5)
    s, plan = U.Scene(mats), Plan(p)
    U.FLOOR_MAT.update({k: p["floor"] for k in ["way", *ROOMS]})
    U.WALL_MAT.update({k: p["wall"] for k in ["way", *ROOMS]})
    U.WALL_MAT["lockup"], U.WALL_MAT["ot"] = "w_plain", "w_ot"
    U.FLOOR_MAT.update(dorm="wood_floor", oc="wood_floor", er="vitrified")
    pic = s.picture
    P = dict(screens=[pic(U.pic_screen(k)) for k in range(3)], view=pic(U.pic_view()), exit=pic(pic_sign("EXIT", (24, 140, 84))), files=[pic(U.pic_books(k)) for k in range(3)], big=name == "hospital")
    P["sky"] = P["view"]
    plates = {q["t"]: pic(U.pic_plate(q["t"], "")) for q in p["rooms"]}
    P["plate"] = lambda t: plates[t]
    if name in ("police", "fire"):
        P["cams"], P["city"] = [pic(pic_camera(k)) for k in range(6)], pic(pic_city())
    if name == "police":
        P.update(flag=pic(pic_flag()), wanted=[pic(pic_wanted(k)) for k in range(3)], duty=pic(pic_sign("DUTY OFFICER", BLUE, w=768, h=128, size=76)), armsign=pic(pic_sign("ARMOURY", (52, 60, 54), w=640, h=106, size=62)),
                 rules=pic(lines("YOUR RIGHTS", ["You may call your family.", "You may call a lawyer.", "You get food and water.", "A judge sees you in 24 hours.", "Nobody may hurt you."])),
                 notice=pic(lines("SERVICES", ["General diary (GD): free", "Lost papers: free", "Police clearance", "Women and children desk", "Emergency: 999"])),
                 ranks=pic(lines("ON DUTY", ["Officer in charge", "Inspector (investigation)", "4 sub-inspectors", "12 constables", "2 patrol cars"])),
                 case=pic(pic_case()), cell=[pic(pic_sign(t, (60, 64, 70), w=256, h=128, size=70)) for t in ("CELL 1", "CELL 2")],
                 lockdir=pic(pic_sign("LOCKUP", RED, w=512, h=118, size=70)), ctrldir=pic(pic_sign("CONTROL ROOM", BLUE, w=640, h=118, size=66)),
                 motto=pic(lines("TO SERVE", ["and to protect:", "peace, security", "and progress."], w=512, h=320)))
    if name == "fire":
        P.update(roster=pic(lines("TODAY", ["Shift A: 06:00 - 14:00", "Shift B: 14:00 - 22:00", "Shift C: 22:00 - 06:00", "Drill: 16:30", "Trucks ready: check!"], fg=RED)),
                 notice=pic(lines("FIRE? CALL 999", ["1. Say where it is.", "2. Say what burns.", "3. Are people inside?", "4. Wait outside.", "5. Never use the lift."], fg=RED)),
                 motto=pic(lines("SPEED, SERVICE", ["and sacrifice."], fg=RED, w=512, h=320)))
    if name in ("clinic", "hospital"):
        def eye(d, w, h):
            for i, t in enumerate(("E", "F P", "T O Z", "L P E D", "P E C F D")):
                centre(d, (w / 2, 60 + i * 74 - i * i * 4), t, font(92 - i * 17), (20, 20, 20))
        P.update(heart=pic(pic_heart()), cross=pic(pic_cross()), aid=pic(pic_body()), eye=pic(draw(280, 400, (250, 250, 248), eye)), pills=[pic(pic_medicine(k)) for k in range(4)],
                 pharm=pic(pic_sign("PHARMACY", (30, 120, 84), w=640, h=106, size=64)), reception=pic(pic_sign("RECEPTION", (26, 92, 130), w=640, h=106, size=62)),
                 motto=pic(lines("QUIET PLEASE", ["Patients need rest.", "Visits: 16:00 - 19:00"], fg=(26, 92, 130), w=512, h=320)))
    picture = U.atlas(s)
    gate = p["gate"]
    U.shell(s, plan, P)
    {"police": hall_police, "fire": hall_fire}.get(name, hall_clinic)(s, P)
    for q in plan.rooms:
        i0, j0, i1, j1 = q["r"]
        w, d = (i1 - i0 + 1) * CS, (j1 - j0 + 1) * CS
        dc = q["door"][1]
        P["roomname"] = q["t"]
        if q["side"] == "s":
            with s.at(i0 * CS, j0 * CS):
                ROOMS[q["k"]](s, w, d, (dc[0] - i0 + 0.5) * CS, P)
        elif q["side"] == "n":
            with s.at((i1 + 1) * CS, (j1 + 1) * CS, PI):
                ROOMS[q["k"]](s, w, d, (i1 - dc[0] + 0.5) * CS, P)
        else:
            with s.at(i0 * CS, (j1 + 1) * CS, -PI / 2):
                ROOMS[q["k"]](s, d, w, (j1 - dc[1] + 0.5) * CS, P)
    U.place_charts(s)
    L, C = U.bake(s, 0)
    data = write(name, p, s, plan, L, tone(C), picture, mats, packer)
    data["gate"] = gate
    return data


def write(name, p, s, plan, L, C, picture, mats, packer):
    light = tone(U.smooth(L, s))
    pal = np.zeros((64, 64, 3), np.float32)
    assert len(s.colours) <= 256
    for i, c in enumerate(s.colours):
        pal[i // 16 * 4:i // 16 * 4 + 4, i % 16 * 4:i % 16 * 4 + 4] = c
    images, prims, k = {"light": U.jpg(light * 255, 88), "pics": U.jpg(picture, 82), "palette": cv2.imencode(".png", pal.astype(np.uint8)[:, :, ::-1])[1].tobytes()}, [], 0
    for (m, lt), q in s.parts.items():
        if m in mats and m not in images:
            images[m] = U.jpg(mats[m][0], 80)
        n = len(q.p)
        col = None
        if lt == "corner":
            col, k = C[k:k + n], k + n
        prims.append(((lt or "glow") + ":" + m, None if m == "glass" else m, "light" if lt == "map" else None, np.array(q.p, np.float64), np.array(q.uv, np.float64), np.array([s.place_lm(v) for v in q.lm]) if lt == "map" else None, col))
    raw, out = os.path.join(U.TMP, f"in_{name}.glb"), os.path.join(U.WEB, "models", f"in_{name}.glb")
    U.write_glb(raw, prims, images)
    subprocess.run(["node", packer, "-i", raw, "-o", out, "-c", "-km", "-vp", "14", "-vt", "15", "-vc", "8"], check=True)
    print(f"{name}: {sum(len(q.p) for q in s.parts.values()) * 2} triangles, {len(prims)} materials, {len(s.colours)} colours, {len(s.seats)} seats, {os.path.getsize(out) // 1024} KB", flush=True)
    cells, walls = [], []
    for j in range(p["ny"]):
        for i in range(p["nx"]):
            o = 0
            for bit, (a, b) in enumerate(((1, 0), (-1, 0), (0, 1), (0, -1))):
                if plan.kind(i, j) is not None and plan.edge((i, j), (i + a, j + b)) in ("open", "door", "gate"):
                    o |= 1 << bit
            cells.append([-2, 0] if plan.kind(i, j) is None else [plan.number(i, j), o])
    for axis in "xy":
        for line in range((p["nx"] if axis == "y" else p["ny"]) + 1):
            for c in range(p["nx"] if axis == "x" else p["ny"]):
                a, b = ((c, line - 1), (c, line)) if axis == "x" else ((line - 1, c), (line, c))
                kind = plan.edge(a, b)
                if kind in ("open", "none"):
                    continue
                gap = {"door": U.DOOR_W, "gate": 2.2}.get(kind, 0)
                for u, v in [(0, CS)] if not gap else [(0, (CS - gap) / 2), ((CS + gap) / 2, CS)]:
                    r = (c * CS + u, line * CS - T / 2, c * CS + v, line * CS + T / 2) if axis == "x" else (line * CS - T / 2, c * CS + u, line * CS + T / 2, c * CS + v)
                    walls.append([round(v, 2) for v in r] + [1])
    f = dict(n=p["n"], s="G", what="", rooms=[dict(r=q["r"], k=q["k"], t=q["t"]) for q in plan.rooms], cells=cells, solid=walls + s.solid, seats=s.seats, spots=s.spots)
    return dict(floors=[f], cs=CS, nx=p["nx"], ny=p["ny"], h=H)


if __name__ == "__main__":
    os.makedirs(U.TMP, exist_ok=True)
    path = os.path.join(U.WEB, "data", "places_inside.json")
    data = json.load(open(path)) if os.path.exists(path) else {}
    mats = U.materials(U.load_repo(sys.argv[1]))
    mats.update(terrazzo=(terrazzo(), 1.6), vitrified=(vitrified(), 1.2), w_police=(dado((226, 226, 218), (92, 122, 156), (40, 62, 96)), H), w_fire=(dado((232, 226, 212), (168, 74, 60), (110, 36, 30)), H),
                w_clinic=(dado((238, 240, 238), (164, 200, 200), (70, 130, 134)), H), w_ot=(dado((206, 224, 218), (120, 176, 164), (70, 130, 120)), H), w_plain=(flat((196, 194, 184), 256, 2.4, 2), 2.0))
    for n in sys.argv[3:] or PLACES:
        data[n] = build(n, mats, sys.argv[2])
        json.dump(data, open(path, "w"), separators=(",", ":"))
