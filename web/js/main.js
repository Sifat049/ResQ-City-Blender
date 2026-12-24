// ResQ City on the web: walk through the Blender city from Notun Bazar to UIU, or fly over it.
import { camera, clock, moveSun, quality, renderer, resize, scene, LEVELS, phone } from './scene.js';
import { DATA, choose, onProgress, start, status } from './city.js';
import { EYE, freeSpot, look, me, move, onMode, setMode, stand, travel, lift } from './walk.js';
import { PLACES } from './places.js';

const $ = id => document.getElementById(id), body = document.body, [X0, Y0, X1, Y1] = DATA.box;

// ------------------------------------------------------------------ the first picture: a slow flight above Notun Bazar
let intro = true;
const calm = matchMedia('(prefers-reduced-motion: reduce)').matches, first = look(-1885, -330, 118, -1300, -105, -22);
stand(first);

function go(place, mode = me.mode) {
  begin();
  const [a, b] = place[mode], to = mode === 'walk' ? look(...freeSpot(a[0], a[1]), EYE, ...b) : look(...a, ...b);
  travel(to, mode, () => say(place));
  mark(place);
  history.replaceState(null, '', '#' + place.id);
}
function begin() { if (!intro) return; intro = false; body.classList.add('in'); $('hello').inert = true; $('bar').inert = $('tools').inert = false; hint(); }
/** From the air to the street below you, or up again. */
function change(mode) {
  begin();
  if (mode === me.mode && !me.busy) return;
  if (mode === 'walk') {
    // land where you look, not under your feet
    const reach = me.y < 4 ? 0 : Math.min(160, me.y / Math.max(0.25, Math.tan(-Math.min(-0.15, me.pitch))));
    const [x, y] = freeSpot(me.x - Math.sin(me.yaw) * reach, -(me.z - Math.cos(me.yaw) * reach));
    travel({ x, y: EYE, z: -y, yaw: me.yaw, pitch: 0.03 }, 'walk');
  } else travel({ x: me.x + Math.sin(me.yaw) * 45, y: 48, z: me.z + Math.cos(me.yaw) * 45, yaw: me.yaw, pitch: -0.42 }, 'fly');
}

// ------------------------------------------------------------------ the map strip
const strip = $('strip'), pins = $('pins');
for (const p of PLACES) {
  const b = document.createElement('button');
  b.className = 'pin'; b.type = 'button'; b.dataset.id = p.id;
  b.style.left = (p.pin[0] - X0) / (X1 - X0) * 100 + '%'; b.style.top = (Y1 - p.pin[1]) / (Y1 - Y0) * 100 + '%';
  b.innerHTML = '<i></i><span></span>'; b.lastChild.textContent = p.name;
  b.addEventListener('click', e => { e.stopPropagation(); go(p); });
  pins.append(b);
  const l = document.createElement('button');
  l.type = 'button'; l.textContent = p.name; l.dataset.id = p.id; l.addEventListener('click', () => go(p));
  $('list').append(l);
}
strip.addEventListener('click', e => {
  const r = strip.getBoundingClientRect(), x = X0 + (e.clientX - r.left) / r.width * (X1 - X0), y = Y1 - (e.clientY - r.top) / r.height * (Y1 - Y0);
  begin(); mark(null);
  if (me.mode === 'walk') { const [a, b] = freeSpot(x, y); travel({ x: a, y: EYE, z: -b, yaw: me.yaw, pitch: 0 }, 'walk'); }
  else travel({ x: x + Math.sin(me.yaw) * 70, y: Math.max(50, Math.min(me.y, 140)), z: -y + Math.cos(me.yaw) * 70, yaw: me.yaw, pitch: -0.55 }, 'fly');
});
function mark(place) { document.querySelectorAll('[data-id]').forEach(b => b.setAttribute('aria-current', place && b.dataset.id === place.id ? 'true' : 'false')); }

let quiet;
function say(place) { const s = $('sign'); s.firstElementChild.textContent = place.bn; s.lastElementChild.textContent = place.name; s.classList.add('on'); clearTimeout(quiet); quiet = setTimeout(() => s.classList.remove('on'), 4200); }
function hint() {
  const t = phone ? (me.mode === 'walk' ? 'Left thumb walks, right thumb looks around' : 'Left thumb flies, right thumb looks around') : me.mode === 'walk' ? 'W A S D to walk, Shift to run, drag to look around' : 'W A S D to fly, E up, Q down, Shift faster, drag to look around';
  $('hint').textContent = t; $('hint').classList.add('on'); me.moved = 0;
}

// ------------------------------------------------------------------ buttons
const show = m => { $('walk').setAttribute('aria-pressed', m === 'walk'); $('fly').setAttribute('aria-pressed', m === 'fly'); body.dataset.mode = m; if (!intro) hint(); };
onMode(show); show(me.mode);
$('walk').addEventListener('click', () => change('walk'));
$('fly').addEventListener('click', () => change('fly'));
$('goWalk').addEventListener('click', () => go(PLACES[0], 'walk'));
$('goFly').addEventListener('click', () => { begin(); setMode('fly'); hint(); });
for (const [id, v] of [['up', 1], ['down', -1]]) { const b = $(id); b.addEventListener('pointerdown', e => { b.setPointerCapture(e.pointerId); lift.v = v; me.busy = null; }); for (const k of ['pointerup', 'pointercancel']) b.addEventListener(k, () => { lift.v = 0; }); }
$('info').addEventListener('click', () => $('about').showModal());
$('about').addEventListener('click', e => { if (e.target === $('about')) $('about').close(); });
$('places').addEventListener('click', () => { const on = body.classList.toggle('list'); $('places').setAttribute('aria-expanded', on); });
$('list').addEventListener('click', () => { body.classList.remove('list'); $('places').setAttribute('aria-expanded', false); });
const full = $('full');
if (!document.documentElement.requestFullscreen) full.hidden = true;
full.addEventListener('click', () => { document.fullscreenElement ? document.exitFullscreen() : document.documentElement.requestFullscreen().catch(() => {}); });
addEventListener('keydown', e => { if (e.target.closest && e.target.closest('dialog') || e.metaKey || e.ctrlKey || e.repeat) return; if (e.code === 'KeyF') change(me.mode === 'walk' ? 'fly' : 'walk'); });
const setLevel = n => { quality.level = n; $('look').value = n; resize(); choose(0, true); };
$('look').addEventListener('change', e => { auto = false; setLevel(+e.target.value); });
$('look').value = quality.level;

// ------------------------------------------------------------------ pictures, one after the other
let auto = true, before = 0, slow = 0, frames = 0;
function frame(now) {
  const dt = Math.min(0.06, (now - before) / 1000 || 0.016);
  // too slow for some seconds: one step simpler. Only when the city is there, because loading is slow anyway
  if (auto && status.quiet && before && !document.hidden) { frames++; slow += now - before > 42 ? 1 : 0; if (frames > 120) { if (slow > 70 && quality.level > 0) setLevel(quality.level - 1); frames = slow = 0; } }
  before = now;
  clock.value = now / 1000;
  if (intro && !calm) { const t = now / 1000; Object.assign(me, first, { x: first.x + Math.min(260, t * 3.2), z: first.z - Math.min(100, t * 1.2), yaw: first.yaw + Math.sin(t * 0.06) * 0.05 }); }
  move(dt);
  choose(now);
  moveSun();
  renderer.render(scene, camera);
  const m = $('me'); m.style.left = (me.x - X0) / (X1 - X0) * 100 + '%'; m.style.top = (Y1 + me.z) / (Y1 - Y0) * 100 + '%'; m.style.setProperty('--a', -me.yaw + 'rad');
  if (me.moved > (me.mode === 'walk' ? 14 : 60) && !me.busy) $('hint').classList.remove('on');
}
const loop = now => { if (!window.CITY.stop) frame(now); requestAnimationFrame(loop); };
window.CITY = { stop: false, frame, me, camera, renderer, scene, status, quality, LEVELS, PLACES, go, stand, look, setMode, freeSpot, begin, choose };

const line = $('load');
onProgress(s => {
  const part = s.done / s.all;
  line.style.setProperty('--p', part);
  $('loadText').textContent = 'Building the city, ' + Math.round(part * 100) + '%';
});
const settled = setInterval(() => { if (status.quiet && status.done > 12) { clearInterval(settled); body.classList.add('ready'); $('loadText').textContent = status.failed ? status.failed + ' of ' + status.all + ' pieces did not load. Reload the page to try again.' : ''; } }, 500);
$('bar').inert = $('tools').inert = true;
resize();
start().then(() => { body.classList.add('street'); const p = PLACES.find(p => '#' + p.id === location.hash); if (p) { const t = p.fly; stand(look(...t[0], ...t[1])); begin(); mark(p); } requestAnimationFrame(loop); });
