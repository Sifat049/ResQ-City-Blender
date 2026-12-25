// The stage: renderer, camera, sun or moon, sky and haze. What time it is, and with it all colours: day.js.
import * as T from '../lib/three.bundle.js';

/** Browsers keep models, pictures and plans for a day. A new number here makes them fetch the new ones: raise it after every run of export_web.py. */
export const NEW = '?v=3';
export const phone = matchMedia('(pointer: coarse)').matches;
/** What is drawn how far (metres). "step down" happens in main.js when the pictures come too slowly. */
export const LEVELS = [
  { near: 60, tree: 45, trees: 700, car: 35, cars: 110, boxes: 600, poles: 250, small: 70, wires: 25, view: 1400, shadow: 1024, px: 1 },
  { near: 110, tree: 80, trees: 1600, car: 55, cars: 180, boxes: 1300, poles: 450, small: 110, wires: 40, view: 4500, shadow: 1536, px: 1.25 },
  { near: 180, tree: 130, trees: 4500, car: 90, cars: 280, boxes: 2600, poles: 800, small: 170, wires: 60, view: 9000, shadow: 2048, px: 1.5 },
];
export const quality = { level: phone ? 1 : 2, get now() { return LEVELS[this.level]; } };

export const renderer = new T.WebGLRenderer({ antialias: true, powerPreference: 'high-performance' });
renderer.toneMapping = T.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.08;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = T.PCFShadowMap;
renderer.shadowMap.autoUpdate = false;                    // nothing moves in the city: the shadows are made again only when you move on
document.getElementById('view').appendChild(renderer.domElement);

export const HAZE = new T.Color('#d3dee2');
export const scene = new T.Scene();
scene.background = HAZE;
scene.fog = new T.FogExp2(HAZE, 0.0005);
export const camera = new T.PerspectiveCamera(58, 1, 0.3, 12000);

/** The light of the hour, shared by all materials (materials.js) and the sky. day.js changes the values. */
const v3 = (r, g, b) => ({ value: new T.Vector3(r, g, b) }), dark = new T.DataTexture(new Uint8Array(4), 1, 1);
dark.needsUpdate = true;
export const LIGHT = {
  uSun: v3(-0.513, 0.643, 0.569), uLow: v3(0.66, 0.74, 0.78), uHigh: v3(0.13, 0.30, 0.58), uGlow: v3(1, 0.82, 0.55),      // sun, colours of the sky at the horizon and above, light round the sun
  uNight: { value: 0 }, uLit: { value: 0 }, uPane: v3(1, 1, 1),                                                          // 0 day to 1 night, share of windows with light, brightness of the windows seen from inside
  uLamps: { value: dark }, uBox: { value: new T.Vector4(0, 0, 1, 1) }, uBeam: { value: new T.Vector4(0, 0, 1, 0) }, uBeamOn: { value: 0 },      // light of the street lamps from above; your head lamps
};
export const hemi = new T.HemisphereLight('#cfe0f2', '#a89d88', 1.95), sun = new T.DirectionalLight('#ffeed2', 4.0);
/** Where the light comes from (three.js axes). Never quite flat, or the shadows would be endless. */
export const RAY = new T.Vector3(-0.513, 0.643, 0.569).normalize();
scene.add(hemi);
sun.castShadow = true;
sun.shadow.bias = -0.0004;
scene.add(sun, sun.target);

export function resize() {
  const w = innerWidth, h = innerHeight, q = quality.now;
  renderer.setPixelRatio(Math.min(devicePixelRatio, q.px));
  renderer.setSize(w, h);
  camera.aspect = w / h;
  camera.fov = w < h ? 70 : 58;
  camera.updateProjectionMatrix();
  if (sun.shadow.mapSize.x !== q.shadow) { sun.shadow.mapSize.set(q.shadow, q.shadow); if (sun.shadow.map) { sun.shadow.map.dispose(); sun.shadow.map = null; } }
  redoShadows();
}
addEventListener('resize', resize);

const last = { x: 1e9, z: 1e9, r: 0 }, ahead = new T.Vector3();
export const redoShadows = () => { last.x = 1e9; };
/** Keeps the lit square around what you look at. */
export function moveSun() {
  const up = Math.max(0, camera.position.y - 2), r = Math.min(620, 95 + up * 2.4);
  camera.getWorldDirection(ahead); ahead.y = 0; ahead.normalize();
  const x = camera.position.x + ahead.x * r * 0.62, z = camera.position.z + ahead.z * r * 0.62;
  if (Math.hypot(x - last.x, z - last.z) < r * 0.1 && Math.abs(r - last.r) < r * 0.12) return;
  Object.assign(last, { x, z, r });
  sun.target.position.set(x, 0, z);
  sun.position.set(x, 0, z).addScaledVector(RAY, 900);
  const c = sun.shadow.camera;
  c.left = c.bottom = -r; c.right = c.top = r; c.near = 200; c.far = 1500;
  c.updateProjectionMatrix();
  sun.shadow.normalBias = r / 700;
  renderer.shadowMap.needsUpdate = true;
}

// The sky: haze at the horizon, the colour of the hour above, slow soft clouds, a glow round the sun; at night stars and the moon.
const time = { value: 0 };
export const clock = time;
export const SKY = { low: v3(0.83, 0.87, 0.886), high: v3(0.36, 0.58, 0.80), glow: v3(1, 0.84, 0.58), cloud: v3(1, 1, 1), cloudLow: v3(0.83, 0.86, 0.89), wide: { value: 0.13 }, moon: v3(0.4, 0.6, 0.4) };
const sky = new T.Mesh(new T.SphereGeometry(1, 32, 16), new T.ShaderMaterial({
  uniforms: { time, uSun: LIGHT.uSun, uNight: LIGHT.uNight, ...SKY },
  side: T.BackSide, depthWrite: false, depthTest: false, fog: false, toneMapped: false,
  vertexShader: 'varying vec3 d; void main(){ d = position; gl_Position = projectionMatrix * vec4(mat3(modelViewMatrix) * position * 100.0, 1.0); }',
  fragmentShader: `varying vec3 d; uniform float time, uNight, wide; uniform vec3 low, high, glow, cloud, cloudLow, uSun, moon;
float r(vec2 p){ return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float n(vec2 p){ vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f); return mix(mix(r(i), r(i + vec2(1, 0)), f.x), mix(r(i + vec2(0, 1)), r(i + vec2(1, 1)), f.x), f.y); }
void main(){
  vec3 v = normalize(d); float h = max(v.y, 0.0);
  vec3 c = mix(low, high, pow(smoothstep(0.02, 0.8, h), 0.72));
  float s = max(dot(v, uSun), 0.0);
  c += glow * (pow(s, 5.0) * wide + pow(s, 24.0) * wide * 0.7);
  if (uNight > 0.02 && v.y > 0.0) {
    vec2 q = v.xz / (v.y + 0.35) * 60.0; vec2 cell = floor(q), f = fract(q) - 0.5; float k = r(cell);
    vec2 at = vec2(r(cell + 3.1), r(cell + 7.7)) * 0.7 - 0.35;
    c += vec3(0.86, 0.9, 1.0) * step(0.86, k) * smoothstep(0.11, 0.0, length(f - at)) * (0.35 + 0.65 * r(cell + 1.7)) * (0.8 + 0.2 * sin(time * 2.0 + k * 90.0)) * smoothstep(0.03, 0.3, v.y) * uNight * uNight;
    float m = dot(v, moon); vec3 a = normalize(cross(moon, vec3(0, 1, 0))), b = cross(a, moon); vec2 o = vec2(dot(v, a), dot(v, b)) * 38.0;
    float disc = m > 0.0 ? smoothstep(1.02, 0.96, length(o)) : 0.0;
    c = mix(c, vec3(0.96, 0.95, 0.88) * (0.84 + 0.16 * n(o * 2.4 + 5.0)), disc * uNight);
    c += vec3(0.55, 0.62, 0.8) * pow(max(m, 0.0), 60.0) * 0.32 * uNight;
  }
  if (v.y > 0.02) {
    vec2 p = v.xz / (v.y + 0.14) * 1.5 + time * 0.0035;
    float f = n(p) * 0.5 + n(p * 2.1 + 7.0) * 0.27 + n(p * 4.3 + 3.0) * 0.15 + n(p * 8.9) * 0.08;
    float k = smoothstep(0.52, 0.80, f) * smoothstep(0.02, 0.22, v.y);
    c = mix(c, mix(cloudLow, cloud, smoothstep(0.55, 0.85, f)) + glow * pow(s, 6.0) * wide, k * 0.8);
  }
  c += glow * pow(s, 1400.0) * 1.9 * step(-0.01, v.y) * (1.0 - uNight);
  gl_FragColor = vec4(c + (r(gl_FragCoord.xy) - 0.5) / 255.0, 1.0);
}` }));
sky.renderOrder = -1000;
sky.frustumCulled = false;
scene.add(sky);
