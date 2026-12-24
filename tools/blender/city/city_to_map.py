"""
Puts the plan of the Blender city (data/city_layout.json.gz) into the map of the game (static/data/map.json).

    python tools/blender/city/city_to_map.py            then: tools/blender/make_stations.py

The Java server and the browser read the same map.json. So after this step walls, doors, fires and cars are in the same place as in Blender:
  b      every house of the plan (outline, floors)
  sites  UIU, United Medical College Hospital and the masjid at their real places
  own    the houses that make_stations.py builds (police, fire station, small hospitals)
  l      the names; three of them move with their buildings
Trees, lamps and poles are in data/city_props.json now (export_game.py). The script can run again and again.
"""
import gzip
import json
import math
import os

import numpy as np
from shapely import STRtree
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union

from game_plan import adapt, half

HERE = os.path.dirname(os.path.abspath(__file__))
MAP = os.path.join(HERE, "..", "..", "..", "src", "main", "resources", "static", "data", "map.json")

# gate: a point in front of the main entrance in metres of the model (its front looks to +y); asm: where people gather after an evacuation
SITES = dict(uiu=dict(label="United International University", floors=12, h=48, top=56, gate=(-3, 60), asm=(985, -148)),
             umch=dict(label="United Medical College Hospital (Madani Ave, Badda)", floors=10, h=40, top=47, gate=(0, 32), asm=(730, -185)),
             masjid=dict(label="Masjid Al Mustafa", floors=5, h=24, top=62, gate=(-40, 0), asm=(940, 15)))
FIRE = dict(label="Fire Service and Civil Defence Station Baridhara", a=(-1572.22, -134.29), b=(-1544.65, -129.43), deep=13.4)      # its front wall and how deep the house is



def points(b):
    return [(b[k], b[k + 1]) for k in range(3, len(b) - 1, 2)]


def main():
    d = json.load(open(MAP, encoding="utf-8"))
    c = json.load(gzip.open(os.path.join(HERE, "data", "city_layout.json.gz"), "rt", encoding="utf-8"))
    shapes = json.load(open(os.path.join(HERE, "..", "outlines.json")))
    for r in d["r"]:
        r.setdefault("w0", r["w"])
        # the streets at the corner of Madani Hospital ran 1.5 m beside its wall: a little away from it
        for k in range(0, len(r["p"]) - 1, 2):
            r["p"][k:k + 2] = {(-1357.9, -26.7): (-1359.6, -26.7), (-1357.8, -37.5): (-1359.6, -37.5), (-1358.2, -58.8): (-1359.8, -61.8)}.get((r["p"][k], r["p"][k + 1]), (r["p"][k], r["p"][k + 1]))
    c = adapt(c, d["r"], shapes)
    label = lambda s: next(l for l in d["l"] if s in (l["en"], l["bn"]))

    old, grid = [(b[1], np.mean(points(b), 0)) for b in d["b"]], {}
    for i, (_, m) in enumerate(old):
        grid.setdefault((round(m[0] / 10), round(m[1] / 10)), []).append(i)

    def kind(b, p):
        """0 house, 1 shop, 2 office, school or hospital: as the game had it, otherwise from the plan."""
        m = np.mean(p, 0)
        near = [(math.dist(old[i][1], m), old[i][0]) for a in (-1, 0, 1) for e in (-1, 0, 1) for i in grid.get((round(m[0] / 10) + a, round(m[1] / 10) + e), [])]
        if near and min(near)[0] < 4:
            return min(near)[1]
        return {"shop": 1, "landmark": 2, "institution": 2}.get(b["kind"], 0)

    B, S = [], []
    for s in c["buildings"]:
        if s["lm"] == "baridhara_fire":
            continue
        p = s["pts"]
        k, n = kind(s, p), len(p)
        front = max(range(n), key=lambda i: (s["face"][i], math.dist(p[i], p[(i + 1) % n])))
        B.append([dict(vatara_police=3, madani_hospital=6).get(s["lm"], s["floors"]), k, front if k == 1 and s["face"][front] >= 2 else -1] + [round(v, 2) for q in p for v in q])
    ax, ay, bx, by = *FIRE["a"], *FIRE["b"]
    w = math.dist(FIRE["a"], FIRE["b"])
    nx, ny = -(by - ay) / w * FIRE["deep"], (bx - ax) / w * FIRE["deep"]
    B.append([3, 2, -1] + [round(v, 2) for v in (ax, ay, bx, by, bx + nx, by + ny, ax + nx, ay + ny)])
    f = label(FIRE["label"])
    f.update(x=round(ax + (bx - ax + nx) / 2, 1), y=round(ay + (by - ay + ny) / 2, 1))

    for name, q in SITES.items():
        m = c["models"][name]
        co, si = math.cos(math.radians(m["turn"])), math.sin(math.radians(m["turn"]))
        world = lambda x, y: [round(m["x"] + x * co + y * si, 1), round(m["y"] - x * si + y * co, 1)]
        pts = [world(*v) for v in shapes[name]["outline"]]
        mid = np.mean(pts, 0)
        label(q["label"]).update(x=round(float(mid[0]), 1), y=round(float(mid[1]), 1), h=q["top"], r=45, fl=q["floors"])
        S.append(dict(id=name, b=len(B), x=m["x"], y=m["y"], turn=m["turn"], h=q["h"], gate=world(*q["gate"]), asm=list(q["asm"])))
        B.append([q["floors"], 2, -1] + [v for p in pts for v in p])

    # houses must not stand in a landmark
    big = [Polygon(points(B[s["b"]])).buffer(0) for s in S] + [Polygon(points(B[S[0]["b"] - 1]))]
    keep = {s["b"] for s in S} | {S[0]["b"] - 1}
    out = {i for i, b in enumerate(B) if i not in keep and any(Polygon(points(b)).buffer(0).intersection(g).area > 1 for g in big)}
    print("left out, stands in a landmark:", [(i, B[i][0], [round(float(v)) for v in np.mean(points(B[i]), 0)]) for i in out])
    where = {}
    d["b"] = []
    for i, b in enumerate(B):
        if i not in out:
            where[i] = len(d["b"])
            d["b"].append(b)
    for s in S:
        s["b"] = where[s["b"]]
    d["sites"] = S
    for k in ("asph", "foot", "med", "a", "trees", "lamps"):
        d[k] = []
    d["city"] = "tools/blender/city, plan of stage 2"

    # hydrants: off the asphalt, out of the houses, next to where they were
    road = unary_union([Polygon([g["v"][k] for k in t]) for g in c["layers"]["asphalt"].values() for t in g["f"]]).buffer(0.01)
    homes = [Polygon(points(b)).buffer(0) for b in d["b"]]
    tree = STRtree(homes)
    free = lambda x, y, r=0.6: not road.intersects(Point(x, y).buffer(r)) and not any(homes[i].intersects(Point(x, y).buffer(r)) for i in tree.query(Point(x, y).buffer(r)))
    moved = 0
    for h in d["hyd"]:
        if free(*h):
            continue
        spot = next(((h[0] + r * math.cos(t * math.pi / 12), h[1] + r * math.sin(t * math.pi / 12)) for r in np.arange(0.5, 40, 0.5) for t in range(24) if free(h[0] + r * math.cos(t * math.pi / 12), h[1] + r * math.sin(t * math.pi / 12))), None)
        if spot:
            h[:] = [round(float(v), 1) for v in spot]
            moved += 1
    print("hydrants moved:", moved, "of", len(d["hyd"]))

    # cars drive a quarter of the road width beside the middle line: they must be on the asphalt there
    bad = total = narrowed = 0
    for r in d["r"]:
        p = [(r["p"][k], r["p"][k + 1]) for k in range(0, len(r["p"]) - 1, 2)]
        if len(p) < 2:
            continue
        way, need = LineString(p), []
        w0 = r.setdefault("w0", r["w"])
        for s in np.arange(2, way.length - 1, 5):
            a, e = way.interpolate(s - 0.5), way.interpolate(s + 0.5)
            L = a.distance(e) or 1
            ux, uy = -(e.y - a.y) / L, (e.x - a.x) / L
            free_ = []
            for q in (-1, 1):
                k = 0.0
                while k < w0 / 2 and road.contains(Point((a.x + e.x) / 2 + ux * q * (k + 0.25), (a.y + e.y) / 2 + uy * q * (k + 0.25))):
                    k += 0.25
                free_.append(k)
            need.append(2 * min(free_))
        if need:
            m = float(np.percentile(need, 10))
            total += 1
            bad += m < w0 - 0.5
            step = next((t for t in (9, 6.5, 6) if w0 >= t), 0)              # 9, 6.5 and 6 m decide which streets the fire trucks may take: a street does not lose that
            r["w"] = round(max(min(w0, m), min(w0, max(2 * half(r), step))), 1)
            narrowed += r["w"] < w0
        r["walk"] = round(r["w"] / 2 + r["fp"] / 2, 1)                       # people walk here, m from the middle line: not through the corner of a house
        while r["walk"] > 0.6 and any(homes[i].intersects(way.buffer(r["walk"] + 0.3, cap_style=2)) for i in tree.query(way.buffer(r["walk"] + 0.3, cap_style=2))):
            r["walk"] = round(r["walk"] - 0.2, 1)
    print("streets", total, "with less asphalt than the game thought", bad, "made narrower", narrowed)
    json.dump(d, open(MAP, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("houses", len(d["b"]), "map.json", os.path.getsize(MAP) // 1024, "KB", [(s["id"], s["b"], s["gate"]) for s in S])
    for s in S:
        print(s["id"], "gate free", free(*s["gate"], 1), "meeting point free", free(*s["asm"], 5))


if __name__ == "__main__":
    main()
