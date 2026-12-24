"""
Makes the pictures for the ordinary houses, the streets and the trees of the city.

    pip install bpy numpy pillow opencv-python-headless
    python tools/blender/make_city.py [name ...]        # writes src/main/resources/static/img/<name>.webp

Every house front is a real 3D scene: windows with frames, grilles, sun shades, balconies, washing lines, air conditioners,
shops with goods. Blender (Cycles) photographs it from the front with sun and sky, so the shadows and the depth are real, but the
game only draws a flat wall. One picture is 4 bays of 3 m and 2 floors of 3 m (12 x 6 m) and repeats without a seam.
The alpha channel of a front is not "how see-through" but "how much paint": the game gives only the painted wall the colour of the
house (world/buildings.js), so glass, steel and curtains keep their own colour.
"""
import math
import os
import sys

import cv2
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "..", "src", "main", "resources", "static", "img")
TMP = "/tmp/resq-city"
QUICK = bool(os.environ.get("QUICK"))


# ------------------------------------------------------------------ a small 3D kit
def fresh(w, h, W, H, sun=(52, 0, -38), power=3.2, sky=0.85, samples=96):
    """Empty scene with a camera that looks straight at the wall y = 0. W x H metres, w x h pixels."""
    import bpy
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples, sc.cycles.use_denoising = 12 if QUICK else samples, True
    sc.cycles.max_bounces = 5
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = w, h, 100
    sc.view_settings.view_transform = "Standard"
    sc.world = bpy.data.worlds.new("w")
    sc.world.use_nodes = True
    sc.world.node_tree.nodes["Background"].inputs[0].default_value = (0.75, 0.86, 1, 1)
    sc.world.node_tree.nodes["Background"].inputs[1].default_value = sky
    c = bpy.data.cameras.new("c")
    c.type, c.ortho_scale, c.clip_end = "ORTHO", max(W, H * w / h), 60
    o = bpy.data.objects.new("c", c)
    o.location, o.rotation_euler = (W / 2, -20, H / 2), (math.pi / 2, 0, 0)
    sc.collection.objects.link(o)
    sc.camera = o
    l = bpy.data.lights.new("sun", "SUN")
    l.energy, l.angle, l.color = power, 0.03, (1, 0.95, 0.86)
    o = bpy.data.objects.new("sun", l)
    o.rotation_euler = [math.radians(v) for v in sun]
    sc.collection.objects.link(o)
    return sc


class Kit:
    """Boxes, bars and sheets, collected per material and turned into Blender objects at the end."""
    def __init__(self):
        self.q, self.n = {}, 0

    def box(self, m, x0, x1, y0, y1, z0, z1):
        self.n += 1
        e = (self.n % 97) * 2e-5                                            # two faces in exactly the same place would turn black
        x0, x1, y0, y1, z0, z1 = x0 - e, x1 + e, y0 - e, y1 + e, z0 - e, z1 + e
        v = [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
        self.q.setdefault(m, []).append((v, [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]))

    def rod(self, m, a, b, r, n=8):
        a, b = np.array(a, float), np.array(b, float)
        d = (b - a) / np.linalg.norm(b - a)
        u = np.cross(d, (0, 0, 1) if abs(d[2]) < 0.9 else (1, 0, 0))
        u /= np.linalg.norm(u)
        w = np.cross(d, u)
        v = [tuple(p + r * (math.cos(t) * u + math.sin(t) * w)) for p in (a, b) for t in [2 * math.pi * k / n for k in range(n)]]
        self.q.setdefault(m, []).append((v, [(k, (k + 1) % n, n + (k + 1) % n, n + k) for k in range(n)] + [tuple(range(n)), tuple(range(2 * n - 1, n - 1, -1))]))

    def sheet(self, m, pts, faces):
        self.q.setdefault(m, []).append((pts, faces))

    def cloth(self, m, x0, x1, y, z0, z1, amp=0.03, waves=5, seed=0):
        """Something that hangs in folds: a curtain, a shirt on the line."""
        n = 24
        r = np.random.default_rng(seed)
        f = r.uniform(0, 6)
        v = [(x0 + (x1 - x0) * i / n, y + amp * math.sin(f + i / n * waves * 6.28) * (1.1 if z == z0 else 0.8), z) for z in (z0, z1) for i in range(n + 1)]
        self.sheet(m, v, [(i, i + 1, n + 2 + i, n + 1 + i) for i in range(n)])

    def build(self, sc, mats):
        import bpy
        for name, items in self.q.items():
            V, F = [], []
            for v, f in items:
                F += [tuple(i + len(V) for i in q) for q in f]
                V += v
            me = bpy.data.meshes.new(name)
            me.from_pydata(V, [], F)
            me.materials.append(mats(name))
            o = bpy.data.objects.new(name, me)
            sc.collection.objects.link(o)


def lin(c):
    return tuple((v / 255) ** 2.2 for v in c)


def material(name, spec, mask=False):
    """spec: colour, or dict(c=colour, rough=, metal=, dirt=, bump=, brick=, glow=, mix= glass)."""
    import bpy
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt, spec = m.node_tree, spec if isinstance(spec, dict) else dict(c=spec)
    n, li = nt.nodes, nt.links
    if mask:
        n.clear()
        e, o = n.new("ShaderNodeEmission"), n.new("ShaderNodeOutputMaterial")
        e.inputs[0].default_value = (1, 1, 1, 1) if spec.get("paint") else (0, 0, 0, 1)
        if spec.get("glass"):                                              # one looks through it at what is behind
            t = n.new("ShaderNodeBsdfTransparent")
            li.new(t.outputs[0], o.inputs[0])
        else:
            li.new(e.outputs[0], o.inputs[0])
        return m
    b = n["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*lin(spec["c"]), 1)
    b.inputs["Roughness"].default_value = spec.get("rough", 0.85)
    b.inputs["Metallic"].default_value = spec.get("metal", 0)
    if spec.get("glow"):
        b.inputs["Emission Color"].default_value, b.inputs["Emission Strength"].default_value = (*lin(spec["c"]), 1), spec["glow"]
    g = n.new("ShaderNodeNewGeometry")
    if spec.get("glass"):                                                  # half mirror of the sky, half a look into a dark room
        out = n["Material Output"]
        t, e, mx = n.new("ShaderNodeBsdfTransparent"), n.new("ShaderNodeEmission"), n.new("ShaderNodeMixShader")
        t.inputs[0].default_value = (*[v * 0.75 for v in (0.72, 0.8, 0.8)], 1)
        no, ra, mp = n.new("ShaderNodeTexNoise"), n.new("ShaderNodeValToRGB"), n.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (0.22, 1, 0.55)
        no.inputs["Scale"].default_value = 1.0
        no.inputs["Detail"].default_value = 1
        ra.color_ramp.elements[0].position, ra.color_ramp.elements[1].position = 0.3, 0.72
        ra.color_ramp.elements[0].color, ra.color_ramp.elements[1].color = (0.10, 0.145, 0.18, 1), (0.36, 0.49, 0.60, 1)
        li.new(g.outputs["Position"], mp.inputs[0])
        li.new(mp.outputs[0], no.inputs["Vector"])
        li.new(no.outputs[0], ra.inputs[0])
        li.new(ra.outputs[0], e.inputs[0])
        mx.inputs[0].default_value = spec["glass"]
        li.new(t.outputs[0], mx.inputs[1])
        li.new(e.outputs[0], mx.inputs[2])
        li.new(mx.outputs[0], out.inputs[0])
        return m
    col = None
    if spec.get("brick"):
        br, mp = n.new("ShaderNodeTexBrick"), n.new("ShaderNodeCombineXYZ")
        sp = n.new("ShaderNodeSeparateXYZ")
        li.new(g.outputs["Position"], sp.inputs[0])
        li.new(sp.outputs[0], mp.inputs[0])
        li.new(sp.outputs[2], mp.inputs[1])
        li.new(mp.outputs[0], br.inputs["Vector"])
        w, h = spec["brick"]
        br.inputs["Scale"].default_value = 1
        br.inputs["Brick Width"].default_value, br.inputs["Row Height"].default_value = w, h
        br.inputs["Mortar Size"].default_value = 0.006
        br.inputs["Color1"].default_value = (*lin(spec["c"]), 1)
        br.inputs["Color2"].default_value = (*lin([v * 0.8 for v in spec["c"]]), 1)
        br.inputs["Mortar"].default_value = (*lin(spec.get("joint", (150, 140, 128))), 1)
        col = br.outputs[0]
        bu = n.new("ShaderNodeBump")
        bu.inputs["Strength"].default_value, bu.inputs["Distance"].default_value = 0.6, 0.01
        bu.invert = True
        li.new(br.outputs[1], bu.inputs["Height"])
        li.new(bu.outputs[0], b.inputs["Normal"])
    if spec.get("dirt"):                                                   # rain has run down the wall: long, soft, dark streaks. The noise repeats every 12 m.
        im = bpy.data.images.get("dirt") or dirt_image()
        t, mp, cr = n.new("ShaderNodeTexImage"), n.new("ShaderNodeSeparateXYZ"), n.new("ShaderNodeCombineXYZ")
        t.image = im
        li.new(g.outputs["Position"], mp.inputs[0])
        for i, s in ((0, 1 / 12), (2, 1 / 6)):
            k = n.new("ShaderNodeMath")
            k.operation = "MULTIPLY"
            k.inputs[1].default_value = s
            li.new(mp.outputs[i], k.inputs[0])
            li.new(k.outputs[0], cr.inputs[0 if i == 0 else 1])
        li.new(cr.outputs[0], t.inputs[0])
        mx = n.new("ShaderNodeMixRGB")
        mx.blend_type = "MULTIPLY"
        mx.inputs[0].default_value = spec["dirt"]
        mx.inputs[1].default_value = (*lin(spec["c"]), 1)
        if col:
            li.new(col, mx.inputs[1])
        li.new(t.outputs[0], mx.inputs[2])
        col = mx.outputs[0]
    if col:
        li.new(col, b.inputs["Base Color"])
    return m


def tile_noise(w, h, sx, sy, seed):
    """Soft noise that repeats at the borders. sx, sy: size of the spots in pixels."""
    a = np.random.default_rng(seed).normal(0, 1, (h, w)).astype(np.float32)
    k = np.fft.fft2(a)
    fx, fy = np.fft.fftfreq(w), np.fft.fftfreq(h)
    k *= np.exp(-2 * math.pi ** 2 * ((fx * sx) ** 2 + (fy[:, None] * sy) ** 2))
    b = np.real(np.fft.ifft2(k))
    return ((b - b.mean()) / b.std()).astype(np.float32)


def dirt_image():
    import bpy
    w, h = 1024, 512
    v = 0.86 + 0.05 * tile_noise(w, h, 40, 60, 1) - 0.10 * np.clip(tile_noise(w, h, 5, 70, 2) - 0.6, 0, 3) + 0.025 * tile_noise(w, h, 1.2, 1.2, 3)
    v = np.clip(v, 0.3, 1)
    im = bpy.data.images.new("dirt", w, h, float_buffer=True)
    im.pixels.foreach_set(np.dstack([v, v * 0.985, v * 0.96, np.ones_like(v)])[::-1].astype(np.float32).ravel())
    return im


SPEC = {
    "paint": dict(c=(238, 238, 236), paint=1, dirt=1.0), "trim": dict(c=(232, 230, 224), paint=1, dirt=0.6), "concrete": dict(c=(168, 164, 156), dirt=1.0),
    "brick": dict(c=(160, 98, 78), brick=(0.25, 0.075), dirt=0.6), "tile": dict(c=(196, 188, 176), brick=(0.6, 0.3), joint=(150, 146, 138), dirt=0.6),
    "alu": dict(c=(186, 190, 192), rough=0.4, metal=0.4), "dark": dict(c=(52, 54, 58), rough=0.5), "steel": dict(c=(96, 98, 102), rough=0.5), "white": (232, 232, 230), "wood": dict(c=(112, 74, 46), rough=0.6),
    "green": dict(c=(62, 94, 74), rough=0.6), "glass": dict(c=(0, 0, 0), glass=0.42), "shade": dict(c=(0, 0, 0), glass=0.82), "room": (66, 62, 58), "lamp": dict(c=(238, 214, 170)), "ac": dict(c=(222, 222, 216), rough=0.5), "pipe": dict(c=(150, 148, 142)),
    "shutter": dict(c=(142, 150, 154), rough=0.45, metal=0.3, dirt=1.0), "shutter2": dict(c=(84, 118, 150), rough=0.45, dirt=1.0), "shutter3": dict(c=(160, 82, 62), rough=0.45, dirt=1.0), "floor": (150, 142, 130), "gap": (28, 28, 28),
}
CLOTH = [(196, 72, 60), (70, 110, 160), (226, 196, 120), (238, 236, 230), (92, 140, 104), (150, 96, 150), (214, 140, 90), (60, 70, 96)]
for _i, _c in enumerate(CLOTH):
    SPEC["cloth%d" % _i] = tuple(int(v * 0.72 + 45) for v in _c)
    SPEC["curtain%d" % _i] = dict(c=tuple(int(v * 0.5 + 95) for v in _c), glow=0.3)
GOODS = [(206, 52, 44), (240, 176, 40), (52, 120, 190), (64, 150, 84), (236, 232, 220), (150, 70, 130), (232, 110, 50), (40, 60, 90), (120, 82, 50)]
for _i, _c in enumerate(GOODS):
    SPEC["goods%d" % _i] = _c


def picture(sc, name, w, h):
    """Photographs the scene; returns RGB."""
    import bpy
    os.makedirs(TMP, exist_ok=True)
    f = os.path.join(TMP, name + ".png")
    sc.render.filepath = f
    bpy.ops.render.render(write_still=True)
    return cv2.imread(f)[:, :, ::-1]


def front(name, build, W=12.0, H=6.0, w=1024, h=512, bright=236, **light):
    """Renders a house front twice: the picture, and where the paint is."""
    import bpy
    k = Kit()
    build(k)
    sc = fresh(w, h, W, H, **light)
    cache = {}
    k.build(sc, lambda n: cache.setdefault(n, material(n, SPEC[n])))
    rgb = picture(sc, name, w, h).astype(np.float32)
    for o in sc.objects:
        if o.type == "MESH":
            o.data.materials[0] = cache.setdefault("mask " + o.name, material("mask " + o.name, SPEC[o.name.split(".")[0]], True))
    sc.cycles.samples, sc.cycles.use_denoising = 16, False
    a = picture(sc, name + "_mask", w, h)[:, :, 0]
    sun = a > 200
    if sun.sum() > 500:                                                     # the sunny paint becomes nearly white, so the colour of the house stays what it is
        rgb *= bright / np.percentile(rgb[sun].mean(1), 80)
    save(name, np.dstack([np.clip(rgb, 0, 255), a]))
    print(name, "paint", round(float((a > 128).mean()), 2), flush=True)


def save(name, a, q=82):
    os.makedirs(OUT, exist_ok=True)
    f = os.path.join(OUT, name + ".webp")
    Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).save(f, quality=q, method=6, exact=True)
    print(name, os.path.getsize(f) // 1024, "KB", flush=True)


# ------------------------------------------------------------------ parts of a front. The wall is y = 0, the street is at y < 0.
def wall(k, m, holes, x0=-3.0, x1=15.0, z0=-3.0, z1=9.0, t=0.22):
    """A wall with holes (x0, x1, z0, z1); the same holes repeat to the left, right, below and above the picture."""
    H = [(a + dx, b + dx, c + dz, d + dz) for a, b, c, d in holes for dx in (-12, 0, 12) for dz in (-6, 0, 6)]
    H = [q for q in H if q[1] > x0 and q[0] < x1 and q[3] > z0 and q[2] < z1]
    xs, zs = sorted({x0, x1, *[min(max(v, x0), x1) for q in H for v in q[:2]]}), sorted({z0, z1, *[min(max(v, z0), z1) for q in H for v in q[2:]]})
    for a, b in zip(xs, xs[1:]):
        for c, d in zip(zs, zs[1:]):
            x, z = (a + b) / 2, (c + d) / 2
            if not any(q[0] < x < q[1] and q[2] < z < q[3] for q in H):
                k.box(m, a, b, 0, t, c, d)


def everywhere(fn):
    """Calls fn(dx, dz) for the picture and its neighbours, so shadows from outside fall in too."""
    for dx in (-12, 0, 12):
        for dz in (-6, 0, 6):
            fn(dx, dz)


def window(k, x0, x1, z0, z1, seed, frame="alu", bars="v", glass="glass", panes=2, y=0.12):
    r = np.random.default_rng(seed)
    k.box("room", x0 - 0.3, x1 + 0.3, 1.5, 1.6, z0 - 0.3, z1 + 0.3)
    k.box("room", x0 - 0.3, x1 + 0.3, 0.22, 1.6, z1 + 0.1, z1 + 0.2)
    c = "curtain%d" % r.integers(0, len(CLOTH))
    if r.random() < 0.8:                                                   # curtains, more or less closed
        g = r.uniform(0.15, 0.5) * (x1 - x0)
        k.cloth(c, x0 + 0.02, x0 + g, y + 0.16, z0, z1, 0.025, 4, seed)
        k.cloth(c, x1 - g * r.uniform(0.6, 1.0), x1, y + 0.16, z0, z1, 0.025, 4, seed + 1)
    if r.random() < 0.3:
        k.box("lamp", x0 + (x1 - x0) * 0.3, x0 + (x1 - x0) * 0.8, 1.4, 1.5, z1 - 0.7, z1 - 0.1)
    k.box(glass, x0, x1, y + 0.02, y + 0.026, z0, z1)
    f = 0.045
    for a, b, c0, d in ((x0, x1, z0, z0 + f), (x0, x1, z1 - f, z1), (x0, x0 + f, z0, z1), (x1 - f, x1, z0, z1)):
        k.box(frame, a, b, y - 0.02, y + 0.05, c0, d)
    for i in range(1, panes):
        x = x0 + (x1 - x0) * i / panes
        k.box(frame, x - f / 2, x + f / 2, y - 0.01, y + 0.05, z0, z1)
    if bars:
        n = max(2, round((x1 - x0) / 0.13))
        for i in range(1, n):
            x = x0 + (x1 - x0) * i / n
            k.box("steel", x - 0.007, x + 0.007, 0.03, 0.044, z0, z1)
        for z in (z0 + 0.12, (z0 + z1) / 2, z1 - 0.12):
            k.box("steel", x0, x1, 0.028, 0.046, z - 0.009, z + 0.009)


def hood(k, x0, x1, z, d=0.5):
    k.box("trim", x0 - 0.12, x1 + 0.12, -d, 0, z, z + 0.08)


def sill(k, x0, x1, z):
    k.box("trim", x0 - 0.08, x1 + 0.08, -0.09, 0.12, z - 0.07, z)


def aircon(k, x, z):
    k.box("ac", x, x + 0.82, -0.36, -0.05, z, z + 0.55)
    for i in range(9):
        t0, t1 = i * 2 * math.pi / 9, 0
        k.rod("steel", (x + 0.3, -0.372, z + 0.275), (x + 0.3 + 0.21 * math.cos(t0), -0.372, z + 0.275 + 0.21 * math.sin(t0)), 0.006, 4)
    for r in (0.07, 0.14, 0.21):
        for i in range(20):
            a, b = i * 2 * math.pi / 20, (i + 1) * 2 * math.pi / 20
            k.rod("steel", (x + 0.3 + r * math.cos(a), -0.372, z + 0.275 + r * math.sin(a)), (x + 0.3 + r * math.cos(b), -0.372, z + 0.275 + r * math.sin(b)), 0.007, 4)
    k.box("dark", x, x + 0.06, -0.36, 0, z - 0.05, z)
    k.box("dark", x + 0.72, x + 0.78, -0.36, 0, z - 0.05, z)
    k.rod("pipe", (x + 0.8, -0.05, z + 0.3), (x + 0.95, -0.03, z - 0.7), 0.025)


def railing(k, x0, x1, z, y, h=0.95, m="steel", gap=0.11):
    n = round((x1 - x0) / gap)
    for i in range(n + 1):
        x = x0 + (x1 - x0) * i / n
        k.box(m, x - 0.009, x + 0.009, y - 0.009, y + 0.009, z, z + h)
    k.box(m, x0, x1, y - 0.025, y + 0.025, z + h - 0.04, z + h)
    k.box(m, x0, x1, y - 0.015, y + 0.015, z + 0.08, z + 0.11)


def balcony(k, x0, x1, z, seed, solid=False, deep=1.1):
    """The hole for it goes from z to z + 2.7. Slab outside, room door inside."""
    r = np.random.default_rng(seed)
    k.box("trim", x0 - 0.08, x1 + 0.08, -0.75, 0.0, z - 0.14, z)
    k.box("concrete", x0, x1, 0.0, deep, z - 0.14, z)
    k.box("paint", x0 - 0.2, x1 + 0.2, deep, deep + 0.1, z, z + 1e-3)
    d0 = x0 + 0.25 if r.random() < 0.5 else x1 - 1.15
    wall_in = [(x0 - 0.2, d0, z, z + 2.8), (d0 + 0.9, x1 + 0.2, z, z + 2.8), (d0, d0 + 0.9, z + 2.1, z + 2.8)]
    for a, b, c, d in wall_in:
        k.box("paint", a, b, deep, deep + 0.12, c, d)
    k.box("paint", x0 - 0.12, x0, 0.2, deep, z, z + 2.8)
    k.box("paint", x1, x1 + 0.12, 0.2, deep, z, z + 2.8)
    k.box("paint", x0 - 0.2, x1 + 0.2, 0.2, deep + 0.1, z + 2.7, z + 2.8)
    k.box("wood", d0, d0 + 0.9, deep + 0.05, deep + 0.09, z, z + 2.1)
    if solid:
        k.box("paint", x0 - 0.08, x1 + 0.08, -0.75, -0.65, z, z + 0.55)
        k.box("trim", x0 - 0.1, x1 + 0.1, -0.78, -0.62, z + 0.55, z + 0.62)
        railing(k, x0, x1, z + 0.6, -0.7, 0.42, gap=0.16)
    else:
        railing(k, x0 - 0.06, x1 + 0.06, z, -0.7)
    if r.random() < 0.75:                                                   # washing on the line
        k.rod("dark", (x0, -0.35, z + 1.95), (x1, -0.35, z + 1.95), 0.006, 4)
        x = x0 + 0.1
        while x < x1 - 0.4:
            w = r.uniform(0.28, 0.6)
            if r.random() < 0.8:
                k.cloth("cloth%d" % r.integers(0, len(CLOTH)), x, min(x + w, x1), -0.35, z + 1.95 - r.uniform(0.5, 1.0), z + 1.95, 0.03, 2, int(r.integers(0, 999)))
            x += w + r.uniform(0.05, 0.3)
    if r.random() < 0.6:                                                    # pots with plants
        for i in range(int(r.integers(2, 5))):
            x = x0 + 0.2 + i * 0.32
            k.box("goods8", x - 0.09, x + 0.09, -0.6, -0.42, z, z + 0.2)
            for j in range(14):
                t = r.uniform(0, 6.28)
                a, q = (x, -0.5, z + 0.2), (x + 0.22 * math.cos(t), -0.5 + 0.1 * math.sin(t), z + r.uniform(0.35, 0.65))
                k.rod("goods3", a, q, 0.014, 3)


# ------------------------------------------------------------------ the fronts
def flats(k):
    """Plain apartment house: one window per bay, sun shades, a few air conditioners, waste pipes."""
    holes = []
    for f in range(2):
        for b in range(4):
            holes.append((b * 3 + 0.7, b * 3 + 2.3, f * 3 + 0.95, f * 3 + 2.35) if b != 2 else (b * 3 + 1.05, b * 3 + 1.75, f * 3 + 1.55, f * 3 + 2.25))
    wall(k, "paint", holes)

    def one(dx, dz):
        for i, (a, b, c, d) in enumerate(holes):
            a, b, c, d = a + dx, b + dx, c + dz, d + dz
            window(k, a, b, c, d, i + 3, panes=2 if b - a > 1 else 1)
            hood(k, a, b, d + 0.06, 0.45)
            sill(k, a, b, c)
        for f in range(2):
            k.box("trim", dx, dx + 12, -0.05, 0, dz + f * 3 - 0.1, dz + f * 3 + 0.08)
        aircon(k, dx + 3.05, dz + 0.45)
        aircon(k, dx + 9.05 + 2.2, dz + 3.4)
        for x in (8.35, 8.5):
            k.rod("pipe", (dx + x, -0.09, dz - 0.01), (dx + x, -0.09, dz + 6), 0.05)
    everywhere(one)


def balconies(k):
    """Apartment house with a balcony in every second bay."""
    holes, kind = [], []
    for f in range(2):
        for b in range(4):
            if b % 2:
                holes.append((b * 3 + 0.35, b * 3 + 2.65, f * 3 + 0.12, f * 3 + 2.62))
            else:
                holes.append((b * 3 + 0.65, b * 3 + 2.35, f * 3 + 0.85, f * 3 + 2.4))
            kind.append(b % 2)
    wall(k, "paint", holes)

    def one(dx, dz):
        for i, (a, b, c, d) in enumerate(holes):
            a, b, c, d = a + dx, b + dx, c + dz, d + dz
            if kind[i]:
                balcony(k, a, b, c, i + 20, solid=i in (3, 5))
            else:
                window(k, a, b, c, d, i + 30, panes=3)
                hood(k, a, b, d + 0.06, 0.4)
                sill(k, a, b, c)
        aircon(k, dx + 6.05 + 2.3, dz + 0.5)
    everywhere(one)


def modern(k):
    """Newer house: wide windows without grilles, stone tiles between them, thin slabs that stick out."""
    holes = []
    for f in range(2):
        for b in range(4):
            holes.append((b * 3 + 0.25, b * 3 + (2.75 if b % 2 else 2.1), f * 3 + 0.55, f * 3 + 2.6))
    wall(k, "paint", holes)

    def one(dx, dz):
        for i, (a, b, c, d) in enumerate(holes):
            a, b, c, d = a + dx, b + dx, c + dz, d + dz
            window(k, a, b, c, d, i + 60, frame="dark", bars="", panes=3 if b - a > 2 else 2, glass="glass")
            railing(k, a, b, c, -0.02, 0.5, "dark", 0.14)
            if i % 4 in (0, 2):
                k.box("tile", b + 0.08, b + 0.85, -0.06, 0, dz + (i // 4) * 3 + 0.12, dz + (i // 4) * 3 + 3.0)
        for f in range(2):
            k.box("trim", dx, dx + 12, -0.38, 0, dz + f * 3 - 0.02, dz + f * 3 + 0.12)
        for x in (0, 6):
            k.box("trim", dx + x - 0.12, dx + x + 0.12, -0.38, 0, dz, dz + 6)
    everywhere(one)


def bricks(k):
    """Red brick house with white frames."""
    holes = [(b * 3 + 0.75, b * 3 + 2.25, f * 3 + 0.9, f * 3 + 2.4) for f in range(2) for b in range(4)]
    wall(k, "brick", holes)

    def one(dx, dz):
        for i, (a, b, c, d) in enumerate(holes):
            a, b, c, d = a + dx, b + dx, c + dz, d + dz
            window(k, a, b, c, d, i + 80, frame="white", panes=2)
            hood(k, a, b, d + 0.04, 0.42)
            sill(k, a, b, c)
        for f in range(2):
            k.box("concrete", dx, dx + 12, -0.06, 0, dz + f * 3 - 0.14, dz + f * 3 + 0.12)
        for b in range(4):
            k.box("concrete", dx + b * 3 - 0.15, dx + b * 3 + 0.15, -0.03, 0, dz, dz + 6)
        aircon(k, dx + 5.4, dz + 3.35)
    everywhere(one)


def office(k):
    """Office tower: bands of glass and painted bands."""
    k.box("paint", -3, 15, 0.0, 0.1, -3, 9)

    def one(dx, dz):
        for f in range(2):
            z = dz + f * 3
            k.box("room", dx, dx + 12, -0.05, -0.04, z + 0.9, z + 2.8)
            r = np.random.default_rng(f + 5)
            for b in range(8):
                if r.random() < 0.45:
                    k.box("white", dx + b * 1.5 + 0.05, dx + b * 1.5 + 1.45, -0.06, -0.05, z + 2.8 - r.uniform(0.4, 1.7), z + 2.8)
            k.box("shade", dx, dx + 12, -0.13, -0.125, z + 0.9, z + 2.8)
            for b in range(8):
                k.box("dark", dx + b * 1.5 - 0.03, dx + b * 1.5 + 0.03, -0.2, 0, z + 0.9, z + 2.8)
            for q in (0.9, 1.35, 2.8):
                k.box("dark", dx, dx + 12, -0.17, 0, z + q - 0.025, z + q + 0.025)
            k.box("trim", dx, dx + 12, -0.22, 0, z - 0.2, z + 0.86)
            for b in range(4):
                k.box("gap", dx + b * 3 - 0.008, dx + b * 3 + 0.008, -0.224, -0.21, z - 0.2, z + 0.86)
    everywhere(one)


def old(k):
    """Older house: wooden shutters, open passage with columns on every second floor."""
    holes = [(b * 3 + 0.9, b * 3 + 2.1, f * 3 + 0.8, f * 3 + 2.3) for f in range(2) for b in range(4)]
    wall(k, "paint", holes)

    def one(dx, dz):
        for i, (a, b, c, d) in enumerate(holes):
            a, b, c, d = a + dx, b + dx, c + dz, d + dz
            window(k, a, b, c, d, i + 100, frame="green", bars="v", panes=2)
            k.box("trim", a - 0.14, b + 0.14, -0.06, 0, d, d + 0.14)
            sill(k, a, b, c)
            if i % 3 != 1:                                                  # shutters, open to the sides
                for x in (a - 0.6, b + 0.04):
                    k.box("green", x, x + 0.56, -0.07, -0.03, c, d)
                    for j in range(13):
                        z = c + 0.08 + j * (d - c - 0.12) / 13
                        k.box("green", x + 0.05, x + 0.51, -0.095, -0.06, z, z + 0.035)
        for f in range(2):
            k.box("trim", dx, dx + 12, -0.12, 0, dz + f * 3 - 0.12, dz + f * 3)
            k.box("trim", dx, dx + 12, -0.18, 0, dz + f * 3, dz + f * 3 + 0.06)
        k.rod("pipe", (dx + 2.75, -0.08, dz - 0.01), (dx + 2.75, -0.08, dz + 6), 0.05)
    everywhere(one)


def shops(k):
    """Ground floor: four shops of 4 m, 3.6 m high. The sign boards are separate objects in the game."""
    r = np.random.default_rng(4)
    for n in range(-1, 5):
        x = n * 4.0
        k.box("concrete", x - 0.16, x + 0.16, -0.08, 0.4, 0, 3.6)
        k.box("concrete", x, x + 4, -0.02, 0.4, 2.75, 3.6)
        k.box("concrete", x, x + 4, -0.12, 0.3, 0, 0.12)
        kind = n % 4
        if kind in (0, 2):                                                  # closed: a rolling shutter
            m = "shutter" if kind == 0 else "shutter2"
            z = 0.12
            while z < 2.75:
                k.sheet(m, [(x + 0.16, 0.1, z), (x + 3.84, 0.1, z), (x + 3.84, 0.065, z + 0.045), (x + 0.16, 0.065, z + 0.045), (x + 3.84, 0.1, z + 0.09), (x + 0.16, 0.1, z + 0.09)], [(0, 1, 2, 3), (3, 2, 4, 5)])
                z += 0.09
            k.box("steel", x + 0.16, x + 3.84, 0.02, 0.1, 0.12, 0.2)
            k.box("dark", x + 1.9, x + 2.1, 0.0, 0.05, 0.2, 0.32)
        elif kind == 1:                                                     # grocery: open, full of goods
            k.box("cloth2", x + 0.16, x + 3.84, 2.4, 2.5, 0, 2.75)
            k.box("floor", x, x + 4, 0.1, 2.5, 0, 0.12)
            k.box("lamp", x + 0.8, x + 3.2, 1.2, 1.3, 2.66, 2.7)
            for s in range(6):
                z = 0.45 + s * 0.38
                k.box("wood", x + 0.2, x + 3.8, 1.5, 2.3, z - 0.03, z)
                u = x + 0.25
                while u < x + 3.7:
                    w, h = r.uniform(0.1, 0.24), r.uniform(0.16, 0.32)
                    k.box("goods%d" % r.integers(0, 9), u, u + w, 1.5, 1.7, z, z + h)
                    u += w + 0.02
            k.box("wood", x + 0.5, x + 2.9, 0.35, 0.85, 0.12, 0.95)
            for j in range(9):
                k.rod("goods%d" % (j % 7), (x + 0.65 + j * 0.25, 0.5, 0.95), (x + 0.65 + j * 0.25, 0.5, 1.2), 0.08, 10)
            for j in range(7):                                              # packets that hang from the top
                for z in range(4):
                    k.box("goods%d" % ((j * 3 + z) % 9), x + 0.35 + j * 0.5, x + 0.62 + j * 0.5, 0.15, 0.17, 2.5 - z * 0.2, 2.68 - z * 0.2)
            for j in range(3):                                              # sacks in front
                k.rod("cloth3", (x + 3.2 + (j % 2) * 0.32, 0.1 + j * 0.2, 0.12), (x + 3.2 + (j % 2) * 0.32, 0.1 + j * 0.2, 0.62), 0.17, 12)
        else:                                                               # glass front: pharmacy
            k.box("white", x + 0.16, x + 3.84, 1.9, 2.0, 0, 2.75)
            k.box("floor", x, x + 4, 0.1, 2.0, 0, 0.12)
            k.box("lamp", x + 0.4, x + 3.6, 0.8, 1.0, 2.64, 2.7)
            for s in range(7):
                z = 0.4 + s * 0.32
                k.box("white", x + 0.2, x + 3.8, 1.5, 1.9, z - 0.02, z)
                u = x + 0.25
                while u < x + 3.7:
                    w = r.uniform(0.06, 0.16)
                    k.box("goods%d" % r.choice([0, 2, 3, 4, 4, 4, 2]), u, u + w, 1.5, 1.6, z, z + r.uniform(0.1, 0.24))
                    u += w + 0.01
            k.box("white", x + 0.4, x + 2.4, 0.7, 1.1, 0.12, 1.05)
            k.box("glass", x + 0.16, x + 3.84, 0.06, 0.065, 0.12, 2.75)
            for a in (0.16, 1.4, 2.65, 3.78):
                k.box("alu", x + a, x + a + 0.06, 0.03, 0.09, 0.12, 2.75)
            for z in (0.12, 0.7, 2.1, 2.69):
                k.box("alu", x + 0.16, x + 3.84, 0.03, 0.09, z, z + 0.06)
            k.box("dark", x + 2.62, x + 2.66, -0.02, 0.0, 0.95, 1.4)


# ------------------------------------------------------------------ streets, seen from above (no 3D scene needed)
def ground(name, rgb, fn, n=512, q=80):
    save(name, np.array(rgb, np.float32) * (fn(n) if fn(n).ndim == 3 else fn(n)[:, :, None]), q)


def asphalt(n):
    """6 x 6 m of road: small stones and worn places."""
    v = 1 + 0.07 * tile_noise(n, n, 0.7, 0.7, 11) + 0.045 * tile_noise(n, n, 50, 50, 12) + 0.03 * tile_noise(n, n, 9, 9, 13)
    v += 0.10 * np.clip(tile_noise(n, n, 1.1, 1.1, 14) - 1.9, 0, 1)
    return v


def paving(n):
    """2.4 x 2.4 m of footpath: 30 cm concrete stones, each a little different."""
    m, s = 8, n // 8
    r = np.random.default_rng(21)
    a = np.kron(1 + r.normal(0, 0.05, (m, m)), np.ones((s, s))).astype(np.float32)
    y, x = np.mgrid[0:n, 0:n]
    e = np.minimum(np.minimum(x % s, s - 1 - x % s), np.minimum(y % s, s - 1 - y % s))
    a *= np.where(e < 1, 0.62, np.where(e < 3, 0.9 + 0.12 * ((x % s < 3) | (y % s < 3)), 1))
    return a * (1 + 0.035 * tile_noise(n, n, 1, 1, 22) + 0.05 * tile_noise(n, n, 30, 30, 23))


def grass_picture(n):
    g = tile_noise(n, n, 0.8, 2.4, 31) * 0.12 + tile_noise(n, n, 1.6, 1.0, 32) * 0.08 + tile_noise(n, n, 40, 40, 33) * 0.08
    dry = np.clip(tile_noise(n, n, 26, 26, 34) * 0.35 + 0.15, 0, 0.7)[:, :, None]
    return (np.array((104, 138, 66)) * (1 - dry) + np.array((150, 146, 86)) * dry) * (1 + g)[:, :, None]


def soil(n):
    v = 1 + 0.05 * tile_noise(n, n, 0.8, 0.8, 41) + 0.05 * tile_noise(n, n, 6, 6, 42) + 0.05 * tile_noise(n, n, 60, 60, 43)
    return v - 0.16 * np.clip(tile_noise(n, n, 1.7, 1.7, 44) - 2.0, 0, 1) + 0.12 * np.clip(tile_noise(n, n, 1.4, 1.4, 45) - 2.1, 0, 1)


def roof(n):
    """Flat roof: worn screed, seams, damp corners."""
    v = 1 + 0.03 * tile_noise(n, n, 1, 1, 51) + 0.05 * tile_noise(n, n, 45, 45, 52) + 0.03 * tile_noise(n, n, 12, 12, 53)
    y, x = np.mgrid[0:n, 0:n]
    return v * np.where((x % (n // 2) < 2) | (y % (n // 2) < 2), 0.82, 1)


def leaves():
    """Two bunches of leaves, side by side: a green one, and one with the red flowers of the krishnachura tree."""
    import bpy
    k, r, G = Kit(), np.random.default_rng(9), []
    for half in (0, 1):
        for i in range(330):
            a, d = r.uniform(0, 6.283), 0.93 * math.sqrt(r.random())
            d *= 0.82 + 0.18 * math.sin(a * 5 + half)                       # the edge of the bunch is not round
            x, z, y = half * 2 + 1 + d * math.cos(a) * 0.97, 1 + d * math.sin(a) * 0.97, r.uniform(-0.45, 0.45) * (1.1 - d)
            t, ln, w, up = a + r.normal(0, 0.8), r.uniform(0.13, 0.24), r.uniform(0.035, 0.06), r.uniform(-0.5, 0.9)
            c, n = math.cos(t), math.sin(t)
            tip, mid = (x + ln * c, y - ln * 0.4 * up, z + ln * n), (x + ln * 0.45 * c, y - ln * 0.3 * up - 0.02, z + ln * 0.45 * n)
            x0, x1 = half * 2 + 0.02, half * 2 + 1.98
            pts = [(min(max(p[0], x0), x1), p[1], min(max(p[2], 0.02), 1.98)) for p in ((x, y, z), (mid[0] - n * w, mid[1], mid[2] + c * w), tip, (mid[0] + n * w, mid[1], mid[2] - c * w), mid)]
            m = "leaf%d" % r.integers(0, 4) if half == 0 or r.random() < 0.52 else "flower%d" % r.integers(0, 2)
            k.sheet(m, pts, [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)])
    for i, c in enumerate([(74, 118, 44), (92, 136, 52), (58, 98, 40), (112, 150, 62)]):
        SPEC["leaf%d" % i] = dict(c=c, rough=0.6)
    SPEC["flower0"], SPEC["flower1"] = dict(c=(206, 60, 32), rough=0.7), dict(c=(230, 92, 40), rough=0.7)
    sc = fresh(1024, 512, 4, 2, sun=(48, 0, -20), power=3.4, sky=1.0)
    sc.render.film_transparent, sc.render.image_settings.color_mode = True, "RGBA"
    k.build(sc, lambda n: material(n, SPEC[n]))
    os.makedirs(TMP, exist_ok=True)
    sc.render.filepath = os.path.join(TMP, "leaves.png")
    bpy.ops.render.render(write_still=True)
    a = cv2.cvtColor(cv2.imread(sc.render.filepath, cv2.IMREAD_UNCHANGED), cv2.COLOR_BGRA2RGBA)
    solid = a[:, :, 3] > 128                                                # behind the leaves the picture is green too, so the edges do not get a black line
    fill = cv2.inpaint(a[:, :, :3], (~solid).astype(np.uint8), 5, cv2.INPAINT_TELEA)
    save("leaves", np.dstack([np.where(solid[:, :, None], a[:, :, :3], fill), a[:, :, 3]]), 84)


FRONTS = dict(flats=flats, balconies=balconies, modern=modern, bricks=bricks, office=office, old=old)
GROUND = dict(asphalt=((226, 226, 230), asphalt), paving=((224, 220, 212), paving), grass=((1, 1, 1), grass_picture), soil=((232, 224, 208), soil), roof=((226, 224, 218), roof))

if __name__ == "__main__":
    for name in sys.argv[1:] or [*FRONTS, "shops", "leaves", *GROUND]:
        if name in FRONTS:
            front(name, FRONTS[name])
        elif name == "shops":
            front("shops", shops, 16.0, 3.6, 2048, 460, samples=128, sky=1.1)
        elif name == "leaves":
            leaves()
        else:
            ground(name, *GROUND[name])
