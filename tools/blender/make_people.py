"""
Makes the body parts of the people in the game: models/people.glb. Our own work, no downloaded model.

    pip install bpy
    python tools/blender/make_people.py

A person is 1.74 m tall. js/world/people-kit.js puts the parts together, gives them colours, and bends knees and elbows.
Every limb part starts at its joint: thigh at the hip, shin at the knee, upper arm at the shoulder, forearm at the elbow.
Blender: x = right hand side, -y = front, z = up.
"""
import math
import os

import bpy

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "src", "main", "resources", "static", "models", "people.glb")
bpy.ops.wm.read_factory_settings(use_empty=True)


def loft(name, rings, n=10, power=2.0, drop=None, top=True, bottom=True, extra=()):
    """A smooth skin over rings (z, half width, half depth, how far to the front). drop(angle from the front, z): leave this piece out."""
    v, f = [], []
    for z, rx, ry, fwd in rings:
        for k in range(n):
            t = 2 * math.pi * k / n
            c, s = math.cos(t), math.sin(t)
            e = 2 / power
            v.append((rx * abs(c) ** e * math.copysign(1, c), -fwd + ry * abs(s) ** e * math.copysign(1, s), z))
    for r in range(len(rings) - 1):
        for k in range(n):
            a, b = r * n + k, r * n + (k + 1) % n
            t = 2 * math.pi * (k + 0.5) / n
            front = abs((t - 1.5 * math.pi + math.pi) % (2 * math.pi) - math.pi)          # 0 = looks to the front
            if drop and drop(front, (rings[r][0] + rings[r + 1][0]) / 2):
                continue
            f.append((a, b, b + n, a + n) if rings[r + 1][0] > rings[r][0] else (b, a, a + n, b + n))
    up = rings[-1][0] > rings[0][0]
    if bottom:
        f.append(tuple(range(n - 1, -1, -1)) if up else tuple(range(n)))
    if top:
        o = (len(rings) - 1) * n
        f.append(tuple(o + k for k in range(n)) if up else tuple(o + k for k in range(n - 1, -1, -1)))
    for ev, ef in extra:
        o = len(v)
        v += ev
        f += [tuple(o + i for i in q) for q in ef]
    me = bpy.data.meshes.new(name)
    me.from_pydata(v, [], f)
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.update()
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    return o


def ball(x, y, z, rx, ry, rz, n=6, m=4):
    v, f = [], []
    for i in range(m + 1):
        a = math.pi * i / m
        for k in range(n):
            t = 2 * math.pi * k / n
            v.append((x + rx * math.sin(a) * math.cos(t), y + ry * math.sin(a) * math.sin(t), z - rz * math.cos(a)))
    for i in range(m):
        for k in range(n):
            f.append((i * n + k, i * n + (k + 1) % n, (i + 1) * n + (k + 1) % n, (i + 1) * n + k))
    return v, f


def only(name, balls):
    v, f = [], []
    for b in balls:
        bv, bf = ball(*b)
        o = len(v)
        v += bv
        f += [tuple(o + i for i in q) for q in bf]
    me = bpy.data.meshes.new(name)
    me.from_pydata(v, [], f)
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.update()
    bpy.context.scene.collection.objects.link(bpy.data.objects.new(name, me))


# body, standing on the ground
loft("torso", [(0.90, 0.150, 0.100, 0), (0.97, 0.158, 0.106, 0), (1.06, 0.146, 0.099, 0.004), (1.17, 0.154, 0.104, 0.008), (1.29, 0.178, 0.114, 0.010), (1.37, 0.192, 0.110, 0.004),
               (1.425, 0.176, 0.092, 0), (1.46, 0.105, 0.070, -0.004), (1.478, 0.062, 0.056, -0.004)], 12, 2.35)
loft("belt", [(0.925, 0.162, 0.111, 0), (0.965, 0.163, 0.112, 0)], 12, 2.35, top=False, bottom=False)
loft("neck", [(1.44, 0.052, 0.050, -0.006), (1.54, 0.047, 0.047, 0.0)], 8, top=False, bottom=False)
HEAD = [(1.500, 0.026, 0.028, 0.040), (1.514, 0.046, 0.054, 0.026), (1.540, 0.060, 0.076, 0.014), (1.578, 0.069, 0.089, 0.006), (1.618, 0.074, 0.096, 0.001),
        (1.660, 0.076, 0.098, -0.002), (1.700, 0.071, 0.091, -0.004), (1.732, 0.053, 0.069, -0.006), (1.750, 0.022, 0.030, -0.008)]
loft("head", HEAD, 12, 2.1, extra=[ball(0, -0.101, 1.598, 0.012, 0.016, 0.022), ball(-0.077, 0.004, 1.612, 0.010, 0.020, 0.028), ball(0.077, 0.004, 1.612, 0.010, 0.020, 0.028)])
only("eyewhite", [(-0.029, -0.0865, 1.634, 0.0135, 0.008, 0.0075), (0.029, -0.0865, 1.634, 0.0135, 0.008, 0.0075)])
only("eyes", [(-0.029, -0.0925, 1.634, 0.0062, 0.004, 0.0066), (0.029, -0.0925, 1.634, 0.0062, 0.004, 0.0066), (-0.030, -0.0905, 1.655, 0.0175, 0.006, 0.0038), (0.030, -0.0905, 1.655, 0.0175, 0.006, 0.0038)])
only("lips", [(0, -0.0855, 1.553, 0.021, 0.007, 0.0062)])

grow = lambda q, w, d=None, f=0.0: [(z + (0.012 if z > 1.7 else 0), rx + w, ry + (d if d is not None else w), fw + f) for z, rx, ry, fw in q]
CAP = [q for q in grow(HEAD, 0.010) if q[0] > 1.57]
loft("hair_short", [(1.580, 0.076, 0.094, -0.010)] + CAP[1:], 12, 2.1, lambda a, z: (a < 1.05 and z < 1.688) or (a < 1.75 and z < 1.628), bottom=False)
LONG = [(1.36, 0.088, 0.050, -0.075), (1.44, 0.094, 0.066, -0.052), (1.52, 0.092, 0.092, -0.022), (1.580, 0.088, 0.106, -0.008)] + grow([q for q in HEAD if q[0] > 1.6], 0.014)
loft("hair_long", LONG, 12, 2.1, lambda a, z: (a < 1.05 and z < 1.684) or (a < 1.6 and z < 1.60), bottom=False)
loft("hijab", [(1.33, 0.150, 0.128, 0.004), (1.40, 0.150, 0.110, 0.002), (1.455, 0.104, 0.086, 0.004), (1.500, 0.080, 0.086, 0.010)] + grow(HEAD[2:], 0.015), 12, 2.1, lambda a, z: a < 0.9 and 1.52 < z < 1.69, bottom=False)

# limbs, hanging down from their joint
loft("upperarm", [(0.052, 0.018, 0.022, 0), (0.036, 0.040, 0.044, 0), (0.0, 0.055, 0.059, 0), (-0.07, 0.054, 0.057, 0), (-0.17, 0.046, 0.049, 0), (-0.285, 0.042, 0.044, 0)], 8)
loft("forearm", [(0.02, 0.036, 0.038, 0), (-0.03, 0.040, 0.042, 0), (-0.12, 0.037, 0.038, 0), (-0.235, 0.026, 0.029, 0)], 8)
loft("hand", [(-0.225, 0.021, 0.027, 0), (-0.27, 0.017, 0.040, 0.004), (-0.33, 0.015, 0.041, 0.006), (-0.385, 0.012, 0.030, 0.006), (-0.405, 0.007, 0.016, 0.006)], 7)
loft("thigh", [(0.06, 0.060, 0.070, 0), (0.0, 0.084, 0.094, 0), (-0.12, 0.080, 0.088, 0), (-0.28, 0.066, 0.072, 0), (-0.455, 0.055, 0.060, 0)], 8)
loft("shin", [(0.03, 0.045, 0.050, 0), (-0.03, 0.055, 0.060, 0), (-0.13, 0.054, 0.062, -0.006), (-0.27, 0.047, 0.050, -0.002), (-0.395, 0.046, 0.050, 0)], 8)
loft("shoe", [(-0.375, 0.038, 0.044, 0.0), (-0.400, 0.043, 0.080, 0.026), (-0.428, 0.047, 0.124, 0.050), (-0.455, 0.047, 0.128, 0.050)], 8, 2.6)

bpy.ops.export_scene.gltf(filepath=OUT, export_format="GLB", export_materials="NONE", export_texcoords=False, export_animations=False)
print("people.glb", os.path.getsize(OUT) // 1024, "KB,", sum(len(p.vertices) - 2 for m in bpy.data.meshes for p in m.polygons), "triangles in all parts")
