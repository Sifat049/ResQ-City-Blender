// ResQ City on the web: walk through the Blender city from Notun Bazar to UIU, drive through it, or fly over it.
import { LIGHT, camera, clock, moveSun, quality, renderer, resize, scene, LEVELS, phone } from './scene.js';
import { DATA, choose, onProgress, start, status } from './city.js';
import { EYE, VIEWS, freeSpot, hold, look, me, move, nextView, onMode, setMode, stand, travel, typing } from './walk.js';
import { PLACES } from './places.js';
import * as CARS from './traffic.js';
import * as PEOPLE from './people.js';
import * as IN from './inside.js';
import { bring, getIn, getOut, ride, swap } from './drive.js';
import { horn, hush, loud, motor, sound, toggle, wake } from './sound.js';
import { clockText, day, tallOf, tick } from './day.js';
import { NAMES as HOURS, arrange, dragged, nextDay, pickDay, settings, showHour } from './settings.js';
import * as LIVING from './home.js';
import { within } from './materials.js';

const $ = id => document.getElementById(id), body = document.body, [X0, Y0, X1, Y1] = DATA.box, { KINDS } = CARS;

const { HOME } = LIVING;
if (HOME.show) PLACES.push(LIVING.place);

// ------------------------------------------------------------------ the first picture: a slow flight above Notun Bazar
let intro = true;
const calm = matchMedia('(prefers-reduced-motion: reduce)').matches, first = look(-1885, -330, 118, -1300, -105, -22);
stand(first);

function begin() { if (!intro) return; intro = false; body.classList.add('in'); $('hello').inert = true; $('map').inert = $('tools').inert = false; hint(); }
function go(place, mode = me.mode) {
  begin(); mark(place); history.replaceState(null, '', '#' + place.id);
  const [a, b] = place[mode === 'drive' ? 'walk' : mode];
  if (mode === 'drive') { startDrive(a[0], -a[1], () => say(place)); return; }
  travel(mode === 'walk' ? look(...freeSpot(a[0], a[1]), EYE, ...b) : look(...a, ...b), mode, () => say(place));
}
/** The point on the ground that you look at. */
function ahead() { const reach = me.mode === 'drive' || me.y < 4 ? 0 : Math.min(160, me.y / Math.max(0.25, Math.tan(-Math.min(-0.15, me.pitch)))); return [me.x - Math.sin(me.yaw) * reach, me.z - Math.cos(me.yaw) * reach]; }
function change(mode) {
  begin(); mark(null);
  if (mode === me.mode && !me.busy) return;
  if (mode === 'walk') { if (me.mode === 'drive') { leaveCar(); return; } const [x, z] = ahead(), [a, b] = freeSpot(x, -z); travel({ x: a, y: EYE, z: -b, yaw: me.yaw, pitch: 0.03 }, 'walk'); }
  else if (mode === 'drive') startDrive(...ahead());
  else travel({ x: me.x + Math.sin(me.yaw) * 45, y: 48, z: me.z + Math.cos(me.yaw) * 45, yaw: me.yaw, pitch: -0.42 }, 'fly');
}

// ------------------------------------------------------------------ driving
let kind = 'sedan';
const GARAGE = ['sedan', 'suv', 'micro', 'cng', 'rickshaw', 'bus', 'amb', 'police', 'fire'];
function behindCar(c) { const K = KINDS[c.k], yaw = c.turn - Math.PI / 2, r = 3.4 + Math.max(K.L, 3.4) * 0.95; return { x: c.x + Math.sin(yaw) * r, y: 2.9, z: c.z + Math.cos(yaw) * r, yaw, pitch: -0.04 }; }
let soon = 0;
function startDrive(x, z, done) {
  clearTimeout(soon);
  if (!KINDS.sedan.L) { tell('The cars are still loading'); soon = setTimeout(() => startDrive(x, z, done), 300); return; }
  if (ride.car) parkCar();
  const c = bring(kind, x, z); if (!c) return;
  travel(behindCar(c), 'drive', done);
}
function enterCar(c) { kind = c.k; getIn(c); me.yaw = c.turn - Math.PI / 2; me.pitch = -0.04; IN.leave(); setMode('drive'); }
function parkCar() { const [x, z] = getOut(); motor(null); return [x, z]; }
function leaveCar() { const c = ride.car, yaw = me.yaw, [x, z] = parkCar(); setMode('walk'); stand({ x, y: EYE, z, yaw, pitch: 0 }); if (c) me.turn = c.turn; }
onMode(m => { if (m !== 'drive' && ride.car) parkCar(); });

// ------------------------------------------------------------------ E: whatever makes sense here
let deed = null;
const doorOf = {};
function findDeed() {
  if (intro || me.busy) return null;
  if (me.mode === 'drive') return Math.abs(ride.car.v) < 2.5 ? { text: 'Get out', run: leaveCar } : null;
  if (me.mode === 'walk') {
    if (IN.lift(me.x, me.z)) return { text: 'Use the lift', run: openLift };
    const c = IN.here.b ? null : CARS.nearestCar(me.x, me.z, 2.2); if (c) return { text: 'Drive this ' + KINDS[c.k].name.replace(/^[A-Z](?=[a-z])/, l => l.toLowerCase()), run: () => enterCar(c) };
  }
  const reach = me.mode === 'walk' ? 34 : 75, b = IN.buildings.find(b => b.plan && IN.here.b !== b && IN.away(b, me.x, me.z) < reach && me.y < 60);
  if (b) { const d = doorOf[b.id] || (doorOf[b.id] = IN.doorway(b.id)); if (d) return { text: 'Go inside ' + (['uiu', 'unimart', 'madani_hospital', 'masjid'].includes(b.id) ? b.name : 'the ' + b.name.replace('Vatara Police S', 'police s').replace('Fire S', 'fire s')), run: () => travel({ ...look(d.at[0], -d.at[1], b.plan[0].z + EYE, d.to[0], -d.to[1], b.plan[0].z + EYE) }, 'walk') }; }
  return null;
}
function openLift() {
  const b = IN.here.b, box = $('floors'); box.textContent = '';
  for (let n = b.plan.length - 1; n >= 0; n--) { const q = document.createElement('button'); q.type = 'button'; q.textContent = n || 'Ground'; q.disabled = n === IN.here.n; q.addEventListener('click', () => { $('liftBox').close(); body.classList.add('dark'); setTimeout(() => { const p = IN.toFloor(b, n, me.x, me.z); stand({ x: p.at[0], y: b.plan[n].z + EYE, z: p.at[1], yaw: Math.atan2(-(p.to[0] - p.at[0]), -(p.to[1] - p.at[1])), pitch: 0 }); setTimeout(() => body.classList.remove('dark'), 260); }, 320); }); box.append(q); }
  $('liftBox').showModal();
}
$('liftBox').addEventListener('click', e => { if (e.target === $('liftBox')) $('liftBox').close(); });
$('act').addEventListener('click', () => { if (deed) deed.run(); });

// ------------------------------------------------------------------ the map
const strip = $('map'), pins = $('pins');
for (const p of PLACES) {
  const b = document.createElement('button');
  b.className = p.home ? 'pin home' : 'pin'; b.type = 'button'; b.dataset.id = p.id;
  b.style.left = (p.pin[0] - X0) / (X1 - X0) * 100 + '%'; b.style.top = (Y1 - p.pin[1]) / (Y1 - Y0) * 100 + '%';
  b.innerHTML = '<i></i><span></span>'; b.lastChild.textContent = p.name;
  b.addEventListener('click', e => { e.stopPropagation(); if (!dragged.on) go(p); });
  pins.append(b);
  const l = document.createElement('button');
  l.type = 'button'; l.textContent = p.name; l.dataset.id = p.id; l.addEventListener('click', () => go(p));
  if (p.home) { l.className = 'home'; $('list').prepend(l); } else $('list').append(l);
}
strip.addEventListener('click', e => {
  if (dragged.on) return;
  const r = strip.getBoundingClientRect(), x = X0 + (e.clientX - r.left) / r.width * (X1 - X0), y = Y1 - (e.clientY - r.top) / r.height * (Y1 - Y0);
  begin(); mark(null);
  if (me.mode === 'walk') { const [a, b] = freeSpot(x, y); travel({ x: a, y: EYE, z: -b, yaw: me.yaw, pitch: 0 }, 'walk'); }
  else if (me.mode === 'drive') startDrive(x, -y);
  else travel({ x: x + Math.sin(me.yaw) * 70, y: Math.max(50, Math.min(me.y, 140)), z: -y + Math.cos(me.yaw) * 70, yaw: me.yaw, pitch: -0.55 }, 'fly');
});
function mark(place) { document.querySelectorAll('[data-id]').forEach(b => b.setAttribute('aria-current', place && b.dataset.id === place.id ? 'true' : 'false')); }

let quiet;
function say(place) { const s = $('sign'); s.firstElementChild.textContent = place.bn; s.lastElementChild.textContent = place.name; s.classList.add('on'); clearTimeout(quiet); quiet = setTimeout(() => s.classList.remove('on'), 4200); }
let words;
function tell(text, long = 2600) { $('hint').textContent = text; $('hint').classList.add('on'); clearTimeout(words); words = setTimeout(() => $('hint').classList.remove('on'), long); }

// ------------------------------------------------------------------ keys on the screen, for each way of moving
const HELP = {
  walk: [['W A S D', 'walk'], ['Drag', 'look around'], ['Shift', 'run'], ['E', 'car, door or lift'], ['V', 'change the view'], ['T', 'time of day'], ['M', 'music']],
  drive: [['W', 'gas'], ['S', 'brake, back'], ['A D', 'steer'], ['Space', 'hand brake'], ['V', 'change the view'], ['C', 'other vehicle'], ['H', 'horn'], ['E', 'get out']],
  fly: [['W', 'forward, where you look'], ['S', 'back'], ['A D', 'left, right'], ['E Q', 'up, down'], ['Drag', 'look around'], ['Shift', 'faster'], ['V', 'look straight down']],
};
function hint() {
  const m = me.mode, box = $('keys'); box.textContent = '';
  for (const [k, t] of HELP[m]) { const a = document.createElement('dt'), b = document.createElement('dd'); for (const q of k.split(' ')) { const i = document.createElement('kbd'); i.textContent = q; a.append(i); } b.textContent = t; box.append(a, b); }
  if (phone) tell({ walk: 'Left thumb walks, right thumb looks around', drive: 'Steer on the left, gas and brake on the right', fly: 'Left thumb flies, right thumb looks around' }[m], 6000);
  else tell({ walk: 'W to walk, drag to look around', drive: 'W to drive, A and D to steer', fly: 'Hold W to fly forward, drag to look where you want to go' }[m], 6000);
}

// ------------------------------------------------------------------ buttons
addEventListener('click', e => { if (e.detail && e.target.closest && e.target.closest('button')) document.activeElement.blur(); }, true);      // after a click with the mouse the keys belong to the city again
const show = m => { for (const k of ['walk', 'drive', 'fly']) $(k).setAttribute('aria-pressed', m === k); body.dataset.mode = m; if (!intro) hint(); };
onMode(show); show(me.mode);
for (const k of ['walk', 'drive', 'fly']) $(k).addEventListener('click', () => change(k));
$('goWalk').addEventListener('click', () => go(PLACES[0], 'walk'));
$('goDrive').addEventListener('click', () => go(PLACES[0], 'drive'));
$('goFly').addEventListener('click', () => { begin(); setMode('fly'); hint(); });
$('viewBy').addEventListener('click', () => tell('View: ' + nextView()));
const other = () => { if (!ride.car) return; kind = GARAGE[(GARAGE.indexOf(ride.car.k) + 1) % GARAGE.length]; swap(kind); tell(KINDS[kind].name); };
$('other').addEventListener('click', other);
const beep = () => { if (ride.car) horn(ride.car.k); };
$('horn').addEventListener('click', beep);
for (const [id, code] of [['up', 'KeyE'], ['down', 'KeyQ'], ['ahead', 'KeyW'], ['back', 'KeyS'], ['left', 'KeyA'], ['right', 'KeyD'], ['gas', 'KeyW'], ['brake', 'KeyS']]) hold($(id), code);
const noise = () => { $('music').checked = sound.on; $('loud').value = sound.loud; };
$('music').addEventListener('change', () => { toggle(); noise(); }); $('loud').addEventListener('input', e => loud(+e.target.value)); noise();
for (const k of ['pointerdown', 'keydown']) addEventListener(k, e => { if (e.target.id !== 'music') wake(); }, { capture: true });
$('info').addEventListener('click', () => { $('settings').close(); $('about').showModal(); });
$('set').addEventListener('click', () => $('settings').showModal());
$('settings').addEventListener('click', e => { if (e.target === $('settings')) $('settings').close(); });
const nextHour = () => tell('Time of day: ' + nextDay());
$('dayBy').addEventListener('click', nextHour);
$('about').addEventListener('click', e => { if (e.target === $('about')) $('about').close(); });
$('places').addEventListener('click', () => { const on = body.classList.toggle('list'); $('places').setAttribute('aria-expanded', on); });
addEventListener('pointerdown', e => { if (body.classList.contains('list') && !e.target.closest('#list, #places')) { body.classList.remove('list'); $('places').setAttribute('aria-expanded', false); } }, true);
$('list').addEventListener('click', () => { body.classList.remove('list'); $('places').setAttribute('aria-expanded', false); });
const full = $('full');
if (!document.documentElement.requestFullscreen) full.hidden = true;
full.addEventListener('click', () => { document.fullscreenElement ? document.exitFullscreen() : document.documentElement.requestFullscreen().catch(() => {}); });
addEventListener('keydown', e => {
  if (typing(e) || e.metaKey || e.ctrlKey || e.altKey || e.repeat) return;
  if (deed && (e.code === 'Enter' && e.target.tagName !== 'BUTTON' || e.code === 'KeyE' && me.mode !== 'fly')) deed.run();
  else if (intro) return;
  else if (e.code === 'KeyV') tell('View: ' + nextView());
  else if (e.code === 'KeyF') change(me.mode === 'fly' ? 'walk' : 'fly');
  else if (e.code === 'KeyC') other();
  else if (e.code === 'KeyH') beep();
  else if (e.code === 'KeyT') nextHour();
  else if (e.code === 'KeyM') { toggle(); noise(); }
});
const setLevel = n => { quality.level = n; $('look').value = n; resize(); choose(0, true); };
$('look').addEventListener('change', e => { auto = false; setLevel(+e.target.value); });
$('look').value = quality.level;

// ------------------------------------------------------------------ pictures, one after the other
let auto = true, before = 0, slow = 0, frames = 0, little = 0, where = '';
const youBox = { x: 0, z: 0, turn: 0, half: 0, side: 0, v: 0 };
function frame(now) {
  const dt = Math.min(0.06, (now - before) / 1000 || 0.016);
  // too slow for some seconds: one step simpler. Only when the city is there, because loading is slow anyway
  if (auto && status.quiet && before && !document.hidden) { frames++; slow += now - before > 42 ? 1 : 0; if (frames > 120) { if (slow > 70 && quality.level > 0) setLevel(quality.level - 1); frames = slow = 0; } }
  before = now;
  clock.value = now / 1000; tick(dt);
  if (intro && !calm) { const t = now / 1000; Object.assign(me, first, { x: first.x + Math.min(260, t * 3.2), z: first.z - Math.min(100, t * 1.2), yaw: first.yaw + Math.sin(t * 0.06) * 0.05 }); }
  const c = ride.car, you = CARS.you, out = me.mode !== 'fly' && !me.busy && !IN.here.n;
  you.on = out;
  if (out && c) { you.x = c.x; you.z = c.z; you.half = KINDS[c.k].L * 0.42; you.r = KINDS[c.k].W / 2; you.f = (cs, sn) => c.v * (Math.cos(c.turn) * cs + Math.sin(c.turn) * sn); }
  else if (out) { you.x = me.x; you.z = me.z; you.half = 0.3; you.r = 0.3; you.f = null; }
  CARS.drive(dt);
  move(dt);
  const mosque = !!IN.here.b && IN.here.b.id === 'masjid' && me.mode === 'walk' && !me.busy && IN.away(IN.here.b, camera.position.x, camera.position.z) === 0;
  within(mosque); hush(mosque && me.y > 2.5);                      // no music in the mosque
  { const c = me.mode === 'drive' && ride.car, K = c && KINDS[c.k]; LIGHT.uBeamOn.value = c && c.k !== 'rickshaw' ? 1 : 0; if (c) LIGHT.uBeam.value.set(c.x + Math.cos(c.turn) * (K.mid + K.L / 2), c.z - Math.sin(c.turn) * (K.mid + K.L / 2), Math.cos(c.turn), -Math.sin(c.turn)); }
  IN.show(now, me.mode); LIVING.draw(me.mode === 'walk' && !!IN.here.b && IN.away(IN.here.b, me.x, me.z) === 0, me.mode !== 'fly' && !me.busy); tallOf(innerHeight * 0.9);
  choose(now);
  moveSun();
  let near = null;
  if (me.mode === 'drive' && ride.car) near = Object.assign(youBox, { x: ride.car.x, z: ride.car.z, turn: ride.car.turn, half: KINDS[ride.car.k].L / 2, side: KINDS[ride.car.k].W / 2, v: ride.car.v });
  else if (me.mode === 'walk' && !me.busy) near = Object.assign(youBox, { x: me.x, z: me.z, half: 0, v: 0 });
  PEOPLE.draw(now, near, IN.guests, IN.here.n > 1);
  if (me.mode === 'walk' && me.view === 1 && !me.busy) PEOPLE.person(PEOPLE.self, me.x, me.y - EYE, me.z, me.turn, me.step, me.pace, 0, 0, 0, IN.here.b && IN.away(IN.here.b, me.x, me.z) === 0 ? 1 : 0);
  PEOPLE.riders(PEOPLE.self);
  CARS.draw(); CARS.drawShades(); PEOPLE.drawDone();
  renderer.render(scene, camera);
  if (me.mode === 'drive' && ride.car) motor(Math.abs(ride.car.v) / KINDS[ride.car.k].top, me.gas, KINDS[ride.car.k].L > 6, ride.car.k === 'rickshaw');
  if (now - little > 120) { little = now; panel(); }
}
let shownHour = '';
function panel() {
  const q = clockText(), name = HOURS[day.how] || 'My time', text = name + ' ' + q; if (text !== shownHour) { shownHour = text; $('dayBy').lastElementChild.textContent = /^(Auto|Dhaka|My)/.test(name) ? name + ' ' + q : name; $('dayBy').dataset.night = day.night > 0.5; $('hourText').textContent = q; showHour(); }
  const m = $('me'); m.style.left = (me.x - X0) / (X1 - X0) * 100 + '%'; m.style.top = (Y1 + me.z) / (Y1 - Y0) * 100 + '%'; m.style.setProperty('--a', -me.yaw + 'rad');
  deed = findDeed(); const b = $('act'); b.classList.toggle('on', !!deed); b.disabled = !deed; if (deed && b.lastElementChild.textContent !== deed.text) b.lastElementChild.textContent = deed.text; b.firstElementChild.textContent = me.mode === 'fly' ? 'Enter' : 'E';
  if (me.mode === 'drive' && ride.car) $('speed').firstElementChild.textContent = Math.round(Math.abs(ride.car.v) * 3.6);
  const h = IN.here, t = me.mode === 'walk' && !me.busy && h.b && IN.away(h.b, me.x, me.z) === 0 ? h.b.name + (h.b.plan.length > 1 ? ', ' + (h.stair ? 'stairs' : h.n ? 'floor ' + h.n : 'ground floor') : '') + (!IN.ready() ? ': the rooms are loading' : h.room && !h.stair && h.room.use !== 'lobby' ? ': ' + h.room.name : '') : '';
  if (t !== where) { where = t; body.classList.toggle('indoors', !!t); arrange(); $('room').textContent = t; $('room').classList.toggle('on', !!t); }
}
const loop = now => { if (!window.CITY.stop) frame(now); requestAnimationFrame(loop); };
window.CITY = { stop: false, frame, me, camera, renderer, scene, status, quality, LEVELS, PLACES, VIEWS, go, stand, look, setMode, freeSpot, begin, choose, change, nextView, move, ride, CARS, PEOPLE, IN, deed: () => deed, sound, day, pickDay, LIGHT, LIVING, settings, arrange };

let clicked = 0;
const line = $('load');
onProgress(s => {
  const part = s.done / s.all;
  line.style.setProperty('--p', part);
  $('loadText').textContent = 'Building the city, ' + Math.round(part * 100) + '%';
});
const settled = setInterval(() => { if (status.quiet && status.done > 12) { clearInterval(settled); body.classList.add('ready'); $('loadText').textContent = status.failed ? status.failed + ' of ' + status.all + ' pieces did not load. Reload the page to try again.' : ''; } }, 500);
$('map').inert = $('tools').inert = true;
resize(); arrange();
if (LIVING.setting) $('view').addEventListener('click', e => { if (me.moved > 40 && Math.abs(me.moved - clicked) > 6) { clicked = me.moved; return; } clicked = me.moved; const h = LIVING.choose(e, renderer.domElement); if (h) tell(`Home: x: ${h.x}, y: ${h.y}`, 60000); });
start([CARS.loadVehicles, PEOPLE.start]).then(() => { body.classList.add('street'); const p = PLACES.find(p => '#' + p.id === location.hash); if (p) { const t = p.fly; stand(look(...t[0], ...t[1])); begin(); mark(p); } requestAnimationFrame(loop); });
