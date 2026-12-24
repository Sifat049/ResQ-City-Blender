"""
Tools that all the Stage 2 scripts share: collections, materials, a fast way to build meshes, and instancing.
Nothing here knows about Dhaka.
"""
import gzip
import json
import math
import os

import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
TEX = os.path.join(HERE, "assets", "textures")
LAYOUT = os.path.join(HERE, "data", "city_layout.json.gz")

COLLECTIONS = {"CITY_GROUND": None, "ROAD_NETWORK": None, "MAIN_ROADS": "ROAD_NETWORK", "SECONDARY_ROADS": "ROAD_NETWORK", "SIDEWALKS": "ROAD_NETWORK",
               "BUILDING_FOOTPRINTS": None, "BUILDING_WALLS": "BUILDING_FOOTPRINTS", "BUILDING_ROOFS": "BUILDING_FOOTPRINTS", "BUILDING_DETAIL_NEAR": "BUILDING_FOOTPRINTS",
               "IMPORTANT_LANDMARKS": None, "INTERIORS": None, "VEGETATION": None, "STREET_ASSETS": None, "BASIC_VEHICLES": None, "LIGHTING": None, "CAMERAS": None, "ASSET_LIBRARY": None}


def load_layout():
    return json.load(gzip.open(LAYOUT, "rt", encoding="utf-8"))


def new_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.name = "ResQ City"
    s.unit_settings.system, s.unit_settings.scale_length = "METRIC", 1.0
    for n, up in COLLECTIONS.items():
        c = bpy.data.collections.new(n)
        (bpy.data.collections[up] if up else s.collection).children.link(c)
    return s


def coll(name):
    return bpy.data.collections[name]


# ------------------------------------------------------------------ colours and materials

def lin(c):
    """'e0d8c4' or (r, g, b) in screen colours -> the colour that Blender counts with."""
    if isinstance(c, str):
        c = [int(c[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)


def image(name, data=False):
    im = bpy.data.images.get(name + ".jpg") or bpy.data.images.load(os.path.join(TEX, name + ".jpg"))
    im.name = name + ".jpg"
    im.colorspace_settings.name = "Non-Color" if data else "sRGB"
    return im


class Mat:
    """A small helper to write a material in a few lines."""

    def __init__(self, name, rough=0.8, metal=0.0, col=(0.8, 0.8, 0.8), spec=None):
        self.m = bpy.data.materials.new(name)
        if self.m.node_tree is None:
            self.m.use_nodes = True
        self.t = self.m.node_tree
        self.t.nodes.clear()
        self.out = self.node("ShaderNodeOutputMaterial")
        self.b = self.node("ShaderNodeBsdfPrincipled")
        self.t.links.new(self.b.outputs[0], self.out.inputs["Surface"])
        self.b.inputs["Roughness"].default_value, self.b.inputs["Metallic"].default_value = rough, metal
        self.b.inputs["Base Color"].default_value = (*lin(col), 1)
        if spec is not None:
            self.b.inputs["Specular IOR Level"].default_value = spec
        self.m.diffuse_color = (*lin(col), 1)

    def node(self, kind, **kw):
        n = self.t.nodes.new(kind)
        for k, v in kw.items():
            setattr(n, k, v)
        return n

    def link(self, a, b):
        self.t.links.new(a, b)

    def tex(self, name, data=False, vector=None):
        n = self.node("ShaderNodeTexImage", image=image(name, data))
        if vector is not None:
            self.link(vector, n.inputs[0])
        return n.outputs["Color"]

    def normal(self, name, strength=1.0, vector=None):
        n = self.node("ShaderNodeNormalMap")
        n.inputs["Strength"].default_value = strength
        self.link(self.tex(name, True, vector), n.inputs["Color"])
        self.link(n.outputs[0], self.b.inputs["Normal"])

    def noise(self, scale, detail=2.0, rough=0.5):
        """Soft spots in the world, from 0 to 1. scale: spots per metre."""
        g = self.node("ShaderNodeNewGeometry")
        n = self.node("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value, n.inputs["Detail"].default_value, n.inputs["Roughness"].default_value = scale, detail, rough
        self.link(g.outputs["Position"], n.inputs["Vector"])
        return n.outputs[0]

    def ramp(self, value, a, b):
        n = self.node("ShaderNodeMapRange", clamp=True)
        n.inputs["From Min"].default_value, n.inputs["From Max"].default_value = a, b
        self.link(value, n.inputs["Value"])
        return n.outputs[0]

    def mix(self, a, b, f, how="MIX"):
        """a, b: a colour or a socket. f: a number or a socket."""
        n = self.node("ShaderNodeMix", data_type="RGBA", blend_type=how)
        for v, k in ((a, 6), (b, 7)):
            if hasattr(v, "links"):
                self.link(v, n.inputs[k])
            else:
                n.inputs[k].default_value = (*lin(v), 1)
        if hasattr(f, "links"):
            self.link(f, n.inputs[0])
        else:
            n.inputs[0].default_value = f
        return n.outputs[2]

    def attribute(self, name, kind="GEOMETRY"):
        return self.node("ShaderNodeAttribute", attribute_name=name, attribute_type=kind).outputs["Color"]

    def colour(self, socket):
        self.link(socket, self.b.inputs["Base Color"])
        return self


def plain(name, col, rough=0.7, metal=0.0, spec=None):
    return bpy.data.materials.get(name) or Mat(name, rough, metal, col, spec).m


# ------------------------------------------------------------------ meshes

class Mesh:
    """Collects faces and makes one object of them. Every face has its own corners, so edges stay sharp."""

    def __init__(self, *mats):
        self.mats, self.v, self.n, self.uv, self.m, self.t = list(mats), [], [], [], [], []

    def face(self, pts, uv=None, mat=0, tint=(1.0, 1.0, 1.0)):
        self.v += pts
        self.n.append(len(pts))
        self.uv += uv if uv else [(p[0], p[1]) for p in pts]
        self.m.append(mat)
        self.t.append(tint)

    def flat(self, v, f, z, size, mat=0):
        """Triangles that lie on the ground. size: metres of one picture."""
        for t in f:
            p = [v[k] for k in t]
            self.face([(x, y, z) for x, y in p], [(x / size, y / size) for x, y in p], mat)

    def box(self, c, s, a=0.0, mat=0, tint=(1.0, 1.0, 1.0), bottom=False, uv=1.0):
        """c: middle of the bottom, s: size, a: turned round z."""
        co, si = math.cos(a), math.sin(a)
        x, y, h = s[0] / 2, s[1] / 2, s[2]
        q = [(c[0] + i * x * co - j * y * si, c[1] + i * x * si + j * y * co) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        z0, z1 = c[2], c[2] + h
        for k in range(4):
            a_, b_ = q[k], q[(k + 1) % 4]
            L = s[k % 2]
            self.face([(*a_, z0), (*b_, z0), (*b_, z1), (*a_, z1)], [(0, 0), (L * uv, 0), (L * uv, h * uv), (0, h * uv)], mat, tint)
        self.face([(*p, z1) for p in q], [(p[0] * uv, p[1] * uv) for p in q], mat, tint)
        if bottom:
            self.face([(*p, z0) for p in q[::-1]], None, mat, tint)

    def tube(self, p, q, r0, r1=None, n=8, mat=0, cap=False, tint=(1.0, 1.0, 1.0)):
        r1 = r0 if r1 is None else r1
        p, q = np.array(p, float), np.array(q, float)
        d = (q - p) / (np.linalg.norm(q - p) + 1e-9)
        u = np.cross(d, (0, 0, 1) if abs(d[2]) < 0.9 else (1, 0, 0))
        u /= np.linalg.norm(u)
        w = np.cross(d, u)
        ring = [(math.cos(k * math.tau / n) * u + math.sin(k * math.tau / n) * w) for k in range(n)]
        a, b = [tuple(p + r0 * e) for e in ring], [tuple(q + r1 * e) for e in ring]
        for k in range(n):
            j = (k + 1) % n
            self.face([a[k], a[j], b[j], b[k]], [(0, 0), (1, 0), (1, 1), (0, 1)], mat, tint)
        if cap:
            self.face(b, None, mat, tint)

    def wall(self, ring, z0, z1, mat=0, size=2.0, closed=True, inward=0.0, mat_top=None):
        """An upright band along a line (a kerb). inward > 0 also makes a top of this width on the left side."""
        pts = ring + ring[:1] if closed else ring
        u = 0.0
        n = len(ring)
        side = []
        if inward:
            for i in range(n):
                a, b, c = ring[i - 1] if closed or i else ring[i], ring[i], ring[(i + 1) % n] if closed or i < n - 1 else ring[i]
                d1, d2 = np.subtract(b, a), np.subtract(c, b)
                d1, d2 = d1 / (np.hypot(*d1) + 1e-9), d2 / (np.hypot(*d2) + 1e-9)
                m = d1 + d2
                L = np.hypot(*m)
                m = m / L if L > 0.3 else d2
                side.append((b[0] - m[1] * inward, b[1] + m[0] * inward))
        for i, (a, b) in enumerate(zip(pts, pts[1:])):
            L = math.dist(a, b)
            if L < 1e-3:
                continue
            uv = (u / size, (u + L) / size)
            self.face([(*a, z0), (*b, z0), (*b, z1), (*a, z1)], [(uv[0], 0), (uv[1], 0), (uv[1], 0.6), (uv[0], 0.6)], mat)
            if inward:
                c, d = side[(i + 1) % n], side[i]
                self.face([(*a, z1), (*b, z1), (*c, z1 + 0.004), (*d, z1 + 0.004)], [(uv[0], 0.6), (uv[1], 0.6), (uv[1], 1), (uv[0], 1)], mat if mat_top is None else mat_top)
            u += L

    def build(self, name, where, smooth=False, normals=None, **props):
        if not self.n:
            return None
        me = bpy.data.meshes.new(name)
        n = np.array(self.n, np.int32)
        total = int(n.sum())
        me.vertices.add(total)
        me.loops.add(total)
        me.polygons.add(len(n))
        me.vertices.foreach_set("co", np.array(self.v, np.float32).ravel())
        me.loops.foreach_set("vertex_index", np.arange(total, dtype=np.int32))
        me.polygons.foreach_set("loop_start", np.concatenate([[0], np.cumsum(n)[:-1]]).astype(np.int32))
        for m in self.mats:
            me.materials.append(m)
        me.polygons.foreach_set("material_index", np.array(self.m, np.int32))
        me.polygons.foreach_set("use_smooth", np.full(len(n), smooth))
        me.uv_layers.new(name="UVMap").data.foreach_set("uv", np.array(self.uv, np.float32).ravel())
        t = np.array(self.t, np.float32)
        if (t != 1).any():
            a = me.color_attributes.new("tint", "BYTE_COLOR", "CORNER")
            rgba = np.repeat(np.concatenate([t, np.ones((len(t), 1), np.float32)], 1), n, axis=0)
            a.data.foreach_set("color", rgba.ravel())
        me.update(calc_edges=True)
        if normals is not None:
            me.normals_split_custom_set(normals)
        ob = bpy.data.objects.new(name, me)
        for k, v in props.items():
            ob[k] = v
        (where if hasattr(where, "objects") else coll(where)).objects.link(ob)
        return ob


# ------------------------------------------------------------------ many copies of the same thing

def scatter(name, where, kinds, spots, light=None):
    """
    Puts copies (instances) of objects on points. One object in the scene, whatever the number of copies.
    kinds: list of objects.  spots: list of dict(p=(x, y, z), rot=(0, 0, a), scale=s, kind=index, paint=(r, g, b))
    light: simpler objects in the same order. The viewport shows these, the picture uses the good ones.
    """
    if not spots:
        return None
    libs = []
    for tag, group in (("LIB_", kinds), ("LIB_viewport_", light or [])):
        lib = bpy.data.collections.new(tag + name)
        coll("ASSET_LIBRARY").children.link(lib)
        libs.append(lib)
        for i, o in enumerate(group):
            for c in list(o.users_collection):
                c.objects.unlink(o)
            o.name = f"{name}_{i:02d}_{o.name.split('.')[0]}"[:60]                  # "Separate Children" sorts by name
            lib.objects.link(o)
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(spots))
    me.vertices.foreach_set("co", np.array([s["p"] for s in spots], np.float32).ravel())
    for k, typ, get in (("rot", "FLOAT_VECTOR", lambda s: s["rot"]), ("size", "FLOAT", lambda s: s.get("scale", 1.0)), ("kind", "INT", lambda s: s.get("kind", 0)),
                        ("paint", "FLOAT_VECTOR", lambda s: s.get("paint", (0.8, 0.8, 0.8)))):
        a = me.attributes.new(k, typ, "POINT")
        a.data.foreach_set("vector" if typ == "FLOAT_VECTOR" else "value", np.array([get(s) for s in spots], np.int32 if typ == "INT" else np.float32).ravel())
    ob = bpy.data.objects.new(name, me)
    coll(where).objects.link(ob)
    g = bpy.data.node_groups.new("GN_" + name, "GeometryNodeTree")
    g.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    g.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    N = g.nodes
    i, o, inst = N.new("NodeGroupInput"), N.new("NodeGroupOutput"), N.new("GeometryNodeInstanceOnPoints")
    cols = []
    for lib in libs[:2 if light else 1]:
        col = N.new("GeometryNodeCollectionInfo")
        col.inputs["Collection"].default_value = lib
        col.inputs["Separate Children"].default_value = True
        col.inputs["Reset Children"].default_value = True
        cols.append(col.outputs[0])
    source = cols[0]
    if light:
        sw = N.new("GeometryNodeSwitch")
        sw.input_type = "GEOMETRY"
        g.links.new(N.new("GeometryNodeIsViewport").outputs[0], sw.inputs["Switch"])
        g.links.new(cols[0], sw.inputs["False"])
        g.links.new(cols[1], sw.inputs["True"])
        source = sw.outputs[0]
    inst.inputs["Pick Instance"].default_value = True

    def attr(name, typ):
        n = N.new("GeometryNodeInputNamedAttribute")
        n.data_type = typ
        n.inputs["Name"].default_value = name
        return n.outputs["Attribute"]

    g.links.new(i.outputs[0], inst.inputs["Points"])
    g.links.new(source, inst.inputs["Instance"])
    g.links.new(attr("kind", "INT"), inst.inputs["Instance Index"])
    turn = N.new("FunctionNodeEulerToRotation")
    g.links.new(attr("rot", "FLOAT_VECTOR"), turn.inputs[0])
    g.links.new(turn.outputs[0], inst.inputs["Rotation"])
    g.links.new(attr("size", "FLOAT"), inst.inputs["Scale"])
    g.links.new(inst.outputs[0], o.inputs[0])
    ob.modifiers.new("Copies", "NODES").node_group = g
    ob["copies"] = len(spots)
    return ob
