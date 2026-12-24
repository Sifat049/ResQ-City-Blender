"""
Stage 2: roads. Asphalt, lane lines, zebra crossings, arrows, footpaths with kerbs, dividers, bridge railings, foot bridges.
All shapes come from data/city_layout.json.gz (OSM lines, see city_layout.py).
"""
import math

from city_kit import Mat, Mesh, plain


def materials():
    m = {}
    g = Mat("MAT_asphalt", 0.84, spec=0.4)
    c = g.tex("asphalt_col")
    c = g.mix(c, (0.44, 0.42, 0.39), g.ramp(g.noise(0.035, 5, 0.6), 0.50, 0.78))      # dust
    c = g.mix(c, (0.62, 0.62, 0.64), g.ramp(g.noise(0.11, 3), 0.55, 0.60), "MULTIPLY")  # repaired patches
    g.colour(c).normal("asphalt_nrm", 0.7)
    m["asphalt"] = g.m
    g = Mat("MAT_road_paint", 0.62, spec=0.4)
    g.colour(g.mix((0.86, 0.86, 0.83), (0.42, 0.42, 0.41), g.ramp(g.noise(1.6, 5, 0.7), 0.52, 0.72)))
    m["paint"] = g.m
    g = Mat("MAT_pavers", 0.86, spec=0.35)
    g.colour(g.tex("pavers_col")).normal("pavers_nrm", 0.8)
    m["pavers"] = g.m
    g = Mat("MAT_kerb_grey", 0.85)
    g.colour(g.mix((0.62, 0.61, 0.58), (0.42, 0.41, 0.38), g.ramp(g.noise(0.8, 4), 0.42, 0.7)))
    m["kerb"] = g.m
    g = Mat("MAT_kerb_yellow_black", 0.7)
    g.colour(g.tex("kerb_col"))
    m["kerb2"] = g.m
    g = Mat("MAT_divider_soil", 0.95, spec=0.2)
    g.colour(g.mix(g.tex("grass_col"), g.tex("soil_col"), g.ramp(g.noise(0.25, 3), 0.5, 0.62))).normal("grass_nrm", 0.7)
    m["divider"] = g.m
    m["steel"] = plain("MAT_steel_green", (0.20, 0.36, 0.30), 0.45, 0.4)
    m["concrete"] = plain("MAT_concrete", (0.64, 0.63, 0.60), 0.85)
    return m


def strip(me, a, b, w, z):
    L = math.dist(a, b)
    if L < 0.01:
        return
    nx, ny = -(b[1] - a[1]) / L * w / 2, (b[0] - a[0]) / L * w / 2
    me.face([(a[0] - nx, a[1] - ny, z), (b[0] - nx, b[1] - ny, z), (b[0] + nx, b[1] + ny, z), (a[0] + nx, a[1] + ny, z)])


def quad(me, x, y, a, u, v, lu, lv, z):
    """A small rectangle in the direction a. u, v: where it is. lu, lv: length and width."""
    c, s = math.cos(a), math.sin(a)
    me.face([(x + p * c - q * s, y + p * s + q * c, z) for p, q in ((u - lu / 2, v - lv / 2), (u + lu / 2, v - lv / 2), (u + lu / 2, v + lv / 2), (u - lu / 2, v + lv / 2))])


def markings(d, m):
    me, z = Mesh(m["paint"]), 0.055
    k = d["marks"]
    for x1, y1, x2, y2, w in k["dash"]:
        strip(me, (x1, y1), (x2, y2), w, z)
    for w, *pts in k["line"]:
        for a, b in zip(pts, pts[1:]):
            strip(me, a, b, w, z)
    for x, y, a, w in k["zebra"]:
        v = -w / 2 + 0.55
        while v < w / 2 - 0.3:
            quad(me, x, y, a, 0, v, 3.4, 0.5, z)
            v += 1.0
    for x, y, a, w in k["stop"]:
        quad(me, x, y, a, 0, 0, 0.35, w, z)
    for x, y, a in k["arrow"]:
        c, s = math.cos(a), math.sin(a)
        quad(me, x, y, a, -0.7, 0, 2.6, 0.16, z)
        me.face([(x + p * c - q * s, y + p * s + q * c, z) for p, q in ((0.5, -0.42), (1.9, 0), (0.5, 0.42))])
    me.build("ROAD_markings", "MAIN_ROADS")


def railing(me, pts, z, tall, mat, post=2.0):
    for a, b in zip(pts, pts[1:]):
        L, ang = math.dist(a, b), math.atan2(b[1] - a[1], b[0] - a[0])
        mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        za, zb = (a[2], b[2]) if len(a) > 2 else (z, z)
        for h in (0.35, 0.7, tall):
            me.tube((a[0], a[1], za + h), (b[0], b[1], zb + h), 0.035, n=5, mat=mat)
        for i in range(int(L / post) + 1):
            t = min(1, i * post / L) if L else 0
            p = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, za + (zb - za) * t)
            me.box(p, (0.07, 0.07, tall + 0.04), ang, mat)


def foot_bridges(d, m):
    """The two foot bridges over Pragati Sarani. The line and the stairs are from OSM, the height (5.8 m) is an estimate."""
    H, W = 5.8, 2.6
    for b in d["foot_bridges"]:
        me = Mesh(m["concrete"], m["steel"], plain("MAT_bridge_roof", (0.36, 0.50, 0.56), 0.5, 0.3))
        a, c = b["pts"][0], b["pts"][-1]
        L, ang = math.dist(a, c), math.atan2(c[1] - a[1], c[0] - a[0])
        mid = ((a[0] + c[0]) / 2, (a[1] + c[1]) / 2)
        n = (-math.sin(ang), math.cos(ang))
        me.box((*mid, H - 0.55), (L + W, W, 0.55), ang, 0, bottom=True)
        for s in (-1, 1):
            e = [(p[0] + n[0] * s * W / 2, p[1] + n[1] * s * W / 2) for p in (a, c)]
            railing(me, [(*p, H) for p in e], H, 1.15, 1, 2.2)
            for i in range(6):
                t = i / 5
                me.box((e[0][0] + (e[1][0] - e[0][0]) * t, e[0][1] + (e[1][1] - e[0][1]) * t, H), (0.10, 0.10, 2.6), ang, 1)
        me.box((*mid, H + 2.6), (L + 1.5, W + 0.7, 0.10), ang, 2, bottom=True)
        for t in (0.0, 0.5, 1.0):
            me.box((a[0] + (c[0] - a[0]) * t, a[1] + (c[1] - a[1]) * t, 0), (0.7, 1.5, H - 0.55), ang, 0)
        for st in d["steps"]:
            p, q = st["pts"][0], st["pts"][-1]
            if min(math.dist(p, a), math.dist(p, c)) > 1:
                p, q = q, p
            if min(math.dist(p, a), math.dist(p, c)) > 1:
                continue
            L2, an = math.dist(p, q), math.atan2(q[1] - p[1], q[0] - p[0])
            k = 32
            for i in range(k):
                t = (i + 0.5) / k
                top = H * (1 - i / k)
                me.box((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t, max(0, top - 0.42)), (L2 / k + 0.02, 2.0, min(0.42, top)), an, 0)
            for s in (-1, 1):
                o = (-math.sin(an) * s, math.cos(an) * s)
                railing(me, [(p[0] + o[0], p[1] + o[1], H), (q[0] + o[0], q[1] + o[1], 0)], 0, 1.0, 1, 1.6)
        me.build(f"FOOT_BRIDGE_osm_{b['osm']}", "STREET_ASSETS", osm=str(b["osm"]), height_from="estimated")


def build(d):
    m = materials()
    main = lambda t: "MAIN_ROADS"
    for t, g in d["layers"]["asphalt"].items():
        me = Mesh(m["asphalt"])
        me.flat(g["v"], g["f"], 0.03, 8)
        me.build(f"ROAD_asphalt_{t}", "MAIN_ROADS" if t in d["main_tiles"] else "SECONDARY_ROADS")
    markings(d, m)
    for t, g in d["layers"]["walk"].items():
        me = Mesh(m["pavers"])
        me.flat(g["v"], g["f"], 0.17, 4)
        me.build(f"SIDEWALK_{t}", "SIDEWALKS")
    me = Mesh(m["kerb"])
    for r in d["curb_walk"]:
        me.wall(r, -0.05, 0.175, 0, 2.0, inward=0.16)
    me.build("SIDEWALK_kerbs", "SIDEWALKS")
    for t, g in d["layers"]["median"].items():
        me = Mesh(m["divider"])
        me.flat(g["v"], g["f"], 0.26, 8)
        me.build(f"DIVIDER_{t}", "MAIN_ROADS")
    me = Mesh(m["kerb2"])
    for r in d["curb_median"]:
        me.wall(r, -0.05, 0.28, 0, 2.0, inward=0.18)
    me.build("DIVIDER_kerbs", "MAIN_ROADS")
    me = Mesh(m["concrete"], m["kerb2"])
    for l in d["barrier"]:                                                         # concrete wall where there is no room for a divider
        for a, b in zip(l, l[1:]):
            L, ang = math.dist(a, b), math.atan2(b[1] - a[1], b[0] - a[0])
            me.box(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, 0), (L, 0.46, 0.24), ang, 1, uv=0.5)
            me.box(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, 0.24), (L, 0.24, 0.60), ang, 0)
    me.build("DIVIDER_concrete_wall", "MAIN_ROADS")
    me = Mesh(m["concrete"], m["steel"])
    for l in d["rails"]:
        for a, b in zip(l, l[1:]):
            me.box(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, 0.0), (math.dist(a, b), 0.3, 0.6), math.atan2(b[1] - a[1], b[0] - a[0]), 0)
        railing(me, l, 0.6, 0.75, 1, 2.5)
    me.build("BRIDGE_railings", "MAIN_ROADS")
    foot_bridges(d, m)
