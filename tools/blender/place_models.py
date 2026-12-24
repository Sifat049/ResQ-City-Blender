"""
Puts the converted buildings (outlines.json, made by export_models.py) into map.json.

    python tools/blender/place_models.py

OLD: since the Blender city is in the game, tools/blender/city/city_to_map.py does this. The script stops when it finds that map.

map.json is read by the Java server AND by the browser, so both use the same walls. For every building in SITES:
  - its outline becomes a normal building "b" of the map (collisions, doors, fires, minimap ...);
  - older, smaller outlines and trees that stand in the same place are taken out;
  - "sites" says where the 3D model stands.
The script can run again and again: it first puts back what it took out the last time ("was").
"""
import json
import math
import os

import numpy as np
import cv2

HERE = os.path.dirname(os.path.abspath(__file__))
MAP = os.path.join(HERE, "..", "..", "src", "main", "resources", "static", "data", "map.json")

# x, y: where the middle of the model stands (m); turn: degrees clockwise (0 = the front of the Blender file, +y, looks north);
# label: the name on the map; h: height of the main roof (m); top: height of the label;
# gate: a point in front of the main entrance, in Blender metres (the main door is the wall point nearest to it);
# asm: where people gather after an evacuation (m on the map); cut: a second label for the same building that is taken out
SITES = [
    dict(id="uiu", x=1040, y=-47, turn=259, floors=12, h=48, label="United International University", top=56, gate=(-3, 60), asm=(1005, 25)),
    dict(id="umch", x=664, y=-143, turn=262, floors=10, h=40, label="United Medical College Hospital (Madani Ave, Badda)", top=47, gate=(0, 32), asm=(650, -76)),
    dict(id="masjid", x=893.2, y=44.8, turn=186, floors=5, h=24, label="Masjid Al Mustafa", top=62, gate=(-40, 0), asm=(922, -6), cut="UIU Mosque"),
]


def world(s, pts):
    c, n = math.cos(math.radians(s["turn"])), math.sin(math.radians(s["turn"]))
    return [[round(s["x"] + x * c + y * n, 1), round(s["y"] - x * n + y * c, 1)] for x, y in pts]


def mask(pts, s, grow=0.0):
    """The outline as a picture (10 cm pixels) around the site; grow makes it wider."""
    q = np.array([[(x - s["x"] + 90) * 10, (y - s["y"] + 90) * 10] for x, y in pts]).round().astype(np.int32)
    im = np.zeros((1800, 1800), np.uint8)
    cv2.fillPoly(im, [q], 1)
    return cv2.dilate(im, np.ones((int(grow * 20) + 1,) * 2, np.uint8)) if grow else im


def undo(d):
    for s in reversed(d.pop("sites", [])):
        d["b"].pop(s["was"]["at"])
        for i, b in sorted(s["was"]["b"]):
            d["b"].insert(i, b)
        for i, t in sorted(s["was"]["trees"]):
            d["trees"].insert(i, t)
        for i, l in s["was"]["cut"]:
            d["l"].insert(i, l)
        for i, l in s["was"]["l"]:
            d["l"][i] = l


def main():
    d, shapes = json.load(open(MAP, encoding="utf-8")), json.load(open(os.path.join(HERE, "outlines.json")))
    if "city" in d:
        raise SystemExit("map.json holds the Blender city now: use tools/blender/city/city_to_map.py")
    undo(d)
    d["sites"], built = [], []
    for s in SITES:
        pts = world(s, shapes[s["id"]]["outline"])
        area = mask(pts, s, 0.8)
        near = lambda x, y: abs(x - s["x"]) < 89 and abs(y - s["y"]) < 89
        out = []
        for i, b in enumerate(d["b"]):
            p = [(b[k], b[k + 1]) for k in range(3, len(b) - 1, 2)]
            if any(near(*q) for q in p) and (mask(p, s) & area).any():
                out.append([i, b])
        trees = [[i, t] for i, t in enumerate(d["trees"]) if near(t[0], t[1]) and area[int((t[1] - s["y"] + 90) * 10), int((t[0] - s["x"] + 90) * 10)]]
        for i, _ in reversed(out):
            d["b"].pop(i)
        for i, _ in reversed(trees):
            d["trees"].pop(i)
        li = next(i for i, l in enumerate(d["l"]) if s["label"] in (l["en"], l["bn"]))
        ci = [i for i, l in enumerate(d["l"]) if s.get("cut") in (l["en"], l["bn"])]
        was = dict(cut=[[i, d["l"][i]] for i in ci], b=out, trees=trees, l=[[li, dict(d["l"][li])]], at=len(d["b"]))
        mid = np.mean(pts, 0)
        d["l"][li].update(x=round(float(mid[0]), 1), y=round(float(mid[1]), 1), h=s["top"], r=45, fl=s["floors"])
        for i in ci:
            d["l"].pop(i)
        built.append([s["floors"], 2, -1] + [v for p in pts for v in p])
        d["b"].append(built[-1])
        d["sites"].append(dict(id=s["id"], b=0, x=s["x"], y=s["y"], turn=s["turn"], h=s["h"], gate=world(s, [s["gate"]])[0], **({"asm": s["asm"]} if "asm" in s else {}), was=was))
        print(s["id"], "corners", len(pts), "removed buildings", [i for i, _ in out], "trees", len(trees))
    for s, b in zip(d["sites"], built):
        s["b"] = next(i for i, o in enumerate(d["b"]) if o is b)
    json.dump(d, open(MAP, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))


if __name__ == "__main__":
    main()
