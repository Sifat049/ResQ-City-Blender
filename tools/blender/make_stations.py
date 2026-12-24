"""
Builds the outside of two small hospitals, and writes into map.json where these and the three buildings of tools/blender/city/landmark_details.py
(police station, fire station, Madani Hospital) stand.

    python tools/blender/make_stations.py node_modules/gltfpack/cli.js [maoshishu farazy]

Our own work. The windows are cut out of the photos that make_city.py made, so run that first. The outlines come from the map
(OpenStreetMap); the look of the houses is invented, only the names are real.
Output: models/out_<name>.glb and the list "own" in map.json: which building it is, where it stands, which way it looks, which rooms it has inside.
"""
import json
import math
import os
import subprocess
import sys

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

import make_uiu_inside as U
from make_uiu_inside import DARK, GREY, STEEL, centre, draw, flat, font, pic_sign
from make_places_inside import pic_cross, pic_flag

PI = math.pi
MAP = os.path.join(U.WEB, "data", "map.json")
IMG = os.path.join(U.WEB, "img")
# label: the name on the map; looks: which way the front looks (degrees clockwise from north; the wall nearest to it is taken); inside: which rooms; face: said to the player
# city: the outside comes from tools/blender/city/landmark_details.py; h: its height, door: metres from the middle of the front to the door (to the right, seen from the street)
HOUSES = dict(
    police=dict(label="Vatara Police Station", looks=350, inside="police", face="north", city=True, h=10, door=-3.2),
    fire=dict(label="Fire Service and Civil Defence Station Baridhara", looks=170, inside="fire", face="south", city=True, h=11, door=11.9),
    maoshishu=dict(label="Ma O Shishu Clinic", looks=169, inside="clinic", face="south"),
    madani=dict(label="Madani Hospital Ltd", looks=180, inside="clinic", face="south", city=True, h=20, door=1.3),
    farazy=dict(label="Farazy Hospital Limited", looks=351, inside="clinic", face="north"))
FL = 3.0


def bengali(text, w, h, bg, fg, size, sub=None, sub_size=40):
    """A sign with a Bangla line (when a Bangla font is there) and an English line."""
    if BANGLA is None:                                                      # no Bangla font on this computer: English only
        text, sub, size, sub_size = sub, None, int(sub_size * 1.7), 0
    big = ImageFont.truetype(BANGLA, size) if BANGLA else font(size)
    im = Image.new("RGB", (w, h), bg)
    d = ImageDraw.Draw(im)
    d.rectangle((6, 6, w - 7, h - 7), outline=fg, width=4)
    y = h * (0.5 if not sub else 0.36)
    d.text((w / 2, y), text, font=big, fill=fg, anchor="mm")
    if sub:
        d.text((w / 2, h * 0.76), sub, font=font(sub_size), fill=fg, anchor="mm")
    return np.asarray(im, np.float32)


def cut(name, x0, x1, z0, z1):
    """A piece of a front (metres) as a picture."""
    a = np.asarray(Image.open(os.path.join(IMG, name + ".webp")).convert("RGB"), np.float32)
    k = a.shape[1] / 12
    return a[int(a.shape[0] - z1 * k):int(a.shape[0] - z0 * k), int(x0 * k):int(x1 * k)]


def pic_glass(seed, w=256, h=256, warm=False):
    """A big pane: sky above, houses opposite below, a little light inside."""
    y = np.linspace(0, 1, h)[:, None, None]
    a = np.array((150, 178, 198)) * (1 - y) + np.array((58, 74, 84)) * y
    r = np.random.default_rng(seed)
    im = np.repeat(a, w, 1).astype(np.float32)
    x = 0
    while x < w:
        q, t = int(r.integers(16, 50)), int(h * r.uniform(0.42, 0.7))
        im[t:, x:x + q] = im[t:, x:x + q] * 0.72 + np.array((40, 44, 46)) * 0.28
        x += q
    if warm:
        im[int(h * 0.1):int(h * 0.16)] += 60
        im[int(h * 0.5):] += np.array((26, 20, 10))
    return cv2.GaussianBlur(im, (0, 0), 2.2)


class House:
    """A house of W x D metres; its front is the wall at y = -D/2. walls() draws one side with windows; doors and porches come on top."""
    def __init__(self, s, W, D, floors, wall, pics, trim, base=None):
        self.s, self.W, self.D, self.n, self.wall, self.pics, self.trim, self.base = s, W, D, floors, wall, pics, trim, base or wall
        self.H = floors * FL

    def side(self, k):
        """Goes to a side of the house: 0 front, 1 right, 2 back, 3 left. u along the wall (0 = middle), y < 0 is outside."""
        return self.s.at(*[(0, -self.D / 2), (self.W / 2, 0), (0, self.D / 2), (-self.W / 2, 0)][k], k * PI / 2)

    def panel(self, m, x0, x1, z0, z1, y=0.0):
        size = self.s.mats[m][1] if isinstance(m, str) else 1
        P = [self.s.w(x0, y), self.s.w(x1, y)]
        self.s.quad(m, [(*P[0], z0), (*P[1], z0), (*P[1], z1), (*P[0], z1)], [(x0 / size, -z0 / size), (x1 / size, -z0 / size), (x1 / size, -z1 / size), (x0 / size, -z1 / size)])

    def hole(self, m, x0, x1, z0, z1, a, b, c, d, pic, deep=0.18, hood=True, sill=True):
        """A piece of wall with one window a..b, c..d in it."""
        s = self.s
        for q in ((x0, a, z0, z1), (b, x1, z0, z1), (a, b, z0, c), (a, b, d, z1)):
            if q[1] - q[0] > 0.01 and q[3] - q[2] > 0.01:
                self.panel(m, *q)
        P = [s.w(a, deep), s.w(b, deep)]
        s.quad(pic, [(*P[0], c), (*P[1], c), (*P[1], d), (*P[0], d)])
        for x, z, sx, sz, k in ((a, (c + d) / 2, 0, d - c, "e"), (b, (c + d) / 2, 0, d - c, "w"), ((a + b) / 2, c, b - a, 0, "t"), ((a + b) / 2, d, b - a, 0, "b")):
            s.box((214, 210, 202), x, deep / 2, z, max(sx, 0.002), deep, max(sz, 0.002), skip="".join(v for v in "nsewtb" if v != k))
        if hood:
            s.box(self.trim, (a + b) / 2, -0.24, d + 0.1, b - a + 0.3, 0.5, 0.08)
        if sill:
            s.box(self.trim, (a + b) / 2, -0.05, c - 0.035, b - a + 0.16, 0.14, 0.07)

    def walls(self, k, skip=lambda i, f: False, ww=1.6, wz=(0.95, 2.35)):
        L = self.W if k % 2 == 0 else self.D
        n = max(1, round(L / 3.1))
        b = L / n
        r = np.random.default_rng(k + 5)
        with self.side(k):
            for i in range(n):
                x0 = -L / 2 + i * b
                for f in range(self.n):
                    m = self.base if f == 0 else self.wall
                    if skip(i, f):
                        continue
                    q = min(ww, b - 0.8)
                    self.hole(m, x0, x0 + b, f * FL, f * FL + FL, x0 + b / 2 - q / 2, x0 + b / 2 + q / 2, f * FL + wz[0], f * FL + wz[1], self.pics[int(r.integers(0, len(self.pics)))])
                    if f and r.random() < 0.16 and not (k == 0 and f == 1 and self.n == 3):
                        self.aircon(x0 + b / 2 + q / 2 + 0.1, f * FL + 0.35)
            for f in range(1, self.n + 1):
                self.s.box(self.trim, 0, -0.06, f * FL, L + 0.24, 0.14, 0.2)
        return n, b

    def aircon(self, x, z):
        self.s.box((226, 226, 222), x, -0.2, z + 0.28, 0.8, 0.32, 0.55)
        self.s.tube((60, 64, 68), x, -0.2, z, 0.01, 0.01, 4)
        for k in range(12):
            a = k * PI / 6
            self.s.box((90, 94, 98), x - 0.1 + 0.11 * math.cos(a), -0.366, z + 0.28 + 0.11 * math.sin(a), 0.06, 0.01, 0.06, skip="n")

    def roof(self, stair=True, tanks=2):
        s, W, D, H = self.s, self.W, self.D, self.H
        size = s.mats["roof"][1]
        P = [s.w(-W / 2, -D / 2), s.w(W / 2, -D / 2), s.w(W / 2, D / 2), s.w(-W / 2, D / 2)]
        s.quad("roof", [(*p, H) for p in P], [(p[0] / size, p[1] / size) for p in P])
        for x, y, sx, sy in ((0, -D / 2 + 0.08, W, 0.18), (0, D / 2 - 0.08, W, 0.18), (-W / 2 + 0.08, 0, 0.18, D), (W / 2 - 0.08, 0, 0.18, D)):
            s.box(self.wall, x, y, H + 0.5, sx, sy, 1.0, skip="b")
            s.box(self.trim, x, y, H + 1.03, sx + 0.1, sy + 0.1, 0.08)
        if stair:
            s.box(self.wall, W * 0.22, D * 0.2, H + 1.3, 3.4, 4.2, 2.6, skip="b")
            s.box(self.trim, W * 0.22, D * 0.2, H + 2.66, 3.9, 4.7, 0.14)
            s.box((90, 70, 54), W * 0.22, D * 0.2 - 2.12, H + 1.05, 0.9, 0.05, 2.0)
        for k in range(tanks):
            x, y = -W * 0.25 + k * 1.9, D * 0.24
            s.box((150, 146, 138), x, y, H + 0.4, 1.5, 1.5, 0.8, skip="b")
            s.tube((34, 36, 38), x, y, H + 0.8, 0.68, 1.25, 14, 0.62)
            s.tube((34, 36, 38), x, y, H + 2.05, 0.3, 0.14, 10)
        for k in range(3):
            s.box((206, 208, 206), W * 0.1 - k * 1.3, -D * 0.1, H + 0.45, 0.9, 0.5, 0.75, skip="b")

    def steps(self, x, w, n=3, col=(176, 172, 164)):
        for k in range(n):
            self.s.box(col, x, -0.45 - (n - 1 - k) * 0.3, (k + 0.5) * 0.12 + 0.0, w + (n - 1 - k) * 0.3, 0.9 + (n - 1 - k) * 0.0 + 0.3, 0.12, skip="b")


def flagpole(s, x, y, P, h=7.5):
    s.box((186, 182, 172), x, y, 0.2, 0.9, 0.9, 0.4, skip="b")
    s.tube((206, 208, 210), x, y, 0.4, 0.045, h, 8, 0.03)
    n = 6
    for i in range(n):                                                     # the flag in waves
        a, b = [(x + 0.05 + (i + k) * 0.3, y + 0.10 * math.sin((i + k) * 1.3)) for k in (0, 1)]
        A, B = s.w(*a), s.w(*b)
        z0, z1 = h - 0.9 - 0.02 * i, h + 0.2 - 0.02 * i
        uv = [(i / n, 1), ((i + 1) / n, 1), ((i + 1) / n, 0), (i / n, 0)]
        s.quad(P["flag"], [(*A, z0), (*B, z0), (*B, z1), (*A, z1)], uv)
        s.quad(P["flag"], [(*B, z0), (*A, z0), (*A, z1), (*B, z1)], [uv[1], uv[0], uv[3], uv[2]])


def hospital(s, W, D, P, floors=8, col=(38, 128, 128)):
    white = (238, 240, 238)
    h = House(s, W, D, floors, "plaster", P["win"], white, "marble")
    n = round(W / 3.1)
    e = n // 2 if n % 2 else n // 2 - 1
    strip = n - 1 if n < 7 else e
    for k in range(4):
        h.walls(k, (lambda i, f: f == 0 or i == strip) if k == 0 else lambda i, f: False, 1.9 if k == 0 else 1.5)
    b = W / n
    with h.side(0):
        # ground floor: glass from side to side, columns, a canopy where the ambulance stops
        for i in range(n):
            x0 = -W / 2 + i * b
            h.hole("marble", x0, x0 + b, 0, FL, x0 + 0.22, x0 + b - 0.22, 0.02 if i == e else 0.35, 2.55, P["door"] if i == e else P["shop"][i % 2], 0.25, False, False)
            s.box((190, 196, 198), x0 + b / 2, 0.2, 1.3, 0.06, 0.08, 2.5)
        c = -W / 2 + (e + 0.5) * b
        s.box(col, 0, -0.12, FL + 0.1, W + 0.2, 0.24, 0.8)
        w = min(6.4, W - 1.2)
        cc = max(-W / 2 + w / 2 + 0.3, min(W / 2 - w / 2 - 0.3, c))
        s.box(white, cc, -1.35, FL - 0.14, w, 2.7, 0.24)
        s.box(col, cc, -2.72, FL - 0.14, w + 0.04, 0.06, 0.28)
        for q in (-1, 1):
            s.tube((206, 210, 212), cc + q * (w / 2 - 0.3), -2.35, 0, 0.09, FL - 0.26, 10)
        s.box((190, 188, 182), cc, -1.4, 0.05, w, 2.8, 0.1, skip="b")
        s.frame(P["er"], cc, -2.76, FL - 0.72, min(3.4, w * 0.6), min(3.4, w * 0.6) * 0.2, 0, None, None, 0.03)
        for f in range(1, floors):                                         # the glass strip with the stairs, coloured fins beside the windows
            x0 = -W / 2 + strip * b
            h.hole("marble", x0, x0 + b, f * FL, f * FL + FL, x0 + 0.15, x0 + b - 0.15, f * FL + 0.05, f * FL + 2.95, P["glass"][f % 2], 0.1, False, False)
            s.box((90, 96, 102), x0 + b / 2, 0.05, f * FL + 1.5, 0.05, 0.1, 3.0, skip="tb")
            for i in range(n):
                if i != strip and i + 1 != strip:
                    s.box(col, -W / 2 + (i + 1) * b if i + 1 < n else W / 2 - 0.12, -0.14, f * FL + 1.5, 0.16, 0.3, 2.8)
        # the name on the roof and down the corner
        z = floors * FL
        nw = min(W * 0.9, 11.0)
        s.box(white, 0, -0.1, z + 1.15, nw + 0.3, 0.2, 1.9)
        s.frame(P["name"], 0, -0.21, z + 1.15, nw, nw * 0.15, 0, "corner", None, 0.012)
        s.box(white, W / 2 - 0.45 if strip != n - 1 else -W / 2 + 0.45, -0.75, z - 3.2, 0.22, 1.3, 1.3)
        for a in (PI / 2, -PI / 2):
            x = W / 2 - 0.45 if strip != n - 1 else -W / 2 + 0.45
            s.frame(P["cross"], x + (0.1 if a > 0 else -0.1), -0.75, z - 3.2, 1.2, 1.2, a, "corner", None, 0.02)
    h.roof()


def bake(s):
    """Soft light of the sky, one brightness per corner: dark under roofs and in corners. The sun itself is made by the game."""
    import bpy
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine, sc.cycles.samples, sc.cycles.use_denoising, sc.cycles.max_bounces = "CYCLES", 128, False, 2
    sc.world = bpy.data.worlds.new("w")
    sc.world.use_nodes = True
    sc.world.node_tree.nodes["Background"].inputs[0].default_value = (1, 1, 1, 1)
    q = np.array([p for (_, lt), v in s.parts.items() if lt == "corner" for p in v.p], np.float64)
    m = bpy.data.materials.new("m")
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value, b.inputs["Roughness"].default_value, b.inputs["Specular IOR Level"].default_value = (0.6, 0.6, 0.6, 1), 1, 0

    def mesh(name, a):
        me = bpy.data.meshes.new(name)
        me.from_pydata(a.reshape(-1, 3).tolist(), [], np.arange(len(a) * 4).reshape(-1, 4).tolist())
        me.materials.append(m)
        o = bpy.data.objects.new(name, me)
        sc.collection.objects.link(o)
        return o
    mesh("house", q)
    mesh("ground", np.array([[(-90, -90, -0.01), (90, -90, -0.01), (90, 90, -0.01), (-90, 90, -0.01)]], float))
    mid, side = q.mean(1, keepdims=True), np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 1])
    side /= np.maximum(np.linalg.norm(side, axis=1, keepdims=True), 1e-9)
    d = mid - q
    o = mesh("measure", q + d * np.minimum(0.45, 0.25 / np.maximum(np.linalg.norm(d, axis=2, keepdims=True), 1e-6)) + side[:, None] * 0.015)
    o.visible_diffuse = o.visible_glossy = o.visible_transmission = o.visible_shadow = o.visible_camera = False
    o.data.color_attributes.new("light", "FLOAT_COLOR", "CORNER")
    bpy.context.view_layer.objects.active = o
    o.select_set(True)
    bpy.ops.object.bake(type="DIFFUSE", pass_filter={"DIRECT", "INDIRECT"}, target="VERTEX_COLORS")
    C = np.empty(len(o.data.loops) * 4, np.float32)
    o.data.color_attributes[0].data.foreach_get("color", C)
    v = C.reshape(-1, 4, 4)[:, :, :3].mean(2)
    v = np.clip(0.42 + 0.58 * np.clip(v / 0.62, 0, 1) ** 0.8, 0, 1)
    return np.repeat(v[:, :, None], 3, 2)


def build(name, where, packer):
    s = U.Scene(MATS)
    pic = s.picture
    H = HOUSES[name]
    P = dict(win=[pic(cut("flats", *v)) for v in ((0.7, 2.3, 0.95, 2.35), (3.7, 5.3, 3.95, 5.35), (9.7, 11.3, 0.95, 2.35), (0.7, 2.3, 3.95, 5.35))], glass=[pic(pic_glass(k)) for k in (1, 2)],
             shop=[pic(pic_glass(k, warm=True)) for k in (3, 4)], door=pic(pic_glass(6, 384, 256, True)), flag=pic(pic_flag()))
    title, col = {"maoshishu": ("MA O SHISHU CLINIC", (196, 74, 118)), "madani": ("MADANI HOSPITAL LTD", (32, 118, 126)), "farazy": ("FARAZY HOSPITAL LTD", (40, 96, 160))}[name]
    bn = {"maoshishu": "মা ও শিশু ক্লিনিক", "madani": "মাদানী হাসপাতাল", "farazy": "ফরাজী হাসপাতাল"}[name]
    P.update(name=pic(bengali(bn, 1200, 180, (250, 250, 248), col, 82, title, 42)), cross=pic(pic_cross()), er=pic(pic_sign("EMERGENCY 24 h", (206, 36, 44), w=640, h=128, size=66)))
    picture = U.atlas(s)
    with s.at(0, 0, PI):
        hospital(s, where["w"], where["d"], P, where["h"] // 3, col)
    C = bake(s)
    pal = np.zeros((64, 64, 3), np.float32)
    for i, c in enumerate(s.colours):
        pal[i // 16 * 4:i // 16 * 4 + 4, i % 16 * 4:i % 16 * 4 + 4] = c
    images, prims, k = {"pics": U.jpg(picture, 84), "palette": cv2.imencode(".png", pal.astype(np.uint8)[:, :, ::-1])[1].tobytes()}, [], 0
    for (m, lt), q in s.parts.items():
        if m in MATS and m not in images:
            images[m] = U.jpg(MATS[m][0], 82)
        n = len(q.p)
        col_ = None
        if lt == "corner":
            col_, k = C[k:k + n], k + n
        prims.append(((lt or "glow") + ":" + m, m, None, np.array(q.p, np.float64), np.array(q.uv, np.float64), None, col_))
    os.makedirs(U.TMP, exist_ok=True)
    raw, out = os.path.join(U.TMP, f"out_{name}.glb"), os.path.join(U.WEB, "models", f"out_{name}.glb")
    U.write_glb(raw, prims, images, True)
    subprocess.run(["node", packer, "-i", raw, "-o", out, "-c", "-km", "-vp", "14", "-vt", "14", "-vc", "8"], check=True)
    print(name, sum(len(q.p) for q in s.parts.values()) * 2, "triangles", len(prims), "materials", os.path.getsize(out) // 1024, "KB", flush=True)


def places():
    """Where the houses stand; written into map.json as "own"."""
    d = json.load(open(MAP, encoding="utf-8"))
    out = []
    for name, h in HOUSES.items():
        lab = next(v for v in d["l"] if h["label"] in (v["en"], v["bn"]))

        def inside(b):
            p, c = [(b[k], b[k + 1]) for k in range(3, len(b) - 1, 2)], False
            for i in range(len(p)):
                (x, y), (u, v) = p[i], p[i - 1]
                if (y > lab["y"]) != (v > lab["y"]) and lab["x"] < (u - x) * (lab["y"] - y) / (v - y) + x:
                    c = not c
            return c
        i = next(k for k, b in enumerate(d["b"]) if inside(b))
        b = d["b"][i]
        p = [(b[k], b[k + 1]) for k in range(3, len(b) - 1, 2)]
        cx, cy = np.mean(p, 0)
        off = lambda k: abs((math.degrees(math.atan2((p[k][0] + p[(k + 1) % 4][0]) / 2 - cx, (p[k][1] + p[(k + 1) % 4][1]) / 2 - cy)) - h["looks"] + 180) % 360 - 180)
        edge = min(range(4), key=off)
        q = [p[(edge + k) % 4] for k in range(4)]
        w, dp = math.dist(q[0], q[1]), math.dist(q[1], q[2])
        mx, my = (q[0][0] + q[1][0]) / 2 - cx, (q[0][1] + q[1][1]) / 2 - cy
        turn = math.degrees(math.atan2(mx, my)) % 360
        n = math.sin(math.radians(turn)), math.cos(math.radians(turn))
        side = h.get("door", 0)                                               # n looks out of the house; seen from the street the right hand is at (-n.y, n.x)
        out.append(dict(id=name, b=i, x=round(float(cx), 2), y=round(float(cy), 2), turn=round(turn, 1), w=round(w, 2), d=round(dp, 2), h=h.get("h", b[0] * 3), face=h["face"], inside=h["inside"],
                        gate=[round(float(cx + n[0] * (dp / 2 + 1) - n[1] * side), 1), round(float(cy + n[1] * (dp / 2 + 1) + n[0] * side), 1)]))
        if h.get("city"):
            out[-1]["city"] = True
    d["own"] = out
    json.dump(d, open(MAP, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    return {o["id"]: o for o in out}


BANGLA = os.environ.get("BANGLA_FONT") if os.path.exists(os.environ.get("BANGLA_FONT", "")) else None      # e.g. NotoSansBengali-Bold.ttf (Google Fonts)
if __name__ == "__main__":
    where = places()
    load = lambda n: np.asarray(Image.open(os.path.join(IMG, n + ".webp")).convert("RGB"), np.float32)
    MATS = dict(cream=(flat((232, 222, 196), 256, 2.2, 1.5), 2.4), blue=(flat((120, 148, 182), 256, 2.0, 1.5), 2.4), plaster=(flat((236, 236, 230), 256, 2.0, 1.5), 2.4), marble=(flat((206, 208, 206), 256, 4, 3), 2.0),
                redbrick=(cut("bricks", 0.2, 0.7, 0.2, 0.8), 0.5), roof=(load("roof") * 0.72, 9.0))
    for n in sys.argv[2:] or [k for k, h in HOUSES.items() if not h.get("city")]:
        build(n, where[n], sys.argv[1])
