"""
Stage 3: our own models for four landmarks, with real windows, doors, porches and signs.

  vatara_police    from photos (Wikimedia Commons, a news video): gate, cream walls, 3 floors, long windows with grills, porch, courtyard
  madani_hospital  from photos (madanihospital.com, archhms.com): blue glass front, shops below, brick sides, wide tin roof on top
  baridhara_fire   NO photo found. A typical fire station: invented
  unimart          from photos (Google Maps, December 2026): curved green roof, brick with concrete bands, glass doors. Sizes are estimates

Outline and place are the same as in Stage 2. Inside there is nothing yet: that is Stage 4.
"""
import math

from city_kit import Mat, Mesh, coll, lin, plain

INSIDE = False       # city_assembler.py switches this on. Off: closed buildings without anything inside, as the game export (export_game.py) needs them
OWN = ("vatara_police", "madani_hospital", "baridhara_fire", "unimart")


def materials():
    def paint(name, col, dirty):
        g = Mat(name, 0.86, spec=0.3)
        g.colour(g.mix(col, dirty, g.ramp(g.noise(0.45, 5, 0.65), 0.46, 0.80))).normal("roof_nrm", 0.25)
        return g.m
    g = Mat("MAT_lm_brick", 0.9, spec=0.25)
    b = g.node("ShaderNodeTexBrick")
    for k, v in (("Color1", "9c4f38"), ("Color2", "b0634a"), ("Mortar", "8f8478")):
        b.inputs[k].default_value = (*lin(v), 1)
    for k, v in (("Scale", 1.0), ("Brick Width", 0.25), ("Row Height", 0.075), ("Mortar Size", 0.008)):
        b.inputs[k].default_value = v
    g.link(g.node("ShaderNodeUVMap", uv_map="UVMap").outputs[0], b.inputs["Vector"])
    g.colour(b.outputs["Color"])
    s = Mat("MAT_lm_signs", 0.4, spec=0.4)
    s.colour(s.tex("signs_landmarks"))
    t = Mat("MAT_lm_tin", 0.5, 0.3)
    t.colour(t.tex("tin_col")).normal("tin_nrm", 0.8)
    g_ = Mat("MAT_lm_green_tin", 0.45, 0.3)
    g_.colour(g_.mix("2f7d57", "3a8f66", g_.tex("tin_col"))).normal("tin_nrm", 0.8)
    r = Mat("MAT_lm_roof", 0.92)
    r.colour(r.tex("roof_col"))
    def see_through(name, col, rough, metal, much):
        """Window glass: from the street a mirror, as by day; from the rooms (Stage 4) you look out and light comes in."""
        if not INSIDE:
            return plain(name, col, rough, metal)
        q = Mat(name, rough, metal, col)
        t, x = q.node("ShaderNodeBsdfTransparent"), q.node("ShaderNodeMixShader")
        t.inputs[0].default_value = (0.80, 0.90, 0.95, 1)
        k = q.node("ShaderNodeMath", operation="MULTIPLY")
        k.inputs[1].default_value = much
        q.link(q.node("ShaderNodeNewGeometry").outputs["Backfacing"], k.inputs[0])
        q.link(k.outputs[0], x.inputs[0])
        q.link(q.b.outputs[0], x.inputs[1])
        q.link(t.outputs[0], x.inputs[2])
        q.link(x.outputs[0], q.out.inputs["Surface"])
        return q.m
    m = [paint("MAT_lm_cream", "ece2c8", "cbbf9f"), paint("MAT_lm_white", "eeeeea", "cfccc2"), g.m, see_through("MAT_lm_blue_glass", "2f6fb0", 0.05, 0.45, 0.75), see_through("MAT_lm_dark_glass", "1c262b", 0.07, 0.1, 0.85),
         plain("MAT_lm_alu", "b9bec1", 0.35, 0.8), plain("MAT_lm_grill", "3a3f40", 0.5, 0.5), plain("MAT_lm_red", "b3201c", 0.42), plain("MAT_lm_gate_grey", "7d8f98", 0.5, 0.3), s.m, t.m, r.m,
         plain("MAT_lm_inside", "17181a", 0.95), plain("MAT_lm_step", "4a4644", 0.6), plain("MAT_lm_shutter", "5f93ab", 0.45, 0.4), plain("MAT_lm_green", "1d6b43", 0.5), paint("MAT_lm_concrete", "b5b0a5", "8f8a80"), g_.m]
    return m


CREAM, WHITE, BRICK, BLUE, GLASS, ALU, GRILL, RED, GATE, SIGN, TIN, ROOF, DARK, STEP, SHUT, GREEN, CONC, GROOF = range(18)
SIGNS = dict(gate=0, porch=1, hospital=2, fire=3, unimart=4, tall=5)                 # rows in signs_landmarks.jpg


class Side:
    """One side of a building. s: metres along the wall (left to right, seen from outside), z: up, o: metres in front of the wall."""

    def __init__(self, me, a, b):
        self.me, self.L = me, math.dist(a, b)
        self.a, self.u = a, ((b[0] - a[0]) / self.L, (b[1] - a[1]) / self.L)

    def at(self, s, z, o=0.0):
        (ax, ay), (ux, uy) = self.a, self.u
        return ax + ux * s + uy * o, ay + uy * s - ux * o, z

    def quad(self, s0, s1, z0, z1, o, mat, uv=None):
        self.me.face([self.at(s0, z0, o), self.at(s1, z0, o), self.at(s1, z1, o), self.at(s0, z1, o)], uv or [(s0, z0), (s1, z0), (s1, z1), (s0, z1)], mat)

    def box(self, s0, s1, o0, o1, z0, z1, mat, top=None):
        """o0 < o1. All six sides."""
        A, f = self.at, self.me.face
        self.quad(s0, s1, z0, z1, o1, mat)
        f([A(s1, z0, o0), A(s0, z0, o0), A(s0, z1, o0), A(s1, z1, o0)], [(s1, z0), (s0, z0), (s0, z1), (s1, z1)], mat)
        f([A(s0, z0, o0), A(s0, z0, o1), A(s0, z1, o1), A(s0, z1, o0)], [(o0, z0), (o1, z0), (o1, z1), (o0, z1)], mat)
        f([A(s1, z0, o1), A(s1, z0, o0), A(s1, z1, o0), A(s1, z1, o1)], [(o1, z0), (o0, z0), (o0, z1), (o1, z1)], mat)
        f([A(s0, z1, o1), A(s1, z1, o1), A(s1, z1, o0), A(s0, z1, o0)], [(s0, o1), (s1, o1), (s1, o0), (s0, o0)], mat if top is None else top)
        f([A(s0, z0, o0), A(s1, z0, o0), A(s1, z0, o1), A(s0, z0, o1)], None, mat)

    def sign(self, s0, s1, z0, z1, o, row):
        v1, v0 = 1 - row / 8, 1 - (row + 1) / 8
        self.quad(s0, s1, z0, z1, o, SIGN, [(0.002, v0 + 0.003), (0.998, v0 + 0.003), (0.998, v1 - 0.003), (0.002, v1 - 0.003)])

    def wall(self, s0, s1, z0, z1, holes, mat):
        """A wall with real openings. holes: (s0, s1, z0, z1, kind)"""
        S = sorted({s0, s1, *(h[0] for h in holes), *(h[1] for h in holes)})
        Z = sorted({z0, z1, *(h[2] for h in holes), *(h[3] for h in holes)})
        for a, b in zip(S, S[1:]):
            for c, d in zip(Z, Z[1:]):
                m, n = (a + b) / 2, (c + d) / 2
                if not any(h[0] < m < h[1] and h[2] < n < h[3] for h in holes):
                    self.quad(a, b, c, d, 0, mat)
                    if INSIDE:
                        self.me.face([self.at(b, c, -0.03), self.at(a, c, -0.03), self.at(a, d, -0.03), self.at(b, d, -0.03)], None, WHITE)      # plaster on the inside (Stage 4)
        for h in holes:
            self.hole(*h, mat)

    def hole(self, s0, s1, z0, z1, kind, mat):
        A, f, deep = self.at, self.me.face, {"bay": 0.45, "open": 0.28 if INSIDE else 5.0}.get(kind, 0.28)
        f([A(s0, z0), A(s0, z1), A(s0, z1, -deep), A(s0, z0, -deep)], None, mat)
        f([A(s1, z0, -deep), A(s1, z1, -deep), A(s1, z1), A(s1, z0)], None, mat)
        f([A(s0, z1), A(s1, z1), A(s1, z1, -deep), A(s0, z1, -deep)], None, mat)
        f([A(s0, z0, -deep), A(s1, z0, -deep), A(s1, z0), A(s0, z0)], None, mat if kind == "window" else STEP)
        o = -deep
        if kind in ("window", "plain"):
            self.quad(s0, s1, z0, z1, o, GLASS)
            n = max(2, round((s1 - s0) / 0.8))
            for i in range(n + 1):
                x = s0 + (s1 - s0 - 0.05) * i / n
                self.box(x, x + 0.05, o, o + 0.05, z0, z1, ALU)
            for z in (z0, z1 - 0.05, z0 + (z1 - z0) * 0.68):
                self.box(s0, s1, o, o + 0.05, z, z + 0.05, ALU)
            if kind == "window":                                              # steel grill
                x = s0 + 0.12
                while x < s1 - 0.05:
                    self.quad(x, x + 0.022, z0, z1, -0.08, GRILL)
                    x += 0.16
                for k in (0.25, 0.5, 0.75):
                    self.quad(s0, s1, z0 + (z1 - z0) * k, z0 + (z1 - z0) * k + 0.025, -0.075, GRILL)
        elif kind == "door":
            self.quad(s0, s1, z0, z1, o, STEP)
            self.box((s0 + s1) / 2 - 0.02, (s0 + s1) / 2 + 0.02, o, o + 0.03, z0, z1, GRILL)
        elif kind == "glassdoor":
            self.quad(s0, s1, z0, z1, o, GLASS)
            n = max(2, round((s1 - s0) / 1.1))
            for i in range(n + 1):
                x = s0 + (s1 - s0 - 0.06) * i / n
                self.box(x, x + 0.06, o, o + 0.06, z0, z1, ALU)
            self.box(s0, s1, o, o + 0.06, z1 - 0.5, z1 - 0.42, ALU)
        elif kind in ("bay", "shutter"):
            c, n = (RED if kind == "bay" else SHUT), int((z1 - z0) / 0.16)
            for i in range(n):                                                # roller door, one slat after the other
                a, b = z0 + (z1 - z0) * i / n, z0 + (z1 - z0) * (i + 1) / n
                f([A(s0, a, o + 0.05), A(s1, a, o + 0.05), A(s1, b, o), A(s0, b, o)], None, c)
                f([A(s0, b, o), A(s1, b, o), A(s1, b, o + 0.05), A(s0, b, o + 0.05)], None, c)
        elif not INSIDE:                                                       # an open door into the dark
            f([A(s0, z0, o), A(s1, z0, o), A(s1, z1, o), A(s0, z1, o)], None, DARK)


def flat_roof(me, corners, z, mat=ROOF, rim=0.8, rim_mat=CREAM):
    """Flat roof with a wall around it. corners: counter-clockwise."""
    me.face([(x, y, z) for x, y in corners], [(x / 10, y / 10) for x, y in corners], mat)
    for a, b in zip(corners, corners[1:] + corners[:1]):
        s = Side(me, a, b)
        s.box(0, s.L, -0.2, 0.0, z, z + rim, rim_mat)


def rect(front, depth):
    """Corners of a rectangle from its front (a -> b, outside on the right) and depth. Counter-clockwise."""
    a, b = front
    L = math.dist(a, b)
    n = (-(b[1] - a[1]) / L * depth, (b[0] - a[0]) / L * depth)
    return [a, b, (b[0] + n[0], b[1] + n[1]), (a[0] + n[0], a[1] + n[1])]


def tank(me, x, y, z):
    me.tube((x, y, z), (x, y, z + 1.2), 0.6, n=14, mat=GRILL)
    me.tube((x, y, z + 1.2), (x, y, z + 1.45), 0.6, 0.22, 14, GRILL, True)


# ------------------------------------------------------------------ the four places

def vatara_police(b, m):
    me, F, n = Mesh(*m), 3.35, 3
    p = [tuple(q) for q in b["pts"]]
    k = max(range(4), key=lambda i: (p[i][1] + p[(i + 1) % 4][1]))             # the front looks north, to Madani Avenue: there is the gate
    p = p[k:] + p[:k]
    H = F * n
    for i in range(4):
        s = Side(me, p[i], p[(i + 1) % 4])
        holes, w = [], 4
        step = s.L / w
        for f in range(n):
            for j in range(w):
                a, c = step * j + 0.55, step * (j + 1) - 0.55
                if f == 0 and i == 0 and j == 1:
                    holes.append((a + 1.2, c - 1.2, 0.15, 2.5, "door"))
                    continue
                if INSIDE and f == 0 and i == 2 and j == 0:                              # Stage 4: a second way out at the back
                    holes.append((s.L - 13.5, s.L - 12.5, 0.12, 2.3, "door"))
                holes.append((a, c, f * F + (1.05 if f else 1.7), f * F + 2.65, "window"))
        s.wall(0, s.L, 0, H, holes, CREAM)
        for f in range(1, n + 1):                                             # sun shades like long bands, as in the photo
            s.box(0, s.L, 0, 0.42, f * F - 0.55, f * F - 0.42, CREAM)
        s.box(0, s.L, 0, 0.06, 0, 0.55, CONC)
    d = 7.6                                                                    # courtyard: the wings are 7.6 m deep
    mid = lambda a, c, t: (a[0] + (c[0] - a[0]) * t, a[1] + (c[1] - a[1]) * t)
    L, W = math.dist(p[0], p[1]), math.dist(p[1], p[2])
    loc = lambda s, t: (p[0][0] + (p[1][0] - p[0][0]) * s / L + (p[3][0] - p[0][0]) * t / W, p[0][1] + (p[1][1] - p[0][1]) * s / L + (p[3][1] - p[0][1]) * t / W)
    q = [loc(d, d), loc(L - d, d), loc(L - d, W - d), loc(d, W - d)]
    for i in range(4):
        a, c = p[i], p[(i + 1) % 4]
        r = [a, c, q[(i + 1) % 4], q[i]]
        me.face([(x, y, H) for x, y in r], [(x / 10, y / 10) for x, y in r], ROOF)
        s = Side(me, a, c)
        s.box(0, s.L, -0.2, 0.0, H, H + 0.75, CREAM)
        s = Side(me, q[(i + 1) % 4], q[i])                                     # looks into the courtyard
        holes = [(s.L * j / 3 + 0.5, s.L * (j + 1) / 3 - 0.5, f * F + 1.0, f * F + 2.5, "window") for f in range(n) for j in range(3) if f or j != 1] + [(s.L / 2 - 0.6, s.L / 2 + 0.6, 0.05, 2.3, "door")]
        s.wall(0, s.L, 0, H, holes, WHITE)
        s.box(0, s.L, -0.2, 0.0, H, H + 0.75, CREAM)
        for f in (1, 2):                                                      # round balconies
            c0, z = s.at(s.L / 2, f * F, 0), f * F
            me.tube((c0[0], c0[1], z - 0.05), (c0[0], c0[1], z + 0.12), 1.25, n=20, mat=WHITE, cap=True)
            for t in range(20):
                x, y = c0[0] + 1.2 * math.cos(t * math.tau / 20), c0[1] + 1.2 * math.sin(t * math.tau / 20)
                me.box((x, y, z + 0.1), (0.03, 0.03, 0.9), 0, GRILL)
            me.tube((c0[0], c0[1], z + 0.98), (c0[0], c0[1], z + 1.03), 1.22, n=20, mat=GRILL)
    me.face([(x, y, 0.08) for x, y in q], [(x / 10, y / 10) for x, y in q], CONC)
    for t in (0.2, 0.8):
        tank(me, *mid(p[2], p[3], t)[:1], mid(p[2], p[3], t)[1] + 2.5, H + 0.05)
    f = Side(me, p[0], p[1])                                                   # porch with the green sign and a roof edge like a castle
    a, c = f.L * 0.25 + 0.2, f.L * 0.5 + 1.8
    for x in (a + 0.3, c - 0.7):
        f.box(x, x + 0.4, 3.9, 4.3, 0, 3.1, WHITE)
    f.box(a, c, 0, 4.5, 3.1, 3.4, WHITE)
    f.box(a - 0.15, c + 0.15, -0.0, 4.65, 3.4, 3.52, WHITE)
    f.box(a, c, 4.2, 4.5, 3.5, 4.5, WHITE)
    for e in (a, c - 0.3):
        f.box(e, e + 0.3, 0, 4.2, 3.5, 4.5, WHITE)
    x = a
    while x < c - 0.4:
        f.box(x, x + 0.45, 4.15, 4.55, 4.5, 4.85, WHITE)
        x += 1.0
    f.sign((a + c) / 2 - 2.6, (a + c) / 2 + 2.6, 3.52, 4.6, 4.58, SIGNS["porch"])
    # gate: long white sign on two red posts, grey steel gate, low brick wall
    g, o = f.L * 0.40, 11.5
    for x in (g - 4.6, g + 4.4):
        f.box(x, x + 0.2, o, o + 0.2, 0, 5.2, RED)
        f.box(x + (0.35 if x < g else -0.75), x + (0.85 if x < g else -0.25), o - 0.1, o + 0.4, 0, 2.5, CREAM)
    f.box(g - 5.1, g + 5.1, o - 0.05, o + 0.25, 5.0, 6.35, WHITE)
    f.sign(g - 5.05, g + 5.05, 5.04, 6.31, o + 0.262, SIGNS["gate"])
    me.face([f.at(s, 0.075, o_) for s, o_ in ((0, 0), (0, o + 0.1), (f.L, o + 0.1), (f.L, 0))], None, CONC)   # paved yard
    for side in (-1, 1):                                                       # one wing is open
        for i in range(20):
            x = g + side * (0.15 + i * 0.185)
            if side < 0:
                f.box(g - 3.75, g - 3.71, o - 0.2 - i * 0.185, o - 0.17 - i * 0.185, 0.15, 2.3, GATE)
            else:
                f.box(x, x + 0.03, o + 0.1, o + 0.13, 0.15, 2.3, GATE)
    for z in (0.15, 1.2, 2.25):
        f.box(g + 0.1, g + 3.75, o + 0.09, o + 0.15, z, z + 0.06, GATE)
        f.box(g - 3.77, g - 3.70, o - 3.8, o - 0.1, z, z + 0.06, GATE)
    for s0, s1 in ((0.0, g - 4.4), (g + 4.3, f.L)):
        f.box(s0, s1, o, o + 0.25, 0, 0.9, BRICK)
        x = s0
        while x < s1:
            f.box(x, x + 0.03, o + 0.1, o + 0.13, 0.9, 2.0, GRILL)
            x += 0.2
        f.box(s0, s1, o + 0.08, o + 0.15, 1.95, 2.0, GRILL)
    return me


def madani_hospital(b, m):
    me, F, n = Mesh(*m), 3.3, 6
    p = [tuple(q) for q in b["pts"]]
    p = p if sum(a[0] * c[1] - c[0] * a[1] for a, c in zip(p, p[1:] + p[:1])) > 0 else p[::-1]
    k = min(range(4), key=lambda i: p[i][1] + p[(i + 1) % 4][1])               # the front looks south, to Madani Avenue
    p = p[k:] + p[:k]
    H = F * n
    f = Side(me, p[0], p[1])
    L = f.L
    f.wall(0, L, 0, F, [(0.6, 5.6, 0.75, 2.9, "shutter"), (6.4, 9.4, 0.75, 2.9, "shutter"), (10.4, 14.4, 0.75, 2.9, "open" if INSIDE else "glassdoor"), (15.4, L - 0.7, 0.75, 2.9, "shutter")], CONC)
    for i in range(4):                                                         # black steps
        f.box(0.4, L - 0.4, 0, 1.4 - i * 0.32, i * 0.18, (i + 1) * 0.18, STEP)
    z0 = F + 0.25
    f.quad(0.5, L - 0.5, z0, H, 0.18, BLUE)                                    # the blue glass wall
    f.box(0, 0.5, 0, 0.3, F, H, CONC)
    f.box(L - 0.5, L, 0, 0.3, F, H, CONC)
    for i in range(13):
        x = 0.5 + (L - 1.03) * i / 12
        f.box(x, x + 0.035, 0.16, 0.22, z0, H, GRILL)
    z = z0
    while z < H:
        f.box(0.5, L - 0.5, 0.16, 0.27, z, z + 0.06, ALU)
        z += 1.62
    f.box(-0.2, L + 0.2, 0, 1.5, H, H + 0.55, WHITE)                           # white edge with round lamps, then the wide tin roof
    for i in range(6):
        x = L * (i + 0.5) / 6
        q = f.at(x, H - 0.012, 0.85)
        me.tube((q[0], q[1], H - 0.03), (q[0], q[1], H), 0.17, n=14, mat=ALU)
    f.box(L / 2 - 6.6, L / 2 + 6.6, 0.3, 0.55, F - 0.15, F + 2.0, WHITE)
    f.sign(L / 2 - 6.55, L / 2 + 6.55, F + 0.1, F + 1.75, 0.56, SIGNS["hospital"])
    f.box(L - 0.75, L + 0.05, 0.3, 0.7, F + 2.4, H - 0.6, GRILL)               # tall sign on the edge
    v1, v0 = 1 - 5 / 8, 1 - 6 / 8
    A = f.at
    me.face([A(L - 0.72, F + 2.45, 0.71), A(L + 0.02, F + 2.45, 0.71), A(L + 0.02, H - 0.65, 0.71), A(L - 0.72, H - 0.65, 0.71)], [(0.995, v0 + 0.004), (0.995, v1 - 0.004), (0.005, v1 - 0.004), (0.005, v0 + 0.004)], SIGN)
    for i in (1, 2, 3):                                                        # brick walls, like in the photo
        s = Side(me, p[i], p[(i + 1) % 4])
        w = max(3, round(s.L / 4))
        holes = [(s.L * j / w + 1.2, s.L * (j + 1) / w - 1.2, f_ * F + 1.0, f_ * F + 2.3, "window") for f_ in range(1 if i != 1 else 0, n) for j in range(w)]
        if INSIDE and i == 2:                                                  # Stage 4: back door with steps
            holes.append((s.L - 12.4 - 0.65, s.L - 12.4 + 0.65, 0.75, 2.95, "door"))
            for q_ in range(4):
                s.box(s.L - 13.4, s.L - 11.4, 0, 1.4 - q_ * 0.32, q_ * 0.18, (q_ + 1) * 0.18, STEP)
        s.wall(0, s.L, 0, H, holes, BRICK)
        for f_ in range(1, n + 1):
            s.box(0, s.L, 0, 0.05, f_ * F - 0.3, f_ * F, CONC)
    me.face([(x, y, H) for x, y in p], [(x / 10, y / 10) for x, y in p], ROOF)
    R, D = Side(me, p[0], p[1]), math.dist(p[1], p[2])
    for s in (0.4, L / 2, L - 0.4):                                            # steel posts and beams under the tin roof
        for o in (-0.5, -D / 2, -D + 0.5):
            R.box(s - 0.08, s + 0.08, o - 0.08, o + 0.08, H, H + 3.2 + (o / D + 0.5) * 0.8, GRILL)
    zf, zb = H + 3.9, H + 2.7
    q = [(-1.2, 4.6, zf), (L + 1.2, 4.6, zf), (L + 1.2, -D - 0.6, zb), (-1.2, -D - 0.6, zb)]
    for up, mat in ((0.05, TIN), (0.0, TIN)):
        me.face([A(s, z + up, o) for s, o, z in q], [(s / 4, o / 4) for s, o, z in q], mat)
    for i in range(9):
        s = -1.2 + (L + 2.4) * i / 8
        for a, c in zip(range(8), range(1, 9)):
            t = lambda j: 4.6 - (D + 5.2) * j / 8
            zz = lambda j: zf + (zb - zf) * j / 8
            if a < 3 or i in (0, 4, 8):
                me.tube(A(s, zz(a) - 0.12, t(a)), A(s, zz(c) - 0.12, t(c)), 0.05, n=4, mat=GRILL)
    for j in (0, 1, 2):
        t, zz = 4.55 - j * 1.6, zf - 0.12 - j * (zf - zb) / (D + 5.2) * 1.6
        me.tube(A(-1.2, zz, t), A(L + 1.2, zz, t), 0.05, n=4, mat=GRILL)
    for s in (0.4, L / 2, L - 0.4):
        me.tube(A(s, H + 0.6, 0.2), A(s, zf - 0.2, 4.2), 0.06, n=6, mat=GRILL)
    tank(me, *R.at(4, 0, -D + 4)[:2], H + 0.05)
    tank(me, *R.at(5.6, 0, -D + 4)[:2], H + 0.05)
    return me


def baridhara_fire(b, m):
    me, F = Mesh(*m), 3.2
    a, c = (-1572.22, -134.29), (-1544.65, -129.43)
    G = 4.7                                                                    # the hall for the vehicles is higher
    p = rect((a, c), 13.4)
    H = G + 2 * F
    f = Side(me, *p[:2])
    L = f.L
    T = L - 4.2                                                                # the tower stands on the right
    bays = [(0.8 + i * 5.8, 0.8 + i * 5.8 + 4.6, 0.03, 3.9, "open" if i == 1 else "bay") for i in range(4)]
    up = [(0.9 + i * 3.85, 0.9 + i * 3.85 + 2.7, G + k * F + 0.95, G + k * F + 2.4, "window") for k in range(2) for i in range(6)]
    f.wall(0, T, 0, H, bays + up, WHITE)
    for z, h in ((G - 0.55, 0.62), (G + F - 0.25, 0.25), (H - 0.25, 0.25)):
        f.box(0, T, 0, 0.12 if h > 0.3 else 0.35, z, z + h, RED)
    for x0, x1, *_ in bays:                                                    # red and white columns between the doors
        for x in (x0 - 0.55, x1 + 0.15):
            f.box(x, x + 0.4, 0, 0.12, 0, 3.9, RED)
    f.sign(T / 2 - 6, T / 2 + 6, H + 0.15, H + 1.65, 0.12, SIGNS["fire"])
    f.box(T / 2 - 6.1, T / 2 + 6.1, -0.05, 0.10, H, H + 1.8, RED)
    f.wall(T, L, 0, 17.5, [(T + 1.2, L - 1.2, z, z + 1.3, "plain") for z in (5.5, 9.0, 12.5)] + [(T + 1.1, L - 1.1, 0.05, 2.3, "door")], WHITE)
    f.box(T, L, 0, 0.1, 16.3, 17.5, RED)
    for i in (1, 2, 3):
        s = Side(me, p[i], p[(i + 1) % 4])
        w = max(3, round(s.L / 3.6))
        s.wall(0, s.L, 0, H, [(s.L * j / w + 0.9, s.L * (j + 1) / w - 0.9, z, z + 1.35, "window") for z in (G + 0.95, G + F + 0.95) for j in range(w)] + ([(s.L / 2 - 0.6, s.L / 2 + 0.6, 0.05, 2.3, "door")] if i == 3 else []), WHITE)
        s.box(0, s.L, 0, 0.12, G - 0.55, G + 0.07, RED)
    t = rect((f.at(T, 0)[:2], f.at(L, 0)[:2]), 4.2)
    for i in (1, 2, 3):
        s = Side(me, t[i], t[(i + 1) % 4])
        s.wall(0, s.L, H, 17.5, [(1.2, s.L - 1.2, 14.0, 15.8, "plain")], WHITE)
        s.box(0, s.L, 0, 0.1, 16.3, 17.5, RED)
    me.face([(x, y, 17.5) for x, y in t], None, ROOF)
    flat_roof(me, p, H, rim=0.8, rim_mat=WHITE)
    q = f.at(1.0, 0, 3.0)                                                      # flag pole without a flag
    me.tube((q[0], q[1], 0), (q[0], q[1], 9), 0.05, 0.03, 8, ALU, True)
    tank(me, *f.at(4, 0, -9)[:2], H + 0.05)
    A = f.at
    me.face([A(-0.5, 0.075, 0), A(-0.5, 0.075, 9.5), A(T, 0.075, 9.5), A(T, 0.075, 0)], None, CONC)   # concrete in front of the doors
    return me


def unimart(b, m):
    """From the photos on Google Maps: hall under a curved green metal roof, red brick with grey concrete bands, glass doors in the middle,
    orange and white letters, a lower brick part with a flat roof on the right, a tin canopy. Sizes are estimates."""
    me = Mesh(*m)
    p = [tuple(q) for q in b["pts"]]
    p = p if sum(a[0] * c[1] - c[0] * a[1] for a, c in zip(p, p[1:] + p[:1])) > 0 else p[::-1]
    k = max(range(4), key=lambda i: p[i][1] + p[(i + 1) % 4][1])                 # the front looks north, to the lane
    p = p[k:] + p[:k]
    f, back, D = Side(me, p[0], p[1]), Side(me, p[2], p[3]), math.dist(p[1], p[2])
    L, W, H, top, low = f.L, f.L - 6.1, 5.0, 8.4, 4.95                           # the hall is W wide, the rest is the lower part
    arch = lambda s: H + (top - H) * math.sin(math.pi * min(1, max(0, s / W))) ** 0.8
    n = 24
    S = [W * i / n for i in range(n + 1)]
    kind = "open" if INSIDE else "glassdoor"
    mid = W / 2
    f.wall(0, W, 0, H, [(mid - 6.4, mid - 2.0, 0.12, 3.2, "glassdoor"), (mid - 1.8, mid + 1.8, 0.12, 3.2, kind), (mid + 2.0, mid + 6.4, 0.12, 3.2, "glassdoor"), (1.0, 3.0, 1.0, 3.2, "plain"), (W - 3.0, W - 1.0, 1.0, 3.2, "plain")], BRICK)
    for a, c in zip(S, S[1:]):                                                 # the round gable
        for side, turn in ((f, 1), (back, -1)):
            u = (a, c) if turn > 0 else (L - c, L - a)
            z = (arch(a), arch(c)) if turn > 0 else (arch(c), arch(a))
            me.face([side.at(u[0], H), side.at(u[1], H), side.at(u[1], z[1]), side.at(u[0], z[0])], [(u[0], H), (u[1], H), (u[1], z[1]), (u[0], z[0])], BRICK)
            me.face([side.at(u[0], z[0] - 0.42, 0.06), side.at(u[1], z[1] - 0.42, 0.06), side.at(u[1], z[1], 0.06), side.at(u[0], z[0], 0.06)], None, CONC)      # grey band under the roof
    for a, c in zip(S, S[1:]):                                                 # the roof: green metal, bent
        for up, mat in ((0.06, GROOF), (-0.02, WHITE)):
            q = [f.at(a, arch(a) + up, 0.7), f.at(c, arch(c) + up, 0.7), f.at(c, arch(c) + up, -D - 0.5), f.at(a, arch(a) + up, -D - 0.5)]
            me.face(q if up > 0 else q[::-1], [(0, a / 4), (0, c / 4), (D / 4, c / 4), (D / 4, a / 4)] if up > 0 else None, mat)
        me.face([f.at(a, arch(a) - 0.16, 0.72), f.at(c, arch(c) - 0.16, 0.72), f.at(c, arch(c) + 0.08, 0.72), f.at(a, arch(a) + 0.08, 0.72)], None, GREEN)
    for z in (0.0, 3.55, H - 0.3):                                             # concrete bands
        f.box(0, L, 0, 0.09, z, z + (0.45 if z else 0.6), CONC) if z else [f.box(u0, u1, 0, 0.09, 0, 0.6, CONC) for u0, u1 in ((0, mid - 6.5), (mid + 6.5, W), (W, L - 4.4), (L - 1.6, L))]
    for s in (0.0, mid - 6.95, mid + 6.5, W - 0.45, L - 0.45):
        f.box(s, s + 0.45, 0, 0.14, 0, H, CONC)
    f.box(mid - 5.6, mid + 5.6, 0.05, 0.3, 5.15, 6.55, GRILL)
    f.sign(mid - 5.5, mid + 5.5, 5.2, 6.5, 0.31, SIGNS["unimart"])
    for a, c, z in ((mid - 7.2, mid + 7.2, 3.62),):                            # canopy of tin on thin posts
        for i in range(8):
            u0, u1 = a + (c - a) * i / 8, a + (c - a) * (i + 1) / 8
            me.face([f.at(u0, z - 0.35, 2.6), f.at(u1, z - 0.35, 2.6), f.at(u1, z, 0.1), f.at(u0, z, 0.1)], [(u0 / 4, 0), (u1 / 4, 0), (u1 / 4, 0.6), (u0 / 4, 0.6)], TIN)
            me.face([f.at(u0, z - 0.38, 2.6), f.at(u0, z - 0.03, 0.1), f.at(u1, z - 0.03, 0.1), f.at(u1, z - 0.38, 2.6)], None, WHITE)
        f.box(a, c, 2.52, 2.6, z - 0.5, z - 0.33, GREEN)
        for i in range(5):
            u = a + 0.1 + (c - a - 0.3) * i / 4
            f.box(u, u + 0.1, 2.45, 2.55, 0, z - 0.4, GRILL)
    for i in range(9):                                                         # shopping trolleys, only simple frames
        x, o = mid + 3.0 + i * 0.3, 1.0
        f.box(x, x + 0.03, o, o + 0.5, 0.4, 0.98, ALU)
        f.box(x, x + 0.75, o, o + 0.03, 0.92, 0.96, ALU)
        f.box(x, x + 0.75, o + 0.47, o + 0.5, 0.92, 0.96, ALU)
        f.box(x, x + 0.7, o, o + 0.5, 0.36, 0.40, ALU)
    # the lower part on the right
    f.wall(W, L, 0, low, [(L - 4.3, L - 1.7, 1.0, 2.9, "plain")], BRICK)
    right = Side(me, p[1], p[2])
    right.wall(0, right.L, 0, low, [(2.2, 5.6, 1.4, 2.9, "plain"), (9.6, 11.6, 1.4, 2.9, "plain")], BRICK)
    back.wall(0, L - W, 0, low, [(1.2, 4.2, 0.05, 3.0, "open" if INSIDE else "shutter")], BRICK)
    back.wall(L - W, L, 0, H, [], BRICK)
    left = Side(me, p[3], p[0])
    w = max(3, round(left.L / 5))
    left.wall(0, left.L, 0, H, [(left.L * j / w + 1.4, left.L * (j + 1) / w - 1.4, 3.6, 4.5, "plain") for j in range(w)], BRICK)
    s = Side(me, f.at(W, 0)[:2], f.at(W, 0, -D)[:2])                             # the hall above the lower roof
    s.quad(0, D, low, H, 0, BRICK)
    r = [f.at(W, 0)[:2], p[1], p[2], back.at(L - W, 0)[:2]]
    me.face([(*q, low) for q in r], [(q[0] / 10, q[1] / 10) for q in r], ROOF)
    f.box(W - 0.1, L + 0.5, -0.1, 0.55, low, low + 0.35, CONC)
    right.box(-0.5, D + 0.3, -0.1, 0.4, low, low + 0.35, CONC)
    back.box(-0.4, L - W, -0.1, 0.3, low, low + 0.35, CONC)
    left.box(0, left.L, 0, 0.08, 3.0, 3.35, CONC)
    for i in range(3):                                                         # air conditioners on the lower roof
        q = f.at(W + 3.4, low, -5.0 - i * 5)
        me.box((q[0], q[1], low), (1.3, 0.9, 1.0), math.atan2(f.u[1], f.u[0]), WHITE)
    return me


FROM = dict(vatara_police="photos", madani_hospital="photos", baridhara_fire="invented, no photo found", unimart="photos, place: Google Maps pin, sizes estimated")


def keep_free(d):
    """Ground in front of the gates, doors and signs where no decoration tree or bush may stand: a test for one point."""
    lm = {b["lm"]: b["pts"] for b in d["buildings"] if b["lm"]}
    fronts = dict(vatara_police=((-1559.65, -179.88), (-1585.22, -184.31), 15.5), baridhara_fire=((-1572.22, -134.29), (-1544.65, -129.43), 15), madani_hospital=((-1356.44, -57.85), (-1334.29, -58.39), 7), unimart=None)
    zones = []
    for k, f in fronts.items():
        p = lm[k]
        if f is None:
            e = [(p[i], p[(i + 1) % len(p)]) for i in range(len(p))]
            f = (*max(e, key=lambda q: q[0][1] + q[1][1]), 9)
        a, c = f[0], f[1]
        L = math.dist(a, c)
        u = ((c[0] - a[0]) / L, (c[1] - a[1]) / L)
        mid = [sum(q[0] for q in p) / len(p), sum(q[1] for q in p) / len(p)]
        o = (u[1], -u[0])
        if (mid[0] - a[0]) * o[0] + (mid[1] - a[1]) * o[1] > 0:
            o = (-o[0], -o[1])
        zones.append((a, u, o, L, f[2]))

    def free(x, y, r=2.0):
        for a, u, o, L, deep in zones:
            s, t = (x - a[0]) * u[0] + (y - a[1]) * u[1], (x - a[0]) * o[0] + (y - a[1]) * o[1]
            if -r < s < L + r and -1 < t < deep:
                return False
        return True
    return free


def build(d):
    m, out = materials(), {}
    lm = {b["lm"]: b for b in d["buildings"] if b["lm"]}
    for k in OWN:
        me = globals()[k](lm[k], m)
        o = me.build("LANDMARK_" + k, "IMPORTANT_LANDMARKS", place=k, look_from=FROM[k], osm=lm[k]["osm"])
        out[k] = sum(len(p.vertices) - 2 for p in o.data.polygons)
    return out
