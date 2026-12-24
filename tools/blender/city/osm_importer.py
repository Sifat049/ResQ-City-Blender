"""
Stage 1, step 2: puts data/city_geo.json into Blender, checks it and takes pictures.

    Blender --background --python osm_importer.py            (Mac: /Applications/Blender.app/Contents/MacOS/Blender)
    python osm_importer.py                                   (with the Blender package from pip: bpy)
    ... osm_importer.py -- --no-pictures                     (only the scene and the checks)

This is the raw map: flat outlines and flat roads, to see that everything is in the right place.
It has NO heights and NO real buildings. Those are made in Stage 2 (road_generator.py, building_generator.py) and Stage 3.

1 Blender unit = 1 metre, +X = east, +Y = north, (0, 0, 0) = the middle of the boundary. The same as the game's map.json.

Collections:  RESQ_CITY > 01_Boundary, 02_Roads, 03_Footprints, 04_Areas, 05_Landmarks, 06_Points, 07_Routes
"""
import json
import math
import os
import sys

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
GEO_FILE = os.path.join(HERE, "data", "city_geo.json")
OUT = os.path.join(HERE, "preview")
BLEND = os.path.join(HERE, "stage1_map.blend")

# height of the flat layers (m), so that they do not lie in each other
Z = dict(ground=0.0, area=0.05, road=0.10, footprint=0.20, route=0.35, mark=0.50)
COLOURS = dict(ground="E9E4D8", water="9CC7E0", green="C5DBAE", other_area="DDD6C6", main="F0A63C", side="FFFFFF", foot="C9B79C",
               building="9AA3AE", hospital="D6455D", fire="E2571E", police="2F5FB3", university="6B4BB8", mosque="1E8A6B",
               other="7A5C3E", route="1F6FEB", boundary="333333")
KIND = dict(hospital="hospital", fire="fire", police="police", university="university", school="university", mosque="mosque")

# ---------------------------------------------------------------- scene helpers


def new_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.unit_settings.system, s.unit_settings.scale_length = "METRIC", 1.0
    return s


def collection(name, parent):
    c = bpy.data.collections.new(name)
    parent.children.link(c)
    return c


def material(name):
    """A plain colour without light and shadow, like on a paper map."""
    m = bpy.data.materials.get(name)
    if m:
        return m
    srgb = [int(COLOURS[name][i:i + 2], 16) / 255 for i in (0, 2, 4)]
    col = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in srgb] + [1.0]
    m = bpy.data.materials.new(name)
    if m.node_tree is None:
        m.use_nodes = True
    n = m.node_tree.nodes
    n.clear()
    e, o = n.new("ShaderNodeEmission"), n.new("ShaderNodeOutputMaterial")
    e.inputs["Color"].default_value = col
    m.node_tree.links.new(e.outputs[0], o.inputs["Surface"])
    m.diffuse_color = col
    return m


def mesh(name, verts, faces, mat, coll, edges=(), **props):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, edges, faces)
    me.materials.append(material(mat))
    me.update()
    ob = bpy.data.objects.new(name, me)
    for k, v in props.items():
        if v not in (None, ""):
            ob[k] = v
    coll.objects.link(ob)
    return ob


def upwards(p):
    """Corners in the order that makes the face look up."""
    a = sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(p, p[1:] + p[:1]))
    return p if a > 0 else p[::-1]


class Flat:
    """Collects many flat shapes in one mesh (one object is much faster than thousands)."""

    def __init__(self):
        self.v, self.f, self.ids = [], [], []

    def polygon(self, pts, z, osm=0):
        n = len(self.v)
        self.v += [(x, y, z) for x, y in upwards([tuple(p) for p in pts])]
        self.f.append(range(n, len(self.v)))
        self.ids.append(osm)

    def ribbon(self, pts, width, z, osm=0):
        h = width / 2
        for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
            d = math.hypot(x2 - x1, y2 - y1)
            if d > 0.01:
                nx, ny = -(y2 - y1) / d * h, (x2 - x1) / d * h
                self.polygon([(x1 - nx, y1 - ny), (x2 - nx, y2 - ny), (x2 + nx, y2 + ny), (x1 + nx, y1 + ny)], z, osm)
        for x, y in pts[1:-1]:                                             # round corners
            self.polygon([(x + h * math.cos(a * math.pi / 4), y + h * math.sin(a * math.pi / 4)) for a in range(8)], z, osm)

    def build(self, name, mat, coll):
        ob = mesh(name, self.v, self.f, mat, coll)
        at = ob.data.attributes.new("osm_id", "INT", "FACE")               # which OSM object a face comes from
        at.data.foreach_set("value", self.ids)
        return ob


# ---------------------------------------------------------------- the map


def import_map(d, scene):
    root = collection("RESQ_CITY", scene.collection)
    root["source"], root["origin_lat"], root["origin_lon"] = d["meta"]["source"], d["meta"]["origin"]["lat"], d["meta"]["origin"]["lon"]
    c = {n: collection(n, root) for n in ("01_Boundary", "02_Roads", "03_Footprints", "04_Areas", "05_Landmarks", "06_Points", "07_Routes")}
    w, h = (v / 2 for v in d["meta"]["size_m"])
    box = [(-w, -h), (w, -h), (w, h), (-w, h)]
    mesh("Ground", [(*p, Z["ground"]) for p in box], [(0, 1, 2, 3)], "ground", c["01_Boundary"])
    mesh("Boundary", [(*p, Z["mark"]) for p in box], [], "boundary", c["01_Boundary"], edges=[(0, 1), (1, 2), (2, 3), (3, 0)])

    for a in d["areas"]:
        k = a["kind"]
        mat = "water" if "water" in k else "green" if any(s in k for s in ("grass", "park", "garden", "pitch", "playground", "golf", "recreation", "wood", "scrub")) else None
        if mat:
            f = Flat()
            f.polygon(a["pts"], Z["area"], a["osm"])
            f.build("Area " + (a["name"] or k), mat, c["04_Areas"])["osm"] = a["osm"]

    classes = sorted({r["cls"] for r in d["roads"]})
    for cls in classes:
        f = Flat()
        for r in d["roads"]:
            if r["cls"] == cls:
                f.ribbon(r["pts"], r["width"], Z["road"] + (0.05 if cls in ("primary", "secondary") else 0), r["osm"])
        main = cls.split("_")[0] in ("primary", "secondary")
        f.build("Roads " + cls, "main" if main else "side" if any(r["cls"] == cls and r["drivable"] for r in d["roads"]) else "foot", c["02_Roads"])

    marked = {m["osm"]: m for m in d["landmarks"]}
    f = Flat()
    for b in d["buildings"]:
        m = marked.get(b["osm"])
        if m and "at" not in m and m["place_from"] == "osm building outline":
            g = Flat()
            g.polygon(b["pts"], Z["footprint"] + 0.05, int(b["osm"][1:]))
            ob = g.build("Footprint " + m["name"], KIND.get(m["kind"], "other"), c["03_Footprints"])
            ob["osm"], ob["height_from"] = b["osm"], b["height_from"]
        else:
            f.polygon(b["pts"], Z["footprint"], int(b["osm"][1:]))
    f.build("Footprints", "building", c["03_Footprints"])

    for m in d["landmarks"]:
        e = bpy.data.objects.new("LM " + m["name"], None)
        e.empty_display_type, e.empty_display_size, e.location = "SINGLE_ARROW", 40, (m["x"], m["y"], Z["mark"])
        for k in ("id", "kind", "status", "osm", "lat", "lon", "place_from", "note"):
            if m.get(k) not in (None, ""):
                e[k] = m[k]
        c["05_Landmarks"].objects.link(e)
    for p in d["points"]:
        e = bpy.data.objects.new(p["kind"], None)
        e.empty_display_type, e.empty_display_size, e.location = "PLAIN_AXES", 4, (p["x"], p["y"], Z["mark"])
        e["osm"] = str(p["osm"])
        c["06_Points"].objects.link(e)
    r = Flat()
    r.ribbon(d["routes"]["notun_bazar_to_uiu"]["pts"], 5, Z["route"])
    r.build("Route Notun Bazar to UIU", "route", c["07_Routes"])
    return c


# ---------------------------------------------------------------- checks


def check(d, c):
    """Compares the Blender scene with the numbers in the file. Any difference is an error."""
    bad = []

    def same(what, a, b, tol=0.0):
        ok = abs(a - b) <= tol
        print(f"  {'ok ' if ok else 'BAD'} {what}: {a:.2f} / {b:.2f}")
        if not ok:
            bad.append(what)

    faces = sum(len(o.data.polygons) for o in c["03_Footprints"].objects)
    same("building outlines (Blender / file)", faces, len(d["buildings"]))
    area = sum(p.area for o in c["03_Footprints"].objects for p in o.data.polygons)
    want = sum(b["area"] for b in d["buildings"])
    same("ground area of all buildings, m2", area, want, want * 0.002)
    down = sum(p.normal.z < 0.99 for o in c["03_Footprints"].objects for p in o.data.polygons)
    same("outlines that look down", down, 0)
    same("landmarks", len(c["05_Landmarks"].objects), len(d["landmarks"]))
    ids = {v.value for o in c["02_Roads"].objects for v in o.data.attributes["osm_id"].data}
    same("OSM roads", len(ids), len({r["osm"] for r in d["roads"]}))

    # the scale: distance of two landmarks in Blender against the distance on the round earth
    at = {o["id"]: o for o in c["05_Landmarks"].objects}
    a, b = at["vatara_police"], at["uiu"]
    p1, p2 = math.radians(a["lat"]), math.radians(b["lat"])
    s = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(b["lon"] - a["lon"]) / 2) ** 2
    same("police station to UIU, m (Blender / globe)", (Vector(a.location) - Vector(b.location)).length, 2 * 6371008.8 * math.asin(math.sqrt(s)), 6)
    print("CHECKS:", "all ok" if not bad else "FAILED " + ", ".join(bad))
    return not bad


# ---------------------------------------------------------------- pictures


def picture(scene, name, cx, cy, width, height, px):
    cam = scene.camera
    if cam is None:
        data = bpy.data.cameras.new("Map camera")
        cam = scene.camera = bpy.data.objects.new("Map camera", data)
        scene.collection.objects.link(cam)
        data.type, data.clip_end = "ORTHO", 2000
    cam.location, cam.data.ortho_scale = (cx, cy, 500), max(width, height)
    r = scene.render
    r.resolution_x, r.resolution_y, r.resolution_percentage = px, round(px * height / width), 100
    r.filepath = os.path.join(OUT, name)
    bpy.ops.render.render(write_still=True)


def render_settings(scene):
    scene.render.engine = "CYCLES"                                         # works without a graphics card
    scene.cycles.samples, scene.cycles.use_denoising, scene.cycles.max_bounces = 16, False, 0
    scene.view_settings.view_transform = "Standard"
    scene.render.image_settings.file_format = "PNG"


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    d = json.load(open(GEO_FILE, encoding="utf-8"))
    scene = new_scene()
    c = import_map(d, scene)
    ok = check(d, c)
    render_settings(scene)
    if "--no-pictures" not in args:
        os.makedirs(OUT, exist_ok=True)
        w, h = d["meta"]["size_m"]
        picture(scene, "map_all.png", 0, 0, w, h, 3600)
        picture(scene, "map_notun_bazar.png", -1440, -130, 560, 420, 1600)
        picture(scene, "map_uiu.png", 890, -90, 640, 480, 1600)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=BLEND, compress=True)
    print("written:", os.path.basename(BLEND), round(os.path.getsize(BLEND) / 1e6, 2), "MB")
    if not ok:
        sys.exit(1)


if __name__ == "__main__":
    main()
