// Loads the Blender city piece by piece, the nearest piece first, and decides what is shown how far.
import * as T from '../lib/three.bundle.js';
import { NEW, camera, quality, redoShadows, scene } from './scene.js';
import { landmark, material, picture, picturesReady } from './materials.js';
import * as TREES from './trees.js';

const calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
const loader = new T.GLTFLoader().setMeshoptDecoder(T.MeshoptDecoder);
export async function model(name) {
  const r = await fetch('models/' + name + '.glb' + NEW);
  if (!r.ok) throw new Error(name + '.glb: HTTP ' + r.status);
  const g = (await loader.parseAsync(await r.arrayBuffer(), '')).scene;
  g.updateMatrixWorld(true);
  return g;
}

const json = f => fetch('data/' + f + NEW).then(r => { if (!r.ok) throw new Error(f + ': HTTP ' + r.status); return r.json(); });
/** city.json: what stands still. live.json: streets as lanes, walking rings, fences, where the insides are. */
export const [DATA, LIVE] = await Promise.all([json('city.json'), json('live.json')]);
const STATIONS = ['police', 'fire', 'madani', 'unimart', 'campus'];
export const status = { done: 0, all: Object.keys(DATA.tiles).length + 8 + STATIONS.length, failed: 0, busy: 0, quiet: false };
const changed = [];
export const onProgress = f => changed.push(f);
const finish = () => { status.done++; redoShadows(); changed.forEach(f => f(status)); };

/** gltfpack may put a mesh one step below the node with its name. */
const nameOf = (o, top) => { while (o.parent && o !== top && (!o.name || /^mesh_/.test(o.name))) o = o.parent; return o.name; };
export function each(g, f) { const l = []; g.traverse(o => { if (o.isMesh) l.push(o); }); l.forEach(o => f(o, nameOf(o, g))); }

// ------------------------------------------------------------------ things that are shown only up to a distance
const shown = [];                                         // { o, x, z, hx, hz, from, to }: from / to are names in LEVELS or 0
function far(o, box, from, to) { shown.push({ o, x: (box[0] + box[2]) / 2, z: (box[1] + box[3]) / 2, hx: (box[2] - box[0]) / 2, hz: (box[3] - box[1]) / 2, from, to }); }

// ------------------------------------------------------------------ the ground
async function ground() {
  const g = await model('city/ground'), [x0, y0, x1, y1] = DATA.box, R = 9000;
  each(g, (o, n) => {
    o.material = material(o.material.name, n.replace(/^solid.*/, 'solid'));
    o.receiveShadow = true;
    o.matrixAutoUpdate = false;
  });
  scene.add(g);
  // outside the map there is no data: calm, empty land. Under the water: the bed
  const deep = { polygonOffset: true, polygonOffsetFactor: 9, polygonOffsetUnits: 90 };           // never in front of the thin sheets above it
  const land = new T.MeshLambertMaterial({ color: '#a3a58a', ...deep }), bed = new T.Mesh(new T.PlaneGeometry(x1 - x0, y1 - y0), new T.MeshLambertMaterial({ color: '#4d4a3c', ...deep }));
  for (const [a, b, c, d] of [[-R, -R, R, y0], [-R, y1, R, R], [-R, y0, x0, y1], [x1, y0, R, y1]]) {
    const m = new T.Mesh(new T.PlaneGeometry(c - a, d - b), land);
    m.rotation.x = -Math.PI / 2; m.position.set((a + c) / 2, -0.05, -(b + d) / 2);
    scene.add(m);
  }
  bed.rotation.x = -Math.PI / 2; bed.position.y = -4;
  scene.add(bed);
}

// ------------------------------------------------------------------ houses
const tiles = Object.entries(DATA.tiles).map(([id, [x, y]]) => ({ id, x, z: -y, asked: false, g: null, near: [], born: 0 }));
async function tile(q) {
  q.asked = true; status.busy++;
  try {
    const g = await model('city/' + q.id);
    each(g, (o, n) => { o.material = material(o.material.name); o.receiveShadow = true; o.castShadow = n !== 'near'; if (n === 'near') q.near.push(o); });
    await picturesReady();                               // without its picture a wall would be black
    q.g = g; q.born = performance.now();
    if (!calm) g.scale.y = 0.001;
    scene.add(g);
  } catch (e) { status.failed++; console.warn(e.message); }
  status.busy--; finish();
}

// ------------------------------------------------------------------ many copies of the same thing
const M = new T.Matrix4(), Q = new T.Quaternion(), UP = new T.Vector3(0, 1, 0), p = new T.Vector3(), s = new T.Vector3(), CELL = 250;
/** places: [x, y, height, turn, size]; parts: [[geometry, material, colour of copy number i, casts a shadow]] */
function copies(places, parts, from, to, turn = 1) {
  const cells = new Map();
  for (const v of places) { const k = Math.floor(v[0] / CELL) + ',' + Math.floor(v[1] / CELL); if (!cells.has(k)) cells.set(k, []); cells.get(k).push(v); }
  for (const l of cells.values()) {
    const g = new T.Group(), box = [1e9, 1e9, -1e9, -1e9];
    for (const v of l) { box[0] = Math.min(box[0], v[0]); box[1] = Math.min(box[1], -v[1]); box[2] = Math.max(box[2], v[0]); box[3] = Math.max(box[3], -v[1]); }
    for (const [geo, mat, colour, cast] of parts) {
      const im = new T.InstancedMesh(geo, mat, l.length);
      l.forEach((v, i) => {
        im.setMatrixAt(i, M.compose(p.set(v[0], v[2], -v[1]), Q.setFromAxisAngle(UP, v[3] * turn), v[4].length ? s.fromArray(v[4]) : s.setScalar(v[4] || 1)));
        if (colour) im.setColorAt(i, colour(v, i));
      });
      im.castShadow = !!cast; im.receiveShadow = true;
      im.computeBoundingSphere();
      g.add(im);
    }
    g.visible = false;
    scene.add(g);
    far(g, box, from, to);
  }
}
/** Packed files keep numbers small; before a shape is turned they have to be real numbers. */
export function loose(o) {
  const g = new T.BufferGeometry();
  for (const [k, a] of Object.entries(o.geometry.attributes)) {
    const n = k === 'color' ? 3 : a.itemSize, out = new Float32Array(a.count * n);
    for (let i = 0; i < a.count; i++) for (let j = 0; j < n; j++) out[i * n + j] = a.getComponent(i, j);
    g.setAttribute(k, new T.BufferAttribute(out, n));
  }
  g.setIndex(o.geometry.index);
  return g.applyMatrix4(o.matrixWorld);
}

const c = new T.Color(), green = v => c.setHSL(0.22 + (Math.abs(v[0] * 7.13) % 1) * 0.05, 0.22, 0.52 + (Math.abs(v[1] * 3.7) % 1) * 0.2);
async function trees() {
  for (const [k, [shape, size]] of Object.entries(TREES.KINDS)) {
    const l = DATA.put[k].map(v => [v[0], v[1], v[2], v[3], v[4] * size]);
    copies(l, [[TREES.near[shape], TREES.material, green, true]], 0, 'tree');
    copies(l, [[TREES.far[shape], TREES.material, green]], 'tree', 'trees');
  }
}
async function props() {
  const g = await model('city/props'), parts = new Map();
  each(g, (o, n) => { n = n.replace(/_\d+$/, ''); if (!parts.has(n)) parts.set(n, []); parts.get(n).push([loose(o), material(o.material.name, n), null, !/_far$|^bush/.test(n)]); });
  for (const [n, l] of parts) {
    if (n === 'fixed') { for (const [geo, mat] of l) { const m = new T.Mesh(geo, mat); m.castShadow = m.receiveShadow = true; scene.add(m); } continue; }
    const light = /_far$/.test(n), places = DATA.put[light ? n.slice(0, -4) : n] || [];
    copies(places, l, light ? 'tree' : 0, light ? 'trees' : parts.has(n + '_far') ? 'tree' : /^(bush|bench|bin|sign)/.test(n) ? 'small' : 'poles');
  }
  // cables between the poles
  const cells = new Map();
  DATA.wires.forEach(([x1, y1, x2, y2, near], i) => {
    const k = Math.floor(x1 / CELL) + ',' + Math.floor(y1 / CELL), L = Math.hypot(x2 - x1, y2 - y1) || 1, ox = -(y2 - y1) / L, oy = (x2 - x1) / L;
    if (!cells.has(k)) cells.set(k, []);
    (near ? [[-0.75, 8.95], [0.75, 8.95], [0.3, 8.15], [-0.1, 7.2], [0.05, 6.9]] : [[-0.7, 8.95], [0.05, 7.1]]).forEach(([o, z], j) => {
      const sag = 0.4 + ((i * 7 + j * 3) % 10) * 0.05, at = u => [x1 + (x2 - x1) * u + ox * o, z - sag * 4 * u * (1 - u), -(y1 + (y2 - y1) * u + oy * o)];
      for (let n = 0; n < 6; n++) cells.get(k).push(...at(n / 6), ...at((n + 1) / 6));
    });
  });
  const thread = new T.LineBasicMaterial({ color: '#23262a', transparent: true, opacity: 0.6 });
  for (const l of cells.values()) {
    const geo = new T.BufferGeometry().setAttribute('position', new T.Float32BufferAttribute(l, 3)), o = new T.LineSegments(geo, thread);
    geo.computeBoundingBox();
    scene.add(o);
    far(o, [geo.boundingBox.min.x, geo.boundingBox.min.z, geo.boundingBox.max.x, geo.boundingBox.max.z], 0, 'wires');
  }
}

// ------------------------------------------------------------------ the real buildings
const big = Object.entries(DATA.models).map(([id, [x, y, turn, h]]) => ({ id, x, z: -y, h, turn, far: null, near: null, asked: false }));
async function real(b, file) {
  const g = await model(file), done = new Map();
  each(g, o => {
    if (!done.has(o.material)) done.set(o.material, landmark(o.material, !!o.geometry.attributes.color, file === 'uiu'));
    o.material = done.get(o.material);
    o.castShadow = o.receiveShadow = true;
  });
  g.position.set(b.x, b.h, b.z);
  g.rotation.y = -b.turn * Math.PI / 180;
  g.visible = false;
  scene.add(g);
  return g;
}
async function station(id) { const g = await model('city/lm_' + id); each(g, (o, n) => { o.material = material(o.material.name, n === 'glass' ? 'glass' : 'lm_'); o.castShadow = n !== 'glass'; o.receiveShadow = true; }); scene.add(g); }

// ------------------------------------------------------------------ every 0.2 s: what to load next, what to show
let when = 0;
export function choose(now, force) {
  for (const q of tiles) if (q.g && q.g.scale.y < 1) { const u = Math.min(1, (now - q.born) / 900); q.g.scale.y = Math.max(0.001, 1 - (1 - u) ** 3); if (u === 1) redoShadows(); }
  if (!force && now - when < 200) return;
  when = now;
  const L = quality.now, { x, y, z } = camera.position, up = Math.max(0, y - 25);
  let next = null, turned = false;
  for (const q of tiles) {
    const d = Math.hypot(Math.max(0, Math.abs(q.x - x) - 125), Math.max(0, Math.abs(q.z - z) - 125), up);
    if (!q.asked && d < L.view && (!next || d < next.d)) next = { q, d };
    if (q.g) { q.g.visible = d < L.view; for (const o of q.near) o.visible = d < L.near; }
  }
  if (next && status.busy < 3) tile(next.q);
  status.quiet = !next && !status.busy;
  for (const v of shown) {
    const d = Math.hypot(Math.max(0, Math.abs(v.x - x) - v.hx), Math.max(0, Math.abs(v.z - z) - v.hz), up);
    const on = d >= (v.from ? L[v.from] : 0) && d < L[v.to];
    if (on !== v.o.visible) { v.o.visible = on; if (!v.from) turned = true; }
  }
  if (turned) redoShadows();
  for (const b of big) {
    const d = Math.hypot(b.x - x, b.z - z, up), close = d < 420;
    if (close && !b.asked) { b.asked = true; real(b, b.id).then(g => { b.near = g; when = 0; redoShadows(); }, e => console.warn(e.message)); }
    if (b.near) b.near.visible = close;
    if (b.far) b.far.visible = !(close && b.near);
  }
}

export const job = p_ => p_.catch(e => { status.failed++; console.warn(e.message); }).then(finish);
/** Starts everything. The promise is done when the streets are there; houses follow. more: other things to load after that. */
export function start(more = []) {
  picture('city_facade');
  const first = Promise.all([job(ground()), job(trees()), job(props())]).then(picturesReady);
  first.then(() => { more.forEach(f => job(f())); STATIONS.forEach(id => job(station(id))); big.forEach(b => job(real(b, b.id + '_far').then(g => { b.far = g; when = 0; }))); });
  return first;
}
