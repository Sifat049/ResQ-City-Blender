"""
Small changes to the plan of the city that the game needs. Used by city_to_map.py (map.json) and export_game.py (the 3D files), so both
stay the same. data/city_layout.json.gz and resq_city.blend are not changed.

  1. Streets: many side streets of the plan are only 2.8 m wide between the houses. A fire truck is 2.45 m wide and has to turn and pass, so
     houses are cut back until a street of at least 6 m on the map is 5.8 m wide, and any other street for cars 3.8 m. The new strip gets asphalt.
  2. UIU and United Medical College Hospital stood on a corner of a street: they move 13 m and 10 m.
  3. Poles on a widened street go to its edge; trees, bushes and benches that stand on a street or in a house are taken out.
"""
import math

import shapely
from shapely import STRtree
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union

MOVE = dict(uiu=(11.3, 6.5), umch=(10.0, 0.0))
OWN = {"vatara_police", "baridhara_fire", "madani_hospital", "unimart", "ma_o_shishu", "farazy_hospital"}      # own models: landmark_details.py, the last two: tools/blender/make_stations.py


def half(r):
    """How much room a street needs on each side of its middle line."""
    w = r.get("w0", r["w"])
    return 2.9 if w >= 6 else 1.9 if w >= 4 else 0


def line(r):
    p = [(r["p"][k], r["p"][k + 1]) for k in range(0, len(r["p"]) - 1, 2)]
    return LineString(p) if len(p) > 1 else None


def ring(p):
    p = p.simplify(0.05)
    q = [(round(x, 2), round(y, 2)) for x, y in shapely.geometry.polygon.orient(p, 1).exterior.coords[:-1]]
    return q


def adapt(d, roads, shapes):
    streets = [line(r).buffer(half(r), cap_style=1) for r in roads if line(r) and half(r)]
    tree = STRtree(streets)
    # 2. landmarks
    big = {}
    for k, m in d["models"].items():
        dx, dy = MOVE.get(k, (0, 0))
        m["x"], m["y"] = round(m["x"] + dx, 1), round(m["y"] + dy, 1)
        c, s = math.cos(math.radians(m["turn"])), math.sin(math.radians(m["turn"]))
        big[k] = Polygon([(m["x"] + x * c + y * s, m["y"] - x * s + y * c) for x, y in shapes[k]["outline"]]).buffer(0)
    # 1. houses
    out, cut, gone = [], 0, 0
    for b in d["buildings"]:
        p = Polygon(b["pts"]).buffer(0)
        hit = [streets[i] for i in tree.query(p) if streets[i].intersection(p).area > 0.05]
        hit += [g.buffer(1.0) for g in big.values() if g.buffer(1.0).intersects(p)]
        if not hit or b["lm"] in OWN:
            out.append(b)
            continue
        q = p.difference(unary_union(hit)).buffer(-0.6, join_style=2).buffer(0.6, join_style=2).intersection(p)      # without thin splinters
        q = max(getattr(q, "geoms", [q]), key=lambda g: g.area)
        if q.is_empty or q.geom_type != "Polygon" or q.area < 14 or q.interiors:
            gone += 1
            continue
        cut += 1
        n, old = len(b["pts"]), b["pts"]
        walls = [(LineString([old[i], old[(i + 1) % n]]), b["face"][i]) for i in range(n)]
        pts = ring(q)
        # round corners of a street give many short walls: keep only corners that matter
        face = []
        for i in range(len(pts)):
            a, c = pts[i], pts[(i + 1) % len(pts)]
            m = Point((a[0] + c[0]) / 2, (a[1] + c[1]) / 2)
            w = min(walls, key=lambda w: w[0].distance(m))
            face.append(w[1] if w[0].distance(m) < 0.12 else 3 if 3 in b["face"] else 2)
        inner = q.buffer(-0.18, join_style=2)
        inner = ring(inner) if inner.geom_type == "Polygon" and not inner.is_empty and not inner.interiors else None
        out.append(dict(b, pts=pts, face=face, inner=inner))
    d["buildings"] = out
    # asphalt for the new strips: not on footpaths, dividers and houses
    lay = lambda k: unary_union([Polygon([g["v"][i] for i in t]) for g in d["layers"][k].values() for t in g["f"]]).buffer(0.02)
    def flat(area):
        """An area as triangles."""
        res = {}
        for n, g in enumerate(getattr(area, "geoms", [area])):
            if g.geom_type != "Polygon" or g.area < 0.5:
                continue
            f, where = [], {}
            for t in shapely.constrained_delaunay_triangles(g).geoms:
                f.append([where.setdefault(c, len(where)) for c in shapely.geometry.polygon.orient(t, 1).exterior.coords[:3]])
            res[f"game_{n}"] = dict(v=[list(c) for c in where], f=f)
        return res

    small = unary_union(streets)
    walk = lay("walk").buffer(-0.02).difference(small).buffer(-0.35, join_style=2).buffer(0.35, join_style=2).simplify(0.03)      # no footpath of 20 cm beside a wall
    walk = unary_union([g for g in getattr(walk, "geoms", [walk]) if g.area > 1])
    strip = small.difference(unary_union([lay("asphalt"), lay("median"), walk] + [Polygon(b["pts"]).buffer(0) for b in out] + list(big.values()))).simplify(0.03).buffer(0.12, join_style=2)      # a little under its neighbours: no gap
    d["layers"]["walk"] = flat(walk)
    d["layers"]["asphalt"].update(flat(strip))
    d["curb_walk"] = []
    for g in getattr(walk, "geoms", [walk]):
        g = shapely.geometry.polygon.orient(g, 1)                             # the footpath is on the left side of its edge
        d["curb_walk"] += [[list(c) for c in r.coords[:-1]] for r in (g.exterior, *g.interiors)]
    # 3. things on the streets
    walls = [Polygon(b["pts"]).buffer(0) for b in out] + list(big.values())
    inside = STRtree(walls)
    lines = [(line(r), half(r)) for r in roads if line(r) and half(r)]
    near = STRtree([l for l, _ in lines])
    moved, taken = {}, 0

    def bad(x, y, r):
        q = Point(x, y)
        return any(walls[i].distance(q) < r for i in inside.query(q.buffer(r)))

    def on(x, y):
        q = Point(x, y)
        return [lines[i] for i in near.query(q.buffer(3.2)) if lines[i][0].distance(q) < lines[i][1] + 0.15]

    for k, l in d["put"].items():
        if k in ("lamp2", "divider_tree", "divider_plant", "car"):
            continue
        stay = []
        for s in l:
            x, y = s[0], s[1]
            if k in ("pole", "lamp1"):
                for _ in range(3):
                    for ln, h in on(x, y)[:1]:
                        o = ln.interpolate(ln.project(Point(x, y)))
                        e = math.dist((x, y), (o.x, o.y)) or 1
                        x, y = o.x + (x - o.x) / e * (h + 0.25), o.y + (y - o.y) / e * (h + 0.25)
                if on(x, y) or bad(x, y, 0.05):
                    taken += 1
                    continue
                if (x, y) != (s[0], s[1]):
                    moved[round(s[0], 1), round(s[1], 1)] = (x, y)
                stay.append([x, y, *s[2:]])
            elif on(x, y) or bad(x, y, 0.1):
                taken += 1
            else:
                stay.append(s)
        d["put"][k] = stay
    poles = {(round(s[0], 1), round(s[1], 1)) for s in d["put"]["pole"]}
    wires = []
    for w in d["wires"]:
        a, b = (moved.get((round(w[i], 1), round(w[i + 1], 1)), (w[i], w[i + 1])) for i in (0, 2))
        if all((round(x, 1), round(y, 1)) in poles for x, y in (a, b)):
            wires.append([*a, *b, w[4]])
    print("plan for the game: houses cut back", cut, "taken out", gone, "| poles moved", len(moved), "| things taken out", taken, "| cables", len(wires), "of", len(d["wires"]))
    d["wires"] = wires
    return d
