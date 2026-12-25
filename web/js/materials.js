// How the surfaces of the Blender city look in the browser. The files carry the name of a picture (img/<name>.webp) or "plain" / "water".
import * as T from '../lib/three.bundle.js';
import { NEW, SUN, clock } from './scene.js';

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

const SKY = `uniform vec3 uSun;
vec3 skyAt(vec3 d) {
  vec3 c = mix(vec3(0.66, 0.74, 0.78), vec3(0.13, 0.30, 0.58), pow(smoothstep(0.0, 0.75, max(d.y, 0.0)), 0.65));
  c += vec3(1.0, 0.82, 0.55) * pow(max(dot(d, uSun), 0.0), 500.0) * 9.0;
  return mix(c, vec3(0.13, 0.135, 0.12), smoothstep(0.0, -0.10, d.y));
}
`;
const MIRROR = strength => `{
  float smooth_ = ${strength};
  if (smooth_ > 0.02) {
    vec3 toEye = normalize(vViewPosition), up = normalize(normal);
    float edge = 0.09 + 0.91 * pow(1.0 - clamp(dot(up, toEye), 0.0, 1.0), 4.0);
    outgoingLight = mix(outgoingLight, skyAt(inverseTransformDirection(reflect(-toEye, up), viewMatrix)), edge * smooth_);
  }
}
#include <opaque_fragment>`;

/** Changes the program of a Lambert material. The colours in the files are screen colours, so they are turned into light first. */
function dress(m, { painted, gloss, fine, water } = {}) {
  m.customProgramCacheKey = () => ['city', painted, !!gloss, fine, water, m.vertexColors].join();
  m.onBeforeCompile = s => {
    let f = s.fragmentShader;
    s.uniforms.uSun = { value: SUN };
    if (m.vertexColors) f = f.replace('#include <color_fragment>', painted ? '' : 'diffuseColor.rgb *= pow(vColor.rgb, vec3(2.2));');
    // the alpha of the facade picture says where the wall is painted: only there it takes the colour of the house
    if (painted) f = f.replace('#include <map_fragment>', 'vec4 paint = texture2D(map, vMapUv);\ndiffuseColor = vec4(paint.rgb * mix(vec3(1.0), pow(vColor.rgb, vec3(2.2)), paint.a), 1.0);');
    // these pictures show 32 m of land and are blurred from close by: the same picture again, much smaller, gives the grains
    if (fine) f = f.replace('#include <map_fragment>', '#include <map_fragment>\n{ vec2 small = vMapUv * 5.3; diffuseColor.rgb *= clamp(1.0 + 1.3 * dot(texture2D(map, small).rgb - texture2D(map, small, 4.5).rgb, vec3(1.0)), 0.55, 1.5); }');
    if (gloss) {
      s.uniforms.uGloss = { value: gloss };
      f = f.replace('void main() {', 'uniform sampler2D uGloss;\n' + SKY + 'void main() {').replace('#include <opaque_fragment>', MIRROR('smoothstep(0.55, 0.95, texture2D(uGloss, vMapUv).r)'));
    }
    if (water) {
      s.uniforms.uTime = clock;
      s.vertexShader = s.vertexShader.replace('void main() {', 'varying vec3 vAt;\nvoid main() {').replace('#include <project_vertex>', '#include <project_vertex>\nvAt = (modelMatrix * vec4(transformed, 1.0)).xyz;');
      f = f.replace('void main() {', 'varying vec3 vAt; uniform float uTime;\n' + SKY + 'void main() {')
        .replace('#include <normal_fragment_begin>', `vec2 w = vAt.xz;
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
    fine: /^city_(town|field|lawn)$/.test(name) && !both, water: name === 'water',
  });
  made.set(key, m);
  return m;
}
/** Window glass of the buildings that you can enter: a mirror from the street, and nothing in the way from inside, because only the front of it is drawn. */
function pane() {
  const m = new T.MeshLambertMaterial({ vertexColors: true, side: T.FrontSide });
  m.onBeforeCompile = s => { s.uniforms.uSun = { value: SUN }; s.fragmentShader = s.fragmentShader.replace('#include <color_fragment>', 'diffuseColor.rgb *= pow(vColor.rgb, vec3(2.2)) * 0.8;').replace('void main() {', SKY + 'void main() {').replace('#include <opaque_fragment>', MIRROR('0.9')); };
  m.customProgramCacheKey = () => 'pane';
  return m;
}
const CUT = { rects: { value: Array.from({ length: 8 }, () => new T.Vector4(0, 0, 0, 0)) }, frame: { value: new T.Vector4(0, 0, 1, 0) }, top: { value: 0 } };
/** UIU: its model has closed floors. Here they are opened where our stairs and lifts go through. rects: [s0, t0, s1, t1] in the axes of building b. */
export function holes(rects, b, top) { rects.slice(0, 8).forEach((r, i) => CUT.rects.value[i].set(...r)); CUT.frame.value.set(b.ox, b.oy, b.ux, b.uy); CUT.top.value = top; }
const UIU = [];
/** Lamps in the halls of UIU: more light on its own walls and floors while you are inside. */
export function light(on) { for (const [m, low] of UIU) m.emissiveIntensity = on ? 0.30 : low; }
/** The three real buildings from the UIU 3D Packs keep their own pictures. */
export function landmark(old, coloured, open = false) {
  if (old.map) old.map.anisotropy = 8;
  const m = dress(new T.MeshLambertMaterial({ map: old.map, color: old.color, vertexColors: coloured, side: old.side, emissive: '#ffffff', emissiveMap: old.map, emissiveIntensity: old.map ? 0.07 : 0 }));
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
/** Rooms and furniture. what: plain, glass, glow (lamps, screens) or tile60 / tile30 / tile20 (size of the tiles in cm). */
const rooms = new Map();
export function room(what) {
  if (rooms.has(what)) return rooms.get(what);
  const glass = what === 'glass', size = /^tile(\d+)/.exec(what), m = what === 'glow' ? new T.MeshBasicMaterial({ vertexColors: true, toneMapped: false }) : new T.MeshLambertMaterial({ vertexColors: true, transparent: glass, opacity: glass ? 0.22 : 1, depthWrite: !glass });
  m.customProgramCacheKey = () => 'room ' + what;
  m.onBeforeCompile = s => {
    s.vertexShader = s.vertexShader.replace('void main() {', 'varying vec3 vRoom; varying vec3 vSide;\nvoid main() {').replace('#include <begin_vertex>', '#include <begin_vertex>\nvec4 inRoom = vec4(position, 1.0); vec3 side = normal;\n#ifdef USE_INSTANCING\ninRoom = instanceMatrix * inRoom; side = mat3(instanceMatrix) * side;\n#endif\nvRoom = inRoom.xyz; vSide = side;');
    // lamps are on in every room: light from all sides, a little more on the ceiling
    if (what !== 'glow') s.fragmentShader = s.fragmentShader.replace('#include <lights_fragment_end>', '#include <lights_fragment_end>\nreflectedLight.indirectDiffuse *= 0.72; reflectedLight.indirectDiffuse += diffuseColor.rgb * vec3(1.0, 0.985, 0.95) * (0.40 + 0.34 * max(0.0, -normalize(vSide).y) + 0.05 * normalize(vSide).x);');
    s.fragmentShader = s.fragmentShader.replace('void main() {', 'varying vec3 vRoom; varying vec3 vSide;\nvoid main() {').replace('#include <color_fragment>', 'diffuseColor.rgb *= pow(vColor.rgb, vec3(2.2));' + (size ? `
{ vec3 n = abs(vSide); vec2 p = (n.y > 0.6 ? vRoom.xz : n.x > n.z ? vRoom.zy : vRoom.xy) / ${(size[1] / 100).toFixed(2)}, w = fwidth(p) + 0.012, e = abs(fract(p) - 0.5); vec2 g = smoothstep(vec2(0.5) - w, vec2(0.5), e); float far = clamp(1.4 - max(w.x, w.y) * 5.0, 0.0, 1.0); diffuseColor.rgb *= 1.0 - 0.34 * max(g.x, g.y) * far; diffuseColor.rgb *= 0.97 + 0.06 * fract(sin(dot(floor(p), vec2(12.99, 78.23))) * 43758.5); }` : ''));
  };
  rooms.set(what, m); return m;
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
  m.onBeforeCompile = s => { s.fragmentShader = s.fragmentShader.replace('#include <normal_fragment_begin>', 'vec3 normal = normalize(vNormal); vec3 nonPerturbedNormal = normal;')
    .replace('#include <map_fragment>', 'bool wood = vMapUv.x < -0.5;\nif (wood) diffuseColor.rgb = vec3(0.16, 0.11, 0.075); else diffuseColor *= texture2D(map, vMapUv);').replace('#include <color_fragment>', 'if (!wood) diffuseColor.rgb *= vColor.rgb;'); };
  return m;
}

/** Cars: one mesh with all its colours. Only the painted parts (aPaint) take the colour of the copy; glass and paint (aGloss) mirror the sky. */
export function car() {
  const m = new T.MeshLambertMaterial({ vertexColors: true });
  m.onBeforeCompile = s => {
    s.uniforms.uSun = { value: SUN };
    // aWheel: middle of the wheel and its size (below 0: a front wheel, it steers). iMove: metres rolled, angle of the front wheels
    s.vertexShader = s.vertexShader.replace('void main() {', `attribute float aPaint, aGloss; attribute vec4 aWheel; attribute vec2 iMove; varying float vGloss;
vec3 rolled(vec3 p, float m) {
  if (aWheel.w == 0.0) return p;
  p -= aWheel.xyz * m; float a = -iMove.x / abs(aWheel.w), c = cos(a), s = sin(a); p = vec3(p.x * c - p.y * s, p.x * s + p.y * c, p.z);
  if (aWheel.w < 0.0) { c = cos(iMove.y); s = sin(iMove.y); p = vec3(p.x * c + p.z * s, p.y, -p.x * s + p.z * c); }
  return p + aWheel.xyz * m;
}
void main() {`).replace('#include <beginnormal_vertex>', 'vec3 objectNormal = rolled(normal, 0.0);').replace('#include <begin_vertex>', 'vec3 transformed = rolled(position, 1.0);')
      .replace('#include <color_vertex>', 'vGloss = aGloss; vColor = vec4(color, 1.0);\n#ifdef USE_INSTANCING_COLOR\nvColor.rgb *= mix(vec3(1.0), instanceColor.rgb, aPaint);\n#endif');
    s.fragmentShader = s.fragmentShader.replace('void main() {', 'varying float vGloss;\n' + SKY + 'void main() {').replace('#include <opaque_fragment>', MIRROR('vGloss'));
  };
  return m;
}
