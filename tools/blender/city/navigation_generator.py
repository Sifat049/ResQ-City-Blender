"""
Stage 4: how the rooms are connected, and the check that nobody is locked in.

    python navigation_generator.py   -> data/navigation.json and a report

1. A drawing of every floor with 10 cm squares: walls, furniture and (UIU) the columns of the model are closed. A person is a disc of 44 cm.
   Every room must be reachable on foot from a stair or from an exit.
2. A graph: points are doors, openings and stair landings; lines are straight ways inside one room. Shortest way from every room to an exit.
   Lifts are not used, because in a fire they are forbidden. The straight lines do not go around tables, so real ways are a little longer.
Stage 5 will build the walking surface for the simulation on top of this.
"""
import heapq
import json
import math
import os

import cv2
import numpy as np

from interior_plan import FLAT, HERE, KIT, LAND, WALL, WAY, edge

Q, BODY = 0.1, 0.22


def landing(r):
    """The part of a stair room where you can stand on the level of the floor."""
    a, b, c, d = r["rect"]
    ax, end = r["stair"]
    if ax == "s":
        return (a, b, a + LAND, d) if end == "lo" else (c - LAND, b, c, d)
    return (a, b, c, b + LAND) if end == "lo" else (a, d - LAND, c, d)


def grid(B, F, solid=None):
    R = np.array([r["rect"] for r in F["rooms"]])
    x0, y0, x1, y1 = R[:, 0].min() - 1, R[:, 1].min() - 1, R[:, 2].max() + 1, R[:, 3].max() + 1
    g = np.zeros((int((y1 - y0) / Q) + 1, int((x1 - x0) / Q) + 1), np.uint8)

    def fill(a, b, c, d, v, hard=False):
        r = (lambda z: int(math.floor(z))) if hard else round
        k = (lambda z: int(math.ceil(z))) if hard else round
        g[max(0, r((b - y0) / Q)):max(0, k((d - y0) / Q)), max(0, r((a - x0) / Q)):max(0, k((c - x0) / Q))] = v
    h = WALL / 2
    for r in F["rooms"]:
        if r["use"] != "lift":
            a, b, c, d = landing(r) if r["use"] == "stairs" else r["rect"]
            fill(a + h, b + h, c - h, d - h, 1)
    ways = [r["rect"] for r in F["rooms"] if r["use"] in WAY]
    for i, p in enumerate(ways):                                               # corridors run into each other without a door
        for q in ways[i + 1:]:
            e = edge(p, q)
            if e:
                fill(*((e[2] + h, e[1] - 0.15, e[3] - h, e[1] + 0.15) if e[0] == "s" else (e[1] - 0.15, e[2] + h, e[1] + 0.15, e[3] - h)), 1)
    for e in F["doors"]:
        w = e["width"] / 2
        if F["rooms"][e["rooms"][0]]["use"] != "lift":
            fill(*((e["mid"] - w, e["at"] - 0.15, e["mid"] + w, e["at"] + 0.15) if e["axis"] == "s" else (e["at"] - 0.15, e["mid"] - w, e["at"] + 0.15, e["mid"] + w)), 1)
    for k, s, t, a, z in F["items"]:
        if k not in FLAT:
            w, d = KIT[k][::-1] if a % 180 else KIT[k]
            fill(s - w / 2, t - d / 2, s + w / 2, t + d / 2, 0)
    if solid is not None:
        for j, i in zip(*np.nonzero(solid)):
            fill(i / 5 - 55, j / 5 - 55, i / 5 - 54.8, j / 5 - 54.8, 0)
    n = int(BODY / Q)
    body = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * n + 1, 2 * n + 1))
    return cv2.erode(g, body, borderValue=0), x0, y0


def check_floor(B, F, first, solid=None):
    g, x0, y0 = grid(B, F, solid)
    n, lab = cv2.connectedComponents(g, connectivity=4)
    box = lambda a, b, c, d: lab[max(0, int((b - y0) / Q)):int((d - y0) / Q) + 1, max(0, int((a - x0) / Q)):int((c - x0) / Q) + 1]
    start = set()
    for r in F["rooms"]:
        if r["use"] == "stairs":
            start |= {(r["name"], k) for k in np.unique(box(*landing(r))) if k}
    if first:
        for e in B["exits"]:
            start |= {(e["name"], k) for k in np.unique(box(e["s"] - 0.6, e["t"] - 0.9, e["s"] + 0.6, e["t"] + 0.9)) if k}
    by = {}
    for name, k in start:
        by.setdefault(k, set()).add(name)
    bad, few, closed = [], [], []
    for r in F["rooms"]:
        if r["use"] in ("lift", "stairs"):
            continue
        q = box(*r["rect"])
        k, c = np.unique(q[q > 0], return_counts=True)
        if not len(k) or k[c.argmax()] not in by:
            bad.append(r["name"])
            continue
        if len(by[k[c.argmax()]]) < 2:
            few.append(r["name"])
        if c.max() / c.sum() < 0.9:
            closed.append((r["name"], round(1 - float(c.max() / c.sum()), 2)))
    return bad, few, closed


def graph(B):
    P, E, room_pts = [], [], {}

    def point(kind, f, s, t, name):
        P.append(dict(kind=kind, floor=f, s=round(s, 2), t=round(t, 2), name=name))
        return len(P) - 1
    land = {}
    for f, F in enumerate(B["floors"]):
        for n, r in enumerate(F["rooms"]):
            if r["use"] == "stairs":
                a, b, c, d = landing(r)
                k = point("stairs", f, (a + c) / 2, (b + d) / 2, r["name"])
                room_pts.setdefault((f, n), []).append(k)
                if (f - 1, r["name"]) in land:
                    a, b, c, d = r["rect"]
                    L = (c - a if r["stair"][0] == "s" else d - b) - LAND - 1.1
                    h = B["floors"][f]["z"] - B["floors"][f - 1]["z"]
                    E.append((land[f - 1, r["name"]], k, round(2 * math.hypot(L, h / 2) + 2.5, 2), "stairs"))
                land[f, r["name"]] = k
        for e in F["doors"]:
            i, j = e["rooms"]
            if F["rooms"][i]["use"] == "lift":
                continue
            k = point("door", f, *((e["mid"], e["at"]) if e["axis"] == "s" else (e["at"], e["mid"])), F["rooms"][i]["name"])
            room_pts.setdefault((f, i), []).append(k)
            room_pts.setdefault((f, j), []).append(k)
        W = [n for n, r in enumerate(F["rooms"]) if r["use"] in WAY]
        for x, i in enumerate(W):
            for j in W[x + 1:]:
                e = edge(F["rooms"][i]["rect"], F["rooms"][j]["rect"])
                if e:
                    many = max(1, int((e[3] - e[2]) // 4))
                    for q in range(many):
                        m = e[2] + (e[3] - e[2]) * (q + 0.5) / many
                        k = point("opening", f, *((m, e[1]) if e[0] == "s" else (e[1], m)), "")
                        room_pts.setdefault((f, i), []).append(k)
                        room_pts.setdefault((f, j), []).append(k)
        if f == 0:
            for e in B["exits"]:
                k = point("exit", 0, e["s"], e["t"], e["name"])
                n = min(range(len(F["rooms"])), key=lambda n: (math.hypot(max(F["rooms"][n]["rect"][0] - e["s"], 0, e["s"] - F["rooms"][n]["rect"][2]), max(F["rooms"][n]["rect"][1] - e["t"], 0, e["t"] - F["rooms"][n]["rect"][3])), F["rooms"][n]["use"] not in WAY))
                room_pts.setdefault((0, n), []).append(k)
    for (f, n), ks in room_pts.items():
        for i, a in enumerate(ks):
            for b in ks[i + 1:]:
                E.append((a, b, round(math.dist((P[a]["s"], P[a]["t"]), (P[b]["s"], P[b]["t"])), 2), "walk"))
    near = [[] for _ in P]
    for a, b, L, _ in E:
        near[a].append((b, L))
        near[b].append((a, L))
    D = [math.inf] * len(P)
    h = [(0.0, k) for k, p in enumerate(P) if p["kind"] == "exit"]
    for _, k in h:
        D[k] = 0.0
    while h:
        d, k = heapq.heappop(h)
        if d <= D[k]:
            for j, L in near[k]:
                if d + L < D[j] - 1e-9:
                    D[j] = d + L
                    heapq.heappush(h, (D[j], j))
    way = {}
    for f, F in enumerate(B["floors"]):
        for n, r in enumerate(F["rooms"]):
            if r["use"] not in ("lift", "stairs"):
                a, b, c, d = r["rect"]
                way[f, n] = min((D[k] + max(math.dist((P[k]["s"], P[k]["t"]), q) for q in ((a, b), (c, b), (a, d), (c, d))) for k in room_pts.get((f, n), [])), default=math.inf)
    return P, E, D, way


def main():
    data = json.load(open(os.path.join(HERE, "data", "interiors.json")))["buildings"]
    shell = np.load(os.path.join(HERE, "data", "uiu_shell.npz"))["solid"]
    out, rep, ok = {}, {}, True
    for k, B in data.items():
        bad, few, closed = [], [], []
        for f, F in enumerate(B["floors"]):
            x, y, z = check_floor(B, F, f == 0, shell[f] if k == "uiu" else None)
            bad += [f"floor {f}: {n}" for n in x]
            few += [f"floor {f}: {n}" for n in y]
            closed += [f"floor {f}: {n} {q}" for n, q in z]
        P, E, D, way = graph(B)
        inf = [f"floor {f}: {B['floors'][f]['rooms'][n]['name']}" for (f, n), L in way.items() if L == math.inf]
        (f, n), L = max(way.items(), key=lambda q: q[1])
        rep[k] = dict(floors=len(B["floors"]), rooms=len(way), doors=sum(len(q["doors"]) for q in B["floors"]), stairs=len({r["name"] for q in B["floors"] for r in q["rooms"] if r["use"] == "stairs"}), exits=len(B["exits"]),
                      rooms_not_reachable_on_foot=bad, rooms_without_way_in_graph=inf, rooms_with_only_one_stair_or_exit=few, rooms_with_a_closed_corner=closed, longest_way_out_m=round(L, 1), longest_way_starts_in=f"floor {f}: {B['floors'][f]['rooms'][n]['name']}")
        ok = ok and not bad and not inf
        out[k] = dict(points=P, lines=E, metres_to_exit=[round(x, 2) if x < math.inf else None for x in D])
    json.dump(out, open(os.path.join(HERE, "data", "navigation.json"), "w"), separators=(",", ":"))
    return rep, ok


if __name__ == "__main__":
    r, ok = main()
    print(json.dumps(r, indent=1))
    print("CHECKS:", "all ok" if ok else "BAD")
