"""
Stage 2 to 4: compares the finished Blender file with OpenStreetMap and writes data/stage4_checks.json.

    pip install numpy shapely
    python validate_city.py            (after city_assembler.py)

It measures the meshes in resq_city.blend, not the plan, so a mistake in any script would show up here.
"""
import collections
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True

import bpy                                                                    # noqa: E402
import numpy as np                                                            # noqa: E402
from shapely import union_all                                                 # noqa: E402
from shapely.geometry import LineString, Point, Polygon, box                  # noqa: E402
from shapely.strtree import STRtree                                           # noqa: E402

import geographic_data as geo                                                 # noqa: E402
from landmark_details import OWN                                              # noqa: E402
from city_kit import load_layout                                              # noqa: E402

R, bad = {}, []


def say(name, value, ok=None):
    R[name] = value
    if ok is False:
        bad.append(name)
    print(f"  {'ok ' if ok else 'BAD' if ok is False else '   '} {name}: {value}")


def triangles(ob):
    me = ob.data
    v = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", v)
    v = v.reshape(-1, 3)
    return [Polygon([v[i][:2] for i in p.vertices]) for p in me.polygons]


def main():
    bpy.ops.wm.open_mainfile(filepath=os.path.join(HERE, "resq_city.blend"))
    d, lay = json.load(open(os.path.join(HERE, "data", "city_geo.json"), encoding="utf-8")), load_layout()
    ob = bpy.data.objects

    # 1. roads: how much of every OSM line lies on the asphalt of the Blender file
    asphalt = union_all([t.buffer(0.012, join_style=2) for o in ob if o.name.startswith("ROAD_asphalt") for t in triangles(o) if t.is_valid])
    frame = box(geo.X0, geo.Y0, geo.X1, geo.Y1)
    res = collections.defaultdict(lambda: [0.0, 0.0])
    parts = list(asphalt.geoms) if hasattr(asphalt, "geoms") else [asphalt]
    tree = STRtree(parts)
    for r in d["roads"]:
        if r["drivable"]:
            ln = LineString(r["pts"]).intersection(frame)
            res[r["cls"]][0] += ln.length
            res[r["cls"]][1] += sum(parts[k].intersection(ln).length for k in tree.query(ln))
    total, on = (sum(v[i] for v in res.values()) for i in (0, 1))
    say("osm road lines that lie on the asphalt, %", round(100 * on / total, 2), on / total > 0.985)
    say("the same for wide roads, %", round(100 * sum(res[k][1] for k in ("primary", "secondary", "tertiary")) / sum(res[k][0] for k in ("primary", "secondary", "tertiary")), 2))

    # 2. connected: the OSM network in one piece must also be in one piece of asphalt
    where, isl = geo.places_of(d["roads"]), geo.islands(geo.road_graph(d["roads"], wrong_way=True))
    big = max(parts, key=lambda p: p.area)
    say("asphalt that is one connected piece, %", round(100 * big.area / asphalt.area, 2), big.area / asphalt.area > 0.95)
    near = big.buffer(1.0)
    pts = [where[n] for n in isl[0]]
    say("points of the main osm network on that piece, %", round(100 * np.mean([near.contains(Point(p)) for p in pts]), 2))
    for k in ("notun_bazar_to_uiu", "fire_station_to_uiu"):
        say(f"route {k} on asphalt, %", round(100 * near.intersection(LineString(d["routes"][k]["pts"])).length / LineString(d["routes"][k]["pts"]).length, 1))

    # 3. buildings: corners of the walls in the file against the OSM corners
    corners = []
    for o in ob:
        if o.name.startswith("BLD_walls"):
            v = np.empty(len(o.data.vertices) * 3, np.float32)
            o.data.vertices.foreach_get("co", v)
            v = v.reshape(-1, 3)
            corners.append(v[np.abs(v[:, 2]) < 0.01][:, :2])
    corners = np.concatenate(corners)
    osm = {b["osm"]: Polygon(b["pts"]).buffer(0) for b in d["buildings"]}
    same, moved, iou = 0, [], []
    for b in lay["buildings"]:
        if b["osm"] in osm:
            p, q = Polygon(b["pts"]).buffer(0), osm[b["osm"]]
            iou.append(p.intersection(q).area / p.union(q).area)
            moved.append(p.centroid.distance(q.centroid))
    say("buildings compared", len(iou))
    say("outlines that are the same as on osm (over 97 % overlap)", int(np.sum(np.array(iou) > 0.97)))
    say("outlines cut at a road or neighbour", int(np.sum(np.array(iou) <= 0.97)))
    say("middle of a building, distance to osm, m: half / 95 % / most", [round(float(np.percentile(moved, q)), 2) for q in (50, 95, 100)], float(np.percentile(moved, 95)) < 2)
    from collections import defaultdict
    cell = defaultdict(list)
    for x, y in corners:
        cell[(int(x // 2), int(y // 2))].append((x, y))
    miss = 0
    n = 0
    for b in lay["buildings"]:
        if b["lm"] in OWN:                                                    # own models, checked below
            continue
        for x, y in b["pts"]:
            n += 1
            i, j = int(x // 2), int(y // 2)
            miss += min((math.hypot(x - u, y - w) for a in (-1, 0, 1) for c in (-1, 0, 1) for u, w in cell.get((i + a, j + c), [])), default=9) > 0.05
    say("wall corners of the plan that are missing in the blender file", f"{miss} of {n}", miss < n * 0.002)
    say("osm buildings in the scene", f"{len(iou)} of {len(osm)}")
    say("osm buildings left out (smaller than 9 m2 after the road was cut out, or fully on a road)", len(lay["report"]["buildings_left_out"]))
    say("osm buildings replaced by a real model", len(lay["report"]["replaced_by_models"]))

    # 4. overlapping
    P = [Polygon(b["pts"]).buffer(0) for b in lay["buildings"]]
    t = STRtree(P)
    over = sum(P[i].intersection(P[j]).area > 0.3 for i in range(len(P)) for j in t.query(P[i]) if j > i)
    say("pairs of buildings that stand in each other", over, over == 0)
    on_road = sum(sum(parts[k].intersection(p).area for k in tree.query(p)) > 0.5 for p in P)
    say("buildings that stand on asphalt", on_road, on_road == 0)

    # 5. scale and landmarks
    lm = {m["id"]: m for m in d["landmarks"]}
    for k, name in (("uiu", "uiu"), ("umch", "umch"), ("masjid", "masjid_al_mustafa")):
        o = ob["LANDMARK_" + k]
        c = np.mean([list(o.matrix_world @ __import__("mathutils").Vector(v)) for v in o.bound_box], 0)
        say(f"{k}: middle of the model to the verified place, m", round(math.hypot(c[0] - lm[name]["x"], c[1] - lm[name]["y"]), 1), math.hypot(c[0] - lm[name]["x"], c[1] - lm[name]["y"]) < 12)
    for b in lay["buildings"]:
        if b["lm"] in OWN:
            o, p = ob["LANDMARK_" + b["lm"]], Polygon(b["pts"]).buffer(0)
            v = np.empty(len(o.data.vertices) * 3, np.float32)
            o.data.vertices.foreach_get("co", v)
            v = v.reshape(-1, 3)
            say(f"{b['lm']}: height m, wall corners at most this far from the plan m", [round(float(v[:, 2].max()), 1), round(max(min(math.hypot(x - a, y - c) for a, c, z in v if z < 1) for x, y in p.convex_hull.exterior.coords), 2)])
    outline = Polygon(next(b["pts"] for b in d["buildings"] if b["osm"] == "w499850413")).buffer(0)
    u = ob["LANDMARK_uiu"]
    q = Polygon([tuple(u.matrix_world @ __import__("mathutils").Vector(v))[:2] for v in (u.bound_box[0], u.bound_box[3], u.bound_box[7], u.bound_box[4])])
    say("uiu: part of the osm outline that is covered by the model, %", round(100 * outline.intersection(q).area / outline.area, 1))
    a, b = lm["vatara_police"], lm["uiu"]
    p1, p2 = math.radians(a["lat"]), math.radians(b["lat"])
    s = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(b["lon"] - a["lon"]) / 2) ** 2
    globe, scene_ = 2 * 6371008.8 * math.asin(math.sqrt(s)), math.hypot(a["x"] - b["x"], a["y"] - b["y"])
    say("scale: police station to uiu, m in blender / on the globe", [round(scene_, 1), round(globe, 1)], abs(scene_ - globe) < 6)

    # 6. size of the scene
    tri = lambda me: sum(len(p.vertices) - 2 for p in me.polygons)
    cnt = collections.Counter()
    vis = [o for o in bpy.context.scene.objects if o.type == "MESH" and not o.users_collection[0].name.startswith(("LIB_", "ASSET_LIB"))]
    plain_ = sum(tri(o.data) for o in vis)
    inst = {False: 0, True: 0}
    for o in vis:
        if not o.modifiers:
            continue
        for view, tag in ((False, "LIB_"), (True, "LIB_viewport_")):
            lib = bpy.data.collections.get(tag + o.name)
            lib = lib if lib and lib.objects else bpy.data.collections["LIB_INTERIOR_KIT" if o.name.startswith("IN_") else "LIB_" + o.name]
            size = [tri(x.data) for x in sorted(lib.objects, key=lambda x: x.name)]
            k = np.empty(len(o.data.vertices), np.int32)
            o.data.attributes["kind"].data.foreach_get("value", k)
            inst[view] += int(sum(size[i] for i in k))
        cnt["copies"] += int(o["copies"])
    say("objects in the scene", len(vis))
    say("copies (instances)", cnt["copies"])
    say("triangles stored in the file", plain_ + sum(tri(o.data) for c in bpy.data.collections if c.name.startswith("LIB_") for o in c.objects))
    say("triangles in a picture, with all copies", plain_ + inst[False])
    say("triangles in the viewport, with all copies", plain_ + inst[True])
    say("pictures (textures), MB in memory", round(sum(i.size[0] * i.size[1] * 4 for i in bpy.data.images if i.users) / 1e6))
    say("size of resq_city.blend, MB", round(os.path.getsize(os.path.join(HERE, "resq_city.blend")) / 1e6, 1))
    R["plan"] = lay["report"]
    R["failed"] = bad
    # Stage 4: the insides
    import navigation_generator
    from interior_plan import LAND, LAND2
    nav, fine = navigation_generator.main()
    say("insides: every room can be reached on foot from a stair or an exit", fine, fine)
    for k, v in nav.items():
        say(f"insides, {k}", v)
    B = json.load(open(os.path.join(HERE, "data", "interiors.json")))["buildings"]
    steps, wide, out_ = [], [], 0
    for k, b in B.items():
        for f, F in enumerate(b["floors"]):
            wide += [e["width"] for e in F["doors"] if e["leaf"]]
            for r in F["rooms"]:
                if r["use"] == "stairs" and f + 1 < len(b["floors"]):
                    h = b["floors"][f + 1]["z"] - F["z"]
                    n = 2 * math.ceil(h / 0.18 / 2)
                    L = r["rect"][2] - r["rect"][0] if r["stair"][0] == "s" else r["rect"][3] - r["rect"][1]
                    steps.append((round(h / n * 100, 1), round(min(0.29, (L - LAND - LAND2) / (n // 2 - 1)) * 100, 1)))
            if b["size"]:
                out_ += sum(not (0 <= i[1] <= b["size"][0] and 0 <= i[2] <= b["size"][1]) for i in F["items"])
    say("insides: step height cm, lowest and highest", [min(s[0] for s in steps), max(s[0] for s in steps)], max(s[0] for s in steps) <= 18.1)
    say("insides: step depth cm, smallest and largest", [min(s[1] for s in steps), max(s[1] for s in steps)], min(s[1] for s in steps) >= 24)
    say("insides: narrowest door m", min(wide), min(wide) >= 0.8)
    say("insides: things that stand outside their building", out_, out_ == 0)
    say("insides: objects in the file", sum(o.name.startswith("IN_") for o in ob), sum(o.name.startswith("IN_") for o in ob) == 2 * sum(len(b["floors"]) for b in B.values()))
    json.dump(R, open(os.path.join(HERE, "data", "stage4_checks.json"), "w"), indent=1, ensure_ascii=False)
    print("CHECKS:", "all ok" if not bad else "FAILED: " + ", ".join(bad))


if __name__ == "__main__":
    main()
