// The stage: renderer, camera, afternoon sun, sky and haze. The sun stands where it stands in the Blender file (222 degrees, 40 degrees high).
import * as T from '../lib/three.bundle.js';

/** Browsers keep models, pictures and plans for a day. A new number here makes them fetch the new ones: raise it after every run of export_web.py. */
export const NEW = '?v=2';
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

export const SUN = new T.Vector3(-0.513, 0.643, 0.569).normalize();
scene.add(new T.HemisphereLight('#cfe0f2', '#a89d88', 1.95));
const sun = new T.DirectionalLight('#ffeed2', 4.0);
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
  sun.position.set(x, 0, z).addScaledVector(SUN, 900);
  const c = sun.shadow.camera;
  c.left = c.bottom = -r; c.right = c.top = r; c.near = 200; c.far = 1500;
  c.updateProjectionMatrix();
  sun.shadow.normalBias = r / 700;
  renderer.shadowMap.needsUpdate = true;
}

// The sky: haze at the horizon, blue above, slow soft clouds, a glow around the sun.
const time = { value: 0 };
export const clock = time;
const sky = new T.Mesh(new T.SphereGeometry(1, 32, 16), new T.ShaderMaterial({
  uniforms: { time, low: { value: HAZE.clone().convertLinearToSRGB() }, sunAt: { value: SUN } },
  side: T.BackSide, depthWrite: false, depthTest: false, fog: false, toneMapped: false,
  vertexShader: 'varying vec3 d; void main(){ d = position; gl_Position = projectionMatrix * vec4(mat3(modelViewMatrix) * position * 100.0, 1.0); }',
  fragmentShader: `varying vec3 d; uniform float time; uniform vec3 low, sunAt;
float r(vec2 p){ return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float n(vec2 p){ vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f); return mix(mix(r(i), r(i + vec2(1, 0)), f.x), mix(r(i + vec2(0, 1)), r(i + vec2(1, 1)), f.x), f.y); }
void main(){
  vec3 v = normalize(d); float h = max(v.y, 0.0);
  vec3 c = mix(low, vec3(0.36, 0.58, 0.80), pow(smoothstep(0.02, 0.8, h), 0.72));
  float s = max(dot(v, sunAt), 0.0);
  c += vec3(1.0, 0.84, 0.58) * (pow(s, 5.0) * 0.13 + pow(s, 1400.0) * 1.6);
  if (v.y > 0.02) {
    vec2 p = v.xz / (v.y + 0.14) * 1.5 + time * 0.0035;
    float f = n(p) * 0.5 + n(p * 2.1 + 7.0) * 0.27 + n(p * 4.3 + 3.0) * 0.15 + n(p * 8.9) * 0.08;
    float k = smoothstep(0.52, 0.80, f) * smoothstep(0.02, 0.22, v.y);
    c = mix(c, mix(vec3(0.83, 0.86, 0.89), vec3(1.0), smoothstep(0.55, 0.85, f)), k * 0.8);
  }
  gl_FragColor = vec4(c, 1.0);
}` }));
sky.renderOrder = -1000;
sky.frustumCulled = false;
scene.add(sky);
