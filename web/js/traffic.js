// All vehicles: the ones that drive by themselves, the parked ones and yours. We drive on the left.
import * as T from '../lib/three.bundle.js';
import { camera, quality, scene } from './scene.js';
import { DATA, LIVE, each, loose, model } from './city.js';
import { car as paint, blob } from './materials.js';
import { day, spark } from './day.js';

const rnd = (a, b) => a + Math.random() * (b - a), pick = l => l[Math.floor(Math.random() * l.length)], clamp = (v, a, b) => Math.max(a, Math.min(b, v));
/** kind: name on the screen, fastest speed on its own (m/s), how fast it gets faster, how much it can turn its wheels. */
export const KINDS = {
  sedan: { name: 'Car', top: 30, power: 5.2, steer: 0.60 }, suv: { name: 'SUV', top: 31, power: 5.4, steer: 0.58 }, hatch: { name: 'Small car', top: 27, power: 4.8, steer: 0.62 }, micro: { name: 'Microbus', top: 26, power: 4.2, steer: 0.56 },
  cng: { name: 'CNG', top: 15, power: 3.4, steer: 0.75 }, rickshaw: { name: 'Rickshaw', top: 7.5, power: 2.2, steer: 0.85 }, auto: { name: 'Electric rickshaw', top: 11, power: 2.8, steer: 0.8 }, bus: { name: 'Bus', top: 22, power: 3.0, steer: 0.62 },
  police: { name: 'Police car', top: 33, power: 6.2, steer: 0.60 }, amb: { name: 'Ambulance', top: 30, power: 5.0, steer: 0.56 }, fire: { name: 'Fire engine', top: 25, power: 3.6, steer: 0.60 },
};
const PAINT = { cng: [0x1c7a3e], bus: [0xb8372f, 0x2d6a9f, 0x2f8f5b, 0xe0e0dc], rickshaw: [0xb3372e, 0x2a6fb0, 0x238a57, 0xd08a1e], auto: [0x2a6fb0, 0x238a57, 0xb3372e], police: [0xe7e7e7], amb: [0xf2f2f0], fire: [0xc0221c] };
const CAR = [0xe7e7e7, 0xdcdcda, 0xb9bdc1, 0x1d1f22, 0x2b2f36, 0x6d1f22, 0x24405f, 0x8a8f94, 0x4d5257, 0xefefec];
for (const [k, l] of Object.entries(DATA.cars)) { const c = [...new Set(l.map(v => v[4]))]; if (c.length > 1 || !PAINT[k]) PAINT[k] = c.length > 2 ? c : PAINT[k] || CAR; }

/** Every vehicle: x, z (three.js), turn (0 = east, anticlockwise), v = speed, way = metres rolled, wheel = front wheels, own = nobody but you moves it. */
export const fleet = [];
const make = (k, x, z, turn, colour) => ({ k, x, z, turn, v: 0, way: Math.random() * 9, wheel: 0, colour: colour ?? pick(PAINT[k] || CAR), y: 0.02, ox: 0, oz: 0, path: null, s: 0, parked: false, mine: false });
export function put(k, x, z, turn, colour) { const c = make(k, x, z, turn, colour); fleet.push(c); return c; }

// ------------------------------------------------------------------ drawing: three shapes per kind, all copies at once
const shapes = {}, MAX = { near: 70, far: 320, box: 1500, shade: 420 };
let boxes, shades;
class Copies {
  constructor(geo, mat, n) {
    this.geo = new T.InstancedBufferGeometry();
    for (const [k, a] of Object.entries(geo.attributes)) this.geo.setAttribute(k, a);
    this.geo.setIndex(geo.index);
    this.move = new T.InstancedBufferAttribute(new Float32Array(n * 2), 2);
    this.geo.setAttribute('iMove', this.move);
    this.o = new T.InstancedMesh(this.geo, mat, n);
    this.o.instanceColor = new T.InstancedBufferAttribute(new Float32Array(n * 3), 3);
    this.o.frustumCulled = false; this.o.receiveShadow = true; this.o.count = 0; this.n = 0; this.max = n;
    scene.add(this.o);
  }
  put(x, y, z, turn, sx, sy, sz, r, g, b, way, wheel) {
    if (this.n >= this.max) return false;
    const m = this.o.instanceMatrix.array, i = this.n * 16, c = Math.cos(turn), s = Math.sin(turn);
    m[i] = c * sx; m[i + 1] = 0; m[i + 2] = -s * sx; m[i + 3] = 0; m[i + 4] = 0; m[i + 5] = sy; m[i + 6] = 0; m[i + 7] = 0; m[i + 8] = s * sz; m[i + 9] = 0; m[i + 10] = c * sz; m[i + 11] = 0; m[i + 12] = x; m[i + 13] = y; m[i + 14] = z; m[i + 15] = 1;
    const q = this.o.instanceColor.array, j = this.n * 3; q[j] = r; q[j + 1] = g; q[j + 2] = b;
    this.move.array[this.n * 2] = way; this.move.array[this.n * 2 + 1] = wheel;
    this.n++; return true;
  }
  done() { this.o.count = this.n; this.o.visible = this.n > 0; if (this.n) this.o.instanceMatrix.needsUpdate = this.o.instanceColor.needsUpdate = this.move.needsUpdate = true; this.n = 0; }
}
const rgb = new Map(), col = new T.Color();
function colour(h) { let c = rgb.get(h); if (!c) { col.setHex(h); rgb.set(h, c = [col.r, col.g, col.b]); } return c; }

export async function loadVehicles() {
  const g = await model('vehicles'), mat = paint(), turn = new T.Matrix4().makeRotationY(Math.PI / 2), UP = new T.Vector3(0, 1, 0), kinds = new Map();
  g.traverse(o => { if (!o.isMesh) return; let n = o; while (n.parent !== g) n = n.parent; if (!kinds.has(n.name)) kinds.set(n.name, []); kinds.get(n.name).push(o); });
  const fill = (n, v, k) => new T.BufferAttribute(new Float32Array(n * k).map((_, i) => v[i % k]), k);
  const one = (list, move, wheel) => list.map(o => {
    const geo = loose(o), name = o.material.name, n = geo.attributes.position.count, hex = /_([0-9a-f]{6})$/.exec(name), painted = /^paint/.test(name);
    for (const k of Object.keys(geo.attributes)) if (k !== 'position' && k !== 'normal') geo.deleteAttribute(k);
    const c = new T.Color(painted ? '#ffffff' : hex ? '#' + hex[1] : '#999999');
    if (name === 'paint2') c.multiplyScalar(0.62);
    geo.setAttribute('color', fill(n, c.toArray(), 3)); geo.setAttribute('aPaint', fill(n, [painted ? 1 : 0], 1));
    geo.setAttribute('aGloss', fill(n, [/glass/.test(name) ? 0.95 : /chrome|rim|silver/.test(name) ? 0.6 : painted ? 0.35 : 0], 1));
    geo.setAttribute('aLamp', fill(n, [/^(lamp|red_b3121b|led)/.test(name) ? 1 : 0], 1));
    geo.setAttribute('aWheel', fill(n, wheel || [0, 0, 0, 0], 4));
    if (move) geo.applyMatrix4(move);
    return geo;
  });
  for (const k of Object.keys(KINDS)) {
    const body = kinds.get(k), wheel = kinds.get(k + '_wheel'), simple = kinds.get(k + '_far'); if (!body) continue;
    let node = body[0]; while (node && !node.userData.wheels) node = node.parent;
    const w = node ? node.userData.wheels : [], R0 = node ? node.userData.wheelR : 1, whole = one(body), front = [];
    // the model looks along -z or +z; after "turn" the front is +x
    for (let i = 0; i < w.length; i += 5) {
      const at = new T.Vector3(w[i], w[i + 1], w[i + 2]), hub = at.clone().applyMatrix4(turn); front.push(hub.x);
      whole.push(...one(wheel, new T.Matrix4().compose(at, new T.Quaternion().setFromAxisAngle(UP, w[i] < 0 ? Math.PI : 0), new T.Vector3().setScalar(w[i + 4] / R0)), [hub.x, hub.y, hub.z, hub.x > 0.2 ? -w[i + 4] : w[i + 4]]));
    }
    const near = T.mergeGeometries(whole).applyMatrix4(turn), far = T.mergeGeometries(one(simple)).applyMatrix4(turn);
    far.computeBoundingBox();
    const b = far.boundingBox, base = front.length ? Math.max(...front) - Math.min(...front) : 2;
    Object.assign(KINDS[k], { L: b.max.x - b.min.x, W: b.max.z - b.min.z, H: b.max.y, mid: (b.max.x + b.min.x) / 2, base });
    shapes[k] = { near: new Copies(near, mat, MAX.near), far: new Copies(far, mat, MAX.far) };
  }
  const box = (w, h, d, y, p, dark) => { const q = new T.BoxGeometry(w, h, d).translate(0, y, 0), n = q.attributes.position.count; q.deleteAttribute('uv'); q.setAttribute('color', fill(n, [dark, dark, dark], 3)); q.setAttribute('aPaint', fill(n, [p], 1)); q.setAttribute('aGloss', fill(n, [0.3], 1)); q.setAttribute('aLamp', fill(n, [0], 1)); q.setAttribute('aWheel', fill(n, [0, 0, 0, 0], 4)); return q; };
  boxes = new Copies(T.mergeGeometries([box(1, 0.42, 1, 0.33, 1, 1), box(0.66, 0.36, 0.9, 0.72, 0, 0.03), box(0.6, 0.08, 0.86, 0.94, 1, 1)]), mat, MAX.box);
  shades = new Copies(new T.PlaneGeometry(1, 1).rotateX(-Math.PI / 2).deleteAttribute('normal'), blob(), MAX.shade);
  shades.o.renderOrder = 2; shades.o.receiveShadow = false;
  for (const [k, l] of Object.entries(DATA.cars)) for (const v of l) { const c = put(k, v[0], -v[1], v[3], v[4]); c.parked = true; }
  build(); fillStreets();
}
/** A soft dark spot under somebody. */
export const shade = (x, y, z, turn, l, w) => shades && shades.put(x, y, z, turn, l, 1, w, 0, 0, 0, 0, 0);
export function draw() {
  if (!boxes) return;
  const L = quality.now, { x, y, z } = camera.position, up = Math.max(0, y - 25);
  for (const c of fleet) {
    if (c.gone) continue;
    const d = Math.hypot(c.x - x, c.z - z, up); if (d > L.boxes) continue;
    const K = KINDS[c.k], [r, g, b] = colour(c.colour);
    if (d < 170) shade(c.x + Math.cos(c.turn) * K.mid, 0.06, c.z - Math.sin(c.turn) * K.mid, c.turn, K.L * 1.16, K.W * 1.42);
    if (c.hide) continue;
    if (d < L.car && shapes[c.k].near.put(c.x, c.y, c.z, c.turn, 1, 1, 1, r, g, b, c.way, c.wheel)) continue;
    if (d < L.cars && shapes[c.k].far.put(c.x, c.y, c.z, c.turn, 1, 1, 1, r, g, b, 0, 0)) continue;
    boxes.put(c.x, c.y, c.z, c.turn, K.L, K.H, K.W, r, g, b, 0, 0);
  }
  for (const k in shapes) { shapes[k].near.done(); shapes[k].far.done(); }
  boxes.done(); headLamps(x, y, z);
}
// ------------------------------------------------------------------ head lamps and rear lamps at night: bright points, and a soft light on the road
const SPOTS = 700, spots = new T.BufferGeometry(), at = new T.BufferAttribute(new Float32Array(SPOTS * 3), 3), tone = new T.BufferAttribute(new Float32Array(SPOTS), 1);
spots.setAttribute('position', at); spots.setAttribute('cool', tone);
const points = new T.Points(spots, spark()); points.frustumCulled = false; points.renderOrder = 6; points.visible = false; scene.add(points);
function headLamps(x, y, z) {
  points.visible = day.night > 0.15; if (!points.visible) return; let n = 0;
  points.material.uniforms.strong.value = day.night * 0.85; points.material.uniforms.tall.value = innerHeight * 0.9;
  for (const c of fleet) {
    if (c.gone || c.parked && !c.mine || c.hide && c.mine || c.k === 'rickshaw' || n > SPOTS - 4) continue; const d = Math.hypot(c.x - x, c.z - z); if (d > 600) continue;
    const K = KINDS[c.k], cs = Math.cos(c.turn), sn = Math.sin(c.turn), one = c.k === 'cng' || c.k === 'auto', w = one ? 0 : K.W * 0.36, front = K.mid + K.L / 2 + 0.03, back = K.mid - K.L / 2 - 0.03, h = K.L > 6 ? 0.85 : 0.68;
    // a lamp is seen only from its own side
    const f = (x - c.x) * cs - (z - c.z) * sn > 0, e = f ? front : back;
    for (const q of one ? [0] : [-w, w]) { at.setXYZ(n, c.x + cs * e - sn * q, c.y + h, c.z - sn * e - cs * q); tone.setX(n++, f ? 2 : 3); }
  }
  spots.setDrawRange(0, n); at.needsUpdate = tone.needsUpdate = true;
}
export const drawShades = () => shades && shades.done();

// ------------------------------------------------------------------ streets as lanes
const nodes = LIVE.streets.nodes.map(([x, y, half, out, deg]) => ({ x, z: -y, half, out, deg, go: [], inside: [], first: null })), edges = [], SPEED = [0, 5.2, 8.3, 11.5];
class Path {
  constructor(pts, edge = null, lane = 0) {
    this.p = pts; this.cum = [0]; this.edge = edge; this.lane = lane; this.cars = [];
    for (let i = 1; i < pts.length; i++) this.cum.push(this.cum[i - 1] + Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]));
    this.L = this.cum[this.cum.length - 1];
  }
  at(s, out) {
    const c = this.cum, p = this.p; let a = 0, b = c.length - 1;
    while (b - a > 1) { const m = (a + b) >> 1; if (c[m] <= s) a = m; else b = m; }
    const u = (s - c[a]) / (c[b] - c[a] || 1); out.x = p[a][0] + (p[b][0] - p[a][0]) * u; out.z = p[a][1] + (p[b][1] - p[a][1]) * u; out.dx = p[b][0] - p[a][0]; out.dz = p[b][1] - p[a][1];
    return out;
  }
}
/** The line moved to the left by off metres (three.js axes: left of (dx, dz) is (dz, -dx)). */
function beside(p, off) {
  return p.map((q, i) => {
    const a = p[Math.max(0, i - 1)], b = p[Math.min(p.length - 1, i + 1)]; let ax = q[0] - a[0], az = q[1] - a[1], bx = b[0] - q[0], bz = b[1] - q[1];
    const la = Math.hypot(ax, az), lb = Math.hypot(bx, bz); if (la) { ax /= la; az /= la; } if (lb) { bx /= lb; bz /= lb; }
    let nx = az + bz, nz = -(ax + bx); const l = Math.hypot(nx, nz) || 1; nx /= l; nz /= l;
    const k = la && lb ? 1 / Math.max(0.6, nx * az - nz * ax) : 1;
    return [q[0] + nx * off * k, q[1] + nz * off * k];
  });
}
function cut(p, a, b) {
  const q = new Path(p), room = q.L - a - b; if (room < 4) { const k = Math.max(0, q.L - 4) / (a + b || 1); a *= k; b *= k; }
  const out = [], o = {}, e = q.L - b; q.at(a, o); out.push([o.x, o.z]);
  p.forEach((v, i) => { if (q.cum[i] > a + 0.3 && q.cum[i] < e - 0.3) out.push(v); });
  q.at(e, o); out.push([o.x, o.z]); return out;
}
function build() {
  LIVE.streets.parts.forEach(([a, b, half, lanes, fwd, back, cls, ...f], part) => {
    const p = []; for (let i = 0; i < f.length; i += 2) p.push([f[i], -f[i + 1]]);
    const both = fwd && back, trim = n => n.deg > 2 ? n.half + 1.5 : n.deg === 2 ? 1.5 : 0;
    for (const [on, from, to, pts] of [[fwd, a, b, p], [back, b, a, p.slice().reverse()]]) if (on) {
      const e = { part, from: nodes[from], to: nodes[to], cls, lanes: [] }, inner = cut(pts, trim(nodes[from]), trim(nodes[to]));
      for (let k = 0; k < lanes; k++) e.lanes.push(new Path(beside(inner, both ? half - (k + 0.5) * half / lanes : half - (k + 0.5) * 2 * half / lanes), e, k));
      const l = pts.length; e.d0 = unit(pts[0], pts[1]); e.d1 = unit(pts[l - 2], pts[l - 1]); e.big = half * 2 / (both ? 2 * lanes : lanes) > 2.7;
      edges.push(e); nodes[from].go.push(e);
    }
  });
}
const unit = (a, b) => { const l = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1; return [(b[0] - a[0]) / l, (b[1] - a[1]) / l]; };
const joins = new Map();
/** The curve over the junction from one lane into another. */
function join(from, to) {
  let m = joins.get(from); if (!m) joins.set(from, m = new Map()); let j = m.get(to); if (j) return j;
  const a = from.p[from.p.length - 1], b = to.p[0], n = from.p.length, d0 = unit(from.p[n - 2], a), d1 = unit(b, to.p[1]), k = Math.hypot(b[0] - a[0], b[1] - a[1]) * 0.42, pts = [];
  for (let i = 0; i <= 10; i++) { const u = i / 10, v = 1 - u, q = [v * v * v, 3 * v * v * u, 3 * v * u * u, u * u * u]; pts.push([0, 1].map(c => q[0] * a[c] + q[1] * (a[c] + d0[c] * k) + q[2] * (b[c] - d1[c] * k) + q[3] * b[c])); }
  j = new Path(pts); j.from = from; j.to = to; j.node = from.edge.to; m.set(to, j); return j;
}
const meet = new Map();
function crosses(a, b) {
  if (a.from.edge === b.from.edge) return a.to === b.to && a !== b;
  let m = meet.get(a); if (!m) meet.set(a, m = new Map()); if (m.has(b)) return m.get(b);
  let r = false; for (const p of a.p) { for (const q of b.p) if (Math.hypot(p[0] - q[0], p[1] - q[1]) < 2.4) { r = true; break; } if (r) break; }
  m.set(b, r); return r;
}
function chooseNext(c) {
  const e = c.path.edge, n = e.to; if (n.out && (!n.go.length || Math.random() < 0.7)) return null;
  const l = n.go.filter(q => q.part !== e.part && (c.k !== 'bus' || q.big)); if (!l.length) return n.out ? null : undefined;
  const w = l.map(q => q.cls * q.cls * (0.25 + Math.max(0, e.d1[0] * q.d0[0] + e.d1[1] * q.d0[1]) - (e.d1[0] * q.d0[0] + e.d1[1] * q.d0[1] < -0.8 ? 0.2 : 0)) + 0.02); let r = Math.random() * w.reduce((a, b) => a + b, 0), i = 0; while ((r -= w[i]) > 0 && i < l.length - 1) i++;
  const q = l[i], side = e.d1[0] * q.d0[1] - e.d1[1] * q.d0[0], k = side < -0.5 ? 0 : side > 0.5 ? q.lanes.length - 1 : Math.min(c.path.lane, q.lanes.length - 1);
  return join(c.path, q.lanes[k]);
}
const waiting = [];
function kindFor(e, lane) {
  if (e.cls === 1) return pick(['rickshaw', 'rickshaw', 'rickshaw', 'auto', 'auto', 'cng', 'cng', 'sedan', 'hatch', 'suv']);
  const l = ['sedan', 'sedan', 'sedan', 'hatch', 'hatch', 'suv', 'suv', 'micro', 'micro', 'cng', 'cng', 'cng']; if (e.big) l.push('bus', 'bus'); if (lane === 0 && Math.random() < (e.cls === 3 ? 0.25 : 1)) l.push('rickshaw', 'auto', 'cng'); return pick(l);
}
function enter(c, path, s) { c.path = path; c.s = s; path.cars.push(c); c.nx = undefined; c.go = false; c.wait = 0; }
const spot = {};
function place(c) { c.path.at(c.s, spot); c.x = spot.x; c.z = spot.z; c.turn = Math.atan2(-spot.dz, spot.dx); }
function fillStreets() {
  const k = [0.4, 0.7, 1][quality.level];
  for (const e of edges) for (const p of e.lanes) {
    const x = p.p[0][0], busy = e.cls > 1 ? 1 + 1.6 * Math.max(0, Math.min(1, (-1000 - x) / 450)) : 1, gap = [0, 110, 74, 62][e.cls] / busy / k; let s = p.L - rnd(1, gap);
    while (s > 3) { const c = make(kindFor(e, p.lane), 0, 0, 0); c.auto = true; c.eager = rnd(0.82, 1.12); fleet.push(c); enter(c, p, s); place(c); c.v = 3; s -= Math.max(KINDS[c.k].L + 3.5, -Math.log(1 - Math.random()) * gap); }
  }
}
const entries = edges.filter(e => e.from.out);
/** Somebody left the map: he comes back somewhere else. */
function comeBack() {
  if (!entries.length) entries.push(...edges.filter(e => e.from.out)); if (!waiting.length || !entries.length) return;
  for (let i = 0; i < 4; i++) {
    const e = pick(entries), p = pick(e.lanes), last = p.cars[p.cars.length - 1]; if (Math.random() > e.cls * e.cls / 9 || (last && last.s < 16)) continue;
    if (Math.hypot(p.p[0][0] - camera.position.x, p.p[0][1] - camera.position.z) < 90 && camera.position.y < 60) continue;
    const c = waiting.pop(); c.gone = false; c.k = kindFor(e, p.lane); c.ox = c.oz = 0; c.colour = pick(PAINT[c.k] || CAR); enter(c, p, 0.5); place(c); c.v = 6; return;
  }
}

// ------------------------------------------------------------------ one step of the traffic
/** you: { x, z, r, v } what the drivers have to watch out for. */
export const you = { x: 1e9, z: 1e9, r: 0.5, half: 0.5, on: false };
let tick = 0;
function ask(c, j, room) {
  const n = j.node; if (n.deg < 3) return true;
  if (n.first && (n.first.gone || n.first.path !== n.first.askAt || n.first.go)) n.first = null;
  const last = j.to.cars[j.to.cars.length - 1]; let need = KINDS[c.k].L + 2.5;                 // nobody stops in the middle of a junction: there must be room behind it
  for (const o of n.inside) { if (o.path.to === j.to) need += KINDS[o.k].L + 2; if (crosses(j, o.path)) return no(c, n); }
  if (last && last.s - KINDS[last.k].L / 2 < need - Math.max(0, last.v - 4) * 1.2) return no(c, n);
  if (n.first && n.first !== c && n.first.path.edge !== c.path.edge && n.first.wait > 5 && n.first.nx && crosses(j, n.first.nx)) return no(c, n);
  return true;
}
function no(c, n) { c.askAt = c.path; if (!n.first || c.wait > n.first.wait) n.first = c; return false; }
export function drive(dt) {
  if (!boxes) return;
  tick += dt; if (tick > 0.25) { tick = 0; comeBack(); }
  const paths = drive.paths || (drive.paths = edges.flatMap(e => e.lanes));
  for (const c of fleet) {
    if (!c.auto || c.gone || c.mine) continue;
    const p = c.path, K = KINDS[c.k], half = K.L / 2, i = p.cars.indexOf(c), rest = p.L - c.s; let gap = 1e3, lv = 0;
    const see = (g, v) => { if (g < gap) { gap = g; lv = v; } };
    if (c.calm > 0) c.calm -= dt; c.ox *= Math.exp(-dt * 1.7); c.oz *= Math.exp(-dt * 1.7);
    if (i > 0 && p.edge && p.edge.lanes.length > 1 && !(c.calm > 0) && c.s > 12 && rest > 40 && overtake(c, p, i)) continue;
    if (i > 0) { const o = p.cars[i - 1]; see(o.s - c.s - half - KINDS[o.k].L / 2, o.v); }
    else if (p.edge) {
      if (c.nx === undefined) { c.nx = chooseNext(c); if (c.nx === undefined) c.nx = null; }
      if (c.nx) {
        const need = c.v * c.v / 5 + 5;
        if (!c.go && rest < need + 4) { c.go = ask(c, c.nx); if (!c.go) c.wait += dt; }
        if (!c.go) see(rest - half - 0.4, 0);
        else { const o = c.nx.cars[c.nx.cars.length - 1]; if (o) see(rest + o.s - half - KINDS[o.k].L / 2, o.v); else { const l = c.nx.to.cars[c.nx.to.cars.length - 1]; if (l) see(rest + c.nx.L + l.s - half - KINDS[l.k].L / 2, l.v); } }
        for (const o of c.nx.node.inside) if (o.path.from === p && o.path !== c.nx && o.s < 9) see(rest + o.s - half - KINDS[o.k].L / 2, o.v);
      }
    } else { const l = p.to.cars[p.to.cars.length - 1]; if (l) see(rest + l.s - half - KINDS[l.k].L / 2, l.v); }
    c.stuck = c.v < 0.15 ? (c.stuck || 0) + dt : 0;
    if (c.stuck > 40 && Math.hypot(c.x - camera.position.x, c.z - camera.position.z, camera.position.y) > 130) { quit(c); continue; }      // a jam that nobody looks at
    if (you.on) {                                                      // you are in front of the car
      const dx = you.x - c.x, dz = you.z - c.z;
      if (dx * dx + dz * dz < 1600) { const cs = Math.cos(c.turn), sn = Math.sin(c.turn), f = dx * cs - dz * sn, l = Math.abs(-dx * sn - dz * cs); if (f > 0 && l < K.W / 2 + you.r + 0.45) { see(f - half - you.half - 1.0, Math.max(0, you.f ? you.f(cs, sn) : 0)); c.angry = (c.v < 0.4 ? c.angry || 0 : 0) + dt; } }
    }
    const cls = p.edge ? p.edge.cls : p.to.edge.cls, want = Math.min(SPEED[cls] * c.eager, K.top * 0.62) * (p.edge ? 1 : 0.62);
    const s0 = 1.6, near = s0 + Math.max(0, c.v * 1.1 + c.v * (c.v - lv) / (2 * Math.sqrt(1.6 * 3))), a = 1.6 * (1 - Math.pow(c.v / want, 4) - Math.pow(near / Math.max(0.3, gap), 2));
    c.v = Math.max(0, c.v + clamp(a, -8, 1.8) * dt); if (gap < 0.5) c.v = 0;
    c.s += c.v * dt; c.way += c.v * dt;
    if (c.s >= p.L) {
      const over = c.s - p.L;
      if (p.edge && !c.nx) { p.cars.splice(i, 1); c.gone = true; waiting.push(c); continue; }
      p.cars.splice(i, 1);
      if (p.edge) { const j = c.nx; j.node.inside.push(c); if (j.node.first === c) j.node.first = null; enter(c, j, over); } else { p.node.inside.splice(p.node.inside.indexOf(c), 1); enter(c, p.to, over); }
    }
    c.path.at(c.s, spot); c.x = spot.x + c.ox; c.z = spot.z + c.oz;
    let t = Math.atan2(-spot.dz, spot.dx) + (c.ox || c.oz ? clamp(-(c.ox * -spot.dz + c.oz * spot.dx) / (Math.hypot(spot.dx, spot.dz) || 1) * -0.07, -0.16, 0.16) * Math.min(1, c.v / 4) : 0) - c.turn; t = Math.atan2(Math.sin(t), Math.cos(t));
    const k = Math.min(1, c.v * dt / Math.max(1.2, K.base * 0.55)), add = t * k; c.turn += Math.abs(t) > 1.2 ? t * Math.min(1, dt * 4) : add; c.wheel += (clamp(t * 1.4, -0.6, 0.6) - c.wheel) * Math.min(1, dt * 8);
  }
}
/** The one in front is slow and the lane beside is free: change over. */
function overtake(c, p, i) {
  const o = p.cars[i - 1], half = KINDS[c.k].L / 2; if (o.s - c.s - half - KINDS[o.k].L / 2 > 16 + c.v || o.v > Math.min(SPEED[p.edge.cls] * c.eager, KINDS[c.k].top * 0.62) * 0.6) return false;
  c.calm = 1.5;
  for (const l of [p.lane + 1, p.lane - 1]) {
    const q = p.edge.lanes[l]; if (!q) continue; const s = c.s * q.L / p.L; let j = 0; while (j < q.cars.length && q.cars[j].s > s) j++;
    const a = q.cars[j - 1], b = q.cars[j]; if (a && (a.s - s - half - KINDS[a.k].L / 2 < 7 + c.v * 0.8 || a.v < o.v + 1) || b && s - b.s - half - KINDS[b.k].L / 2 < 5 + b.v * 0.9) continue;
    p.cars.splice(i, 1); q.cars.splice(j, 0, c); c.path = q; c.s = s; c.nx = undefined; c.go = false; c.calm = 6; q.at(s, spot); c.ox = c.x - spot.x; c.oz = c.z - spot.z; return true;
  }
  return false;
}
function quit(c) {
  c.path.cars.splice(c.path.cars.indexOf(c), 1); if (c.path.node) { const l = c.path.node.inside, i = l.indexOf(c); if (i >= 0) l.splice(i, 1); }
  c.gone = true; c.stuck = 0; waiting.push(c);
}
/** The nearest vehicle that you can get into. */
export function nearestCar(x, z, reach = 3) {
  let best = null, d0 = reach;
  for (const c of fleet) { if (c.gone || c.mine || Math.abs(c.x - x) > 12 || Math.abs(c.z - z) > 12) continue; const K = KINDS[c.k], cs = Math.cos(c.turn), sn = Math.sin(c.turn), dx = x - c.x, dz = z - c.z, d = Math.hypot(Math.max(0, Math.abs(dx * cs - dz * sn) - K.L / 2), Math.max(0, Math.abs(dx * sn + dz * cs) - K.W / 2)); if (d < d0) { d0 = d; best = c; } }
  return best;
}
/** Takes a vehicle out of the traffic; it is yours now. */
export function take(c) {
  if (c.path) { c.path.cars.splice(c.path.cars.indexOf(c), 1); if (c.path.node) { const l = c.path.node.inside, i = l.indexOf(c); if (i >= 0) l.splice(i, 1); } if (c.auto) { const n = make(c.k, 0, 0, 0); n.auto = true; n.gone = true; n.eager = 1; fleet.push(n); waiting.push(n); } }
  Object.assign(c, { path: null, auto: false, parked: true, mine: true, v: 0, colour: c.colour }); return c;
}
/** A free place on a lane near a point, for the "Drive" button. */
export function laneNear(x, z) {
  let best = null, d0 = 1e9; const o = {};
  for (const e of edges) for (const p of e.lanes) { if (p.L < 9) continue; for (let s = 4; s < p.L - 4; s += 6) { p.at(s, o); const d = Math.hypot(o.x - x, o.z - z) + (e.cls === 1 ? 14 : 0); if (d < d0 && !fleet.some(c => !c.gone && Math.hypot(c.x - o.x, c.z - o.z) < 6.5)) { d0 = d; best = { x: o.x, z: o.z, turn: Math.atan2(-o.dz, o.dx) }; } } }
  return best;
}
export const count = () => ({ all: fleet.length, driving: fleet.filter(c => c.auto && !c.gone).length, still: fleet.filter(c => c.auto && !c.gone && c.v < 0.2).length });
