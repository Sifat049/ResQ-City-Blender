"""
Stage 2: puts the landmarks that already have a real 3D model at their real place: UIU, United Medical College Hospital, Masjid Al Mustafa.
Stage 3 will add own models for the police station, the fire station, Madani Hospital and Unimart.

Models: "UIU 3D Packs" by MD Anik Hasan (mdanikhasan.com), CC BY-NC 4.0. Not for commercial use.

    python landmark_generator.py <folder of UIU-3D-Packs>      once: joins every model to one object -> assets/models/landmarks.blend
"""
import math
import os
import sys

import bpy

from city_kit import HERE, coll

LIBRARY = os.path.join(HERE, "assets", "models", "landmarks.blend")
FILES = dict(uiu="United International University - Main Building", umch="United Medical College Hospital", masjid="Masjid Al Mustafa")
NAMES = dict(uiu="United International University", umch="United Medical College Hospital", masjid="Masjid Al Mustafa")


def make_library(folder):
    out = []
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for k, f in FILES.items():
        path = os.path.join(folder, "models", f + ".blend")
        with bpy.data.libraries.load(path, link=False) as (src, dst):
            dst.objects = src.objects
        obs = [o for o in dst.objects if o and o.type == "MESH"]
        for o in obs:
            bpy.context.scene.collection.objects.link(o)
        bpy.context.view_layer.update()
        bpy.ops.object.select_all(action="DESELECT")
        for o in obs:
            o.data = o.data.copy()
            o.select_set(True)
        bpy.context.view_layer.objects.active = obs[0]
        bpy.ops.object.convert(target="MESH")
        bpy.ops.object.join()
        o = bpy.context.view_layer.objects.active
        o.parent = None
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        o.name = o.data.name = "LANDMARK_" + k
        for s in o.material_slots:
            s.material.name = f"MAT_{k}_" + s.material.name.split(".")[0]
        o["credit"] = "UIU 3D Packs by MD Anik Hasan, CC BY-NC 4.0"
        out.append(o)
        print(k, "triangles", sum(len(p.vertices) - 2 for p in o.data.polygons), "size", [round(v, 1) for v in o.dimensions], "materials", len(o.material_slots))
    for im in bpy.data.images:
        if im.has_data or im.packed_file:
            im.pack()
    os.makedirs(os.path.dirname(LIBRARY), exist_ok=True)
    bpy.data.libraries.write(LIBRARY, set(out), compress=True)
    print("written", LIBRARY, round(os.path.getsize(LIBRARY) / 1e6, 1), "MB")


def build(d):
    with bpy.data.libraries.load(LIBRARY, link=False) as (src, dst):
        dst.objects = ["LANDMARK_" + k for k in FILES]
    for o in dst.objects:
        k = o.name.split(".")[0].replace("LANDMARK_", "")
        m = d["models"][k]
        coll("IMPORTANT_LANDMARKS").objects.link(o)
        o.location, o.rotation_euler = (m["x"], m["y"], m["z"]), (0, 0, -math.radians(m["turn"]))
        o["place"], o["front_looks_to_degrees"] = NAMES[k], m["turn"]


if __name__ == "__main__":
    make_library(sys.argv[-1])
