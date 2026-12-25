// People on the footpaths, on the field of UIU and inside. The bodies are the CC0 MakeHuman people of the ResQ City app; here all copies are drawn at once
// and the graphics card bends knees and elbows.
import * as T from '../lib/three.bundle.js';
import { NEW, camera, quality, scene } from './scene.js';
import { LIVE } from './city.js';
import { fleet, shade } from './traffic.js';
import { lit } from './materials.js';

const bytes = b => Uint8Array.from(atob(b), c => c.charCodeAt(0)).buffer, pick = l => l[Math.floor(Math.random() * l.length)];
const SKIN = [0xc08a60, 0xb27a54, 0xa56f4a, 0x9a6643, 0xc89a72, 0x8a5a3c], SHIRT = [0xf0efe9, 0x2f4d74, 0x7a2f2f, 0x2f6b4d, 0x20242a, 0x8fa8c0, 0xc9b48c, 0x51606b, 0x9c4a2a, 0x5c4b7a, 0xb9c7b0], PANTS = [0x23272e, 0x2f3b4d, 0x4a4238, 0x6b6250, 0x1d2836, 0x55595c], KAMEEZ = [0xb8325a, 0x2a7f8e, 0xc7772b, 0x6b3f8f, 0x2f7d4f, 0xd9c9a8, 0x274b8f, 0xa83a3a], ORNA = [0xf0d9a0, 0xf6f1e6, 0xe58aa5, 0x9fd3c9, 0xe9b44c];
const body = {}, MAX = [46, 420];

const BONES = `
attribute vec4 aBone, aWeight; attribute float aPart; attribute vec4 iMove; attribute vec3 iSkin, iShirt, iPants, iOrna;
uniform vec3 uJoint[10]; varying vec3 vTone; varying float vRoomLight;
vec3 bend(vec3 p, vec3 j, float a, float m) { p -= j * m; float c = cos(a), s = sin(a); return vec3(p.x, p.y * c - p.z * s, p.y * s + p.z * c) + j * m; }
vec3 posed(vec3 p, float m) {
  float s = sin(iMove.x), run = clamp((iMove.y - 3.0) / 3.5, 0.0, 1.0), on = step(0.05, iMove.y), low = mod(iMove.w, 2.0), sit = max(iMove.z, low); vec3 r = vec3(0.0);      // low: sits on the carpet, on his heels
  float fall = m * (on * abs(s) * (0.015 + run * 0.035) - sit * (uJoint[0].y - mix(0.56, 0.27, low)));
  for (int k = 0; k < 4; k++) {
    float w = aWeight[k]; if (w < 0.004) continue;
    int i = int(aBone[k] + 0.5); vec3 q = p; bool left = i == 3 || i == 5 || i == 7 || i == 9; float d = left ? -s : s, go = cos(iMove.x) * (left ? -1.0 : 1.0);
    if (i >= 2 && i <= 5) {
      if (i > 3) q = bend(q, uJoint[i], mix(-on * (0.12 + run * 1.25) - 0.08, mix(-0.62, -0.95, low), sit), m);
      q = bend(q, uJoint[left ? 3 : 2], mix(d * (0.36 + run * 0.6) * on, mix(-0.62, -0.28, low), sit), m);
    } else if (i > 5) {
      if (i > 7) q = bend(q, uJoint[i], mix(on * (max(0.0, -go) * (0.75 + run * 0.95) + 0.08 + run * 0.15), mix(1.45, 2.86, low), sit), m);
      q = bend(q, uJoint[left ? 7 : 6], mix(-d * (0.42 + run * 0.42) * on - run * 0.12 * on, mix(-1.45, -1.42, low), sit), m);
    }
    r += w * q;
  }
  r = bend(r, uJoint[0], on * (0.03 + run * 0.14), m); r.y += fall; return r;
}
vec3 toneOf(int k) {
  if (k == 0) return iSkin; if (k == 1) return vec3(1.0); if (k == 2) return vec3(0.055, 0.04, 0.034); if (k == 3 || k == 4 || k == 13) return iShirt;
  if (k == 5) return iOrna; if (k == 6) return iPants * 1.1; if (k == 7) return vec3(0.055, 0.045, 0.04); return vec3(0.02);
}
`;
async function load() {
  const D = await fetch('models/people.json' + NEW).then(r => { if (!r.ok) throw new Error('people.json: HTTP ' + r.status); return r.json(); });
  for (const kind of ['male', 'female']) {
    const d = D[kind], map = new T.Texture(); map.colorSpace = T.SRGBColorSpace; map.anisotropy = 4;
    const im = new Image(); im.src = d.tex; im.decode().then(() => { map.image = im; map.needsUpdate = true; });
    const mat = new T.MeshLambertMaterial({ map });
    mat.onBeforeCompile = s => {
      lit(s);
      s.uniforms.uJoint = { value: d.j.map(v => new T.Vector3(...v)) };
      s.vertexShader = s.vertexShader.replace('void main() {', BONES + 'void main() {').replace('#include <beginnormal_vertex>', 'vec3 objectNormal = posed(normal, 0.0);').replace('#include <begin_vertex>', 'vec3 transformed = posed(position, 1.0); vTone = toneOf(int(aPart + 0.5)); vRoomLight = step(1.5, iMove.w);');
      s.fragmentShader = s.fragmentShader.replace('void main() {', 'varying vec3 vTone; varying float vRoomLight;\nvoid main() {').replace('#include <lights_fragment_end>', '#include <lights_fragment_end>\nreflectedLight.indirectDiffuse += diffuseColor.rgb * vec3(1.0, 0.93, 0.80) * vRoomLight * (0.10 + 0.32 * uNight);').replace('#include <map_fragment>', '#include <map_fragment>\ndiffuseColor.rgb *= vTone * 1.12;');
    };
    body[kind] = d.lv.map((l, lod) => {
      const g = new T.InstancedBufferGeometry(), p = new Int16Array(bytes(l.p)), n = MAX[lod], idx = new Uint16Array(bytes(l.i)), keep = []; let at = 0;
      l.cuts.forEach((c, k) => { if (k === 0 || k === 7 || k === 8) for (let i = at * 3; i < (at + c) * 3; i++) keep.push(idx[i]); at += c; });
      g.setAttribute('position', new T.BufferAttribute(Float32Array.from(p, v => v / 10000), 3)); g.setAttribute('normal', new T.BufferAttribute(new Int8Array(bytes(l.nm)), 3, true)); g.setAttribute('uv', new T.BufferAttribute(new Uint16Array(bytes(l.uv)), 2, true));
      g.setAttribute('aBone', new T.BufferAttribute(new Uint8Array(bytes(l.si)), 4)); g.setAttribute('aWeight', new T.BufferAttribute(new Uint8Array(bytes(l.sw)), 4, true)); g.setAttribute('aPart', new T.BufferAttribute(new Uint8Array(bytes(l.r)), 1));
      g.setIndex(keep);
      const inst = {}; for (const [k, size] of [['iMove', 4], ['iSkin', 3], ['iShirt', 3], ['iPants', 3], ['iOrna', 3]]) g.setAttribute(k, inst[k] = new T.InstancedBufferAttribute(new Float32Array(n * size), size));
      const o = new T.InstancedMesh(g, mat, n); o.frustumCulled = false; o.receiveShadow = true; o.count = 0; scene.add(o);
      return { o, inst, n: 0, max: n };
    });
  }
}
const seen = new Map(), col = new T.Color(), tone = h => { let c = seen.get(h); if (!c) { col.setHex(h); seen.set(h, c = [col.r, col.g, col.b]); } return c; };
/** One person for this picture. p: { kind, skin, shirt, pants, orna }; a: turned round the upright axis (0 looks to +z). */
export function person(p, x, y, z, a, phase, speed, sit, d, low = 0, room = 0) {
  const L = body[p.kind]; if (!L) return; const q = d < 16 && L[0].n < L[0].max ? L[0] : L[1]; if (q.n >= q.max) return;
  const m = q.o.instanceMatrix.array, i = q.n * 16, c = Math.cos(a), s = Math.sin(a);
  m[i] = c; m[i + 1] = 0; m[i + 2] = -s; m[i + 3] = 0; m[i + 4] = 0; m[i + 5] = 1; m[i + 6] = 0; m[i + 7] = 0; m[i + 8] = s; m[i + 9] = 0; m[i + 10] = c; m[i + 11] = 0; m[i + 12] = x; m[i + 13] = y; m[i + 14] = z; m[i + 15] = 1;
  const v = q.inst.iMove.array, j = q.n * 4, k = q.n * 3; v[j] = phase; v[j + 1] = speed; v[j + 2] = sit; v[j + 3] = low + 2 * room;
  q.inst.iSkin.array.set(tone(p.skin), k); q.inst.iShirt.array.set(tone(p.shirt), k); q.inst.iPants.array.set(tone(p.pants), k); q.inst.iOrna.array.set(tone(p.orna), k); q.n++;
  if (!sit && d < 60) shade(x, y + 0.045, z, a, 0.8, 0.8);
}
function done() { for (const k in body) for (const q of body[k]) { q.o.count = q.n; q.o.visible = q.n > 0; if (q.n) { q.o.instanceMatrix.needsUpdate = true; for (const a of Object.values(q.inst)) a.needsUpdate = true; } q.n = 0; } }
const looks = (r = Math.random()) => r < 0.32 ? (s => ({ kind: 'female', shirt: s, pants: pick([s, 0xf0ead8, 0x26262e]), orna: pick(ORNA), skin: pick(SKIN) }))(pick(KAMEEZ)) : { kind: 'male', shirt: pick(SHIRT), pants: pick(PANTS), orna: 0xffffff, skin: pick(SKIN) };
export const LOOKS = Array.from({ length: 97 }, () => looks());
/** You, when you look at yourself from behind. */
export const self = { kind: 'male', shirt: 0xd8702a, pants: 0x27313f, orna: 0xffffff, skin: 0xb27a54 };

// ------------------------------------------------------------------ rings on which they walk
const rings = [];
function ring(f, i0, per, speed, shuffle) {
  const p = []; for (let i = i0; i < f.length; i += 2) p.push([f[i], -f[i + 1]]); p.push(p[0]);
  const cum = [0]; for (let i = 1; i < p.length; i++) cum.push(cum[i - 1] + Math.hypot(p[i][0] - p[i - 1][0], p[i][1] - p[i - 1][1]));
  const L = cum[cum.length - 1], n = Math.max(shuffle ? 1 : 0, Math.floor(L / per + Math.random())), xs = p.map(q => q[0]), zs = p.map(q => q[1]);
  if (!n || L < 4) return;
  rings.push({ p, cum, L, box: [Math.min(...xs), Math.min(...zs), Math.max(...xs), Math.max(...zs)], who: Array.from({ length: n }, () => ({ s: Math.random() * L, v: (0.85 + Math.random() * 0.6) * speed, way: Math.random() < 0.5 ? 1 : -1, look: pick(LOOKS), ph: Math.random() * 6, dx: 0, dz: 0, i: 0 })) });
}
function build() {
  for (const f of LIVE.strolls) { const x = f[1], busy = x < -1250 ? 3.2 : x < -700 ? 1.6 : x > 850 && f[2] < 140 && f[2] > -260 ? 1.8 : 1; ring(f, 1, (f[0] ? 34 : 52) / busy, 1.12, false); }
  // the field of UIU: a game of football, and somebody who runs round it
  const F = LIVE.field.slice(0, 4).sort((a, b) => a[1] - b[1]), [a, b] = F.slice(0, 2).sort((p, q) => p[0] - q[0]), [c, d] = F.slice(2).sort((p, q) => p[0] - q[0]), at = (u, v) => [0, 1].map(k => (a[k] * (1 - u) + b[k] * u) * (1 - v) + (c[k] * (1 - u) + d[k] * u) * v);
  for (let i = 0; i < 16; i++) { const u = 0.2 + (i % 4) * 0.2, v = 0.16 + Math.floor(i / 4) * 0.22, l = []; for (let k = 0; k < 14; k++) { const w = k / 14 * Math.PI * 2; l.push(...at(u + Math.cos(w + i) * 0.07 + Math.sin(2 * w) * 0.03, v + Math.sin(w + i * 2) * 0.055 + Math.cos(3 * w) * 0.012)); } ring(l, 0, 1e6, 2.9 + i % 3 * 0.5, true); }
  for (let i = 0; i < 3; i++) ring([...at(0.05, 0.03), ...at(0.95, 0.03), ...at(0.95, 0.97), ...at(0.05, 0.97)], 0, 1e6, 2.6, true);
}
/** Steps aside: car = { x, z, turn, half, side } or you on foot { x, z }. */
export function draw(now, you, guests, inBuilding) {
  if (!body.female) return;
  const time = now / 1000, { x, y, z } = camera.position, far = [90, 150, 230][quality.level], up = Math.max(0, y - 20), dt = Math.min(0.1, time - (draw.t || time)); draw.t = time;
  if (up < far && !inBuilding) for (const r of rings) {
    const b = r.box; if (Math.max(b[0] - x, 0, x - b[2]) > far || Math.max(b[1] - z, 0, z - b[3]) > far) continue;
    for (const w of r.who) {
      let s = (w.s + w.way * w.v * time) % r.L; if (s < 0) s += r.L;
      let i = w.i; if (!(r.cum[i] <= s && s <= r.cum[i + 1])) { let lo = 0, hi = r.cum.length - 1; while (hi - lo > 1) { const m = (lo + hi) >> 1; if (r.cum[m] <= s) lo = m; else hi = m; } i = w.i = lo; }
      const u = (s - r.cum[i]) / (r.cum[i + 1] - r.cum[i] || 1), p = r.p[i], q = r.p[i + 1], dx = q[0] - p[0], dz = q[1] - p[1]; let px = p[0] + dx * u, pz = p[1] + dz * u;
      const d = Math.hypot(px - x, pz - z, up); if (d > far) continue;
      if (you && Math.abs(px - you.x) < 7 && Math.abs(pz - you.z) < 7) {
        const o = { x: px + w.dx, z: pz + w.dz };
        if (you.half) { const c = Math.cos(you.turn), sn = Math.sin(you.turn), ex = o.x - you.x, ez = o.z - you.z, f = ex * c - ez * sn, l = -ex * sn - ez * c, room = you.side + 0.75; if (Math.abs(f) < you.half + 1.2 + Math.abs(you.v) * 0.25 && Math.abs(l) < room) { const k = Math.sign(l || 1) * (room - Math.abs(l)) * Math.min(1, dt * 14); o.x += -sn * k; o.z += -c * k; } }
        else { const e = Math.hypot(o.x - you.x, o.z - you.z); if (e < 0.75 && e > 1e-3) { const k = (0.75 - e) * Math.min(1, dt * 10); o.x += (o.x - you.x) / e * k; o.z += (o.z - you.z) / e * k; } }
        w.dx = o.x - px; w.dz = o.z - pz;
      }
      const back = Math.exp(-dt * 0.5); w.dx *= back; w.dz *= back; px += w.dx; pz += w.dz;
      let a = Math.atan2(dx * w.way, dz * w.way); if (w.a === undefined) w.a = a; let t = a - w.a; t = Math.atan2(Math.sin(t), Math.cos(t)); w.a += t * Math.min(1, dt * 6);
      person(w.look, px, 0.02, pz, w.a, w.ph + time * (2.2 + w.v * 1.35), w.v, 0, d);
    }
  }
  for (const g of guests) { const d = Math.hypot(g.x - x, g.y - y, g.z - z); if (d < (g.man ? 60 : 38)) person(g.man ? MEN[g.id % MEN.length] : LOOKS[g.id % 97], g.x, g.y, g.z, g.a, g.id, 0, g.sit, d, g.low || 0, 1); }
}
const MEN = LOOKS.filter(p => p.kind === 'male');
/** Who sits in the open vehicles: [metres to the front, to the left, height of the seat above an ordinary chair, turned, how often]. The first one drives. */
const RIDERS = { rickshaw: [[0.30, 0, 0.46, 0, 1], [-0.62, 0.17, 0.34, 0, 0.55], [-0.62, -0.2, 0.34, 0, 0.3]], auto: [[0.52, 0, 0.20, 0, 1], [-0.35, 0.34, 0.20, -1, 0.6], [-0.95, 0.34, 0.20, -1, 0.4], [-0.35, -0.34, 0.20, 1, 0.5], [-0.95, -0.34, 0.20, 1, 0.5]], cng: [[0.42, 0, 0.12, 0, 1], [-0.55, 0.25, 0.12, 0, 0.6], [-0.55, -0.25, 0.12, 0, 0.35]] };
export function riders(you) {
  const { x, y, z } = camera.position;
  for (const [n, c] of fleet.entries()) {
    const l = RIDERS[c.k]; if (!l || c.gone || c.hide || c.parked && !c.mine) continue;
    const d = Math.hypot(c.x - x, c.z - z, y); if (d > 55) continue; const cs = Math.cos(c.turn), sn = Math.sin(c.turn);
    l.forEach(([f, left, up, side, often], i) => { if (i && (c.mine || (n * 0.618 + i * 0.37) % 1 > often)) return; person(c.mine ? you : i ? LOOKS[(n * 7 + i * 13) % 97] : MEN[n % MEN.length], c.x + cs * f - sn * left, c.y + up, c.z - sn * f - cs * left, c.turn + Math.PI / 2 + side * Math.PI / 2, 0, 0, 1, d); });
  }
}
export const drawDone = done;
export async function start() { await load(); build(); }
export const total = () => rings.reduce((n, r) => n + r.who.length, 0);
