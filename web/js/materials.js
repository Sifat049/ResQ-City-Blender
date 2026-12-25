// How the surfaces of the Blender city look in the browser. The files carry the name of a picture (img/<name>.webp) or "plain" / "water".
import * as T from '../lib/three.bundle.js';
import { LIGHT, NEW, clock } from './scene.js';

const pictures = new Map(), waiting = [];
export const picturesReady = () => Promise.all(waiting);
/** A picture from img/. It is there at once and gets its content when the file has arrived. */
export function picture(name, colour = true) {
  if (pictures.has(name)) return pictures.get(name);
  const t = new T.Texture();
  t.wrapS = t.wrapT = T.RepeatWrapping;
  t.anisotropy = 8;
  t.flipY = false;
  if (colour) t.colorSpace = T.SRGBColorSpace;
  const load = fetch('img/' + name + '.webp' + NEW).then(r => { if (!r.ok) throw new Error('HTTP ' + r.status); return r.blob(); })
    .then(b => createImageBitmap(b, { premultiplyAlpha: 'none', colorSpaceConversion: 'none' }).catch(async () => { const i = new Image(); i.src = URL.createObjectURL(b); await i.decode(); return i; }))
    .then(i => { t.image = i; t.needsUpdate = true; })
    .catch(e => console.warn('Picture ' + name + ' is not loaded:', e.message));
  waiting.push(load);
  pictures.set(name, t);
  return t;
}

const SKY = `vec3 skyAt(vec3 d) {
  vec3 c = mix(uLow, uHigh, pow(smoothstep(0.0, 0.75, max(d.y, 0.0)), 0.65));
  c += uGlow * pow(max(dot(d, uSun), 0.0), 500.0) * 9.0;
  return mix(c, vec3(0.13, 0.135, 0.12) * (1.0 - 0.85 * uNight), smoothstep(0.0, -0.10, d.y));
}
`;
const LAMPS = `varying vec3 vWhere; uniform sampler2D uLamps; uniform vec4 uBox, uBeam; uniform float uNight, uLit, uBeamOn; uniform vec3 uSun, uLow, uHigh, uGlow;
/** Light of the street lamps and of your head lamps at this point. up: how much the surface looks to the sky. */
vec3 lampsAt(vec3 p, float up) {
  vec2 q = texture2D(uLamps, (vec2(p.x, -p.z) - uBox.xy) / uBox.zw).rg; float face = 0.55 + 0.45 * up;
  vec3 c = (vec3(1.0, 0.72, 0.42) * q.r * 1.75 * smoothstep(15.0, 5.0, p.y) + vec3(0.78, 0.90, 1.0) * q.g * 1.15 * smoothstep(9.0, 3.0, p.y)) * face;
  if (uBeamOn > 0.01) { vec2 d = vec2(p.x, p.z) - uBeam.xy; float a = dot(d, uBeam.zw), b = abs(dot(d, vec2(-uBeam.w, uBeam.z))); c += vec3(1.0, 0.95, 0.84) * uBeamOn * smoothstep(0.42, 0.06, b / max(a + 1.6, 0.1)) * smoothstep(0.0, 3.0, a) * smoothstep(46.0, 4.0, a) * smoothstep(0.9 + a * 0.14, 0.3 + a * 0.05, p.y) * (0.75 + 0.6 * (1.0 - up)); }
  return c * uNight;
}
`;
/** Every material of the city sees the lamps at night. Must come first: the other parts use what is declared here. extra: a floodlight on this building. */
function lit(s, flood = '') {
  Object.assign(s.uniforms, LIGHT);
  s.vertexShader = s.vertexShader.replace('void main() {', 'varying vec3 vWhere;\nvoid main() {').replace('#include <project_vertex>', `#include <project_vertex>
{ vec4 at = vec4(transformed, 1.0);
#ifdef USE_INSTANCING
at = instanceMatrix * at;
#endif
vWhere = (modelMatrix * at).xyz; }`);
  s.fragmentShader = s.fragmentShader.replace('void main() {', LAMPS + 'void main() {').replace('#include <lights_fragment_end>', `#include <lights_fragment_end>
if (uNight > 0.01) { reflectedLight.indirectDiffuse += diffuseColor.rgb * lampsAt(vWhere, clamp(inverseTransformDirection(normal, viewMatrix).y, 0.0, 1.0)); ${flood} }`);
}
const MIRROR = strength => `{
  float smooth_ = ${strength};
  if (smooth_ > 0.02) {
    vec3 toEye = normalize(vViewPosition), up = normalize(normal);
    float edge = 0.09 + 0.91 * pow(1.0 - clamp(dot(up, toEye), 0.0, 1.0), 4.0);
    outgoingLight = mix(outgoingLight, skyAt(inverseTransformDirection(reflect(-toEye, up), viewMatrix)), edge * smooth_);
  }
}
#include <opaque_fragment>`;

/** Windows with light behind them. The picture has 8 x 8 pieces of wall, one is one piece of a house: every piece has its own number, found from its middle. */
const WINDOWS = `vec3 windows = vec3(0.0);
if (uNight > 0.01) {
  vec2 uv8 = vMapUv * 8.0, cell = floor(uv8), g = uv8 - cell - 0.5, ux = dFdx(uv8), uy = dFdy(uv8); vec3 px = dFdx(vWhere), py = dFdy(vWhere);
  float det = ux.x * uy.y - ux.y * uy.x, tiny = smoothstep(0.35, 1.2, max(length(ux), length(uy))), row = cell.y; det = abs(det) < 1e-9 ? 1e-9 : det;
  vec3 mid = vWhere - (px * uy.y - py * ux.y) / det * g.x - (py * ux.x - px * uy.x) / det * g.y;
  float a = 0.5 + 0.5 * sin(mid.x * 2.13 + mid.y * 1.71 + mid.z * 1.37) * cos(mid.x * 0.73 - mid.z * 2.91 + mid.y * 2.33), b = 0.5 + 0.5 * sin(mid.x * 1.1 - mid.y * 2.7 + mid.z * 3.1);
  float want = row > 3.5 && row < 5.5 ? uLit * 0.72 : uLit, on = mix(smoothstep(-0.03, 0.03, want - a), want * 0.8, tiny), glass = smoothstep(0.72, 0.86, texture2D(uGloss, vMapUv).r);
  vec3 tone = row > 3.5 && row < 5.5 ? vec3(0.80, 0.92, 1.0) : mix(vec3(1.0, 0.66, 0.34), vec3(1.0, 0.86, 0.62), b);
  windows = tone * (0.42 + 1.5 * paint.rgb) * (0.55 + 0.55 * b) * glass * on;
  if (row > 5.5 && row < 6.5 && (cell.x > 0.5 && cell.x < 3.5 || cell.x > 6.5)) windows = vec3(1.0, 0.86, 0.62) * paint.rgb * 1.05 * smoothstep(-0.03, 0.03, uLit * 1.7 - a) * step(abs(g.x), 0.44) * step(abs(g.y), 0.42);
  if (row > 3.5 && row < 5.5) windows *= 0.62;
  windows *= uNight;
}
`;
/** Changes the program of a Lambert material. The colours in the files are screen colours, so they are turned into light first. */
function dress(m, { painted, gloss, fine, water, sign, flood = '' } = {}) {
  m.customProgramCacheKey = () => ['city', painted, !!gloss, fine, water, sign, flood.length, m.vertexColors, !!m.map].join();
  m.onBeforeCompile = s => {
    lit(s, flood);
    let f = s.fragmentShader;
    if (m.vertexColors) f = f.replace('#include <color_fragment>', painted ? '' : 'diffuseColor.rgb *= pow(vColor.rgb, vec3(2.2));');
    // the alpha of the facade picture says where the wall is painted: only there it takes the colour of the house
    if (painted) f = f.replace('#include <map_fragment>', 'vec4 paint = texture2D(map, vMapUv);\ndiffuseColor = vec4(paint.rgb * mix(vec3(1.0), pow(vColor.rgb, vec3(2.2)), paint.a), 1.0);');
    // these pictures show 32 m of land and are blurred from close by: the same picture again, much smaller, gives the grains
    if (fine) f = f.replace('#include <map_fragment>', '#include <map_fragment>\n{ vec2 small = vMapUv * 5.3; diffuseColor.rgb *= clamp(1.0 + 1.3 * dot(texture2D(map, small).rgb - texture2D(map, small, 4.5).rgb, vec3(1.0)), 0.55, 1.5); }');
    if (gloss) {
      s.uniforms.uGloss = { value: gloss };
      f = f.replace('void main() {', 'uniform sampler2D uGloss;\n' + SKY + 'void main() {').replace('#include <opaque_fragment>', WINDOWS + MIRROR('smoothstep(0.55, 0.95, texture2D(uGloss, vMapUv).r)').replace('#include <opaque_fragment>', 'outgoingLight += windows;\n#include <opaque_fragment>'));
    }
    if (sign) f = f.replace('#include <opaque_fragment>', 'if (uNight > 0.01) outgoingLight += diffuseColor.rgb * uNight * 0.62;\n#include <opaque_fragment>');
    if (water) {
      s.uniforms.uTime = clock;
      f = f.replace('void main() {', 'uniform float uTime;\n' + SKY + 'void main() {')
        .replace('#include <normal_fragment_begin>', `vec2 w = vWhere.xz;
vec2 a = vec2(sin(w.x * 1.7 + w.y * 0.6 + uTime * 1.1) + sin(w.x * 0.5 - w.y * 1.3 - uTime * 0.7), cos(w.y * 1.9 - w.x * 0.4 + uTime * 0.9) + cos(w.x * 1.1 + w.y * 0.7 + uTime * 0.6)) * 0.016;
vec3 normal = normalize((viewMatrix * vec4(a.x, 1.0, a.y, 0.0)).xyz); vec3 nonPerturbedNormal = normal;`)
        .replace('#include <opaque_fragment>', MIRROR('0.85'));
    }
    s.fragmentShader = f;
  };
  return m;
}

const made = new Map();
/** name: what export_web.py called it; node: which part of the city it belongs to. */
export function material(name, node = '') {
  const sheet = /^sheet(\d)/.exec(node), both = /^(fixed|coconut|bush|debdaru|lm_)/.test(node), glass = node === 'glass', key = [name, sheet && sheet[1], both, glass].join();
  if (made.has(key)) return made.get(key);
  const o = { vertexColors: true, side: both ? T.DoubleSide : T.FrontSide };
  if (/^city_/.test(name)) o.map = picture(name);
  // the thin sheets of the ground lie on each other: the higher number wins, also seen from far away
  if (sheet) { const deep = 6 - sheet[1]; Object.assign(o, { polygonOffset: true, polygonOffsetFactor: deep, polygonOffsetUnits: deep * 8 }); }
  if (name === 'water') { o.vertexColors = false; o.color = '#33524a'; }
  if (glass) { made.set(key, pane()); return made.get(key); }
  const m = dress(new T.MeshLambertMaterial(o), {
    painted: name === 'city_facade', gloss: name === 'city_facade' && picture('city_gloss', false),
    fine: /^city_(town|field|lawn)$/.test(name) && !both, water: name === 'water', sign: /signs$/.test(name),
  });
  made.set(key, m);
  return m;
}
/** Window glass of the buildings that you can enter: a mirror from the street, and nothing in the way from inside, because only the front of it is drawn. */
function pane() {
  const m = new T.MeshLambertMaterial({ vertexColors: true, side: T.FrontSide });
  m.onBeforeCompile = s => { lit(s); s.fragmentShader = s.fragmentShader.replace('#include <color_fragment>', 'diffuseColor.rgb *= pow(vColor.rgb, vec3(2.2)) * 0.8;').replace('void main() {', SKY + 'void main() {').replace('#include <opaque_fragment>', MIRROR('0.9').replace('#include <opaque_fragment>', 'outgoingLight += vec3(1.0, 0.84, 0.60) * uNight * (0.30 + 0.14 * sin(floor(vWhere.x * 0.6 + vWhere.z * 0.6) * 2.4 + floor(vWhere.y / 3.2) * 1.7));\n#include <opaque_fragment>')); };
  m.customProgramCacheKey = () => 'pane';
  return m;
}
const CUT = { rects: { value: Array.from({ length: 8 }, () => new T.Vector4(0, 0, 0, 0)) }, frame: { value: new T.Vector4(0, 0, 1, 0) }, top: { value: 0 } };
/** UIU: its model has closed floors. Here they are opened where our stairs and lifts go through. rects: [s0, t0, s1, t1] in the axes of building b. */
export function holes(rects, b, top) { rects.slice(0, 8).forEach((r, i) => CUT.rects.value[i].set(...r)); CUT.frame.value.set(b.ox, b.oy, b.ux, b.uy); CUT.top.value = top; }
const UIU = [];
/** Lamps in the halls of UIU: more light on its own walls and floors while you are inside. */
export function light(on) { for (const [m, low] of UIU) m.emissiveIntensity = on ? 0.30 : low; }
/** The mosque: its model is closed too. What stands in the middle of the hall is left out: s, t in the axes of the building, y = height (masjid_interior.py). */
const HALL = { frame: { value: new T.Vector4(0, 0, 1, 0) }, within: { value: 0 }, open: { value: 0 } };
export function hollow(b) { HALL.frame.value.set(b.ox, b.oy, b.ux, b.uy); }
/** Only when the rooms are there: until then the closed model is better than a look through an empty house. */
export function opened(on) { HALL.open.value = on ? 1 : 0; }
/** Glass that is a mirror from the street is not drawn while you stand behind it. */
export function within(on) { HALL.within.value = on ? 1 : 0; }
const HOLLOW = `
  vec2 d = vec2(vCity.x, -vCity.z) - uHall.xy, q = vec2(d.x * uHall.z + d.y * uHall.w, -d.x * uHall.w + d.y * uHall.z); float y = vCity.y;
  if (y > 2.04 && y < 24.42 && q.y > 11.0 && q.y < 52.1 && q.x > 0.22 && q.x < 50.48) discard;
  if (y > 2.04 && y < 18.1 && q.y > 51.5 && q.y < 62.1 && q.x > 13.0 && q.x < 37.8) discard;
  if (y > 1.985 && y < 18.0 && q.y > 8.7 && q.y < 11.6 && q.x > 12.95 && q.x < 37.85) discard;
  if (y > 2.04 && y < 24.42 && q.y > 2.1 && q.y < 11.5 && (q.x > 0.2 && q.x < 12.3 || q.x > 38.5 && q.x < 50.5)) discard;
  if (uWithin > 0.5 && y > 2.3 && y < 19.6 && q.y > 10.0 && q.y < 44.3 && (q.x > -0.36 && q.x < 0.3 || q.x > 50.4 && q.x < 51.06)) discard;
  float r = distance(q, vec2(25.35, 30.2)), up = max(0.0, (y - 30.4) / 12.5);
  if (y > 23.7 && up < 1.0 && r < 9.33 * sqrt(1.0 - up * up)) discard;`;
/** Lamps that shine on the real buildings at night: golden on the mosque, white on the others. */
const FLOOD = { masjid: 'reflectedLight.indirectDiffuse += diffuseColor.rgb * vec3(1.0, 0.70, 0.36) * uNight * (0.36 + 0.24 * smoothstep(20.0, 2.0, vWhere.y) + 0.5 * smoothstep(26.0, 34.0, vWhere.y));',
  uiu: 'reflectedLight.indirectDiffuse += diffuseColor.rgb * vec3(1.0, 0.90, 0.74) * uNight * (0.16 + 0.42 * smoothstep(30.0, 1.0, vWhere.y));' };
/** The three real buildings from the UIU 3D Packs keep their own pictures. */
export function landmark(old, coloured, file = '') {
  const open = file === 'uiu', far = /_far$/.test(file); file = file.replace('_far', '');
  if (old.map) old.map.anisotropy = 8;
  const m = dress(new T.MeshLambertMaterial({ map: old.map, color: old.color, vertexColors: coloured, side: old.side, emissive: '#ffffff', emissiveMap: old.map, emissiveIntensity: old.map ? 0.07 : 0 }), { flood: FLOOD[file] || FLOOD.uiu });
  if (file === 'masjid' && !far) {
    const before = m.onBeforeCompile;
    m.customProgramCacheKey = () => 'masjid' + !!old.map + coloured;
    m.onBeforeCompile = s => {
      before(s); s.uniforms.uHall = HALL.frame; s.uniforms.uWithin = HALL.within; s.uniforms.uOpen = HALL.open;
      s.vertexShader = s.vertexShader.replace('void main() {', 'varying vec3 vCity;\nvoid main() {').replace('#include <project_vertex>', '#include <project_vertex>\nvCity = (modelMatrix * vec4(transformed, 1.0)).xyz;');
      s.fragmentShader = s.fragmentShader.replace('void main() {', 'varying vec3 vCity; uniform vec4 uHall; uniform float uWithin, uOpen;\nvoid main() {\nif (uOpen > 0.5) {' + HOLLOW + '\n}');
    };
  }
  if (!open) return m;
  if (!old.map) m.emissive.copy(old.color);
  UIU.push([m, old.map ? 0.07 : 0]);
  const before = m.onBeforeCompile, name = m.customProgramCacheKey;
  m.customProgramCacheKey = () => name() + ' open';
  m.onBeforeCompile = s => {
    before(s); Object.assign(s.uniforms, { uRects: CUT.rects, uFrame: CUT.frame, uTop: CUT.top });
    s.vertexShader = s.vertexShader.replace('void main() {', 'varying vec3 vCity;\nvoid main() {').replace('#include <project_vertex>', '#include <project_vertex>\nvCity = (modelMatrix * vec4(transformed, 1.0)).xyz;');
    s.fragmentShader = s.fragmentShader.replace('void main() {', `varying vec3 vCity; uniform vec4 uRects[8]; uniform vec4 uFrame; uniform float uTop;
void main() {
  if (vCity.y > 1.6 && vCity.y < uTop && abs(normalize(cross(dFdx(vCity), dFdy(vCity))).y) > 0.7) {
    vec2 d = vec2(vCity.x, -vCity.z) - uFrame.xy, q = vec2(d.x * uFrame.z + d.y * uFrame.w, -d.x * uFrame.w + d.y * uFrame.z);
    for (int i = 0; i < 8; i++) if (q.x > uRects[i].x && q.y > uRects[i].y && q.x < uRects[i].z && q.y < uRects[i].w) discard;
  }`);
  };
  return m;
}
/** Patterns of the mosque: the carpet with its rows, stone with veins, carved orange lattice. p: metres on the surface. */
const PATTERN = {
  saf: `{ vec2 p = vec2(vRoom.x, -vRoom.z - 52.2); float far = clamp(1.5 - max(fwidth(p.x), fwidth(p.y)) * 9.0, 0.0, 1.0), row = fract(p.y / 1.25), band = smoothstep(0.0, 0.02, row) * smoothstep(0.17, 0.15, row);
  float d = abs(fract(p.x * 2.0) - 0.5) + abs(row / 0.16 - 0.5) * 0.9, flower = smoothstep(0.42, 0.36, d) - smoothstep(0.24, 0.19, d); float pile = fract(sin(dot(floor(p * 55.0), vec2(12.99, 78.23))) * 43758.5);
  diffuseColor.rgb *= mix(1.0, 0.52 + 0.75 * flower * far, band); diffuseColor.rgb *= 1.0 + (pile - 0.5) * 0.22 * clamp(1.6 - fwidth(p.x) * 60.0, 0.0, 1.0); }`,
  marble: `{ vec3 n = abs(vSide); vec2 p = n.y > 0.6 ? vRoom.xz : n.x > n.z ? vRoom.zy : vRoom.xy; vec2 t = p / 1.2, w = fwidth(t) + 0.004, e = abs(fract(t) - 0.5); vec2 g = smoothstep(vec2(0.5) - w, vec2(0.5), e); float far = clamp(1.4 - max(w.x, w.y) * 5.0, 0.0, 1.0);
  float k = fract(sin(dot(floor(t), vec2(12.99, 78.23))) * 43758.5); vec2 q = p * 1.7 + k * 9.0; float v = sin(q.x * 1.3 + 2.2 * sin(q.y * 0.9 + 1.5 * sin(q.x * 0.7)) + q.y * 0.6); v = smoothstep(0.93, 1.0, abs(v));
  float dark = step(diffuseColor.g, 0.05); diffuseColor.rgb = mix(diffuseColor.rgb * (1.0 - 0.05 * v), diffuseColor.rgb + 0.016 * v, dark); diffuseColor.rgb *= 1.0 - 0.18 * max(g.x, g.y) * far; diffuseColor.rgb *= 0.975 + 0.05 * k; }`,
  lattice: `{ vec3 n = abs(vSide); vec2 p = (n.x > n.z ? vRoom.zy : vRoom.xy) / 0.36, c = fract(p) - 0.5; float a = atan(c.y, c.x), r = length(c), star = abs(r - 0.30 - 0.07 * cos(a * 8.0)), box = min(abs(abs(c.x) - 0.5), abs(abs(c.y) - 0.5)), cross_ = min(abs(c.x - c.y), abs(c.x + c.y)) + step(r, 0.24);
  float line = min(min(star, box), cross_ * 0.7), w = fwidth(line) + 0.01, wood = 1.0 - smoothstep(0.045, 0.045 + w, line), far = clamp(1.6 - fwidth(p.x) * 4.0, 0.0, 1.0); wood = mix(0.55, wood, far); diffuseColor.rgb = mix(vec3(0.035, 0.018, 0.012), diffuseColor.rgb * 1.25, wood); }`,
};
/** The large hall: no sun falls in. Brighter under the dome and next to the glass walls, darker in the corners. */
const HALL_LIGHT = `{ vec3 n = normalize(vSide); float mid = exp(-dot(vRoom.xz - vec2(25.35, -30.2), vRoom.xz - vec2(25.35, -30.2)) / 260.0), side = exp(-max(0.0, min(vRoom.x, 50.7 - vRoom.x)) / 7.0) * step(vRoom.z, -11.0) * step(-44.5, vRoom.z), day = 1.0 - uNight;
  reflectedLight.directDiffuse *= 0.0; reflectedLight.indirectDiffuse *= 0.55;
  reflectedLight.indirectDiffuse += diffuseColor.rgb * mix(vec3(1.0, 0.975, 0.93), vec3(1.06, 0.94, 0.78), uNight) * (0.33 + 0.07 * n.y * step(0.0, n.y) - 0.05 * step(0.6, -n.y) + 0.06 * n.x + 0.04 * n.z + (0.16 * day + 0.10) * mid * (0.6 + 0.4 * n.y) + 0.14 * day * side + 0.16 * uNight); }`;
/** Rooms and furniture. what: plain, glass, glow (lamps, screens), day (windows: as bright as the hour), a pattern, or tile60 / tile30 / tile20 (size of the tiles in cm). */
const rooms = new Map();
export function room(what, hall = false) {
  const key = what + (hall ? ' hall' : ''); if (rooms.has(key)) return rooms.get(key);
  const glass = what === 'glass', size = /^tile(\d+)/.exec(what), m = what === 'glow' || what === 'day' ? new T.MeshBasicMaterial({ vertexColors: true, toneMapped: false }) : new T.MeshLambertMaterial({ vertexColors: true, transparent: glass, opacity: glass ? (hall ? 0.10 : 0.22) : 1, depthWrite: !glass });
  m.customProgramCacheKey = () => 'room ' + key;
  m.onBeforeCompile = s => {
    s.vertexShader = s.vertexShader.replace('void main() {', 'varying vec3 vRoom; varying vec3 vSide;\nvoid main() {').replace('#include <begin_vertex>', '#include <begin_vertex>\nvec4 inRoom = vec4(position, 1.0); vec3 side = normal;\n#ifdef USE_INSTANCING\ninRoom = instanceMatrix * inRoom; side = mat3(instanceMatrix) * side;\n#endif\nvRoom = inRoom.xyz; vSide = side;');
    // lamps are on in every room: light from all sides, a little more on the ceiling
    if (what === 'day') { s.uniforms.uPane = LIGHT.uPane; s.fragmentShader = s.fragmentShader.replace('void main() {', 'uniform vec3 uPane;\nvoid main() {').replace('#include <opaque_fragment>', 'outgoingLight = uPane;\n#include <opaque_fragment>'); }
    else if (what !== 'glow') s.uniforms.uNight = LIGHT.uNight, s.fragmentShader = s.fragmentShader.replace('#include <lights_fragment_end>', '#include <lights_fragment_end>\n' + (hall ? HALL_LIGHT : 'reflectedLight.indirectDiffuse *= 0.72; reflectedLight.indirectDiffuse += diffuseColor.rgb * vec3(1.0, 0.985, 0.95) * (0.40 + 0.34 * max(0.0, -normalize(vSide).y) + 0.05 * normalize(vSide).x + 0.20 * uNight);')).replace('void main() {', 'uniform float uNight;\nvoid main() {');
    s.fragmentShader = s.fragmentShader.replace('void main() {', 'varying vec3 vRoom; varying vec3 vSide;\nvoid main() {').replace('#include <color_fragment>', 'diffuseColor.rgb *= pow(vColor.rgb, vec3(2.2));' + (size ? `
{ vec3 n = abs(vSide); vec2 p = (n.y > 0.6 ? vRoom.xz : n.x > n.z ? vRoom.zy : vRoom.xy) / ${(size[1] / 100).toFixed(2)}, w = fwidth(p) + 0.012, e = abs(fract(p) - 0.5); vec2 g = smoothstep(vec2(0.5) - w, vec2(0.5), e); float far = clamp(1.4 - max(w.x, w.y) * 5.0, 0.0, 1.0); diffuseColor.rgb *= 1.0 - 0.34 * max(g.x, g.y) * far; diffuseColor.rgb *= 0.97 + 0.06 * fract(sin(dot(floor(p), vec2(12.99, 78.23))) * 43758.5); }` : PATTERN[what] || ''));
  };
  rooms.set(key, m); return m;
}
/** The soft dark spot under cars and people. */
export function blob() {
  const m = new T.ShaderMaterial({ transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -4, polygonOffsetUnits: -16,
    vertexShader: 'varying vec2 q; void main() { q = position.xz * 2.0; gl_Position = projectionMatrix * viewMatrix * instanceMatrix * vec4(position, 1.0); }',
    fragmentShader: 'varying vec2 q; void main() { vec2 a = abs(q); float d = length(max(a - vec2(0.55), 0.0)) / 0.45; gl_FragColor = vec4(0.03, 0.04, 0.06, 0.58 * (1.0 - smoothstep(0.0, 1.0, d))); }' });
  return m;
}

/** A whole tree in one mesh. Leaves are flat bunches, but lit like a round crown. Wood has no place in the picture (u below 0). */
export function leaves() {
  const m = new T.MeshLambertMaterial({ map: picture('leaves'), alphaTest: 0.45, side: T.DoubleSide, vertexColors: true });
  m.onBeforeCompile = s => { lit(s); s.fragmentShader = s.fragmentShader.replace('#include <normal_fragment_begin>', 'vec3 normal = normalize(vNormal); vec3 nonPerturbedNormal = normal;')
    .replace('#include <map_fragment>', 'bool wood = vMapUv.x < -0.5;\nif (wood) diffuseColor.rgb = vec3(0.16, 0.11, 0.075); else diffuseColor *= texture2D(map, vMapUv);').replace('#include <color_fragment>', 'if (!wood) diffuseColor.rgb *= vColor.rgb;'); };
  return m;
}

/** Cars: one mesh with all its colours. Only the painted parts (aPaint) take the colour of the copy; glass and paint (aGloss) mirror the sky. */
export function car() {
  const m = new T.MeshLambertMaterial({ vertexColors: true });
  m.onBeforeCompile = s => {
    lit(s);
    // aWheel: middle of the wheel and its size (below 0: a front wheel, it steers). iMove: metres rolled, angle of the front wheels
    s.vertexShader = s.vertexShader.replace('void main() {', `attribute float aPaint, aGloss, aLamp; attribute vec4 aWheel; attribute vec2 iMove; varying float vGloss, vLamp;
vec3 rolled(vec3 p, float m) {
  if (aWheel.w == 0.0) return p;
  p -= aWheel.xyz * m; float a = -iMove.x / abs(aWheel.w), c = cos(a), s = sin(a); p = vec3(p.x * c - p.y * s, p.x * s + p.y * c, p.z);
  if (aWheel.w < 0.0) { c = cos(iMove.y); s = sin(iMove.y); p = vec3(p.x * c + p.z * s, p.y, -p.x * s + p.z * c); }
  return p + aWheel.xyz * m;
}
void main() {`).replace('#include <beginnormal_vertex>', 'vec3 objectNormal = rolled(normal, 0.0);').replace('#include <begin_vertex>', 'vec3 transformed = rolled(position, 1.0);')
      .replace('#include <color_vertex>', 'vGloss = aGloss; vLamp = aLamp; vColor = vec4(color, 1.0);\n#ifdef USE_INSTANCING_COLOR\nvColor.rgb *= mix(vec3(1.0), instanceColor.rgb, aPaint);\n#endif');
    s.fragmentShader = s.fragmentShader.replace('void main() {', 'varying float vGloss, vLamp;\n' + SKY + 'void main() {').replace('#include <opaque_fragment>', MIRROR('vGloss').replace('#include <opaque_fragment>', 'outgoingLight += vColor.rgb * vLamp * uNight * 1.6;\n#include <opaque_fragment>'));
  };
  return m;
}
/** People stand in the light of the lamps too. */
export { lit };
