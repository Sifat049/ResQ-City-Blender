"""
Writes the Blender city for the website in web/ (three.js). No game is needed for it.

    pip install bpy numpy opencv-python-headless pillow
    npm install gltfpack
    python export_web.py node_modules/gltfpack/cli.js

It runs the same generators as city_assembler.py with the same plan (data/city_layout.json.gz), so every house, tree and car of the
website stands where it stands in resq_city.blend. It writes
  web/models/city/<column>_<row>.glb   houses of one 250 m square: "walls", "roofs" and "near" (balconies, sun shades, shop signs)
  web/models/city/lm_<name>.glb        police station, fire station, Madani Hospital, Unimart (doors open), and the fence, gates and field of UIU
  web/models/city/ground.glb           fields, asphalt, lines, footpaths, kerbs, dividers, water with banks, foot bridges
  web/models/city/props.glb            palms, bushes, lamps, poles, benches, bins, signs, bus shelters
  web/data/city.json                   where trees, lamps, cars ... stand, and the outlines of the houses (nobody walks through a wall)
  web/img/city_*.webp                  the pictures
export_live.py adds what moves and the insides: streets as lanes, walking rings, rooms and furniture.
"""
import collections
import json
import math
import os
import sys

import numpy as np
from PIL import Image
from shapely.geometry import LineString, Point
from shapely.strtree import STRtree

import bpy                                                                    # noqa: F401  (first: it brings mathutils)
from mathutils import Vector
from mathutils.geometry import tessellate_polygon

import export_game as E
import campus_generator
import export_live
from city_kit import HERE, TEX, load_layout, new_scene

WEB = E.WEB = os.path.join(HERE, "..", "..", "..", "web")
E.IMAGE["MAT_bank"], E.SCALE["MAT_bank"] = "city_field", 8 / 32
E.PLAIN.update(MAT_cable=(0.12, 0.12, 0.12), MAT_signal_pole=(0.80, 0.68, 0.16), MAT_signal_red=(0.92, 0.12, 0.10), MAT_signal_amber=(0.30, 0.20, 0.06), MAT_signal_green=(0.05, 0.24, 0.12))
E.PLAIN["MAT_lm_green_tin"], E.IMAGE["MAT_lm_green_tin"], E.SCALE["MAT_lm_green_tin"] = (0.42, 0.88, 0.62), "city_tin", 1
OWN = dict(police="vatara_police", fire="baridhara_fire", madani="madani_hospital", unimart="unimart")
SKIP = ("OUTSIDE", "GROUND_under")
r1, r2 = (lambda v: round(float(v), 1)), (lambda v: round(float(v), 2))


def pictures():
    os.makedirs(os.path.join(WEB, "img"), exist_ok=True)
    E.pictures()
    g = Image.open(os.path.join(TEX, "facade_mat.jpg")).convert("RGB").split()[1]         # how rough the wall is: windows are smooth and mirror the sky
    g.point(lambda v: 255 - v).resize((2048, 2048), Image.LANCZOS).save(os.path.join(WEB, "img", "city_gloss.webp"), quality=70, method=5)
    m = Image.open(os.path.join(HERE, "renders", "1_top_down.png")).convert("RGB")
    m.resize((1600, round(1600 * m.height / m.width)), Image.LANCZOS).save(os.path.join(WEB, "img", "map.webp"), quality=78, method=5)


def triangles(o):
    """As in export_game.py, but roofs with inner corners are cut into triangles as Blender does it."""
    out, v, uv, k = {}, np.array(o.v, np.float64), np.array(o.uv, np.float64), 0
    nr = np.array(o.normals, np.float64) if o.normals is not None else None
    for n, m, t in zip(o.n, o.m, o.t):
        name = o.mats[m]
        if name not in E.PLAIN and name not in E.IMAGE:
            raise SystemExit("No colour for " + name + " in " + o.name)
        p, q = v[k:k + n], out.setdefault(name, [[], [], [], [], [], 0])
        nxt = np.roll(p, -1, 0)
        f = np.array([((p[:, 1] - nxt[:, 1]) * (p[:, 2] + nxt[:, 2])).sum(), ((p[:, 2] - nxt[:, 2]) * (p[:, 0] + nxt[:, 0])).sum(), ((p[:, 0] - nxt[:, 0]) * (p[:, 1] + nxt[:, 1])).sum()])
        f /= max(np.linalg.norm(f), 1e-12)
        if n <= 4:
            tri = [(0, 1, 2), (0, 2, 3)][:n - 2]
        else:
            tri = []
            for a, b, c in tessellate_polygon([[Vector(x) for x in p]]):
                tri.append((a, b, c) if np.dot(np.cross(p[b] - p[a], p[c] - p[a]), f) >= 0 else (a, c, b))
        q[0].append(p), q[1].append(uv[k:k + n]), q[2].append(nr[k:k + n] if nr is not None else np.repeat(f[None], n, 0)), q[3].append(np.repeat(np.array(t, np.float64)[None], n, 0)), q[4].extend((a + q[5], b + q[5], c + q[5]) for a, b, c in tri)
        q[5] += n
        k += n
    res = {}
    for name, (p, u, n, c, t, _) in out.items():
        c = np.clip(np.concatenate(c), 0, 1) ** (1 / 2.2) * np.array(E.PLAIN.get(name, (1, 1, 1)))
        res[name] = [np.concatenate(p), np.concatenate(u) * E.SCALE.get(name, 1), np.concatenate(n), c, np.array(t, np.int64)]
    return res


def by_picture(o, glass=False):
    parts = collections.defaultdict(list)
    for m, q in triangles(o).items():
        parts[m if m in E.IMAGE else "glass" if glass and m.endswith("_glass") else "plain"].append(q)
    return parts


def own_model(name, me, packer):
    nodes = [("glass" if m == "glass" else "walls", E.IMAGE.get(m, m), m in E.IMAGE, E.join(q), (0, 0)) for m, q in by_picture(E.Caught(me, "lm", "", None), True).items()]
    print(name, *E.pack("lm_" + name, nodes, packer, "-vpf", "-vtf"), "triangles, bytes")


def houses(d, packer):
    E.building_generator.build(d)
    lm, mats = {b["lm"]: b for b in d["buildings"] if b["lm"]}, E.landmark_details.materials()
    E.landmark_details.INSIDE = True                                           # open doors, and glass that you can look out of
    for name, k in OWN.items():
        own_model(name, getattr(E.landmark_details, k)(lm[k], mats), packer)
    campus, stops = campus_generator.make(d, mats)
    own_model("campus", campus, packer)
    x0, y0, T = d["meta"]["x0"], d["meta"]["y0"], d["meta"]["tile"]
    square = lambda x, y: f"{int((x - x0) // T):02d}_{int((y - y0) // T):02d}"
    tiles, group = collections.defaultdict(lambda: collections.defaultdict(list)), dict(BLD_walls="walls", BLD_roofs="roofs", BLD_detail="near")
    for o in E.CAUGHT:
        k = o.name.rsplit("_", 2)
        t, g = (k[1] + "_" + k[2], group[k[0]]) if k[0] in group else (square(*np.mean(o.v, 0)[:2]), "walls")      # else: the name of a landmark on its wall
        for m, q in by_picture(o).items():
            tiles[t][g, m] += q
    index, tri, size = {}, 0, 0
    for t, parts in sorted(tiles.items()):
        i, j = map(int, t.split("_"))
        mid = (r1(x0 + (i + 0.5) * T), r1(y0 + (j + 0.5) * T))
        a, b = E.pack(t, [(g, E.IMAGE.get(m, m), m in E.IMAGE, E.join(q), mid) for (g, m), q in sorted(parts.items())], packer, "-vp", "16", "-vtf")
        index[t], tri, size = list(mid), tri + a, size + b
    print("houses:", len(index), "squares,", tri, "triangles,", size // 1024, "KB", flush=True)
    return index, stops


def ground(d, packer):
    E.CAUGHT.clear()
    E.terrain_generator.build(d)
    E.road_generator.build(d)
    parts = collections.defaultdict(list)
    for o in E.CAUGHT:
        if o.name.startswith(SKIP):
            continue
        for m, q in triangles(o).items():
            lay = 0 if m in ("MAT_pavers", "MAT_divider_soil") else E.GROUND.get(m, 0)
            k = "water" if m == "MAT_water" else m if m in E.IMAGE else "plain"
            if lay:
                parts["sheet%d" % lay, k].append(q)
                continue
            cell = np.floor(q[0][q[4]].mean(1)[:, :2] / 500).astype(int)       # kerbs and footpaths in squares of 500 m, so far ones are not drawn
            for c in np.unique(cell, axis=0):
                t = q[4][(cell == c).all(1)]
                use, inv = np.unique(t, return_inverse=True)
                parts["solid_%d_%d" % tuple(c), k].append([*(a[use] for a in q[:4]), inv.reshape(-1, 3)])
    a, b = E.pack("ground", [(g, E.IMAGE.get(m, m), m in E.IMAGE, E.join(q), (0, 0)) for (g, m), q in sorted(parts.items())], packer, "-vpf", "-vtf")
    print("ground:", a, "triangles,", b // 1024, "KB", flush=True)


def things(d, packer):
    """Trees, lamps, poles, cars: every shape once, and the places where its copies stand."""
    E.CAUGHT.clear()
    E.SCATTER.clear()
    g = E.environment_generator
    g.vegetation(d), g.furniture(d), g.vehicles(d)
    nodes, put, cars = [], {}, {}

    def model(name, o):
        for m, q in by_picture(o).items():
            nodes.append((name, E.IMAGE.get(m, m), m in E.IMAGE, E.join(q), (0, 0)))

    def thin(o, k):
        """The same tree for far away: every k-th leaf, but bigger."""
        c, at = E.Caught.__new__(E.Caught), 0
        c.name, c.where, c.mats, c.v, c.normals, c.uv, c.n, c.m, c.t = o.name, o.where, o.mats, [], [], [], [], [], []
        for i, (n, m, t) in enumerate(zip(o.n, o.m, o.t)):
            leaf = "leaves" in o.mats[m]
            if not leaf or i % k == 0:
                p = np.array(o.v[at:at + n], np.float64)
                p = p.mean(0) + (p - p.mean(0)) * (k ** 0.5 if leaf else 1)
                c.v += [tuple(q) for q in p]
                c.uv += list(o.uv[at:at + n])
                c.normals += list(o.normals[at:at + n])
                c.n.append(n), c.m.append(m), c.t.append(t)
            at += n
        return c

    LEAF = dict(rain="broad", mango="round", krishnachura="flower", young="young")      # the leafy trees are made by web/js/trees.js
    for name, kinds, spots, light in E.SCATTER:
        for i, o in enumerate(kinds):
            mine = [s for s in spots if s.get("kind", 0) == i]
            if name == "VEHICLES":                                             # [x, y, height, turn, paint]
                hexa = lambda c: sum(round(255 * min(1, max(0, v)) ** (1 / 2.2)) << s for v, s in zip(c, (16, 8, 0)))
                cars[o.name.split(".")[0].replace("car_", "")] = [[r2(s["p"][0]), r2(s["p"][1]), r2(s["p"][2]), r2(s["rot"][2]), hexa(s.get("paint", (0.8, 0.8, 0.8)))] for s in mine]
                continue
            base = o.name.replace("far_", "").replace("_tree", "").replace("_b", "").replace("_c", "")
            key = next((v for k, v in LEAF.items() if base.startswith(k)), base)
            if name.startswith("VEG") and key not in LEAF.values() and key not in put:
                model(key, light[i])
                if key != "bush":
                    model(key + "_far", thin(light[i], 6 if key == "debdaru" else 5))
            elif not name.startswith("VEG"):
                key = o.name if not o.name.startswith("sign_") else "sign_" + "abcdefgh"[int(o.name[5:])]
                model(key, o)
            put.setdefault(key, []).extend([r2(s["p"][0]), r2(s["p"][1]), r2(s["p"][2]), r2(s["rot"][2]), r2(s.get("scale", 1))] for s in mine)
    for o in E.CAUGHT:                                                         # shelters, direction boards: stand where they are
        if o.name != "ASSET_cables":
            model("fixed", o)
    a, b = E.pack("props", nodes, packer, "-vpf", "-vtf")
    print("things:", a, "triangles,", b // 1024, "KB", {k: len(v) for k, v in {**put, **cars}.items()})
    return put, cars


def outlines(d):
    """Walls for walking: [height, x, y, x, y ...] of every house."""
    out = [[r1(b["height"]), *(r1(v) for p in b["pts"] for v in p)] for b in d["buildings"] if b["lm"] not in OWN.values()]     # those have open doors: export_live.py
    shapes = json.load(open(os.path.join(HERE, "..", "outlines.json")))
    for k, m in d["models"].items():
        if k in ("uiu", "masjid"):                                              # you can go in: export_live.py
            continue
        c, s = math.cos(math.radians(m["turn"])), math.sin(math.radians(m["turn"]))
        out.append([40, *(r1(v) for x, y in shapes[k]["outline"] for v in (m["x"] + x * c + y * s, m["y"] - x * s + y * c))])
    return out


def main():
    packer = os.path.abspath(sys.argv[1])
    os.makedirs(os.path.join(WEB, "data"), exist_ok=True)
    pictures()
    d = load_layout()
    new_scene()
    index, stops = houses(d, packer)
    ground(d, packer)
    # cars on the wider streets drive (web/js/traffic.js), the others are parked
    lines = STRtree([LineString(q["pts"]).buffer(q["half"] + 0.4) for q in d["traffic"]])
    d["put"]["car"] = [c for c in d["put"]["car"] if not len(lines.query(Point(c[0], c[1]), "intersects"))]
    put, cars = things(d, packer)
    export_live.main(d, packer, stops, triangles)
    at = {k: [m["x"], m["y"], m["turn"], m["z"]] for k, m in d["models"].items()}
    box = [r2(d["meta"][k]) for k in ("x0", "y0", "x1", "y1")]
    path = os.path.join(WEB, "data", "city.json")
    json.dump(dict(box=box, tiles=index, models=at, put=put, cars=cars, wires=[[r2(v) for v in w] for w in d["wires"]], shore=[[r1(v) for p in line for v in p] for line in d["shore"]], walls=outlines(d)), open(path, "w"), separators=(",", ":"))
    print("city.json", os.path.getsize(path) // 1024, "KB; houses", len(d["buildings"]), "cars", sum(map(len, cars.values())))


if __name__ == "__main__":
    main()
