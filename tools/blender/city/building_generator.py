"""
Stage 2: ordinary buildings, made from the real OSM outlines.

Every wall is cut into pieces of about 3.2 m x one floor. Each piece gets a window, balcony, shop ... from the facade picture.
Two levels of detail:
  far   walls with the facade picture, roof edge, staircase and water tank on the roof (all buildings)
  near  also real balconies, sun shades, floor bands, shop signs (only along Madani Avenue, at Notun Bazar and at UIU).
        They are in the collection BUILDING_DETAIL_NEAR and can be switched off with one click.

The outline is real. The number of floors is real for 7 buildings only, all others are estimates.
The look of a facade is invented: we have no photos of these houses.
"""
import collections
import math
import random

from city_kit import Mat, Mesh, lin, plain
from landmark_details import OWN

N = 8
ROWS = dict(modern=0, plain=1, old=2, brick=3, glass=4, office=5, ground=6, misc=7)     # as in make_textures.py
F = 3.0

PAINT = ["efe4cd", "ecebe4", "e8d7a6", "e6c3a2", "c7d1b6", "c5d4dc", "e3c5bc", "d8ab8e", "d3d3cf", "c6dace", "d7c19e", "f1efe9", "ddcfb8", "b9c7cf", "e9dcc0", "d9b48c"]
PAINT_OLD = ["cfc3a4", "c9c4b4", "c4a583", "b9bfa6", "b0bcc0", "c9a89c", "b98a68", "bdb9ad"]
TIN = ["a9b0b3", "8f9da3", "9a8a78", "7f9a90", "b08468", "8c97a8"]
# landmarks without an own model yet: look and colour (Stage 3 replaces them)
LOOK = dict(vatara_police=("plain", "d9e2ea", 16), baridhara_fire=("office", "d98a78", 17), madani_hospital=("office", "eef1ee", 18), unimart=("glass", "eceae4", 19), farazy_hospital=("glass", "e6efe9", 20),
            desco=("office", "dfe5ea", 21), jamia_madania=("plain", "dfe8d8", 22), ashraf_tower=("glass", "d9d4ca", 23), ma_o_shishu=("plain", "e9d6da", 24), uits=("office", "e4dccb", 25))


def materials():
    g = Mat("MAT_facades", 0.8, spec=0.5)
    s = g.node("ShaderNodeSeparateColor")
    g.link(g.tex("facade_mat", True), s.inputs[0])
    col = g.tex("facade_col")
    tinted = g.mix(col, g.attribute("tint"), 1.0, "MULTIPLY")
    g.colour(g.mix(col, tinted, s.outputs[0]))
    g.link(s.outputs[1], g.b.inputs["Roughness"])
    g.link(s.outputs[2], g.b.inputs["Metallic"])
    g.normal("facade_nrm", 1.0)
    fac = g.m
    g = Mat("MAT_roofs", 0.92, spec=0.3)
    c = g.mix(g.tex("roof_col"), g.attribute("tint"), 1.0, "MULTIPLY")
    g.colour(g.mix(c, (0.52, 0.49, 0.44), g.ramp(g.noise(0.05, 3), 0.55, 0.75))).normal("roof_nrm", 0.5)
    roof = g.m
    g = Mat("MAT_tin_roofs", 0.55, 0.25, spec=0.4)
    g.colour(g.mix(g.tex("tin_col"), g.attribute("tint"), 0.8, "MULTIPLY")).normal("tin_nrm", 0.8)
    tin = g.m
    g = Mat("MAT_signs", 0.45, spec=0.4)
    g.colour(g.tex("signs"))
    sign = g.m
    g = Mat("MAT_plaster", 0.85, spec=0.3)
    g.colour(g.mix(g.attribute("tint"), (0.80, 0.79, 0.76), g.ramp(g.noise(0.7, 4), 0.45, 0.8), "MULTIPLY"))
    return [fac, roof, tin, sign, g.m, plain("MAT_rail_metal", (0.16, 0.17, 0.18), 0.45, 0.6), plain("MAT_tank_black", (0.075, 0.08, 0.085), 0.42),
            plain("MAT_solar", (0.05, 0.08, 0.17), 0.12, 0.3), plain("MAT_steel", (0.62, 0.64, 0.65), 0.35, 0.8)]


FAC, ROOF, TINM, SIGN, PLASTER, RAIL, TANK, SOLAR, STEEL = range(9)


def piece(row, col, u0=0.0, u1=1.0, v0=0.0, v1=1.0):
    """Corners of one piece in the facade picture (Blender counts v from below)."""
    e = 0.0015
    x, y = col / N, 1 - (row + 1) / N
    a, b, c, d = x + max(e, u0 / N), x + min(1 / N - e, u1 / N), y + max(e, v0 / N), y + min(1 / N - e, v1 / N)
    return [(a, c), (b, c), (b, d), (a, d)]


def sign_uv(k):
    x, y = (k % 4) / 4, 1 - (k // 4 + 1) / 8
    return [(x + 0.002, y + 0.004), (x + 0.248, y + 0.004), (x + 0.248, y + 0.121), (x + 0.002, y + 0.121)]


def style(b, r):
    f, k = b["floors"], b["kind"]
    if b["lm"] in LOOK:
        return LOOK[b["lm"]][0]
    if k == "institution":
        return r.choice(["office", "office", "plain", "brick"])
    if k == "shop" and f >= 5:
        return r.choices(["glass", "office", "modern", "plain"], [3, 3, 3, 2])[0]
    if f >= 7:
        return r.choices(["modern", "plain", "brick", "glass"], [48, 32, 18, 2])[0]
    if f >= 3:
        return r.choices(["modern", "plain", "old", "brick"], [16, 46, 20, 18])[0]
    return r.choices(["plain", "old", "brick"], [30, 52, 18])[0]


def columns(n, face, st, r):
    """What stands above each other in a wall: always the same from floor to floor, like in a real house."""
    if st in ("glass", "office"):
        c = r.randrange(8)
        return [c if r.random() < 0.7 else r.randrange(8) for _ in range(n)]
    if face >= 2:
        base = r.choice([[3, 0], [0, 3, 0], [6, 3], [3, 6], [0, 1], [3, 3, 0]])
        out = [base[i % len(base)] for i in range(n)]
        if n >= 4 and r.random() < 0.4:
            out[n // 2] = 8                                                   # staircase
        return out
    return [r.choice([0, 0, 1, 5, 7, 2]) for _ in range(n)]


def same_order(p, q):
    """The inner edge of the roof with its corners in the same order as the outer edge, or None."""
    if not q or len(q) != len(p):
        return None
    if sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(q, q[1:] + q[:1])) < 0:
        q = q[::-1]
    k = min(range(len(q)), key=lambda i: math.dist(q[i], p[0]))
    q = q[k:] + q[:k]
    return q if all(math.dist(a, b) < 0.9 for a, b in zip(p, q)) else None


def building(b, far, near, roofs, r):
    p, h, fl = b["pts"], b["height"], b["floors"]
    st, detail = style(b, r), b["near"]
    tint = lin(LOOK[b["lm"]][1] if b["lm"] in LOOK else r.choice(TIN if b["kind"] == "shed" else PAINT_OLD if st == "old" else PAINT))
    pale = tuple(min(1, 0.35 + 0.65 * x) for x in tint)
    row = ROWS[st]
    blank = 1 if st == "brick" else 3 if st == "old" or r.random() < 0.3 else 0
    n = len(p)
    shed = b["kind"] == "shed"
    if shed:                                                                  # tin roof with a slope across the short side
        L, k0 = max((math.dist(p[i], p[(i + 1) % n]), i) for i in range(n))
        dx, dy = (p[(k0 + 1) % n][0] - p[k0][0]) / L, (p[(k0 + 1) % n][1] - p[k0][1]) / L
        across = lambda x, y: -(x - p[k0][0]) * dy + (y - p[k0][1]) * dx
        lo = min(across(*q) for q in p)
        slope = lambda x, y: h - 0.35 + (across(x, y) - lo) * 0.13
        top = [slope(*q) for q in p]
    names, last = 0, r.randrange(16)
    for i in range(n):
        a, c, face = p[i], p[(i + 1) % n], b["face"][i]
        L = math.dist(a, c)
        if L < 0.05:
            continue
        ux, uy = (c[0] - a[0]) / L, (c[1] - a[1]) / L
        ox, oy = uy, -ux                                                      # outwards
        at = lambda s, z, o=0.0: (a[0] + ux * s + ox * o, a[1] + uy * s + oy * o, z)
        if shed:
            m = max(1, round(L / 3.2))
            for j in range(m):
                s0, s1 = L * j / m, L * (j + 1) / m
                z0, z1 = (top[i] + (top[(i + 1) % n] - top[i]) * s / L for s in (s0, s1))
                k = 7 if face >= 1 and L > 2 and (j == m // 2 or r.random() < 0.3) else 2
                far.face([at(s0, 0), at(s1, 0), at(s1, z1), at(s0, z0)], piece(7, k, 0, min(1, L / m / 3.2) if k == 2 else 1), FAC, tint)
            continue
        if face == 0 or L < 1.7:                                              # wall against the neighbour
            for f in range(fl):
                far.face([at(0, f * F), at(L, f * F), at(L, f * F + F), at(0, f * F + F)], piece(7, blank, 0, min(1, L / 3.2)), FAC, tint)
        else:
            m = max(1, round(L / 3.2))
            w = L / m
            cols = columns(m, face, st, r)
            door = r.randrange(m)
            for f in range(fl):
                for j in range(m):
                    s0, s1, z0, z1 = w * j, w * (j + 1), f * F, f * F + F
                    if f == 0 and st not in ("glass", "office") or f == 0 and face == 3:
                        if face == 3 and b["kind"] != "landmark" or face == 2 and names % 3 == 1 and b["kind"] in ("house", "shop"):
                            k = 5 if j == door and m > 1 else r.choice([0, 1, 1, 2, 3, 3, 7])
                        elif b["lm"] == "baridhara_fire" and face >= 2:
                            k = 4
                        else:
                            k = (5 if j == door else r.choice([4, 6, 6, 0]) if face >= 2 else 6) if face >= 1 else 6
                        uv = piece(6, k)
                        if k in (0, 1, 2, 3, 7) and face >= 2:
                            last = (last + r.randrange(1, 15)) % 16
                            t = last
                            if detail:                                       # sign board and awning
                                q = [at(s0 + 0.12, 2.32, 0.28), at(s1 - 0.12, 2.32, 0.28), at(s1 - 0.12, 2.95, 0.28), at(s0 + 0.12, 2.95, 0.28)]
                                near.face(q, sign_uv(t), SIGN)
                                near.face([q[3], q[2], at(s1 - 0.12, 2.95), at(s0 + 0.12, 2.95)], None, PLASTER, pale)
                                near.face([at(s0 + 0.12, 2.32), at(s1 - 0.12, 2.32), q[1], q[0]], None, RAIL)
                                near.face([q[0], q[3], at(s0 + 0.12, 2.95), at(s0 + 0.12, 2.32)], None, RAIL)
                                near.face([q[2], q[1], at(s1 - 0.12, 2.32), at(s1 - 0.12, 2.95)], None, RAIL)
                                if r.random() < 0.45:
                                    cc = lin(r.choice(["b9482f", "2f6f5e", "c9a23a", "3b5f8a", "8a8f92", "d7d2c4"]))
                                    for z in (0, 0.03):
                                        near.face([at(s0 + 0.1, 2.27 + z, 0.05), at(s0 + 0.1, 1.98 + z, 1.35), at(s1 - 0.1, 1.98 + z, 1.35), at(s1 - 0.1, 2.27 + z, 0.05)], None, PLASTER, cc)
                            else:
                                far.face([at(s0 + 0.12, 2.32, 0.10), at(s1 - 0.12, 2.32, 0.10), at(s1 - 0.12, 2.9, 0.10), at(s0 + 0.12, 2.9, 0.10)], sign_uv(t), SIGN)
                        far.face([at(s0, z0), at(s1, z0), at(s1, z1), at(s0, z1)], uv, FAC, tint)
                        continue
                    k = cols[j]
                    if st in ("glass", "office"):
                        uv = piece(row, k)
                    elif k == 8:
                        uv = piece(7, 4)
                    else:
                        if k in (0, 1):
                            k = r.choice([0, 1, 1, 0, 2])
                        real = k == 3 and detail and face >= 2
                        uv = piece(row, 4 if real else k)
                        if real:
                            balcony(near, at, s0, s1, z0, st, tint, pale, r)
                        elif detail and face >= 2 and k in (0, 1, 2, 6):      # sun shade above the window
                            e = (s1 - s0) * 0.16
                            z = z0 + 2.42
                            q = [at(s0 + e, z, 0.48), at(s1 - e * 0.7, z, 0.48), at(s1 - e * 0.7, z + 0.09, 0.45), at(s0 + e, z + 0.09, 0.45)]
                            near.face(q, None, PLASTER, pale)
                            near.face([q[3], q[2], at(s1 - e * 0.7, z + 0.12), at(s0 + e, z + 0.12)], None, PLASTER, pale)
                            near.face([at(s0 + e, z), at(s1 - e * 0.7, z), q[1], q[0]], None, PLASTER, pale)
                    far.face([at(s0, z0), at(s1, z0), at(s1, z1), at(s0, z1)], uv, FAC, tint)
            names += 1
            if detail and st not in ("glass",):                               # a band at every floor
                for f in range(1, fl + 1):
                    z = f * F
                    near.face([at(0, z - 0.02, 0.09), at(L, z - 0.02, 0.09), at(L, z + 0.16, 0.09), at(0, z + 0.16, 0.09)], None, PLASTER, pale)
                    near.face([at(0, z + 0.16, 0.09), at(L, z + 0.16, 0.09), at(L, z + 0.16), at(0, z + 0.16)], None, PLASTER, pale)
                    near.face([at(0, z - 0.02), at(L, z - 0.02), at(L, z - 0.02, 0.09), at(0, z - 0.02, 0.09)], None, PLASTER, pale)
        far.face([at(0, h), at(L, h), at(L, h + 0.9), at(0, h + 0.9)], piece(7, 5, 0, min(1, L / 3.2), 0.68, 0.98), FAC, tint)
    if shed:
        size = math.sqrt(abs(sum(p[i][0] * p[(i + 1) % n][1] - p[(i + 1) % n][0] * p[i][1] for i in range(n))) / 2)
        g = 1.0 + 0.7 / max(2.0, size)                                        # the roof hangs over a little
        o = [(b["x"] + (x - b["x"]) * g, b["y"] + (y - b["y"]) * g) for x, y in p]
        roofs.face([(x, y, slope(x, y) + 0.03) for x, y in o], [((x * dx + y * dy) / 4, (-x * dy + y * dx) / 4) for x, y in o], TINM, tint)
        return
    edge = tuple(0.62 * x for x in pale)
    inner = same_order(p, b["inner"])
    if inner:
        for i in range(n):
            j = (i + 1) % n
            roofs.face([(*inner[j], h), (*inner[i], h), (*inner[i], h + 0.9), (*inner[j], h + 0.9)], None, PLASTER, pale)
            roofs.face([(*p[i], h + 0.9), (*p[j], h + 0.9), (*inner[j], h + 0.9), (*inner[i], h + 0.9)], None, PLASTER, edge)
        roof = inner
    else:
        roof = p
        roofs.face([(x, y, h + 0.86) for x, y in p], [(x / 10, y / 10) for x, y in p], ROOF, (0.9, 0.9, 0.9))
        h += 0.86
    tone = r.uniform(0.68, 1.08)
    warm = r.uniform(0.0, 0.14)
    if roof is inner:
        t = (tone * (1 + warm), tone, tone * (1 - warm))
        if r.random() < 0.10:
            t = r.choice([(0.62, 0.86, 0.64), (0.98, 0.62, 0.48)])            # painted roof: green or red
        roofs.face([(x, y, h) for x, y in roof], [(x / 14, y / 14) for x, y in roof], ROOF, t)
    top_things(b, roofs, far, h, tint, pale, row if row < 4 else 1, r)


def balcony(me, at, s0, s1, z, st, tint, pale, r):
    w, out = s1 - s0, 1.05
    a, c = s0 + w * 0.10, s1 - w * 0.12
    box = lambda x0, x1, o0, o1, z0, z1, m, t: (
        me.face([at(x0, z0, o1), at(x1, z0, o1), at(x1, z1, o1), at(x0, z1, o1)], None, m, t),
        me.face([at(x0, z1, o1), at(x1, z1, o1), at(x1, z1, o0), at(x0, z1, o0)], None, m, t),
        me.face([at(x0, z0, o0), at(x1, z0, o0), at(x1, z0, o1), at(x0, z0, o1)], None, m, t),
        me.face([at(x0, z0, o0), at(x0, z0, o1), at(x0, z1, o1), at(x0, z1, o0)], None, m, t),
        me.face([at(x1, z0, o1), at(x1, z0, o0), at(x1, z1, o0), at(x1, z1, o1)], None, m, t))
    box(a, c, 0, out, z + 0.02, z + 0.20, PLASTER, pale)
    if st in ("plain", "brick"):
        for x0, x1, o0, o1 in ((a, c, out - 0.10, out), (a, a + 0.10, 0, out - 0.1), (c - 0.10, c, 0, out - 0.1)):
            box(x0, x1, o0, o1, z + 0.20, z + 1.02, PLASTER, tint)
        box(a - 0.03, c + 0.03, out - 0.13, out + 0.03, z + 1.02, z + 1.09, PLASTER, pale)
    else:
        for k in (0.24, 0.62, 1.05):
            box(a, c, out - 0.05, out - 0.01, z + k, z + k + 0.04, RAIL, (1, 1, 1))
        for x in (a, c - 0.04):
            box(x, x + 0.04, 0, out, z + 1.05, z + 1.09, RAIL, (1, 1, 1))
        n = max(5, int((c - a) / 0.16))
        for i in range(n + 1):
            x = a + (c - a - 0.025) * i / n
            me.face([at(x, z + 0.2, out - 0.03), at(x + 0.025, z + 0.2, out - 0.03), at(x + 0.025, z + 1.05, out - 0.03), at(x, z + 1.05, out - 0.03)], None, RAIL)
        for x in (a + 0.01, c - 0.01):
            for i in range(1, 6):
                o = out * i / 6
                me.face([at(x, z + 0.2, o), at(x, z + 0.2, o + 0.025), at(x, z + 1.05, o + 0.025), at(x, z + 1.05, o)], None, RAIL)
    if r.random() < 0.35:                                                     # clothes on a line
        x = a + 0.25
        while x < c - 0.5:
            q = r.uniform(0.25, 0.45)
            me.face([at(x, z + 1.95 - r.uniform(0.5, 0.8), out - 0.2), at(x + q, z + 1.95 - 0.6, out - 0.2), at(x + q, z + 1.95, out - 0.2), at(x, z + 1.95, out - 0.2)], None, PLASTER,
                    lin(r.choice(["b9382f", "e8e4d8", "2f5f8a", "d9a441", "6f8f5f", "8a4a78", "f1efe9"])))
            x += q + r.uniform(0.05, 0.2)


def top_things(b, me, far, h, tint, pale, row, r):
    """Staircase room, water tanks, solar panels, pillars for the next floor: what you see on roofs in Dhaka."""
    p = b["pts"]
    xs, ys = [q[0] for q in p], [q[1] for q in p]
    n = len(p)
    L, i = max((math.dist(p[k], p[(k + 1) % n]), k) for k in range(n))
    a = math.atan2(p[(i + 1) % n][1] - p[i][1], p[(i + 1) % n][0] - p[i][0])

    def fits(x, y, rad):
        ok = False
        for k in range(n):
            (x1, y1), (x2, y2) = p[k], p[(k + 1) % n]
            l2 = (x2 - x1) ** 2 + (y2 - y1) ** 2
            t = max(0, min(1, ((x - x1) * (x2 - x1) + (y - y1) * (y2 - y1)) / l2)) if l2 else 0
            if math.hypot(x1 + t * (x2 - x1) - x, y1 + t * (y2 - y1) - y) < rad:
                return False
            if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
                ok = not ok
        return ok

    used = []

    def spot(rad):
        for _ in range(14):
            x, y = r.uniform(min(xs), max(xs)), r.uniform(min(ys), max(ys))
            if fits(x, y, rad) and all(math.hypot(x - u, y - v) > rad + w for u, v, w in used):
                used.append((x, y, rad))
                return x, y
        return None

    if b["floors"] >= 3:
        s = spot(2.3) or spot(1.7)
        if s:
            w, l, t = (2.7, 3.6, 2.5) if used[-1][2] > 2 else (2.0, 2.4, 2.3)
            me.box((*s, h), (l, w, t), a, PLASTER, tint)
            me.box((*s, h + t), (l + 0.4, w + 0.4, 0.14), a, PLASTER, pale)
            if r.random() < 0.6:
                tank(me, s[0], s[1], h + t + 0.14, r)
    for _ in range(1 + (b["floors"] > 5) if b["floors"] >= 2 else 0):
        s = spot(0.95)
        if s and r.random() < 0.8:
            if r.random() < 0.7:
                me.box((*s, h), (1.3, 1.3, 0.55), a, PLASTER, (0.5, 0.48, 0.45))
                tank(me, s[0], s[1], h + 0.55, r)
            else:
                me.box((*s, h), (1.5, 1.9, 1.3), a, PLASTER, pale)
    if b["floors"] >= 5 and r.random() < 0.30:
        s = spot(2.0)
        if s:
            c, d = math.cos(a), math.sin(a)
            for k in range(3):
                o = (k - 1) * 1.15
                q = [(-1.6, o - 0.45, 0.35), (1.6, o - 0.45, 0.35), (1.6, o + 0.40, 0.75), (-1.6, o + 0.40, 0.75)]
                me.face([(s[0] + x * c - y * d, s[1] + x * d + y * c, h + z) for x, y, z in q], None, SOLAR)
    if b["floors"] <= 6 and r.random() < 0.22:                               # pillars with steel rods: one more floor later
        for (x, y) in p[:: max(1, n // 5)]:
            q = (x + (b["x"] - x) * 0.06, y + (b["y"] - y) * 0.06)
            me.box((*q, h), (0.3, 0.3, 1.3), a, PLASTER, (0.52, 0.50, 0.47))
            for k in (-0.1, 0.1):
                me.box((q[0] + k, q[1] + k, h + 1.3), (0.03, 0.03, 0.8), a, RAIL)
    if r.random() < 0.35:                                                    # plants in pots
        for _ in range(r.randrange(3, 9)):
            s = spot(0.35)
            if s:
                me.tube((*s, h), (*s, h + 0.35), 0.2, 0.25, 7, PLASTER, tint=lin("a8563a"))
                g = lin(r.choice(["4c7a35", "5f8f3f", "3f6a34"]))
                me.tube((*s, h + 0.35), (*s, h + 0.75), 0.32, 0.38, 7, PLASTER, tint=g)
                me.tube((*s, h + 0.75), (*s, h + 1.05), 0.38, 0.05, 7, PLASTER, tint=g)


def tank(me, x, y, z, r):
    R, H = r.choice([(0.55, 1.15), (0.62, 1.35), (0.48, 1.0)])
    m, t = (TANK, (1, 1, 1)) if r.random() < 0.78 else (PLASTER, lin("d9dfe2"))
    me.tube((x, y, z), (x, y, z + H * 0.82), R, n=12, mat=m, tint=t)
    me.tube((x, y, z + H * 0.82), (x, y, z + H), R, R * 0.38, 12, m, True, t)
    for k in (0.25, 0.55):
        me.tube((x, y, z + H * k - 0.03), (x, y, z + H * k + 0.03), R + 0.025, n=12, mat=m, tint=t)


def landmark_sign(me, b):
    """The name of the place on its widest street wall. The names are from OSM and Google Maps, the board is invented."""
    if b["lm"] not in LOOK:
        return
    p, n = b["pts"], len(b["pts"])
    best = max(range(n), key=lambda i: (b["face"][i], math.dist(p[i], p[(i + 1) % n])))
    a, c = p[best], p[(best + 1) % n]
    L = math.dist(a, c)
    w = min(L * 0.8, 9.0)
    ux, uy = (c[0] - a[0]) / L, (c[1] - a[1]) / L
    z = min(b["height"] - 0.2, 4.6 if b["floors"] > 1 else 3.0)
    at = lambda s, h, o: (a[0] + ux * s + uy * o, a[1] + uy * s - ux * o, h)
    s0, s1 = L / 2 - w / 2, L / 2 + w / 2
    q = [at(s0, z, 0.35), at(s1, z, 0.35), at(s1, z + w / 4, 0.35), at(s0, z + w / 4, 0.35)]
    me.face(q, sign_uv(LOOK[b["lm"]][2]), SIGN)
    me.face([q[3], q[2], at(s1, z + w / 4, 0), at(s0, z + w / 4, 0)], None, RAIL)
    me.face([at(s0, z, 0), at(s1, z, 0), q[1], q[0]], None, RAIL)
    me.face([q[0], q[3], at(s0, z + w / 4, 0), at(s0, z, 0)], None, RAIL)
    me.face([q[2], q[1], at(s1, z, 0), at(s1, z + w / 4, 0)], None, RAIL)


def build(d):
    mats = materials()
    x0, y0, T = d["meta"]["x0"], d["meta"]["y0"], d["meta"]["tile"]
    tiles = collections.defaultdict(list)
    for b in d["buildings"]:
        if b["lm"] in OWN:                                                    # Stage 3: these have a model of their own
            continue
        tiles[(int((b["x"] - x0) // T), int((b["y"] - y0) // T))].append(b)
    quads = collections.Counter()
    for (i, j), bs in sorted(tiles.items()):
        far, near, roofs = Mesh(*mats), Mesh(*mats), Mesh(*mats)
        for b in bs:
            building(b, far, near, roofs, random.Random(b["osm"] + "resq"))
        t = f"{i:02d}_{j:02d}"
        ids = " ".join(b["osm"] for b in bs)
        far.build(f"BLD_walls_{t}", "BUILDING_WALLS", buildings=len(bs), osm_ids=ids[:60000])
        roofs.build(f"BLD_roofs_{t}", "BUILDING_ROOFS")
        near.build(f"BLD_detail_{t}", "BUILDING_DETAIL_NEAR")
        quads.update(far=len(far.n), roofs=len(roofs.n), near=len(near.n))
    for b in d["buildings"]:
        if b["lm"] in LOOK and b["lm"] not in OWN:
            me = Mesh(*mats)
            landmark_sign(me, b)
            o = me.build("LM_sign_" + b["lm"], "IMPORTANT_LANDMARKS", osm=b["osm"], place=b["lm"])
    print("faces", dict(quads))
