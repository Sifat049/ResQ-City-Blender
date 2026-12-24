// Moving through the city: on foot (walls and water stop you) or in the air. Mouse, keys and touch.
import * as T from '../lib/three.bundle.js';
import { camera } from './scene.js';
import { DATA } from './city.js';

export const EYE = 1.75;
export const me = { mode: 'fly', x: 0, y: 60, z: 0, yaw: 0, pitch: 0, vx: 0, vy: 0, vz: 0, moved: 0, busy: null };
const [X0, Y0, X1, Y1] = DATA.box, calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
const clamp = (v, a, b) => Math.max(a, Math.min(b, v)), listen = [];
export const onMode = f => listen.push(f);

// ------------------------------------------------------------------ walls: short lines in squares of 20 m
const S = 20, grid = new Map(), key = (i, j) => i * 100003 + j;
function wall(x1, y1, x2, y2) {
  const l = [x1, -y1, x2, -y2], a = Math.floor(Math.min(x1, x2) / S - 0.1), b = Math.floor(Math.max(x1, x2) / S + 0.1), c = Math.floor(Math.min(-y1, -y2) / S - 0.1), d = Math.floor(Math.max(-y1, -y2) / S + 0.1);
  for (let i = a; i <= b; i++) for (let j = c; j <= d; j++) { const k = key(i, j); if (!grid.has(k)) grid.set(k, []); grid.get(k).push(l); }
}
for (const w of DATA.walls) for (let i = 1; i < w.length; i += 2) { const j = i + 2 < w.length ? i + 2 : 1; wall(w[i], w[i + 1], w[j], w[j + 1]); }
for (const w of DATA.shore) for (let i = 0; i + 3 < w.length; i += 2) wall(w[i], w[i + 1], w[i + 2], w[i + 3]);

function push(o, r) {
  for (let n = 0; n < 2; n++) for (const [x1, z1, x2, z2] of grid.get(key(Math.floor(o.x / S), Math.floor(o.z / S))) || []) {
    const dx = x2 - x1, dz = z2 - z1, t = clamp(((o.x - x1) * dx + (o.z - z1) * dz) / (dx * dx + dz * dz || 1), 0, 1), ex = o.x - x1 - dx * t, ez = o.z - z1 - dz * t, d = Math.hypot(ex, ez);
    if (d < r && d > 1e-6) { o.x += ex / d * (r - d); o.z += ez / d * (r - d); }
  }
}
/** Is this point inside a house? Then you may not land there on foot. */
function inHouse(x, y) {
  return DATA.walls.some(w => {
    if (Math.abs(w[1] - x) > 150 || Math.abs(w[2] - y) > 150) return false;
    let odd = false;
    for (let i = 1, j = w.length - 2; i < w.length; j = i, i += 2) if ((w[i + 1] > y) !== (w[j + 1] > y) && x < (w[j] - w[i]) * (y - w[i + 1]) / (w[j + 1] - w[i + 1]) + w[i]) odd = !odd;
    return odd;
  });
}
/** The nearest free place on the ground. */
export function freeSpot(x, y) {
  for (let r = 0; r < 120; r += 3) for (let a = 0; a < (r ? 12 : 1); a++) {
    const px = clamp(x + r * Math.cos(a * 0.524), X0 + 3, X1 - 3), py = clamp(y + r * Math.sin(a * 0.524), Y0 + 3, Y1 - 3);
    if (!inHouse(px, py)) { const o = { x: px, z: -py }; push(o, 0.6); return [o.x, -o.z]; }
  }
  return [x, y];
}

// ------------------------------------------------------------------ keys, mouse, touch
const keys = new Set(), KEY = { ArrowUp: 'KeyW', ArrowDown: 'KeyS' };
const typing = e => /INPUT|TEXTAREA|SELECT/.test(e.target.tagName) || document.querySelector('dialog[open]');
addEventListener('keydown', e => { if (typing(e) || e.metaKey || e.ctrlKey || e.altKey) return; const k = KEY[e.code] || e.code; keys.add(k); if (/^(Arrow|Space)/.test(e.code) && e.target === document.body) e.preventDefault(); });
addEventListener('keyup', e => { keys.delete(KEY[e.code] || e.code); if (e.code.startsWith('Shift')) { keys.delete('ShiftLeft'); keys.delete('ShiftRight'); } });
addEventListener('blur', () => keys.clear());

const view = document.getElementById('view'), stick = document.getElementById('stick'), knob = stick.firstElementChild;
const drag = new Map(), pad = { id: null, x: 0, y: 0, fx: 0, fz: 0 };
export const lift = { v: 0 };
view.addEventListener('pointerdown', e => {
  view.setPointerCapture(e.pointerId);
  if (e.pointerType === 'touch' && e.clientX < innerWidth * 0.45 && pad.id === null) {
    Object.assign(pad, { id: e.pointerId, x: e.clientX, y: e.clientY });
    stick.style.transform = `translate(${e.clientX}px, ${e.clientY}px)`; stick.classList.add('on');
  } else drag.set(e.pointerId, [e.clientX, e.clientY]);
  view.classList.add('drag');
  document.activeElement && document.activeElement.blur && document.activeElement.blur();
});
view.addEventListener('pointermove', e => {
  if (e.pointerId === pad.id) {
    let x = e.clientX - pad.x, y = e.clientY - pad.y; const d = Math.hypot(x, y) || 1, k = Math.min(1, 52 / d); x *= k; y *= k;
    knob.style.transform = `translate(${x}px, ${y}px)`; pad.fx = x / 52; pad.fz = y / 52; me.busy = null;
    return;
  }
  const l = drag.get(e.pointerId); if (!l) return;
  const k = (e.pointerType === 'touch' ? 0.0052 : 0.0034) * camera.fov / 58;
  me.yaw += (e.clientX - l[0]) * k; me.pitch = clamp(me.pitch + (e.clientY - l[1]) * k, -1.5, 1.5);
  l[0] = e.clientX; l[1] = e.clientY; me.moved++; me.busy = null;
});
const up = e => {
  if (e.pointerId === pad.id) { Object.assign(pad, { id: null, fx: 0, fz: 0 }); stick.classList.remove('on'); knob.style.transform = ''; }
  drag.delete(e.pointerId); if (!drag.size) view.classList.remove('drag');
};
view.addEventListener('pointerup', up); view.addEventListener('pointercancel', up);
let roll = 0;
view.addEventListener('wheel', e => { e.preventDefault(); me.busy = null; if (me.mode === 'fly') roll -= clamp(e.deltaY, -120, 120) * (e.ctrlKey ? 0.05 : 0.014); }, { passive: false });

// ------------------------------------------------------------------ going somewhere
export const look = (x, y, h, tx, ty, th) => ({ x, y: h, z: -y, yaw: Math.atan2(-(tx - x), ty - y), pitch: Math.atan2(th - h, Math.hypot(tx - x, ty - y)) });
export function stand(t) { Object.assign(me, t, { vx: 0, vy: 0, vz: 0, busy: null }); }
/** A soft flight to a place. High up when it is far, so that you see where you go. */
export function travel(to, mode, done) {
  const d = Math.hypot(to.x - me.x, to.z - me.z), from = { x: me.x, y: me.y, z: me.z, yaw: me.yaw, pitch: me.pitch };
  setMode(mode);
  if (calm || d > 3e3 && document.hidden) { stand(to); done && done(); return; }
  let turn = (to.yaw - from.yaw) % (Math.PI * 2); if (turn > Math.PI) turn -= Math.PI * 2; if (turn < -Math.PI) turn += Math.PI * 2;
  me.busy = { from, to, turn, d, t: 0, long: clamp(1.3 + d / 420, 1.3, 5), high: d < 40 ? 0 : Math.min(230, 12 + d * 0.16), done };
}
export function setMode(m) { if (m === me.mode) return; me.mode = m; listen.forEach(f => f(m)); }

const soft = u => u * u * u * (u * (u * 6 - 15) + 10), f = new T.Vector3();
export function move(dt) {
  const key = k => keys.has(k);
  if (me.busy) {
    const b = me.busy; b.t += dt;
    if (['KeyW', 'KeyA', 'KeyS', 'KeyD', 'KeyQ', 'KeyE'].some(key)) me.busy = null;
    else {
      const u = soft(Math.min(1, b.t / b.long)), a = Math.sin(Math.PI * u);
      me.x = b.from.x + (b.to.x - b.from.x) * u; me.z = b.from.z + (b.to.z - b.from.z) * u;
      me.y = b.from.y + (b.to.y - b.from.y) * u + b.high * a;
      me.yaw = b.from.yaw + b.turn * u; me.pitch = b.from.pitch + (b.to.pitch - b.from.pitch) * u - Math.min(0.5, b.high / 300) * a;
      if (b.t >= b.long) { me.busy = null; b.done && b.done(); }
    }
  }
  if (!me.busy) {
    const walk = me.mode === 'walk', fast = key('ShiftLeft') || key('ShiftRight');
    if (key('ArrowLeft')) me.yaw += dt * 1.6;
    if (key('ArrowRight')) me.yaw -= dt * 1.6;
    let fx = (key('KeyD') ? 1 : 0) - (key('KeyA') ? 1 : 0) + pad.fx, fz = (key('KeyS') ? 1 : 0) - (key('KeyW') ? 1 : 0) + pad.fz;
    const l = Math.hypot(fx, fz); if (l > 1) { fx /= l; fz /= l; }
    const v = walk ? (fast ? 12 : 5) : clamp(me.y * 0.9, 9, 150) * (fast ? 3 : 1), cy = Math.cos(me.yaw), sy = Math.sin(me.yaw), cp = walk ? 1 : Math.cos(me.pitch), sp = walk ? 0 : Math.sin(me.pitch);
    if (roll) { fz -= roll; roll *= Math.exp(-dt * 9); if (Math.abs(roll) < 0.01) roll = 0; }
    const h = walk ? 0 : (key('KeyE') || key('Space') ? 1 : 0) - (key('KeyQ') ? 1 : 0) + lift.v, k = 1 - Math.exp(-dt * (walk ? 11 : 5));
    f.set((cy * fx + sy * cp * fz) * v, (-sp * fz + h * 0.8) * v, (-sy * fx + cy * cp * fz) * v);
    me.vx += (f.x - me.vx) * k; me.vy += (f.y - me.vy) * k; me.vz += (f.z - me.vz) * k;
    if (walk) {
      const o = { x: me.x, z: me.z }, steps = Math.max(1, Math.ceil(Math.hypot(me.vx, me.vz) * dt / 0.25));
      for (let i = 0; i < steps; i++) { o.x += me.vx * dt / steps; o.z += me.vz * dt / steps; push(o, 0.45); }
      me.moved += Math.hypot(o.x - me.x, o.z - me.z); me.x = clamp(o.x, X0 + 1, X1 - 1); me.z = clamp(o.z, -Y1 + 1, -Y0 - 1);
      me.y += (EYE - me.y) * (1 - Math.exp(-dt * 6));
    } else {
      me.x = clamp(me.x + me.vx * dt, X0 - 300, X1 + 300); me.z = clamp(me.z + me.vz * dt, -Y1 - 300, -Y0 + 300); me.y = clamp(me.y + me.vy * dt, 1.2, 900);
      me.moved += Math.hypot(me.vx, me.vy, me.vz) * dt;
    }
  }
  me.pitch = clamp(me.pitch, -1.5, 1.5);
  const step = me.mode === 'walk' && !me.busy ? Math.sin(me.moved * 2.1) * 0.022 * Math.min(1, Math.hypot(me.vx, me.vz) / 4) : 0;
  camera.position.set(me.x, me.y + step, me.z);
  camera.rotation.set(me.pitch, me.yaw, 0, 'YXZ');
  const near = clamp(me.y * 0.03, 0.12, 6);
  if (Math.abs(near - camera.near) > camera.near * 0.15) { camera.near = near; camera.updateProjectionMatrix(); }
  camera.updateMatrixWorld();
}
