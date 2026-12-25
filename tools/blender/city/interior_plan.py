"""
Stage 4: the floor plans. Rooms, doors, stairs, lifts, exits and furniture of five buildings, as plain numbers.
No Blender here. Real floor plans were not found, so EVERY plan is an estimate; only the outer shape comes from Stage 2 and 3.

    python interior_plan.py          -> data/interiors.json and preview/plan_<building>.png

One building has its own axes, in metres: s along the front wall (left to right, seen from the street), t into the building.
"""
import json
import math
import os

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
WALL, IN = 0.12, 0.32                         # thickness of inner walls; rooms start this far behind the outer wall (window frames need the space)
WAY = ("corridor", "lobby", "garage", "shop")  # rooms that lead to other rooms
LAND, LAND2 = 1.25, 1.1                       # landing at the door and half-way landing of a stair

# furniture: size on the floor (width, depth) in metres. Its back is at +y. False: nobody bumps into it
KIT = dict(desk=(1.4, 0.7), chair=(0.5, 0.5), office_chair=(0.55, 0.55), bench_desk=(1.2, 0.85), pc_desk=(1.2, 1.15), teacher_desk=(1.5, 0.7), board=(3.0, 0.08), seats=(2.2, 0.6), sofa=(1.9, 0.8), reception=(3.0, 0.8),
           shelf=(1.0, 0.42), books=(1.8, 0.45), cabinet=(0.9, 0.45), locker=(0.9, 0.5), table4=(1.5, 1.7), table8=(2.6, 2.1), counter=(2.0, 0.65), bed=(1.0, 2.1), icu_bed=(1.4, 2.2), bunk=(0.95, 2.0), exam_bed=(0.7, 1.9),
           op_table=(0.7, 2.0), trolley=(0.7, 0.5), xray=(1.9, 2.4), wc=(0.95, 1.45), basin=(0.55, 0.45), gondola=(2.4, 0.9), checkout=(1.0, 2.0), fridge=(1.8, 0.75), crates=(1.2, 1.0), gear_rack=(1.8, 0.5), hose_rack=(1.6, 0.6),
           radio_desk=(2.0, 0.9), screen=(1.6, 0.08), rack=(0.7, 0.9), mat=(0.7, 1.2), bunk_bench=(1.8, 0.45), plant=(0.45, 0.45), extinguisher=(0.22, 0.2), hose_box=(0.7, 0.2), exit_sign=(0.5, 0.06), lamp=(1.2, 0.3), fan=(1.3, 1.3), bars=(1.0, 0.06))
FLAT = {"lamp", "fan", "exit_sign", "board", "screen", "mat", "extinguisher", "hose_box"}


def corridor(n, *r):
    return (n, "corridor", *r)


# ------------------------------------------------------------------ the plans: (name, use, s0, t0, s1, t1)

def police(X, Y):
    a, b, i = 5.4, 7.6 - IN, IN
    ring = [corridor("Corridor front", a, a, X - a, b), corridor("Corridor right", X - b, b, X - a, Y - b), corridor("Corridor back", a, Y - b, X - a, Y - a), corridor("Corridor left", a, b, b, Y - b)]
    st = [("Stair A", "stairs", 12.6, i, 15.9, a, "t", "hi"), ("Stair B", "stairs", 8.5, Y - a, 11.9, Y - i, "t", "lo")]
    F0 = [("Duty officer", "office", i, i, 7.6, a), ("Entrance hall", "lobby", 7.6, i, 12.6, a), ("Help desk for women and children", "consult", 15.9, i, 18.8, a), ("Officer in charge", "office", 18.8, i, X - i, a),
          ("Lock-up, men", "lockup", i, a, a, 11), ("Lock-up, women", "lockup", i, 11, a, 16), ("Toilets", "toilet", i, 16, a, Y - a),
          ("Radio control room", "control", X - a, a, X - i, 11), ("Interview room", "meeting", X - a, 11, X - i, 15.4), ("Evidence store", "store", X - a, 15.4, X - i, Y - a),
          ("Canteen", "canteen", i, Y - a, 8.5, Y - i), corridor("Back exit", 11.9, Y - a, 14.1, Y - i), ("Armoury", "locker", 14.1, Y - a, 18.4, Y - i), ("Files", "store", 18.4, Y - a, X - i, Y - i)]
    F1 = [("Inspectors", "open_office", i, i, 7.6, a), ("Waiting", "wait", 7.6, i, 12.6, a), ("Computer room", "lab", 15.9, i, X - i, a), ("Inspector", "office", i, a, a, 11), ("Inspector", "office", i, 11, a, 16), ("Toilets", "toilet", i, 16, a, Y - a),
          ("Briefing room", "class", X - a, a, X - i, 15.4), ("Store", "store", X - a, 15.4, X - i, Y - a), ("Investigation team", "open_office", i, Y - a, 8.5, Y - i), ("Meeting room", "meeting", 11.9, Y - a, 18.4, Y - i), ("Traffic desk", "office", 18.4, Y - a, X - i, Y - i)]
    F2 = [("Barrack 1", "barrack", i, i, 7.6, a), ("Rest room", "wait", 7.6, i, 12.6, a), ("Barrack 2", "barrack", 15.9, i, X - i, a), ("Barrack 3", "barrack", i, a, a, 16), ("Toilets", "toilet", i, 16, a, Y - a),
          ("Barrack 4", "barrack", X - a, a, X - i, 15.4), ("Locker room", "locker", X - a, 15.4, X - i, Y - a), ("Kitchen", "kitchen", i, Y - a, 8.5, Y - i), ("Dining room", "canteen", 11.9, Y - a, 18.4, Y - i), ("Prayer room", "prayer", 18.4, Y - a, X - i, Y - i)]
    return [r + ring + st for r in (F0, F1, F2)], [("Main door", 9.75, 0, 3.0), ("Back door", 13.0, Y, 1.0)]


def fire(X, Y):
    i, T, e = IN, 23.6, X - IN
    st = [("Stair A", "stairs", i, 9.2, 6.0, Y - i, "s", "hi"), ("Stair B", "stairs", 21.9, 9.2, e, Y - i, "s", "lo")]
    F0 = [("Vehicle hall", "garage", i, i, T, 9.2), ("Hose tower", "hose", T, i, e, 3.9), ("Watch room", "control", T, 3.9, e, 9.2), ("Fire gear", "gear", 6.0, 9.2, 11.5, Y - i), ("Workshop", "store", 11.5, 9.2, 17, Y - i), ("Toilets", "toilet", 17, 9.2, 21.9, Y - i)]
    c = [corridor("Corridor", i, 7.2, e, 9.2)]
    F1 = [("Dormitory 1", "barrack", i, i, 8.3, 7.2), ("Dormitory 2", "barrack", 8.3, i, 16, 7.2), ("Canteen", "canteen", 16, i, T, 7.2), ("Kitchen", "kitchen", T, i, e, 7.2), ("Toilets", "toilet", 6.0, 9.2, 11.5, Y - i), ("Locker room", "locker", 11.5, 9.2, 17, Y - i), ("Prayer room", "prayer", 17, 9.2, 21.9, Y - i)]
    F2 = [("Training room", "class", i, i, 10.3, 7.2), ("Meeting room", "meeting", 10.3, i, 16, 7.2), ("Office", "open_office", 16, i, T, 7.2), ("Station officer", "office", T, i, e, 7.2), ("Toilets", "toilet", 6.0, 9.2, 11.5, Y - i), ("Files", "store", 11.5, 9.2, 17, Y - i), ("First aid", "consult", 17, 9.2, 21.9, Y - i)]
    return [F0 + st, F1 + c + st, F2 + c + st], [("Vehicle doors", 8.9, 0, 4.6), ("Side door", 0, 6.7, 1.2), ("Tower door", (T + e) / 2 + 0.1, 0, 1.2)]


def madani(X, Y):
    i, a, b, e = IN, 11.1, 13.7, X - IN
    core = [corridor("Corridor", a, i, b, Y - i), ("Stair A", "stairs", 5.4, 7, a, 10.4, "s", "hi"), ("Stair B", "stairs", 5.4, Y - i - 3.4, a, Y - i, "s", "hi"), ("Lift 1", "lift", b, 7, 16.2, 9.6), ("Lift 2", "lift", b, 9.6, 16.2, 12.2),
            corridor("Side corridor", b, 12.2, e, 14), ("Toilets", "toilet", 16.2, 7, e, 12.2), ("Store A", "store", i, 7, 5.4, 10.4), ("Store B", "store", i, Y - i - 3.4, 5.4, Y - i)]
    y4 = Y - i - 3.4
    L = [(i, i, a, 7), (i, 10.4, a, 17.4), (i, 17.4, a, 22.6), (i, 22.6, a, y4)]
    R = [(b, i, e, 7), (b, 14, e, 19.6), (b, 19.6, e, 25.2), (b, 25.2, e, Y - i)]
    use = [
        [("Pharmacy", "pharmacy"), ("Reception and waiting", "wait_desk"), ("Doctor 1", "consult"), ("Billing office", "open_office"), ("Emergency", "emergency"), ("X-ray", "xray"), ("Blood test", "medlab"), ("Doctor 2", "consult")],
        [("Waiting", "wait"), ("Doctor 3", "consult"), ("Doctor 4", "consult"), ("Doctor 5", "consult"), ("Children", "consult"), ("Ultrasound", "consult"), ("Dentist", "consult"), ("Vaccination", "consult")],
        [("Ward, women 1", "ward"), ("Ward, women 2", "ward"), ("Nurses", "nurses"), ("Ward, women 3", "ward"), ("Ward, men 1", "ward"), ("Ward, men 2", "ward"), ("Ward, men 3", "ward"), ("Ward, men 4", "ward")],
        [("Waiting", "wait"), ("Operating room 1", "ot"), ("Operating room 2", "ot"), ("After surgery", "icu"), ("Intensive care 1", "icu"), ("Intensive care 2", "icu"), ("Doctors", "open_office"), ("Changing room", "locker")],
        [("Cabin 401", "cabin"), ("Cabin 402", "cabin"), ("Cabin 403", "cabin"), ("Cabin 404", "cabin"), ("Cabin 405", "cabin"), ("Cabin 406", "cabin"), ("Cabin 407", "cabin"), ("Nurses", "nurses")],
        [("Canteen", "canteen"), ("Meeting room", "meeting"), ("Office", "open_office"), ("Director", "office"), ("Kitchen", "kitchen"), ("Laundry", "store"), ("Computers", "server"), ("Prayer room", "prayer")]]
    return [[(n, u, *r) for (n, u), r in zip(f, L + R)] + core for f in use], [("Main door", 12.4, 0, 3.2), ("Back door", 12.4, Y, 1.3)]


def unimart(X, Y):
    i, h, t, e = IN, X - 6.1, Y - 7.4, X - IN                                   # h: end of the hall, t: end of the shop
    F = [("Shop", "shop", i, i, h, t), ("Cold room", "store", i, t, 7.6, Y - i), ("Staff room", "canteen", 7.6, t, 14.8, Y - i), ("Store", "store", 14.8, t, h, Y - i),
         ("Pickle, egg and dry fish", "store", h, i, e, 8.2), ("Office", "open_office", h, 8.2, e, 14.2), ("Toilets", "toilet", h, 14.2, e, t), ("Deliveries", "store", h, t, e, Y - i)]
    return [F], [("Main door", h / 2 + 0.05, 0, 3.6), ("Delivery door", X - 2.7, Y, 3.0)]


def uiu():
    """Axes of the 3D model: s = x (to the west), t = y (to the south, the front with the canopy), the middle of the building is 0. Around the columns and closed boxes that the model already has."""
    way = [corridor("Corridor north", -35, -4.6, 36, -0.3), corridor("Corridor south", -35, 20.8, 36, 23.3), corridor("Corridor east", -20.8, -0.3, -17.8, 20.8), corridor("Corridor west", 13, -0.3, 16, 20.8)]
    core = [("Stair middle", "stairs", -3.4, 15.6, 0.7, 20.8, "t", "hi"), ("Stair east", "stairs", -35, 16.9, -29.3, 20.8, "s", "hi"), ("Stair west", "stairs", 30.5, 16.9, 36, 20.8, "s", "lo"), ("Lift 1", "lift", -9.2, -0.3, -7.2, 2.1), ("Lift 2", "lift", -7.2, -0.3, -5.2, 2.1),
            ("Toilets, women", "toilet", 16, 11.7, 21.8, 14.3), ("Toilets, men", "toilet", 16, 14.3, 21.8, 16.9)]
    A = dict(W1=(-35, -0.3, -20.8, 11.7), W2=(-29.3, 16.9, -20.8, 20.8), M1=(-17.8, -0.3, -9.2, 15.5), M2=(-5.2, -0.3, 8.8, 15.5), M3=(8.8, -0.3, 13, 8), M4=(-17.8, 15.5, -12.8, 20.8), E1=(16, -0.3, 26, 11.7), E2=(26, -0.3, 36, 11.7), E3=(16, 16.9, 30.5, 20.8),
             N1=(-35, 23.3, -26.2, 36), N2=(-22, 23.3, -13.6, 37.5), N3=(8.6, 23.3, 16.2, 37.4), N4=(20.3, 23.3, 28, 37), S1=(-20.8, -13, -12, -4.6), S2=(-12, -13, -1.2, -4.6), S3=(-1.2, -13, 9, -4.6), S4=(9, -8.3, 21.4, -4.6))
    B = [  # one line for every floor above the ground
        ("Student office", "Computer lab", "Admission", "Accounts", "Exam control"), ("Class", "Library", "Reading room", "Teachers", "Group study"), ("Class", "Computer lab", "Lecture", "Teachers", "Seminar"), ("Class", "Electronics lab", "Lecture", "Teachers", "Seminar"),
        ("Class", "Computer lab", "Lecture", "Teachers", "Project room"), ("Class", "Physics lab", "Lecture", "Teachers", "Seminar"), ("Class", "Network lab", "Computer lab", "Teachers", "Project room"), ("Class", "Computer lab", "Lecture", "Teachers", "Clubs"),
        ("Class", "Robotics lab", "Lecture", "Teachers", "Seminar"), ("Class", "Computer lab", "Lecture", "Teachers", "Data lab"), ("Class", "Research lab", "Computer lab", "Teachers", "Meeting"), ("Office", "Canteen", "Auditorium", "Administration", "Board room")]
    how = {"Student office": "open_office", "Reading room": "library", "Administration": "open_office", "Admission": "open_office", "Accounts": "open_office", "Exam control": "office", "Library": "library", "Group study": "meeting", "Class": "class",
           "Lecture": "class", "Teachers": "open_office", "Seminar": "meeting", "Project room": "lab", "Clubs": "canteen", "Data lab": "lab", "Meeting": "meeting", "Office": "open_office", "Canteen": "canteen", "Auditorium": "class", "Board room": "meeting"}
    floors = [[("Entrance court", "lobby", -20.8, -18.6, 21.2, -0.3), ("Court east", "lobby", -20.8, -0.3, -9.2, 2.1), ("Court west", "lobby", -5.2, -0.3, 21.2, 2.1), ("Court", "lobby", -20.8, 2.1, 21.2, 15.6),
               ("Waiting east", "lobby", -20.8, 15.6, -3.4, 20.8), ("Waiting west", "lobby", 0.7, 15.6, 21.2, 20.8), ("Entrance south", "lobby", -20.8, 20.8, 21.2, 24.8), ("Library desk", "library", -35, -0.3, -20.8, 11.7), ("Security", "office", -35, 11.7, -29.9, 16.9), ("Bank", "open_office", -35, -13, -20.8, -10.2), ("Canteen", "canteen", 21.2, -0.3, 36, 11.7), ("Shop", "store", 21.2, 16.9, 30.5, 20.8),
               ("Medical room", "consult", -29.3, 16.9, -20.8, 20.8), ("Stair east", "stairs", -35, 16.9, -29.3, 20.8, "s", "hi"), corridor("Corridor east", -35, 20.8, -20.8, 23.3), corridor("Corridor west", 21.2, 20.8, 36, 23.3)] + [r for r in core if r[1] in ("stairs", "lift") and r[0] != "Stair east"]]
    for k, (cls, lab, big, staff, small) in enumerate(B):
        n = (k + 1) * 100
        T = {"W1": cls, "W2": staff, "M1": lab, "M2": big, "M3": small, "M4": "Store", "E1": cls, "E2": cls, "E3": staff, "N1": cls, "N2": lab, "N3": small, "N4": cls, "S1": cls, "S2": cls, "S3": cls, "S4": staff}
        floors.append(way + core + [(f"{n + j + 1} {T[q]}", "store" if T[q] == "Store" else how.get(T[q], "lab"), *A[q]) for j, q in enumerate(A)])
    return floors, [("Main door", -2.5, 24.8, 8.0), ("Door to the court", -13, -18.6, 6.0)]


# ------------------------------------------------------------------ doors

def edge(p, q):
    """The wall that two rooms share: (axis, where, from, to). axis 's': the wall runs along s."""
    for ax, a, b, k in (("t", p[2], q[0], 0), ("t", p[0], q[2], 0), ("s", p[3], q[1], 1), ("s", p[1], q[3], 1)):
        if abs(a - b) < 0.02:
            lo, hi = (max(p[1], q[1]), min(p[3], q[3])) if k == 0 else (max(p[0], q[0]), min(p[2], q[2]))
            if hi - lo > 0.9:
                return ax, a, lo, hi
    return None


def doors(rooms):
    out = []
    for i, r in enumerate(rooms):
        if r["use"] in WAY:
            continue
        near = []
        for j, q in enumerate(rooms):
            if j == i or q["use"] in ("stairs", "lift"):
                continue
            R = r["rect"]
            if r["use"] == "stairs":                                          # only at the landing
                ax, end = r["stair"]
                k = 0 if ax == "s" else 1
                R = list(R)
                R[k + 2 if end == "lo" else k] = R[k] + LAND if end == "lo" else R[k + 2] - LAND
            e = edge(R, q["rect"])
            if e and (r["use"] != "stairs" or e[3] - e[2] > 1.0):
                near.append((q["use"] in WAY, r["use"] == "lift" and r["rect"][2] - r["rect"][0] < 2.05 and e[0] == "s", e[3] - e[2], j, e))
        if not near:
            raise ValueError("no way into " + r["name"])
        best = max(near)
        ax, at, lo, hi = best[4]
        w = {"stairs": 1.1 if hi - lo < 1.6 else 1.5, "lift": 1.1, "ward": 1.3, "ot": 1.4, "icu": 1.3, "emergency": 1.5, "library": 1.5, "store": 1.0, "toilet": 0.85}.get(r["use"], 1.0)
        w = min(w, hi - lo - 0.15)
        many = r["use"] not in ("stairs", "lift", "toilet", "store") and hi - lo > 7.5
        for m in ([lo + 1.0 + w / 2, hi - 1.0 - w / 2] if many else [(lo + hi) / 2 if r["use"] in ("stairs", "lift") or hi - lo < 3 else lo + 0.6 + w / 2]):
            out.append(dict(axis=ax, at=round(at, 3), mid=round(m, 3), width=round(w, 2), rooms=[i, best[3]], leaf=r["use"] not in ("stairs", "lift")))
    return out


# ------------------------------------------------------------------ furniture

class Room:
    """Puts things into one room. x, y from its corner; a wall is n (far), s, e, w."""

    def __init__(self, r, ds, solid):
        self.r, self.name, self.x0, self.y0 = r, r["name"], r["rect"][0], r["rect"][1]
        self.w, self.d = r["rect"][2] - self.x0, r["rect"][3] - self.y0
        self.busy, self.items, self.solid = [], [], solid
        self.doors = []
        for e in ds:
            x, y, h = (e["mid"] - self.x0, e["at"] - self.y0, e["width"] / 2 + 0.15) if e["axis"] == "s" else (e["at"] - self.x0, e["mid"] - self.y0, e["width"] / 2 + 0.15)
            self.doors.append(("s" if y < 0.1 else "n") if e["axis"] == "s" else ("w" if x < 0.1 else "e"))
            self.busy.append((x - h, y - 1.05, x + h, y + 1.05) if e["axis"] == "s" else (x - 1.05, y - h, x + 1.05, y + h))
        self.door = self.doors[0] if self.doors else "s"
        self.far = dict(n="s", s="n", e="w", w="e")[self.door]

    def put(self, kind, x, y, a=0, z=0.0, force=False):
        w, d = KIT[kind]
        if a % 180:
            w, d = d, w
        b = (x - w / 2, y - d / 2, x + w / 2, y + d / 2)
        if not force:
            if b[0] < 0.06 or b[1] < 0.06 or b[2] > self.w - 0.06 or b[3] > self.d - 0.06:
                return False
            if any(b[0] < q[2] and b[2] > q[0] and b[1] < q[3] and b[3] > q[1] for q in self.busy):
                return False
            if self.solid is not None and self.solid(self.x0 + b[0], self.y0 + b[1], self.x0 + b[2], self.y0 + b[3]):
                return False
            self.busy.append(b)
        self.items.append((kind, round(self.x0 + x, 3), round(self.y0 + y, 3), a, z))
        return True

    def length(self, wall):
        return self.w if wall in "ns" else self.d

    def spot(self, wall, along, off):
        return {"n": (along, self.d - off, 0), "s": (self.w - along, off, 180), "e": (self.w - off, self.d - along, 270), "w": (off, along, 90)}[wall]

    def on(self, wall, kind, along, gap=0.08, z=0.0, force=False):
        """With its back to a wall."""
        return self.put(kind, *self.spot(wall, along, KIT[kind][1] / 2 + gap), z=z, force=force)

    def line(self, wall, kind, step=None, a=0.0, b=0.0, most=99):
        step = step or KIT[kind][0] + 0.06
        L, n = self.length(wall) - a - b, 0
        k = int((L - KIT[kind][0] - 0.2) // step) + 1
        for i in range(max(0, k)):
            if n < most:
                n += self.on(wall, kind, a + (L - (k - 1) * step) / 2 + i * step)
        return n

    def grid(self, kind, sx, sy, face="n", a=0.4, front=0.4, back=0.4, side=None):
        """Rows that look to the wall 'face'."""
        turn = dict(n=180, s=0, e=90, w=270)[face]
        W, D = (self.w, self.d) if face in "ns" else (self.d, self.w)
        w, d = KIT[kind]
        nx, ny = int((W - 2 * a - w) // sx) + 1, int((D - front - back - d) // sy) + 1
        n = 0
        for j in range(ny):
            for i in range(nx):
                u, v = W / 2 + (i - (nx - 1) / 2) * sx, front + d / 2 + j * sy
                x, y = {"n": (u, self.d - v), "s": (u, v), "e": (self.w - v, u), "w": (v, u)}[face]
                n += self.put(kind, x, y, turn)
        return n


def furnish(r, ds, solid, H):
    q, u = Room(r, ds, solid), r["use"]
    side = [w for w in "nesw" if w not in q.doors and w != q.far] or [q.far]
    long_ = max("nesw", key=lambda w: (w not in q.doors) * 100 + q.length(w))
    if u in ("class", "lab"):
        face = max("nesw", key=lambda w: (w not in q.doors) * 100 - q.length(w))
        q.on(face, "board", q.length(face) / 2, 0.02, 1.0, True)
        q.on(face, "teacher_desk", q.length(face) * 0.24, 0.9)
        if u == "class":
            q.grid("bench_desk", 1.95, 1.2, face, 0.5, 2.4, 0.5)
        else:
            q.grid("pc_desk", 1.35, 1.75, face, 0.6, 2.4, 0.5)
    elif u == "office":
        x, y, a = q.spot(q.far, q.length(q.far) / 2, 1.7)
        q.put("desk", x, y, a + 180)
        x, y, a = q.spot(q.far, q.length(q.far) / 2, 0.85)
        q.put("office_chair", x, y, a)
        for k in (-0.45, 0.45):
            x, y, a = q.spot(q.far, q.length(q.far) / 2 + k, 2.6)
            q.put("chair", x, y, a + 180)
        q.line(side[0], "cabinet", most=3)
        q.on(side[-1], "sofa", q.length(side[-1]) / 2)
    elif u == "open_office":
        q.line(long_, "cabinet", most=5)
        q.grid("pc_desk", 1.9, 1.95, q.far, 0.7, 0.9, 0.5)
    elif u == "meeting":
        q.on(q.far, "screen", q.length(q.far) / 2, 0.02, 1.2, True)
        q.grid("table8", 3.5, 3.0, q.far, 0.5, 0.7, 0.5)
    elif u == "library":
        q.line(q.far, "books", most=20)
        for w in side:
            q.line(w, "books", 1.86, 0.6, 0.6)
        q.grid("table4", 2.7, 2.7, q.far, 1.0, 1.3, 1.0)
    elif u == "canteen":
        q.line(q.far, "counter", 2.02, most=3)
        q.grid("table4", 2.4, 2.5, q.far, 0.6, 1.7, 0.6)
    elif u == "kitchen":
        q.line(q.far, "counter", 2.02)
        q.line(side[0], "counter", 2.02, 0.9)
        q.line(side[-1], "shelf", 1.05, 0.9)
    elif u in ("wait", "wait_desk", "lobby"):
        big = q.w * q.d > 400                                                 # the open court of UIU
        if big:
            if q.d > 15:
                for x in (12.0, 30.0):
                    q.put("reception", x, 14.5, 0)
                    q.put("office_chair", x, 15.3, 0)
                q.grid("seats", 3.4, 1.7, "s", 3.0, 3.0, 9.5)
            else:
                q.grid("table4", 4.2, 3.4, "n", 2.0, 1.5, 1.5)
        else:
            if u != "wait" and q.w < 15 and not q.name.startswith("Court"):
                q.on(side[0], "reception", q.length(side[0]) / 2, 0.75)
                x, y, a = q.spot(side[0], q.length(side[0]) / 2, 0.42)
                q.put("office_chair", x, y, a)
            if q.w > 15 or q.name.startswith("Court"):
                pass
            elif u == "lobby":
                q.line(side[-1], "seats", 2.3, 0.2, 0.2, most=2)
            else:
                q.grid("seats", 2.7, 1.5, q.far, 0.5, 0.9, 0.7)
        if u != "lobby" or q.w < 15:
            q.on(q.far, "plant", 0.4)
            q.on(q.far, "plant", q.length(q.far) - 0.4)
    elif u in ("ward", "icu", "emergency"):
        k = "bed" if u == "ward" else "icu_bed"
        a, b = ("w", "e") if q.d >= q.w else ("n", "s")
        for w in (a, b) if u == "ward" or min(q.w, q.d) > 5.6 else (b,):         # one row in a narrow room, so that a bed can pass
            q.line(w, k, 1.95 if u == "ward" else 2.5, 0.3, 0.3)
        q.on(q.far, "desk", q.length(q.far) / 2)
    elif u == "cabin":
        q.on(side[0], "icu_bed", q.length(side[0]) * 0.35)
        q.on(side[-1], "sofa", q.length(side[-1]) / 2)
        q.on(q.far, "table4", q.length(q.far) / 2, 0.3)
        q.on(q.far, "cabinet", 0.7)
    elif u == "nurses":
        q.on(q.far, "reception", q.length(q.far) / 2, 1.2)
        q.line(side[0], "cabinet")
        q.line(side[-1], "locker", most=4)
    elif u == "ot":
        q.put("op_table", q.w / 2, q.d / 2)
        for x, y in ((-1.5, 0.4), (1.5, 0.6), (-1.5, -0.8)):
            q.put("trolley", q.w / 2 + x, q.d / 2 + y, 90)
        q.line(q.far, "cabinet", most=6)
        q.line(side[0], "basin", 0.8, most=2)
    elif u == "xray":
        q.put("xray", q.w * 0.55, q.d * 0.55, 0)
        q.on(side[0], "pc_desk", 1.0)
        q.on(side[-1], "locker", 1.2)
    elif u == "medlab":
        q.line(q.far, "counter", 2.02)
        q.line(side[0], "counter", 2.02, 1.0)
        q.on(side[-1], "fridge", 1.5)
        q.on(side[-1], "seats", q.length(side[-1]) - 1.6)
    elif u == "consult":
        q.on(side[0], "exam_bed", 0.8 if q.length(side[0]) < 5 else 1.2)
        x, y, a = q.spot(q.far, q.length(q.far) / 2, 1.6)
        q.put("desk", x, y, a + 180)
        x, y, a = q.spot(q.far, q.length(q.far) / 2, 0.8)
        q.put("office_chair", x, y, a)
        x, y, a = q.spot(q.far, q.length(q.far) / 2, 2.45)
        q.put("chair", x, y, a + 180)
        q.on(side[-1], "cabinet", q.length(side[-1]) * 0.7)
        q.on(side[-1], "seats", q.length(side[-1]) * 0.4)
    elif u == "pharmacy":
        q.line(q.far, "shelf")
        q.line(side[0], "shelf", most=4)
        for i in range(int((q.length(q.far) - 1.2) // 2.02)):
            x, y, a = q.spot(q.far, 0.2 + 1.0 + i * 2.02, 1.9)
            q.put("counter", x, y, a + 180)
    elif u == "store":
        q.line(q.far, "shelf")
        if q.w * q.d > 45:
            q.grid("shelf", 1.02, 1.9, q.far, 1.3, 1.9, 0.8)
            q.line(side[0], "crates", 1.4)
        else:
            q.line(side[0], "shelf", 1.05, 0.5)
    elif u == "locker":
        q.line(q.far, "locker")
        q.line(side[0], "locker", None, 0.55)
        q.put("bunk_bench", q.w / 2, q.d / 2, 0 if q.w > q.d else 90)
    elif u == "barrack":
        a, b = ("n", "s") if q.w >= q.d else ("e", "w")
        for w in (a, b):
            q.line(w, "bunk", 1.75, 0.2, 0.2)
        q.line(q.far, "locker", most=3)
    elif u == "lockup":
        q.line(q.far, "bunk_bench", 1.9)
        q.on(side[0], "wc", KIT["wc"][0] / 2 + 0.1)
    elif u == "toilet":
        w = long_ if q.length(long_) > 3 else q.far
        q.line(w, "wc", 0.97, most=9)
        o = dict(n="s", s="n", e="w", w="e")[w]
        q.line(o, "basin", 0.75, 0.2, 0.2, most=5)
    elif u == "control":
        q.line(q.far, "radio_desk", 2.1)
        for i in range(2):
            q.on(q.far, "screen", q.length(q.far) / 2 + (i - 0.5) * 1.8, 0.02, 1.5, True)
        q.line(side[0], "cabinet", most=3)
        q.on(side[-1], "sofa", q.length(side[-1]) / 2)
    elif u == "server":
        q.grid("rack", 0.8, 2.2, q.far, 0.9, 1.0, 1.0)
        q.on(side[0], "pc_desk", 1.0)
    elif u == "prayer":
        q.grid("mat", 0.78, 1.35, "w" if "w" not in q.doors else "n", 0.3, 0.4, 0.8)      # Mecca is to the west of Dhaka; not turned exactly
    elif u == "gear":
        q.line(q.far, "gear_rack", 1.9)
        q.line(side[0], "gear_rack", 1.9)
    elif u == "hose":
        q.on(q.far if q.far != "s" else "n", "hose_rack", 1.4)
    elif u == "garage":
        for x in (13.2, 15.2, 20.6):
            q.on("n", "hose_rack", x)
        q.on("n", "gear_rack", 8.0)
        q.on("w", "locker", 1.2)
        q.on("w", "locker", 2.2)
        for x in (3.4, 7.6, 10.6, 12.4, 16.6, 19.0, 22.0):
            q.on("n", "gear_rack", q.w - x)
        for x in (1.4, 2.7):
            q.on("e", "crates", x)
    elif u == "shop":
        for j in range(3):
            for i in range(int((q.w - 10) // 2.42)):
                if i % 5 != 4:
                    q.put("gondola", 6.5 + i * 2.42, 5.6 + j * 2.3, 0)
        q.line("n", "fridge", 1.85)
        for i in range(7):
            q.put("checkout", q.w / 2 - 14 + i * 1.9 + (15.2 if i > 3 else 0), 2.2)
        q.line("w", "crates", 1.4)
    elif u == "corridor" and r.get("seats"):
        w = "w" if q.d > q.w else "s"
        q.line(w, "seats", 4.5)
    # lamps, fans, safety
    if u not in ("lift",):
        sx = 3.2 if u not in ("lobby", "garage", "shop", "store") else 4.2
        nx, ny = max(1, round(q.w / sx)), max(1, round(q.d / sx))
        for i in range(nx):
            for j in range(ny):
                q.items.append(("lamp", round(q.x0 + q.w * (i + 0.5) / nx, 3), round(q.y0 + q.d * (j + 0.5) / ny, 3), 0 if q.w >= q.d else 90, H - 0.05))
                if u in ("class", "barrack", "ward", "canteen", "prayer") and i < nx - 1 and H < 4:
                    q.items.append(("fan", round(q.x0 + q.w * (i + 1) / nx, 3), round(q.y0 + q.d * (j + 0.5) / ny, 3), 0, H - 0.02))
    return q


# ------------------------------------------------------------------ all together

def frames(d):
    """Where the axes of each building lie in the city: corner, direction of s, direction of t, size, floors [(z of the floor, height to the ceiling)]."""
    lm = {b["lm"]: [tuple(p) for p in b["pts"]] for b in d["buildings"] if b["lm"]}
    out = {}

    def front(k, choose, rev=True):
        p = lm[k]
        if rev and sum(a[0] * c[1] - c[0] * a[1] for a, c in zip(p, p[1:] + p[:1])) < 0:
            p = p[::-1]
        return p, choose(p)
    p, k = front("vatara_police", lambda p: max(range(4), key=lambda i: p[i][1] + p[(i + 1) % 4][1]), False)
    out["vatara_police"] = (p[k], p[(k + 1) % 4], p[(k + 2) % 4], [(0.10 + 3.35 * f if f == 0 else 3.35 * f, 3.35 - 0.2 - (0.1 if f == 0 else 0)) for f in range(3)])
    a, c = (-1572.22, -134.29), (-1544.65, -129.43)
    L = math.dist(a, c)
    out["baridhara_fire"] = (a, c, (c[0] - (c[1] - a[1]) / L * 13.4, c[1] + (c[0] - a[0]) / L * 13.4), [(0.08, 4.42), (4.7, 3.0), (7.9, 3.0)])
    p, k = front("madani_hospital", lambda p: min(range(4), key=lambda i: p[i][1] + p[(i + 1) % 4][1]))
    out["madani_hospital"] = (p[k], p[(k + 1) % 4], p[(k + 2) % 4], [(0.75, 2.35)] + [(3.3 * f, 3.1) for f in range(1, 6)])
    p, k = front("unimart", lambda p: max(range(4), key=lambda i: p[i][1] + p[(i + 1) % 4][1]))
    out["unimart"] = (p[k], p[(k + 1) % 4], p[(k + 2) % 4], [(0.12, 4.5)])
    return out


def plan(d):
    shell = np.load(os.path.join(HERE, "data", "uiu_shell.npz"))
    out = {}
    fr = frames(d)
    for k, f in dict(vatara_police=police, baridhara_fire=fire, madani_hospital=madani, unimart=unimart, uiu=uiu).items():
        if k == "uiu":
            floors, exits = f()
            m = d["models"]["uiu"]
            t = -math.radians(m["turn"])
            u, v, a, size, z = (math.cos(t), math.sin(t)), (-math.sin(t), math.cos(t)), (m["x"], m["y"]), None, [(m["z"] + (1.0 if i == 0 else 4.6 + 3.6 * (i - 1)), 3.25) for i in range(13)]
        else:
            a, b, c, z = fr[k]
            X, Y = math.dist(a, b), math.dist(b, c)
            u = ((b[0] - a[0]) / X, (b[1] - a[1]) / X)
            v, size = (-u[1], u[0]), (X, Y)
            floors, exits = f(X, Y)
        B = dict(origin=a, u=u, v=v, size=size, exits=[dict(name=e[0], s=round(e[1], 3), t=round(e[2], 3), width=e[3]) for e in exits], floors=[])
        if k == "uiu":
            B["base"] = m["z"]
        dropped = []
        for i, rooms in enumerate(floors):
            R, solid = [], None
            if k == "uiu":
                ok, wall = shell["floor"][i], shell["solid"][i]
                cut = lambda g, x0, y0, x1, y1: g[int((y0 + 55) * 5):int(math.ceil((y1 + 55) * 5)), int((x0 + 55) * 5):int(math.ceil((x1 + 55) * 5))]
                solid = lambda x0, y0, x1, y1: bool(cut(wall, x0, y0, x1, y1).any())
            for r in rooms:
                if k == "uiu" and cut(ok, *r[2:6]).mean() < 0.96:
                    dropped.append(f"floor {i}: {r[0]} ({cut(ok, *r[2:6]).mean():.2f})")
                    continue
                R.append(dict(name=r[0], use=r[1], rect=[round(x, 3) for x in r[2:6]], **({"stair": r[6:8]} if len(r) > 6 else {})))
                if k == "madani_hospital" and r[0] == "Corridor" and i in (1, 3):
                    R[-1]["seats"] = True
            D = doors(R)
            items = []
            for n, r in enumerate(R):
                ds = [e for e in D if n in e["rooms"]]
                if i == 0:                                                     # keep the outside doors free
                    x0, y0, x1, y1 = r["rect"]
                    for e in B["exits"]:
                        for ax, at, w in (("s", e["t"], e["s"]), ("t", e["s"], e["t"])):
                            for side in ((y0, y1) if ax == "s" else (x0, x1)):
                                if abs(at - side) < 0.5 and (x0 if ax == "s" else y0) < w < (x1 if ax == "s" else y1):
                                    ds = ds + [dict(axis=ax, at=side, mid=w, width=e["width"])]
                q = furnish(r, ds, solid, z[i][1])
                items += q.items
            for e in D:                                                        # signs and extinguishers at the stairs
                r = R[e["rooms"][0]]
                if r["use"] == "stairs":
                    o = R[e["rooms"][1]]["rect"]
                    sg = 1 if (o[0] + o[2] if e["axis"] == "t" else o[1] + o[3]) / 2 > e["at"] else -1
                    turn = (180 if sg > 0 else 0) if e["axis"] == "s" else (90 if sg > 0 else 270)
                    P = lambda along, off: (e["mid"] + along, e["at"] + sg * off) if e["axis"] == "s" else (e["at"] + sg * off, e["mid"] + along)
                    items.append(("exit_sign", *P(0, 0.12), turn, 2.25))
                    items.append(("extinguisher", *P(-e["width"] / 2 - 0.3, 0.18), turn, 0.9))
            B["floors"].append(dict(z=round(z[i][0], 3), height=z[i][1], rooms=R, doors=D, items=[[a_, round(b_, 3), round(c_, 3), d_, e_] for a_, b_, c_, d_, e_ in items]))
        B["left_out"] = dropped
        out[k] = B
    return out


COLOUR = dict(corridor="efe6d2", lobby="f3e3c3", stairs="9fb7c9", lift="7f8fa6", toilet="cfe6ea", garage="d9d9d9", shop="f6ead0", store="ddd5c8", lockup="d8b4b0", ward="cfe8d8", icu="bfe0ea", emergency="f2c4bd", ot="b9dcd3")


def draw(P):
    from PIL import Image, ImageDraw, ImageFont
    os.makedirs(os.path.join(HERE, "preview"), exist_ok=True)
    fn = lambda n: ImageFont.truetype(os.path.join(HERE, "assets", "fonts", "HindSiliguri-Bold-lat.ttf"), n)
    for k, B in P.items():
        S = 26 if k != "uiu" else 11
        show = range(len(B["floors"])) if k != "uiu" else (0, 1, 3, 12)
        x0, y0 = (0, 0) if k != "uiu" else (-37, -20)
        X, Y = B["size"] or (76, 60)
        W, H = int(X * S) + 40, int(Y * S) + 70
        n = min(3, len(show)) if k != "uiu" else 2
        im = Image.new("RGB", (W * n, H * math.ceil(len(show) / n)), "white")
        dr = ImageDraw.Draw(im)
        for q, i in enumerate(show):
            F, ox, oy = B["floors"][i], q % n * W + 20, q // n * H + 50
            T = lambda s, t: (ox + (s - x0) * S, oy + (Y - (t - y0)) * S)
            dr.text((ox, oy - 42), f"{k}   floor {i}   (estimated plan)", font=fn(22), fill="black")
            for r in F["rooms"]:
                a, b, c, d = r["rect"]
                dr.rectangle([*T(a, d), *T(c, b)], fill="#" + COLOUR.get(r["use"], "e4ecd8"), outline="#333333", width=2)
            for it, s, t, a, z in F["items"]:
                if it not in FLAT:
                    w, d = KIT[it][::-1] if a % 180 else KIT[it]
                    dr.rectangle([*T(s - w / 2, t + d / 2), *T(s + w / 2, t - d / 2)], outline="#8a7f70")
            for e in F["doors"]:
                h = e["width"] / 2
                p, r = ((e["mid"] - h, e["at"]), (e["mid"] + h, e["at"])) if e["axis"] == "s" else ((e["at"], e["mid"] - h), (e["at"], e["mid"] + h))
                dr.line([*T(*p), *T(*r)], fill="#e07b1a", width=5)
            for r in F["rooms"]:
                a, b, c, d = r["rect"]
                sz = 15 if k != "uiu" else 11
                words = r["name"].split()
                x, y = T((a + c) / 2, (b + d) / 2)
                lines, cur = [], ""
                for w in words:
                    if dr.textlength((cur + " " + w).strip(), font=fn(sz)) > (c - a) * S - 4 and cur:
                        lines.append(cur)
                        cur = w
                    else:
                        cur = (cur + " " + w).strip()
                lines.append(cur)
                for j, w in enumerate(lines):
                    dr.text((x, y + (j - (len(lines) - 1) / 2) * sz), w, font=fn(sz), fill="black", anchor="mm", stroke_width=2, stroke_fill="white")
            if i == 0:
                for e in B["exits"]:
                    x, y = T(e["s"], e["t"])
                    dr.ellipse([x - 8, y - 8, x + 8, y + 8], fill="#12a150")
        im.save(os.path.join(HERE, "preview", f"plan_{k}.png"))


if __name__ == "__main__":
    import gzip
    P = plan(json.load(gzip.open(os.path.join(HERE, "data", "city_layout.json.gz"), "rt", encoding="utf-8")))
    P = {"note": "Estimated plans. No real floor plan was available.", "buildings": P}
    json.dump(P, open(os.path.join(HERE, "data", "interiors.json"), "w"), separators=(",", ":"))
    draw(P["buildings"])
    for k, B in P["buildings"].items():
        print(k, "floors", len(B["floors"]), "rooms", sum(len(f["rooms"]) for f in B["floors"]), "doors", sum(len(f["doors"]) for f in B["floors"]), "things", sum(len(f["items"]) for f in B["floors"]), "left out", B["left_out"])
