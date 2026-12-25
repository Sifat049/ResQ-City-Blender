// One house of the city that shines: the home of the person who made this website.
// Another house: change x and y (metres east and north of the middle of the map). To find them, open the website with ?home=set at the end
// of its address, fly to the house and click on it. To take the home away: show: false.
import * as T from '../lib/three.bundle.js';
import { LIGHT, camera, clock, scene } from './scene.js';
import { DATA } from './city.js';
import { day } from './day.js';

export const HOME = { show: true, x: -1053, y: 83, name: 'Sifat\'s Home', bn: 'সিফাতের বাসা' };
export const setting = new URLSearchParams(location.search).get('home') === 'set';

const middle = w => { let x = 0, y = 0; const n = (w.length - 1) / 2; for (let i = 1; i < w.length; i += 2) { x += w[i]; y += w[i + 1]; } return [x / n, y / n]; };
const within = (w, x, y) => { let on = false; for (let i = 1, j = w.length - 2; i < w.length; j = i, i += 2) if (w[i + 1] > y !== w[j + 1] > y && x < (w[j] - w[i]) * (y - w[i + 1]) / (w[j + 1] - w[i + 1]) + w[i]) on = !on; return on; };
/** The house at this point, or the nearest one. */
const houseAt = (x, y) => { let best = null, d0 = 1e9; for (const w of DATA.walls) { if (within(w, x, y)) return w; const [a, b] = middle(w), d = Math.hypot(a - x, b - y); if (d < d0) { d0 = d; best = w; } } return best; };

const g = new T.Group(); g.visible = false; scene.add(g);
const shared = { uTime: clock, uNight: LIGHT.uNight, high: { value: 10 } };
const shine = (fragment, more = {}) => new T.ShaderMaterial({ transparent: true, depthWrite: false, side: T.DoubleSide, fog: false, toneMapped: false, uniforms: { ...shared, ...more },
  vertexShader: 'varying vec3 p, n; varying vec2 q; void main() { n = normal; p = (modelMatrix * vec4(position, 1.0)).xyz; q = uv; gl_Position = projectionMatrix * viewMatrix * vec4(p, 1.0); }', fragmentShader: 'varying vec3 p; varying vec2 q; uniform float uTime, uNight, high;\n' + fragment });
const wallLight = shine('void main() { float run = fract(p.y * 0.09 - uTime * 0.22), line = smoothstep(0.90, 0.98, run) * smoothstep(1.0, 0.985, run), up = p.y / high; gl_FragColor = vec4(mix(vec3(1.0, 0.70, 0.16), vec3(1.0, 0.86, 0.45), up), 0.30 + 0.06 * uNight + 0.18 * up * up + 0.42 * line + 0.35 * smoothstep(0.985, 1.0, up)); }');
const beam = shine('varying vec3 n; void main() { float a = pow(1.0 - q.y, 1.6) * pow(abs(dot(normalize(n.xz), normalize(cameraPosition.xz - p.xz))), 1.8) * (0.75 + 0.25 * sin(uTime * 1.6)); gl_FragColor = vec4(1.0, 0.80, 0.34, a * (0.20 + 0.16 * uNight)); }');
const ring = shine('void main() { float r = length(q - 0.5) * 2.0, w = fract(r * 1.0 - uTime * 0.35); float a = smoothstep(1.0, 0.72, r) * (0.25 + 0.65 * smoothstep(0.80, 0.97, w) * smoothstep(1.0, 0.97, w)); gl_FragColor = vec4(1.0, 0.74, 0.22, a * 0.75); }');
Object.assign(ring, { polygonOffset: true, polygonOffsetFactor: -6, polygonOffsetUnits: -60 }); beam.blending = T.AdditiveBlending;
const gold = new T.MeshBasicMaterial({ color: '#ffc93c', toneMapped: false, fog: false });

/** The sign: a golden board that always looks at you. */
const board = document.createElement('canvas'); board.width = 1024; board.height = 400;
const picture = new T.CanvasTexture(board); picture.colorSpace = T.SRGBColorSpace; picture.anisotropy = 4;
const sign = new T.Sprite(new T.SpriteMaterial({ map: picture, fog: false, toneMapped: false, transparent: true, depthTest: false })); sign.renderOrder = 20; sign.center.set(0.5, 0);
function write() {
  const c = board.getContext('2d'); c.clearRect(0, 0, 1024, 400);
  c.fillStyle = '#ffc93c'; c.beginPath(); c.roundRect(14, 14, 996, 312, 46); c.fill(); c.beginPath(); c.moveTo(462, 320); c.lineTo(512, 388); c.lineTo(562, 320); c.fill();
  c.strokeStyle = '#7a1f12'; c.lineWidth = 10; c.beginPath(); c.roundRect(32, 32, 960, 276, 34); c.stroke();
  c.fillStyle = '#7a1f12'; c.beginPath(); c.moveTo(74, 170); c.lineTo(162, 86); c.lineTo(250, 170); c.lineTo(226, 170); c.lineTo(226, 250); c.lineTo(182, 250); c.lineTo(182, 196); c.lineTo(142, 196); c.lineTo(142, 250); c.lineTo(98, 250); c.lineTo(98, 170); c.fill();
  c.textBaseline = 'alphabetic'; c.textAlign = 'left'; c.font = '700 112px "Hind Siliguri", sans-serif'; c.fillText(HOME.name, 284, 164, 690); c.font = '700 84px "Hind Siliguri", sans-serif'; c.fillText(HOME.bn, 286, 270, 690);
  picture.needsUpdate = true;
}
write(); document.fonts && Promise.all([document.fonts.load('700 100px "Hind Siliguri"', HOME.name), document.fonts.load('700 100px "Hind Siliguri"', HOME.bn)]).then(write, () => {});

let house = null, size = 8;
/** Where you stand and fly to look at the home. */
export const place = { id: 'home', name: HOME.name, bn: HOME.bn, home: true, pin: [0, 0], fly: null, walk: null };
export function build() {
  const w = house = houseAt(HOME.x, HOME.y), [x, y] = middle(w), h = w[0] + 1.3, n = (w.length - 1) / 2, P = [], out = [];
  while (g.children.length) { const o = g.children.pop(); o.geometry && o !== sign && o.geometry.dispose(); }
  size = 0; for (let i = 0; i < n; i++) { const dx = w[1 + i * 2] - x, dy = w[2 + i * 2] - y, l = Math.hypot(dx, dy) || 1; size = Math.max(size, l); out.push([x + dx * (1 + 0.45 / l), y + dy * (1 + 0.45 / l)]); }
  shared.high.value = h; const E = new T.CylinderGeometry(0.11, 0.11, 1, 6), edges = [], tube = (a, b) => { const v = new T.Vector3().subVectors(b, a), m = new T.Matrix4().compose(a.clone().add(b).multiplyScalar(0.5), new T.Quaternion().setFromUnitVectors(new T.Vector3(0, 1, 0), v.clone().normalize()), new T.Vector3(1, v.length(), 1)); edges.push(E.clone().applyMatrix4(m)); };
  out.forEach((a, i) => { const b = out[(i + 1) % n]; P.push(a[0], 0, -a[1], b[0], 0, -b[1], b[0], h, -b[1], a[0], 0, -a[1], b[0], h, -b[1], a[0], h, -a[1]); const A = new T.Vector3(a[0], h, -a[1]), B = new T.Vector3(b[0], h, -b[1]); tube(A, B); tube(new T.Vector3(a[0], 0, -a[1]), A); });
  const walls = new T.BufferGeometry().setAttribute('position', new T.Float32BufferAttribute(P, 3)); walls.setAttribute('uv', new T.Float32BufferAttribute(new Float32Array(P.length / 3 * 2), 2));
  const column = new T.Mesh(new T.CylinderGeometry(size * 0.32, size * 0.42, 90, 24, 1, true), beam), disc = new T.Mesh(new T.PlaneGeometry(size * 4.4, size * 4.4).rotateX(-Math.PI / 2), ring);
  column.position.set(x, h + 45, -y); disc.position.set(x, 0.12, -y); sign.position.set(x, h + 2.2, -y);
  g.add(new T.Mesh(walls, wallLight), new T.Mesh(T.mergeGeometries(edges), gold), column, disc, sign); g.children.forEach((o, i) => { if (i < 4) { o.renderOrder = 4 + i; o.updateMatrixWorld(true); } });
  // from which side do you see it best from the air? The one with the lowest houses in between
  const clear = (a, far, up) => { const cx = x + Math.cos(a) * far, cy = y + Math.sin(a) * far; let free = 0; for (const k of [0.25, 0.6, 0.95]) { let ok = 1; for (let u = 0.06; u < 1 && ok; u += 0.04) { const px = x + (cx - x) * u, py = y + (cy - y) * u, z = h * k + (up - h * k) * u; if (Math.hypot(px - x, py - y) < size + 0.5) continue; if (DATA.walls.some(v => v !== w && v[0] > z && Math.abs(v[1] - px) < 60 && Math.abs(v[2] - py) < 60 && within(v, px, py))) ok = 0; } free += ok; } return free; };
  const far = Math.max(40, h * 1.3 + size), up = h + 34; let side = 0, most = -1; for (let i = 0; i < 24; i++) { const f = clear(i * Math.PI / 12, far, up); if (f > most) { most = f; side = i * Math.PI / 12; } }
  // on foot: the side of the house with the most free ground in front of it
  const open = a => { let r = 0; for (let k = size * 0.3; k < size + 14; k += 0.5) { const px = x + Math.cos(a) * k, py = y + Math.sin(a) * k; if (within(w, px, py)) continue; if (DATA.walls.some(v => v !== w && Math.abs(v[1] - px) < 60 && Math.abs(v[2] - py) < 60 && within(v, px, py))) break; r += 0.5; } return r; };
  let front = 0, wide = 0; for (let i = 0; i < 36; i++) { const a = i * Math.PI / 18, r = Math.min(open(a), open(a + 0.09), open(a - 0.09)); if (r > wide) { wide = r; front = a; } }
  let k = 0; while (within(w, x + Math.cos(front) * k, y + Math.sin(front) * k)) k += 0.5; k += Math.max(2, Math.min(9, wide * 0.7));
  const a = x + Math.cos(front) * k, b = y + Math.sin(front) * k;
  Object.assign(place, { pin: [x, y], fly: [[x + Math.cos(side) * far, y + Math.sin(side) * far, up], [x, y, h * 0.75]], walk: [[a, b], [x, y, Math.min(h * 0.5, 6)]] });
}
build();
/** Called for every picture: the sign keeps its size on the screen when you are far away. */
export function draw(inside, onFoot) {
  g.visible = HOME.show && !inside; if (!g.visible) return;
  const near = onFoot && Math.hypot(camera.position.x - sign.position.x, camera.position.z - sign.position.z) < size + 32; sign.position.y = near ? 5.2 : shared.high.value + 2.2;      // in front of the house the sign hangs lower
  const d = camera.position.distanceTo(sign.position), k = Math.max(near ? 3.6 : 6.5, Math.min(300, d * 0.19)) * (camera.aspect < 1 ? 0.8 : 1); sign.scale.set(k, k * 400 / 1024, 1); sign.material.opacity = Math.min(1, Math.max(0, (2600 - d) / 700)); sign.visible = d < (onFoot ? 700 : 2600); sign.material.depthTest = onFoot && !near;      // from the air you see the sign through everything
  sign.material.color.setScalar(1 - 0.12 * day.night);
}

/** ?home=set: a click on a house makes it the home (only here, in your browser) and shows the numbers for this file. */
export function choose(e, dom) {
  const r = dom.getBoundingClientRect(), v = new T.Vector3((e.clientX - r.left) / r.width * 2 - 1, 1 - (e.clientY - r.top) / r.height * 2, 0.5).unproject(camera).sub(camera.position).normalize(), o = camera.position;
  for (let s = 0, k = 1; s < 900; s += k) { const x = o.x + v.x * s, y = o.y + v.y * s, z = o.z + v.z * s; if (y < 0) return null; if (y > 70) continue; const w = DATA.walls.find(w => w[0] > y && Math.abs(w[1] - x) < 60 && Math.abs(w[2] + z) < 60 && within(w, x, -z)); if (w) { const [a, b] = middle(w); HOME.x = Math.round(a * 10) / 10; HOME.y = Math.round(b * 10) / 10; build(); return HOME; } }
  return null;
}
