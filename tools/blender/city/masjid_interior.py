"""
The inside of Masjid Al Mustafa for the website. Called by export_live.py.

What follows photos on Google Maps (seen, not copied): the large hall with a blue carpet, three galleries round an open circle under the
dome, glass walls on both sides, the high room of the mihrab with black stone, orange lattices and golden writing, and the white entrance hall.
What is invented: every size, the stairs, the lift, the places for ablution and the reading room.

The model of the mosque from the UIU 3D Packs is closed. Its own walls stay, the website leaves out what stands in the middle of the hall
(web/js/materials.js, "hollow"). Axes of the plan: s along the front from south to north, t from the entrance to the qibla (west), metres.
"""
import json
import math
import os

from shapely.geometry import Polygon

from mathutils import Vector
from mathutils.geometry import tessellate_polygon

import interior_generator as I
from city_kit import HERE, Mesh

X0, Y1 = -27.2, 27.9                               # corner of the plan in the axes of the model: s = Y1 - y, t = x - X0
S, FRONT, BACK, END = 50.7, 11.2, 52.2, 62.2       # width of the hall; glass wall behind the entrance, wall to the mihrab, end of the mihrab
PORCH, BAY = (12.6, 38.2), (12.9, 37.9)            # entrance hall and mihrab along s
MID, ROUND, R = 25.4, (25.35, 30.2), 9.2           # middle of the door; middle and size of the open circle
LEVEL, TOP = [2.02, 7.6, 12.8, 18.0], 24.2
WINDOWS = (11.4, 44.2)                             # glass walls of the hall along t
KIT = dict(shoe_rack=(2.0, 0.4), quran_shelf=(1.8, 0.4), minbar=(1.2, 2.2), rehal=(0.4, 0.3), ablution=(0.9, 1.0), column=(0.8, 0.8), sofa_low=(1.6, 0.5))
COLOURS = dict(saf="4a88a6", marble="e4e4df", soffit="cdd6da", marble_dark="17191b", lattice="c4622a", gold="c8962e", cream="e6dfcd", bronze="5b4c3a", day="ffffff", sky="e3ebee")
LOOK = dict(saf="saf", marble="marble", marble_dark="marble", lattice="lattice", day="day")


def furniture():
    r = __import__("random").Random(8)
    shoes = [(0, 0.18, 0, 2.0, 0.03, 1.2, "wood"), (-0.98, 0, 0, 0.04, 0.4, 1.2, "wood"), (0.98, 0, 0, 0.04, 0.4, 1.2, "wood")] + [(0, 0, z, 1.94, 0.38, 0.03, "wood") for z in (0.08, 0.36, 0.64, 0.92, 1.18)]
    for z in (0.11, 0.39, 0.67, 0.95):
        for k in range(7):
            if r.random() < 0.6:
                c = r.choice(("black", "dark", "wood", "metal", "blue"))
                shoes += [(-0.82 + k * 0.27 + q, -0.02, z, 0.085, 0.26, 0.08, c) for q in (-0.05, 0.05)]
    books = [(0, 0.18, 0, 1.8, 0.03, 1.5, "white"), (-0.88, 0, 0, 0.04, 0.38, 1.5, "white"), (0.88, 0, 0, 0.04, 0.38, 1.5, "white")] + [(0, 0, z, 1.76, 0.38, 0.03, "white") for z in (0.06, 0.52, 0.98, 1.47)]
    for z in (0.09, 0.55, 1.01):
        x = -0.82
        while x < 0.74:
            w = r.uniform(0.05, 0.08)
            books.append((x + w / 2, 0.02, z, w - 0.008, 0.24, 0.31, r.choice(("green", "green", "red", "dark", "blue", "gold"))))
            x += w + (0.16 if r.random() < 0.08 else 0)
    minbar = [(0, -0.75 + k * 0.32, 0, 1.0, 0.32, 0.24 * (k + 1), "wood") for k in range(3)] + [(0, 0.55, 0, 1.0, 1.0, 0.96, "wood"), (0, 0.98, 0.96, 1.0, 0.08, 1.1, "wood"), (0, 0.93, 1.1, 0.7, 0.03, 0.8, "lattice"), (0, 0.6, 0.96, 0.7, 0.45, 0.4, "green")]
    minbar += [(q * 0.52, 0.0, 0, 0.05, 2.1, 0.5, "wood") for q in (-1, 1)] + [(q * 0.52, 0.55, 0.5, 0.05, 1.0, 0.9, "lattice") for q in (-1, 1)] + [(q * 0.52, 0.1 * j, 0, 0.07, 0.07, 1.6, "gold") for q in (-1, 1) for j in (0.5, 10.4)]
    rehal = [(-0.09, 0, 0.0, 0.03, 0.26, 0.22, "wood"), (0.09, 0, 0.0, 0.03, 0.26, 0.22, "wood"), (0, 0, 0.2, 0.36, 0.26, 0.02, "wood"), (0, 0, 0.22, 0.3, 0.21, 0.025, "white")]
    wash = [(0, -0.32, 0, 0.4, 0.34, 0.42, "marble"), (0, 0.18, 0.0, 0.9, 0.3, 0.02, "metal"), (0, 0.44, 0, 0.9, 0.08, 1.15, "marble"), (0, 0.36, 0.72, 0.03, 0.1, 0.03, "steel"), (0, 0.32, 0.66, 0.03, 0.03, 0.08, "steel"), (0, 0.38, 0.74, 0.12, 0.03, 0.03, "steel")]
    seat = [(0, 0, 0, 1.6, 0.45, 0.42, "marble")]
    return dict(shoe_rack=shoes, quran_shelf=books, minbar=minbar, rehal=rehal, ablution=wash, sofa_low=seat, column=[(0, 0, 0, 0.62, 0.62, 5.28, "cream"), (0, 0, 0, 0.76, 0.76, 0.18, "marble"), (0, 0, 5.0, 0.76, 0.76, 0.28, "cream")])


def rooms(f):
    """name, use, rectangle, (axis, end) of a stair."""
    z = [dict(name="prayer hall" if f == 0 else "gallery %d" % f, use="prayer", rect=(0, FRONT, S, BACK)),
         dict(name="stairs", use="stairs", rect=(8.9, 2.0, 12.3, FRONT), stair=("t", "hi")), dict(name="stairs", use="stairs", rect=(38.5, 2.0, 41.9, FRONT), stair=("t", "hi")),
         dict(name="lift", use="lift", rect=(41.9, 8.8, 44.3, FRONT))]
    if f == 0:
        z += [dict(name="entrance hall", use="lobby", rect=(PORCH[0], 0, PORCH[1], FRONT)), dict(name="mihrab", use="prayer", rect=(BAY[0], BACK, BAY[1], END)), dict(name="place for ablution", use="toilet", rect=(0, 2.0, 8.9, FRONT)), dict(name="place for ablution", use="toilet", rect=(44.3, 2.0, S, FRONT))]
    elif f == 1:
        z += [dict(name="reading room", use="library", rect=(0, 2.0, 8.9, FRONT)), dict(name="reading room", use="library", rect=(44.3, 2.0, S, FRONT))]
    return z


def ring(n, r, k):
    a = math.tau * k / n
    return ROUND[0] + math.cos(a) * r, ROUND[1] + math.sin(a) * r


def square(n, q, k):
    a = math.tau * k / n
    c, s = math.cos(a), math.sin(a)
    m = q / max(abs(c), abs(s))
    return ROUND[0] + c * m, ROUND[1] + s * m


def plate(fl, area, z, m, up, hole):
    """A floor or a ceiling, with the round opening."""
    N, Q = 72, 10.6
    rects = [area]
    if hole:
        rects = I.minus(rects, [(ROUND[0] - Q, ROUND[1] - Q, ROUND[0] + Q, ROUND[1] + Q)])
        for k in range(N):
            p = [ring(N, R, k), square(N, Q, k), square(N, Q, k + 1), ring(N, R, k + 1)]
            fl.me.face([fl.at(*q, z) for q in (p if up else p[::-1])], p if up else p[::-1], fl.i[m])
    for q in rects:
        fl.flat(q, z, m, up)


def band(fl, r, z0, z1, m, inward=True, n=72):
    """An upright strip round the opening."""
    for k in range(n):
        a, b = ring(n, r, k), ring(n, r, k + 1)
        p = [(*a, z0), (*b, z0), (*b, z1), (*a, z1)]
        p = p[::-1] if inward else p
        fl.me.face([fl.at(*q) for q in p], None, fl.i[m])


def quad(fl, s0, s1, t, z0, z1, m, towards=-1):
    """An upright sheet along s that looks to the entrance (-1) or to the qibla (1)."""
    p = [(s0, t, z0), (s1, t, z0), (s1, t, z1), (s0, t, z1)]
    fl.me.face([fl.at(*q) for q in (p if towards < 0 else p[::-1])], [(q[0], q[2]) for q in (p if towards < 0 else p[::-1])], fl.i[m])


def side(fl, s, t0, t1, z0, z1, m, towards):
    """An upright sheet along t that looks to +s (1) or -s (-1)."""
    p = [(s, t0, z0), (s, t1, z0), (s, t1, z1), (s, t0, z1)][::towards]
    fl.me.face([fl.at(*q) for q in p], [(q[1], q[2]) for q in p], fl.i[m])


def writing(fl, mid, t, z, width, tall):
    """The words over the mihrab: data/shahada.json, outlines from Noto Kufi Arabic Bold (SIL Open Font License)."""
    for poly in json.load(open(os.path.join(HERE, "data", "shahada.json"))):
        pts = [q for r in poly for q in r]
        body = Polygon(poly[0], poly[1:])
        for a, b, c in tessellate_polygon([[Vector((x, y, 0)) for x, y in r] for r in poly]):
            p = [pts[a], pts[b], pts[c]]
            if not body.buffer(1e-4).contains(Polygon(p).representative_point()):
                continue
            if (p[1][0] - p[0][0]) * (p[2][1] - p[0][1]) - (p[1][1] - p[0][1]) * (p[2][0] - p[0][0]) < 0:
                p = p[::-1]
            fl.me.face([fl.at(mid + x * width, t, z + y * width * tall) for x, y in p], None, fl.i["gold"])


def walls(fl, f):
    z, H = LEVEL[f], (LEVEL + [TOP])[f + 1] - LEVEL[f] - 0.35
    top = z + H
    # the two long sides: glass from floor to ceiling with slim posts; the upper gallery and the part next to the mihrab are closed
    for s, w in ((0.0, 1), (S, -1)):
        a, b = sorted((s + w * 0.02, s + w * 0.22))
        fl.seen.append([round(a, 2), FRONT, round(b, 2), BACK])
        if f < 3:
            t0, t1 = WINDOWS
            fl.box(a, FRONT, b, t0, z, top, "marble")
            fl.box(a, t1, b, BACK, z, top, "marble")
            side(fl, s + w * 0.1, t0, t1, z + 0.3, top, "glass", w)
            fl.box(a, t0, b, t1, z, z + 0.3, "marble")
            n = 20
            for k in range(n + 1):
                t = t0 + (t1 - t0) * k / n
                fl.box(a, t - 0.04, b, t + 0.04, z + 0.3, top, "bronze" if k % 5 else "cream")
            fl.box(a, t0, b, t1, z + 2.7, z + 2.78, "bronze")
        else:
            fl.box(a, FRONT, b, BACK, z, top, "marble")
            for k in range(9):
                t = 13.6 + k * 4.4
                side(fl, s + w * 0.23, t, t + 1.5, z + 1.2, top - 1.0, "day", w)
                for q in (t - 0.05, t + 0.7, t + 1.5):
                    fl.box(s + w * 0.22, q, s + w * 0.3, q + 0.05, z + 1.15, top - 0.95, "bronze")
    # the wall to the mihrab
    for a, b in ((0, BAY[0]), (BAY[1], S)):
        fl.box(a, BACK - 0.3, b, BACK, z, top, "marble")
    if f in (1, 2):
        fl.box(BAY[0], BACK - 0.12, BAY[1], BACK - 0.06, z, z + 1.0, "glass")
        fl.me.tube(fl.at(BAY[0], BACK - 0.09, z + 1.03), fl.at(BAY[1], BACK - 0.09, z + 1.03), 0.035, n=6, mat=fl.i["gold"])
    if f == 3:
        fl.box(BAY[0], BACK - 0.3, BAY[1], BACK, z, top, "marble")
    # towards the entrance hall: glass, below with an open door
    a, b = PORCH
    if f < 3:
        door = (MID - 2.0, MID + 2.0) if f == 0 else None
        for p, q in ([(a, door[0]), (door[1], b)] if door else [(a, b)]):
            fl.box(p, FRONT - 0.02, q, FRONT + 0.02, z + 0.12, top, "glass")
            fl.box(p, FRONT - 0.06, q, FRONT + 0.06, z, z + 0.12, "bronze")
        if door:
            fl.box(door[0], FRONT - 0.02, door[1], FRONT + 0.02, z + 2.75, top, "glass")
            fl.box(door[0], FRONT - 0.08, door[1], FRONT + 0.08, z + 2.6, z + 2.75, "bronze")
            for p, q in ((door[0] - 1.9, door[0] - 0.05), (door[1] + 0.05, door[1] + 1.9)):        # the leaves, pushed aside
                fl.box(p, FRONT + 0.10, q, FRONT + 0.13, z + 0.02, z + 2.6, "glass")
                fl.box(p, FRONT + 0.09, q, FRONT + 0.14, z + 1.0, z + 1.06, "gold")
        n = 16
        for k in range(n + 1):
            s = a + (b - a) * k / n
            low = z + 2.7 if door and door[0] < s < door[1] else z
            fl.box(s - 0.04, FRONT - 0.09, s + 0.04, FRONT + 0.09, low, top, "bronze")
    else:
        fl.box(a, FRONT, b, FRONT + 0.2, z, top, "marble")
    # the blocks beside the entrance: doors of stairs, lift and the rooms
    doors = [(10.6, 2.4, 2.4), (40.2, 2.4, 2.4), (43.1, 1.1, 2.2)] + ([(4.6, 1.8, 2.3), (47.4, 1.8, 2.3)] if f < 2 else [])
    for a, b in ((0, 12.6), (38.2, S)):
        at = a
        for m, w, h in sorted(d for d in doors if a < d[0] < b):
            fl.box(at, FRONT, m - w / 2, FRONT + 0.2, z, top, "marble")
            fl.box(m - w / 2, FRONT, m + w / 2, FRONT + 0.2, z + h, top, "marble")
            for q in (m - w / 2, m + w / 2 - 0.07):
                fl.box(q, FRONT - 0.02, q + 0.07, FRONT + 0.24, z, z + h, "wood")
            fl.box(m - w / 2, FRONT - 0.02, m + w / 2, FRONT + 0.24, z + h - 0.07, z + h, "wood")
            at = m + w / 2
        fl.box(at, FRONT, b, FRONT + 0.2, z, top, "marble")
    for q in (42.55, 43.1):
        fl.box(q, FRONT + 0.02, q + 0.54, FRONT + 0.07, z, z + 2.13, "steel")
    for r in rooms(f):
        if r["use"] in ("stairs", "toilet", "library", "lift"):
            a, c, b, d = r["rect"]
            look = "wtile" if r["use"] == "toilet" else "cream"
            for q in ((a, c, a + 0.1, d), (b - 0.1, c, b, d), (a, c, b, c + 0.1)):
                fl.box(*q, z, top + (0.36 if r["use"] == "stairs" and f < 3 else 0), look)


def mihrab(fl):
    """The high room of the imam."""
    z, top, (a, b) = LEVEL[0], 17.85, BAY
    fl.flat((a, BACK, b, END), top, "soffit", False)
    fl.box(a, END - 0.2, b, END, z, top, "marble")
    for s, w in ((a, 1), (b, -1)):                                            # side walls: white, with narrow upright windows
        p, q = sorted((s, s + w * 0.2))
        fl.box(p, BACK, q, END - 0.2, z, top, "marble")
        for k in range(6):
            t = BACK + 0.75 + k * 1.5
            for h0, h1 in ((3.0, 6.9), (7.5, 11.4), (12.0, 15.9)):
                side(fl, s + w * 0.215, t, t + 0.55, h0, h1, "day", w)
                for x in (t - 0.07, t + 0.55):
                    fl.box(s + w * 0.2, x, s + w * 0.32, x + 0.07, h0 - 0.07, h1 + 0.07, "white")
                for h in (h0 - 0.07, h1):
                    fl.box(s + w * 0.2, t, s + w * 0.32, t + 0.55, h, h + 0.07, "white")
    for t in (BACK + 2.6, BACK + 6.6):
        fl.box(a, t, b, t + 0.5, top - 0.8, top, "white")
    m, back = MID, END - 0.2
    for s0, s1 in ((m - 5.2, m - 4.3), (m + 4.3, m + 5.2)):                   # black stone, 14 m high
        fl.box(s0, back - 1.3, s1, back, z, 15.2, "marble_dark")
    fl.box(m - 4.3, back - 1.3, m + 4.3, back, 14.2, 15.2, "marble_dark")
    fl.box(m - 4.3, back - 0.12, m + 4.3, back, z, 14.2, "marble_dark")
    fl.box(m - 4.3, back - 1.2, m + 4.3, back - 1.1, 14.12, 14.2, "lamp")
    face = back - 0.14
    for s in (m - 2.75, m, m + 2.75):
        for z0, z1 in ((2.5, 9.2), (11.7, 13.1)):
            quad(fl, s - 0.72, s + 0.72, face, z0, z1, "lattice")
            for p, q, h0, h1 in ((s - 0.8, s - 0.7, z0 - 0.08, z1 + 0.08), (s + 0.7, s + 0.8, z0 - 0.08, z1 + 0.08), (s - 0.8, s + 0.8, z0 - 0.08, z0), (s - 0.8, s + 0.8, z1, z1 + 0.08)):
                fl.box(p, face - 0.05, q, face + 0.02, h0, h1, "gold")
    writing(fl, m, face - 0.02, 10.05, 7.9, 1.55)
    # white shelves on both sides, copies of the Quran in the lower rows
    r = __import__("random").Random(2)
    for s0 in (m - 9.6, m + 6.0):
        for k in range(7):
            fl.box(s0 + k * 0.6, back - 0.34, s0 + k * 0.6 + 0.05, back, z + 0.1, z + 3.75, "white")
        for j in range(7):
            fl.box(s0, back - 0.34, s0 + 3.65, back, z + 0.1 + j * 0.6, z + 0.15 + j * 0.6, "white")
        for k in range(6):
            for j in range(4):
                x = s0 + k * 0.6 + 0.08
                while x < s0 + k * 0.6 + 0.5 and r.random() < 0.93:
                    w = r.uniform(0.05, 0.08)
                    fl.box(x, back - 0.27, x + w - 0.008, back - 0.03, z + 0.15 + j * 0.6, z + 0.15 + j * 0.6 + r.uniform(0.27, 0.33), r.choice(("green", "green", "red", "dark", "blue", "gold")))
                    x += w


def dome(fl):
    """Seen from below: a ring of windows, then the shell with golden ribs."""
    z0, z1, high, N = TOP - 0.35, 30.4, 12.4, 72
    r = R + 0.05
    band(fl, r, z0, z1, "white")
    band(fl, r - 0.05, z0 + 0.1, z0 + 0.5, "gold")
    band(fl, r - 0.05, z1 - 0.45, z1 - 0.1, "gold")
    for k in range(24):
        a0, a1 = (k + 0.24) * 3, (k + 0.76) * 3
        p, q, m = ring(72, r - 0.06, a0), ring(72, r - 0.06, a1), ring(72, r - 0.06, (a0 + a1) / 2)
        low, up = z0 + 1.1, z1 - 2.0
        pts = [(*p, low), (*p, up), ((p[0] + m[0]) / 2, (p[1] + m[1]) / 2, up + 0.62), (*m, up + 0.95), ((q[0] + m[0]) / 2, (q[1] + m[1]) / 2, up + 0.62), (*q, up), (*q, low)]
        fl.me.face([fl.at(*c) for c in pts], None, fl.i["day"])
    rows = 14
    for j in range(rows):
        e0, e1 = j / rows * math.pi / 2, (j + 1) / rows * math.pi / 2
        for k in range(N):
            rib = k % 3 == 0 and j < rows - 1
            m = "gold" if rib or j in (0, 9) else "sky" if j > 9 else "white"
            p = [(*ring(N, r * math.cos(e), q), z1 + high * math.sin(e)) for e, q in ((e0, k), (e1, k), (e1, k + 1), (e0, k + 1))]
            if j == rows - 1:
                p = [p[0], p[1], p[3]]
            fl.me.face([fl.at(*q) for q in p], None, fl.i[m])


def floor_mesh(fl, f):
    z, H = LEVEL[f], (LEVEL + [TOP])[f + 1] - LEVEL[f] - 0.35
    top, last = z + H, f == len(LEVEL) - 1
    R_ = rooms(f)
    hall = (0.02, FRONT + 0.05, S - 0.02, BACK)
    plate(fl, hall, z, "saf", True, f > 0)
    plate(fl, hall, top, "soffit", False, True)
    if f == 0:
        fl.flat((BAY[0], BACK, BAY[1], END - 0.1), z, "saf")
        fl.flat((PORCH[0], 0.05, PORCH[1], FRONT + 0.05), z, "marble")
        mihrab(fl)
    # edge of the next floor round the opening, with light behind it; on the galleries a glass rail
    if not last:
        band(fl, R, top - 0.05, top + 0.42, "white")
        plate_ring(fl, R + 0.35, R + 0.5, top - 0.012, "lamp")
    if f:
        band(fl, R + 0.10, z, z + 1.0, "glass", True)
        for k in range(72):
            a, b = ring(72, R + 0.10, k), ring(72, R + 0.10, k + 1)
            fl.me.tube(fl.at(*a, z + 1.03), fl.at(*b, z + 1.03), 0.035, n=6, mat=fl.i["gold"])
            if k % 3 == 0:
                fl.me.tube(fl.at(*a, z), fl.at(*a, z + 1.03), 0.016, n=5, mat=fl.i["steel"])
        for k in range(150):                                                  # nobody falls down: small posts for the walking person only
            x, y = ring(150, R + 0.12, k)
            fl.seen.append([round(x - 0.14, 2), round(y - 0.14, 2), round(x + 0.14, 2), round(y + 0.14, 2)])
    if last:
        dome(fl)
    # lamps in the ceiling
    for i in range(9):
        for j in range(8):
            s, t = 3.8 + i * 5.4, 14.0 + j * 5.0
            if math.dist((s, t), ROUND) > R + 1.6:
                fl.flat((s - 0.2, t - 0.2, s + 0.2, t + 0.2), top - 0.01, "lamp", False)
    walls(fl, f)
    for r in R_:
        if r["use"] == "prayer" or r["use"] == "lobby" or r["use"] == "lift":
            continue
        a, c, b, d = r["rect"]
        hole = [I.stair_hole(r)] if r["use"] == "stairs" else []
        for q in I.minus([(a, c, b, d + 0.02)], hole if f else []):
            fl.flat(q, z, "small" if r["use"] == "toilet" else "saf" if r["use"] == "library" else "marble")
        for q in I.minus([(a, c, b, d)], hole if not last else []):
            fl.flat(q, top + (0.35 if hole else 0), "soffit", False)
        if r["use"] == "stairs":
            fl.guard(r, z) if last else fl.stairs(r, z, LEVEL[f + 1])
    return R_, H


def plate_ring(fl, r0, r1, z, m, n=72):
    for k in range(n):
        p = [ring(n, r0, k), ring(n, r0, k + 1), ring(n, r1, k + 1), ring(n, r1, k)]
        fl.me.face([fl.at(*q, z) for q in p], p, fl.i[m])


def things(f, H):
    """Furniture: kind, s, t, turn, height."""
    q = []
    if f == 0:
        for t in (1.9, 4.0, 6.1, 8.2):
            q += [("shoe_rack", PORCH[0] + 0.45, t + 0.4, 90, 0), ("shoe_rack", PORCH[1] - 0.45, t + 0.4, -90, 0)]
        q += [("minbar", MID + 3.0, 59.3, 0, 0), ("sofa_low", 19.0, 9.9, 0, 0), ("sofa_low", 31.8, 9.9, 0, 0)]
        for s0, s1 in ((0.8, 8.2), (45.0, 50.0)):
            for k in range(int((s1 - s0) / 1.0)):
                q.append(("ablution", s0 + 0.5 + k, 2.7, 180, 0))
        q += [("rehal", 5.6, 18.4, 0, 0), ("rehal", 5.6, 36.9, 0, 0), ("rehal", 45.6, 24.9, 0, 0)]
    if f == 1:
        for s in (1.4, 3.4, 5.4, 7.4, 45.6, 47.6, 49.6):
            q.append(("quran_shelf", s, 2.45, 180, 0))
        q += [("rehal", s, 6.4, 180, 0) for s in (2.4, 4.4, 6.4, 46.4, 48.4)]
    for s in (4.2, S - 4.2):
        for k in range(7):
            q.append(("column", s, 15.4 + k * 5.6, 0, 0))
    for s in (12.6, 38.1):
        for t in (15.4, 49.0):
            q.append(("column", s, t, 0, 0))
    for i in range(7):
        for j in range(6):
            s, t = 6.9 + i * 6.15, 16.6 + j * 6.2
            if math.dist((s, t), ROUND) > R + 1.2:
                q.append(("fan", s, t, 45 * ((i + j) % 2), H))
    return q


def people(f):
    """s, t, turn, how: 1 sits on the carpet as in prayer, 0 stands."""
    if f:
        return []
    r = __import__("random").Random(11)
    q = [(MID, 59.6, 180, 1)] + [(MID + k * 0.82, 57.6, 180, 1) for k in range(-12, 13) if abs(k) != 0 or True]
    q += [(MID + k * 0.82 + 0.2, 56.3, 180, 1) for k in range(-8, 10)] + [(MID + k * 0.82, 55.0, 180, 1) for k in (-4, -3, -2, 0, 1, 2, 3, 6)]
    q = [(s, t, a, h) for s, t, a, h in q if not (t < 58 and r.random() < 0.06)]
    return q + [(5.6, 17.9, 180, 1), (5.6, 36.4, 180, 1), (45.6, 24.4, 180, 1), (31.0, 47.2, 180, 1), (12.0, 42.5, 180, 0), (39.4, 40.2, 170, 0), (17.2, 4.6, 40, 0), (30.6, 7.2, 200, 0)]


def place(m):
    """The axes of the plan in the city, from the place of the model."""
    c, s = math.cos(math.radians(m["turn"])), math.sin(math.radians(m["turn"]))
    return dict(origin=[m["x"] + X0 * c + Y1 * s, m["y"] - X0 * s + Y1 * c], u=[-s, -c], v=[c, -s], h=m["z"])


def outline():
    """The outer walls in the plan, from one side of the entrance to the other: nobody walks or drives through them."""
    p = [(21.0, 0.1), (12.5, 0.1), (12.5, -1.6), (5.0, -1.6), (5.0, 1.0), (-0.45, 1.0), (-0.45, BACK + 0.4), (12.6, BACK + 0.4), (12.6, END + 0.7), (38.3, END + 0.7), (38.3, BACK + 0.4), (S + 0.45, BACK + 0.4), (S + 0.45, 1.0), (45.7, 1.0), (45.7, -1.6), (38.3, -1.6), (38.3, 0.1), (29.8, 0.1)]
    tower = [(Y1 + 28.4 + 2.6 * math.cos(math.tau * k / 12), -22.2 - X0 + 2.6 * math.sin(math.tau * k / 12)) for k in range(13)]
    return [p, tower]


AROUND = (-3.6, 54.4), (-8.4, 62.8)                                             # base and steps along s and t: for cars, and how high you stand
BOXES = [[0, 1.9, S, BACK], [PORCH[0], 0.0, PORCH[1], FRONT + 0.1], [BAY[0], BACK - 0.1, BAY[1], END]]
EXITS = [dict(name="main", s=MID, t=0, width=7.8)]
PILLARS = [(s - 0.4, t - 0.45, s + 0.4, t + 0.45) for s in (13.4, 21.4, 29.4, 37.4) for t in (0.7, 5.2)]
