"""
Stage 2: puts the whole city together, checks it, makes the pictures and saves resq_city.blend.

    Blender --background --python city_assembler.py                          everything
    ... city_assembler.py -- --render none                                   only the scene (fast)
    ... city_assembler.py -- --render street,uiu --width 1280 --samples 32   some pictures
    ... city_assembler.py -- --open                                          open the saved file and only make pictures

Order: terrain, roads, buildings, landmarks, environment, light, cameras, checks, save, pictures.
"""
import argparse
import json
import math
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True

import bpy                                                                    # noqa: E402
from mathutils import Vector                                                  # noqa: E402

import building_generator                                                     # noqa: E402
import environment_generator                                                  # noqa: E402
import landmark_details                                                       # noqa: E402
import landmark_generator                                                     # noqa: E402
import road_generator                                                         # noqa: E402
import terrain_generator                                                      # noqa: E402
from city_kit import coll, lin, load_layout, new_scene                        # noqa: E402

BLEND = os.path.join(HERE, "resq_city.blend")
RENDERS = os.path.join(HERE, "renders")
HAZE = 1.0
SUN = dict(azimuth=222, height=40)                                            # degrees. A winter afternoon in Dhaka

# name: place, looks at, lens (mm) or width (m) for the map view
CAMERAS = {
    "1_top_down": dict(at=(0, 0, 900), look=None, ortho=3613, size=(3.783, 1)),
    "2_aerial": dict(at=(-1885, -330, 128), look=(-1300, -105, -22), lens=30, size=(16, 9)),
    "3_street": dict(at=(-975.5, -88.2, 2.8), look=(-868, -69, 8.0), lens=24, size=(16, 9)),
    "4_notun_bazar": dict(at=(-1735, -300, 92), look=(-1572, -150, 6), lens=28, size=(16, 9)),
    "5_uiu": dict(at=(800, -318, 78), look=(958, -100, 16), lens=27, size=(16, 9)),
    # Stage 3: the landmarks from close
    "6_police": dict(at=(-1557, -147, 7.5), look=(-1571, -181, 4.6), lens=24, size=(16, 9)),
    "7_fire_station": dict(at=(-1577, -160, 9), look=(-1558, -131, 5.5), lens=26, size=(16, 9)),
    "8_madani_hospital": dict(at=(-1326, -65.5, 4), look=(-1347.5, -57, 9.5), lens=16, bright=0.75, size=(16, 9)),
    "9_unimart": dict(at=(946, -195, 7), look=(953.5, -223, 3.6), lens=20, size=(16, 9)),
}


def light(scene):
    a, h = math.radians(SUN["azimuth"]), math.radians(SUN["height"])
    to = Vector((math.sin(a) * math.cos(h), math.cos(a) * math.cos(h), math.sin(h)))
    s = bpy.data.lights.new("SUN_afternoon", "SUN")
    s.energy, s.angle, s.color = 5.0, math.radians(0.9), lin((1.0, 0.945, 0.86))
    o = bpy.data.objects.new("SUN_afternoon", s)
    o.rotation_euler = to.to_track_quat("Z", "Y").to_euler()
    coll("LIGHTING").objects.link(o)
    w = bpy.data.worlds.new("SKY_dhaka")
    scene.world = w
    if w.node_tree is None:
        w.use_nodes = True
    t = w.node_tree
    t.nodes.clear()
    out, bg, sky = t.nodes.new("ShaderNodeOutputWorld"), t.nodes.new("ShaderNodeBackground"), t.nodes.new("ShaderNodeTexSky")
    for kind in ("MULTIPLE_SCATTERING", "SINGLE_SCATTERING", "NISHITA"):
        try:
            sky.sky_type = kind
            break
        except TypeError:
            pass
    sky.sun_disc = False
    sky.sun_elevation, sky.sun_rotation = h, a
    for k, v in (("air_density", 1.0), ("aerosol_density", 1.6), ("dust_density", 1.6), ("ozone_density", 1.4)):
        if hasattr(sky, k):
            setattr(sky, k, v)
    bg.inputs["Strength"].default_value = 0.17
    t.links.new(sky.outputs[0], bg.inputs["Color"])
    t.links.new(bg.outputs[0], out.inputs["Surface"])


def cameras(scene):
    for name, c in CAMERAS.items():
        d = bpy.data.cameras.new("CAM_" + name)
        o = bpy.data.objects.new("CAM_" + name, d)
        o.location = c["at"]
        if c.get("ortho"):
            d.type, d.ortho_scale, d.clip_start, d.clip_end = "ORTHO", c["ortho"], 10, 2000
        else:
            o.rotation_euler = (Vector(c["look"]) - Vector(c["at"])).to_track_quat("-Z", "Y").to_euler()
            d.lens, d.clip_start, d.clip_end = c["lens"], 0.3 if c["at"][2] < 10 else 5, 60000
        coll("CAMERAS").objects.link(o)
    scene.camera = bpy.data.objects["CAM_2_aerial"]


def haze(scene, on=True):
    """The thin haze of the city: far things get a little paler. Made after the picture, so it costs nothing."""
    vl = scene.view_layers[0]
    vl.use_pass_mist = True
    m = scene.world.mist_settings
    m.start, m.depth, m.falloff = 60, 12000, "LINEAR"
    t = bpy.data.node_groups.new("Haze", "CompositorNodeTree") if hasattr(scene, "compositing_node_group") else None
    if t is None:
        scene.use_nodes = True
        t = scene.node_tree
        t.nodes.clear()
        out = t.nodes.new("CompositorNodeComposite")
    else:
        scene.compositing_node_group = t
        t.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
        out = t.nodes.new("NodeGroupOutput")
    rl = t.nodes.new("CompositorNodeRLayers")
    mix = t.nodes.new("ShaderNodeMix") if hasattr(bpy.types, "ShaderNodeMix") else None
    mix.data_type, mix.blend_type = "RGBA", "MIX"
    # mist: 0 near, 1 far. Never more than 30 %: otherwise the edges of the houses in front of the sky get a white line.
    # The empty land outside the map fades by its own material (terrain_generator.py).
    k, e, inv, top = (t.nodes.new("ShaderNodeMath") for _ in range(4))
    k.operation, e.operation, inv.operation, top.operation = "MULTIPLY", "EXPONENT", "SUBTRACT", "MINIMUM"
    k.inputs[1].default_value, inv.inputs[0].default_value, top.inputs[1].default_value = -HAZE, 1.0, 0.30
    k.name = "haze_strength"
    for x, y in ((rl.outputs["Mist"], k.inputs[0]), (k.outputs[0], e.inputs[0]), (e.outputs[0], inv.inputs[1]), (inv.outputs[0], top.inputs[0]), (top.outputs[0], mix.inputs[0])):
        t.links.new(x, y)
    t.links.new(rl.outputs["Image"], mix.inputs[6])
    mix.inputs[7].default_value = (1.50, 1.62, 1.78, 1)
    hue = t.nodes.new("CompositorNodeHueSat")
    hue.inputs["Saturation"].default_value = 1.16                             # natural, but a little stronger
    t.links.new(mix.outputs[2], hue.inputs["Image"])
    t.links.new(hue.outputs[0], out.inputs[0])


def settings(scene, width, samples):
    r, c = scene.render, scene.cycles
    r.engine = "CYCLES"
    c.samples, c.use_adaptive_sampling, c.adaptive_threshold = samples, True, 0.02
    c.max_bounces, c.diffuse_bounces, c.glossy_bounces, c.transparent_max_bounces = 4, 2, 2, 4
    c.caustics_reflective = c.caustics_refractive = False
    c.use_denoising = True
    try:
        c.denoiser = "OPENIMAGEDENOISE"
        c.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    except TypeError:
        pass
    r.use_persistent_data = True
    r.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Medium High Contrast"
    except TypeError:
        pass
    scene.view_settings.exposure = 0.10


def render(scene, names, width, samples, where=RENDERS):
    os.makedirs(where, exist_ok=True)
    settings(scene, width, samples)
    for name, c in CAMERAS.items():
        if names != ["all"] and not any(n and n in name for n in names):
            continue
        w, h = c["size"]
        px = int(width * 2) if c.get("ortho") else width
        scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = px, round(px * h / w), 100
        scene.camera = bpy.data.objects["CAM_" + name]
        flat = bool(c.get("ortho"))
        n = next((g.nodes["haze_strength"] for g in bpy.data.node_groups if "haze_strength" in g.nodes), None)
        if n:
            n.inputs[1].default_value = 0.0 if flat else -HAZE
        scene.view_settings.exposure = 0.55 if flat else c.get("bright", 0.10)
        scene.render.filepath = os.path.join(where, name + ".png")
        t = time.time()
        bpy.ops.render.render(write_still=True)
        if n:
            n.inputs[1].default_value = -HAZE
        print(f"picture {name}: {scene.render.resolution_x} x {scene.render.resolution_y}, {time.time() - t:.0f} s", flush=True)


def prepare_viewport(scene):
    """The saved file opens with Eevee, fast enough for a laptop: simple trees in the viewport, good trees in the picture."""
    scene.render.engine = "BLENDER_EEVEE"
    e = scene.eevee
    for k, v in (("taa_render_samples", 32), ("taa_samples", 8), ("use_raytracing", True), ("use_shadows", True)):
        if hasattr(e, k):
            setattr(e, k, v)
    scene.camera = bpy.data.objects["CAM_3_street"]
    scene.render.resolution_x, scene.render.resolution_y = 1920, 1080
    for sc in bpy.data.screens:
        for a in sc.areas:
            if a.type == "VIEW_3D":
                sp = a.spaces[0]
                sp.clip_start, sp.clip_end = 0.5, 20000
                sp.region_3d.view_perspective = "CAMERA"


def hide_library(scene):
    lc = scene.view_layers[0].layer_collection.children["ASSET_LIBRARY"]
    lc.exclude = True


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--render", default="all")
    a.add_argument("--width", type=int, default=1920)
    a.add_argument("--samples", type=int, default=64)
    a.add_argument("--out", default=RENDERS)
    a.add_argument("--open", action="store_true")
    a.add_argument("--no-save", action="store_true")
    o = a.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:] if not sys.argv[0].lower().endswith("blender") else [])
    if o.open:
        bpy.ops.wm.open_mainfile(filepath=BLEND)
        scene = bpy.context.scene
    else:
        d = load_layout()
        scene = new_scene()
        for name, f in (("terrain", terrain_generator.build), ("roads", road_generator.build), ("buildings", building_generator.build), ("landmarks", landmark_generator.build), ("details", landmark_details.build), ("environment", environment_generator.build)):
            t = time.time()
            r = f(d)
            print(f"{name:12}{time.time() - t:6.1f} s", r if isinstance(r, dict) else "", flush=True)
        light(scene)
        cameras(scene)
        haze(scene)
        hide_library(scene)
        settings(scene, o.width, o.samples)
        prepare_viewport(scene)
        if not o.no_save:
            for im in bpy.data.images:
                if not im.packed_file and im.source == "FILE":
                    im.pack()
            bpy.context.preferences.filepaths.save_version = 0
            bpy.ops.wm.save_as_mainfile(filepath=BLEND, compress=True)
            print("saved", os.path.basename(BLEND), round(os.path.getsize(BLEND) / 1e6, 1), "MB", flush=True)
    if o.render != "none":
        render(scene, o.render.split(","), o.width, o.samples, o.out)


if __name__ == "__main__":
    main()
