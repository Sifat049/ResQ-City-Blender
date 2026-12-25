"""
The part of the website that lives: where cars drive, where people walk, the insides of six buildings, what is solid.
Called by export_web.py. It writes

  web/data/live.json            streets as lanes and junctions, walking rings, fences, the ground of UIU and of the mosque
  web/data/in_<building>.json   floors: rooms, doors, stairs, furniture, and flat boxes that stop you
  web/models/city/in_<building>_<floor>.glb, in_kit.glb
"""
import base64
import collections
import json
import math
import os

import cv2
import numpy as np

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

import export_game as E
import interior_generator as I
import masjid_interior as MI
from city_kit import HERE, Mesh, plain
from interior_plan import FLAT, IN, KIT, LAND, LAND2, WALL

r1, r2 = (lambda v: round(float(v), 1)), (lambda v: round(float(v), 2))
hexa = lambda c: tuple(int(c[i:i + 2], 16) / 255 for i in (0, 2, 4))
E.PLAIN.update({"MAT_in_" + k: hexa(v) for k, v in dict(wall="ece7da", dado="8fa6a3", ceiling="f3f2ee", wall_tile="e8eef0", concrete="a9a59c", floor_tile="d9d2c3", floor_grey="aeb4b5", floor_small="b9cdd0", vinyl="b7cdc4", carpet="4c6377", wood="8f7259", pale_wood="c8b597", dark_wood="57473b",
                                                          steel="b9bfc3", grey_metal="7f8a90", white="f1f1ee", black="1b1d20", blue="2f5f93", green="2f7a55", red="b8231d", yellow="d9a52a", sheet="dfe9ee", carton="ab9372", board="f7f8f7", leaf="3c6b34", screen="6fa3d8", lamp="fff4e0", exit="19c56a", glass="d6e6ea").items()})
E.PLAIN.update({"MAT_in_" + k: hexa(v) for k, v in MI.COLOURS.items()})
KIND = dict({"MAT_in_" + k: v for k, v in MI.LOOK.items()}, MAT_in_glass="glass", MAT_in_lamp="glow", MAT_in_screen="glow", MAT_in_exit="glow", MAT_in_floor_tile="tile60", MAT_in_floor_grey="tile60", MAT_in_wall_tile="tile30", MAT_in_floor_small="tile20")


# ------------------------------------------------------------------ streets

def streets(d):
    """Directed lanes between junctions. Dead ends are left out, except where a street leaves the map."""
    R = [dict(r, n=[k if k else "end%d_%d" % (i, j) for j, k in enumerate(r["nodes"])]) for i, r in enumerate(d["traffic"])]
    deg = collections.Counter()
    for r in R:
        for j, k in enumerate(r["n"]):
            deg[k] += 1 if j in (0, len(r["n"]) - 1) else 2
    parts = []                                                                 # between two junctions
    for r in R:
        a = 0
        for j in range(1, len(r["n"])):
            if j == len(r["n"]) - 1 or deg[r["n"][j]] > 2:
                parts.append(dict(cls=r["cls"], half=r["half"], one=r["oneway"], a=r["n"][a], b=r["n"][j], pts=r["pts"][a:j + 1]))
                a = j
    again = True
    while again:                                                               # join two parts where nothing else meets
        again, at = False, collections.defaultdict(list)
        for k, p in enumerate(parts):
            at[p["a"]].append(k), at[p["b"]].append(k)
        for n, ks in at.items():
            if len(ks) == 2 and ks[0] != ks[1]:
                p, q = parts[ks[0]], parts[ks[1]]
                if p["cls"] == q["cls"] and p["one"] == q["one"] and abs(p["half"] - q["half"]) < 0.6:
                    if p["b"] == n and q["a"] == n:
                        pass
                    elif p["a"] == n and q["b"] == n:
                        p, q = q, p
                    elif p["one"]:
                        continue
                    elif p["b"] == n:
                        q = dict(q, a=q["b"], b=q["a"], pts=q["pts"][::-1])
                    elif q["b"] == n:
                        p, q = q, dict(p, a=p["b"], b=p["a"], pts=p["pts"][::-1])
                    else:
                        p = dict(p, a=p["b"], b=p["a"], pts=p["pts"][::-1])
                    new = dict(p, b=q["b"], half=min(p["half"], q["half"]), pts=p["pts"] + q["pts"][1:])
                    parts = [x for k, x in enumerate(parts) if k not in ks] + [new]
                    again = True
                    break
    # crossings where the middle is cut by a divider are several points close together: one junction
    long = lambda p: sum(math.dist(a, b) for a, b in zip(p["pts"], p["pts"][1:]))
    boss = {n: n for p in parts for n in (p["a"], p["b"])}

    def top(n):
        while boss[n] != n:
            n = boss[n]
        return n
    for p in parts:
        if long(p) < 19:
            boss[top(p["a"])] = top(p["b"])
    parts = [dict(p, a=top(p["a"]), b=top(p["b"])) for p in parts]
    parts = [p for p in parts if p["a"] != p["b"] or long(p) > 40]
    x0, y0, x1, y1 = (d["meta"][k] for k in ("x0", "y0", "x1", "y1"))
    edge = lambda p: min(p[0] - x0, x1 - p[0], p[1] - y0, y1 - p[1]) < 3
    where = {}
    out = set()
    for p in parts:
        where[p["a"]], where[p["b"]] = p["pts"][0], p["pts"][-1]
        out |= {n for n, q in ((p["a"], p["pts"][0]), (p["b"], p["pts"][-1])) if edge(q)}
    D = []                                                                     # directed: [part, forward?]
    for k, p in enumerate(parts):
        if p["one"] >= 0:
            D.append((k, 1))
        if p["one"] <= 0:
            D.append((k, 0))
    ends = lambda e: (parts[e[0]]["a"], parts[e[0]]["b"]) if e[1] else (parts[e[0]]["b"], parts[e[0]]["a"])
    while True:
        go = collections.defaultdict(list)
        for e in D:
            go[ends(e)[0]].append(e)
        keep = [e for e in D if ends(e)[1] in out or any(q[0] != e[0] for q in go[ends(e)[1]])]
        come = collections.defaultdict(list)
        for e in keep:
            come[ends(e)[1]].append(e)
        keep = [e for e in keep if ends(e)[0] in out or any(q[0] != e[0] for q in come[ends(e)[0]])]
        if len(keep) == len(D):
            break
        D = keep
    used, num, half = sorted({k for k, _ in D}), {}, collections.defaultdict(float)
    for k in used:
        for n in (parts[k]["a"], parts[k]["b"]):
            num.setdefault(n, len(num))
            half[n] = max(half[n], parts[k]["half"])
    at = collections.Counter(n for k in used for n in (parts[k]["a"], parts[k]["b"]))
    res = dict(nodes=[[r1(where[n][0]), r1(where[n][1]), r1(half[n]), int(n in out), at[n]] for n in num], parts=[])
    new = {k: i for i, k in enumerate(used)}
    for k in used:
        p = parts[k]
        lanes = {"primary": 3, "secondary": 2, "tertiary": 2 if p["one"] else 1}.get(p["cls"], 1)
        res["parts"].append([num[p["a"]], num[p["b"]], p["half"], lanes, int((k, 1) in D), int((k, 0) in D), {"primary": 3, "secondary": 2, "tertiary": 2}.get(p["cls"], 1)] + [r1(v) for q in p["pts"] for v in q])
    km = sum(math.dist(a, b) for k in used for a, b in zip(parts[k]["pts"], parts[k]["pts"][1:])) / 1000
    print("streets with traffic:", len(used), "parts,", len(num), "junctions,", len(D), "directions,", round(km, 1), "km; ways out of the map:", len(out & set(num)))
    return res


# ------------------------------------------------------------------ insides

def greedy(g):
    """A black and white picture as few rectangles."""
    g, out = g.copy(), []
    H, W = g.shape
    for y in range(H):
        x = 0
        while x < W:
            if not g[y, x]:
                x += 1
                continue
            b = x
            while b < W and g[y, b]:
                b += 1
            c = y + 1
            while c < H and g[c, x:b].all():
                c += 1
            g[y:c, x:b] = False
            out.append((x, y, b, c))
            x = b
    return out


class Watch(I.Floor):
    """Remembers what stands in the way at the height of a body."""
    seen = None

    def box(self, s0, t0, s1, t1, z0, z1, m, bottom=True):
        if self.seen is not None and z0 < self.z + 1.2 and z1 > self.z + 0.5 and m != "dado" and max(abs(s1 - s0), abs(t1 - t0)) > 0.06:
            leaf = min(abs(s1 - s0), abs(t1 - t0)) < 0.045 and m in ("wood", "metal")
            if not leaf:
                self.seen.append([r2(min(s0, s1)), r2(min(t0, t1)), r2(max(s0, s1)), r2(max(t0, t1))])
        super().box(s0, t0, s1, t1, z0, z1, m, bottom)


def shell(B):
    """The outer walls (0.3 m thick) with gaps at the doors."""
    X, Y = B["size"]
    out = []
    for side, L in (("s", X), ("e", Y), ("n", X), ("w", Y)):
        gaps = []
        for e in B["exits"]:
            on = dict(s=abs(e["t"]) < 0.6, n=abs(e["t"] - Y) < 0.6, w=abs(e["s"]) < 0.6, e=abs(e["s"] - X) < 0.6)[side]
            if on:
                m = e["s"] if side in "sn" else e["t"]
                gaps.append((m - e["width"] / 2, m + e["width"] / 2))
        a = 0.0
        for g0, g1 in sorted(gaps) + [(L, L)]:
            if g0 > a:
                out.append(dict(s=(a, 0, g0, 0.3), n=(a, Y - 0.3, g0, Y), w=(0, a, 0.3, g0), e=(X - 0.3, a, X, g0))[side])
            a = g1
    if B.get("yard"):
        a, b, c, d = 7.45, 7.45, X - 7.45, Y - 7.45
        out += [(a, b, c, b + 0.3), (a, d - 0.3, c, d), (a, b, a + 0.3, d), (c - 0.3, b, c, d)]
    return [[r2(v) for v in q] for q in out]


def insides(d, packer):
    data = json.load(open(os.path.join(HERE, "data", "interiors.json")))["buildings"]
    grid = np.load(os.path.join(HERE, "data", "uiu_shell.npz"))
    M = I.materials()
    M.update({k: plain("MAT_in_" + k, v) for k, v in MI.COLOURS.items()})
    kit = I.make_kit(M)
    for k, boxes in MI.furniture().items():
        me = Mesh(*M.values())
        for x, y, z, sx, sy, sz, m in boxes:
            me.box((x, y, z), (sx, sy, sz), 0, list(M).index(m), bottom=True)
        kit[k] = me.build("KIT_" + k, "ASSET_LIBRARY")

    def nodes(prefix, o):
        parts = collections.defaultdict(list)
        for m, q in triangles(o).items():
            parts[KIND.get(m, "plain")].append(q)
        return [(prefix + k, k, False, E.join(q), (0, 0)) for k, q in parts.items()]
    a, b = E.pack("in_kit", [n for k, o in kit.items() for n in nodes(k + "__", o)], packer, "-vpf")
    print("furniture:", len(kit), "kinds,", a, "triangles,", b // 1024, "KB")
    sizes = {**KIT, **MI.KIT}
    names, total, size = list(sizes), 0, 0
    for k, B in data.items():
        B["yard"] = k == "vatara_police"
        flat = dict(B, origin=(0, 0), u=(1, 0), v=(0, 1))                      # in the axes of the building: small numbers, exact
        out = dict(origin=[r2(v) for v in B["origin"]], u=[round(v, 6) for v in B["u"]], v=[round(v, 6) for v in B["v"]], size=B["size"] and [r2(v) for v in B["size"]], exits=[[e["name"], r2(e["s"]), r2(e["t"]), e["width"]] for e in B["exits"]], floors=[])
        I.Floor, keep = Watch, I.Floor
        for f, F in enumerate(B["floors"]):
            Watch.z, Watch.seen = F["z"], []
            me, _ = I.floor_mesh(k, flat, f, M)
            stop = [list(q) for q in dict.fromkeys(map(tuple, Watch.seen))]
            # the steps are not walls, the rails between the two flights are
            stop = [q for q in stop if not any(r["use"] == "stairs" and q[0] > r["rect"][0] + 0.02 and q[1] > r["rect"][1] + 0.02 and q[2] < r["rect"][2] - 0.02 and q[3] < r["rect"][3] - 0.02 for r in F["rooms"])]
            o = E.Caught(me, "x", "", None)
            tri, by = E.pack(f"in_{k}_{f:02d}", nodes("", o), packer, "-vpf")
            total, size = total + tri, size + by
            if k == "uiu":
                g = grid["solid"][f] if f == 0 else grid["solid"][f] | ~grid["floor"][f]
                stop += [[r2(x / 5 - 55), r2(y / 5 - 55), r2(b_ / 5 - 55), r2(c / 5 - 55)] for x, y, b_, c in greedy(g)]
            else:
                stop += shell(B) if f == 0 else [q for q in shell(dict(B, exits=[]))]
            things = []
            for kind, s, t, turn, z in F["items"]:
                w, h = KIT[kind]
                if turn % 180:
                    w, h = h, w
                if kind not in FLAT and z < 1.2:
                    things.append([r2(s - w / 2), r2(t - h / 2), r2(s + w / 2), r2(t + h / 2)])
            out["floors"].append(dict(z=F["z"], h=F["height"], rooms=[[r["name"], r["use"], *(r2(v) for v in r["rect"]), *(r.get("stair") or [])] for r in F["rooms"]],
                                      stop=[v for q in stop for v in q], things=[v for q in things for v in q], items=[v for i in F["items"] for v in (names.index(i[0]), r2(i[1]), r2(i[2]), i[3], i[4])]))
        I.Floor = keep
        path = os.path.join(E.WEB, "data", f"in_{k}.json")
        json.dump(out, open(path, "w"), separators=(",", ":"), ensure_ascii=False)
        print(" inside", k, len(B["floors"]), "floors,", os.path.getsize(path) // 1024, "KB of plan", flush=True)
    a, b, masjid = mosque(d["models"]["masjid"], M, names, sizes, packer, nodes)
    print("insides:", total + a, "triangles,", (size + b) // 1024, "KB")
    return dict(kinds=names, land=[LAND, LAND2, WALL, IN], list={**masjid, **{k: [r2(v) for v in B["origin"]] + [round(v, 6) for v in (*B["u"], *B["v"])] + ([r2(v) for v in B["size"]] if B["size"] else [0, 0]) for k, B in data.items()}})


def mosque(m, M, names, sizes, packer, nodes):
    """Masjid Al Mustafa: masjid_interior.py makes the rooms, here they are written like the others."""
    B, total, size, seen = MI.place(m), 0, 0, []
    out = dict(origin=[r2(v) for v in B["origin"]], u=[round(v, 6) for v in B["u"]], v=[round(v, 6) for v in B["v"]], size=[MI.S, MI.END], exits=[[e["name"], e["s"], e["t"], e["width"]] for e in MI.EXITS], floors=[])
    for f, z in enumerate(MI.LEVEL):
        Watch.z, Watch.seen = z, []
        me = Mesh(*M.values())
        fl = Watch(dict(origin=(0, 0), u=(1, 0), v=(0, 1)), me, M)
        rooms, H = MI.floor_mesh(fl, f)
        stop = [list(q) for q in dict.fromkeys(map(tuple, Watch.seen))]
        stop = [q for q in stop if not any(r["use"] == "stairs" and q[0] > r["rect"][0] + 0.02 and q[1] > r["rect"][1] + 0.02 and q[2] < r["rect"][2] - 0.02 and q[3] < r["rect"][3] - 0.02 for r in rooms)]
        if not f:
            stop += [[r2(v) for v in q] for q in MI.PILLARS]
        tri, by = E.pack(f"in_masjid_{f:02d}", nodes("", E.Caught(me, "x", "", None)), packer, "-vpf")
        total, size, items, things = total + tri, size + by, MI.things(f, H), []
        for kind, s, t, turn, dz in items:
            w, h = sizes[kind] if not turn % 180 else sizes[kind][::-1]
            if kind not in FLAT and dz < 1.2:
                things.append([r2(s - w / 2), r2(t - h / 2), r2(s + w / 2), r2(t + h / 2)])
        out["floors"].append(dict(z=z, h=r2(H), rooms=[[r["name"], r["use"], *(r2(v) for v in r["rect"]), *(r.get("stair") or [])] for r in rooms], stop=[v for q in stop for v in q], things=[v for q in things for v in q],
                                  items=[v for i in items for v in (names.index(i[0]), r2(i[1]), r2(i[2]), i[3], r2(i[4]))], people=[r2(v) for p in MI.people(f) for v in p]))
    json.dump(out, open(os.path.join(E.WEB, "data", "in_masjid.json"), "w"), separators=(",", ":"), ensure_ascii=False)
    print(" inside masjid", len(out["floors"]), "floors,", total, "triangles,", size // 1024, "KB", flush=True)
    return total, size, dict(masjid=[r2(v) for v in B["origin"]] + [round(v, 6) for v in (*B["u"], *B["v"])] + [MI.S, MI.END, [[r2(v) for v in q] for q in MI.BOXES]])


def masjid_ground(m):
    """How high you stand on the base and the steps of the mosque, in the axes of its plan. 0.4 m per pixel."""
    with bpy.data.libraries.load(os.path.join(HERE, "assets", "models", "landmarks.blend"), link=False) as (src, dst):
        dst.objects = ["LANDMARK_masjid"]
    me = dst.objects[0].data
    v = [tuple(p.co) for p in me.vertices]
    tree = BVHTree.FromPolygons(v, [tuple(p.vertices) for p in me.polygons if max(v[i][2] for i in p.vertices) < 2.02])
    (s0, s1), (t0, t1) = MI.AROUND
    ns, nt = round((s1 - s0) / 0.4), round((t1 - t0) / 0.4)
    a = np.zeros((nt, ns), np.uint8)
    for j in range(nt):
        for i in range(ns):
            s, t = s0 + (i + 0.5) * 0.4, t0 + (j + 0.5) * 0.4
            hit = tree.ray_cast(Vector((t + MI.X0, MI.Y1 - s, 2.3)), Vector((0, 0, -1)))
            if hit[0] is not None and hit[0].z + m["z"] > 0:
                a[j, i] = min(255, round((hit[0].z + m["z"]) * 100))
    print("ground of the mosque: heights", sorted(collections.Counter((a // 10 * 10).ravel().tolist()).items()))
    return dict(s=s0, t=t0, ns=ns, nt=nt, step=0.4, z=base64.b64encode(a.tobytes()).decode())


def uiu_ground(m):
    """How high you stand on the paving and steps around UIU: a picture with 0.4 m per pixel, 1 cm per grey step. And the edge of the building for cars."""
    with bpy.data.libraries.load(os.path.join(HERE, "assets", "models", "landmarks.blend"), link=False) as (src, dst):
        dst.objects = ["LANDMARK_uiu"]
    me = dst.objects[0].data
    v = [tuple(p.co) for p in me.vertices]
    tree = BVHTree.FromPolygons(v, [tuple(p.vertices) for p in me.polygons if min(v[i][2] for i in p.vertices) < 2.4])
    n, a = 280, np.zeros((280, 280), np.uint8)
    for j in range(n):
        for i in range(n):
            x, y, z = -56 + (i + 0.5) * 0.4, -56 + (j + 0.5) * 0.4, 1.6
            hit = tree.ray_cast(Vector((x, y, z)), Vector((0, 0, -1)))
            if hit[0] is not None and hit[0].z + m["z"] > 0:
                a[j, i] = min(255, round((hit[0].z + m["z"]) * 100))
    print("ground of UIU: heights", sorted(collections.Counter((a // 10 * 10).ravel().tolist()).items()))
    high = cv2.morphologyEx((a > 28).astype(np.uint8), cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
    c, s = math.cos(math.radians(m["turn"])), math.sin(math.radians(m["turn"]))
    edge = []
    for q in cv2.findContours(high, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[0]:
        if cv2.contourArea(q) > 60:
            p = [((i + 0.5) * 0.4 - 56, (j + 0.5) * 0.4 - 56) for i, j in cv2.approxPolyDP(q, 1.2, True)[:, 0].tolist()]
            edge.append([v for x, y in p + p[:1] for v in (r2(m["x"] + x * c + y * s), r2(m["y"] - x * s + y * c))])
    return dict(n=n, step=0.4, low=-56, z=base64.b64encode(a.tobytes()).decode()), edge


def main(d, packer, stops, cut):
    """cut: triangles() of export_web.py."""
    global triangles
    triangles = cut
    ground, edge = uiu_ground(d["models"]["uiu"])
    for k, B in json.load(open(os.path.join(HERE, "data", "interiors.json")))["buildings"].items():      # cars never go in, also not through an open door
        if B["size"]:
            (x, y), u, v, (X, Y) = B["origin"], B["u"], B["v"], B["size"]
            edge.append([r2(w) for s, t in ((0, 0), (X, 0), (X, Y), (0, Y), (0, 0)) for w in (x + u[0] * s + v[0] * t, y + u[1] * s + v[1] * t)])
    for a, b in (((0, -11.6), (6.0, -11.6)), ((10.5, -11.6), (25.9, -11.6)), ((6.0, -11.6), (6.6, -11.6)), ((6.6, -11.6), (6.65, -7.8)), ((9.1, -4.1), (9.2, -4.1)), ((14.0, -4.1), (14.1, -4.1))):      # police station: wall and gate of the yard, posts of the porch
        B = json.load(open(os.path.join(HERE, "data", "interiors.json")))["buildings"]["vatara_police"]
        stops.append([tuple(B["origin"][i] + B["u"][i] * s + B["v"][i] * t for i in (0, 1)) for s, t in (a, b)])
    B, (s, t) = MI.place(d["models"]["masjid"]), MI.AROUND
    spot = lambda p: tuple(B["origin"][i] + B["u"][i] * p[0] + B["v"][i] * p[1] for i in (0, 1))
    stops += [[spot(p) for p in line] for line in MI.outline()]
    edge.append([r2(w) for p in ((s[0], t[0]), (s[1], t[0]), (s[1], t[1]), (s[0], t[1]), (s[0], t[0])) for w in spot(p)])
    out = dict(streets=streets(d), strolls=d["strolls"], stop=[[r2(v) for p in ln for v in p] for ln in stops], inside=insides(d, packer), uiu=ground, masjid=masjid_ground(d["models"]["masjid"]), cars=edge, field=d["campus"]["field"], gates=[[g["x"], g["y"], g["turn"], g["width"]] for g in d["campus"]["gates"]])
    path = os.path.join(E.WEB, "data", "live.json")
    json.dump(out, open(path, "w"), separators=(",", ":"))
    print("live.json", os.path.getsize(path) // 1024, "KB")
