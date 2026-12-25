"""
Stage 2, step 1: works out the exact plan of the city on paper (2D). No Blender here.

    pip install numpy shapely
    python city_layout.py            reads data/city_geo.json and the OSM file, writes data/city_layout.json.gz

The Blender scripts only read data/city_layout.json.gz, so Blender itself does not need shapely.

Rules
  - The middle line of every road is the OSM line. It is never moved.
  - Wide roads keep their width. Small streets become as narrow as the real gap between the buildings.
  - A building outline is only changed where it would stand ON a road. How many: see "report".
  - Trees, lamps, poles, benches and vehicles are decoration. Only the 14 trees of OSM are real positions.
"""
import collections
import gzip
import json
import math
import os
import random
import sys

import numpy as np
from shapely import affinity, constrained_delaunay_triangles, set_precision
from shapely.geometry import LineString, MultiPoint, Point, Polygon, box
from shapely.ops import unary_union
from shapely.strtree import STRtree

sys.dont_write_bytecode = True
import geographic_data as geo                                                      # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
GEO_FILE = os.path.join(HERE, "data", "city_geo.json")
OUT_FILE = os.path.join(HERE, "data", "city_layout.json.gz")
TILE = 250.0                                                                       # the city is cut into squares (m)

MAIN = ("primary", "primary_link", "secondary", "secondary_link", "tertiary")
NARROWEST = 2.6                                                                    # the narrowest street (m)
FLOOR = geo.FLOOR_HEIGHT

# Buildings with their own 3D model. x, y, turn: the middle and the compass direction of the front.
#   uiu:    fitted to the OSM outline. The front with the stairs and the canopy looks south, to UIU Entrance Road, the two open courts
#           with the big sign look north to the playing field (aerial picture on united.com.bd, photo on uiu.ac.bd). Until 2026-12-25 it was turned 90 degrees wrong.
#    umch: fitted to the round roof on the satellite picture, front to the south.
#   z: how high the model stands. The paving of the UIU model is 0.5 m above its zero, so it goes down until its paving is level with the street
#   masjid: as in the game (fits the OSM outline).  size: half width, half depth of the model
MODELS = dict(
    uiu=dict(x=1066.8, y=-154.5, turn=164, z=-0.44, half=(48, 53), osm="w499850413"),
    umch=dict(x=745.4, y=-121.6, turn=170, half=(44, 36), osm=None, z=0.06),
    masjid=dict(x=893.2, y=44.8, turn=186, half=(36, 32), osm="w1221677696", z=0.06))

# Outlines that are missing on OSM, drawn by eye from the satellite picture (about 5 m exact)
#   unimart: the Google Maps pin of "Unimart Metro" and the photos there show the hall with the curved green roof between the two lanes west of
#   UIU Road. OSM has the name "Unimart HQ" on a shed 40 m farther south (w499850429); that one is an ordinary tin hall here.
ADDED = [dict(id="baridhara_fire", x=-1560.0, y=-123.0, turn=10, size=(28, 18), floors=3, type="fire_station", use="amenity=fire_station", name="Baridhara Fire Station"),
         dict(id="unimart", x=968.0, y=-191.5, turn=10.3, size=(28, 26), floors=2, type="retail", use="shop=supermarket", name="Unimart Metro")]
NOT_THE_PLACE = {"w499850429"}                                                     # the name on OSM is on the wrong building
UNDER_UIU = {975924212, 975924213, 975924214, 975924215, 975924216, 931539456}     # service lanes of the campus: the ground of the UIU model has its own paving there
# Low halls with tin roofs next to UIU Road, seen on the satellite picture. Without this they would become houses with many floors
LOW_ZONE = box(895, -300, 1040, -60)
CANAL_WIDTH = {499850432: 20.0}                                                    # by eye from the satellite picture

rnd = random.Random(7)


def polys(g):
    if g.is_empty:
        return []
    return [p for p in getattr(g, "geoms", [g]) if p.geom_type == "Polygon" and p.area > 0.05]


def lines(g):
    if g.is_empty:
        return []
    return [p for p in getattr(g, "geoms", [g]) if p.geom_type == "LineString" and p.length > 0.05]


def clean(g, r=0.15):
    """Takes away thin splinters."""
    return g.buffer(-r, join_style=2).buffer(r, join_style=2).intersection(g)


def ring_out(p, nd=2):
    return [[round(x, nd), round(y, nd)] for x, y in list(p.coords)[:-1]]


def placed(half, x, y, turn, grow=0.0):
    a, b = half[0] + grow, half[1] + grow
    return affinity.translate(affinity.rotate(box(-a, -b, a, b), -turn, origin=(0, 0)), x, y)


# ------------------------------------------------------------------ roads

def street_shape(line, trees, blds, widest):
    """The surface of a small street: every 3 m the width is measured between the buildings."""
    n = max(2, int(line.length / 3) + 1)
    at = [line.interpolate(i / (n - 1), normalized=True) for i in range(n)]
    r = np.empty(n)
    for i, p in enumerate(at):
        near = [blds[k].distance(p) for k in trees.query(p.buffer(widest))]
        near = [d for d in near if d > 0.05]                                       # 0: OSM draws the building over the line
        r[i] = min(widest, max(NARROWEST / 2, (min(near) if near else widest + 1) - 0.35))
    k = min(5, n)
    pad = np.pad(r, 2, mode="edge")
    low = np.array([pad[i:i + 5].min() for i in range(n)])
    low = np.convolve(np.pad(low, k // 2, mode="edge"), np.ones(k) / k, mode="same")[k // 2:k // 2 + n]
    low = np.maximum(np.minimum(low, r + 0.3), NARROWEST / 2)
    dots = [p.buffer(w, quad_segs=4) for p, w in zip(at, low)]
    return unary_union([MultiPoint(list(a.exterior.coords) + list(b.exterior.coords)).convex_hull for a, b in zip(dots, dots[1:])]), low


def campus_of(d, roads, water, bank):
    """The land of UIU with its fence and two gates. The land is an area on OSM; the main gate is where Street View shows it (north side of UIU Entrance Road)."""
    land = next(Polygon(a["pts"]).buffer(0) for a in d["areas"] if a["kind"] == "amenity=university" and "United International" in (a.get("name") or ""))
    land = max(polys(land.difference(unary_union([roads.buffer(0.7), water.buffer(0.5), bank])).buffer(-0.6).buffer(0.6)), key=lambda p: p.area).simplify(0.5)
    ring, gates, cut = LineString(land.exterior.coords), [], []
    for name, at, width in (("main", (1050.5, -218.0), 13.0), ("west", (1003.0, -122.0), 6.0)):
        s = ring.project(Point(at))
        a, b, c = ring.interpolate(max(0, s - 1.5)), ring.interpolate(s), ring.interpolate(min(ring.length, s + 1.5))
        t = math.atan2(c.y - a.y, c.x - a.x)
        out = (math.sin(t), -math.cos(t))                                          # out of the campus, to the road
        if land.contains(Point(b.x + out[0], b.y + out[1])):
            t, out = t + math.pi, (-out[0], -out[1])
        p, q = (b.x - math.cos(t) * width / 2, b.y - math.sin(t) * width / 2), (b.x + math.cos(t) * width / 2, b.y + math.sin(t) * width / 2)
        apron = Polygon([(p[0] - out[0] * 6, p[1] - out[1] * 6), (q[0] - out[0] * 6, q[1] - out[1] * 6), (q[0] + out[0] * 7, q[1] + out[1] * 7), (p[0] + out[0] * 7, p[1] + out[1] * 7)])
        gates.append(dict(name=name, x=round(b.x, 2), y=round(b.y, 2), turn=round(t, 4), width=width, apron=apron))
        cut.append(b.buffer(width / 2))
    return land, lines(ring.difference(unary_union(cut))), gates


def main():
    d = json.load(open(GEO_FILE, encoding="utf-8"))
    nodes, node_tags, ways, rels = geo.read_osm()
    frame = box(geo.X0, geo.Y0, geo.X1, geo.Y1)
    old = {}                                                                       # floors that the game already uses
    report = collections.OrderedDict()

    # ---------------- buildings: outlines
    models = {k: placed(m["half"], m["x"], m["y"], m["turn"]) for k, m in MODELS.items()}
    blds, info, replaced = [], [], []
    for b in d["buildings"]:
        p = Polygon(b["pts"]).buffer(0)
        hit = next((k for k, m in models.items() if b["osm"] == MODELS[k]["osm"] or p.intersection(m).area > 0.25 * p.area), None)
        if hit:
            replaced.append([b["osm"], hit])
            continue
        blds.append(p)
        info.append(dict(osm=b["osm"], type=b["type"], use=b["use"], name=b["name"], floors=b["floors"], area=b["area"]))
    d["roads"] = [r for r in d["roads"] if r["osm"] not in UNDER_UIU]
    for a in ADDED:
        w, h = a["size"]
        p = affinity.translate(affinity.rotate(box(-w / 2, -h / 2, w / 2, h / 2), a["turn"], origin=(0, 0)), a["x"], a["y"])
        blds.append(p)
        info.append(dict(osm="by eye", type=a["type"], use=a["use"], name=a["name"], floors=a["floors"], area=p.area, lm=a["id"]))
    report["osm_buildings"] = len(d["buildings"])
    report["replaced_by_models"] = replaced

    # ---------------- roads: surfaces
    tree = STRtree(blds)
    big, small, measured, squeezed, total = [], [], [], 0.0, 0.0
    for r in d["roads"]:
        ln = LineString(r["pts"])
        if r["cls"] in ("footway", "path", "steps", "pedestrian"):
            continue
        if r["cls"] in MAIN:
            big.append((r, ln, ln.buffer(r["width"] / 2, cap_style=2 if r["cls"] == "primary" else 1, quad_segs=6)))
        else:
            s, w = street_shape(ln, tree, blds, r["width"] / 2)
            small.append((r, ln, s, w))
            total += ln.length
            squeezed += ln.length * float((w < r["width"] / 2 - 0.25).mean())
            measured += list(w * 2)
    ends = collections.defaultdict(list)                                           # directions of the wide roads at every point
    for r, ln, _ in big:
        if r["cls"] in ("primary", "secondary"):
            c = list(ln.coords)
            for k, n in enumerate(r["nodes"]):
                for a, b in zip(c[max(0, k - 1):k + 1], c[max(0, k - 1) + 1:k + 2]):
                    ends[n].append(math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])) % 180)
    where = {n: p for r, _, _ in big for n, p in zip(r["nodes"], r["pts"])}
    turn = lambda a, b: min(abs(a - b), 180 - abs(a - b))
    cross = [where[n] for n, a in ends.items() if n and any(turn(x, y) > 40 for x in a for y in a)]
    crossing = unary_union([Point(p).buffer(13) for p in cross]) if cross else Polygon()
    primary = unary_union([s.buffer(0.02) for r, _, s in big if r["cls"].startswith("primary")])
    second = unary_union([s for r, _, s in big if not r["cls"].startswith("primary")])
    streets = unary_union([s for _, _, s, _ in small])
    closed = lambda g, k: g.buffer(k, quad_segs=4).buffer(-k, quad_segs=4)
    hard = unary_union([primary, second, streets])
    median = unary_union([p for g in (primary, second) for p in polys(clean(closed(g, 3.6).difference(hard), 0.35)) if p.area > 14 and p.length > 24])
    asphalt = closed(unary_union([primary, second, streets]), 2.2).union(closed(unary_union([primary, second]), 4.5)).difference(median)
    asphalt = asphalt.intersection(frame)
    report["small_streets_km"] = round(total / 1000, 1)
    report["small_streets_narrowed_km"] = round(squeezed / 1000, 1)
    report["small_street_width_m"] = dict(min=round(min(measured), 1), median=round(float(np.median(measured)), 1), max=round(max(measured), 1))

    # ---------------- buildings: take away what stands on a road
    must = unary_union([primary, second, streets]).buffer(0.15)
    touch, gone, out = 0, [], []
    parts = polys(must)
    mt = STRtree(parts)
    for p, i in zip(blds, info):
        cut = p
        for k in mt.query(p):
            cut = cut.difference(parts[k])
        lost = 1 - cut.area / p.area
        touch += lost > 0.02
        cut = max(polys(clean(cut, 0.4)), key=lambda q: q.area, default=None)
        if cut is None or cut.area < 9 or lost > 0.8:
            gone.append(i["osm"])
            continue
        out.append((cut.simplify(0.12), dict(i, trimmed=round(lost, 2))))
    done = []
    for p, i in sorted(out, key=lambda q: -q[0].area):                             # two outlines on top of each other
        t = [q for q, _ in done if q.intersects(p) and q.intersection(p).area > 0.3]
        for q in t:
            p = p.difference(q.buffer(0.02))
        p = max(polys(clean(p, 0.3)), key=lambda q: q.area, default=None)
        if p is None or p.area < 9:
            gone.append(i["osm"])
            continue
        done.append((p, i))
    report["buildings_trimmed_at_a_road"] = touch
    report["buildings_left_out"] = gone
    blds = [p for p, _ in done]
    info = [i for _, i in done]
    tree = STRtree(blds)
    houses = unary_union(blds)
    solid = unary_union([houses] + list(models.values()))
    asphalt = asphalt.difference(houses.buffer(0.05))

    # ---------------- water, footpaths, ground
    water = [Polygon(a["pts"]).buffer(0) for a in d["areas"] if "natural=water" in a["kind"]]
    for i, (t, refs) in ways.items():
        if "waterway" in t and t.get("layer") != "-1":
            ln = LineString([nodes[r] for r in refs if r in nodes])
            w = geo.number(t.get("width")) or CANAL_WIDTH.get(i) or (10.0 if t["waterway"] == "canal" else 4.0)
            water.append(ln.buffer(w / 2, quad_segs=4))
    water = unary_union(water).intersection(frame)
    walk = unary_union([primary, median]).buffer(2.6, quad_segs=4).union(second.buffer(2.0, quad_segs=4))
    wide = unary_union([LineString(r["pts"]).buffer(r["width"] / 2 + 1.3, quad_segs=3) for r, _, _, w in small if np.median(w) * 2 > r["width"] - 0.7 and r["cls"] == "residential"])
    walk = unary_union([walk, wide]).difference(asphalt).difference(median).difference(solid.buffer(0.03)).intersection(frame)
    walk = unary_union([p for p in polys(clean(walk, 0.3)) if p.area > 3])
    paths = unary_union([LineString(r["pts"]).buffer(r["width"] / 2) for r in d["roads"] if r["cls"] in ("footway", "path", "pedestrian", "steps") and not r["bridge"]])
    paths = clean(paths.difference(unary_union([asphalt, walk, median, solid])).intersection(frame), 0.2)
    road_all = unary_union([asphalt, walk, median, paths])
    water = clean(water.difference(road_all.buffer(2.0)).difference(solid.buffer(2.0)), 1.0)
    bank = water.buffer(2.0, quad_segs=3).difference(water).difference(unary_union([road_all, houses])).intersection(frame)
    parking = unary_union([Polygon(a["pts"]).buffer(0) for a in d["areas"] if a["kind"] == "amenity=parking"]).difference(unary_union([road_all, solid, water, bank])).intersection(frame)
    # for the moving city of the website: where cars can drive, and rings on which people walk (half a metre inside the footpath, or along the edge of a small street)
    streets_ = [dict(cls=r["cls"], half=r["width"] / 2, oneway=r["oneway"], nodes=r["nodes"], pts=[[round(x, 2), round(y, 2)] for x, y in r["pts"]]) for r, _, _ in big]
    streets_ += [dict(cls=r["cls"], half=round(float(np.percentile(w, 15)), 2), oneway=r["oneway"], nodes=r["nodes"], pts=[[round(x, 2), round(y, 2)] for x, y in r["pts"]]) for r, _, _, w in small if np.percentile(w, 15) > 2.45 and np.min(w) > 1.9]
    rings = [q for p in polys(walk) for q in polys(p.buffer(-0.5, join_style=2))]
    rings = [(q, 1) for p in rings for q in [p.exterior, *p.interiors] if q.length > 60]
    for r, ln, _, w in small:
        if ln.length > 45 and np.median(w) > 1.5 and r["cls"] != "service":
            q = ln.buffer(max(0.45, float(np.percentile(w, 10)) - 0.5), quad_segs=2)
            if q.geom_type == "Polygon":
                rings.append((q.exterior, 0))
    strolls = [[k] + [round(v, 1) for c in LineString(q.coords).simplify(0.12).coords[:-1] for v in c] for q, k in rings]
    fore = unary_union([placed(MODELS["uiu"]["half"], MODELS["uiu"]["x"], MODELS["uiu"]["y"], MODELS["uiu"]["turn"], 9),
                        placed(MODELS["umch"]["half"], MODELS["umch"]["x"], MODELS["umch"]["y"], MODELS["umch"]["turn"], 9),
                        placed(MODELS["masjid"]["half"], MODELS["masjid"]["x"], MODELS["masjid"]["y"], MODELS["masjid"]["turn"], 8)])
    campus, fence, gates = campus_of(d, road_all, water, bank)
    yard = placed((14, 13), ADDED[1]["x"], ADDED[1]["y"], -ADDED[1]["turn"], 6)
    fore = unary_union([fore, yard, campus.intersection(models["uiu"].buffer(17))] + [g["apron"] for g in gates])
    fore = fore.difference(unary_union([road_all, houses, water, bank, parking])).intersection(frame)
    used = unary_union([road_all, water, bank, parking, fore])
    lawn_tags = ("leisure=park", "leisure=pitch", "leisure=playground", "leisure=garden", "leisure=golf_course", "landuse=recreation_ground")
    lawn = unary_union([Polygon(a["pts"]).buffer(0) for a in d["areas"] if a["kind"] in lawn_tags]).difference(used).difference(solid).intersection(frame)
    town = closed(unary_union([p.buffer(6, quad_segs=2) for p in blds]), 3).buffer(-3.2).simplify(0.4)
    town = clean(town.difference(unary_union([used, lawn])).intersection(frame), 0.3)
    field = clean(frame.difference(unary_union([used, lawn, town])), 0.05)

    # ---------------- lines on the road
    marks = dict(line=[], dash=[], stop=[], zebra=[], arrow=[])
    side_mouths = unary_union([s.buffer(0.8) for _, _, s, _ in small] + [s.buffer(0.5) for r, _, s in big if r["cls"].endswith("link") or r["cls"] == "tertiary"])
    for r, ln, _ in big:
        w = r["width"]
        if r["cls"] == "primary" or r["cls"] == "secondary":
            n = 3 if r["cls"] == "primary" else 2
            for k in range(1, n):
                for g in lines(ln.offset_curve(-w / 2 + k * w / n).difference(crossing)):
                    s = 2.0
                    while s + 3 < g.length:
                        a, b = g.interpolate(s), g.interpolate(s + 3)
                        marks["dash"].append([a.x, a.y, b.x, b.y, 0.15])
                        s += 7.5
            for e in (-w / 2 + 0.35, w / 2 - 0.35):
                for g in lines(ln.offset_curve(e).difference(crossing).difference(side_mouths)):
                    marks["line"].append([0.14] + [list(q) for q in g.simplify(0.05).coords])
        elif r["cls"] == "tertiary":
            for e in (-w / 2 + 0.3, w / 2 - 0.3):
                for g in lines(ln.offset_curve(e).difference(unary_union([s for _, _, s, _ in small])).difference(primary.buffer(2))):
                    marks["line"].append([0.12] + [list(q) for q in g.simplify(0.05).coords])
    done_z = []
    for p in cross:                                                                # zebra and stop line in front of the big junctions
        for r, ln, _ in big:
            if r["cls"] not in ("primary", "secondary"):
                continue
            for g in lines(ln.intersection(Point(p).buffer(21).boundary.buffer(0.3))):
                c = g.centroid
                k = ln.project(c)
                a, b = ln.interpolate(max(0, k - 1)), ln.interpolate(min(ln.length, k + 1))
                ang = math.atan2(b.y - a.y, b.x - a.x)
                if any(math.hypot(c.x - x, c.y - y) < 11 for x, y in done_z) or Point(c).within(crossing) or any(math.hypot(c.x - q[0], c.y - q[1]) < 17 for q in cross):
                    continue
                done_z.append((c.x, c.y))
                marks["zebra"].append([c.x, c.y, ang, r["width"]])
                if r["oneway"]:
                    to = 1 if math.hypot(b.x - p[0], b.y - p[1]) < math.hypot(a.x - p[0], a.y - p[1]) else -1
                    if to * r["oneway"] > 0:                                       # vehicles come to the junction here
                        marks["stop"].append([c.x - to * 3.4 * math.cos(ang), c.y - to * 3.4 * math.sin(ang), ang, r["width"] - 0.8])
                        for q in (-1, 0, 1):
                            o = q * r["width"] / 3
                            for back in (14, 34):
                                marks["arrow"].append([c.x - to * back * math.cos(ang) - o * math.sin(ang), c.y - to * back * math.sin(ang) + o * math.cos(ang), ang if to > 0 else ang + math.pi])
    barrier = []                                                                   # the two directions are too close for a divider: a concrete wall
    for r, ln, _ in big:
        if r["cls"] != "primary" or not r["oneway"]:
            continue
        c = ln.coords
        head = math.atan2(c[-1][1] - c[0][1], c[-1][0] - c[0][0])
        if not -0.8 < head < 2.3:                                                  # one of the two directions is enough
            continue
        other = unary_union([s for q, _, s in big if q["cls"] == "primary" and q["oneway"] and math.cos(math.atan2(q["pts"][-1][1] - q["pts"][0][1], q["pts"][-1][0] - q["pts"][0][0]) - head) < -0.7])
        links = unary_union([s.buffer(1.5) for q, _, s in big if q["cls"].endswith("link") or not q["oneway"]] + [s for _, _, s, _ in small])
        for g in lines(ln.offset_curve(-r["width"] / 2 * r["oneway"]).intersection(other.buffer(2.2)).difference(median.buffer(2.0)).difference(crossing).difference(links)):
            if g.length > 6:
                barrier.append([[round(x, 2), round(y, 2)] for x, y in g.simplify(0.1).coords])
    marks["arrow"] = [m for m in marks["arrow"] if primary.contains(Point(m[0], m[1]))]
    for p in d["points"]:
        if p["kind"] == "highway=crossing":
            r, ln, _ = min(big, key=lambda q: q[1].distance(Point(p["x"], p["y"])))
            if ln.distance(Point(p["x"], p["y"])) < 6:
                k = ln.project(Point(p["x"], p["y"]))
                a, b = ln.interpolate(max(0, k - 1)), ln.interpolate(k + 1)
                marks["zebra"].append([p["x"], p["y"], math.atan2(b.y - a.y, b.x - a.x), r["width"]])

    # ---------------- which walls look at a street, how high is the building
    try:
        old = {tuple(k): v for k, v in json.load(open(os.path.join(HERE, "data", "game_floors.json")))}
    except FileNotFoundError:
        pass
    keys = np.array(list(old)) if old else np.zeros((0, 2))
    route = LineString(d["routes"]["notun_bazar_to_uiu"]["pts"])
    marks_near = unary_union([route.buffer(75), Point(-1560, -160).buffer(230), Point(1000, -120).buffer(260)])
    lm_by_osm = {m["osm"]: m for m in d["landmarks"] if m["place_from"] == "osm building outline" and m["osm"] not in NOT_THE_PLACE}
    street_lines = [ln for _, ln, _ in big] + [ln for _, ln, _, _ in small]
    street_half = [r["width"] / 2 for r, _, _ in big] + [r["width"] / 2 for r, _, _, _ in small]
    street_main = [r["cls"] in ("primary", "secondary") for r, _, _ in big] + [False] * len(small)
    st = STRtree(street_lines)
    B, how = [], collections.Counter()
    for n, (p, i) in enumerate(zip(blds, info)):
        p = p if p.exterior.is_ccw else Polygon(list(p.exterior.coords)[::-1])
        c = p.centroid
        lm = lm_by_osm.get(i["osm"])
        fl, src = i["floors"], "osm"
        if i.get("lm"):
            src = "by eye"
        if not fl and len(keys):
            q = np.hypot(keys[:, 0] - Polygon(p).centroid.x, keys[:, 1] - c.y)
            if q.min() < 6:
                fl, src = old[tuple(keys[q.argmin()])], "estimated (as in the game)"
        if not fl:
            fl, src = max(1, min(9, round(1.2 + math.sqrt(p.area) / 2.6 + rnd.uniform(-1, 1)))), "estimated (from the size)"
        if not i["floors"] and LOW_ZONE.contains(c):
            fl, src = 1 if p.area < 500 else 2, "by eye (tin roof on the satellite picture)"
        how[src] += 1
        inner = p.buffer(-0.18, join_style=2)
        inner = ring_out(inner.exterior) if inner.geom_type == "Polygon" and not inner.is_empty and len(inner.interiors) == 0 else None
        co = list(p.exterior.coords)
        face = []
        for (x1, y1), (x2, y2) in zip(co, co[1:]):
            L = math.hypot(x2 - x1, y2 - y1)
            if L < 0.3:
                face.append(0)
                continue
            mx, my, nx, ny = (x1 + x2) / 2, (y1 + y2) / 2, (y2 - y1) / L, -(x2 - x1) / L
            ray = LineString([(mx + nx * 0.1, my + ny * 0.1), (mx + nx * 1.1, my + ny * 1.1)])
            shut = any(blds[k].intersects(ray) for k in tree.query(ray) if k != n)
            k = 0
            if not shut:
                k = 1                                                              # free wall
                look = LineString([(mx, my), (mx + nx * 14, my + ny * 14)])
                for s in st.query(look):
                    if street_lines[s].intersects(look):
                        gap = math.dist((mx, my), street_lines[s].intersection(look).centroid.coords[0]) - street_half[s]
                        if gap < 7 and not any(blds[q].intersects(look) and blds[q].distance(Point(mx, my)) < gap for q in tree.query(look) if q != n):
                            k = max(k, 3 if street_main[s] else 2)                 # 2: at a street, 3: at a main road
            face.append(k)
        kind = "house"
        if lm or i.get("lm"):
            kind = "landmark"
        elif any(s in i["use"] + i["type"] for s in ("office", "government", "school", "hospital", "university", "worship", "educational")):
            kind = "institution"
        elif 3 in face:
            kind = "shop"
        elif fl <= 1 and p.area < 260 or src.startswith("by eye (tin"):
            kind = "shed"
        B.append(dict(osm=i["osm"], name="" if i["osm"] in NOT_THE_PLACE else i["name"], use=i["use"], lm=(lm or {}).get("id") or i.get("lm", ""), kind=kind, tin=int(src.startswith("by eye (tin")), floors=int(fl), height=round(fl * FLOOR, 2), height_from=src,
                      near=int(marks_near.intersects(p)), pts=ring_out(p.exterior), inner=inner, face=face, trimmed=i["trimmed"], x=round(c.x, 1), y=round(c.y, 1)))
    report["heights"] = dict(how)
    report["kinds"] = dict(collections.Counter(b["kind"] for b in B))
    report["buildings_in_the_scene"] = len(B)
    report["buildings_with_detail"] = sum(b["near"] for b in B)

    # ---------------- decoration
    put = collections.defaultdict(list)
    keep = unary_union([asphalt, solid.buffer(1.4), water.buffer(0.5), yard] + [ln.buffer(0.7) for ln in fence] + [g["apron"].buffer(1.5) for g in gates])
    keep_parts = polys(keep)
    kt = STRtree(keep_parts)
    free = lambda x, y, r=0.0: not any(keep_parts[k].distance(Point(x, y)) <= r for k in kt.query(Point(x, y).buffer(r + 0.01)))
    inside = lambda g: (lambda ps, t: lambda x, y: any(ps[k].contains(Point(x, y)) for k in t.query(Point(x, y))))(polys(g), STRtree(polys(g)))
    in_median, in_walk, in_field, in_lawn, in_town = map(inside, (median, walk, field, lawn, town))
    grid = {}

    def spaced(x, y, r, what):
        key = lambda a, b: (what, int(a // r), int(b // r))
        for a in (-r, 0, r):
            for b in (-r, 0, r):
                for q in grid.get(key(x + a, y + b), []):
                    if math.hypot(q[0] - x, q[1] - y) < r:
                        return False
        grid.setdefault(key(x, y), []).append((x, y))
        return True

    def along(ln, step, off, start=0.0):
        s = start
        while s < ln.length:
            a, b = ln.interpolate(max(0, s - 0.5)), ln.interpolate(min(ln.length, s + 0.5))
            q, t = ln.interpolate(s), math.atan2(b.y - a.y, b.x - a.x)
            yield q.x - off * math.sin(t), q.y + off * math.cos(t), t
            s += step

    for r, ln, _ in big:
        if r["cls"] in ("primary", "secondary") and r["oneway"]:
            t0 = 0 if r["oneway"] > 0 else math.pi
            for side in (-1, 1):                                                   # the divider can be on the right (we drive on the left)
                off = side * (r["width"] / 2 + 1.55)
                for x, y, t in along(ln, 30, off, 9):
                    if in_median(x, y) and free(x, y, 0.35) and spaced(x, y, 17, "lamp"):
                        put["lamp2"].append([x, y, t])
                for x, y, t in along(ln, 15, off, 1.5):
                    if in_median(x, y) and free(x, y, 0.75) and spaced(x, y, 6.5, "lamp"):
                        put["divider_tree"].append([x, y, rnd.random() * 6.28])
                for x, y, t in along(ln, 6, off, 3):
                    if in_median(x, y) and free(x, y, 0.4) and spaced(x, y, 5.2, "mid"):
                        put["divider_plant"].append([x, y, rnd.random() * 6.28])
        side = r["width"] / 2 + (1.5 if r["cls"] == "primary" else 1.2)
        for sgn in (-1, 1):
            for x, y, t in along(ln, 11, sgn * side, 5 + rnd.random() * 5):
                if in_walk(x, y) and free(x, y, 0.5) and rnd.random() < 0.88 and spaced(x, y, 8, "tree"):
                    put["street_tree"].append([x, y, rnd.random() * 6.28])
            for x, y, t in along(ln, 34, sgn * (side + 0.3), 12):
                if in_walk(x, y) and free(x, y, 0.2) and spaced(x, y, 24, "pole"):
                    put["pole"].append([x, y, t])
            if r["cls"] in ("tertiary", "secondary"):
                for x, y, t in along(ln, 28, sgn * (r["width"] / 2 + 0.6), 7):
                    if in_walk(x, y) and free(x, y, 0.1) and spaced(x, y, 19, "lamp"):
                        put["lamp1"].append([x, y, t + (math.pi if sgn > 0 else 0)])
    for r, ln, _, w in small:
        for x, y, t in along(ln, 30, float(np.median(w)) + 0.35, 8):
            if free(x, y, 0.0) and spaced(x, y, 22, "pole"):
                put["pole"].append([x, y, t])
        for sgn in (-1, 1):
            for x, y, t in along(ln, 13, sgn * (r["width"] / 2 + 1.6), rnd.random() * 9):
                if free(x, y, 0.8) and rnd.random() < 0.5 and spaced(x, y, 8, "tree"):
                    put["street_tree"].append([x, y, rnd.random() * 6.28])
    for p in d["points"]:
        if p["kind"] == "natural=tree":
            put["osm_tree"].append([p["x"], p["y"], 0])
        elif p["kind"] == "highway=traffic_signals":
            put["osm_signal"].append([p["x"], p["y"], 0])
        elif p["kind"] == "highway=bus_stop":
            put["osm_bus_stop"].append([p["x"], p["y"], 0])
    waves = [(rnd.uniform(0.008, 0.03), rnd.uniform(0.008, 0.03), rnd.uniform(0, 6.28)) for _ in range(7)]
    dense = lambda x, y: sum(math.sin(a * x + b * y + c) for a, b, c in waves) / 7
    for _ in range(120000):
        x, y = rnd.uniform(geo.X0, geo.X1), rnd.uniform(geo.Y0, geo.Y1)
        if in_field(x, y):
            v = dense(x, y)
            if v > 0.06 and rnd.random() < min(1, (v - 0.06) * 4) and free(x, y, 1.8) and not any(Point(x, y).within(m.buffer(12)) for m in models.values()) and spaced(x, y, 6.5, "tree"):
                put["field_tree"].append([x, y, rnd.random() * 6.28])
            elif rnd.random() < 0.06 and free(x, y, 0.6) and spaced(x, y, 4, "bush"):
                put["bush"].append([x, y, rnd.random() * 6.28])
        elif in_town(x, y):
            if free(x, y, 1.1) and rnd.random() < 0.35 and spaced(x, y, 8, "tree"):
                put["yard_tree"].append([x, y, rnd.random() * 6.28])
        elif in_lawn(x, y):
            e = min(p.exterior.distance(Point(x, y)) for p in polys(lawn))
            if e < 5 and rnd.random() < 0.7 and free(x, y, 1.0) and spaced(x, y, 9, "tree"):
                put["park_tree"].append([x, y, rnd.random() * 6.28])

    # vehicles: we drive on the left. x, y, direction, kind
    fast = ["sedan"] * 5 + ["hatch"] * 3 + ["micro"] * 3 + ["suv"] * 3 + ["cng"] * 5 + ["bus"] * 3
    slow = ["rickshaw"] * 6 + ["auto"] * 4 + ["cng"] * 2 + ["sedan"] * 2 + ["hatch"]
    long = dict(bus=12.5, micro=6.5, suv=6.4, sedan=6.3, hatch=5.8, cng=4.4, auto=4.4, rickshaw=4.2)
    for r, ln, _ in big:
        n = {"primary": 3, "secondary": 2}.get(r["cls"], 1)
        w = r["width"] / (n if r["oneway"] else 2)
        ways_ = [(1 if r["oneway"] >= 0 else -1, -r["width"] / 2 + (k + 0.5) * w) for k in range(n)] if r["oneway"] else [(1, w / 2), (-1, -w / 2)]
        for sgn, off in ways_:
            s = rnd.uniform(3, 25)
            while s < ln.length - 4:
                x, y, t = next(along(ln, 1e9, off, s))
                busy = max(0.0, 1 - max(0, x + 1650) / 1500)                       # fuller at Notun Bazar
                if frame.buffer(-6).contains(Point(x, y)) and not crossing.contains(Point(x, y)) and spaced(x, y, 3.0, "car"):
                    k = rnd.choice(fast + (["rickshaw", "auto"] * 3 if busy > 0.3 else []))
                    put["car"].append([x, y, t if sgn > 0 else t + math.pi, k])
                    s += long[k]
                s += rnd.expovariate(1 / (9 + 60 * (1 - busy)))
    for r, ln, _, w in small:
        s = rnd.uniform(5, 60)
        while s < ln.length - 3:
            hw = float(w[min(len(w) - 1, int(s / ln.length * len(w)))])
            if hw > 1.5:
                sgn = rnd.choice((1, -1))
                x, y, t = next(along(ln, 1e9, sgn * max(0.0, hw - 1.35), s))
                k = rnd.choice(slow if hw < 2.9 else slow + ["sedan", "micro", "suv"])
                if frame.buffer(-6).contains(Point(x, y)) and spaced(x, y, 6, "car") and not primary.buffer(4).contains(Point(x, y)):
                    put["car"].append([x, y, t if sgn > 0 else t + math.pi, k])
            s += rnd.expovariate(1 / 55)
    for p in polys(parking):
        q = p.minimum_rotated_rectangle
        c = list(q.exterior.coords)
        a, b = max(zip(c, c[1:]), key=lambda e: math.dist(*e))
        t = math.atan2(b[1] - a[1], b[0] - a[0])
        L, W = math.dist(a, b), q.area / math.dist(a, b)
        o = q.centroid
        for row in ([-W / 2 + 2.8, W / 2 - 2.8] if W > 13 else [0]):
            for k in range(int((L - 2) / 2.6)):
                u = -L / 2 + 2.3 + k * 2.6
                x, y = o.x + u * math.cos(t) - row * math.sin(t), o.y + u * math.sin(t) + row * math.cos(t)
                if p.buffer(-1.2).contains(Point(x, y)):
                    marks["line"].append([0.1] + [[x + 1.3 * math.cos(t) - v * math.sin(t), y + 1.3 * math.sin(t) + v * math.cos(t)] for v in (-2.4, 2.4)])
                    if rnd.random() < 0.55:
                        put["car"].append([x, y, t + math.pi / 2 * rnd.choice((1, -1)), rnd.choice(["sedan", "hatch", "suv", "micro"])])
    for p in polys(lawn):
        if 300 < p.area < 30000:
            ln = LineString(p.buffer(-2.2).exterior) if p.buffer(-2.2).geom_type == "Polygon" else None
            for x, y, t in along(ln, 26, 0, 6) if ln else []:
                if free(x, y, 1) and spaced(x, y, 3, "tree"):
                    put["bench"].append([x, y, t])

    near_set = polys(marks_near.buffer(30))
    is_near = lambda x, y: int(any(p.contains(Point(x, y)) for p in near_set))
    for k in ("divider_tree", "street_tree", "field_tree", "yard_tree", "park_tree", "osm_tree", "bush"):
        put[k] = [q[:3] + [is_near(q[0], q[1])] for q in put[k]]
    over = lambda a, b: any(blds[k].buffer(-0.3).intersects(LineString([a[:2], b[:2]])) for k in tree.query(LineString([a[:2], b[:2]])))
    wires = [[a, b] for a, b in zip(put["pole"], put["pole"][1:]) if 12 < math.dist(a[:2], b[:2]) < 46 and abs(math.remainder(a[2] - b[2], math.tau)) < 0.6
             and (is_near(*a[:2]) or rnd.random() < 0.7) and not over(a, b)]
    wires = [[a[0], a[1], b[0], b[1], is_near(a[0], a[1])] for a, b in wires]
    free_of_road = asphalt.buffer(0.8)
    rails = []                                                                     # railings of the bridges, on the outer side only
    for r, ln, _ in big:
        if r["bridge"]:
            for sgn in (-1, 1):
                for g in lines(ln.offset_curve(sgn * (r["width"] / 2 + 2.4)).difference(free_of_road)):
                    rails.append([[round(x, 2), round(y, 2)] for x, y in g.coords])
    signs = []                                                                     # the speed limits are from OSM
    for r, ln, _ in big:
        v = geo.number((ways[r["osm"]][0]).get("maxspeed"))
        if v in (60, 80) and ln.length > 120:
            x, y, t = next(along(ln, 1e9, (r["width"] / 2 + 0.9) * (1 if r["oneway"] >= 0 else -1), 40))
            signs.append([round(x, 2), round(y, 2), round(t if r["oneway"] >= 0 else t + math.pi, 3), 0 if v == 60 else 1])

    # ---------------- cut everything into squares and save
    def tiles(g):
        res = collections.defaultdict(list)
        x0, y0, nx, ny = geo.X0, geo.Y0, math.ceil((geo.X1 - geo.X0) / TILE), math.ceil((geo.Y1 - geo.Y0) / TILE)
        ps = polys(set_precision(g, 0.01))
        t = STRtree(ps)
        for i in range(nx):
            for j in range(ny):
                b = box(x0 + i * TILE, y0 + j * TILE, x0 + (i + 1) * TILE, y0 + (j + 1) * TILE)
                for k in t.query(b):
                    for p in polys(ps[k].intersection(b)):
                        if p.area > 0.1:
                            res[f"{i:02d}_{j:02d}"].append(p)
        return {k: triangles(v) for k, v in res.items()}

    def triangles(ps):
        """Corners and triangles. One list of corners for all, so neighbours share them."""
        v, f, at = [], [], {}
        for p in ps:
            p = Polygon(p.exterior, [h for h in p.interiors if Polygon(h).area > 0.3])
            for t in constrained_delaunay_triangles(p).geoms:
                c = list(t.exterior.coords)[:3]
                if t.area < 1e-5:
                    continue
                c = c if t.exterior.is_ccw else c[::-1]
                f.append([at.setdefault((round(x, 2), round(y, 2)), len(at)) for x, y in c])
        v = [None] * len(at)
        for q, k in at.items():
            v[k] = list(q)
        return dict(v=v, f=[t for t in f if len(set(t)) == 3])


    edge = lambda g: [ring_out(r, 2) for p in polys(set_precision(g, 0.01)) for r in [p.exterior, *p.interiors] if r.length > 1.5]
    layers = dict(asphalt=asphalt, walk=walk, median=median, path=paths, town=town, field=field, lawn=lawn, water=water, parking=parking, fore=fore)
    report["area_m2"] = {k: round(g.area) for k, g in layers.items()}
    sum_all = sum(g.area for g in layers.values()) + bank.area + houses.difference(unary_union([town, field, lawn])).area
    report["area_check"] = dict(frame=round(frame.area), layers_with_houses=round(sum_all))
    bank_mesh = triangles(polys(set_precision(bank, 0.01)))
    wet = water.buffer(0.06)
    wt = polys(wet)
    wtree = STRtree(wt)
    bank_mesh["z"] = [-1.25 if any(wt[k].contains(Point(q)) for k in wtree.query(Point(q))) else 0 for q in bank_mesh["v"]]
    main_tiles = sorted(tiles(unary_union([primary, second]).intersection(frame)))
    out = dict(
        main_tiles=main_tiles, meta=dict(tile=TILE, x0=geo.X0, y0=geo.Y0, x1=geo.X1, y1=geo.Y1, source=d["meta"]["source"], licence=d["meta"]["licence"]),
        report=report, layers={k: tiles(g) for k, g in layers.items()},
        bank=bank_mesh, shore=edge(water), barrier=barrier, wires=wires, rails=rails, signs=signs, frame_edge=ring_out(frame.exterior),
        curb_walk=edge(walk), curb_median=edge(median), marks=marks,
        traffic=streets_, strolls=strolls,
        campus=dict(fence=[[[round(x, 2), round(y, 2)] for x, y in ln.coords] for ln in fence], gates=[{k: v for k, v in g.items() if k != "apron"} for g in gates],
                    field=next(a["pts"] for a in d["areas"] if a["kind"] == "leisure=playground" and "United" in (a.get("name") or ""))),
        buildings=B, models={k: dict(m, half=list(m["half"])) for k, m in MODELS.items()},
        put={k: [[round(v, 2) if isinstance(v, float) else v for v in q] for q in l] for k, l in put.items()},
        foot_bridges=[dict(osm=r["osm"], pts=r["pts"]) for r in d["roads"] if r["bridge"] and r["cls"] in ("footway", "pedestrian")],
        steps=[dict(osm=r["osm"], pts=r["pts"]) for r in d["roads"] if r["cls"] in ("steps", "footway", "path", "pedestrian") and not r["bridge"]])
    with gzip.open(OUT_FILE, "wt", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    for k, v in report.items():
        print(f"{k:30}{v if not isinstance(v, list) else (len(v), v[:6])}")
    print("decoration", {k: len(v) for k, v in put.items()})
    print("marks", {k: len(v) for k, v in marks.items()})
    print("written", os.path.basename(OUT_FILE), round(os.path.getsize(OUT_FILE) / 1e6, 2), "MB")


if __name__ == "__main__":
    main()
