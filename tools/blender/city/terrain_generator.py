"""
Stage 2: the ground. Fields, lawns, the paved ground between houses, water with banks, car parks.

The land is flat: the area has no free height data that is good enough (houses hide the ground in the satellite models),
and Dhaka is almost flat here. Water lies 1.2 m lower. Both are estimates.
"""
from city_kit import Mat, Mesh, coll, plain


def materials():
    m = {}
    g = Mat("MAT_field", 0.95, spec=0.2)                                        # grass and bare soil mixed
    f = g.ramp(g.noise(0.022, 5, 0.62), 0.41, 0.60)
    c = g.mix(g.tex("grass_col"), g.tex("soil_col"), f)
    g.colour(g.mix(c, (0.70, 0.72, 0.60), g.ramp(g.noise(0.005, 2), 0.35, 0.75), "MULTIPLY")).normal("grass_nrm", 0.7)
    m["field"] = g.m
    g = Mat("MAT_lawn", 0.95, spec=0.2)
    c = g.mix(g.tex("grass_col"), g.tex("soil_col"), g.ramp(g.noise(0.05, 4, 0.6), 0.60, 0.74))
    g.colour(g.mix(c, (0.86, 0.94, 0.78), 0.6, "MULTIPLY")).normal("grass_nrm", 0.6)
    m["lawn"] = g.m
    g = Mat("MAT_town_ground", 0.92, spec=0.3)
    c = g.mix(g.tex("ground_col"), g.tex("soil_col"), g.ramp(g.noise(0.06, 5, 0.65), 0.54, 0.66))
    g.colour(c).normal("ground_nrm", 0.6)
    m["town"] = g.m
    g = Mat("MAT_forecourt", 0.8, spec=0.35)
    g.colour(g.mix(g.tex("pavers_col"), (0.62, 0.58, 0.54), 0.40)).normal("pavers_nrm", 0.5)
    m["fore"] = g.m
    g = Mat("MAT_car_park", 0.88, spec=0.35)
    g.colour(g.mix(g.tex("asphalt_col"), (0.52, 0.52, 0.52), 0.35)).normal("asphalt_nrm", 0.5)
    m["parking"] = g.m
    g = Mat("MAT_path", 0.9)
    g.colour(g.tex("pavers_col")).normal("pavers_nrm", 0.6)
    m["path"] = g.m
    g = Mat("MAT_bank", 0.95, spec=0.2)
    g.colour(g.mix(g.tex("soil_col"), g.tex("grass_col"), g.ramp(g.noise(0.3, 3), 0.42, 0.55)))
    m["bank"] = g.m
    g = Mat("MAT_water", 0.07, col=(0.13, 0.20, 0.17), spec=0.5)
    b = g.node("ShaderNodeBump")
    b.inputs["Strength"].default_value, b.inputs["Distance"].default_value = 0.10, 0.10
    g.link(g.noise(0.9, 3), b.inputs["Height"])
    g.link(b.outputs[0], g.b.inputs["Normal"])
    g.colour(g.mix((0.12, 0.20, 0.17), (0.25, 0.32, 0.18), g.ramp(g.noise(0.03, 4), 0.52, 0.66)))   # green water plants
    m["water"] = g.m
    g = Mat("MAT_outside_no_data", 1.0, spec=0.05)                              # a calm, empty land: we have no map data there
    g.colour(g.mix((0.40, 0.42, 0.29), (0.47, 0.44, 0.33), g.ramp(g.noise(0.0022, 5, 0.6), 0.38, 0.62)))
    cam, k, e, inv = g.node("ShaderNodeCameraData"), g.node("ShaderNodeMath", operation="MULTIPLY"), g.node("ShaderNodeMath", operation="EXPONENT"), g.node("ShaderNodeMath", operation="SUBTRACT")
    k.inputs[1].default_value, inv.inputs[0].default_value = -1 / 5200, 1.0          # far away it melts into the sky
    air, both = g.node("ShaderNodeEmission"), g.node("ShaderNodeMixShader")
    air.inputs["Color"].default_value, air.inputs["Strength"].default_value = (0.94, 0.96, 1.0, 1), 2.05
    for x, y in ((cam.outputs["View Distance"], k.inputs[0]), (k.outputs[0], e.inputs[0]), (e.outputs[0], inv.inputs[1]), (inv.outputs[0], both.inputs[0]), (g.b.outputs[0], both.inputs[1]), (air.outputs[0], both.inputs[2]), (both.outputs[0], g.out.inputs["Surface"])):
        g.link(x, y)
    m["outside"] = g.m
    m["edge"] = plain("MAT_block_edge", (0.42, 0.37, 0.31), 0.95)
    return m


def build(d):
    m = materials()
    size = dict(field=8, lawn=8, town=8, fore=4, parking=8, path=4, water=8)
    for k, s in size.items():
        z = {"water": -1.2, "parking": 0.02, "fore": 0.05, "path": 0.04}.get(k, 0.0)
        for t, g in d["layers"][k].items():
            me = Mesh(m[k])
            me.flat(g["v"], g["f"], z, s)
            me.build(f"GROUND_{k}_{t}", "CITY_GROUND", layer=k)
    b = d["bank"]
    me = Mesh(m["bank"])
    for t in b["f"]:
        me.face([(*b["v"][k], b["z"][k]) for k in t], [(b["v"][k][0] / 8, b["v"][k][1] / 8) for k in t])
    me.build("GROUND_water_banks", "CITY_GROUND")
    # below everything: closes hair-thin gaps. Outside: a plain colour, because we have no data there
    x0, y0, x1, y1 = (d["meta"][k] for k in ("x0", "y0", "x1", "y1"))
    me = Mesh(plain("MAT_under", (0.42, 0.39, 0.33), 0.95))
    me.face([(x0, y0, -0.06), (x1, y0, -0.06), (x1, y1, -0.06), (x0, y1, -0.06)])
    under = me.build("GROUND_under_all", "CITY_GROUND")
    under["note"] = "closes thin gaps"
    # the plane under the water would cover it: cut into the squares that have no water
    under.location.z = -1.4
    me = Mesh(m["outside"])
    R = 40000
    for q in ([(-R, -R), (R, -R), (R, y0), (-R, y0)], [(-R, y1), (R, y1), (R, R), (-R, R)], [(-R, y0), (x0, y0), (x0, y1), (-R, y1)], [(x1, y0), (R, y0), (R, y1), (x1, y1)]):
        me.face([(x, y, -0.05) for x, y in q])
    me.build("OUTSIDE_no_data", "CITY_GROUND", note="outside the project boundary, no map data")
    return coll("CITY_GROUND")
