// The leafy trees: trunk and branches, and flat bunches of leaves (img/leaves.webp, photographed in Blender).
import { BufferGeometry, CylinderGeometry, Euler, Float32BufferAttribute, Matrix4, Quaternion, Vector3, mergeGeometries } from '../lib/three.bundle.js';
import { leaves } from './materials.js';

let dice = 11;
const rnd = () => (dice = dice * 16807 % 2147483647) / 2147483647, V = (x, y, z) => new Vector3(x, y, z);

function crown(red, wide, light) {
  const bunches = light ? 12 : 46, big = light ? 1.75 : 1, wood = [], P = [], N = [], U = [], C = [], y0 = 4.7;
  const limb = (a, b, r0, r1) => {
    const d = V().subVectors(b, a), g = new CylinderGeometry(r1, r0, d.length(), light ? 4 : 7, 1, true);
    g.translate(0, d.length() / 2, 0);
    g.applyMatrix4(new Matrix4().makeRotationFromQuaternion(new Quaternion().setFromUnitVectors(V(0, 1, 0), d.normalize())));
    g.translate(a.x, a.y, a.z);
    wood.push(g);
  };
  const top = V(0.1, 2.7, 0.05);
  limb(V(0, 0, 0), V(0.05, 1.3, 0), 0.24, 0.17); limb(V(0.05, 1.3, 0), top, 0.17, 0.13);
  for (let i = 0; i < (light ? 0 : 6); i++) { const a = i * 1.05 + rnd() * 0.5, r = wide * (0.45 + rnd() * 0.3); limb(top, V(Math.cos(a) * r, y0 - 0.5 + rnd() * 1.1, Math.sin(a) * r), 0.09, 0.03); }
  for (let i = 0; i < bunches; i++) {
    const a = i * 2.399, h = 1 - 2 * (i + 0.5) / bunches, q = Math.sqrt(1 - h * h), far = i % 4 === 0 ? 0.5 : 0.86;
    const c = V(Math.cos(a) * q * wide * far, y0 + (h > 0 ? h * 1.75 : h * 1.1) * far, Math.sin(a) * q * wide * far);
    const s = (0.95 + rnd() * 0.4) * big, e = new Euler((rnd() - 0.5) * 1.5, rnd() * 6.28, (rnd() - 0.5) * 1.2), x = V(s, 0, 0).applyEuler(e), y = V(0, s, 0).applyEuler(e);
    const dark = far < 0.6 ? 0.5 : 0.72 + 0.4 * Math.max(0, h), u = red && i % 3 ? 0.5 : 0;
    const four = [[-1, -1], [1, -1], [1, 1], [-1, 1]].map(([i1, j]) => [c.clone().addScaledVector(x, i1).addScaledVector(y, j), u + (i1 + 1) / 4, 1 - (j + 1) / 2]);
    for (const k of [0, 1, 2, 0, 2, 3]) {
      const [p, uu, vv] = four[k], o = V(p.x * 0.8, (p.y - y0) * 0.9 + 0.7, p.z * 0.8).normalize();
      P.push(p.x, p.y, p.z); N.push(o.x, o.y, o.z); U.push(uu, vv); C.push(dark, dark, dark);
    }
  }
  const leaf = new BufferGeometry();
  leaf.setAttribute('position', new Float32BufferAttribute(P, 3)); leaf.setAttribute('normal', new Float32BufferAttribute(N, 3));
  leaf.setAttribute('uv', new Float32BufferAttribute(U, 2)); leaf.setAttribute('color', new Float32BufferAttribute(C, 3));
  const trunk = mergeGeometries(wood).toNonIndexed(), n = trunk.attributes.position.count;
  trunk.setAttribute('uv', new Float32BufferAttribute(new Float32Array(n * 2).fill(-1), 2));
  trunk.setAttribute('color', new Float32BufferAttribute(new Float32Array(n * 3).fill(1), 3));
  return mergeGeometries([trunk, leaf]);
}

const shapes = light => [crown(false, 2.0, light), crown(false, 1.65, light), crown(true, 2.4, light)];
export const near = shapes(false), far = shapes(true);
export const material = leaves();
/** kind in city.json: [shape, size] */
export const KINDS = { broad: [0, 1.15], round: [1, 1.05], flower: [2, 1.1], young: [1, 0.5] };
