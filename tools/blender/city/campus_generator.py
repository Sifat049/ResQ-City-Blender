"""
The land around UIU: fence, main gate with guard room, small gate to UIU Road, playing field with goals and a cricket pitch.

  place of the fence   the area of the university on OpenStreetMap (data/city_geo.json)
  main gate            Google Street View, north side of UIU Entrance Road: concrete pillars with green boards, dark green iron leaves,
                       iron fence on a low concrete wall, brick guard room under a flat concrete roof, grey paving
  estimates            all sizes, the small gate, the name board, the lamps and the goals
"""
import math

from city_kit import Mesh, coll
from landmark_details import ALU, BRICK, CONC, GLASS, GREEN, GRILL, SIGN, STEP, WHITE, Side, materials

GATE_H, FENCE_H = 2.5, 2.0


def fence(me, line):
    """Low concrete wall, posts every 3 m, thin iron bars."""
    for a, b in zip(line, line[1:]):
        L = math.dist(a, b)
        if L < 0.2:
            continue
        s = Side(me, a, b)
        s.box(0, L, -0.1, 0.1, 0, 0.55, CONC)
        n = max(1, round(L / 3))
        for i in range(n + 1):
            x = (L - 0.16) * i / n
            s.box(x, x + 0.16, -0.09, 0.09, 0.5, FENCE_H + 0.08, CONC if i % 4 == 0 else GREEN)
        for z in (0.72, FENCE_H - 0.12):
            s.box(0, L, -0.02, 0.02, z, z + 0.045, GREEN)
        k = max(1, round(L / 0.2))
        for i in range(k):
            x = L * (i + 0.5) / k
            s.quad(x - 0.011, x + 0.011, 0.55, FENCE_H, 0.0, GREEN)
            me.face([s.at(x + 0.011, 0.55, 0.0), s.at(x - 0.011, 0.55, 0.0), s.at(x - 0.011, FENCE_H, 0.0), s.at(x + 0.011, FENCE_H, 0.0)], None, GREEN)


def board(s, k, x0, x1, z0, z1, o):
    """One of the four small boards in row 7 of signs_landmarks.jpg."""
    v1, v0, u = 1 - 7 / 8, 0.0, k / 4
    s.quad(x0, x1, z0, z1, o, SIGN, [(u + 0.004, v0 + 0.004), (u + 0.246, v0 + 0.004), (u + 0.246, v1 - 0.004), (u + 0.004, v1 - 0.004)])


def leaf(me, hinge, turn, w):
    """One iron gate leaf, open. hinge: point on the ground, turn: direction in which it stands."""
    q = (hinge[0] + math.cos(turn) * w, hinge[1] + math.sin(turn) * w)
    for a, b in ((hinge, q), (q, hinge)):
        s = Side(me, a, b)
        for z in (0.12, 1.05, GATE_H - 0.3):
            s.box(0, w, -0.03, 0.03, z, z + 0.07, GREEN)
        for i in range(int(w / 0.16) + 1):
            x = min(w - 0.03, i * 0.16)
            s.quad(x, x + 0.03, 0.1, GATE_H - 0.15, 0.0, GREEN)
        s.quad(0, w, 0.12, 1.05, 0.005, GREEN)


def main_gate(me, g):
    """Way in and way out with a pillar between them; the guard room stands on the right side of the way in."""
    a = (g["x"] - math.cos(g["turn"]) * g["width"] / 2, g["y"] - math.sin(g["turn"]) * g["width"] / 2)
    b = (g["x"] + math.cos(g["turn"]) * g["width"] / 2, g["y"] + math.sin(g["turn"]) * g["width"] / 2)
    s, W, blocks = Side(me, a, b), g["width"], []
    room = 3.4                                                                 # guard room at the east end
    ways = [(0.7, 4.8), (5.5, W - room - 0.2)]
    for x in (0.0, 4.8, W - room - 0.2):                                       # pillars
        s.box(x, x + 0.7, -0.35, 0.35, 0, 3.1, CONC)
        s.box(x - 0.08, x + 0.78, -0.43, 0.43, 3.1, 3.25, CONC)
        s.box(x + 0.27, x + 0.43, -0.08, 0.08, 3.25, 3.42, GRILL)
        s.box(x + 0.2, x + 0.5, -0.15, 0.15, 3.42, 3.75, WHITE)
        blocks.append((x, x + 0.7, -0.35, 0.35))
    board(s, 1, 0.05, 0.65, 2.0, 2.35, 0.36)
    board(s, 0, 4.85, 5.45, 2.0, 2.35, 0.36)
    inner = math.atan2(s.u[1], s.u[0]) + math.pi / 2                           # the leaves are open, to the inside
    p = lambda x: s.at(x, 0, -0.2)[:2]
    leaf(me, p(0.72), inner, 2.0), leaf(me, p(4.78), inner, 2.0), leaf(me, p(5.52), inner, 1.7), leaf(me, p(W - room - 0.22), inner, 1.7)
    x0, x1, o0, o1 = W - room + 0.5, W, -3.2, 0.2                              # guard room: brick, window to the way in, wide flat roof
    s.box(x0, x1, o0, o1, 0, 2.75, BRICK)
    s.box(x0 - 0.02, x1 + 0.02, o0 - 0.02, o1 + 0.02, 0, 0.25, CONC)
    s.box(x0 - 1.0, x1 + 0.7, o0 - 0.7, o1 + 1.0, 2.75, 3.0, CONC)
    s.quad(x0 + 0.5, x1 - 0.5, 1.05, 2.15, o1 + 0.012, GLASS)
    for x in (x0 + 0.5, (x0 + x1) / 2 - 0.02, x1 - 0.54):
        s.box(x, x + 0.04, o1, o1 + 0.05, 1.05, 2.15, ALU)
    board(s, 2, x0 + 0.55, x1 - 0.55, 2.3, 2.68, o1 + 0.02)
    q = Side(me, s.at(x0, 0, o0)[:2], s.at(x0, 0, o1)[:2])
    q.quad(0.4, 1.3, 0.05, 2.1, 0.012, STEP)
    q.quad(1.8, 3.0, 1.05, 2.15, 0.012, GLASS)
    blocks.append((x0, x1, o0, o1))
    for x in (0.9, 1.9, 2.9, 3.9, 5.8, 6.8, 7.8, 8.8):                         # yellow and black strip on the ground would be noise: a plain steel rail
        s.box(x, x + 0.8, -0.05, 0.05, 0.0, 0.03, GRILL)
    n = Side(me, s.at(-9.6, 0)[:2], s.at(-0.6, 0)[:2])                         # name board, a wall of its own left of the gate
    n.box(0, 9.0, 0.12, 0.42, 0, 2.15, BRICK, CONC)
    n.box(-0.08, 9.08, 0.08, 0.46, 2.15, 2.3, CONC)
    n.sign(0.3, 8.7, 0.95, 2.0, 0.43, 6)
    blocks.append((-9.6, -0.6, 0.12, 0.42))
    return [[s.at(u, 0, w)[:2] for u, w in ((x0, o0), (x1, o0), (x1, o1), (x0, o1))] for x0, x1, o0, o1 in blocks]


def small_gate(me, g):
    c, si = math.cos(g["turn"]), math.sin(g["turn"])
    s, W, out = Side(me, (g["x"] - c * g["width"] / 2, g["y"] - si * g["width"] / 2), (g["x"] + c * g["width"] / 2, g["y"] + si * g["width"] / 2)), g["width"], []
    for x in (0.0, W - 0.6):
        s.box(x, x + 0.6, -0.3, 0.3, 0, 2.8, CONC)
        s.box(x - 0.07, x + 0.67, -0.37, 0.37, 2.8, 2.93, CONC)
        out.append([s.at(u, 0, w)[:2] for u, w in ((x, -0.3), (x + 0.6, -0.3), (x + 0.6, 0.3), (x, 0.3))])
    inner = math.atan2(s.u[1], s.u[0]) + math.pi / 2
    leaf(me, s.at(0.62, 0, -0.2)[:2], inner, 2.3), leaf(me, s.at(W - 0.62, 0, -0.2)[:2], inner, 2.3)
    return out


def field(me, pts):
    """Goals at both ends, white lines, a cricket pitch in the middle."""
    P = sorted(pts[:-1] if pts[0] == pts[-1] else pts, key=lambda p: p[1])
    s0, s1, n0, n1 = *sorted(P[:2]), *sorted(P[2:])                            # south-west, south-east, north-west, north-east
    at = lambda u, v: tuple((s0[k] * (1 - u) + s1[k] * u) * (1 - v) + (n0[k] * (1 - u) + n1[k] * u) * v for k in (0, 1))
    out = []

    def line(p, q, w=0.12):
        L = math.dist(p, q)
        o = (-(q[1] - p[1]) / L * w / 2, (q[0] - p[0]) / L * w / 2)
        me.face([(p[0] - o[0], p[1] - o[1], 0.035), (q[0] - o[0], q[1] - o[1], 0.035), (q[0] + o[0], q[1] + o[1], 0.035), (p[0] + o[0], p[1] + o[1], 0.035)], None, WHITE)
    A = (0.10, 0.06), (0.90, 0.06), (0.90, 0.94), (0.10, 0.94)
    for p, q in zip(A, A[1:] + A[:1]):
        line(at(*p), at(*q))
    line(at(0.10, 0.5), at(0.90, 0.5))
    c = at(0.5, 0.5)
    ring = [(c[0] + 9.15 * math.cos(k * math.tau / 36), c[1] + 9.15 * math.sin(k * math.tau / 36)) for k in range(37)]
    for p, q in zip(ring, ring[1:]):
        line(p, q)
    for v, sg in ((0.06, 1), (0.94, -1)):
        a, b = at(0.5, v), at(0.5, v + sg * 0.05)
        L = math.dist(a, b)
        n = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)                             # into the field
        u = (-n[1], n[0])
        q = lambda s, d: (a[0] + u[0] * s + n[0] * d, a[1] + u[1] * s + n[1] * d)
        for w, dp in ((9.0, 5.5), (18.0, 14.0)):
            line(q(-w, 0), q(-w, dp)), line(q(-w, dp), q(w, dp)), line(q(w, dp), q(w, 0))
        p0, p1, b0, b1 = q(-3.66, 0), q(3.66, 0), q(-3.66, -1.8), q(3.66, -1.8)
        for p in (p0, p1):
            me.tube((*p, 0), (*p, 2.44), 0.06, n=8, mat=WHITE)
        me.tube((*p0, 2.44), (*p1, 2.44), 0.06, n=8, mat=WHITE)
        for p, e in ((p0, b0), (p1, b1)):
            me.tube((*p, 2.44), (*e, 0.02), 0.03, n=6, mat=WHITE)
        me.tube((*b0, 0.03), (*b1, 0.03), 0.03, n=6, mat=WHITE)
        for i in range(1, 15):                                                 # net
            k = i / 15
            e, f = tuple(p0[j] + (p1[j] - p0[j]) * k for j in (0, 1)), tuple(b0[j] + (b1[j] - b0[j]) * k for j in (0, 1))
            me.tube((*e, 2.42), (*f, 0.02), 0.008, n=3, mat=WHITE)
        for i in range(1, 6):
            k = i / 6
            e = [tuple(x[j] + (y[j] - x[j]) * k for j in (0, 1)) for x, y in ((p0, b0), (p1, b1))]
            me.tube((*e[0], 2.44 * (1 - k)), (*e[1], 2.44 * (1 - k)), 0.008, n=3, mat=WHITE)
        out += [[p0, b0], [p1, b1], [b0, b1]]
    return out


def make(d, mats=None):
    """The mesh, and the lines that stop people and cars."""
    me, c = Mesh(*(mats or materials())), d["campus"]
    stop = [list(map(tuple, ln)) for ln in c["fence"]]
    for ln in c["fence"]:
        fence(me, [tuple(p) for p in ln])
    for g in c["gates"]:
        for q in (main_gate if g["name"] == "main" else small_gate)(me, g):
            stop.append(q + q[:1])
    return me, stop + field(me, [tuple(p) for p in c["field"]])


def build(d):
    me, stop = make(d)
    coll("IMPORTANT_LANDMARKS")
    o = me.build("LANDMARK_uiu_campus", "IMPORTANT_LANDMARKS", place="Fence, gates and playing field of UIU", look_from="Street View, OSM area; sizes estimated")
    return dict(faces=len(o.data.polygons), stops=len(stop))
