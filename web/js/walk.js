// Moving through the city: on foot, in a vehicle or in the air, and where the camera stands. Mouse, keys and touch.
import * as T from '../lib/three.bundle.js';
import { camera } from './scene.js';
import { DATA } from './city.js';
import { free, inHouse, outOfBox, push } from './solid.js';
import { KINDS, fleet } from './traffic.js';
import { ride, step } from './drive.js';
import * as IN from './inside.js';

export const EYE = 1.68;
/** x, y, z: your eyes. yaw 0 looks north. view: which camera (see VIEWS). */
export const me = { mode: 'fly', x: 0, y: 60, z: 0, yaw: 0, pitch: 0, vx: 0, vy: 0, vz: 0, moved: 0, busy: null, view: 0, turn: 0, step: 0, pace: 0, gas: 0, bump: false };
export const VIEWS = { walk: ['Through your eyes', 'From behind'], drive: ['From behind', 'From the driver\'s seat', 'From above'], fly: ['Free', 'Straight down'] };
const seen = { walk: 0, drive: 0, fly: 0 };
export function nextView() { seen[me.mode] = (seen[me.mode] + 1) % VIEWS[me.mode].length; me.view = seen[me.mode]; if (me.mode === 'fly') me.pitch = me.view ? -1.5 : -0.4; if (me.mode === 'drive') me.pitch = 0; back.r = 0; return VIEWS[me.mode][me.view]; }
const [X0, Y0, X1, Y1] = DATA.box, calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
const clamp = (v, a, b) => Math.max(a, Math.min(b, v)), round = a => Math.atan2(Math.sin(a), Math.cos(a)), listen = [];
export const onMode = f => listen.push(f);

/** The nearest free place on the ground. */
export function freeSpot(x, y) {
  for (let r = 0; r < 120; r += 3) for (let a = 0; a < (r ? 12 : 1); a++) {
    const px = clamp(x + r * Math.cos(a * 0.524), X0 + 3, X1 - 3), py = clamp(y + r * Math.sin(a * 0.524), Y0 + 3, Y1 - 3);
    if (inHouse(px, py) || IN.buildings.some(b => IN.away(b, px, -py) < (b.id === 'uiu' ? 1 : 0.5))) continue;
    const o = { x: px, z: -py }; if (push(o, 0.6) < 1.5) return [o.x, -o.z];
  }
  return [x, y];
}

// ------------------------------------------------------------------ keys, mouse, touch
const keys = new Set(), KEY = { ArrowUp: 'KeyW', ArrowDown: 'KeyS' };
export const typing = e => /INPUT|TEXTAREA|SELECT/.test(e.target.tagName) || document.querySelector('dialog[open]');
addEventListener('keydown', e => { if (typing(e) || e.metaKey || e.ctrlKey || e.altKey) return; const k = KEY[e.code] || e.code; keys.add(k); if (/^(Arrow|Space)/.test(e.code) && e.target === document.body) e.preventDefault(); });
addEventListener('keyup', e => { keys.delete(KEY[e.code] || e.code); if (e.code.startsWith('Shift')) { keys.delete('ShiftLeft'); keys.delete('ShiftRight'); } });
addEventListener('blur', () => keys.clear());
/** Buttons on the screen press the same keys. */
export function hold(button, code) {
  button.addEventListener('pointerdown', e => { e.preventDefault(); button.setPointerCapture(e.pointerId); keys.add(code); button.classList.add('down'); me.busy = null; });
  for (const k of ['pointerup', 'pointercancel', 'lostpointercapture']) button.addEventListener(k, () => { keys.delete(code); button.classList.remove('down'); });
  button.addEventListener('contextmenu', e => e.preventDefault());
}

const view = document.getElementById('view'), stick = document.getElementById('stick'), knob = stick.firstElementChild;
const drag = new Map(), pad = { id: null, x: 0, y: 0, fx: 0, fz: 0 }; let looked = 0;
view.addEventListener('pointerdown', e => {
  view.setPointerCapture(e.pointerId);
  if (e.pointerType === 'touch' && e.clientX < innerWidth * 0.45 && pad.id === null && me.mode !== 'drive') {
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
  me.yaw += (e.clientX - l[0]) * k; me.pitch = clamp(me.pitch + (e.clientY - l[1]) * k, -1.5, 1.5); looked = 2.2;
  l[0] = e.clientX; l[1] = e.clientY; me.moved++; me.busy = null;
});
const up = e => {
  if (e.pointerId === pad.id) { Object.assign(pad, { id: null, fx: 0, fz: 0 }); stick.classList.remove('on'); knob.style.transform = ''; }
  drag.delete(e.pointerId); if (!drag.size) view.classList.remove('drag');
};
view.addEventListener('pointerup', up); view.addEventListener('pointercancel', up);
let roll = 0, zoom = 1;
view.addEventListener('wheel', e => { e.preventDefault(); me.busy = null; if (me.mode === 'fly') roll -= clamp(e.deltaY, -120, 120) * (e.ctrlKey ? 0.05 : 0.014); else zoom = clamp(zoom * (1 + clamp(e.deltaY, -120, 120) * 0.0012), 0.55, 2.4); }, { passive: false });

// ------------------------------------------------------------------ going somewhere
export const look = (x, y, h, tx, ty, th) => ({ x, y: h, z: -y, yaw: Math.atan2(-(tx - x), ty - y), pitch: Math.atan2(th - h, Math.hypot(tx - x, ty - y)) });
export function stand(t) { Object.assign(me, t, { vx: 0, vy: 0, vz: 0, busy: null }); }
/** A soft flight to a place. High up when it is far, so that you see where you go. */
export function travel(to, mode, done) {
  const from = { x: camera.position.x, y: camera.position.y, z: camera.position.z, yaw: me.yaw, pitch: me.pitch }, d = Math.hypot(to.x - from.x, to.z - from.z);
  IN.leave(); setMode(mode); Object.assign(me, { x: from.x, y: from.y, z: from.z });
  if (calm || d > 3e3 && document.hidden) { stand(to); done && done(); return; }
  me.busy = { from, to, turn: round(to.yaw - from.yaw), d, t: 0, long: clamp(1.3 + d / 420, 1.3, 5), high: d < 40 ? 0 : Math.min(230, 12 + d * 0.16), done };
}
export function setMode(m) { me.busy = null; if (m === me.mode) return; me.mode = m; me.view = seen[m]; back.r = 0; listen.forEach(f => f(m)); }

const soft = u => u * u * u * (u * (u * 6 - 15) + 10), f = new T.Vector3(), back = { r: 0, yaw: 0 };
export function move(dt) {
  const key = k => keys.has(k) ? 1 : 0; me.gas = 0;
  if (me.busy) {
    const b = me.busy; b.t += dt;
    if (['KeyW', 'KeyA', 'KeyS', 'KeyD', 'KeyQ', 'KeyE'].some(key)) { me.busy = null; if (me.mode === 'walk') { const [x, y] = freeSpot(b.to.x, -b.to.z); stand({ ...b.to, x, z: -y }); } }
    else {
      const u = soft(Math.min(1, b.t / b.long)), a = Math.sin(Math.PI * u);
      me.x = b.from.x + (b.to.x - b.from.x) * u; me.z = b.from.z + (b.to.z - b.from.z) * u;
      me.y = b.from.y + (b.to.y - b.from.y) * u + b.high * a;
      me.yaw = b.from.yaw + b.turn * u; me.pitch = b.from.pitch + (b.to.pitch - b.from.pitch) * u - Math.min(0.5, b.high / 300) * a;
      if (b.t >= b.long) { me.busy = null; b.done && b.done(); }
      show(0); return;
    }
  }
  const fast = key('ShiftLeft') || key('ShiftRight'); looked = Math.max(0, looked - dt);
  if (me.mode === 'drive') {
    const c = ride.car, K = KINDS[c.k], turn = (key('KeyA') || key('ArrowLeft')) - (key('KeyD') || key('ArrowRight')), gas = key('KeyW') - key('KeyS'); me.gas = Math.max(0, gas);
    step(dt, gas, clamp(turn, -1, 1), key('Space'));
    me.moved += Math.abs(c.v) * dt; me.x = c.x; me.z = c.z; me.y = 1.4; me.turn = c.turn;
    // the camera swings behind the car again when you have not looked around for a while
    const want = c.turn - Math.PI / 2 + (c.v < -0.8 && me.view === 0 ? 0 : 0);
    if (me.view === 1) { if (!looked) back.yaw *= Math.exp(-dt * 4); } else if (!looked && Math.abs(c.v) > 0.5) { me.yaw += round(want - me.yaw) * (1 - Math.exp(-dt * 2.6)); me.pitch += (-0.04 - me.pitch) * (1 - Math.exp(-dt * 1.5)); }
    show(dt); return;
  }
  const walk = me.mode === 'walk';
  if (key('ArrowLeft')) me.yaw += dt * 1.6;
  if (key('ArrowRight')) me.yaw -= dt * 1.6;
  let fx = key('KeyD') - key('KeyA') + pad.fx, fz = key('KeyS') - key('KeyW') + pad.fz;
  const l = Math.hypot(fx, fz); if (l > 1) { fx /= l; fz /= l; }
  const room = walk && IN.here.b, v = walk ? (fast ? (room ? 5.5 : 9) : room ? 2.6 : 3.6) : clamp(me.y * 0.9, 9, 150) * (fast ? 3 : 1), down = !walk && me.view === 1, cy = Math.cos(me.yaw), sy = Math.sin(me.yaw), cp = walk || down ? 1 : Math.cos(me.pitch), sp = walk || down ? 0 : Math.sin(me.pitch);
  if (roll) { fz -= roll; roll *= Math.exp(-dt * 9); if (Math.abs(roll) < 0.01) roll = 0; }
  const h = walk ? 0 : (key('KeyE') || key('Space')) - key('KeyQ'), k = 1 - Math.exp(-dt * (walk ? 11 : 5));
  f.set((cy * fx + sy * cp * fz) * v, (-sp * fz + h * 0.8) * v, (-sy * fx + cy * cp * fz) * v);
  me.vx += (f.x - me.vx) * k; me.vy += (f.y - me.vy) * k; me.vz += (f.z - me.vz) * k;
  if (walk) {
    const o = { x: me.x, z: me.z }, steps = Math.max(1, Math.ceil(Math.hypot(me.vx, me.vz) * dt / 0.15)), near = fleet.filter(c => !c.gone && Math.abs(c.x - me.x) < 14 && Math.abs(c.z - me.z) < 14); me.bump = false;
    for (let i = 0; i < steps; i++) {
      const x0 = o.x, z0 = o.z, y0 = IN.footing(x0, z0);
      o.x += me.vx * dt / steps; o.z += me.vz * dt / steps;
      if (!IN.here.b || !IN.here.n) push(o, 0.32);
      for (const c of near) { const K = KINDS[c.k]; if (!IN.here.n && outOfBox(o, 0.32, c.x + Math.cos(c.turn) * K.mid, c.z - Math.sin(c.turn) * K.mid, c.turn, K.L / 2, K.W / 2)) me.bump = true; }
      IN.hold(o, 0.24);
      if (IN.footing(o.x, o.z) - y0 > 0.48 && !IN.here.stair) { o.x = x0; o.z = z0; IN.hold(o, 0.24); }        // too high for a step
    }
    const d = Math.hypot(o.x - me.x, o.z - me.z); me.moved += d; me.x = clamp(o.x, X0 + 1, X1 - 1); me.z = clamp(o.z, -Y1 + 1, -Y0 - 1);
    me.pace += ((dt ? Math.min(9, d / dt) : 0) - me.pace) * Math.min(1, dt * 9); me.step += dt * (me.pace > 0.15 ? 2.2 + me.pace * 1.35 : 0);
    if (me.pace > 0.3) me.turn = Math.atan2(me.vx, me.vz);
    const y = IN.footing(me.x, me.z) + EYE; me.y += (y - me.y) * (1 - Math.exp(-dt * (Math.abs(y - me.y) > 2 ? 30 : 11)));
  } else {
    me.x = clamp(me.x + me.vx * dt, X0 - 300, X1 + 300); me.z = clamp(me.z + me.vz * dt, -Y1 - 300, -Y0 + 300); me.y = clamp(me.y + me.vy * dt, 1.2, 900);
    me.moved += Math.hypot(me.vx, me.vy, me.vz) * dt;
  }
  show(dt);
}

// ------------------------------------------------------------------ the camera
const eye = new T.Vector3();
/** Puts the camera r metres behind a point, nearer when a wall is in between. */
function behind(x, y, z, r, yaw, pitch, dt) {
  const cp = Math.cos(pitch), dx = Math.sin(yaw) * cp, dz = Math.cos(yaw) * cp, inner = IN.here.b && IN.here.n >= 0 && me.mode === 'walk' && IN.away(IN.here.b, x, z) === 0;
  let k = inner ? 1 : free(x, z, x + dx * r, z + dz * r, me.mode === 'drive') - 0.35 / r; k = clamp(k, 0.12, 1);
  const want = r * k; back.r = !back.r || want < back.r ? want : back.r + (want - back.r) * (1 - Math.exp(-dt * 3));
  eye.set(x + dx * back.r, Math.max(0.35, y - Math.sin(pitch) * back.r), z + dz * back.r);
}
function show(dt) {
  me.pitch = clamp(me.pitch, -1.5, 1.5);
  let pitch = me.pitch, yaw = me.yaw, tilt = 0, near = 0.1;
  if (me.mode === 'drive' && !me.busy) {
    const c = ride.car, K = KINDS[c.k], big = Math.max(K.L, 3.4); c.hide = me.view === 1;
    if (me.view === 0) { pitch = clamp(me.pitch - 0.30, -1.3, 0.05); behind(c.x, 0.5 + K.H * 0.5, c.z, (4.0 + big * 0.98) * zoom, yaw, pitch, dt); near = 0.2; }
    else if (me.view === 1) { const cs = Math.cos(c.turn), sn = Math.sin(c.turn), q = K.L * (c.k === 'bus' || c.k === 'fire' ? 0.40 : 0.12), side = c.k === 'rickshaw' || c.k === 'cng' || c.k === 'auto' ? 0 : -K.W * 0.18; eye.set(c.x + cs * q - sn * side, K.H * (K.H > 2.4 ? 0.62 : 0.80) + 0.02, c.z - sn * q - cs * side); if (looked) back.yaw = round(me.yaw - (c.turn - Math.PI / 2)); else me.yaw = c.turn - Math.PI / 2 + back.yaw; yaw = me.yaw; pitch = clamp(me.pitch - 0.05, -0.7, 0.6); tilt = -c.wheel * Math.min(1, Math.abs(c.v) / 14) * 0.03; }
    else { eye.set(c.x, 34 * zoom + Math.abs(c.v) * 0.9, c.z); pitch = -Math.PI / 2 + 0.0001; near = 1; }
    if (ride.bump) eye.y += Math.sin(performance.now() * 0.06) * ride.bump * 0.05;
  } else if (me.mode === 'walk' && me.view === 1 && !me.busy) { const inner = IN.here.b && IN.away(IN.here.b, me.x, me.z) === 0; pitch = clamp(me.pitch - 0.10, -1.2, 0.5); behind(me.x, me.y - 0.12, me.z, (inner ? 1.7 : 3.3) * zoom, yaw, pitch, dt); }
  else { eye.set(me.x, me.y + (me.mode === 'walk' && !me.busy ? Math.sin(me.step * 2) * 0.02 * Math.min(1, me.pace / 3) : 0), me.z); near = me.mode === 'walk' && !me.busy ? 0.08 : clamp(me.y * 0.03, 0.12, 6); }
  camera.position.copy(eye); camera.rotation.set(pitch, yaw, tilt, 'YXZ');
  if (Math.abs(near - camera.near) > camera.near * 0.15) { camera.near = near; camera.updateProjectionMatrix(); }
  camera.updateMatrixWorld();
}
