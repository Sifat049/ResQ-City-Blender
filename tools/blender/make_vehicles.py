"""
Builds every vehicle of ResQ City in Blender and writes one file: vehicles.glb

    pip install bpy                              (Blender as a Python module), then
    python tools/blender/make_vehicles.py        (from the project folder)
or, with the normal Blender program:
    blender -b -P tools/blender/make_vehicles.py

The models are our own work: this script draws them from numbers, no downloaded model is used.

Each vehicle becomes three objects in the file:
    sedan        the body, near version (without wheels)
    sedan_wheel  one wheel, its centre at 0,0,0 (the game puts it on every axle and turns it)
    sedan_far    body and wheels in one simple mesh, for vehicles that are far away
Colours: the name of a material ends with its colour ("glass_22303b"). "paint" and "paint2" get
their colour in the game, so one model gives white, red, blue ... cars.
Sizes, wheels and lamps are saved as custom properties, so the game does not repeat the numbers.

Axes used here are the axes of the game: x = side, y = up, z = forward (Blender: x, -z, y).
"""
import math
import os
import sys

import bpy                 # first: it makes the other Blender modules available
import bmesh

HERE = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()
OUT = os.path.join(HERE, "..", "..", "src", "main", "resources", "static", "models", "vehicles.glb")

GLASS, BLACK, CHROME, TYRE, RIM = "glass_22303b", "black_161616", "chrome_c9ced3", "tyre_161616", "rim_b9bec4"
LAMP, RED, AMBER, WHITE, PLATE, GREY = "lamp_f7f5ea", "red_b3121b", "amber_ffa21a", "white_f4f4f4", "plate_f3f3f3", "grey_9aa0a6"


def B(x, y, z):
    return (x, -z, y)


def material(name):
    m = bpy.data.materials.get(name)
    if m is None:
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        m.use_backface_culling = True
    return m


class Model:
    """Collects simple shapes and joins them into one mesh. near=False leaves the small parts out."""

    def __init__(self, near):
        self.near, self.bm, self.mats = near, bmesh.new(), []

    def slot(self, mat):
        if mat not in self.mats:
            self.mats.append(mat)
        return self.mats.index(mat)

    def add(self, verts, faces, mat, smooth=False):
        vs = [self.bm.verts.new(B(*v)) for v in verts]
        out = []
        for f in faces:
            m = mat
            if isinstance(f, tuple) and isinstance(f[-1], str):
                m, f = f[-1], f[:-1]
            try:
                q = self.bm.faces.new([vs[i] for i in f])
            except ValueError:
                continue
            q.material_index, q.smooth = self.slot(m), smooth
            out.append(q)
        return out

    def box(self, mat, x, y, z, w, h, d, taper=0.0, rx=0.0):
        """A box; taper makes the top narrower (0.1 = 10 %), rx leans it forward or back."""
        v = []
        for sy in (-1, 1):
            k = 1 - (taper if sy > 0 else 0)
            for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                py, pz = sy * h / 2, sz * d / 2 * k
                v.append((x + sx * w / 2 * k, y + py * math.cos(rx) - pz * math.sin(rx), z + py * math.sin(rx) + pz * math.cos(rx)))
        self.add(v, [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)], mat)

    def both(self, mat, x, *a, **k):
        self.box(mat, x, *a, **k)
        self.box(mat, -x, *a, **k)

    def tube(self, mat, axis, x, y, z, r, length, n=12):
        """A cylinder along x, y or z."""
        v = []
        for s in (-1, 1):
            for i in range(n):
                a = 2 * math.pi * i / n
                p, q = r * math.cos(a), r * math.sin(a)
                v.append({"x": (x + s * length / 2, y + p, z + q), "y": (x + q, y + s * length / 2, z + p), "z": (x + p, y + q, z + s * length / 2)}[axis])
        self.add(v, [tuple(range(n - 1, -1, -1)), tuple(range(n, 2 * n))], mat)
        self.add(v, [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)], mat, True)

    def rod(self, mat, a, b, r, n=6):
        """A round bar between two points."""
        d = [b[i] - a[i] for i in range(3)]
        l = math.sqrt(sum(c * c for c in d)) or 1
        d = [c / l for c in d]
        h = (0, 1, 0) if abs(d[1]) < 0.9 else (1, 0, 0)
        u = [h[1] * d[2] - h[2] * d[1], h[2] * d[0] - h[0] * d[2], h[0] * d[1] - h[1] * d[0]]
        k = math.sqrt(sum(c * c for c in u))
        u = [c / k for c in u]
        w = [d[1] * u[2] - d[2] * u[1], d[2] * u[0] - d[0] * u[2], d[0] * u[1] - d[1] * u[0]]
        v = [tuple(p[j] + r * (math.cos(2 * math.pi * i / n) * u[j] + math.sin(2 * math.pi * i / n) * w[j]) for j in range(3)) for p in (a, b) for i in range(n)]
        self.add(v, [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)], mat, True)

    def ring(self, mat, x, y, z, r, t, n=20, m=6):
        """A thin tyre or rim (torus) that rolls along z."""
        v = [(x + t * math.sin(2 * math.pi * j / m), y + (r + t * math.cos(2 * math.pi * j / m)) * math.cos(2 * math.pi * i / n),
              z + (r + t * math.cos(2 * math.pi * j / m)) * math.sin(2 * math.pi * i / n)) for i in range(n) for j in range(m)]
        self.add(v, [(i * m + j, i * m + (j + 1) % m, ((i + 1) % n) * m + (j + 1) % m, ((i + 1) % n) * m + j) for i in range(n) for j in range(m)], mat, True)

    def loft(self, mat, stations, lower=None):
        """
        A car body: cross-sections from the back to the front, joined with a smooth skin.
        station = (z, bottom, belt, top, half width at the belt, half width at the top)
        """
        v, half = [], 6
        for z, y0, yb, yt, wb, wt in stations:
            ys = [(wb * 0.90, y0), (wb * 0.985, y0 + (yb - y0) * 0.28), (wb, y0 + (yb - y0) * 0.7), (wb * 0.985, yb), (wt, yt - (yt - yb) * 0.12 - 0.012), (wt * 0.86, yt)]
            ring = [(x, y, z) for x, y in ys] + [(-x, y, z) for x, y in reversed(ys)]
            v += ring
        n, k = 2 * half, len(stations)
        f = []
        for s in range(k - 1):
            for i in range(n):
                q = (s * n + i, s * n + (i + 1) % n, (s + 1) * n + (i + 1) % n, (s + 1) * n + i)
                f.append(q + ((lower if lower and i in (0, n - 2) else BLACK if i == n - 1 else mat),))
        f.append(tuple(range(n)) + (mat,))
        f.append(tuple(range((k - 1) * n + n - 1, (k - 1) * n - 1, -1)) + (mat,))
        self.add(v, f, mat, True)

    def cabin(self, paint, z0, z1, z2, z3, y0, y1, w0, w1, posts=(), rim=0.065, crown=0.03):
        """
        The upper part of a car: windscreen, roof, rear window and side windows. Every window is a
        panel set into a painted frame. z0 bottom of the rear window, z1 roof back, z2 roof front, z3 bottom of the windscreen.
        """
        def at(z, u, s):                     # a point on the side: u 0 = belt, 1 = roof
            return (s * (w0 + (w1 - w0) * u), y0 + (y1 - y0) * u, z)

        def frame(q, m):                     # a four-corner panel: painted frame, glass in the middle
            if not self.near:
                self.add(q, [(0, 1, 2, 3)], GLASS)
                return
            c = [sum(p[i] for p in q) / 4 for i in range(3)]
            inner = []
            for j in range(4):
                a, p, b = q[j - 1], q[j], q[(j + 1) % 4]
                e1 = [a[i] - p[i] for i in range(3)]
                e2 = [b[i] - p[i] for i in range(3)]
                l1, l2 = (math.sqrt(sum(t * t for t in e)) or 1 for e in (e1, e2))
                r1, r2 = min(m, l1 * 0.3), min(m, l2 * 0.3)
                inner.append(tuple(p[i] + e1[i] / l1 * r1 + e2[i] / l2 * r2 for i in range(3)))
            sunk = [tuple(p[i] + (c[i] - p[i]) * 0.012 for i in range(3)) for p in inner]
            sunk = [(p[0] * 0.988, p[1], p[2]) for p in sunk]
            self.add(q + inner + sunk, [(j, (j + 1) % 4, 4 + (j + 1) % 4, 4 + j) for j in range(4)], paint)
            self.add(q + inner + sunk, [(4 + j, 4 + (j + 1) % 4, 8 + (j + 1) % 4, 8 + j) for j in range(4)], BLACK)
            self.add(sunk, [(0, 1, 2, 3)], GLASS)

        cuts = [0.0] + list(posts) + [1.0]
        for s in (1, -1):
            for a, b in zip(cuts, cuts[1:]):
                lo = lambda t: z0 + (z3 - z0) * t
                hi = lambda t: z1 + (z2 - z1) * t
                q = [at(lo(a), 0, s), at(lo(b), 0, s), at(hi(b), 1, s), at(hi(a), 1, s)]
                frame(q if s < 0 else q[::-1], rim)
        frame([at(z3, 0, 1), at(z3, 0, -1), at(z2, 1, -1), at(z2, 1, 1)][::-1], rim)
        frame([at(z0, 0, 1), at(z0, 0, -1), at(z1, 1, -1), at(z1, 1, 1)], rim)
        # the roof is a little round
        zs, v = (z1, z1 + (z2 - z1) * 0.12, z2 - (z2 - z1) * 0.12, z2), []
        for i, z in enumerate(zs):
            h = 0 if i in (0, 3) else crown
            v += [(w1, y1, z), (w1 * 0.8, y1 + h, z), (-w1 * 0.8, y1 + h, z), (-w1, y1, z)]
        self.add(v, [(i * 4 + j, i * 4 + j + 1, i * 4 + j + 5, i * 4 + j + 4) for i in range(3) for j in range(3)], paint, True)

    def finish(self, name, props=None, arches=()):
        me = bpy.data.meshes.new(name)
        bmesh.ops.remove_doubles(self.bm, verts=self.bm.verts, dist=0.0004)
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces)
        self.bm.to_mesh(me)
        self.bm.free()
        for m in self.mats:
            me.materials.append(material(m))
        ob = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(ob)
        bpy.context.view_layer.objects.active = ob
        ob.select_set(True)
        bpy.ops.object.shade_smooth_by_angle(angle=math.radians(38))
        for md in list(ob.modifiers):
            bpy.ops.object.modifier_apply(modifier=md.name)
        ob.select_set(False)
        for k, val in (props or {}).items():
            ob[k] = val
        return ob


def cut_arches(m, axles, width, r):
    """Wheel arches: a real hole is cut out of the body, with a dark wheel house inside."""
    me = bpy.data.meshes.new("tmp")
    bmesh.ops.recalc_face_normals(m.bm, faces=m.bm.faces)
    m.bm.to_mesh(me)
    for mt in m.mats:
        me.materials.append(material(mt))
    ob = bpy.data.objects.new("tmp", me)
    bpy.context.scene.collection.objects.link(ob)
    n = 18 if m.near else 8
    for y, z in axles:
        for s in (-1, 1):
            c = Model(True)
            c.tube(BLACK, "x", s * width / 2, y, z, r, 0.62, n)
            cut = c.finish("cut")
            md = ob.modifiers.new("arch", "BOOLEAN")
            md.operation, md.object, md.solver = "DIFFERENCE", cut, "EXACT"
            md.use_self = True                 # bodies made of two overlapping parts
            md.material_mode = "TRANSFER"
            bpy.context.view_layer.objects.active = ob
            bpy.ops.object.modifier_apply(modifier=md.name)
            bpy.data.objects.remove(cut)
    m.mats = [mt.name for mt in ob.data.materials]
    m.bm.free()
    m.bm = bmesh.new()
    m.bm.from_mesh(ob.data)
    bpy.data.objects.remove(ob)


def wheel(m, x, y, z, r, w, s=1, steel=RIM):
    """A wheel at x, y, z. s = +1: the outside is at +x."""
    n = 22 if m.near else 9
    if not m.near:
        m.tube(TYRE, "x", x, y, z, r, w, n)
        m.tube(steel, "x", x + s * 0.012, y, z, r * 0.58, w, 7)
        return
    prof = [(r * 0.62, -w / 2), (r * 0.93, -w / 2), (r, -w * 0.34), (r, w * 0.34), (r * 0.93, w / 2), (r * 0.66, w / 2), (r * 0.62, w * 0.42), (r * 0.58, w * 0.16), (r * 0.16, w * 0.12), (0.0001, w * 0.12)]
    v = [(x + s * o, y + q * math.cos(2 * math.pi * i / n), z + q * math.sin(2 * math.pi * i / n)) for i in range(n) for q, o in prof]
    k, f = len(prof), []
    for i in range(n):
        for j in range(k - 1):
            f.append((i * k + j, i * k + j + 1, ((i + 1) % n) * k + j + 1, ((i + 1) % n) * k + j, TYRE if j < 5 else steel if j < 7 else "hub_3c3f42"))
    m.add(v, f, TYRE, True)
    for i in range(5):                                       # five spokes and the middle
        a = 2 * math.pi * i / 5
        c, d = math.cos(a), math.sin(a)
        t, o0, o1 = r * 0.085, x + s * w * 0.12, x + s * w * 0.4
        q = [(o, y + rr * c + e * d, z + rr * d - e * c) for o in (o0, o1) for rr, e in ((r * 0.1, -t), (r * 0.62, -t * 1.25), (r * 0.62, t * 1.25), (r * 0.1, t))]
        m.add(q, [(4, 5, 6, 7), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)], steel)
    m.tube(CHROME, "x", x + s * w * 0.3, y, z, r * 0.14, w * 0.28, 8)


ALL = []


def vehicle(name, build, wheels, wheel_size, **props):
    """wheels: (x, y, z, steers). build(m) draws the body."""
    r, w = wheel_size[:2]
    steel = wheel_size[2] if len(wheel_size) > 2 else RIM
    flat = [float(t) for q in wheels for t in (q[0], q[1], q[2], 1 if q[3] else 0, q[4] if len(q) > 4 else r)]
    base = min(q[2] for q in wheels), max(q[2] for q in wheels)
    props.update(wheels=flat, wheelR=r, base=base[1] - base[0])
    m = Model(True)
    build(m)
    ob = m.finish(name, props)
    wm = Model(True)
    wheel_size[3](wm) if len(wheel_size) > 3 else wheel(wm, 0, 0, 0, r, w, 1, steel)
    wo = wm.finish(name + "_wheel")
    fm = Model(False)
    build(fm)
    for q in wheels:
        rr = q[4] if len(q) > 4 else r
        wheel(fm, q[0], q[1], q[2], rr, w if len(wheel_size) < 4 else 0.05, 1 if q[0] >= 0 else -1, steel)
    fo = fm.finish(name + "_far")
    ALL.extend([ob, wo, fo])
    tri = lambda o: sum(len(p.vertices) - 2 for p in o.data.polygons)
    print(f"{name:10s} body {tri(ob):5d}  wheel {tri(wo):4d}  far {tri(fo):4d} triangles")


def axles(*zs, x, y, front=1):
    out = []
    for i, z in enumerate(zs):
        out += [(x, y, z, i < front), (-x, y, z, i < front)]
    return out


# ------------------------------------------------------------------ passenger cars

def lamps(m, W, zf, zr, yf, yr, wide=0.42, tall=0.13, plate=0.46):
    hw = W / 2
    m.both(LAMP, hw - 0.30, yf, zf, wide, tall, 0.10)
    m.both(AMBER, hw - 0.075, yf - 0.01, zf - 0.07, 0.10, tall * 0.75, 0.14)
    m.both(RED, hw - 0.27, yr, zr, wide, tall * 1.25, 0.09)
    if m.near:
        m.both(WHITE, hw - 0.56, yr - 0.02, zr - 0.006, 0.13, tall * 0.6, 0.09)
        m.both(BLACK, hw - 0.30, yf - tall * 0.62, zf + 0.004, wide + 0.03, 0.02, 0.10)
    m.box(PLATE, 0, plate, zf + 0.10, 0.52, 0.13, 0.02)
    m.box(PLATE, 0, plate + 0.14, zr - 0.055, 0.52, 0.13, 0.02)


def trim(m, W, zf, zr, mirror, seams, handles, y0, y1, grille):
    hw = W / 2
    m.box(BLACK, 0, grille[0], zf + 0.03, W * 0.46, grille[1], 0.06)
    m.both("paint", hw + 0.10, mirror[0], mirror[1], 0.17, 0.12, 0.10)
    if not m.near:
        return
    for i in range(3):
        m.box(CHROME, 0, grille[0] - grille[1] * 0.3 + i * grille[1] * 0.3, zf + 0.063, W * 0.44, 0.014, 0.012)
    m.box(BLACK, 0, 0.33, zf + 0.035, W * 0.62, 0.10, 0.07)
    m.box(BLACK, 0, 0.33, zr - 0.03, W * 0.62, 0.09, 0.06)
    m.both(GLASS, hw + 0.10, mirror[0], mirror[1] - 0.052, 0.14, 0.09, 0.01)
    m.both(BLACK, hw + 0.01, mirror[0] - 0.05, mirror[1] + 0.01, 0.08, 0.03, 0.05)
    for z in seams:
        m.both(BLACK, hw - 0.004, (y0 + y1) / 2, z, 0.012, y1 - y0, 0.014)
    for z in handles:
        m.both(CHROME, hw + 0.004, y1 - 0.06, z, 0.03, 0.028, 0.15)
    m.both(BLACK, hw - 0.05, y0 - 0.06, 0, 0.09, 0.07, 1.9)
    m.tube(CHROME, "z", hw - 0.42, 0.24, zr - 0.02, 0.03, 0.16, 8)


def sedan(m, stripe=False):
    W, h = 1.78, 0.89
    m.loft("paint", [(-2.32, 0.42, 0.62, 0.84, 0.70, 0.60), (-2.24, 0.30, 0.68, 0.96, 0.83, 0.74), (-1.95, 0.25, 0.72, 1.00, 0.875, 0.79), (-1.35, 0.23, 0.74, 1.01, h, 0.81), (0, 0.22, 0.74, 0.985, h, 0.82),
                     (0.95, 0.22, 0.73, 0.955, h, 0.80), (1.6, 0.23, 0.70, 0.885, 0.87, 0.76), (2.05, 0.26, 0.64, 0.80, 0.83, 0.70), (2.26, 0.32, 0.58, 0.72, 0.74, 0.60), (2.33, 0.40, 0.55, 0.66, 0.62, 0.50)],
           lower="paint2" if stripe else None)
    cut_arches(m, [(0.33, 1.40), (0.33, -1.38)], W, 0.41)
    m.cabin("paint", -1.62, -0.78, 0.36, 1.10, 0.965, 1.415, 0.785, 0.60, posts=(0.27, 0.56))
    lamps(m, W, 2.215, -2.265, 0.665, 0.80)
    trim(m, W, 2.27, -2.29, (1.03, 0.86), (0.98, -0.02, -1.0), (0.16, -0.84), 0.36, 0.93, (0.60, 0.13))


def hatch(m):
    W, h = 1.70, 0.85
    m.loft("paint", [(-1.98, 0.40, 0.66, 0.94, 0.72, 0.62), (-1.90, 0.29, 0.72, 1.02, 0.80, 0.71), (-1.2, 0.24, 0.76, 1.03, h, 0.77), (0, 0.23, 0.76, 1.01, h, 0.78), (0.8, 0.23, 0.75, 0.985, h, 0.77),
                     (1.4, 0.24, 0.72, 0.91, 0.83, 0.73), (1.78, 0.27, 0.66, 0.82, 0.78, 0.66), (1.93, 0.33, 0.6, 0.73, 0.70, 0.56), (1.99, 0.41, 0.57, 0.68, 0.60, 0.48)])
    cut_arches(m, [(0.32, 1.24), (0.32, -1.24)], W, 0.40)
    m.cabin("paint", -1.84, -1.50, 0.22, 0.98, 0.995, 1.46, 0.755, 0.60, posts=(0.30, 0.58))
    lamps(m, W, 1.885, -1.93, 0.68, 0.93)
    trim(m, W, 1.94, -1.96, (1.06, 0.76), (0.84, -0.12, -0.92), (0.05, -0.74), 0.36, 0.95, (0.62, 0.12))


def micro(m):
    W, h = 1.72, 0.86
    m.loft("paint", [(-2.38, 0.45, 0.80, 1.14, 0.78, 0.74), (-2.30, 0.33, 0.82, 1.18, 0.835, 0.80), (-1.5, 0.29, 0.84, 1.18, h, 0.825), (0.5, 0.29, 0.84, 1.18, h, 0.825), (1.55, 0.29, 0.82, 1.14, h, 0.81),
                     (2.05, 0.31, 0.78, 1.02, 0.83, 0.75), (2.28, 0.36, 0.72, 0.92, 0.76, 0.65), (2.37, 0.44, 0.66, 0.84, 0.66, 0.55)])
    cut_arches(m, [(0.33, 1.56), (0.33, -1.50)], W, 0.41)
    m.cabin("paint", -2.32, -2.20, 1.10, 1.92, 1.16, 1.90, 0.815, 0.70, posts=(0.30, 0.56, 0.80), rim=0.07)
    lamps(m, W, 2.25, -2.33, 0.80, 1.02, tall=0.17)
    trim(m, W, 2.31, -2.35, (1.25, 1.62), (1.45, 0.62, -0.55), (0.80, -0.38), 0.42, 1.10, (0.68, 0.16))
    if m.near:
        m.both(BLACK, 0.55, 1.965, -0.5, 0.04, 0.04, 2.5)
        m.both(BLACK, h - 0.004, 1.02, -1.5, 0.02, 0.02, 1.6)


def suv(m):
    W, h = 1.88, 0.94
    m.loft("paint", [(-2.40, 0.55, 0.86, 1.16, 0.84, 0.76), (-2.32, 0.42, 0.90, 1.22, 0.90, 0.82), (-1.4, 0.36, 0.92, 1.24, h, 0.86), (0, 0.36, 0.92, 1.22, h, 0.87), (0.95, 0.36, 0.92, 1.20, h, 0.86),
                     (1.7, 0.37, 0.90, 1.14, 0.93, 0.83), (2.2, 0.42, 0.84, 1.07, 0.88, 0.76), (2.40, 0.52, 0.78, 0.98, 0.78, 0.66)])
    cut_arches(m, [(0.40, 1.50), (0.40, -1.50)], W, 0.50)
    m.cabin("paint", -2.32, -2.12, 0.42, 1.08, 1.20, 1.79, 0.835, 0.70, posts=(0.30, 0.62))
    lamps(m, W, 2.31, -2.35, 0.95, 1.10, tall=0.16, plate=0.62)
    trim(m, W, 2.36, -2.37, (1.30, 0.86), (0.98, 0.0, -1.05), (0.18, -0.86), 0.52, 1.14, (0.86, 0.22))
    m.both(BLACK, h - 0.01, 0.42, 0, 0.14, 0.05, 2.0)
    m.tube(TYRE, "z", 0, 1.10, -2.50, 0.37, 0.20, 16 if m.near else 8)
    m.tube("paint", "z", 0, 1.10, -2.61, 0.28, 0.03, 16 if m.near else 8)
    if m.near:
        m.both(BLACK, 0.60, 1.87, -0.85, 0.04, 0.04, 2.1)


def police(m):
    sedan(m, True)
    m.both("paint2", 0.888, 0.70, 0.0, 0.012, 0.17, 1.92)                   # stripe on the doors
    m.box(BLACK, 0, 0.52, 2.47, 1.10, 0.05, 0.05)                            # push bar
    m.box(BLACK, 0, 0.74, 2.45, 1.10, 0.05, 0.05)
    m.both(BLACK, 0.42, 0.60, 2.42, 0.06, 0.36, 0.12)
    m.tube(BLACK, "y", -0.55, 1.62, -0.72, 0.008, 0.5, 5)


# ------------------------------------------------------------------ big vehicles

def cab_box(m, paint, z0, z1, y0, y1, W, chamfer=0.09, front=0.0):
    """A big box with rounded long edges (bus body, truck body)."""
    h, c = W / 2, chamfer
    prof = [(h - c * 0.4, y0), (h, y0 + c), (h, y1 - c * 1.4), (h - c * 0.45, y1 - c * 0.45), (h - c * 1.5, y1)]
    ring = prof + [(-x, y) for x, y in reversed(prof)]
    n, v, st = len(ring), [], [(z0, 0.965, 0.985), (z0 + c, 1, 1), (z1 - c, 1, 1), (z1, 0.955, 0.98)]
    for k, (z, sx, sy) in enumerate(st):
        for x, y in ring:
            lean = front * (y - y0) / (y1 - y0) if k >= 2 else 0
            v.append((x * sx, y0 + (y - y0) * sy, z - lean))
    f = [(s * n + i, s * n + (i + 1) % n, (s + 1) * n + (i + 1) % n, (s + 1) * n + i) for s in range(3) for i in range(n)]
    f += [tuple(range(n)), tuple(range(4 * n - 1, 3 * n - 1, -1))]
    m.add(v, f, paint, True)


def bus(m):
    W = 2.45
    cab_box(m, "paint", -5.38, 5.36, 0.38, 3.05, W, 0.16, 0.10)
    cut_arches(m, [(0.52, 3.35), (0.52, -3.2)], W, 0.66)
    h = W / 2
    m.box(GLASS, 0, 2.02, 5.345, 2.16, 1.25, 0.05, rx=0.037)                  # windscreen
    m.box(BLACK, 0, 2.80, 5.29, 1.9, 0.27, 0.06)                             # route board
    m.box("led_ffa000", 0, 2.80, 5.325, 1.5, 0.14, 0.02)
    m.box(GLASS, 0, 2.25, -5.385, 1.9, 0.72, 0.03)
    zs = [-4.75 + i * 1.02 for i in range(8 if m.near else 0)]
    if m.near:
        for z in zs:                                                          # one window after the other
            m.both(GLASS, h - 0.012, 2.10, z + 0.46, 0.05, 0.86, 0.92)
            m.both(CHROME, h + 0.014, 2.24, z + 0.46, 0.012, 0.025, 0.9)
        m.box(BLACK, 0, 2.02, 5.375, 0.05, 1.2, 0.03, rx=0.037)
        for s in (-1, 1):
            m.rod(BLACK, (s * 0.12, 1.46, 5.41), (s * 0.75, 1.95, 5.37), 0.012, 4)     # wipers
            m.rod(BLACK, (s * 1.15, 2.75, 5.2), (s * 1.42, 2.62, 5.5), 0.02, 5)
            m.box(BLACK, s * 1.43, 2.30, 5.52, 0.20, 0.42, 0.07)
        m.box("rust_7a4a35", h * 0.55, 0.62, -5.40, 0.5, 0.16, 0.05)
        for i in range(5):
            m.box(BLACK, 0, 0.95 + i * 0.09, -5.39, 1.1, 0.045, 0.04)
        m.both("rack_8a8f94", 0.8, 3.13, -1.0, 0.04, 0.05, 6.4)
        for i in range(7):
            m.box("rack_8a8f94", 0, 3.13, -4.0 + i, 1.6, 0.04, 0.04)
    else:
        m.both(GLASS, h - 0.012, 2.10, -0.7, 0.05, 0.86, 8.1)
    m.both("paint2", h - 0.018, 1.28, -0.35, 0.05, 0.34, 9.7)
    m.both("paint2", h - 0.018, 2.68, -0.2, 0.05, 0.10, 9.9)
    m.box("door_2a3036", -h + 0.012, 1.55, 4.3, 0.05, 2.15, 0.98)             # the door is on the left, the pavement side
    m.box(GLASS, -h + 0.004, 1.95, 4.3, 0.05, 1.15, 0.8)
    m.box(BLACK, 0, 0.52, 5.40, W - 0.1, 0.30, 0.14)
    m.box(BLACK, 0, 0.52, -5.41, W - 0.1, 0.28, 0.12)
    m.both(LAMP, 0.86, 0.95, 5.36, 0.38, 0.22, 0.06)
    m.both(AMBER, 1.10, 0.95, 5.35, 0.10, 0.20, 0.06)
    m.both(RED, 1.02, 1.05, -5.375, 0.22, 0.36, 0.05)
    m.both(AMBER, 1.02, 1.32, -5.375, 0.22, 0.12, 0.05)
    if m.near:
        m.both(WHITE, 0.80, 0.96, -5.375, 0.16, 0.12, 0.05)
    m.box(PLATE, 0, 0.56, 5.48, 0.6, 0.15, 0.02)
    m.box(PLATE, 0, 0.80, -5.42, 0.6, 0.15, 0.02)


def firetruck(m):
    W, h, R = 2.45, 1.225, "red_c62828"
    cab_box(m, R, 1.72, 4.20, 0.62, 2.92, W, 0.14, 0.16)                    # crew cab
    cab_box(m, R, -3.62, 1.58, 0.72, 2.66, W, 0.07)                          # pump and tank
    m.box(BLACK, 0, 0.62, 0.2, 0.95, 0.24, 7.7)                              # chassis
    cut_arches(m, [(0.55, 3.0), (0.55, -1.75), (0.55, -2.98)], W, 0.66)
    m.box(GLASS, 0, 2.22, 4.13, 2.12, 0.84, 0.05, rx=0.07)
    m.both(GLASS, h - 0.012, 2.24, 3.42, 0.05, 0.70, 0.82)
    m.both(GLASS, h - 0.012, 2.24, 2.32, 0.05, 0.70, 0.82)
    m.both("silver_c9ccd0", h - 0.010, 1.62, -1.02, 0.05, 1.46, 4.86)
    m.both(WHITE, h - 0.006, 1.02, 2.95, 0.05, 0.17, 2.2)
    m.both("yellow_fdd835", h - 0.006, 0.83, -1.02, 0.05, 0.11, 5.1)
    m.box(CHROME, 0, 0.62, 4.28, W, 0.28, 0.20)
    m.box(BLACK, 0, 1.12, 4.20, 1.46, 0.44, 0.06)
    m.both(LAMP, 0.93, 1.12, 4.19, 0.34, 0.24, 0.08)
    m.both(AMBER, 1.12, 0.90, 4.17, 0.16, 0.12, 0.08)
    m.both(RED, 1.03, 1.02, -3.63, 0.26, 0.24, 0.05)
    m.both(AMBER, 1.03, 1.28, -3.63, 0.26, 0.12, 0.05)
    m.both("rail_d0d3d6", 0.46, 2.90, -1.0, 0.07, 0.09, 5.4)                  # ladder on the roof
    m.box(R, 0, 2.72, -1.0, 1.3, 0.12, 4.9)
    if m.near:
        for i in range(13):
            m.box("rail_d0d3d6", 0, 2.90, -3.5 + i * 0.42, 0.92, 0.045, 0.045)
        for i in range(4):                                                    # roller shutters
            z = -2.85 + i * 1.22
            m.both(BLACK, h + 0.012, 1.62, z + 0.61, 0.02, 1.5, 0.05)
            m.both(CHROME, h + 0.02, 1.02, z, 0.03, 0.05, 0.30)
            for j in range(11):
                m.both(GREY, h + 0.012, 1.02 + 0.12 * (j + 0.5), z, 0.018, 0.022, 1.12)
        for i in range(4):
            m.box(CHROME, 0, 0.96 + i * 0.1, 4.235, 1.4, 0.03, 0.02)
        for i in range(6):                                                    # warning stripes on the back
            m.box("yellow_fdd835" if i % 2 else R, -1.0 + i * 0.4, 1.95, -3.635, 0.36, 0.95, 0.03)
        for s in (-1, 1):
            m.rod(BLACK, (s * 1.18, 2.72, 3.95), (s * 1.46, 2.62, 4.18), 0.02, 5)
            m.box(BLACK, s * 1.47, 2.28, 4.20, 0.16, 0.46, 0.07)
            m.rod(BLACK, (s * 0.10, 1.82, 4.24), (s * 0.72, 2.16, 4.22), 0.012, 4)
            m.tube(CHROME, "z", s * 0.55, 1.18, -3.70, 0.10, 0.16, 12)          # hose outlets
            m.tube(BLACK, "z", s * 0.55, 1.18, -3.79, 0.075, 0.02, 12)
            m.both(CHROME, h + 0.01, 1.62, 2.86, 0.04, 0.5, 0.04)
            m.both(WHITE, 0.72, 1.02, -3.635, 0.16, 0.14, 0.05)
        m.both(BLACK, h - 0.004, 1.75, 2.88, 0.02, 1.8, 0.02)
        m.tube(CHROME, "x", 0, 1.18, -3.72, 0.13, 0.5, 12)
    m.tube("reel_8d0d0d", "y", 0, 2.86, 1.05, 0.22, 0.22, 14 if m.near else 7)  # water cannon
    m.rod(CHROME, (0, 3.02, 1.0), (0, 3.22, 1.95), 0.075, 10 if m.near else 5)
    m.box(PLATE, 0, 0.62, 4.39, 0.55, 0.13, 0.02)
    m.box(PLATE, 0, 0.80, -3.65, 0.55, 0.13, 0.02)


def ambulance(m):
    W, h = 2.02, 1.01
    cab_box(m, "white_fafafa", -2.94, 1.42, 0.42, 2.70, W, 0.11, 0.0)
    m.loft("white_fafafa", [(1.30, 0.42, 1.0, 1.34, 0.98, 0.94), (2.0, 0.42, 0.98, 1.27, 0.98, 0.90), (2.55, 0.45, 0.92, 1.14, 0.94, 0.82), (2.82, 0.50, 0.84, 1.02, 0.84, 0.70), (2.92, 0.58, 0.78, 0.93, 0.74, 0.6)])
    cut_arches(m, [(0.42, 1.92), (0.42, -1.88)], W, 0.51)
    m.cabin("white_fafafa", 1.28, 1.36, 1.62, 2.28, 1.27, 2.10, 0.93, 0.84, rim=0.07, crown=0.12)
    for s in (-1, 1):
        m.box("red_e53935", s * (h - 0.008), 1.28, -0.78, 0.04, 0.27, 4.2)
        m.box("blue_1565c0", s * (h - 0.008), 1.02, -0.78, 0.04, 0.08, 4.2)
        m.box(GLASS, s * (h - 0.008), 2.0, 0.55, 0.04, 0.46, 0.9)
        m.box("red_e53935", s * (h - 0.006), 2.02, -2.45, 0.04, 0.54, 0.17)
        m.box("red_e53935", s * (h - 0.006), 2.02, -2.45, 0.04, 0.17, 0.54)
        m.box(BLACK, s * (h + 0.10), 1.55, 1.86, 0.16, 0.24, 0.09)
        m.box(GLASS, s * 0.47, 1.95, -2.945, 0.66, 0.5, 0.03)
    m.both(LAMP, 0.72, 0.92, 2.80, 0.36, 0.17, 0.12)
    m.both(AMBER, 0.90, 0.90, 2.70, 0.09, 0.13, 0.16)
    m.both(RED, 0.88, 1.55, -2.945, 0.13, 0.40, 0.04)
    m.both(AMBER, 0.88, 1.85, -2.945, 0.13, 0.14, 0.04)
    m.box(BLACK, 0, 0.72, 2.92, 1.0, 0.16, 0.06)
    m.box(BLACK, 0, 0.50, 2.90, 1.6, 0.17, 0.10)
    m.box(BLACK, 0, 0.48, -2.98, W - 0.1, 0.16, 0.14)
    m.box(PLATE, 0, 0.52, 2.97, 0.52, 0.13, 0.02)
    m.box(PLATE, 0, 0.70, -2.955, 0.52, 0.13, 0.02)
    m.box("vent_d8dbde", 0, 2.76, -1.6, 0.9, 0.14, 0.8, taper=0.1)
    if m.near:
        m.box(BLACK, 0, 1.62, -2.95, 0.015, 2.0, 0.015)
        m.both(CHROME, 0.10, 1.35, -2.965, 0.03, 0.22, 0.03)
        m.both(WHITE, 0.88, 1.28, -2.945, 0.13, 0.12, 0.04)
        for z in (1.40, 2.15):
            m.both(BLACK, 0.985, 0.92, z, 0.012, 0.75, 0.014)
        m.both(CHROME, 0.99, 1.10, 1.58, 0.03, 0.03, 0.15)
        for z in (1.12, -0.05):
            m.both(BLACK, h - 0.002, 1.55, z, 0.012, 2.0, 0.014)
        m.box(CHROME, 0, 0.73, 2.955, 0.9, 0.02, 0.01)


# ------------------------------------------------------------------ three-wheelers

def cng(m):
    G, D, W = "green_2e8b3d", "green_1f5f2a", 1.36
    m.loft(G, [(-1.32, 0.38, 0.72, 1.10, 0.62, 0.62), (-1.24, 0.30, 0.74, 1.14, 0.67, 0.66), (-0.3, 0.28, 0.72, 1.12, 0.68, 0.67), (0.05, 0.28, 0.55, 0.72, 0.68, 0.66), (0.62, 0.28, 0.55, 0.72, 0.67, 0.64),
               (0.85, 0.30, 0.76, 1.16, 0.63, 0.58), (1.20, 0.40, 0.80, 1.14, 0.50, 0.45), (1.42, 0.52, 0.80, 1.05, 0.34, 0.28), (1.48, 0.62, 0.80, 0.96, 0.22, 0.18)])
    n, v = (10 if m.near else 6), []                                            # the round hood
    for z, k in ((-1.30, 0.94), (-1.18, 1.0), (0.98, 1.0), (1.10, 0.95)):
        for i in range(n + 1):
            a = math.pi * i / n
            v.append((0.69 * k * math.cos(a), 1.50 + 0.36 * k * abs(math.sin(a)) ** 0.8, z))
    m.add(v, [(s * (n + 1) + i, s * (n + 1) + i + 1, (s + 1) * (n + 1) + i + 1, (s + 1) * (n + 1) + i) for s in range(3) for i in range(n)] + [tuple(range(n + 1))], D, True)
    m.box(D, 0, 1.36, -1.28, 1.28, 0.48, 0.05)
    m.box(GLASS, 0, 1.44, 0.98, 1.14, 0.62, 0.03, rx=-0.16)
    m.box(D, 0, 1.76, 1.04, 1.2, 0.10, 0.06)
    for s in (-1, 1):
        m.rod(BLACK, (s * 0.60, 1.10, 0.90), (s * 0.60, 1.60, 1.02), 0.025, 5)
        m.rod(BLACK, (s * 0.66, 0.70, -0.02), (s * 0.67, 1.56, -0.02), 0.022, 5)
        if m.near:                                                             # steel grille beside the seat
            for i in range(8):
                z = -1.16 + i * 0.16
                m.rod(BLACK, (s * 0.665, 1.10, z), (s * 0.675, 1.52, z), 0.010, 4)
            m.rod(BLACK, (s * 0.67, 1.32, -1.2), (s * 0.67, 1.32, 0.0), 0.012, 4)
            m.box(BLACK, s * 0.72, 1.28, 0.92, 0.12, 0.10, 0.03)
    m.box("seat_222222", 0, 0.84, -0.72, 1.18, 0.16, 0.62)
    m.box("seat_222222", 0, 1.12, -1.10, 1.18, 0.50, 0.14)
    m.box("seat_222222", 0, 0.80, 0.24, 0.52, 0.14, 0.34)
    m.rod(BLACK, (-0.32, 1.12, 0.74), (0.32, 1.12, 0.74), 0.018, 5)
    m.box(LAMP, 0, 0.90, 1.47, 0.22, 0.16, 0.05)
    m.both(AMBER, 0.42, 0.94, 1.26, 0.09, 0.08, 0.10)
    m.both(RED, 0.50, 0.78, -1.32, 0.18, 0.12, 0.04)
    m.box(PLATE, 0, 0.62, -1.335, 0.42, 0.13, 0.02)
    m.box(BLACK, 0, 0.36, 1.05, 0.24, 0.10, 0.46)


def auto(m):
    W = 1.30
    m.loft("paint", [(0.52, 0.32, 0.62, 0.98, 0.64, 0.62), (0.95, 0.32, 0.66, 1.02, 0.62, 0.58), (1.22, 0.42, 0.72, 1.0, 0.50, 0.46), (1.36, 0.55, 0.74, 0.92, 0.32, 0.28)])
    m.box("paint", 0, 0.45, -0.42, W, 0.26, 1.90)
    m.box(WHITE, 0, 0.60, -0.42, W + 0.02, 0.04, 1.90)
    m.box(GLASS, 0, 1.42, 1.04, 1.12, 0.70, 0.03, rx=-0.10)
    for s in (-1, 1):
        m.box("seat_6d4c41", s * 0.42, 0.80, -0.45, 0.34, 0.10, 1.3)
        m.box("seat_6d4c41", s * 0.60, 1.02, -0.45, 0.05, 0.34, 1.3)
        m.rod(GREY, (s * 0.63, 1.24, -1.3), (s * 0.63, 1.24, 0.4), 0.014, 5)
        for z0, z1 in ((-1.30, -1.30), (-0.45, -0.45), (0.45, 0.45), (0.98, 1.10)):
            m.rod("post_424242", (s * 0.62, 0.62, z0), (s * 0.63, 2.18, z1), 0.02, 5)
        if m.near:
            m.box(BLACK, s * 0.74, 1.36, 1.06, 0.12, 0.10, 0.03)
    m.box("roof_1b5e20", 0, 2.21, -0.05, 1.42, 0.07, 2.62, taper=0.04)
    if m.near:
        for i in range(13):
            m.box("yellow_fdd835" if i % 2 else "red_e53935", -0.66 + i * 0.11, 2.12, 1.24, 0.07, 0.11, 0.02)
    m.box(LAMP, 0, 0.80, 1.35, 0.20, 0.15, 0.05)
    m.both(AMBER, 0.42, 0.84, 1.22, 0.09, 0.07, 0.10)
    m.both(RED, 0.50, 0.50, -1.38, 0.14, 0.10, 0.04)
    m.box(PLATE, 0, 0.50, -1.385, 0.36, 0.11, 0.02)
    m.rod(BLACK, (-0.30, 1.12, 0.80), (0.30, 1.12, 0.80), 0.018, 5)


def rickshaw(m):
    F, A = "frame_37474f", "paint"
    m.box("wood_5d4037", 0, 0.62, -0.50, 1.08, 0.05, 0.90)
    m.box(A, 0, 0.80, -0.62, 1.00, 0.32, 0.56)
    m.box("seat_b71c1c", 0, 1.00, -0.60, 0.98, 0.09, 0.54)
    m.box("seat_b71c1c", 0, 1.24, -0.88, 0.98, 0.44, 0.08, rx=0.12)
    m.box("wood_3e2723", 0, 0.40, 0.0, 0.88, 0.04, 0.46)
    n, v = (12 if m.near else 6), []                                            # folding hood
    for k, (z, y, r) in enumerate(((-1.02, 1.30, 0.50), (-0.92, 1.34, 0.56), (-0.62, 1.38, 0.60), (-0.30, 1.36, 0.60))):
        for i in range(n + 1):
            a = math.pi * i / n
            v.append((r * math.cos(a), y + (0.52 if k else 0.40) * math.sin(a), z))
    m.add(v, [(s * (n + 1) + i, s * (n + 1) + i + 1, (s + 1) * (n + 1) + i + 1, (s + 1) * (n + 1) + i) for s in range(3) for i in range(n)] + [tuple(range(n + 1))], "paint2", True)
    for s in (-1, 1):
        m.box("silver_c0c0c0", s * 0.54, 0.82, -0.62, 0.03, 0.40, 0.60)
        m.rod(F, (s * 0.10, 0.55, -0.30), (s * 0.03, 0.62, 0.55), 0.020, 5)
        m.rod(F, (s * 0.06, 0.46, 1.25), (s * 0.04, 0.95, 1.06), 0.018, 5)          # front fork
        m.box("mud_9e9e9e", s * 0.60, 1.13, -0.50, 0.12, 0.02, 0.50)
        m.rod("silver_c0c0c0", (s * 0.07, 1.22, 1.00), (s * 0.30, 1.26, 0.82), 0.014, 5)
        m.rod(BLACK, (s * 0.30, 1.26, 0.82), (s * 0.32, 1.25, 0.70), 0.020, 5)
    m.rod(F, (0, 0.62, 0.55), (0, 1.10, 1.02), 0.022, 5)
    m.rod(F, (0, 0.40, 0.55), (0, 0.95, 1.06), 0.018, 5)
    m.rod(F, (0, 0.40, 0.55), (0, 1.12, 0.42), 0.020, 5)
    m.rod(F, (0, 0.95, 1.06), (0, 1.24, 0.98), 0.022, 5)
    m.box("seat_212121", 0, 1.15, 0.40, 0.20, 0.06, 0.28, taper=0.2)
    m.box("chain_9e9e9e", 0.12, 0.42, 0.08, 0.03, 0.10, 0.95)
    m.box(LAMP, 0, 1.02, 1.16, 0.10, 0.09, 0.06)
    m.box(RED, 0, 0.70, -1.0, 0.10, 0.07, 0.03)
    if m.near:
        m.tube("silver_c0c0c0", "x", 0, 0.40, 0.55, 0.05, 0.26, 8)
        for i in range(13):                                                    # coloured fringe
            m.box(("pink_e91e63", "yellow_ffeb3b", "blue_00bcd4")[i % 3], -0.54 + i * 0.09, 1.34, -0.28, 0.05, 0.10, 0.02)


def bike_wheel(m):
    m.ring(TYRE, 0, 0, 0, 0.525, 0.028)
    m.ring("silver_bdbdbd", 0, 0, 0, 0.485, 0.012, 20, 4)
    for i in range(10):
        a = math.pi * i / 10
        m.rod("silver_c8c8c8", (0, -0.48 * math.cos(a), -0.48 * math.sin(a)), (0, 0.48 * math.cos(a), 0.48 * math.sin(a)), 0.006, 3)
    m.tube("silver_777777", "x", 0, 0, 0, 0.05, 0.12, 8)


def build_all():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    # lamps: x, y, z of one side; the game mirrors it. grip, power and so on live in the game (vehicles/physics.js)
    vehicle("sedan", sedan, axles(1.40, -1.38, x=0.77, y=0.33), (0.33, 0.21), size=[4.7, 1.8, 1.45], head=[0.59, 0.665, 2.29], tail=[0.62, 0.80, -2.33], rev=[0.33, 0.78, -2.33], ind=[0.80, 0.655, 2.24, 0.84, 0.80, -2.32])
    vehicle("hatch", hatch, axles(1.24, -1.24, x=0.74, y=0.32), (0.32, 0.20), size=[4.0, 1.75, 1.49], head=[0.55, 0.68, 1.96], tail=[0.58, 0.93, -2.0], rev=[0.29, 0.91, -2.0], ind=[0.77, 0.67, 1.91, 0.80, 0.93, -1.99])
    vehicle("micro", micro, axles(1.56, -1.50, x=0.75, y=0.33), (0.33, 0.21), size=[4.8, 1.75, 1.93], head=[0.56, 0.80, 2.32], tail=[0.59, 1.02, -2.4], rev=[0.30, 1.0, -2.4], ind=[0.78, 0.79, 2.27, 0.81, 1.02, -2.39])
    vehicle("suv", suv, axles(1.50, -1.50, x=0.81, y=0.40), (0.40, 0.25), size=[4.9, 1.9, 1.85], head=[0.64, 0.95, 2.38], tail=[0.67, 1.10, -2.42], rev=[0.38, 1.08, -2.42], ind=[0.86, 0.94, 2.33, 0.89, 1.10, -2.41])
    vehicle("police", police, axles(1.40, -1.38, x=0.77, y=0.33), (0.33, 0.21, "rim_5a6068"), size=[4.9, 1.82, 1.45], head=[0.59, 0.665, 2.29], tail=[0.62, 0.80, -2.33], rev=[0.33, 0.78, -2.33], ind=[0.80, 0.655, 2.24, 0.84, 0.80, -2.32])
    vehicle("bus", bus, axles(3.35, -3.2, x=1.03, y=0.52), (0.52, 0.32, "rim_8a8f94"), size=[10.8, 2.45, 3.1], head=[0.86, 0.95, 5.41], tail=[1.02, 1.05, -5.42], rev=[0.80, 0.96, -5.42], ind=[1.10, 0.95, 5.41, 1.02, 1.32, -5.42])
    vehicle("fire", firetruck, axles(3.0, -1.75, -2.98, x=1.02, y=0.55), (0.55, 0.33, "rim_a0a4a8"), size=[8.6, 2.45, 3.0], head=[0.93, 1.12, 4.25], tail=[1.03, 1.02, -3.68], rev=[0.72, 1.02, -3.68], ind=[1.12, 0.90, 4.24, 1.03, 1.28, -3.68])
    vehicle("amb", ambulance, axles(1.92, -1.88, x=0.86, y=0.42), (0.42, 0.25, "rim_c7ccd2"), size=[6.0, 2.02, 2.8], head=[0.72, 0.92, 2.88], tail=[0.88, 1.55, -2.98], rev=[0.88, 1.28, -2.98], ind=[0.90, 0.90, 2.80, 0.88, 1.85, -2.98])
    vehicle("cng", cng, [(0, 0.28, 1.05, True), (0.60, 0.28, -0.85, False), (-0.60, 0.28, -0.85, False)], (0.28, 0.13, "rim_9a9a9a"), size=[2.9, 1.4, 1.9], head=[0, 0.90, 1.51], tail=[0.50, 0.78, -1.35], rev=[0.30, 0.78, -1.35], ind=[0.42, 0.94, 1.33, 0.60, 0.92, -1.33])
    vehicle("auto", auto, [(0, 0.27, 1.05, True), (0.56, 0.27, -0.92, False), (-0.56, 0.27, -0.92, False)], (0.27, 0.12, "rim_9a9a9a"), size=[2.8, 1.4, 2.25], head=[0, 0.80, 1.39], tail=[0.50, 0.50, -1.41], rev=[0.30, 0.50, -1.41], ind=[0.42, 0.84, 1.29, 0.62, 0.50, -1.41])
    vehicle("rickshaw", rickshaw, [(0, 0.45, 1.25, True, 0.45), (0.60, 0.55, -0.50, False, 0.55), (-0.60, 0.55, -0.50, False, 0.55)], (0.55, 0.05, "rim_9e9e9e", bike_wheel), size=[2.8, 1.2, 1.9], head=[0, 1.02, 1.2], tail=[0, 0.70, -1.02], rev=[], ind=[])
    out = os.path.abspath(OUT)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", export_yup=True, export_extras=True, export_apply=True, export_animations=False,
                              export_texcoords=False, export_tangents=False, export_materials="EXPORT", export_cameras=False, export_lights=False)
    print("written:", out, os.path.getsize(out) // 1024, "KB")


build_all()
sys.stdout.flush()
