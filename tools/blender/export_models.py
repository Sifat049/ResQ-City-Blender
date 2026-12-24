"""
Turns the Blender buildings of "UIU 3D Packs" into small files for the web game.

    git clone https://github.com/mdanikhasan-me/UIU-3D-Packs
    pip install bpy numpy pillow opencv-python-headless
    npm install gltfpack
    python tools/blender/export_models.py UIU-3D-Packs node_modules/gltfpack/cli.js

Models: "UIU 3D Packs" by MD Anik Hasan (mdanikhasan.com), CC BY-NC 4.0, converted and optimised for the web.

What happens to every building:
  1. triangles that nobody can see from outside are removed (a ray from the triangle must reach the open air);
  2. all plain colours go into one small palette picture, so they are one material; the other materials are joined;
  3. pictures are made smaller and saved as JPEG;
  4. the far version of a building with flat walls is a simple shape with photos of the real model on it (one material);
     round parts (dome, minaret) keep their real shape;  gltfpack compresses the files (meshopt);
  5. the outline on the ground is measured, for collisions (tools/blender/place_models.py puts it into map.json).

A new building: add a line to MODELS and run the script again with its key at the end.
"""
import json
import math
import os
import subprocess
import sys

import bpy
import cv2
import numpy as np
from mathutils import Vector
from mathutils.geometry import tessellate_polygon
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "..", "src", "main", "resources", "static", "models")
TMP = "/tmp/resq-models"

# key: file, how low the outline is cut (m), gap that is closed in the outline (m), round parts: x, y, radius, from which height (m)
MODELS = {
    "uiu": ("United International University - Main Building", 0.7, 7.5, []),
    "umch": ("United Medical College Hospital", 0.6, 2.0, []),
    "masjid": ("Masjid Al Mustafa", 0.6, 2.0, [(3, 2.5, 13.7, 26.9), (-22, -28.5, 4.2, 0)]),
}
BIGGEST_PICTURE = 1024          # near version
PHOTO = 2048                    # far version with photos: all photos together

# directions in which we look for open air: all around, from steeply down to straight up
DIRS = [Vector((math.cos(a) * math.cos(e), math.sin(a) * math.cos(e), math.sin(e)))
        for e, n in ((0.03, 16), (0.35, 12), (0.8, 8), (1.25, 4), (-0.35, 12), (-0.9, 8)) for a in (2 * math.pi * (i + 0.37 * e) / n for i in range(n))] + [Vector((0, 0, 1))]


def triangles():
    """Every triangle of the file in metres: corners, picture coordinates, material."""
    P, U, M, mats = [], [], [], []
    for o in bpy.context.scene.objects:
        if o.type != "MESH" or o.hide_render:
            continue
        me, w = o.data, np.array(o.matrix_world)
        me.calc_loop_triangles()
        v = np.empty(len(me.vertices) * 3)
        me.vertices.foreach_get("co", v)
        v = v.reshape(-1, 3) @ w[:3, :3].T + w[:3, 3]
        n = len(me.loop_triangles)
        t, l, m = np.empty(n * 3, int), np.empty(n * 3, int), np.empty(n, int)
        me.loop_triangles.foreach_get("vertices", t)
        me.loop_triangles.foreach_get("loops", l)
        me.loop_triangles.foreach_get("material_index", m)
        uv = np.zeros((len(me.loops), 2))
        if me.uv_layers.active:
            f = np.empty(len(me.loops) * 2)
            me.uv_layers.active.data.foreach_get("uv", f)
            uv = f.reshape(-1, 2)
        p = v[t].reshape(-1, 3, 3)
        if np.linalg.det(w[:3, :3]) < 0:
            p, l = p[:, ::-1], l.reshape(-1, 3)[:, ::-1].reshape(-1)
        ids = []
        for s in o.material_slots:
            if s.material not in mats:
                mats.append(s.material)
            ids.append(mats.index(s.material))
        P.append(p)
        U.append(uv[l].reshape(-1, 3, 2))
        M.append(np.array(ids)[np.minimum(m, len(ids) - 1)])
    return np.concatenate(P), np.concatenate(U), np.concatenate(M), mats


def seen(P):
    """+1: visible from its front, -1: only from its back (then it is turned round), 0: never visible."""
    tree = BVHTree.FromPolygons([tuple(p) for p in P.reshape(-1, 3)], [(i * 3, i * 3 + 1, i * 3 + 2) for i in range(len(P))])
    n = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
    size = np.linalg.norm(n, axis=1)
    out = np.zeros(len(P), int)
    mid = P.mean(1)
    for i in range(len(P)):
        if size[i] < 1e-7 or P[i, :, 2].max() < 0.04:
            continue
        N = Vector(n[i] / size[i])
        spots = [mid[i]] if size[i] < 0.3 else [mid[i]] + [mid[i] * 0.2 + P[i, k] * 0.8 for k in range(3)]
        for side in (1, -1):
            A = N * side
            for s in spots:
                o = Vector(s) + A * 0.012
                if any(d.dot(A) > 0.05 and tree.ray_cast(o, d)[0] is None for d in DIRS):
                    out[i] = side
                    break
            if out[i]:
                break
    return out


def picture_of(m):
    for n in m.node_tree.nodes if m.node_tree else []:
        if n.type == "TEX_IMAGE" and n.image:
            return n.image
    return None


def srgb(c):
    return 12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055


def colour_of(m):
    b = next((n for n in (m.node_tree.nodes if m.node_tree else []) if n.type == "BSDF_PRINCIPLED"), None)
    return [srgb(max(0, min(1, x))) for x in (b.inputs["Base Color"].default_value[:3] if b else m.diffuse_color[:3])]


def pictures(mats):
    """For every material: picture as an array (tinted), or None for a plain colour. Also the palette."""
    pics, plain = {}, []
    for i, m in enumerate(mats):
        im = picture_of(m)
        if im is None:
            plain.append(i)
            continue
        w, h = im.size
        a = np.empty(w * h * 4, np.float32)
        im.pixels.foreach_get(a)
        a = a.reshape(h, w, 4)[::-1, :, :3]
        tint = np.array(colour_of(m))
        linked = any(l.to_socket.name == "Base Color" and l.from_node.type == "TEX_IMAGE" for l in m.node_tree.links)
        if not linked:                                             # the picture is multiplied with a colour
            a = a * tint
        pics[i] = np.clip(a, 0, 1)
    return pics, plain


def material(name, array, biggest):
    k = biggest / max(array.shape[:2])
    if k < 1:
        array = cv2.resize(array, (max(1, int(array.shape[1] * k)), max(1, int(array.shape[0] * k))), interpolation=cv2.INTER_AREA)
    jpg = name != "palette"
    path = os.path.join(TMP, f"{name}_{biggest}" + (".jpg" if jpg else ".png"))
    cv2.imwrite(path, (array[:, :, ::-1] * 255).round().astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, 82] if jpg else [])
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.use_backface_culling = True
    t = m.node_tree.nodes.new("ShaderNodeTexImage")
    t.image = bpy.data.images.load(path)
    m.node_tree.links.new(t.outputs["Color"], m.node_tree.nodes["Principled BSDF"].inputs["Base Color"])
    return m


def outline(P, low, gap):
    """The outline on the ground of everything a person or a vehicle can bump into."""
    S, W = 10, 140
    im = np.zeros((W * S, W * S), np.uint8)
    q = P[(P[:, :, 2].max(1) > low) & (P[:, :, 2].min(1) < 3.3)]
    for t in np.stack([(q[:, :, 0] + W / 2) * S, (W / 2 - q[:, :, 1]) * S], -1).round().astype(np.int32):
        cv2.fillPoly(im, [t], 255)
        cv2.polylines(im, [t], True, 255)
    box = lambda m: cv2.getStructuringElement(cv2.MORPH_RECT, (int(m * S) | 1,) * 2)
    big = lambda a: max(cv2.findContours(a, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0], key=cv2.contourArea)
    full = np.zeros_like(im)
    cv2.fillPoly(full, [big(cv2.morphologyEx(im, cv2.MORPH_CLOSE, box(gap)))], 255)
    line = cv2.approxPolyDP(big(cv2.morphologyEx(full, cv2.MORPH_OPEN, box(1.8))), 0.7 * S, True)[:, 0]
    return [[round(x / S - W / 2, 2), round(W / 2 - y / S, 2)] for x, y in line.tolist()]


def simple_shape(P):
    """The building as a pile of flat blocks, measured from a height map. Returns [(corners, normal axis)] triangles."""
    S, W = 5, 140
    hm = np.zeros((W * S, W * S), np.float32)
    n = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
    up = P[np.abs(n[:, 2]) > 0.3 * np.linalg.norm(n, axis=1)]
    for t in up[np.argsort(up[:, :, 2].mean(1))]:
        q = np.stack([(t[:, 0] + W / 2) * S, (W / 2 - t[:, 1]) * S], -1).round().astype(np.int32)
        cv2.fillConvexPoly(hm, q, float(t[:, 2].mean()))
    hm = cv2.morphologyEx(cv2.medianBlur(hm, 5), cv2.MORPH_OPEN, np.ones((7, 7)))
    hist = np.histogram(hm, bins=np.arange(0.1, 70, 0.5))
    levels, left = [], hist[0].astype(float) / S / S
    while len(levels) < 9 and left.max() > 40:                             # the heights that many square metres have
        k = int(left.argmax())
        levels.append(hist[1][k] + 0.25)
        left[max(0, k - 3):k + 4] = 0
    out, z0 = [], 0.0
    for z1 in sorted(levels):
        im = (hm >= z1 - 0.6).astype(np.uint8) * 255 if z1 > 0.8 else (hm > 0.05).astype(np.uint8) * 255
        im = cv2.morphologyEx(im, cv2.MORPH_CLOSE, np.ones((9, 9)))
        cs, tree = cv2.findContours(im, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
        loops = {}
        for i, c in enumerate(cs):
            if cv2.contourArea(c) < 12 * S * S:
                continue
            a = cv2.approxPolyDP(c, 0.5 * S, True)[:, 0].astype(float)
            if len(a) >= 3:
                loops[i] = [(x / S - W / 2, W / 2 - y / S) for x, y in a]
        for i, l in loops.items():
            for (ax, ay), (bx, by) in zip(l, l[1:] + l[:1]):               # walls (the solid part is on the left of a -> b)
                a, b, c, d = (ax, ay, z0), (bx, by, z0), (bx, by, z1), (ax, ay, z1)
                out += [(a, b, c), (a, c, d)]
            if tree[0][i][3] < 0:                                          # roof, with its holes
                rings = [[Vector((x, y, z1)) for x, y in l]] + [[Vector((x, y, z1)) for x, y in loops[j]] for j in loops if tree[0][j][3] == i]
                flat = [tuple(v) for r in rings for v in r]
                for t in tessellate_polygon(rings):
                    t = [flat[k] for k in t]
                    if (t[1][0] - t[0][0]) * (t[2][1] - t[0][1]) - (t[1][1] - t[0][1]) * (t[2][0] - t[0][0]) < 0:
                        t.reverse()
                    out.append(tuple(t))
        z0 = z1
    return np.array(out)


def photos(P, key):
    """Photos of the building in the open Blender scene from 4 sides and from above, in one picture; and where a point is on it."""
    lo, hi = P.reshape(-1, 3).min(0), P.reshape(-1, 3).max(0)
    w, d, h = hi - lo
    # places in metres: front (+y) and back beside the sides on two rows, roof below
    size = max(w + d, 2 * h + d) + 1
    spot = {"+y": (0, 0), "-y": (0, h), "+x": (w, 0), "-x": (w, h), "+z": (0, 2 * h)}
    scene = bpy.context.scene
    for m in {o.active_material for o in scene.objects if o.type == "MESH"}:
        nt = m.node_tree
        tex = next(n for n in nt.nodes if n.type == "TEX_IMAGE")
        ao, mul, em = nt.nodes.new("ShaderNodeAmbientOcclusion"), nt.nodes.new("ShaderNodeMix"), nt.nodes.new("ShaderNodeEmission")
        ao.inputs["Distance"].default_value = 2.5
        mul.data_type, mul.blend_type = "RGBA", "MULTIPLY"
        mul.inputs["Factor"].default_value = 0.35
        nt.links.new(tex.outputs["Color"], mul.inputs[6])
        nt.links.new(ao.outputs["Color"], mul.inputs[7])
        nt.links.new(mul.outputs[2], em.inputs["Color"])
        nt.links.new(em.outputs[0], next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL").inputs["Surface"])
    scene.render.engine, scene.cycles.samples, scene.cycles.use_denoising = "CYCLES", 12, False
    scene.view_settings.view_transform = "Standard"
    scene.render.film_transparent = True
    scene.world = None
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.type, cam.data.clip_end = "ORTHO", 500
    scene.collection.objects.link(cam)
    scene.camera = cam
    mid, all_, k = (lo + hi) / 2, np.zeros((PHOTO, PHOTO, 3), np.float32), PHOTO / size
    for side, (a, b) in spot.items():
        look = {"+y": (0, 1, 0), "-y": (0, -1, 0), "+x": (1, 0, 0), "-x": (-1, 0, 0), "+z": (0, 0, 1)}[side]
        pw, ph = {"y": (w, h), "x": (d, h), "z": (w, d)}[side[1]]
        cam.location = Vector(mid) + Vector(look) * 200
        cam.rotation_euler = (0, 0, 0) if side == "+z" else (math.pi / 2, 0, {"+y": math.pi, "-y": 0, "+x": math.pi / 2, "-x": -math.pi / 2}[side])
        scene.render.resolution_x, scene.render.resolution_y = int(pw * k), int(ph * k)
        cam.data.ortho_scale = max(pw, ph)
        scene.render.filepath = os.path.join(TMP, "photo.png")
        bpy.ops.render.render(write_still=True)
        im = cv2.imread(scene.render.filepath, cv2.IMREAD_UNCHANGED)
        hole = (im[:, :, 3] < 128).astype(np.uint8)
        im = cv2.inpaint(im[:, :, :3], hole, 3, cv2.INPAINT_TELEA) if hole.mean() < 0.2 else np.where(hole[:, :, None] > 0, np.median(im[hole == 0][:, :3], 0).astype(np.uint8), im[:, :, :3])
        y, x = int(b * k), int(a * k)
        all_[y:y + im.shape[0], x:x + im.shape[1]] = im[:, :, ::-1] / 255.0

    def place(p, nrm):
        ax = "+z" if nrm[2] > 0.7 else ("+y" if nrm[1] > 0 else "-y") if abs(nrm[1]) >= abs(nrm[0]) else ("+x" if nrm[0] > 0 else "-x")
        a, b = spot[ax]
        u = {"+y": hi[0] - p[0], "-y": p[0] - lo[0], "+x": p[1] - lo[1], "-x": hi[1] - p[1], "+z": p[0] - lo[0]}[ax]
        v = hi[1] - p[1] if ax == "+z" else hi[2] - p[2]
        return (a + u) / size, 1 - (b + v) / size
    return all_, place


def add_part(P, U, mat):
    me = bpy.data.meshes.new("part")
    me.from_pydata(P.reshape(-1, 3).round(4).tolist(), [], [(k * 3, k * 3 + 1, k * 3 + 2) for k in range(len(P))])
    me.uv_layers.new().data.foreach_set("uv", U.reshape(-1))
    me.materials.append(mat)
    me.update()
    bpy.context.scene.collection.objects.link(bpy.data.objects.new("part", me))


def convert(repo, packer, key):
    name, low, gap, rounds = MODELS[key]
    bpy.ops.wm.open_mainfile(filepath=os.path.join(repo, "models", name + ".blend"))
    P, U, M, mats = triangles()
    total, info = len(P), {"outline": outline(P, low, gap), "height": round(float(np.percentile(P[:, :, 2], 97)), 1)}
    keep = seen(P)
    back = keep < 0
    P[back], U[back] = P[back][:, ::-1], U[back][:, ::-1]
    P, U, M = P[keep != 0], U[keep != 0], M[keep != 0]
    pics, plain = pictures(mats)
    pal = np.zeros((32, 32, 3), np.float32)                              # 8 x 8 colours of 4 x 4 pixels
    assert len(mats) <= 64 or not rounds
    for j, i in enumerate(plain):
        x, y = j % 8, j // 8
        pal[y * 4:y * 4 + 4, x * 4:x * 4 + 4] = colour_of(mats[i])
        assert y < 8, "more than 64 plain colours"
        U[M == i] = ((x + 0.5) / 8, 1 - (y + 0.5) / 8)

    def scene(biggest):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        for i, a in [(None, pal)] + list(pics.items()):
            s = np.isin(M, plain) if i is None else M == i
            if s.any():
                add_part(P[s], U[s], material(f"{key}_{i}" if i is not None else "palette", a, biggest))

    def save(tail):
        raw, out = os.path.join(TMP, key + tail + ".glb"), os.path.join(OUT, key + tail + ".glb")
        bpy.ops.export_scene.gltf(filepath=raw, export_format="GLB", export_animations=False, export_image_format="AUTO", export_tangents=False)
        subprocess.run(["node", packer, "-i", raw, "-o", out, "-c", "-vp", "15", "-vt", "14"], check=True)
        info["bytes" + tail] = os.path.getsize(out)

    scene(BIGGEST_PICTURE)
    save("")
    mid = P.mean(1)
    is_round = np.zeros(len(P), bool)
    for x, y, r, z in rounds:
        is_round |= (np.hypot(mid[:, 0] - x, mid[:, 1] - y) < r) & (P[:, :, 2].min(1) >= z)
    shape = simple_shape(P[~is_round])
    photo, place = photos(P, key)
    n = np.cross(shape[:, 1] - shape[:, 0], shape[:, 2] - shape[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1), 1e-9)[:, None]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    add_part(shape, np.array([[place(p, n[i]) for p in t] for i, t in enumerate(shape)]), material(key + "_photo", photo, PHOTO))
    if is_round.any():
        flat = U.copy()
        for j, i in enumerate(pics, len(plain)):                           # pictures are not needed here: their average colour is enough
            pal[j // 8 * 4:j // 8 * 4 + 4, j % 8 * 4:j % 8 * 4 + 4] = pics[i].mean((0, 1))
            flat[M == i] = ((j % 8 + 0.5) / 8, 1 - (j // 8 + 0.5) / 8)
        add_part(P[is_round], flat[is_round], material("palette", pal, 32))
    save("_far")
    info["far_triangles"] = int(len(shape) + is_round.sum())
    print(f"{key}: {total} triangles, {len(P)} can be seen, near {info['bytes'] // 1024} KB, far {info['bytes_far'] // 1024} KB, {len(info['outline'])} corners")
    return info


if __name__ == "__main__":
    os.makedirs(TMP, exist_ok=True)
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(HERE, "outlines.json")
    data = json.load(open(path)) if os.path.exists(path) else {}
    for k in sys.argv[3:] or MODELS:                                       # give a key to convert only that building
        data[k] = convert(sys.argv[1], sys.argv[2], k)
        json.dump(data, open(path, "w"), indent=1)
