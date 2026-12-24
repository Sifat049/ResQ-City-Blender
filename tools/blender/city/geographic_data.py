"""
Stage 1, step 1: reads the OpenStreetMap file and writes data/city_geo.json. Needs only Python 3.10+, no Blender.

    python geographic_data.py

What it does:
  - cuts everything to the project boundary (BOUNDS);
  - turns latitude / longitude into metres with the SAME formula and the same middle point as the game (map.json);
  - keeps the OSM id of every road and building, so each one can be checked on openstreetmap.org;
  - says where every width and height comes from ("osm" or "estimated"). Nothing is hidden;
  - joins data/landmarks.json (the places that we checked by hand);
  - checks if the road network is connected and how far it is from Notun Bazar to UIU.
"""
import collections
import gzip
import heapq
import json
import math
import os
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
OSM_FILE = os.path.join(DATA, "notunbazar_uiu_2026-12-07.osm.gz")
LANDMARKS_FILE = os.path.join(DATA, "landmarks.json")
OUT_FILE = os.path.join(DATA, "city_geo.json")

# ---------------------------------------------------------------- the project boundary and the coordinates

BOUNDS = dict(south=23.79489, west=90.42169, north=23.80353, east=90.45716)
LAT0 = (BOUNDS["south"] + BOUNDS["north"]) / 2
LON0 = (BOUNDS["west"] + BOUNDS["east"]) / 2
M_PER_LAT = 110540.0                                      # the numbers of the game's map.json
M_PER_LON = 111320.0 * math.cos(math.radians(LAT0))


def to_metres(lat, lon):
    """x = east, y = north, (0, 0) = the middle of the boundary."""
    return (lon - LON0) * M_PER_LON, (lat - LAT0) * M_PER_LAT


def to_latlon(x, y):
    return LAT0 + y / M_PER_LAT, LON0 + x / M_PER_LON


X1, Y1 = to_metres(BOUNDS["north"], BOUNDS["east"])
X0, Y0 = -X1, -Y1

# ---------------------------------------------------------------- estimates (used only where OSM has no value)

# Width in metres of one line in OSM. The same estimates as in the game. A dual carriageway has two lines.
ROAD_WIDTH = dict(primary=10.7, primary_link=8.0, secondary=7.4, secondary_link=7.0, tertiary=9.0, unclassified=6.5,
                  residential=6.5, living_street=5.5, service=4.5, pedestrian=4.0, footway=2.0, path=1.5, steps=2.0)
DRIVABLE = {"primary", "primary_link", "secondary", "secondary_link", "tertiary", "unclassified", "residential",
            "living_street", "service"}
FLOOR_HEIGHT = 3.0                                        # metres per floor, an estimate
POINT_TAGS = {"highway": {"traffic_signals", "bus_stop", "crossing", "street_lamp"}, "natural": {"tree"},
              "power": {"tower"}, "barrier": {"gate", "sliding_gate"}, "railway": {"construction"}}
AREA_TAGS = ("landuse", "leisure", "natural", "water", "amenity")

# ---------------------------------------------------------------- reading the OSM file


def read_osm(path=OSM_FILE):
    root = ET.parse(gzip.open(path) if path.endswith(".gz") else path).getroot()
    tags = lambda e: {t.get("k"): t.get("v") for t in e.findall("tag")}
    nodes, node_tags, ways, rels = {}, {}, {}, {}
    for e in root:
        i = int(e.get("id", 0))
        if e.tag == "node":
            nodes[i] = to_metres(float(e.get("lat")), float(e.get("lon")))
            t = tags(e)
            if t:
                node_tags[i] = t
        elif e.tag == "way":
            ways[i] = (tags(e), [int(n.get("ref")) for n in e.findall("nd")])
        elif e.tag == "relation":
            rels[i] = (tags(e), [(m.get("type"), int(m.get("ref")), m.get("role")) for m in e.findall("member")])
    return nodes, node_tags, ways, rels


def names(t):
    """(English or main name, Bangla name)"""
    n = t.get("name", "")
    bangla = any("\u0980" <= c <= "\u09ff" for c in n)
    return t.get("name:en") or ("" if bangla else n), t.get("name:bn") or (n if bangla else "")


# ---------------------------------------------------------------- small geometry helpers


def centroid(p):
    a = cx = cy = 0.0
    for (x1, y1), (x2, y2) in zip(p, p[1:] + p[:1]):
        k = x1 * y2 - x2 * y1
        a, cx, cy = a + k, cx + (x1 + x2) * k, cy + (y1 + y2) * k
    if abs(a) < 1e-6:
        return sum(q[0] for q in p) / len(p), sum(q[1] for q in p) / len(p), 0.0
    return cx / (3 * a), cy / (3 * a), abs(a) / 2


def inside(x, y):
    return X0 <= x <= X1 and Y0 <= y <= Y1


def cut_segment(a, b):
    """The part of the line a-b inside the boundary (Liang-Barsky), or None."""
    t0, t1, dx, dy = 0.0, 1.0, b[0] - a[0], b[1] - a[1]
    for p, q in ((-dx, a[0] - X0), (dx, X1 - a[0]), (-dy, a[1] - Y0), (dy, Y1 - a[1])):
        if p == 0:
            if q < 0:
                return None
        else:
            r = q / p
            if p < 0:
                t0 = max(t0, r)
            else:
                t1 = min(t1, r)
    if t0 >= t1:
        return None
    at = lambda t: (a[0] + t * dx, a[1] + t * dy)
    return at(t0), at(t1)


def cut_line(refs, nodes):
    """Cuts a road at the boundary. Gives pieces: a list of (node id or 0 for a cut end, x, y)."""
    out, cur = [], []
    for i, j in zip(refs, refs[1:]):
        s = cut_segment(nodes[i], nodes[j])
        if s is None:
            if cur:
                out.append(cur)
            cur = []
            continue
        a = (i if s[0] == nodes[i] else 0, *s[0])
        b = (j if math.dist(s[1], nodes[j]) < 1e-6 else 0, *s[1])
        if cur and cur[-1][0] == i != 0:
            cur.append(b)
        else:
            if cur:
                out.append(cur)
            cur = [a, b]
        if b[0] == 0:
            out.append(cur)
            cur = []
    if cur:
        out.append(cur)
    return out


def ring(members, ways):
    """Joins the outer lines of a multipolygon to closed rings."""
    parts = [list(ways[r][1]) for k, r, role in members if k == "way" and r in ways and role in ("outer", "")]
    rings = []
    while parts:
        cur = parts.pop()
        grown = True
        while cur[0] != cur[-1] and grown:
            grown = False
            for p in parts:
                if cur[-1] in (p[0], p[-1]):
                    cur += p[1:] if p[0] == cur[-1] else p[-2::-1]
                    parts.remove(p)
                    grown = True
                    break
        if cur[0] == cur[-1] and len(cur) > 3:
            rings.append(cur)
    return rings


def number(v):
    try:
        return float(str(v).split()[0].replace("m", ""))
    except (TypeError, ValueError, IndexError):
        return None


# ---------------------------------------------------------------- the parts of the city


def make_roads(nodes, ways):
    roads = []
    for i, (t, refs) in ways.items():
        cls = t.get("highway")
        if cls not in ROAD_WIDTH or t.get("area") == "yes":
            continue
        refs = [r for r in refs if r in nodes]
        w = number(t.get("width"))
        en, bn = names(t)
        for piece in cut_line(refs, nodes):
            roads.append(dict(
                osm=i, cls=cls, name=en, name_bn=bn, width=w or ROAD_WIDTH[cls], width_from="osm" if w else "estimated",
                lanes=number(t.get("lanes")), oneway={"yes": 1, "-1": -1}.get(t.get("oneway"), 0),
                bridge=t.get("bridge") == "yes", layer=int(number(t.get("layer")) or 0), surface=t.get("surface", ""),
                drivable=cls in DRIVABLE and t.get("motor_vehicle") != "no",
                nodes=[p[0] for p in piece], pts=[[round(p[1], 2), round(p[2], 2)] for p in piece]))
    return roads


def make_buildings(nodes, ways, rels):
    shapes = [("w", i, t, refs) for i, (t, refs) in ways.items() if "building" in t]
    shapes += [("r", i, t, k) for i, (t, m) in rels.items() if "building" in t for k in ring(m, ways)]
    out, broken = [], 0
    for kind, i, t, refs in shapes:
        p = [nodes[r] for r in refs if r in nodes]
        if len(p) > 1 and p[0] == p[-1]:
            p.pop()
        if len(p) < 3:
            broken += 1
            continue
        x, y, area = centroid(p)
        if not inside(x, y):
            continue
        floors, h = number(t.get("building:levels")), number(t.get("height"))
        en, bn = names(t)
        use = next((f"{k}={t[k]}" for k in ("amenity", "healthcare", "office", "shop", "historic") if k in t), "")
        out.append(dict(osm=kind + str(i), type=t["building"], use=use, name=en, name_bn=bn, floors=floors,
                        height=h or (floors * FLOOR_HEIGHT if floors else None),
                        height_from="osm:height" if h else "osm:floors x 3 m" if floors else "unknown",
                        area=round(area, 1), x=round(x, 2), y=round(y, 2), pts=[[round(a, 2), round(b, 2)] for a, b in p]))
    return out, broken


def make_areas(nodes, ways):
    out = []
    for i, (t, refs) in ways.items():
        k = next((k for k in AREA_TAGS if k in t), None)
        if not k or "building" in t or "highway" in t or refs[0] != refs[-1] or len(refs) < 4:
            continue
        p = [nodes[r] for r in refs[:-1] if r in nodes]
        if len(p) > 2 and any(inside(*q) for q in p):
            out.append(dict(osm=i, kind=f"{k}={t[k]}", name=names(t)[0], pts=[[round(a, 2), round(b, 2)] for a, b in p]))
    return out


def make_points(nodes, node_tags):
    out = []
    for i, t in node_tags.items():
        for k, vals in POINT_TAGS.items():
            if t.get(k) in vals and inside(*nodes[i]):
                out.append(dict(osm=i, kind=f"{k}={t[k]}", name=names(t)[0], x=round(nodes[i][0], 2), y=round(nodes[i][1], 2)))
    return out


def make_junctions(roads):
    arms, where = collections.Counter(), {}
    for r in roads:
        if r["drivable"]:
            for k, (n, p) in enumerate(zip(r["nodes"], r["pts"])):
                if n:
                    arms[n] += 1 if k in (0, len(r["nodes"]) - 1) else 2
                    where[n] = p
    return [dict(node=n, x=where[n][0], y=where[n][1], arms=a) for n, a in arms.items() if a >= 3]


def make_landmarks(buildings, nodes, ways):
    """landmarks.json holds the names, the sources and the status. The place comes from OSM when 'osm' is given."""
    by_id = {b["osm"]: b for b in buildings}
    out = []
    for m in json.load(open(LANDMARKS_FILE, encoding="utf-8"))["landmarks"]:
        m = dict(m)
        if "at" in m:
            m["x"], m["y"] = (round(v, 1) for v in to_metres(*m.pop("at")))
            m["place_from"] = "satellite picture, by eye"
            if m["osm"] in by_id:                          # the name is on the wrong building: take it away there
                by_id[m["osm"]].update(name="", name_bn="", use="", type="yes", note="OSM calls it " + m["name"] + ", which is wrong")
        elif m["osm"][0] == "n":
            m["x"], m["y"] = (round(v, 1) for v in nodes[int(m["osm"][1:])])
            m["place_from"] = "osm point"
        elif m["osm"] in by_id:
            b = by_id[m["osm"]]
            m["x"], m["y"], m["place_from"] = round(b["x"], 1), round(b["y"], 1), "osm building outline"
        else:
            x, y, _ = centroid([nodes[r] for r in ways[int(m["osm"][1:])][1][:-1] if r in nodes])
            m["x"], m["y"], m["place_from"] = round(x, 1), round(y, 1), "osm area"
        lat, lon = to_latlon(m["x"], m["y"])
        m["lat"], m["lon"] = round(lat, 6), round(lon, 6)
        out.append(m)
    return out


# ---------------------------------------------------------------- is the road network usable?


def road_graph(roads, wrong_way=False):
    g = collections.defaultdict(list)
    for r in roads:
        if not r["drivable"]:
            continue
        keys = [n or ("cut", *p) for n, p in zip(r["nodes"], r["pts"])]
        for a, b, p, q in zip(keys, keys[1:], r["pts"], r["pts"][1:]):
            d = math.dist(p, q)
            if r["oneway"] >= 0 or wrong_way:
                g[a].append((b, d))
            if r["oneway"] <= 0 or wrong_way:
                g[b].append((a, d))
            g.setdefault(a, []), g.setdefault(b, [])
    return g


def places_of(roads):
    return {n or ("cut", *p): p for r in roads if r["drivable"] for n, p in zip(r["nodes"], r["pts"])}


def islands(g):
    """Groups of road points that are connected, the biggest first (g must allow both directions)."""
    left, out = set(g), []
    while left:
        todo, seen = [left.pop()], set()
        while todo:
            n = todo.pop()
            seen.add(n)
            new = [m for m, _ in g[n] if m in left]
            left.difference_update(new)
            todo += new
        out.append(seen)
    return sorted(out, key=len, reverse=True)


def shortest(g, where, a, b, allowed):
    near = lambda p: min(allowed, key=lambda n: math.dist(where[n], p))
    s, e = near(a), near(b)
    best, back, todo = {s: 0.0}, {}, [(0.0, str(s), s)]
    while todo:
        d, _, n = heapq.heappop(todo)
        if n == e:
            path = [n]
            while path[-1] in back:
                path.append(back[path[-1]])
            return d, [list(where[k]) for k in reversed(path)]
        if d > best[n]:
            continue
        for m, w in g[n]:
            if d + w < best.get(m, 1e18):
                best[m], back[m] = d + w, n
                heapq.heappush(todo, (d + w, str(m), m))
    return None, []


# ---------------------------------------------------------------- everything together


def build():
    nodes, node_tags, ways, rels = read_osm()
    roads = make_roads(nodes, ways)
    buildings, broken = make_buildings(nodes, ways, rels)
    landmarks = make_landmarks(buildings, nodes, ways)
    lm = {m["id"]: (m["x"], m["y"]) for m in landmarks}

    where, isl = places_of(roads), islands(road_graph(roads, wrong_way=True))
    g, free = road_graph(roads), road_graph(roads, wrong_way=True)
    routes = {}
    for key, a, b in (("notun_bazar_to_uiu", "notun_bazar", "uiu"), ("uiu_to_notun_bazar", "uiu", "notun_bazar"),
                      ("fire_station_to_uiu", "baridhara_fire", "uiu"),
                      ("police_to_uiu", "vatara_police", "uiu"), ("umch_to_uiu", "umch", "uiu")):
        d, path = shortest(g, where, lm[a], lm[b], isl[0])
        short, _ = shortest(free, where, lm[a], lm[b], isl[0])
        routes[key] = dict(metres=None if d is None else round(d), metres_if_oneway_is_ignored=round(short), pts=path)

    length = collections.Counter()
    for r in roads:
        length[r["cls"]] += sum(math.dist(p, q) for p, q in zip(r["pts"], r["pts"][1:]))
    return dict(
        meta=dict(
            source="OpenStreetMap, file of 2026-12-07", licence="(c) OpenStreetMap contributors, ODbL 1.0",
            bounds=BOUNDS, origin=dict(lat=LAT0, lon=LON0), size_m=[round(2 * X1, 1), round(2 * Y1, 1)],
            m_per_degree=[M_PER_LAT, M_PER_LON], axes="x = east, y = north, metres"),
        summary=dict(
            road_pieces=len(roads), road_km={k: round(v / 1000, 2) for k, v in length.most_common()},
            road_width_from_osm=len({r["osm"] for r in roads if r["width_from"] == "osm"}),
            buildings=len(buildings), buildings_broken=broken,
            buildings_with_floors_or_height=sum(b["height"] is not None for b in buildings),
            buildings_with_name=sum(bool(b["name"] or b["name_bn"]) for b in buildings),
            junctions=0, road_groups=len(isl), road_points_in_main_group=[len(isl[0]), sum(map(len, isl))],
            points=0, landmarks=dict(collections.Counter(m["status"] for m in landmarks))),
        roads=roads, buildings=buildings, junctions=make_junctions(roads), areas=make_areas(nodes, ways),
        points=make_points(nodes, node_tags), landmarks=landmarks, routes=routes)


def main():
    d = build()
    d["summary"].update(junctions=len(d["junctions"]), points=dict(collections.Counter(p["kind"] for p in d["points"])))
    with open(OUT_FILE, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, separators=(",", ":"))
    print("boundary  %.0f x %.0f m" % tuple(d["meta"]["size_m"]))
    for k, v in d["summary"].items():
        print(f"{k:34}{v}")
    for k, v in d["routes"].items():
        print(f"route {k:28}{v['metres']} m, without the one-way rule {v['metres_if_oneway_is_ignored']} m")
    for m in d["landmarks"]:
        print(f"  {m['status']:10} {m['name'][:44]:44} {m['lat']:.6f}, {m['lon']:.6f}  x {m['x']:8.1f}  y {m['y']:7.1f}  ({m['place_from']})")
    print("written:", os.path.relpath(OUT_FILE, HERE), round(os.path.getsize(OUT_FILE) / 1e6, 2), "MB")


if __name__ == "__main__":
    main()
