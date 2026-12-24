// How the surfaces of the Blender city look in the browser. The files carry the name of a picture (img/<name>.webp) or "plain" / "water".
import * as T from '../lib/three.bundle.js';
import { SUN, clock } from './scene.js';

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
  const load = fetch('img/' + name + '.webp').then(r => { if (!r.ok) throw new Error('HTTP ' + r.status); return r.blob(); })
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
  const sheet = /^sheet(\d)/.exec(node), both = /^(fixed|coconut|bush|debdaru|lm_)/.test(node), key = [name, sheet && sheet[1], both].join();
  if (made.has(key)) return made.get(key);
  const o = { vertexColors: true, side: both ? T.DoubleSide : T.FrontSide };
  if (/^city_/.test(name)) o.map = picture(name);
  // the thin sheets of the ground lie on each other: the higher number wins, also seen from far away
  if (sheet) { const deep = 6 - sheet[1]; Object.assign(o, { polygonOffset: true, polygonOffsetFactor: deep, polygonOffsetUnits: deep * 8 }); }
  if (name === 'water') { o.vertexColors = false; o.color = '#33524a'; }
  const m = dress(new T.MeshLambertMaterial(o), {
    painted: name === 'city_facade', gloss: name === 'city_facade' && picture('city_gloss', false),
    fine: /^city_(town|field|lawn)$/.test(name) && !both, water: name === 'water',
  });
  made.set(key, m);
  return m;
}
/** The three real buildings from the UIU 3D Packs keep their own pictures. */
export function landmark(old, coloured) {
  if (old.map) old.map.anisotropy = 8;
  return dress(new T.MeshLambertMaterial({ map: old.map, color: old.color, vertexColors: coloured, side: old.side, emissive: '#ffffff', emissiveMap: old.map, emissiveIntensity: old.map ? 0.07 : 0 }));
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
    s.vertexShader = s.vertexShader.replace('void main() {', 'attribute float aPaint, aGloss; varying float vGloss;\nvoid main() {')
      .replace('#include <color_vertex>', 'vGloss = aGloss; vColor = vec4(color, 1.0);\n#ifdef USE_INSTANCING_COLOR\nvColor.rgb *= mix(vec3(1.0), instanceColor.rgb, aPaint);\n#endif');
    s.fragmentShader = s.fragmentShader.replace('void main() {', 'varying float vGloss;\n' + SKY + 'void main() {').replace('#include <opaque_fragment>', MIRROR('vGloss'));
  };
  return m;
}
