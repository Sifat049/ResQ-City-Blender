// What stops you: walls, water, fences, trees, poles and cars. Everything here is in three.js axes: x = east, z = south.
import { DATA, LIVE } from './city.js';

const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
// ------------------------------------------------------------------ lines and round things in squares of 20 m
const S = 20, lines = new Map(), rounds = new Map(), key = (i, j) => i * 100003 + j;
const add = (map, i, j, v) => { const k = key(i, j); if (!map.has(k)) map.set(k, []); map.get(k).push(v); };
export function line(x1, z1, x2, z2, only = 0) {                       // only 1: stops cars, not people
  const l = [x1, z1, x2, z2, only], a = Math.floor(Math.min(x1, x2) / S - 0.15), b = Math.floor(Math.max(x1, x2) / S + 0.15), c = Math.floor(Math.min(z1, z2) / S - 0.15), d = Math.floor(Math.max(z1, z2) / S + 0.15);
  for (let i = a; i <= b; i++) for (let j = c; j <= d; j++) add(lines, i, j, l);
}
export function round(x, z, r) {
  for (let i = Math.floor((x - 2) / S); i <= Math.floor((x + 2) / S); i++) for (let j = Math.floor((z - 2) / S); j <= Math.floor((z + 2) / S); j++) add(rounds, i, j, [x, z, r]);
}
for (const w of DATA.walls) for (let i = 1; i < w.length; i += 2) { const j = i + 2 < w.length ? i + 2 : 1; line(w[i], -w[i + 1], w[j], -w[j + 1]); }
for (const w of [...DATA.shore, ...LIVE.stop]) for (let i = 0; i + 3 < w.length; i += 2) line(w[i], -w[i + 1], w[i + 2], -w[i + 3]);
for (const w of LIVE.cars) for (let i = 0; i + 3 < w.length; i += 2) line(w[i], -w[i + 1], w[i + 2], -w[i + 3], 1);
const THICK = { broad: 0.34, round: 0.26, flower: 0.26, debdaru: 0.2, coconut: 0.2, young: 0.1, lamp_double: 0.16, lamp_single: 0.13, pole: 0.17, pole_transformer: 0.19, bin: 0.28, traffic_signal: 0.14, bench: 0.42 };
for (const [k, r] of Object.entries(THICK)) for (const v of DATA.put[k] || []) round(v[0], -v[1], r);
for (const k in DATA.put) if (k.startsWith('sign_')) for (const v of DATA.put[k]) round(v[0], -v[1], 0.08);

/** Pushes a round body (o.x, o.z, radius r) out of everything that stands still. Gives back how far it was pushed. */
export function push(o, r, car = false) {
  const x0 = o.x, z0 = o.z;
  for (let n = 0; n < 2; n++) {
    const k = key(Math.floor(o.x / S), Math.floor(o.z / S));
    for (const [x1, z1, x2, z2, only] of lines.get(k) || []) {
      if (only && !car) continue;
      const dx = x2 - x1, dz = z2 - z1, t = clamp(((o.x - x1) * dx + (o.z - z1) * dz) / (dx * dx + dz * dz || 1), 0, 1), ex = o.x - x1 - dx * t, ez = o.z - z1 - dz * t, d = Math.hypot(ex, ez);
      if (d < r && d > 1e-6) { o.x += ex / d * (r - d); o.z += ez / d * (r - d); }
    }
    for (const [x, z, q] of rounds.get(k) || []) {
      const ex = o.x - x, ez = o.z - z, d = Math.hypot(ex, ez);
      if (d < r + q && d > 1e-6) { o.x += ex / d * (r + q - d); o.z += ez / d * (r + q - d); }
    }
  }
  return Math.hypot(o.x - x0, o.z - z0);
}
/** How much of the way from a to b is free (0 to 1)? For the camera behind you. */
export function free(ax, az, bx, bz, all = false) {
  let best = 1; const dx = bx - ax, dz = bz - az, seen = new Set();
  for (let u = 0; u <= 1; u += 0.25) for (const l of lines.get(key(Math.floor((ax + dx * u) / S), Math.floor((az + dz * u) / S))) || []) {
    if (seen.has(l) || l[4] && !all) continue; seen.add(l);
    const ex = l[2] - l[0], ez = l[3] - l[1], q = dx * ez - dz * ex; if (Math.abs(q) < 1e-9) continue;
    const t = ((l[0] - ax) * ez - (l[1] - az) * ex) / q, s = ((l[0] - ax) * dz - (l[1] - az) * dx) / q;
    if (t > 0 && t < best && s >= 0 && s <= 1) best = t;
  }
  return best;
}
/** Is this point inside a closed house? Then you may not land there on foot. */
export function inHouse(x, y) {
  return DATA.walls.some(w => {
    if (Math.abs(w[1] - x) > 150 || Math.abs(w[2] - y) > 150) return false;
    let odd = false;
    for (let i = 1, j = w.length - 2; i < w.length; j = i, i += 2) if ((w[i + 1] > y) !== (w[j + 1] > y) && x < (w[j] - w[i]) * (y - w[i + 1]) / (w[j + 1] - w[i + 1]) + w[i]) odd = !odd;
    return odd;
  });
}
/** A box that is turned (a car). Moves the round body o out of it; true when they touched. */
export function outOfBox(o, r, bx, bz, turn, half, side) {
  const c = Math.cos(turn), s = Math.sin(turn), dx = o.x - bx, dz = o.z - bz, f = dx * c - dz * s, l = -dx * s - dz * c, pf = half + r - Math.abs(f), pl = side + r - Math.abs(l);
  if (pf <= 0 || pl <= 0) return false;
  if (pl < pf) { const q = Math.sign(l || 1) * pl; o.x += -s * q; o.z += -c * q; } else { const q = Math.sign(f || 1) * pf; o.x += c * q; o.z += -s * q; }
  return true;
}
