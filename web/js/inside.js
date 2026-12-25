// The insides of UIU, the mosque, the police station, the fire station, Madani Hospital and Unimart: rooms, furniture, stairs, lifts.
// A building has its own axes: s along the front, t into the building (as in tools/blender/city/interior_plan.py and masjid_interior.py).
import * as T from '../lib/three.bundle.js';
import { NEW, camera, quality, redoShadows, scene } from './scene.js';
import { DATA, LIVE, each, loose, model } from './city.js';
import { hollow, holes, light, opened, room } from './materials.js';

const [LAND, LAND2, WALL] = LIVE.inside.land, KINDS = LIVE.inside.kinds, clamp = (v, a, b) => Math.max(a, Math.min(b, v));
export const NAMES = { uiu: 'UIU', vatara_police: 'Vatara Police Station', baridhara_fire: 'Fire Station', madani_hospital: 'Madani Hospital', unimart: 'Unimart', masjid: 'Masjid Al Mustafa' };
export const buildings = Object.entries(LIVE.inside.list).map(([id, [ox, oy, ux, uy, vx, vy, X, Y, parts]]) => {
  const g = new T.Group(); g.position.set(ox, 0, -oy); g.rotation.y = Math.atan2(uy, ux); g.updateMatrixWorld(true); scene.add(g);
  return { id, name: NAMES[id], ox, oy, ux, uy, vx, vy, box: X ? [0, 0, X, Y] : [-48, -48, 48.5, 46], parts: parts || [X ? [0, 0, X, Y] : [-48, -48, 48.5, 46]], g, plan: null, asked: false, floors: [] };
});
/** From the city into the axes of the building, and back. z is three.js (south). */
export const into = (b, x, z) => { const dx = x - b.ox, dy = -z - b.oy; return [dx * b.ux + dy * b.uy, dx * b.vx + dy * b.vy]; };
export const outOf = (b, s, t) => [b.ox + b.ux * s + b.vx * t, -(b.oy + b.uy * s + b.vy * t)];
/** Metres to the building; 0: you are in it. */
export const away = (b, x, z) => { const [s, t] = into(b, x, z); let d = 1e9; for (const q of b.parts) d = Math.min(d, Math.hypot(Math.max(q[0] - s, 0, s - q[2]), Math.max(q[1] - t, 0, t - q[3]))); return d; };

// ------------------------------------------------------------------ the ground of UIU and of the mosque: paving and steps
const heights = z => Uint8Array.from(atob(z), c => c.charCodeAt(0)), U = LIVE.uiu, uiu = buildings.find(b => b.id === 'uiu'), masjid = buildings.find(b => b.id === 'masjid');
const GROUND = [{ b: uiu, s: U.low, t: U.low, ns: U.n, nt: U.n, step: U.step, a: heights(U.z) }, { b: masjid, ...LIVE.masjid, a: heights(LIVE.masjid.z) }];
function ground(x, z) {
  for (const G of GROUND) {
    const [s, t] = into(G.b, x, z), i = Math.floor((s - G.s) / G.step), j = Math.floor((t - G.t) / G.step);
    if (i >= 0 && j >= 0 && i < G.ns && j < G.nt) return G.a[j * G.ns + i] / 100;
  }
  return 0;
}

// ------------------------------------------------------------------ files
let kit = null;
async function loadKit() {
  const g = await model('city/in_kit'), parts = new Map();
  each(g, (o, n) => { const [k, what] = n.split('__'); if (!parts.has(k)) parts.set(k, []); parts.get(k).push([loose(o), what]); });
  return KINDS.map(k => parts.get(k) || []);
}
/** Where somebody sits on this thing: [x, y, looks to the back?]. */
const SEATS = { chair: [[0, 0]], office_chair: [[0, 0]], bench_desk: [[-0.3, 0.2], [0.3, 0.2]], pc_desk: [[0, 0.3]], seats: [[-0.81, -0.04], [-0.27, -0.04], [0.27, -0.04], [0.81, -0.04]], sofa: [[-0.39, -0.12], [0.39, -0.12]],
  table4: [[-0.375, 0.6], [0.375, 0.6], [-0.375, -0.6, 1], [0.375, -0.6, 1]], table8: [0, 1, 2, 3].flatMap(i => [[(i - 1.5) * 0.65, 0.8], [(i - 1.5) * 0.65, -0.8, 1]]) };
const STANDS = { reception: [[-0.5, 0.75, 0, 1]], teacher_desk: [[0.2, -0.75, 1, 0.8]], checkout: [[-0.75, -0.4, 0.5, 1]], gondola: [[-0.6, -0.85, 1, 0.4], [0.5, 0.85, 0, 0.4]], exam_bed: [[0.8, 0.2, -0.5, 0.5]], icu_bed: [[-1.0, -0.2, 0.5, 0.3]], bed: [[0.95, 0.1, -0.5, 0.16]] };
const chance = (i, j) => { const q = Math.sin(i * 127.1 + j * 311.7) * 43758.5453; return q - Math.floor(q); };

async function plan(b) {
  b.asked = true;
  const [p, k] = await Promise.all([fetch('data/in_' + b.id + '.json' + NEW).then(r => { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); }), kit || (kit = loadKit())]);
  kit = k;
  for (const f of p.floors) {
    f.grid = new Map();
    for (const l of [f.stop, f.things]) for (let i = 0; i < l.length; i += 4) for (let x = Math.floor(l[i] / 4 - 0.15); x <= Math.floor(l[i + 2] / 4 + 0.15); x++) for (let y = Math.floor(l[i + 1] / 4 - 0.15); y <= Math.floor(l[i + 3] / 4 + 0.15); y++) { const q = x * 1009 + y; if (!f.grid.has(q)) f.grid.set(q, []); f.grid.get(q).push([l[i], l[i + 1], l[i + 2], l[i + 3]]); }
    f.rooms = f.rooms.map(([name, use, x0, y0, x1, y1, axis, end]) => ({ name, use, r: [x0, y0, x1, y1], axis, end }));
    f.stairs = f.rooms.filter(r => r.use === 'stairs'); f.lifts = f.rooms.filter(r => r.use === 'lift');
  }
  b.exits = p.exits; b.plan = p.floors;
  if (b === masjid) hollow(b);
  if (b === uiu) holes([...p.floors[1].stairs.map(gap), ...p.floors[1].lifts.map(r => r.r)], b, p.floors[p.floors.length - 1].z + 0.2);
}
/** The opening in the floor above a stair: all but the landing at the door. */
function gap(r) {
  const [a, b, c, d] = r.r, h = WALL / 2;
  return r.axis === 's' ? (r.end === 'lo' ? [a + LAND, b + h, c - h, d - h] : [a + h, b + h, c - LAND, d - h]) : r.end === 'lo' ? [a + h, b + LAND, c - h, d - h] : [a + h, b + h, c - h, d - LAND];
}
async function floor(b, n) {
  const f = b.floors[n] = { g: new T.Group(), ready: false, people: [] }, P = b.plan[n], M = new T.Matrix4(), Q = new T.Quaternion(), UP = new T.Vector3(0, 1, 0), one = new T.Vector3(1, 1, 1), v = new T.Vector3();
  const g = await model(`city/in_${b.id}_${String(n).padStart(2, '0')}`);
  each(g, (o, name) => { o.material = room(name, b === masjid); o.receiveShadow = true; o.renderOrder = name === 'glass' ? 3 : 0; });
  f.g.add(g);
  const by = new Map();
  for (let i = 0; i < P.items.length; i += 5) { const [k, s, t, turn, z] = P.items.slice(i, i + 5); if (!by.has(k)) by.set(k, []); by.get(k).push([s, t, turn * Math.PI / 180, z]); }
  for (const [k, l] of by) for (const [geo, what] of kit[k]) {
    const m = new T.InstancedMesh(geo, room(what, b === masjid), l.length);
    l.forEach(([s, t, turn, z], i) => m.setMatrixAt(i, M.compose(v.set(s, P.z + z + 0.012, -t), Q.setFromAxisAngle(UP, turn), one)));
    m.receiveShadow = true; m.computeBoundingSphere(); f.g.add(m);
  }
  const a0 = b.g.rotation.y, body = (s, t, turn, sit, i) => { const [x, z] = outOf(b, s, t); f.people.push({ x, z, y: P.z + 0.012, a: turn + a0, sit, id: i }); };
  for (const [k, l] of by) for (const [i, [s, t, turn]] of l.entries()) {
    const c = Math.cos(turn), q = Math.sin(turn), many = b.id === 'uiu' ? 0.34 : 0.45;
    (SEATS[KINDS[k]] || []).forEach(([x, y, back], j) => { if (chance(i + n * 31, j + k) < many) body(s + x * c - y * q, t + x * q + y * c, turn + (back ? Math.PI : 0), 1, i * 7 + j); });
    (STANDS[KINDS[k]] || []).forEach(([x, y, back, p], j) => { if (chance(i + n * 17, j + k * 3) < p) body(s + x * c - y * q, t + x * q + y * c, turn + back * Math.PI, 0, i * 5 + j + 3); });
  }
  // the people of the mosque: rows that look to the qibla
  for (let i = 0; i < (P.people || []).length; i += 4) { const [s, t, turn, low] = P.people.slice(i, i + 4); body(s, t, turn * Math.PI / 180, 0, i * 3 + 5); Object.assign(f.people[f.people.length - 1], { low, man: true }); }
  f.g.visible = false; b.g.add(f.g); f.g.updateMatrixWorld(true); f.ready = true;
}

// ------------------------------------------------------------------ where you are
/** b: building, n: floor, stair: { r, base, side } while you are between two floors. */
export const here = { b: null, n: 0, stair: null, room: null };
const frame = (r) => { const [a, b, c, d] = r.r, s = r.axis === 's', L = s ? c - a : d - b, W = s ? d - b : c - a; return { s, L, W, x: (p, q) => s ? (r.end === 'lo' ? p - a : c - p) : (r.end === 'lo' ? q - b : d - q), y: (p, q) => s ? q - b : p - a, back: (x, y) => s ? [r.end === 'lo' ? a + x : c - x, b + y] : [a + y, r.end === 'lo' ? b + x : d - x] }; };
const inside = (r, s, t, m = 0) => s > r[0] - m && s < r[2] + m && t > r[1] - m && t < r[3] + m;
function flight(b, base, r) { const h = b.plan[base + 1].z - b.plan[base].z, k = Math.ceil(h / 0.18 / 2), F = frame(r), tread = Math.min(0.29, (F.L - LAND - LAND2) / (k - 1)); return { z0: b.plan[base].z, z1: b.plan[base + 1].z, end: LAND + (k - 1) * tread }; }

/** Keeps a walking person out of inner walls and furniture, and follows the stairs. o: { x, z } in the city. */
export function hold(o, r) {
  const b = buildings.find(b => b.plan && away(b, o.x, o.z) < 1.2); if (!b) { here.b = null; here.n = 0; here.stair = null; return; }
  if (here.b !== b) { here.b = b; here.n = 0; here.stair = null; }
  let [s, t] = into(b, o.x, o.z), n = here.stair ? here.stair.base : here.n;
  const P = b.plan[n], stop = () => {
    for (let k = 0; k < 2; k++) for (const [a, c, d, e] of P.grid.get(Math.floor(s / 4) * 1009 + Math.floor(t / 4)) || []) {
      const px = clamp(s, a, d), py = clamp(t, c, e), dx = s - px, dy = t - py, l = Math.hypot(dx, dy);
      if (l >= r) continue;
      if (l > 1e-6) { s = px + dx / l * r; t = py + dy / l * r; }
      else { const m = Math.min(s - a, d - s, t - c, e - t); if (m === s - a) s = a - r; else if (m === d - s) s = d + r; else if (m === t - c) t = c - r; else t = e + r; }
    }
  };
  stop();
  const st = P.stairs.find(q => inside(q.r, s, t));
  if (st) {
    const F = frame(st), top = b.plan.length - 1; let x = F.x(s, t), y = F.y(s, t); const mid = F.W / 2;
    if (!here.stair) {
      if (x > LAND) {
        const up = y < mid, base = up ? here.n : here.n - 1;
        if (base < 0 || base >= top) x = LAND; else here.stair = { r: st, base, side: up ? 0 : 1 };
      }
    }
    if (here.stair) {
      const q = flight(b, here.stair.base, st);
      if (x <= LAND) { here.n = here.stair.base + here.stair.side; here.stair = null; }
      else if (x < q.end) y = here.stair.side ? Math.max(y, mid + 0.06 + r) : Math.min(y, mid - 0.06 - r);
      else here.stair.side = y < mid ? 0 : 1;
      if (here.stair) here.stair.x = x;
    }
    [s, t] = F.back(x, y);
  } else if (here.stair) { here.n = here.stair.base + here.stair.side; here.stair = null; }
  const f = b.plan[here.stair ? here.stair.base : here.n]; here.room = f.rooms.find(q => inside(q.r, s, t)) || null;
  [o.x, o.z] = outOf(b, s, t);
}
/** How high the floor is under your feet. */
export function footing(x, z) {
  const b = here.b; if (!b) return ground(x, z);
  if (here.stair) { const q = flight(b, here.stair.base, here.stair.r), u = clamp((here.stair.x - LAND) / (q.end - LAND), 0, 1), m = (q.z0 + q.z1) / 2; return here.stair.side ? q.z1 - (q.z1 - m) * u : q.z0 + (m - q.z0) * u; }
  if (here.n) return b.plan[here.n].z;
  if (b === uiu || b === masjid && away(b, x, z) > 0) return ground(x, z);
  const [s, t] = into(b, x, z), k = b.box, h = b.plan[0].z; if (away(b, x, z) === 0 || inside(k, s, t)) return h;
  for (const [, p, q, w] of b.exits) { const near = Math.hypot(s - p, t - q); if (near < w / 2 + 1.8) return h * clamp(1.15 - away(b, x, z) / 1.5, 0, 1); }      // the steps in front of a door
  return 0;
}
/** A lift door next to you? */
export function lift(x, z) { if (!here.b || here.stair) return null; const [s, t] = into(here.b, x, z); return here.b.plan[here.n].lifts.find(q => inside(q.r, s, t, 1.7)) ? here.b.plan.length : null; }
/** Out of the lift on floor n: where you stand (in the corridor in front of its door), and where you look. */
export function toFloor(b, n, x, z) {
  const [s, t] = into(b, x, z), P = b.plan[n], old = b.plan[here.n].lifts.reduce((a, q) => { const d = Math.hypot((q.r[0] + q.r[2]) / 2 - s, (q.r[1] + q.r[3]) / 2 - t); return d < a[0] ? [d, q.name] : a; }, [1e9, '']), l = P.lifts.find(q => q.name === old[1]) || P.lifts[0], [a, c, d, e] = l.r, m = (a + d) / 2, k = (c + e) / 2;
  const way = [...(n ? [[m, c, 0, -1], [m, e, 0, 1]] : [[m, e, 0, 1], [m, c, 0, -1]]), [a, k, -1, 0], [d, k, 1, 0]].map(([p, q, u, v]) => ({ p: p + u * 1.1, q: q + v * 1.1, u, v })).find(o => P.rooms.some(r => /corridor|lobby|prayer/.test(r.use) && inside(r.r, o.p, o.q))) || { p: s, q: t, u: 0, v: 1 };
  here.b = b; here.n = n; here.stair = null;
  return { at: outOf(b, way.p, way.q), to: outOf(b, way.p + way.u, way.q + way.v) };
}
export function leave() { here.b = null; here.n = 0; here.stair = null; here.room = null; }
/** Straight into a building on foot: just behind its main door, looking in. */
export function doorway(id) {
  const b = buildings.find(b => b.id === id), e = b.exits && b.exits[0]; if (!e) return null;
  const q = b.box, side = [Math.abs(e[1] - q[0]), Math.abs(e[1] - q[2]), Math.abs(e[2] - q[1]), Math.abs(e[2] - q[3])], k = b.id === 'uiu' ? 3 : side.indexOf(Math.min(...side)), d = [[1, 0], [-1, 0], [0, 1], [0, -1]][k];
  if (b.id === 'uiu') return { b, at: outOf(b, 4.5, 23), out: outOf(b, 4.5, 40), to: outOf(b, 6, 4) };                     // beside the stairs, the court in front of you
  return { b, at: outOf(b, e[1] + d[0] * 1.3, e[2] + d[1] * 1.3), out: outOf(b, e[1] - d[0] * 5, e[2] - d[1] * 5), to: outOf(b, e[1] + d[0] * 9, e[2] + d[1] * 9) };
}

// ------------------------------------------------------------------ what is shown
/** Are the rooms around you there already? */
export const ready = () => { const b = here.b; if (!b) return true; const f = b.floors[here.stair ? here.stair.base : here.n]; return !!(f && f.ready); };
export const guests = [];                                 // the people of the floors that you see now
let when = 0, lit = false;
export function show(now, mode) {
  if (now >= when && now - when < 150) return; when = now;
  const { x, y, z } = camera.position; let moved = false; guests.length = 0;
  const at = away(uiu, x, z) < 0.5 && y < 52; if (at !== lit) { lit = at; light(at); }
  for (const b of buildings) {
    const d = Math.hypot(away(b, x, z), Math.max(0, y - 60));
    if (d < 140 && !b.asked) plan(b).catch(e => { console.warn('inside of ' + b.id + ':', e.message); setTimeout(() => { b.asked = false; }, 8000); });
    if (!b.plan) continue;
    const seen = d < (b.id === 'uiu' ? 30 : b === masjid ? 95 : 45), base = here.b === b && mode === 'walk' ? (here.stair ? here.stair.base + (here.stair.side ? 0.6 : 0.4) : here.n) : b.plan.reduce((k, f, i) => f.z - 0.4 < y ? i : k, 0), open = b === masjid, low = open ? 0 : Math.floor(base) - (base % 1 ? 0 : 1), high = open ? 9 : Math.ceil(base) + (base % 1 ? 0 : 1);      // in the mosque you see all galleries through the round opening
    for (let n = 0; n < b.plan.length; n++) {
      const on = seen && n >= low && n <= high, f = b.floors[n];
      if (on && !f) floor(b, n).catch(e => { console.warn(e.message); b.floors[n] = null; });
      if (f && f.ready) { if (f.g.visible !== on && b !== masjid) { f.g.visible = on; moved = true; } if (on && (open || n >= Math.floor(base) && n <= Math.ceil(base))) guests.push(...f.people); }
    }
    if (b === masjid) { const all = seen && b.plan.every((_, n) => b.floors[n] && b.floors[n].ready); for (const f of b.floors) if (f && f.ready && f.g.visible !== all) { f.g.visible = all; moved = true; } opened(all); }
  }
}
