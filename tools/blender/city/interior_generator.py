"""
Stage 4: builds the insides from data/interiors.json: floors, walls, doors, stairs, lifts, furniture and lamps.

Every floor of every building has its own collection, INTERIORS > IN_<building> > IN_<building>_<floor>, so one floor can be looked at alone.
The insides are hidden in the viewport (switch on the screen sign in the Outliner), so the city stays as fast as before.
The plans are estimates, see interior_plan.py.
"""
import json
import math
import os
import random

import bpy

from city_kit import HERE, Mat, Mesh, coll, lin, plain, scatter
from interior_plan import IN, KIT, LAND, LAND2, WALL, WAY

TREAD, SLAB = 0.29, 0.2


def glow(name, col, strength):
    m = Mat(name, 0.5, col=col)
    m.b.inputs["Emission Color"].default_value = (*lin(col), 1)
    m.b.inputs["Emission Strength"].default_value = strength
    return m.m


def materials():
    def tiles(name, col, joint, size, rough):
        g = Mat(name, rough, spec=0.4)
        b = g.node("ShaderNodeTexBrick", offset=0.0)
        for k, v in (("Color1", col), ("Color2", col), ("Mortar", joint)):
            b.inputs[k].default_value = (*lin(v), 1)
        for k, v in (("Scale", 1.0), ("Brick Width", size), ("Row Height", size), ("Mortar Size", 0.006)):
            b.inputs[k].default_value = v
        g.link(g.node("ShaderNodeUVMap", uv_map="UVMap").outputs[0], b.inputs["Vector"])
        g.colour(b.outputs["Color"])
        return g.m
    glass = Mat("MAT_in_glass", 0.05, 0.0, "d6e6ea")
    t, x = glass.node("ShaderNodeBsdfTransparent"), glass.node("ShaderNodeMixShader")
    x.inputs[0].default_value = 0.85
    glass.link(glass.b.outputs[0], x.inputs[1])
    glass.link(t.outputs[0], x.inputs[2])
    glass.link(x.outputs[0], glass.out.inputs["Surface"])
    return dict(wall=plain("MAT_in_wall", "ece7da", 0.85), dado=plain("MAT_in_dado", "8fa6a3", 0.45), ceil=plain("MAT_in_ceiling", "f3f2ee", 0.9), wtile=tiles("MAT_in_wall_tile", "e8eef0", "a9b4b6", 0.3, 0.25), slab=plain("MAT_in_concrete", "a9a59c", 0.9),
                tile=tiles("MAT_in_floor_tile", "d9d2c3", "a89f8e", 0.6, 0.28), grey=tiles("MAT_in_floor_grey", "aeb4b5", "7f8687", 0.6, 0.35), small=tiles("MAT_in_floor_small", "b9cdd0", "879a9d", 0.2, 0.3), vinyl=plain("MAT_in_vinyl", "b7cdc4", 0.35), rug=plain("MAT_in_carpet", "4c6377", 0.95),
                wood=plain("MAT_in_wood", "8f7259", 0.5), pale=plain("MAT_in_pale_wood", "c8b597", 0.5), dark=plain("MAT_in_dark_wood", "57473b", 0.45), steel=plain("MAT_in_steel", "aeb4b8", 0.3, 0.9), metal=plain("MAT_in_grey_metal", "7f8a90", 0.45, 0.5), white=plain("MAT_in_white", "f1f1ee", 0.35),
                black=plain("MAT_in_black", "1b1d20", 0.5), blue=plain("MAT_in_blue", "2f5f93", 0.6), green=plain("MAT_in_green", "2f7a55", 0.6), red=plain("MAT_in_red", "b8231d", 0.4), yellow=plain("MAT_in_yellow", "d9a52a", 0.5), sheet=plain("MAT_in_sheet", "dfe9ee", 0.9), card=plain("MAT_in_carton", "ab9372", 0.9),
                board=plain("MAT_in_board", "f7f8f7", 0.15), leaf=plain("MAT_in_leaf", "3c6b34", 0.6), screen=glow("MAT_in_screen", "6fa3d8", 0.9), lamp=glow("MAT_in_lamp", "fff4e0", 9.0), exit=glow("MAT_in_exit", "19c56a", 2.2), glass=glass.m)


# ------------------------------------------------------------------ furniture: boxes (x, y, z of the bottom, size x, y, z, material). The back is at +y

def legs(w, d, h, m="metal", t=0.04):
    return [(i * (w / 2 - t), j * (d / 2 - t), 0, t, t, h, m) for i in (-1, 1) for j in (-1, 1)]


def chair(x=0.0, y=0.0, m="blue", turn=1):
    return [(x, y, 0.43, 0.42, 0.42, 0.04, m), (x, y + turn * 0.2, 0.47, 0.42, 0.04, 0.4, m)] + [(x + i * 0.18, y + j * 0.18, 0, 0.03, 0.03, 0.43, "metal") for i in (-1, 1) for j in (-1, 1)]


def office_chair(x=0.0, y=0.0):
    return [(x, y, 0.44, 0.46, 0.46, 0.07, "black"), (x, y + 0.22, 0.55, 0.44, 0.05, 0.5, "black"), (x, y, 0.08, 0.05, 0.05, 0.36, "steel"), (x, y, 0.04, 0.5, 0.05, 0.04, "steel"), (x, y, 0.04, 0.05, 0.5, 0.04, "steel")]


def computer(x, y, z, turn=1):
    return [(x, y, z, 0.2, 0.15, 0.02, "black"), (x, y + turn * 0.02, z, 0.04, 0.03, 0.18, "black"), (x, y, z + 0.14, 0.52, 0.03, 0.32, "black"), (x, y - turn * 0.018, z + 0.16, 0.48, 0.004, 0.28, "screen"), (x, y - turn * 0.24, z, 0.42, 0.14, 0.02, "black")]


def goods(w, d, h, rows, seed, both=False, z0=0.12):
    r, out, col = random.Random(seed), [], ("red", "blue", "yellow", "green", "white", "card", "sheet")
    for k in range(rows):
        z = z0 + k * h
        out.append((0, 0, z - 0.03, w, d, 0.03, "white" if both else "metal"))
        for y in ((-d / 4, d / 4) if both else (0,)):
            x = -w / 2 + 0.05
            while x < w / 2 - 0.12:
                q = min(r.uniform(0.14, 0.42), w / 2 - 0.04 - x)
                out.append((x + q / 2, y, z, q - 0.02, (d / 2 if both else d) * 0.8, h * r.uniform(0.45, 0.8), r.choice(col)))
                x += q
    return out


def bed(w, extra=()):
    b = [(0, 0.05, 0.42, w * 0.9, 2.0, 0.08, "white"), (0, 0.05, 0.5, w * 0.86, 1.94, 0.14, "sheet"), (0, 0.78, 0.64, w * 0.6, 0.34, 0.09, "white"), (0, -0.35, 0.64, w * 0.88, 1.1, 0.02, "blue"), (0, 1.0, 0.3, w * 0.9, 0.04, 0.65, "metal"), (0, -0.93, 0.3, w * 0.9, 0.04, 0.4, "metal")]
    return b + [(i * w * 0.4, j * 0.9 + 0.04, 0, 0.05, 0.05, 0.42, "metal") for i in (-1, 1) for j in (-1, 1)] + list(extra)


def table_with_chairs(w, d, n):
    b = [(0, 0, 0.72, w, d, 0.04, "pale")] + legs(w, d, 0.72)
    for i in range(n):
        x = (i - (n - 1) / 2) * w / n
        b += chair(x, -d / 2 - 0.22, "blue", -1) + chair(x, d / 2 + 0.22, "blue", 1)
    return b


def furniture():
    f = dict(
        desk=[(0, 0, 0.72, 1.4, 0.7, 0.04, "wood"), (-0.67, 0, 0, 0.04, 0.64, 0.72, "wood"), (0.45, 0, 0.1, 0.44, 0.6, 0.62, "wood"), (0, -0.28, 0.25, 1.3, 0.02, 0.47, "wood"), (-0.25, 0.05, 0.76, 0.3, 0.22, 0.02, "white")] + computer(0.3, -0.12, 0.76),
        chair=chair(), office_chair=office_chair(),
        bench_desk=[(0, -0.2, 0.7, 1.2, 0.4, 0.03, "pale"), (0, -0.38, 0.3, 1.16, 0.02, 0.4, "pale"), (0, 0.22, 0.42, 1.2, 0.32, 0.03, "pale"), (0, 0.38, 0.5, 1.2, 0.03, 0.35, "pale")] + [(i * 0.55, y, 0, 0.04, 0.3, h, "metal") for i in (-1, 1) for y, h in ((-0.2, 0.7), (0.24, 0.42))],
        pc_desk=[(0, -0.22, 0.72, 1.2, 0.65, 0.03, "pale"), (-0.57, -0.22, 0, 0.03, 0.6, 0.72, "pale"), (0.57, -0.22, 0, 0.03, 0.6, 0.72, "pale"), (0, -0.5, 0.35, 1.1, 0.02, 0.37, "pale"), (0.4, -0.25, 0.02, 0.18, 0.42, 0.42, "black")] + computer(0, -0.32, 0.75) + office_chair(0, 0.3),
        teacher_desk=[(0, 0, 0.74, 1.5, 0.7, 0.04, "wood"), (0, 0.3, 0.1, 1.42, 0.03, 0.64, "wood"), (-0.72, 0, 0, 0.04, 0.66, 0.74, "wood"), (0.72, 0, 0, 0.04, 0.66, 0.74, "wood")] + computer(0.4, 0, 0.78, -1),
        board=[(0, 0, 0, 3.0, 0.04, 1.2, "board"), (0, -0.01, -0.03, 3.06, 0.05, 0.04, "steel"), (0, -0.01, 1.2, 3.06, 0.05, 0.04, "steel"), (-1.52, -0.01, 0, 0.04, 0.05, 1.2, "steel"), (1.52, -0.01, 0, 0.04, 0.05, 1.2, "steel")],
        seats=[(0, 0.05, 0.36, 2.1, 0.06, 0.06, "steel"), (-0.8, 0.05, 0, 0.06, 0.5, 0.36, "steel"), (0.8, 0.05, 0, 0.06, 0.5, 0.36, "steel")] + [q for i in range(4) for q in ((-0.81 + i * 0.54, -0.02, 0.42, 0.48, 0.46, 0.04, "steel"), (-0.81 + i * 0.54, 0.23, 0.48, 0.48, 0.04, 0.4, "steel"))],
        sofa=[(0, 0, 0.1, 1.9, 0.8, 0.3, "dark"), (0, 0.3, 0.4, 1.9, 0.2, 0.42, "dark"), (-0.86, 0, 0.4, 0.18, 0.8, 0.2, "dark"), (0.86, 0, 0.4, 0.18, 0.8, 0.2, "dark"), (-0.39, -0.1, 0.4, 0.74, 0.56, 0.08, "black"), (0.39, -0.1, 0.4, 0.74, 0.56, 0.08, "black")],
        reception=[(0, -0.3, 0, 3.0, 0.12, 1.08, "wood"), (0, -0.26, 1.08, 3.06, 0.32, 0.04, "white"), (0, 0.1, 0.72, 2.9, 0.6, 0.04, "pale"), (-1.44, 0.05, 0, 0.08, 0.7, 1.08, "wood"), (1.44, 0.05, 0, 0.08, 0.7, 1.08, "wood")] + computer(-0.6, 0, 0.76) + computer(0.7, 0, 0.76),
        shelf=[(i * 0.48, j * 0.18, 0, 0.04, 0.04, 2.0, "metal") for i in (-1, 1) for j in (-1, 1)] + goods(1.0, 0.4, 0.46, 4, 1, z0=0.15) + [(0, 0, 1.96, 1.0, 0.4, 0.03, "metal")],
        cabinet=[(0, 0, 0, 0.9, 0.45, 1.85, "metal"), (-0.225, -0.23, 0.08, 0.42, 0.015, 1.7, "white"), (0.225, -0.23, 0.08, 0.42, 0.015, 1.7, "white"), (-0.04, -0.245, 0.9, 0.02, 0.02, 0.16, "steel"), (0.04, -0.245, 0.9, 0.02, 0.02, 0.16, "steel")],
        locker=[(0, 0, 0, 0.9, 0.5, 1.9, "metal")] + [q for i in (-1, 0, 1) for z in (0.08, 1.0) for q in ((i * 0.3, -0.255, z, 0.27, 0.015, 0.84, "blue"), (i * 0.3 + 0.09, -0.27, z + 0.4, 0.02, 0.02, 0.1, "steel"))],
        table4=table_with_chairs(1.5, 0.8, 2), table8=table_with_chairs(2.6, 1.2, 4),
        counter=[(0, 0, 0.08, 2.0, 0.6, 0.78, "white"), (0, -0.02, 0.86, 2.02, 0.65, 0.05, "steel"), (0.5, 0, 0.88, 0.5, 0.4, 0.035, "black"), (0.5, 0.22, 0.91, 0.03, 0.03, 0.22, "steel"), (-0.6, 0.05, 0.91, 0.5, 0.35, 0.2, "metal")] + [(i * 0.66, -0.305, 0.14, 0.6, 0.015, 0.66, "sheet") for i in (-1, 0, 1)],
        bed=bed(1.0, [(0.0, 0.98, 1.4, 0.9, 0.05, 0.18, "white")]),
        icu_bed=bed(1.0, [(0.55, 0.85, 0, 0.05, 0.05, 1.9, "steel"), (0.55, 0.85, 1.35, 0.34, 0.12, 0.28, "black"), (0.55, 0.785, 1.38, 0.3, 0.005, 0.22, "screen"), (-0.55, 0.8, 0, 0.32, 0.4, 0.7, "white"), (-0.6, 0.95, 0.7, 0.03, 0.03, 1.2, "steel"), (-0.6, 0.95, 1.6, 0.1, 0.06, 0.25, "sheet")]),
        bunk=[(i * 0.43, j * 0.95, 0, 0.05, 0.05, 1.75, "metal") for i in (-1, 1) for j in (-1, 1)] + [q for z in (0.4, 1.3) for q in ((0, 0, z, 0.9, 1.94, 0.05, "metal"), (0, 0, z + 0.05, 0.84, 1.88, 0.1, "sheet"), (0, 0.72, z + 0.15, 0.5, 0.32, 0.08, "white"), (0, -0.3, z + 0.15, 0.86, 1.1, 0.02, "green"))] + [(0.43, 0, 1.55, 0.03, 1.2, 0.03, "metal")],
        exam_bed=[(0, 0, 0.62, 0.68, 1.85, 0.1, "green"), (0, 0.7, 0.72, 0.5, 0.35, 0.07, "white")] + legs(0.66, 1.8, 0.62, "steel"),
        op_table=[(0, 0, 0, 0.5, 0.7, 0.1, "steel"), (0, 0, 0.1, 0.25, 0.3, 0.7, "steel"), (0, 0, 0.8, 0.55, 1.9, 0.08, "black"), (0, 0, 0.88, 0.55, 1.88, 0.03, "green"), (0, 0, 2.55, 0.06, 0.06, 0.5, "steel"), (0, 0.1, 2.35, 0.7, 0.7, 0.1, "white"), (0, 0.1, 2.34, 0.55, 0.55, 0.01, "lamp")],
        trolley=[(0, 0, 0.82, 0.7, 0.45, 0.03, "steel"), (0, 0, 0.35, 0.7, 0.45, 0.03, "steel"), (0.1, 0, 0.85, 0.35, 0.25, 0.05, "white"), (-0.22, 0.05, 0.85, 0.12, 0.12, 0.16, "blue")] + legs(0.7, 0.45, 0.82, "steel", 0.03),
        xray=[(0, 0.1, 0.55, 0.8, 2.1, 0.1, "white"), (0, 0.1, 0.1, 0.6, 1.2, 0.45, "white"), (0.75, 0.3, 0, 0.3, 0.4, 2.2, "white"), (0.35, 0.3, 1.9, 0.9, 0.2, 0.18, "white"), (0, 0.3, 1.35, 0.35, 0.35, 0.55, "metal"), (0, 0.3, 1.28, 0.24, 0.24, 0.08, "black")],
        wc=[(-0.46, 0, 0.12, 0.03, 1.4, 1.9, "pale"), (0.46, 0, 0.12, 0.03, 1.4, 1.9, "pale"), (-0.36, -0.69, 0.12, 0.2, 0.03, 1.9, "pale"), (0.36, -0.69, 0.12, 0.2, 0.03, 1.9, "pale"), (-0.16, -0.45, 0.14, 0.03, 0.5, 1.8, "blue"), (0, 0.42, 0, 0.36, 0.5, 0.4, "white"), (0, 0.6, 0.4, 0.4, 0.17, 0.38, "white"), (0, 0.38, 0.4, 0.38, 0.42, 0.03, "white")],
        basin=[(0, 0, 0.75, 0.55, 0.42, 0.14, "white"), (0, 0.1, 0, 0.16, 0.16, 0.75, "white"), (0, -0.02, 0.885, 0.4, 0.28, 0.01, "metal"), (0, 0.16, 0.89, 0.03, 0.03, 0.18, "steel"), (0, 0.2, 1.2, 0.5, 0.02, 0.6, "board")],
        gondola=[(0, 0, 0, 2.38, 0.86, 0.12, "white"), (0, 0, 0.1, 2.36, 0.05, 1.7, "white"), (0, 0, 1.78, 2.38, 0.5, 0.05, "red")] + goods(2.34, 0.84, 0.42, 4, 7, True, 0.15),
        checkout=[(0, 0.1, 0, 0.6, 1.8, 0.85, "white"), (0, 0.3, 0.85, 0.5, 1.2, 0.02, "black"), (0.05, -0.55, 0.85, 0.5, 0.45, 0.05, "steel"), (-0.05, -0.45, 0.9, 0.36, 0.06, 0.3, "black"), (0.38, -0.3, 0.0, 0.2, 0.3, 0.9, "red")] + [(0.0, -0.85, 0, 0.05, 0.05, 2.0, "steel"), (0.0, -0.85, 1.95, 0.3, 0.12, 0.25, "red")],
        fridge=[(0, 0.33, 0, 1.8, 0.08, 2.0, "white"), (-0.88, 0, 0, 0.04, 0.72, 2.0, "white"), (0.88, 0, 0, 0.04, 0.72, 2.0, "white"), (0, 0, 1.85, 1.8, 0.72, 0.15, "white"), (0, 0, 0, 1.8, 0.72, 0.2, "white"), (0, -0.1, 1.83, 1.6, 0.1, 0.02, "lamp"), (0, -0.35, 0.2, 1.74, 0.012, 1.65, "glass")] + goods(1.7, 0.6, 0.4, 4, 5, z0=0.25),
        crates=[(0, 0, 0, 1.2, 1.0, 0.14, "pale"), (-0.3, -0.25, 0.14, 0.55, 0.46, 0.42, "card"), (0.3, -0.25, 0.14, 0.55, 0.46, 0.42, "card"), (-0.3, 0.25, 0.14, 0.55, 0.46, 0.42, "card"), (0.3, 0.25, 0.14, 0.55, 0.46, 0.42, "card"), (-0.25, 0, 0.56, 0.55, 0.5, 0.42, "card"), (0.32, 0.1, 0.56, 0.5, 0.46, 0.3, "card")],
        gear_rack=[(0, 0.2, 0, 1.8, 0.05, 1.9, "metal"), (0, 0, 1.8, 1.8, 0.45, 0.04, "metal"), (0, 0, 0.15, 1.8, 0.45, 0.04, "metal")] + [q for i in range(4) for q in ((-0.67 + i * 0.45, 0.02, 0.85, 0.34, 0.2, 0.75, "yellow"), (-0.67 + i * 0.45, -0.085, 1.05, 0.35, 0.01, 0.06, "sheet"), (-0.67 + i * 0.45, 0, 1.84, 0.28, 0.32, 0.18, "red"), (-0.75 + i * 0.45, -0.02, 0.19, 0.12, 0.3, 0.32, "black"), (-0.6 + i * 0.45, -0.02, 0.19, 0.12, 0.3, 0.32, "black"))],
        hose_rack=[(-0.78, 0, 0, 0.05, 0.55, 1.6, "red"), (0.78, 0, 0, 0.05, 0.55, 1.6, "red")] + [(0, 0, z, 1.55, 0.5, 0.04, "red") for z in (0.15, 0.62, 1.1, 1.56)] + [(-0.5 + i * 0.5, 0, z, 0.4, 0.4, 0.16, "sheet") for i in range(3) for z in (0.19, 0.66, 1.14)],
        radio_desk=[(0, 0.05, 0.72, 2.0, 0.75, 0.04, "pale"), (-0.98, 0.05, 0, 0.04, 0.7, 0.72, "pale"), (0.98, 0.05, 0, 0.04, 0.7, 0.72, "pale"), (0.75, 0.2, 0.76, 0.35, 0.25, 0.2, "black"), (0.62, 0.05, 0.76, 0.04, 0.04, 0.22, "steel")] + computer(-0.55, 0.2, 0.76) + computer(0.1, 0.2, 0.76),
        screen=[(0, 0, 0, 1.6, 0.05, 0.92, "black"), (0, -0.03, 0.03, 1.54, 0.005, 0.86, "screen")],
        rack=[(0, 0, 0, 0.7, 0.9, 2.0, "black")] + [(0, -0.455, 0.2 + i * 0.22, 0.6, 0.01, 0.16, "metal") for i in range(8)] + [(0.24, -0.462, 0.26 + i * 0.22, 0.05, 0.005, 0.03, "exit") for i in range(8)],
        mat=[(0, 0, 0.005, 0.66, 1.15, 0.012, "green"), (0, 0, 0.017, 0.54, 1.02, 0.003, "red")],
        bunk_bench=[(0, 0, 0.4, 1.8, 0.4, 0.05, "pale"), (-0.7, 0, 0, 0.06, 0.36, 0.4, "metal"), (0.7, 0, 0, 0.06, 0.36, 0.4, "metal")],
        extinguisher=[(0, 0, 0.0, 0.14, 0.14, 0.42, "red"), (0, 0, 0.42, 0.06, 0.06, 0.08, "black"), (0, 0.09, 0.15, 0.18, 0.02, 0.2, "white")],
        hose_box=[(0, 0, 0, 0.7, 0.2, 0.8, "red")], exit_sign=[(0, 0, 0, 0.5, 0.05, 0.2, "white"), (0, -0.028, 0.02, 0.46, 0.004, 0.16, "exit")],
        lamp=[(0, 0, -0.05, 1.2, 0.3, 0.05, "white"), (0, 0, -0.054, 1.14, 0.25, 0.004, "lamp")],
        fan=[(0, 0, -0.35, 0.03, 0.03, 0.35, "white"), (0, 0, -0.45, 0.2, 0.2, 0.1, "white"), (0, 0, -0.42, 1.3, 0.13, 0.012, "white"), (0, 0, -0.42, 0.13, 1.3, 0.012, "white")],
        bars=[(-0.45 + i * 0.1, 0, 0, 0.022, 0.022, 2.9, "metal") for i in range(10)] + [(0, 0, z, 1.0, 0.03, 0.04, "metal") for z in (0.05, 1.1, 2.1)])
    r = random.Random(3)
    f["books"] = [(0, 0.2, 0, 1.8, 0.03, 2.05, "wood"), (-0.88, 0, 0, 0.04, 0.42, 2.05, "wood"), (0.88, 0, 0, 0.04, 0.42, 2.05, "wood"), (0, 0, 2.02, 1.8, 0.42, 0.04, "wood")]
    for k in range(6):
        f["books"].append((0, 0, 0.08 + k * 0.33, 1.74, 0.4, 0.025, "wood"))
        x = -0.84
        while x < 0.72:
            w = r.uniform(0.08, 0.2)
            f["books"].append((x + w / 2, 0.05, 0.105 + k * 0.33, w - 0.01, 0.24, r.uniform(0.19, 0.27), r.choice(("red", "blue", "green", "dark", "yellow", "white", "black"))))
            x += w
    f["plant"] = [(0, 0, 0, 0.3, 0.3, 0.32, "dark")]
    return f


def make_kit(M):
    names = list(M)
    out = {}
    for k, boxes in furniture().items():
        me = Mesh(*[M[n] for n in names])
        for x, y, z, sx, sy, sz, m in boxes:
            me.box((x, y, z), (sx, sy, sz), 0, names.index(m), bottom=True)
        if k == "plant":
            r = random.Random(4)
            for _ in range(46):
                a, e, L = r.uniform(0, math.tau), r.uniform(0.5, 1.45), r.uniform(0.35, 0.7)
                q = (math.cos(a) * math.cos(e) * L, math.sin(a) * math.cos(e) * L, 0.32 + math.sin(e) * L)
                w = (-math.sin(a) * 0.05, math.cos(a) * 0.05, 0)
                me.face([(0, 0, 0.3), (q[0] * 0.6 + w[0], q[1] * 0.6 + w[1], q[2] * 0.8), q, (q[0] * 0.6 - w[0], q[1] * 0.6 - w[1], q[2] * 0.8)], None, names.index("leaf"))
        out[k] = me.build("KIT_" + k, "ASSET_LIBRARY")
    return out


# ------------------------------------------------------------------ building parts

def minus(rects, holes):
    """Rectangles without the holes, cut into smaller rectangles."""
    for h in holes:
        out = []
        for a, b, c, d in rects:
            if h[0] >= c or h[2] <= a or h[1] >= d or h[3] <= b:
                out.append((a, b, c, d))
                continue
            x0, x1 = max(a, h[0]), min(c, h[2])
            out += [q for q in ((a, b, x0, d), (x1, b, c, d), (x0, b, x1, max(b, h[1])), (x0, min(d, h[3]), x1, d)) if q[2] - q[0] > 1e-4 and q[3] - q[1] > 1e-4]
        rects = out
    return rects


def stair_hole(r):
    """The opening in the floor above: all but the landing at the door."""
    a, b, c, d = r["rect"]
    ax, end = r["stair"]
    h = WALL / 2
    if ax == "s":
        return (a + LAND, b + h, c - h, d - h) if end == "lo" else (a + h, b + h, c - LAND, d - h)
    return (a + h, b + LAND, c - h, d - h) if end == "lo" else (a + h, b + h, c - h, d - LAND)


class Floor:
    def __init__(self, B, me, M):
        self.me, self.i = me, {n: k for k, n in enumerate(M)}
        self.o, self.u, self.v = B["origin"], B["u"], B["v"]
        self.a = math.atan2(self.u[1], self.u[0])

    def at(self, s, t, z):
        return self.o[0] + self.u[0] * s + self.v[0] * t, self.o[1] + self.u[1] * s + self.v[1] * t, z

    def box(self, s0, t0, s1, t1, z0, z1, m, bottom=True):
        self.me.box(self.at((s0 + s1) / 2, (t0 + t1) / 2, z0), (abs(s1 - s0), abs(t1 - t0), z1 - z0), self.a, self.i[m], bottom=bottom)

    def flat(self, q, z, m, up=True):
        a, b, c, d = q
        p = [(a, b), (c, b), (c, d), (a, d)]
        if not up:
            p = p[::-1]
        self.me.face([self.at(s, t, z) for s, t in p], p, self.i[m])

    def rail(self, p, q, h=0.95):
        """Handrail with posts from p to q (s, t, z)."""
        n = max(1, round(math.dist(p, q) / 0.9))
        self.me.tube(self.at(p[0], p[1], p[2] + h), self.at(q[0], q[1], q[2] + h), 0.025, n=6, mat=self.i["steel"])
        self.me.tube(self.at(p[0], p[1], p[2] + h / 2), self.at(q[0], q[1], q[2] + h / 2), 0.012, n=5, mat=self.i["steel"])
        for k in range(n + 1):
            s, t, z = (p[j] + (q[j] - p[j]) * k / n for j in range(3))
            self.me.tube(self.at(s, t, z), self.at(s, t, z + h), 0.016, n=5, mat=self.i["steel"])

    def stairs(self, r, z0, z1):
        """Two flights with a landing half-way."""
        a, b, c, d = r["rect"]
        ax, end = r["stair"]
        h = WALL / 2
        L, W = (c - a, d - b) if ax == "s" else (d - b, c - a)
        n = 2 * math.ceil((z1 - z0) / 0.18 / 2)                                # steps, an even number
        rise, k = (z1 - z0) / n, n // 2
        tread = min(TREAD, (L - LAND - LAND2) / (k - 1))
        w = (W - 2 * h - 0.12) / 2

        def P(x, y):                                                           # x: away from the door, y: across
            if ax == "s":
                return (a + x if end == "lo" else c - x), b + y
            return a + y, (b + x if end == "lo" else d - x)

        def B(x0, y0, x1, y1, z, zz, m):
            p, q = P(x0, y0), P(x1, y1)
            self.box(min(p[0], q[0]), min(p[1], q[1]), max(p[0], q[0]), max(p[1], q[1]), z, zz, m)
        end_ = LAND + (k - 1) * tread
        for j in range(1, k):
            x, z = LAND + (j - 1) * tread, z0 + j * rise
            B(x, h, x + tread + 0.02, h + w, max(z0, z - rise - 0.12), z, "tile")
            z = z0 + (k + j) * rise
            x = end_ - j * tread
            B(x - 0.02, W - h - w, x + tread, W - h, z - rise - 0.12, z, "tile")
        zm = z0 + k * rise
        B(end_, h, L - h, W - h, zm - 0.18, zm, "tile")
        for y, p, q in ((h + w - 0.03, (LAND, z0 + rise), (end_, zm)), (W - h - w + 0.03, (end_ - 0.02, zm + rise * 0.5), (LAND, z1))):
            self.rail((*P(p[0], y), p[1]), (*P(q[0], y), q[1]))
        self.rail((*P(end_, h + w - 0.03), zm), (*P(end_, W - h - w + 0.03), zm))

    def guard(self, r, z):
        """Rail on the top floor, where the stair ends."""
        q = stair_hole(r)
        ax, end = r["stair"]
        a, b, c, d = r["rect"]
        w = ((d - b if ax == "s" else c - a) - WALL - 0.12) / 2 + WALL / 2
        if ax == "s":
            x = q[0] if end == "lo" else q[2]
            self.rail((x, b + 0.08, z), (x, b + w, z))
        else:
            y = q[1] if end == "lo" else q[3]
            self.rail((a + 0.08, y, z), (a + w, y, z))


WALL_LOOK = dict(toilet="wtile", ot="wtile", kitchen="wtile", icu="wtile", lockup="slab", garage="slab")
FLOOR_LOOK = dict(toilet="small", kitchen="small", ot="vinyl", icu="vinyl", emergency="vinyl", ward="vinyl", garage="slab", store="grey", locker="grey", gear="slab", hose="slab", stairs="grey", meeting="rug", office="rug", control="grey", lab="grey", server="grey", lockup="slab", shop="tile")


def walls(fl, B, F, free_standing):
    """Every line where the use changes gets a wall; doors and big windows are cut out."""
    R, z, H = F["rooms"], F["z"], F["height"]
    X, Y = B["size"] or (None, None)
    lines = {}
    for r in R:
        a, b, c, d = r["rect"]
        for ax, at, lo, hi in (("s", b, a, c), ("s", d, a, c), ("t", a, b, d), ("t", c, b, d)):
            lines.setdefault((ax, round(at, 2)), set()).update((round(lo, 3), round(hi, 3)))

    def room(s, t):
        for k, r in enumerate(R):
            q = r["rect"]
            if q[0] < s < q[2] and q[1] < t < q[3]:
                return k
        return None
    h = WALL / 2
    n = 0
    for (ax, at), cuts in lines.items():
        D = [e for e in F["doors"] if e["axis"] == ax and abs(e["at"] - at) < 0.03]
        for e in D:
            cuts |= {round(e["mid"] - e["width"] / 2, 3), round(e["mid"] + e["width"] / 2, 3)}
        cuts = sorted(cuts)
        run = []
        for lo, hi in zip(cuts, cuts[1:]):
            if hi - lo < 0.004:
                continue
            m = (lo + hi) / 2
            p, q = (room(m, at - 0.08), room(m, at + 0.08)) if ax == "s" else (room(at - 0.08, m), room(at + 0.08, m))
            if p == q:
                continue
            up, uq = (R[k]["use"] if k is not None else None for k in (p, q))
            door = any(abs(e["mid"] - m) < e["width"] / 2 for e in D)
            if up in WAY and uq in WAY:
                continue
            kind = "solid"
            if None in (up, uq):
                if not free_standing:
                    continue                                                   # the outer wall of the building is there
                inner = up or uq
                kind = "open" if inner == "lobby" else "window" if inner not in ("stairs", "lift", "toilet", "store") else "solid"
            if kind == "open":
                continue
            look = next((WALL_LOOK[k] for k in (up, uq) if k in WALL_LOOK), "wall")
            kind = "door" if door else "bars" if "lockup" in (up, uq) and set((up, uq)) & set(WAY) else kind
            if run and run[-1][1] == lo and run[-1][2:] == [kind, look] and kind != "door":
                run[-1][1] = hi
            else:
                run.append([lo, hi, kind, look])

        def B_(lo, hi, z0, z1, m, half=h):
            fl.box(*((lo, at - half, hi, at + half) if ax == "s" else (at - half, lo, at + half, hi)), z + z0, z + z1, m)
        for k, (lo, hi, kind, look) in enumerate(run):
            n += 1
            size = X if ax == "s" else Y
            e0 = 0 if k and run[k - 1][1] == lo else h
            e1 = 0 if k + 1 < len(run) and run[k + 1][0] == hi else h
            if not free_standing:                                              # run up to the outer wall and the wall of the yard
                stops = [(0, 1), (size, -1)] + ([(7.6, -1), (size - 7.6, 1)] if B.get("yard") else [])
                for w, sg in stops:
                    if 0 < sg * (lo - w) < IN + 0.03:
                        e0 = lo - w - 0.10
                    if 0 < sg * (hi - w) < IN + 0.03 and sg == -1 or (sg == -1 and 0 < w - hi < IN + 0.03):
                        e1 = w - hi - 0.10
            lo, hi = lo - e0, hi + e1
            if kind == "door":
                B_(lo, hi, 2.12, H, look)
                for q in (lo, hi - 0.05):
                    B_(q, q + 0.05, 0, 2.12, "dark", h + 0.015)
                B_(lo, hi, 2.07, 2.12, "dark", h + 0.015)
            elif kind == "window":
                B_(lo, hi, 0, 0.9, look)
                B_(lo, hi, 2.5, H, look)
                B_(lo, hi, 0.9, 2.5, "glass", 0.006)
                m = max(1, round((hi - lo) / 1.6))
                for q in range(m + 1):
                    w = lo + (hi - lo - 0.05) * q / m
                    B_(w, w + 0.05, 0.9, 2.5, "metal", 0.03)
            elif kind == "bars":
                B_(lo, hi, 2.4, H, look)
                w = lo
                while w < hi:
                    B_(w, w + 0.022, 0, 2.4, "metal", 0.011)
                    w += 0.11
                for q in (0.05, 1.1, 2.3):
                    B_(lo, hi, q, q + 0.05, "metal", 0.02)
            else:
                B_(lo, hi, 0, H, look)
                if look == "wall":                                             # washable paint on the lower part, as in most public buildings here
                    B_(lo, hi, 0, 1.05, "dado", h + 0.004)
    for e in F["doors"]:                                                       # the doors themselves, open
        a, r = e["mid"] - e["width"] / 2 + 0.05, R[e["rooms"][0]]
        side = 1 if (r["rect"][1] + r["rect"][3] if ax_s(e) else r["rect"][0] + r["rect"][2]) / 2 > e["at"] else -1
        w = e["width"] - 0.1
        if r["use"] == "lift":
            for k in (0, 1):
                q = a + k * w / 2
                fl.box(*((q, e["at"] - 0.03, q + w / 2 - 0.01, e["at"] + 0.03) if ax_s(e) else (e["at"] - 0.03, q, e["at"] + 0.03, q + w / 2 - 0.01)), z, z + 2.07, "steel")
        elif e["leaf"] and r["use"] != "lockup":
            q = sorted((e["at"] + side * (h + 0.02), e["at"] + side * (h + 0.02 + w)))
            m = "wood" if r["use"] not in ("ot", "icu", "emergency", "store", "kitchen") else "metal"
            fl.box(*((a - 0.04, q[0], a, q[1]) if ax_s(e) else (q[0], a - 0.04, q[1], a)), z + 0.01, z + 2.05, m)
    return n


def ax_s(e):
    return e["axis"] == "s"


def cut_model(ob, B):
    """UIU: the model has closed floors. This cuts openings for our stairs and lifts, on the copy in the scene only."""
    import bmesh
    from mathutils import Vector
    jobs = []
    for f, F in enumerate(B["floors"]):
        if f:
            holes = [stair_hole(r) if r["use"] == "stairs" else r["rect"] for r in F["rooms"] if r["use"] in ("stairs", "lift")]
            jobs.append((F["z"] - 0.06, holes))
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    uv = bm.loops.layers.uv.active
    n = 0
    for face in list(bm.faces):
        z = [v.co.z for v in face.verts]
        for zf, holes in jobs:
            if min(z) < zf - 0.36 or max(z) > zf + 0.03:
                continue
            x, y = [v.co.x for v in face.verts], [v.co.y for v in face.verts]
            hit = [h for h in holes if min(x) < h[2] and max(x) > h[0] and min(y) < h[3] and max(y) > h[1]]
            if not hit:
                break
            polys = [[(l.vert.co.copy(), l[uv].uv.copy() if uv else Vector((0, 0))) for l in face.loops]]
            for h in hit:
                nxt = []
                for p in polys:
                    for ax, at, sg in ((0, h[0], 1), (0, h[2], -1), (1, h[1], 1), (1, h[3], -1)):
                        out, rest = [], []
                        for i, (co, t) in enumerate(p):
                            co2, t2 = p[(i + 1) % len(p)]
                            d, d2 = sg * (co[ax] - at), sg * (co2[ax] - at)
                            (rest if d >= 0 else out).append((co, t))
                            if d * d2 < 0:
                                k = d / (d - d2)
                                c = (co.lerp(co2, k), t.lerp(t2, k))
                                out.append(c)
                                rest.append(c)
                        if len(out) > 2:
                            nxt.append(out)
                        p = rest
                        if len(p) < 3:
                            break
                polys = nxt
            for p in polys:
                vs = [bm.verts.new(c) for c, _ in p]
                nf = bm.faces.new(vs)
                nf.material_index, nf.smooth = face.material_index, face.smooth
                if uv:
                    for l, (_, t) in zip(nf.loops, p):
                        l[uv].uv = t
            bm.faces.remove(face)
            n += 1
            break
    bm.to_mesh(ob.data)
    bm.free()
    return n


# ------------------------------------------------------------------ all together

def build(d):
    data = json.load(open(os.path.join(HERE, "data", "interiors.json")))["buildings"]
    M = materials()
    names = list(KIT)
    kit = make_kit(M)
    first = scatter("INTERIOR_KIT", "INTERIORS", [kit[k] for k in names], [dict(p=(0, 0, -500), rot=(0, 0, 0))])         # makes the library and the node group
    group = first.modifiers[0].node_group
    bpy.data.objects.remove(first)
    report = {}
    for k, B in data.items():
        B["yard"] = k == "vatara_police"
        c = bpy.data.collections.new("IN_" + k)
        coll("INTERIORS").children.link(c)
        X, Y = B["size"] or (0, 0)
        n = 0
        for f, F in enumerate(B["floors"]):
            cf = bpy.data.collections.new(f"IN_{k}_{f:02d}")
            c.children.link(cf)
            me = Mesh(*M.values())
            fl = Floor(B, me, M)
            z, H = F["z"], F["height"]
            stairs = [r for r in F["rooms"] if r["use"] == "stairs"]
            lifts = [r["rect"] for r in F["rooms"] if r["use"] == "lift"]
            holes = [stair_hole(r) for r in stairs] + lifts
            top = f == len(B["floors"]) - 1
            if k != "uiu":
                e = 0.09                                                       # the outline is not a perfect rectangle
                area = [(e, e, X - e, Y - e)]
                if B["yard"]:
                    area = minus(area, [(7.51, 7.51, X - 7.51, Y - 7.51)])
                for q in minus(area, holes if f else []):
                    fl.flat(q, z - 0.004, "slab")
                if k != "unimart":
                    for q in minus(area, holes if not top else []):
                        fl.flat(q, z + H, "ceil", False)
                else:
                    for i in range(1, 9):                                     # beams that carry the lamps
                        fl.box(X * i / 9 - 0.07, 0.1, X * i / 9 + 0.07, Y - 0.1, z + H, z + H + 0.28, "metal")
                    for i in range(1, 5):
                        fl.box(0.1, Y * i / 5 - 0.03, X - 0.1, Y * i / 5 + 0.03, z + H, z + H + 0.06, "metal")
                if k == "madani_hospital" and f == 0:
                    pass
            if f:
                for a, b, c_, d_ in holes:                                     # cut edge of the floor
                    for q in ((a, b, c_, b), (a, d_, c_, d_), (a, b, a, d_), (c_, b, c_, d_)):
                        me.face([fl.at(q[0], q[1], z - 0.36), fl.at(q[2], q[3], z - 0.36), fl.at(q[2], q[3], z), fl.at(q[0], q[1], z)], None, fl.i["slab"])
            for r in F["rooms"]:
                if r["use"] == "lobby" and k == "uiu" or r["use"] == "lift":
                    continue
                for q in minus([tuple(r["rect"])], holes if f else []):
                    fl.flat(q, z + (0.012 if k == "uiu" else 0.004), FLOOR_LOOK.get(r["use"], "tile"))
                if k == "uiu":                                                 # the ceiling of the model is dark
                    for q in minus([tuple(r["rect"])], holes if not top else []):
                        fl.flat(q, z + H, "ceil", False)
                if r["use"] == "garage":                                       # yellow lanes on the floor, one for each vehicle door
                    for i in range(4):
                        for x in (0.8 + i * 5.8 + 0.5, 0.8 + i * 5.8 + 4.1):
                            fl.flat((x - 0.06, 0.4, x + 0.06, 7.6), z + 0.009, "yellow")
            walls(fl, B, F, k == "uiu")
            for r in stairs:
                if top:
                    fl.guard(r, z)
                else:
                    fl.stairs(r, z, B["floors"][f + 1]["z"])
            o = me.build(f"IN_{k}_{f:02d}_rooms", cf, floor=f, look="estimated plan")
            n += sum(len(p.vertices) - 2 for p in o.data.polygons)
            spots = [dict(p=fl.at(s, t, z + dz + (0.012 if k == "uiu" else 0.004)), rot=(0, 0, fl.a + math.radians(a)), kind=names.index(i)) for i, s, t, a, dz in F["items"]]
            points(f"IN_{k}_{f:02d}_things", cf, spots, group)
        report[k] = n
        if k == "uiu":
            report["uiu_faces_cut_open"] = cut_model(next(o for o in bpy.data.objects if o.name.startswith("LANDMARK_uiu")), B)
            c.hide_render = True                                               # its glass is closed; only pictures from inside need it
    coll("INTERIORS").hide_viewport = True
    return report


def points(name, where, spots, group):
    import numpy as np
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(spots))
    me.vertices.foreach_set("co", np.array([s["p"] for s in spots], np.float32).ravel())
    for k, typ, v in (("rot", "FLOAT_VECTOR", [s["rot"] for s in spots]), ("size", "FLOAT", [1.0] * len(spots)), ("kind", "INT", [s["kind"] for s in spots]), ("paint", "FLOAT_VECTOR", [(0.8, 0.8, 0.8)] * len(spots))):
        me.attributes.new(k, typ, "POINT").data.foreach_set("vector" if typ == "FLOAT_VECTOR" else "value", np.array(v, np.int32 if typ == "INT" else np.float32).ravel())
    o = bpy.data.objects.new(name, me)
    where.objects.link(o)
    o.modifiers.new("Copies", "NODES").node_group = group
    o["copies"] = len(spots)
    return o
