// Your vehicle: gas, brake, steering, and what happens when it touches something.
import { push, outOfBox, inHouse } from './solid.js';
import { DATA } from './city.js';
import { KINDS, fleet, laneNear, put, take } from './traffic.js';

const [X0, Y0, X1, Y1] = DATA.box, clamp = (v, a, b) => Math.max(a, Math.min(b, v));
export const ride = { car: null, bump: 0 };
export function getIn(c) { ride.car = take(c); ride.car.v = 0; ride.car.hide = false; return ride.car; }
/** A vehicle of this kind on the nearest lane. */
export function bring(kind, x, z) { const p = laneNear(x, z); if (!p) return null; return getIn(put(kind, p.x, p.z, p.turn)); }
/** Another kind on the same spot. */
export function swap(kind) { const c = ride.car; if (!c) return; c.k = kind; c.colour = put(kind, 0, 0, 0).colour; fleet.pop(); c.v = Math.min(c.v, KINDS[kind].top); }
/** Out on the right side (the driver sits on the right), or where there is room. */
export function getOut() {
  const c = ride.car, K = KINDS[c.k]; ride.car = null; c.mine = false; c.v = 0; c.hide = false; c.wheel = 0;
  for (const [f, l] of [[0.3, -1], [0.3, 1], [-K.L / 2 - 0.9, 0], [K.L / 2 + 0.9, 0]]) {
    const side = l * (K.W / 2 + 0.75), x = c.x + Math.cos(c.turn) * f - Math.sin(c.turn) * side, z = c.z - Math.sin(c.turn) * f - Math.cos(c.turn) * side, o = { x, z };
    if (push(o, 0.35) < 0.3 && !inHouse(o.x, -o.z)) return [o.x, o.z];
  }
  return [c.x, c.z];
}
/** gas and turn: -1 to 1; brake: hand brake. */
export function step(dt, gas, turn, brake) {
  const c = ride.car, K = KINDS[c.k]; ride.bump = Math.max(0, ride.bump - dt * 3);
  const fast = Math.abs(c.v) / K.top, dir = Math.sign(c.v) || 1;
  if (gas > 0) c.v += (c.v < 0 ? 9 : K.power * (1 - fast * fast) + 0.4) * gas * dt;
  else if (gas < 0) c.v += (c.v > 0.3 ? 9.5 : K.power * 0.7 * (c.v > -K.top * 0.22 ? 1 : 0)) * gas * dt;
  c.v -= c.v * (0.10 + (gas ? 0 : 0.35)) * dt; if (brake) c.v -= Math.min(Math.abs(c.v), 12 * dt) * dir;
  if (!gas && Math.abs(c.v) < 0.12) c.v = 0;
  const lock = K.steer / (1 + Math.pow(Math.abs(c.v) / 11, 1.7)), want = turn * lock; c.wheel += clamp(want - c.wheel, -2.6 * dt, 2.6 * dt) * 1;
  const n = Math.max(1, Math.ceil(Math.abs(c.v) * dt / 0.3)), h = dt / n, R = K.W / 2, m = Math.max(2, Math.round(K.L / K.W)), reach = K.L / 2 - R;
  for (let i = 0; i < n; i++) {
    c.turn += c.v / Math.max(1.4, K.base) * Math.tan(c.wheel) * h;
    c.x += Math.cos(c.turn) * c.v * h; c.z -= Math.sin(c.turn) * c.v * h; c.way += c.v * h;
    let px = 0, pz = 0, twist = 0;
    for (let j = 0; j < m; j++) {                                          // the car is a row of round bodies
      const f = K.mid - reach + 2 * reach * j / (m - 1), cs = Math.cos(c.turn), sn = Math.sin(c.turn), o = { x: c.x + cs * f, z: c.z - sn * f }, x0 = o.x, z0 = o.z;
      push(o, R * 0.97, true);
      for (const q of fleet) { if (q === c || q.gone || Math.abs(q.x - o.x) > 9 || Math.abs(q.z - o.z) > 9) continue; const Q = KINDS[q.k], cx = q.x + Math.cos(q.turn) * Q.mid, cz = q.z - Math.sin(q.turn) * Q.mid; if (outOfBox(o, R * 0.95, cx, cz, q.turn, Q.L / 2, Q.W / 2) && q.auto) q.v = Math.min(q.v, 1); }
      const ex = o.x - x0, ez = o.z - z0; if (!ex && !ez) continue;
      if (Math.hypot(ex, ez) > Math.hypot(px, pz)) { px = ex; pz = ez; }
      twist += (-ex * sn - ez * cs) * f / (K.L * K.L) * 1.4;
    }
    const hit = Math.hypot(px, pz);
    if (hit > 1e-4) {
      c.x += px; c.z += pz; c.turn += clamp(twist, -0.03, 0.03);
      const along = (px * Math.cos(c.turn) - pz * Math.sin(c.turn)) / hit * Math.sign(c.v);      // -1: straight into it, 0: along it
      if (along < -0.25) { if (Math.abs(c.v) > 2.5) ride.bump = Math.max(ride.bump, Math.min(1, Math.abs(c.v) / 14)); c.v *= along < -0.7 ? -0.12 : 1 - 0.5 * -along; } else c.v *= 1 - 0.6 * h;
    }
  }
  c.x = clamp(c.x, X0 + 4, X1 - 4); c.z = clamp(c.z, -Y1 + 4, -Y0 - 4);
}
