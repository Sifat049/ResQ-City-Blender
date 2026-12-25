"""
Writes the Blender city for the three.js game. In this repository only its functions are used, by export_web.py (the website).

    python export_game.py <gltfpack/cli.js>          (needs: pip install bpy numpy opencv-python-headless pillow)

It runs the same generators as city_assembler.py, but instead of filling resq_city.blend it catches every mesh and writes
  static/models/city/<tile>.glb     houses of one 250 m square, column_row,: "walls" and "roofs", and "near" (balconies, sun shades, shop signs)
  static/models/city/lm_<name>.glb  police station, fire station, Madani Hospital
  static/models/city/ground.glb     fields, asphalt, lines, footpaths, kerbs, dividers, water, foot bridges
  static/models/city/props.glb      palm, debdaru, bushes, lamps, poles, benches, bins, road signs, bus shelters
  static/data/city_props.json       where the trees, lamps, poles ... stand
  static/img/city_*.webp            the pictures. The alpha of city_facade says where the wall is painted (as in world/buildings.js)
What the browser cannot do is left out: normal maps, mirrors, soft light. Small things on far roofs (pots, rings on tanks) are left out too.
"""
import collections
import json
import math
import os
import struct
import subprocess
import sys

import cv2
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..")]
sys.dont_write_bytecode = True
WEB = os.path.join(HERE, "..", "..", "..", "web")
TMP = "/tmp/resq-city-glb"

import city_kit                                                               # noqa: E402

_image = city_kit.image
city_kit.image = lambda name, data=False: _image(name if os.path.exists(os.path.join(city_kit.TEX, name + ".jpg")) else "soil_col", data)

CAUGHT, SCATTER = [], []


class Caught:
    """Stands for a Blender object."""
    def __init__(self, me, name, where, normals):
        self.name, self.where, self.normals = name, where, normals
        self.mats, self.v, self.n, self.uv, self.m, self.t = [m.name for m in me.mats], me.v, me.n, me.uv, me.m, me.t
        self.location = type("P", (), dict(x=0, y=0, z=0))()

    def __setitem__(self, k, v):
        pass


def catch(self, name, where, smooth=False, normals=None, **props):
    if not self.n:
        return None
    o = Caught(self, name, where, normals)
    if where != "ASSET_LIBRARY":
        CAUGHT.append(o)
    return o


city_kit.Mesh.build = catch
_tube = city_kit.Mesh.tube


def tube(self, p, q, r0, r1=None, n=8, mat=0, cap=False, tint=(1.0, 1.0, 1.0)):
    if getattr(self, "light", False):
        if abs(p[2] - q[2]) < 0.07 or n == 7:                                 # rings on the water tanks, flower pots
            return
        n = min(n, 7)
    _tube(self, p, q, r0, r1, n, mat, cap, tint)


city_kit.Mesh.tube = tube
import building_generator                                                     # noqa: E402
import environment_generator                                                  # noqa: E402
import landmark_details                                                       # noqa: E402
import road_generator                                                         # noqa: E402
import terrain_generator                                                      # noqa: E402
from game_plan import OWN, adapt                                              # noqa: E402

for m in (building_generator, environment_generator, landmark_details, road_generator, terrain_generator):
    m.Mesh = city_kit.Mesh
environment_generator.scatter = lambda name, where, kinds, spots, light=None: SCATTER.append((name, kinds, spots, light))
_top = building_generator.top_things


def top_things(b, me, *a):
    me.light = True
    _top(b, me, *a)
    me.light = False


building_generator.top_things = top_things
_building, HOUSE = building_generator.building, {}


def building(b, far, near, roofs, r):
    k = len(far.t)
    _building(b, far, near, roofs, r)
    HOUSE[round(b["pts"][0][0], 2), round(b["pts"][0][1], 2)] = (b, far.t[-1] if len(far.t) > k else (1, 1, 1))


building_generator.building = building

# ------------------------------------------------------------------ materials: which picture, or which plain colour (screen colours, 0-1)
PLAIN = dict(MAT_rail_metal=(0.24, 0.25, 0.26), MAT_tank_black=(0.10, 0.105, 0.11), MAT_solar=(0.10, 0.15, 0.30), MAT_steel=(0.62, 0.64, 0.65), MAT_plaster=(0.95, 0.94, 0.92), MAT_concrete=(0.72, 0.71, 0.68), MAT_steel_green=(0.24, 0.42, 0.35),
             MAT_bridge_roof=(0.40, 0.56, 0.62), MAT_road_paint=(0.80, 0.80, 0.76), MAT_kerb_grey=(0.66, 0.65, 0.62), MAT_water=(0.27, 0.38, 0.34), MAT_bark=(0.42, 0.34, 0.26), MAT_leaves=(0.38, 0.52, 0.20), MAT_leaves_inside=(0.20, 0.30, 0.12),
             MAT_leaves_light=(0.48, 0.58, 0.23), MAT_flowers_red=(0.80, 0.24, 0.10), MAT_lamp_steel=(0.55, 0.58, 0.60), MAT_dark_metal=(0.18, 0.19, 0.20), MAT_white_paint=(0.86, 0.86, 0.84), MAT_pole_concrete=(0.66, 0.64, 0.60), MAT_wood=(0.50, 0.33, 0.20),
             MAT_lamp_glass=(0.98, 0.97, 0.90), MAT_bin_green=(0.14, 0.42, 0.26), MAT_shelter_roof=(0.14, 0.44, 0.40), MAT_shelter_glass=(0.62, 0.74, 0.77),
             **{"MAT_lm_" + k: tuple(int(v[i:i + 2], 16) / 255 for i in (0, 2, 4)) for k, v in dict(cream="ece2c8", white="eeeeea", blue_glass="3f82c4", dark_glass="2a3840", alu="b9bec1", grill="3a3f40", red="b3201c", gate_grey="7d8f98",
                                                                                                    inside="17181a", step="4a4644", shutter="5f93ab", green="1d6b43", concrete="b5b0a5").items()})
IMAGE = dict(MAT_facades="city_facade", MAT_roofs="city_roof", MAT_tin_roofs="city_tin", MAT_signs="city_signs", MAT_asphalt="city_asphalt", MAT_pavers="city_pavers", MAT_kerb_yellow_black="city_kerb", MAT_divider_soil="city_lawn",
             MAT_field="city_field", MAT_lawn="city_lawn", MAT_town_ground="city_town", MAT_forecourt="city_paving", MAT_car_park="city_asphalt", MAT_path="city_pavers",
             MAT_lm_brick="city_brick", MAT_lm_signs="city_lm_signs", MAT_lm_tin="city_tin", MAT_lm_roof="city_roof")
SCALE = dict(MAT_field=8 / 32, MAT_lawn=8 / 32, MAT_town_ground=8 / 32, MAT_divider_soil=8 / 32)      # these pictures show 32 m
GROUND = dict(MAT_field=1, MAT_lawn=1, MAT_town_ground=1, MAT_water=2, MAT_car_park=3, MAT_path=3, MAT_forecourt=3, MAT_asphalt=4, MAT_road_paint=5)      # order of the thin sheets


def triangles(o, pick=None):
    """The faces of an object per material as corner lists: points, uv, normals, colours, triangles."""
    out = {}
    v, uv = np.array(o.v, np.float64), np.array(o.uv, np.float64)
    nr = np.array(o.normals, np.float64) if o.normals is not None else None
    k = 0
    for n, m, t in zip(o.n, o.m, o.t):
        name = o.mats[m]
        if name not in PLAIN and name not in IMAGE:
            raise SystemExit("No game material for " + name + " in " + o.name)
        q = out.setdefault(name, ([], [], []))
        q[0].append((k, n))
        q[1].append(t)
        k += n
    res = {}
    for name, (faces, tint, _) in out.items():
        idx = np.concatenate([np.arange(k, k + n) for k, n in faces])
        count = np.array([n for _, n in faces])
        start = np.concatenate([[0], np.cumsum(count)[:-1]])
        tri = np.concatenate([np.stack([np.full(n - 2, s), s + np.arange(1, n - 1), s + np.arange(2, n)], 1) for s, n in zip(start, count)])
        p = v[idx]
        if nr is not None:
            nn = nr[idx]
        else:
            a, b, c = p[start], p[start + 1], p[start + 2]
            f = np.cross(b - a, c - a)
            bad = np.linalg.norm(f, axis=1) < 1e-9
            if bad.any():
                e = p[np.minimum(start + 3, len(p) - 1)]
                f[bad] = np.cross(c - a, e - a)[bad]
            f /= np.maximum(np.linalg.norm(f, axis=1, keepdims=True), 1e-9)
            nn = np.repeat(f, count, 0)
        col = np.clip(np.repeat(np.array(tint, np.float64), count, 0), 0, 1) ** (1 / 2.2)
        if name in PLAIN:
            col = col * np.array(PLAIN[name])
        u = uv[idx] * SCALE.get(name, 1)
        res[name] = [p, u, nn, col, tri]
    return res


def join(parts):
    n, tri = 0, []
    for q in parts:
        tri.append(q[4] + n)
        n += len(q[0])
    return [np.concatenate([q[i] for q in parts]) for i in range(4)] + [np.concatenate(tri)]


def glb(path, nodes):
    """nodes: [(node name, material name, picture?, [p, uv, n, colour, tri], middle)]. y is up in glTF."""
    blob, views, acc, mats, meshes, out = bytearray(), [], [], [], [], []

    def accessor(a, kind, ctype, target=34962, norm=False, limits=False):
        while len(blob) % 4:
            blob.append(0)
        views.append(dict(buffer=0, byteOffset=len(blob), byteLength=a.nbytes, target=target))
        blob.extend(a.tobytes())
        acc.append(dict(bufferView=len(views) - 1, componentType=ctype, count=len(a), type=kind, **({"normalized": True} if norm else {}), **(dict(min=a.min(0).tolist(), max=a.max(0).tolist()) if limits else {})))
        return len(acc) - 1

    for node, mat, pic, (p, uv, n, c, tri), mid in nodes:
        up = lambda a: np.stack([a[:, 0], a[:, 2], -a[:, 1]], 1).astype(np.float32)
        at = dict(POSITION=accessor(up(p - np.array([*mid, 0])), "VEC3", 5126, limits=True), NORMAL=accessor(up(n), "VEC3", 5126),
                  COLOR_0=accessor((np.concatenate([np.clip(c, 0, 1), np.ones((len(c), 1))], 1) * 255).round().astype(np.uint8), "VEC4", 5121, norm=True))
        at["TEXCOORD_0"] = accessor(np.stack([uv[:, 0], 1 - uv[:, 1]], 1).astype(np.float32) if pic else np.zeros((len(p), 2), np.float32), "VEC2", 5126)
        mats.append(dict(name=mat, pbrMetallicRoughness=dict(metallicFactor=0)))
        meshes.append(dict(primitives=[dict(attributes=at, indices=accessor(tri.astype(np.uint32).reshape(-1), "SCALAR", 5125, 34963), material=len(mats) - 1)]))
        out.append(dict(name=node, mesh=len(meshes) - 1, translation=[mid[0], 0, -mid[1]]))
    j = json.dumps(dict(asset=dict(version="2.0"), scene=0, scenes=[dict(nodes=list(range(len(out))))], nodes=out, meshes=meshes, materials=mats, accessors=acc, bufferViews=views, buffers=[dict(byteLength=len(blob))]), separators=(",", ":")).encode()
    j += b" " * (-len(j) % 4)
    blob.extend(b"\0" * (-len(blob) % 4))
    with open(path, "wb") as f:
        f.write(struct.pack("<4sII", b"glTF", 2, 28 + len(j) + len(blob)) + struct.pack("<I4s", len(j), b"JSON") + j + struct.pack("<I4s", len(blob), b"BIN\0") + bytes(blob))


def pack(name, nodes, packer, *opt):
    os.makedirs(TMP, exist_ok=True)
    os.makedirs(os.path.join(WEB, "models", "city"), exist_ok=True)
    raw, out = os.path.join(TMP, name + ".glb"), os.path.join(WEB, "models", "city", name + ".glb")
    glb(raw, nodes)
    subprocess.run(["node", packer, "-i", raw, "-o", out, "-cc", "-kn", "-km", "-kv", *opt], check=True, capture_output=True)
    return sum(len(n[3][4]) for n in nodes), os.path.getsize(out)


# ------------------------------------------------------------------ pictures
def noise(n, s, seed):
    a = np.fft.fft2(np.random.default_rng(seed).normal(0, 1, (n, n)))
    f = np.fft.fftfreq(n)
    b = np.real(np.fft.ifft2(a * np.exp(-2 * math.pi ** 2 * s * s * (f ** 2 + f[:, None] ** 2))))
    return ((b - b.mean()) / b.std()).astype(np.float32)


def pictures():
    tex = lambda n, size=None: (lambda im: np.asarray(im.resize((size, size * im.height // im.width), Image.LANCZOS) if size else im, np.float32))(Image.open(os.path.join(city_kit.TEX, n + ".jpg")).convert("RGB"))

    def save(name, a, q=82):
        f = os.path.join(WEB, "img", name + ".webp")
        Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).save(f, quality=q, method=5, exact=True)
        print(name, a.shape, os.path.getsize(f) // 1024, "KB", flush=True)
    save("city_facade", np.dstack([tex("facade_col"), tex("facade_mat")[:, :, 0]]), 80)
    for n, size in (("roof", 512), ("tin", 512), ("signs", None), ("signs_landmarks", 2048), ("asphalt", 1024), ("pavers", 512), ("paving", 512), ("kerb", 256)):
        save("city_lm_signs" if n == "signs_landmarks" else "city_" + n, tex(n + ("" if n.startswith("signs") else "_col"), size))
    n = 416                                                                   # 1 m of brick wall: 4 bricks of 25 cm, 13 rows
    y, x = np.mgrid[0:n, 0:n]
    row = y // 32
    k = (x + (row % 2) * 52) % n
    tone = np.random.default_rng(4).uniform(0.82, 1.12, (13, 4))[row, k // 104]
    brick = np.array((0xa6, 0x59, 0x41)) * tone[:, :, None] + noise(n, 3, 8)[:, :, None] * 4
    save("city_brick", np.where(((k % 104 < 4) | (y % 32 < 4))[:, :, None], np.array((0x8f, 0x84, 0x78)), brick))
    N = 1024                                                                  # 32 m of land: four small pictures side by side, mixed by soft spots
    four = lambda n: np.tile(tex(n, N // 4), (4, 4, 1))
    grass, soil, ground = four("grass_col"), four("soil_col"), four("ground_col")
    big = noise(N, 60, 1) * 0.6 + noise(N, 18, 2) * 0.5 + noise(N, 6, 3) * 0.25
    f = lambda lo, hi: np.clip((big - lo) / (hi - lo), 0, 1)[:, :, None]
    shade = 1 + 0.05 * noise(N, 90, 4)[:, :, None]
    save("city_field", (grass * (1 - f(0.1, 0.9)) + soil * f(0.1, 0.9)) * shade)
    save("city_lawn", (grass * (1 - f(1.1, 1.9)) + soil * f(1.1, 1.9)) * shade * np.array((0.96, 1.0, 0.9)))
    save("city_town", (ground * (1 - f(0.5, 1.3)) + soil * f(0.5, 1.3)) * shade)


# ------------------------------------------------------------------ everything
def main():
    packer = sys.argv[1]
    pictures()
    outlines = json.load(open(os.path.join(HERE, "..", "outlines.json")))
    d = adapt(city_kit.load_layout(), json.load(open(os.path.join(WEB, "data", "map.json"), encoding="utf-8"))["r"], outlines)
    city_kit.new_scene()
    d["buildings"] = [b for b in d["buildings"] if b["lm"] not in ("ma_o_shishu", "farazy_hospital")]      # own models: tools/blender/make_stations.py
    building_generator.build(d)
    lm, mats = {b["lm"]: b for b in d["buildings"] if b["lm"]}, landmark_details.materials()
    for name, k in dict(police="vatara_police", fire="baridhara_fire", madani="madani_hospital").items():      # one file each: the game hides it when you go in
        me, parts = getattr(landmark_details, k)(lm[k], mats), collections.defaultdict(list)
        for m, q in triangles(Caught(me, "lm", "", None)).items():
            parts[m if m in IMAGE else "plain"].append(q)
        print(name, *pack("lm_" + name, [("walls", IMAGE.get(m, m), m in IMAGE, join(q), (0, 0)) for m, q in parts.items()], packer, "-vpf", "-vtf"), "triangles, bytes")
    HOUSE[round(lm["unimart"]["pts"][0][0], 2), round(lm["unimart"]["pts"][0][1], 2)] = (lm["unimart"], (0.85, 0.85, 0.82))
    landmark_details.unimart(lm["unimart"], mats).build("BLD_walls_{:02d}_{:02d}".format(int((lm["unimart"]["x"] - d["meta"]["x0"]) // 250), int((lm["unimart"]["y"] - d["meta"]["y0"]) // 250)), "")
    tiles, x0, y0, T = collections.defaultdict(lambda: collections.defaultdict(list)), d["meta"]["x0"], d["meta"]["y0"], d["meta"]["tile"]
    group = dict(BLD_walls="walls", BLD_roofs="roofs", BLD_detail="near")
    for o in CAUGHT:
        k = o.name.rsplit("_", 2)
        if k[0] in group:
            t, g = k[1] + "_" + k[2], group[k[0]]
        else:                                                                 # the name of a landmark on its wall
            x, y = np.mean(o.v, 0)[:2]
            t, g = f"{int((x - x0) // T):02d}_{int((y - y0) // T):02d}", "near"
        for m, q in triangles(o).items():
            tiles[t][g, m if m in IMAGE else "plain"].append(q)
    index, tri, size = {}, 0, 0
    for t, parts in sorted(tiles.items()):
        i, j = map(int, t.split("_"))
        mid = (round(x0 + (i + 0.5) * T, 1), round(y0 + (j + 0.5) * T, 1))
        a, b = pack(t, [(g, IMAGE.get(m, m), m in IMAGE, join(q), mid) for (g, m), q in sorted(parts.items())], packer, "-vp", "16", "-vtf")
        index[t], tri, size = list(mid), tri + a, size + b
    # for the plain blocks that stand in until a square is loaded: its number (column * 100 + row) and its paint
    path = os.path.join(WEB, "data", "map.json")
    m = json.load(open(path, encoding="utf-8"))
    m["c"] = []
    for b in m["b"]:
        h = HOUSE.get((b[3], b[4]))
        c = [round(255 * min(1, max(0, v)) ** (1 / 2.2)) for v in h[1]] if h else [220, 212, 196]
        m["c"] += [int((h[0]["x"] - x0) // T) * 100 + int((h[0]["y"] - y0) // T) if h else -1, c[0] << 16 | c[1] << 8 | c[2]]
    json.dump(m, open(path, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("map.json: houses without a Blender model:", m["c"][::2].count(-1), "(3 of landmark_details.py, 2 hospitals, 3 landmarks)")
    print("houses:", len(index), "squares,", tri, "triangles,", size // 1024, "KB", flush=True)

    CAUGHT.clear()
    terrain_generator.build(d)
    road_generator.build(d)
    parts, order = collections.defaultdict(list), {}
    for o in CAUGHT:
        if o.name.startswith(("OUTSIDE", "GROUND_under", "GROUND_water_banks")):
            continue
        for m, q in triangles(o).items():
            if m == "MAT_water":                                              # people can walk everywhere in the game, so the water is not deep
                q[0][:, 2] = 0.0
            lay = GROUND.get(m, 0)
            if m in ("MAT_pavers", "MAT_divider_soil"):
                lay = 0
            k = m if m in IMAGE else "plain" if m != "MAT_water" else "water"
            if lay:
                parts["sheet%d" % lay, k].append(q)
                continue
            mid = q[0][q[4]].mean(1)                                          # kerbs and footpaths in squares of 500 m, so far ones are not drawn
            cell = np.floor(mid[:, :2] / 500).astype(int)
            for c in np.unique(cell, axis=0):
                t = q[4][(cell == c).all(1)]
                use, inv = np.unique(t, return_inverse=True)
                parts["solid_%d_%d" % tuple(c), k].append([*(a[use] for a in q[:4]), inv.reshape(-1, 3)])
    a, b = pack("ground", [(g, IMAGE.get(m, m), m in IMAGE, join(q), (0, 0)) for (g, m), q in sorted(parts.items())], packer, "-vpf", "-vtf")
    print("ground:", a, "triangles,", b // 1024, "KB", flush=True)

    # trees, lamps, poles ...
    CAUGHT.clear()
    environment_generator.vegetation(d)
    environment_generator.furniture(d)
    nodes, put = [], {}

    def model(name, o, tint=(1, 1, 1)):
        parts = collections.defaultdict(list)
        for m, q in triangles(o).items():
            parts[m if m in IMAGE else "plain"].append(q)
        for m, q in parts.items():
            nodes.append((name, IMAGE.get(m, m), m in IMAGE, join(q), (0, 0)))

    def thin(o, k):
        """The same tree for far away: every k-th leaf, but bigger."""
        c, at = Caught.__new__(Caught), 0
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

    r2 = lambda v, k=2: round(float(v), k)
    LEAF = dict(rain="broad", mango="round", krishnachura="flower", young="young")      # these four are the leafy trees of world/street-furniture.js
    for name, kinds, spots, light in SCATTER:
        if name == "ASSET_traffic_signals":                                   # the game has its own lamp that really works (world/signal.js)
            continue
        for i, o in enumerate(kinds):
            base = o.name.replace("far_", "").replace("_tree", "").replace("_b", "").replace("_c", "")
            key = next((v for k, v in LEAF.items() if base.startswith(k)), base)
            if name.startswith("VEG") and key not in LEAF.values() and key not in put:
                model(key, light[i])
                if key != "bush":
                    model(key + "_far", thin(light[i], 6 if key == "debdaru" else 5))
            elif not name.startswith("VEG"):
                key = o.name if not o.name.startswith("sign_") else "sign_" + "abcdefgh"[int(o.name[5:])]
                model(key, o)
            put.setdefault(key, []).extend([r2(s["p"][0]), r2(s["p"][1]), r2(s["p"][2]), r2(s["rot"][2]), r2(s.get("scale", 1))] for s in spots if s.get("kind", 0) == i)
    for o in CAUGHT:                                                          # shelters, direction boards: stand where they are
        if o.name != "ASSET_cables":
            model("fixed", o)
    p = sorted(lm["vatara_police"]["pts"], key=lambda q: -q[1])[:2]            # the wall of the police yard (landmark_details.py): nobody walks through it, only through the gate
    f = landmark_details.Side(None, max(p), min(p))
    put["wall"] = [[r2(v) for v in f.at(s, 0, 11.6)[:2]] for s in np.arange(0, f.L, 0.35) if not f.L * 0.4 - 4.0 < s < f.L * 0.4 + 4.0]
    a, b = pack("props", nodes, packer, "-vpf", "-vtf")
    json.dump(dict(tiles=index, put=put, wires=[[r2(v) for v in w] for w in d["wires"]]), open(os.path.join(WEB, "data", "city_props.json"), "w"), separators=(",", ":"))
    print("props:", a, "triangles,", b // 1024, "KB", {k: len(v) for k, v in put.items()})


if __name__ == "__main__":
    raise SystemExit("This part belongs to the game. For the website run: python export_web.py <gltfpack/cli.js>")
