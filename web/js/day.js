// The hour of the day: where sun and moon stand, all colours of the light, street lamps and lit windows.
// It goes by itself (one day in about six minutes), follows the clock of Dhaka, or stands still at the hour that you choose.
import * as T from '../lib/three.bundle.js';
import { HAZE, LIGHT, RAY, SKY, hemi, quality, redoShadows, renderer, scene, sun } from './scene.js';
import { DATA, LIVE } from './city.js';
import { PLACES } from './places.js';

/** hour, horizon, sky above, clouds, light and its strength, light from the sky, from the ground, their strength, exposure, night, lit windows. */
const HOURS = [
  [0.0, '#10192b', '#050a17', '#1a2438', '#a9bfe8', 0.85, '#7f96c8', '#4a4650', 1.05, 1.12, 1, 0.30],
  [4.6, '#121c30', '#060c1b', '#1d2840', '#a9bfe8', 0.80, '#7f96c8', '#4a4650', 1.05, 1.12, 1, 0.16],
  [5.5, '#a8788a', '#26365f', '#6d5a78', '#a9bfe8', 0.00, '#8f90b8', '#4c4650', 1.05, 1.12, 0.80, 0.30],
  [6.2, '#e9b08a', '#4d74a8', '#f0c4a8', '#ff9c5e', 0.70, '#b6b4cf', '#7d6f64', 1.15, 1.10, 0.25, 0.22],
  [7.2, '#ecd9bf', '#5b92cc', '#fff0dc', '#ffd29a', 2.70, '#cfd9ee', '#a3957d', 1.60, 1.08, 0, 0],
  [9.0, '#d8e4e8', '#558fcc', '#ffffff', '#ffeccd', 3.80, '#d2e3f5', '#a89d88', 1.95, 1.06, 0, 0],
  [12.0, '#d3e2ea', '#4488cc', '#ffffff', '#fff7ea', 4.30, '#d2e4f7', '#aaa08c', 2.05, 1.03, 0, 0],
  [14.8, '#d3dee2', '#5c94cc', '#ffffff', '#ffeed2', 4.00, '#cfe0f2', '#a89d88', 1.95, 1.08, 0, 0],
  [16.4, '#e8d4b4', '#5f93c4', '#fff1dc', '#ffd598', 3.60, '#d2d8e4', '#a8957a', 1.70, 1.10, 0, 0],
  [17.3, '#f2b67c', '#5878ac', '#ffd0a0', '#ffa457', 2.60, '#c9bccc', '#96785f', 1.50, 1.12, 0.12, 0.20],
  [17.9, '#e58a5e', '#3c5287', '#e88f78', '#ff7a3e', 0.80, '#a79bbd', '#6c5655', 1.40, 1.13, 0.55, 0.45],
  [18.4, '#8a5c74', '#1f2d57', '#6d4d70', '#a9bfe8', 0.00, '#868bba', '#48424e', 1.22, 1.13, 0.90, 0.58],
  [19.1, '#263152', '#0b1330', '#2c3556', '#a9bfe8', 0.80, '#7f96c8', '#4a4650', 1.05, 1.12, 1, 0.62],
  [21.0, '#141e34', '#060c1c', '#1e2942', '#a9bfe8', 0.85, '#7f96c8', '#4a4650', 1.05, 1.12, 1, 0.55],
  [24.0, '#10192b', '#050a17', '#1a2438', '#a9bfe8', 0.85, '#7f96c8', '#4a4650', 1.05, 1.12, 1, 0.30],
];
const ROWS = HOURS.map(([h, low, high, cloud, light, k, up, down, both, exposure, night, lit]) => ({ h, c: [low, high, cloud, light, up, down].map(v => new T.Color(v)), n: [k, both, exposure, night, lit] }));
export const CHOICES = { morning: 7.6, noon: 12, afternoon: 15, evening: 17.75, night: 21 };
/** how: auto, dhaka, morning, noon, afternoon, evening, night, or a number as text (an hour of your own). */
export const day = { how: 'auto', hour: 15, night: 0 };

const col = Array.from({ length: 6 }, () => new T.Color()), num = [0, 0, 0, 0, 0], rad = Math.PI / 180, was = new T.Vector3(), tint = new T.Color();
function skyAt(h) {                                       // up in the east at 6, over the south at noon, down in the west at 18
  const u = (h - 6) / 12, high = 56 * Math.sin(Math.PI * u) * rad, turn = (90 + 180 * u) * rad;
  return [Math.sin(turn) * Math.cos(high), Math.sin(high), -Math.cos(turn) * Math.cos(high)];
}
const screen = (c, v, k = 1) => { tint.copy(c).convertLinearToSRGB(); v.set(tint.r * k, tint.g * k, tint.b * k); };
export function paint() {
  const h = day.hour; let i = 0; while (ROWS[i + 1].h < h) i++;
  const a = ROWS[i], b = ROWS[i + 1], u = Math.max(0, Math.min(1, (h - a.h) / (b.h - a.h)));
  a.c.forEach((c, k) => col[k].copy(c).lerp(b.c[k], u)); a.n.forEach((v, k) => { num[k] = v + (b.n[k] - v) * u; });
  const [low, high, cloud, light, up, down] = col, [k, both, exposure, night, lit] = num, moon = h < 5.5 || h > 18.4;
  LIGHT.uSun.value.set(...skyAt(h));
  const m = skyAt(((h + 12) % 24 - 6) * 0.8 + 7.4);          // the moon goes its own way through the night
  SKY.moon.value.set(m[0], Math.max(0.35, m[1]), m[2]).normalize();
  RAY.copy(moon ? SKY.moon.value : LIGHT.uSun.value); if (RAY.y < 0.075) RAY.y = 0.075; RAY.normalize();
  sun.color.copy(light); sun.intensity = k; hemi.color.copy(up); hemi.groundColor.copy(down); hemi.intensity = both; renderer.toneMappingExposure = exposure;
  HAZE.copy(low); scene.fog.color.copy(low); scene.fog.density = 0.0005 + night * 0.00022;
  screen(low, SKY.low.value); screen(high, SKY.high.value); screen(cloud, SKY.cloud.value); tint.copy(cloud).lerp(low, 0.55); screen(tint.clone(), SKY.cloudLow.value);
  const warm = Math.max(0, 1 - Math.abs(h - 12) / 6.4), g = h > 5 && h < 19 ? 1 - night : 0;
  SKY.glow.value.set(g, g * (0.52 + 0.36 * warm), g * (0.20 + 0.42 * warm)); SKY.wide.value = 0.13 + 0.42 * Math.max(0, 1 - Math.abs(Math.abs(h - 12) - 5.6) / 1.5);
  // what mirrors show is light, not colour on the screen
  LIGHT.uLow.value.set(low.r, low.g, low.b); LIGHT.uHigh.value.set(high.r, high.g, high.b); LIGHT.uGlow.value.set(light.r, light.g, light.b).multiplyScalar(g);
  LIGHT.uNight.value = day.night = night; LIGHT.uLit.value = lit;
  LIGHT.uPane.value.set(low.r * 0.45 + 0.55 * (1 - night), low.g * 0.45 + 0.55 * (1 - night), low.b * 0.45 + 0.56 * (1 - night)).multiplyScalar(1.05);
  if (was.distanceTo(RAY) > [0.022, 0.012, 0.006][quality.level]) { was.copy(RAY); redoShadows(); }
  glows.visible = night > 0.05; glows.material.uniforms.strong.value = night;
}

// ------------------------------------------------------------------ time goes on
let going = null, wait = 0;
const dhaka = () => { const m = Date.now() / 60000 + 360; return (m / 60) % 24; };
export function setDay(how, soft = true) {
  day.how = how; const to = how === 'auto' ? null : how === 'dhaka' ? dhaka() : CHOICES[how] ?? Math.max(0, Math.min(23.99, +how || 0));
  if (to === null) { going = null; return; }
  if (!soft) { going = null; day.hour = to; paint(); return; }
  let d = (to - day.hour + 24) % 24; if (d > 21 || Object.hasOwn(CHOICES, how) === false && d > 12) d -= 24;                 // forwards through the day, a small step may go back
  going = { from: day.hour, d, t: 0, long: Math.min(3.2, 0.5 + Math.abs(d) * 0.28) };
}
export function tick(dt) {
  if (going) { going.t += dt; const u = Math.min(1, going.t / going.long); day.hour = (going.from + going.d * u * u * (3 - 2 * u) + 24) % 24; if (u === 1) going = null; paint(); return; }
  if (day.how === 'auto') { const night = day.hour > 19 || day.hour < 5; day.hour = (day.hour + dt * (night ? 0.11 : 0.055)) % 24; }
  else if (day.how === 'dhaka') day.hour = dhaka(); else return;
  wait += dt; if (wait > 0.12) { wait = 0; paint(); }
}
export const clockText = () => { const m = Math.floor(day.hour * 60); return String(Math.floor(m / 60)).padStart(2, '0') + ':' + String(Math.floor(m % 60 / 10) * 10).padStart(2, '0'); };

// ------------------------------------------------------------------ street lamps: a picture of their light from above, and the bright spots
const [X0, Y0, X1, Y1] = DATA.box, W = 2048, H = 544, spots = [], bulbs = [];
for (const [k, two] of [['lamp_double', true], ['lamp_single', false]]) for (const [x, y, , turn] of DATA.put[k]) for (const s of two ? [-1, 1] : [1]) { const o = s * 2.35, px = x - Math.sin(turn) * o, py = y + Math.cos(turn) * o; spots.push([px, py, 9.2, 0, 1]); bulbs.push(px, 9.62, -py, 1); }
// in the lanes a small lamp hangs on every second electric pole (our own idea: OpenStreetMap does not know them)
DATA.put.pole.forEach(([x, y, , turn], i) => { if (i % 2) return; const px = x - Math.sin(turn) * 0.8, py = y + Math.cos(turn) * 0.8; if (spots.some(q => q[3] === 0 && Math.hypot(q[0] - px, q[1] - py) < 24)) return; spots.push([px, py, 5.6, 1, 0.8]); bulbs.push(px, 6.35, -py, 0); });
// more light at gates and at the places where you arrive
for (const [x, y] of LIVE.gates) for (const o of [-9, 9]) spots.push([x + o * 0.7, y - 5 + o * 0.3, 7, 1, 1]);
for (const p of PLACES) { const [[ax, ay], [bx, by]] = p.walk; for (const u of p.id === 'masjid' ? [0.15, 0.45] : [0.05, 0.45]) spots.push([ax + (bx - ax) * u, ay + (by - ay) * u, 8, 0, 0.7]); }
{
  const a = new Float32Array(W * H * 2), sx = W / (X1 - X0), sy = H / (Y1 - Y0);
  for (const [x, y, h, k, b] of spots) {
    const R = h * 2.7, cx = (x - X0) * sx, cy = (y - Y0) * sy;
    for (let j = Math.max(0, Math.floor(cy - R * sy)); j <= Math.min(H - 1, cy + R * sy); j++) for (let i = Math.max(0, Math.floor(cx - R * sx)); i <= Math.min(W - 1, cx + R * sx); i++) {
      const d = Math.hypot((i + 0.5 - cx) / sx, (j + 0.5 - cy) / sy); if (d < R) a[(j * W + i) * 2 + k] += b * Math.pow(1 + (d / h) ** 2, -1.6) * (1 - (d / R) ** 4);
    }
  }
  const t = new T.DataTexture(Uint8Array.from(a, v => Math.min(255, v * 200)), W, H, T.RGFormat); t.magFilter = t.minFilter = T.LinearFilter; t.needsUpdate = true;
  LIGHT.uLamps.value = t; LIGHT.uBox.value.set(X0, Y0, X1 - X0, Y1 - Y0);
}
const geo = new T.BufferGeometry(); geo.setAttribute('position', new T.BufferAttribute(Float32Array.from({ length: bulbs.length / 4 * 3 }, (_, i) => bulbs[Math.floor(i / 3) * 4 + i % 3]), 3)); geo.setAttribute('cool', new T.BufferAttribute(Float32Array.from({ length: bulbs.length / 4 }, (_, i) => bulbs[i * 4 + 3]), 1));
/** Soft bright points. aSize: how big in metres; cool: 1 warm road lamp, 0 white lamp, 2 head lamp, 3 rear lamp. */
export const spark = () => new T.ShaderMaterial({ uniforms: { strong: { value: 0 }, tall: { value: 700 } }, transparent: true, depthWrite: false, blending: T.AdditiveBlending, fog: false, toneMapped: false,
  vertexShader: `attribute float cool; uniform float tall; varying vec3 c; varying float k;
void main() { vec4 p = modelViewMatrix * vec4(position, 1.0); float d = max(0.5, -p.z), big = cool > 1.5 ? 0.85 : cool > 0.5 ? 3.4 : 2.2; c = cool > 2.5 ? vec3(1.0, 0.10, 0.06) : cool > 1.5 ? vec3(1.0, 0.96, 0.86) : cool > 0.5 ? vec3(1.0, 0.80, 0.50) : vec3(0.84, 0.93, 1.0);
  gl_Position = projectionMatrix * p; float s = big * tall / d; gl_PointSize = clamp(s, 2.0, cool > 1.5 ? 60.0 : 130.0); k = min(1.0, s * 0.5) * exp(-d * d * 0.0000006); }`,
  fragmentShader: 'uniform float strong; varying vec3 c; varying float k; void main() { float d = length(gl_PointCoord - 0.5) * 2.0; float a = pow(max(0.0, 1.0 - d), 2.6) * 0.75 + smoothstep(0.22, 0.05, d) * 0.9; gl_FragColor = vec4(c * a * strong * k, 1.0); }' });
const glows = new T.Points(geo, spark()); glows.frustumCulled = false; glows.renderOrder = 5; glows.visible = false; scene.add(glows);
export const tallOf = h => { glows.material.uniforms.tall.value = h; };
