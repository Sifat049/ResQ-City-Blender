"""
Stage 2: trees, lamps, electric poles with cables, signals, signs, benches, bus shelters and vehicles.

Every model is made by this script or by tools/blender/make_vehicles.py (our own work).
Everything is placed as copies (instances): one tree is in memory once, however many you see.
Positions are decoration, except: 14 trees, 1 traffic signal, 3 bus stops and the speed limits come from OSM.
"""
import math
import os
import random

import bpy
import numpy as np
from mathutils import Matrix

from city_kit import HERE, Mat, Mesh, coll, lin, plain, scatter
from landmark_details import keep_free

VEHICLES = os.environ.get("RESQ_VEHICLES") or os.path.join(HERE, "..", "..", "..", "web", "models", "vehicles.glb")
rnd = random.Random(11)


# ------------------------------------------------------------------ trees

def leaf_material(name, col, dark):
    g = Mat(name, 0.62, spec=0.35)
    i = g.node("ShaderNodeObjectInfo")
    c = g.mix(col, dark, g.ramp(i.outputs["Random"], 0.0, 1.0))
    g.colour(g.mix(c, (0.55, 0.60, 0.45), g.ramp(g.noise(1.1, 3), 0.35, 0.75), "MULTIPLY"))
    g.b.inputs["Subsurface Weight"].default_value = 0.0
    return g.m


def crown(me, nrm, clumps, leaves, size, mats, r):
    """Leaves around soft balls. The light normals point away from the middle, so the crown looks full and soft."""
    total = sum(c[3] ** 2 for c in clumps)
    for x, y, z, R, flat in clumps:
        n = max(6, int(leaves * R * R / total))
        core, rows = (12, 5) if 0.15 < size < 0.3 else (7, 3)
        for i in range(core):                                                 # a dark ball inside, so that you cannot look through
            for j in range(rows):
                t0, t1 = i * math.tau / core, (i + 1) * math.tau / core
                p0, p1 = -math.pi / 2 + j * math.pi / rows, -math.pi / 2 + (j + 1) * math.pi / rows
                q = [(math.cos(t) * math.cos(p), math.sin(t) * math.cos(p), math.sin(p)) for t, p in ((t0, p0), (t1, p0), (t1, p1), (t0, p1))]
                me.face([(x + a * R * 0.74, y + b * R * 0.74, z + c * R * 0.74 * flat) for a, b, c in q], None, mats[1])
                nrm += q
        for _ in range(n):
            u, t = r.uniform(-0.75, 1), r.uniform(0, math.tau)
            s = math.sqrt(1 - u * u)
            d = np.array((s * math.cos(t), s * math.sin(t), u))
            c = np.array((x, y, z)) + d * (R, R, R * flat) * r.uniform(0.70, 1.06)
            a = np.array((r.gauss(0, 1), r.gauss(0, 1), r.gauss(0, 1) * 0.6))
            a -= d * a.dot(d) * 0.75
            a /= np.linalg.norm(a) + 1e-9
            b = np.cross(d, a) + d * r.uniform(-0.5, 0.5)
            b /= np.linalg.norm(b) + 1e-9
            k = size * r.uniform(0.7, 1.3)
            me.face([tuple(c - a * k), tuple(c - b * k * 0.45 + d * 0.03), tuple(c + a * k), tuple(c + b * k * 0.45)], None, mats[0])
            m = d * (1, 1, 1) + (0, 0, 0.35)
            m = tuple(m / np.linalg.norm(m))
            nrm += [m] * 4


def tree(name, kind, leaves, seed):
    r = random.Random(seed)
    bark = plain("MAT_bark", (0.33, 0.27, 0.21), 0.95)
    green = bpy.data.materials.get("MAT_leaves") or leaf_material("MAT_leaves", (0.34, 0.46, 0.17), (0.20, 0.34, 0.13))
    deep = plain("MAT_leaves_inside", (0.13, 0.20, 0.08), 0.9)
    light = bpy.data.materials.get("MAT_leaves_light") or leaf_material("MAT_leaves_light", (0.46, 0.54, 0.20), (0.33, 0.45, 0.16))
    red = plain("MAT_flowers_red", (0.78, 0.22, 0.09), 0.6)
    me, nrm = Mesh(bark, green, deep, light, red), []

    def limb(p, q, a, b, n=7):
        first = len(me.v)
        me.tube(p, q, a, b, n)
        ax = np.subtract(q, p) / np.linalg.norm(np.subtract(q, p))
        for v in me.v[first:]:
            w = np.subtract(v, p)
            w = w - ax * w.dot(ax)
            nrm.append(tuple(w / (np.linalg.norm(w) + 1e-9)))

    size = 0.20 if leaves > 900 else 0.36 if leaves > 150 else 0.60
    if kind in ("broad", "round", "flower"):
        H = {"broad": 3.4, "round": 2.4, "flower": 3.0}[kind] * r.uniform(0.9, 1.1)
        top = (r.uniform(-0.2, 0.2), r.uniform(-0.2, 0.2), H)
        limb((0, 0, -0.1), top, 0.26, 0.18)
        clumps = []
        k = {"broad": 8, "round": 6, "flower": 8}[kind]
        for i in range(k):
            t = i * math.tau / k + r.uniform(-0.3, 0.3)
            R = {"broad": 3.0, "round": 1.5, "flower": 2.9}[kind] * r.uniform(0.7, 1.1)
            up = {"broad": 2.2, "round": 1.6, "flower": 1.7}[kind] * r.uniform(0.7, 1.2)
            e = (top[0] + R * math.cos(t), top[1] + R * math.sin(t), H + up)
            limb(top, e, 0.12, 0.05, 5)
            clumps.append((*e, r.uniform(1.25, 1.75) * (0.95 if kind == "round" else 1), 0.72 if kind != "round" else 0.9))
        clumps.append((top[0], top[1], H + (3.6 if kind == "broad" else 3.0 if kind == "round" else 2.5), 1.9, 0.7 if kind != "round" else 0.95))
        crown(me, nrm, clumps, leaves, size, (3 if kind == "round" and seed % 2 else 1, 2), r)
        if kind == "flower":
            crown(me, nrm, [(x, y, z + 0.18, R * 1.02, f) for x, y, z, R, f in clumps], int(leaves * 0.28), size * 0.8, (4, 2), r)
    elif kind == "column":                                                    # debdaru
        limb((0, 0, -0.1), (0, 0, 7.6), 0.14, 0.03)
        crown(me, nrm, [(0, 0, 1.3 + i * 0.72, 0.82 * (1 - i / 11) + 0.16, 1.0) for i in range(9)], leaves, size, (1, 2), r)
    elif kind == "palm":
        p, bend = np.array((0.0, 0.0, -0.1)), r.uniform(0.02, 0.10)
        for i in range(6):
            q = p + (bend * (i + 1) * 0.5, 0, 1.45)
            limb(tuple(p), tuple(q), 0.17 - i * 0.012, 0.165 - i * 0.012, 8)
            p = q
        for i in range(17):
            t, up = i * 2.4, 0.95 - (i % 6) * 0.26
            o, w = np.array(p), 0.0
            pts = []
            for s in range(8):
                pts.append(o.copy())
                a = up - s * 0.27
                o = o + 0.50 * np.array((math.cos(t) * math.cos(a), math.sin(t) * math.cos(a), math.sin(a)))
            side = np.array((-math.sin(t), math.cos(t), 0))
            for s in range(7):
                for sg in (-1, 1):
                    for h in range(3):
                        a = pts[s] + (pts[s + 1] - pts[s]) * h / 3
                        L = 0.62 * math.sin((s + h / 3 + 0.8) / 8.2 * math.pi) + 0.06
                        b = a + side * sg * L + (pts[s + 1] - pts[s]) * 0.65 - (0, 0, L * 0.42)
                        c = a + (pts[s + 1] - pts[s]) * 0.34
                        me.face([tuple(a), tuple(b), tuple(c)] if sg < 0 else [tuple(a), tuple(c), tuple(b)], None, 1)
                        nrm += [(0.2 * math.cos(t), 0.2 * math.sin(t), 0.97)] * 3
        for i in range(5):
            c = p + (0.24 * math.cos(i * 1.26), 0.24 * math.sin(i * 1.26), -0.25)
            k = len(me.n)
            me.tube(tuple(c - (0, 0, 0.13)), tuple(c + (0, 0, 0.13)), 0.12, 0.09, 6, 3, True)
            nrm += [(0, 0, 1)] * sum(me.n[k:])
    elif kind == "young":
        limb((0, 0, 0), (0, 0, 2.2), 0.05, 0.03, 5)
        crown(me, nrm, [(0, 0, 2.6, 0.75, 1.1), (0.3, 0.1, 2.2, 0.5, 1), (-0.25, 0.2, 2.3, 0.5, 1)], leaves, 0.13, (3, 2), r)
    else:                                                                     # bush
        crown(me, nrm, [(r.uniform(-0.35, 0.35), r.uniform(-0.35, 0.35), 0.32, r.uniform(0.32, 0.5), 0.9) for _ in range(4)], leaves, 0.075 if leaves > 100 else 0.18, (1 if seed % 2 else 3, 2), r)
    ob = me.build(name, "ASSET_LIBRARY", smooth=True, normals=nrm)
    return ob


def vegetation(d):
    near = [tree("rain_tree", "broad", 2600, 1), tree("rain_tree_b", "broad", 2600, 2), tree("mango", "round", 2000, 3), tree("mango_b", "round", 2000, 4), tree("krishnachura", "flower", 2200, 5),
            tree("debdaru", "column", 1700, 6), tree("coconut", "palm", 0, 7), tree("coconut_b", "palm", 0, 8), tree("young_tree", "young", 420, 9)]
    far = [tree("far_rain_tree", "broad", 420, 21), tree("far_mango", "round", 330, 22), tree("far_mango_b", "round", 330, 23), tree("far_krishnachura", "flower", 330, 24), tree("far_debdaru", "column", 300, 25), tree("far_coconut", "palm", 0, 26)]
    a, b = [], []
    free = keep_free(d)
    pick = dict(street_tree=([2, 3, 5, 8, 0, 4], [8, 8, 9, 6, 3, 1], [1, 2, 4, 0, 3], [8, 8, 8, 3, 1]), field_tree=([0, 1, 2, 3, 6, 7], [3, 3, 4, 3, 1, 1], [0, 1, 2, 5], [5, 4, 4, 2]),
                yard_tree=([2, 3, 6, 7], [4, 4, 2, 2], [1, 2, 5], [4, 4, 3]), divider_tree=([5, 6, 8], [4, 3, 3], [4, 5], [3, 2]), park_tree=([0, 1, 4, 2], [6, 6, 1, 4], [0, 3, 1], [6, 1, 4]), osm_tree=([0, 1], [1, 1], [0], [1]))
    base = dict(street_tree=0.86, field_tree=1.0, yard_tree=0.82, divider_tree=0.72, park_tree=1.0, osm_tree=1.05)
    for k, (n1, w1, n2, w2) in pick.items():
        for x, y, t, close in d["put"].get(k, []):
            s = dict(p=(x, y, 0.1 if k == "street_tree" else 0.24 if k == "divider_tree" else 0.0), rot=(0, 0, t), scale=base[k] * rnd.uniform(0.78, 1.22))
            if k != "osm_tree" and not free(x, y):                            # Stage 3: gates and signs stay visible
                rnd.random()
            elif close:
                a.append(dict(s, kind=rnd.choices(n1, w1)[0]))
            else:
                b.append(dict(s, kind=rnd.choices(n2, w2)[0]))
    scatter("VEG_trees_near", "VEGETATION", near, a, light=[tree(f"light_{i}", k, n, 40 + i) for i, (k, n) in enumerate((('broad', 200), ('broad', 200), ('round', 180), ('round', 180), ('flower', 180), ('column', 160), ('palm', 0), ('palm', 0), ('young', 40)))])
    scatter("VEG_trees_far", "VEGETATION", far, b, light=[tree(f"light_far_{i}", k, 90, 60 + i) for i, k in enumerate(("broad", "round", "round", "flower", "column", "palm"))])
    bushes = [tree("bush", "bush", 460, 31), tree("bush_b", "bush", 460, 32), tree("bush_c", "bush", 460, 33)]
    c = [dict(p=(x, y, 0.0), rot=(0, 0, t), scale=rnd.uniform(0.8, 1.9), kind=rnd.randrange(3)) for x, y, t, *_ in d["put"]["bush"] if free(x, y, 0.5)]
    e = [dict(p=(x, y, 0.26), rot=(0, 0, t), scale=rnd.uniform(0.9, 1.35), kind=rnd.randrange(3)) for x, y, t in d["put"]["divider_plant"]]
    scatter("VEG_bushes", "VEGETATION", bushes, c + e, light=[tree(f"light_bush_{i}", "bush", 45, 70 + i) for i in range(3)])
    return dict(trees_near=len(a), trees_far=len(b), bushes=len(c) + len(e))


# ------------------------------------------------------------------ street furniture

def furniture(d):
    grey, dark, white = plain("MAT_lamp_steel", (0.50, 0.53, 0.55), 0.4, 0.7), plain("MAT_dark_metal", (0.13, 0.14, 0.15), 0.5, 0.5), plain("MAT_white_paint", (0.86, 0.86, 0.84), 0.5)
    conc, wood = plain("MAT_pole_concrete", (0.60, 0.585, 0.55), 0.88), plain("MAT_wood", (0.46, 0.30, 0.18), 0.6)
    glow = Mat("MAT_lamp_glass", 0.3, col=(0.95, 0.95, 0.90)).m
    put = d["put"]
    n = {}

    def lamp(two):
        me = Mesh(grey, glow, conc)
        me.box((0, 0, 0), (0.45, 0.45, 0.35), 0, 2)
        me.tube((0, 0, 0.3), (0, 0, 9.0), 0.10, 0.055, 10)
        for s in ((-1, 1) if two else (1,)):
            me.tube((0, 0, 8.8), (0, s * 1.0, 9.5), 0.045, 0.04, 6)
            me.tube((0, s * 1.0, 9.5), (0, s * 2.1, 9.62), 0.04, 0.035, 6)
            me.box((0, s * 2.35, 9.56), (0.26, 0.75, 0.10), 0, 0)
            me.face([(-0.10, s * 2.35 - 0.3, 9.555), (-0.10, s * 2.35 + 0.3, 9.555), (0.10, s * 2.35 + 0.3, 9.555), (0.10, s * 2.35 - 0.3, 9.555)], None, 1)
        return me.build("lamp_double" if two else "lamp_single", "ASSET_LIBRARY")

    L = [dict(p=(x, y, 0.2), rot=(0, 0, t), kind=0) for x, y, t in put["lamp2"]] + [dict(p=(x, y, 0.15), rot=(0, 0, t), kind=1) for x, y, t in put["lamp1"]]
    scatter("ASSET_street_lamps", "STREET_ASSETS", [lamp(True), lamp(False)], L)
    n["lamps"] = len(L)

    def pole(box_):
        me = Mesh(conc, dark, grey)
        me.tube((0, 0, -0.2), (0, 0, 9.2), 0.17, 0.11, 8, 0, True)
        for z in (8.7, 7.9):
            me.box((0, 0, z), (0.09, 1.7, 0.09), 0, 1, bottom=True)
            for y in (-0.75, -0.3, 0.3, 0.75):
                me.tube((0, y, z + 0.09), (0, y, z + 0.27), 0.045, 0.03, 6, 2, True)
        if box_:
            me.tube((0.45, 0, 6.0), (0.45, 0, 7.1), 0.36, n=12, mat=2, cap=True)
            me.box((0.2, 0, 5.85), (0.7, 1.1, 0.10), 0, 1, bottom=True)
        me.box((0.14, 0, 1.6), (0.14, 0.36, 0.5), 0, 2)
        return me.build("pole_transformer" if box_ else "pole", "ASSET_LIBRARY")

    P = [dict(p=(x, y, 0.05), rot=(0, 0, t), kind=0 if rnd.random() < 0.88 else 1) for x, y, t in put["pole"]]
    scatter("ASSET_electric_poles", "STREET_ASSETS", [pole(False), pole(True)], P)
    n["electric_poles"] = len(P)
    me = Mesh(plain("MAT_cable", (0.05, 0.05, 0.05), 0.6))
    for x1, y1, x2, y2, near in d["wires"]:                                   # hanging cables
        a = math.atan2(y2 - y1, x2 - x1)
        ox, oy = -math.sin(a), math.cos(a)
        for off, z, r in ((-0.75, 8.95, 0.018), (0.75, 8.95, 0.018), (0.3, 8.15, 0.022), (-0.1, 7.2, 0.045), (0.05, 6.9, 0.035)) if near else ((-0.7, 8.95, 0.02), (0.05, 7.1, 0.04)):
            sag = rnd.uniform(0.4, 0.9)
            pts = [(x1 + (x2 - x1) * k / 6 + ox * off, y1 + (y2 - y1) * k / 6 + oy * off, z - sag * 4 * (k / 6) * (1 - k / 6)) for k in range(7)]
            for p, q in zip(pts, pts[1:]):
                me.tube(p, q, r, n=3)
    me.build("ASSET_cables", "STREET_ASSETS")
    n["cable_spans"] = len(d["wires"])

    # benches, bins, signals, signs
    me = Mesh(wood, dark)
    for k in range(4):
        me.box((0, -0.18 + k * 0.12, 0.43), (1.7, 0.10, 0.04), 0, 0, bottom=True)
    for k in range(3):
        me.box((0, 0.25 + k * 0.03, 0.56 + k * 0.13), (1.7, 0.03, 0.10), 0, 0, bottom=True)
    for x in (-0.7, 0.7):
        me.box((x, 0.02, 0), (0.06, 0.45, 0.43), 0, 1)
        me.box((x, 0.27, 0.43), (0.06, 0.05, 0.5), 0, 1)
    bench = me.build("bench", "ASSET_LIBRARY")
    scatter("ASSET_benches", "STREET_ASSETS", [bench], [dict(p=(x, y, 0), rot=(0, 0, t)) for x, y, t in put["bench"]])
    n["benches"] = len(put["bench"])

    me = Mesh(plain("MAT_bin_green", (0.12, 0.36, 0.22), 0.5), dark)
    me.tube((0, 0, 0.12), (0, 0, 0.95), 0.24, 0.29, 10)
    me.tube((0, 0, 0.95), (0, 0, 1.05), 0.31, 0.20, 10, 1, True)
    bin_ = me.build("bin", "ASSET_LIBRARY")
    spots = [dict(p=(x + 1.0, y, 0.0), rot=(0, 0, t)) for x, y, t in put["bench"][::3]] + [dict(p=(x, y, 0.17), rot=(0, 0, t)) for x, y, t, _ in put["street_tree"][::23]]
    scatter("ASSET_bins", "STREET_ASSETS", [bin_], spots)
    n["bins"] = len(spots)

    lights = [plain("MAT_signal_" + k, c, 0.35) for k, c in (("red", (0.85, 0.08, 0.06)), ("amber", (0.30, 0.20, 0.04)), ("green", (0.04, 0.22, 0.10)))]
    me = Mesh(plain("MAT_signal_pole", (0.80, 0.66, 0.12), 0.5), dark, *lights)
    me.tube((0, 0, 0), (0, 0, 5.4), 0.09, 0.07, 8, 0, True)
    me.tube((0, 0, 5.2), (0, -3.6, 5.5), 0.06, 0.05, 6)
    for y, z in ((-3.5, 4.85), (0, 3.0)):
        me.box((-0.12, y, z), (0.24, 0.34, 0.98), 0, 1, bottom=True)
        for k in range(3):
            me.tube((-0.25, y, z + 0.80 - k * 0.31), (-0.27, y, z + 0.80 - k * 0.31), 0.115, n=10, mat=2 + k, cap=True)
    signal = me.build("traffic_signal", "ASSET_LIBRARY")
    S = []
    for sx, sy, _ in put["osm_signal"]:
        for x, y, a, w in d["marks"]["stop"]:
            if math.hypot(x - sx, y - sy) < 45:
                # the signal stands left of the stop line and looks at the drivers
                best = min((a, a + math.pi), key=lambda t: math.hypot(x + 10 * math.cos(t) - sx, y + 10 * math.sin(t) - sy))
                S.append(dict(p=(x - math.sin(best) * (w / 2 + 1.0), y + math.cos(best) * (w / 2 + 1.0), 0.17), rot=(0, 0, best)))
    scatter("ASSET_traffic_signals", "STREET_ASSETS", [signal], S)
    n["traffic_signals"] = len(S)

    sign = bpy.data.materials.get("MAT_signs")
    kinds = []
    for k in range(8):
        me = Mesh(grey, sign)
        me.tube((0, 0, 0), (0, 0, 2.95), 0.035, n=6, cap=True)
        u, v = 0.5 + k / 16, 1 - 7 / 8
        N_ = 18 if k in (0, 1, 6, 7) else 4
        R = 0.33 if N_ > 4 else 0.45
        c = [(math.cos(t), math.sin(t)) for t in (math.tau * i / N_ + (math.pi / 4 if N_ == 4 else 0) for i in range(N_))]
        scale = 0.5 * 0.97 if N_ > 4 else 0.7071 * 0.98
        me.face([(-0.05, -p * R, 2.6 + q * R) for p, q in c], [(u + (0.5 + p * scale) / 16, v + (0.5 + q * scale) / 8) for p, q in c], 1)
        me.face([(-0.045, -p * R, 2.6 + q * R) for p, q in c[::-1]], None, 0)
        kinds.append(me.build(f"sign_{k}", "ASSET_LIBRARY"))
    Q = [dict(p=(x, y, 0.15), rot=(0, 0, t), kind=k) for x, y, t, k in d["signs"]]
    for x, y, a, w in d["marks"]["zebra"]:
        Q.append(dict(p=(x - math.sin(a) * (w / 2 + 0.7) + 2.2 * math.cos(a), y + math.cos(a) * (w / 2 + 0.7) + 2.2 * math.sin(a), 0.15), rot=(0, 0, a + math.pi), kind=2))
    scatter("ASSET_road_signs", "STREET_ASSETS", kinds, Q)
    n["road_signs"] = len(Q)

    # bus shelters at the bus stops of OSM: moved to the footpath next to the stop
    roof = plain("MAT_shelter_roof", (0.12, 0.38, 0.34), 0.45, 0.2)
    k = 0
    walk = [p for g in d["layers"]["walk"].values() for p in g["v"]]
    for x, y, _ in put["osm_bus_stop"]:
        q = min(walk, key=lambda p: math.hypot(p[0] - x, p[1] - y))
        if math.hypot(q[0] - x, q[1] - y) > 25:
            continue
        me = Mesh(grey, roof, wood, sign, plain("MAT_shelter_glass", (0.55, 0.66, 0.68), 0.1))
        t = math.radians(-80)
        c, s = math.cos(t), math.sin(t)
        at = lambda u, v, z: (q[0] + u * c - v * s, q[1] + u * s + v * c, z)
        for u in (-2.1, 2.1):
            me.tube(at(u, 0.5, 0.17), at(u, 0.5, 2.6), 0.05, n=6)
        me.box(at(0, 0.2, 2.6), (5.0, 1.7, 0.10), t, 1, bottom=True)
        me.box(at(0, 0.35, 0.60), (3.6, 0.40, 0.06), t, 2, bottom=True)
        me.box(at(0, 0.62, 0.55), (4.0, 0.03, 1.7), t, 4)
        me.build(f"BUS_SHELTER_{k}", "STREET_ASSETS")
        k += 1
    n["bus_shelters"] = k

    # direction boards over Madani Avenue
    for name, x, y, turn, half in (("to_UIU", -1468, None, None, 0), ("to_Notun_Bazar", 820, None, None, 1)):
        g = [m for m in d["marks"]["dash"] if abs(m[0] - x) < 14 and -200 < m[1] < 200]
        if not g:
            continue
        m = max(g, key=lambda m: m[1]) if half == 0 else min(g, key=lambda m: m[1])
        a = math.atan2(m[3] - m[1], m[2] - m[0])
        a = a if (math.cos(a) > 0) == (half == 0) else a + math.pi
        c, s = math.cos(a), math.sin(a)
        at = lambda u, v, z: (m[0] + u * c - v * s, m[1] + u * s + v * c, z)
        me = Mesh(grey, sign)
        side = 9.0 if half == 0 else 9.0
        me.tube(at(0, side, 0), at(0, side, 6.9), 0.16, 0.13, 10, 0, True)
        for z in (5.6, 6.6):
            me.tube(at(0, side, z), at(0, -2.5, z), 0.07, n=6)
        u0 = 0.0 + half * 0.5
        me.face([at(-0.14, 6.4, 5.3), at(-0.14, -1.6, 5.3), at(-0.14, -1.6, 6.9), at(-0.14, 6.4, 6.9)], [(u0 + 0.002, 0.004), (u0 + 0.498, 0.004), (u0 + 0.498, 0.121), (u0 + 0.002, 0.121)], 1)
        me.face([at(-0.10, -1.6, 5.3), at(-0.10, 6.4, 5.3), at(-0.10, 6.4, 6.9), at(-0.10, -1.6, 6.9)], None, 0)
        me.build("DIRECTION_BOARD_" + name, "STREET_ASSETS")
    return n


# ------------------------------------------------------------------ vehicles

PAINTS = ["f2f2f0", "e9e9e7", "c9ccce", "8f959b", "3a3f45", "1c1f24", "8c1f1f", "23456b", "5d6b4f", "b8a888"]
BUS = ["a83226", "2c6e58", "2a4f86", "d8d2c0", "b5752a", "6f2f5c"]


def vehicles(d):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.abspath(VEHICLES))
    new = [o for o in bpy.data.objects if o not in before]
    parts = {o.name.split(".")[0]: o for o in new if o.type == "MESH"}
    for m in {s.material for o in new if o.type == "MESH" for s in o.material_slots}:
        col = m.name.split(".")[0].split("_")[-1]
        b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        n = m.name.lower()
        if n.startswith("paint"):                                             # the colour comes from each copy
            a = m.node_tree.nodes.new("ShaderNodeAttribute")
            a.attribute_type, a.attribute_name = "INSTANCER", "paint"
            m.node_tree.links.new(a.outputs["Color"], b.inputs["Base Color"])
            b.inputs["Roughness"].default_value = 0.32
            b.inputs["Coat Weight"].default_value = 0.4
        elif len(col) == 6:
            b.inputs["Base Color"].default_value = (*lin(col), 1)
            b.inputs["Roughness"].default_value = 0.08 if "glass" in n else 0.9 if "tyre" in n else 0.3 if any(k in n for k in ("chrome", "rim", "silver")) else 0.5
            b.inputs["Metallic"].default_value = 0.9 if any(k in n for k in ("chrome", "rim")) else 0.0
        m.name = "MAT_car_" + m.name
    names = [k for k in parts if not k.endswith(("_wheel", "_far"))]
    whole, simple = [], []
    for k in names:                                                           # body and wheels become one object
        body, wheel = parts[k], parts[k + "_wheel"]
        w = list(body.get("wheels", []))
        obs = [body]
        body.parent = None
        body.matrix_world = body.matrix_world.copy()
        R = body.get("wheelR", 0.33)
        for i in range(0, len(w), 5):
            x, y, z, _, r = w[i:i + 5]
            o = wheel.copy()
            o.data = wheel.data.copy()
            coll("ASSET_LIBRARY").objects.link(o)
            o.parent = None
            o.location = (x, -z, y)
            o.scale = (r / R,) * 3
            if x < 0:
                o.rotation_mode, o.rotation_euler = "XYZ", (0, 0, math.pi)
            obs.append(o)
        bpy.ops.object.select_all(action="DESELECT")
        for o in obs:
            o.select_set(True)
        bpy.context.view_layer.objects.active = body
        bpy.ops.object.join()
        # the front looks to +x
        body.data.transform(Matrix.Rotation(math.pi / 2, 4, "Z"))
        body.name = "car_" + k
        whole.append(body)
        far = parts[k + "_far"]                                                # one simple mesh, already with wheels
        far.data = far.data.copy()
        far.data.transform(Matrix.Rotation(math.pi / 2, 4, "Z"))
        far.parent = None
        far.name = "simple_car_" + k
        simple.append(far)
    for o in new:
        try:
            if o not in whole and o not in simple and o.name in bpy.data.objects:
                bpy.data.objects.remove(o)
        except ReferenceError:
            pass
    order = {k: i for i, k in enumerate(names)}
    V = []
    for x, y, t, k in d["put"]["car"]:
        c = lin(rnd.choice(BUS if k == "bus" else PAINTS))
        V.append(dict(p=(x, y, 0.035), rot=(0, 0, t), kind=order[k], paint=c))
    lm = {b["lm"]: b for b in d["buildings"] if b["lm"]}

    def park(where, kind, n, gap):
        """Emergency vehicles in front of the widest street wall of a landmark."""
        b = lm[where]
        p, m = b["pts"], len(b["pts"])
        i = max(range(m), key=lambda i: (b["face"][i], math.dist(p[i], p[(i + 1) % m])))
        a, c = p[i], p[(i + 1) % m]
        L = math.dist(a, c)
        u, o = ((c[0] - a[0]) / L, (c[1] - a[1]) / L), ((c[1] - a[1]) / L, -(c[0] - a[0]) / L)
        for q in range(n):
            s, off = L / 2 + (q - (n - 1) / 2) * gap, 4.9 if kind == "fire" else 3.2
            if kind == "fire":
                s = (3.1, 14.7, 20.5)[q]                                       # in front of the closed doors; the second door is open
                V.append(dict(p=(a[0] + u[0] * s + o[0] * off, a[1] + u[1] * s + o[1] * off, 0.17), rot=(0, 0, math.atan2(o[1], o[0])), kind=order[kind]))
            else:
                V.append(dict(p=(a[0] + u[0] * s + o[0] * 1.7, a[1] + u[1] * s + o[1] * 1.7, 0.17), rot=(0, 0, math.atan2(u[1], u[0])), kind=order[kind]))

    park("baridhara_fire", "fire", 3, 4.6)
    a, c = (-1559.65, -179.88), (-1585.22, -184.31)                           # north wall of the police station: the yard with the gate
    L = math.dist(a, c)
    u = ((c[0] - a[0]) / L, (c[1] - a[1]) / L)
    for s, o in ((17.6, 2.6), (23.0, 2.6), (23.0, 6.0)):
        V.append(dict(p=(a[0] + u[0] * s + u[1] * o, a[1] + u[1] * s - u[0] * o, 0.09), rot=(0, 0, math.atan2(u[1], u[0])), kind=order["police"]))
    m = d["models"]["umch"]
    a = math.radians(90 - m["turn"])
    for q in (-1, 1):
        V.append(dict(p=(m["x"] + 41 * math.cos(a) - q * 9 * math.sin(a), m["y"] + 41 * math.sin(a) + q * 9 * math.cos(a), 0.06), rot=(0, 0, a + math.pi / 2), kind=order["amb"]))
    scatter("VEHICLES", "BASIC_VEHICLES", whole, V, light=simple)
    return dict(vehicles=len(V), vehicle_models=len(whole))


def build(d):
    n = vegetation(d)
    n.update(furniture(d))
    n.update(vehicles(d))
    coll("ASSET_LIBRARY").hide_viewport = False
    return n
