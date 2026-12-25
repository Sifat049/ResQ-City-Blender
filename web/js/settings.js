// The settings: hour of the day, place and size of the map, music, graphics. They stay in this browser.
import { day, setDay } from './day.js';

const $ = id => document.getElementById(id), body = document.body, KEY = 'city.settings';
export const settings = { day: 'auto', map: 'tl', x: 0.02, y: 0.1, size: 1, keys: true };
try { const s = JSON.parse(localStorage.getItem(KEY) || '{}'); for (const k in settings) if (typeof s[k] === typeof settings[k]) settings[k] = s[k]; } catch (e) { /* no storage: the usual settings */ }
export const save = () => { try { localStorage.setItem(KEY, JSON.stringify(settings)); } catch (e) { /* nothing */ } };

// ------------------------------------------------------------------ the map
const map = $('map'), WIDE = [0.72, 1, 1.4], clamp = (v, a, b) => Math.max(a, Math.min(b, v));
/** Puts the map where it belongs, and everything else beside it. */
export function arrange() {
  const W = innerWidth, H = innerHeight, small = W <= 640, tools = $('tools').getBoundingClientRect(), row = [...$('tools').children].reduce((a, o) => { const r = o.getBoundingClientRect(); return r.width ? { left: Math.min(a.left, r.left), bottom: Math.max(a.bottom, r.bottom) } : a; }, { left: W, bottom: tools.top }), gap = 14;
  const on = settings.map !== 'off' && !body.classList.contains('indoors') || body.classList.contains('moving');
  let w = Math.min(W - 2 * gap, (small ? W - 2 * gap : clamp(W * 0.40, 230, 560)) * (small ? Math.min(1, WIDE[settings.size]) : WIDE[settings.size])), h = w * 423 / 1600;
  if (H < 520) w = Math.min(w, 300 * WIDE[settings.size]), h = w * 423 / 1600;
  const p = settings.map, room = row.left - gap - 12; if (p === 'tl' && w > room && room >= 200) { w = room; h = w * 423 / 1600; }      // a little smaller, so that it fits beside the buttons
  let x = gap, y = gap;
  if (p === 'free') { x = settings.x * (W - w); y = settings.y * (H - h); }
  else {
    x = p[1] === 'l' ? gap : p[1] === 'r' ? W - w - gap : (W - w) / 2;
    y = p[0] === 'b' ? H - h - 18 : x + w > row.left - 8 ? row.bottom + 10 : gap;                                     // under the buttons when there is no room beside them
  }
  x = clamp(x, 6, Math.max(6, W - w - 6)); y = clamp(y, 6, Math.max(6, H - h - 6));
  map.style.cssText = `width:${w}px;left:${x}px;top:${y}px`; map.hidden = !on;
  // messages in the middle go below the map when it is up there; the other things at the bottom go above it when it is down there
  const top = on && y < H * 0.4, low = on && y + h > H * 0.72, hit = (a, b) => x < b && x + w > a, set = (k, v) => body.style.setProperty(k, Math.round(v) + 'px');
  const half = Math.min(190, W / 2 - 10), over = row.left < W / 2 + half ? row.bottom : 0;
  set('--mid', Math.max(over + 14, top && hit(W / 2 - half, W / 2 + half) ? y + h + 14 : 0, 74));
  set('--load', top && x < 200 ? y + h + 10 : small ? row.bottom + 10 : 16);
  set('--left', low && hit(0, 330) ? H - y + 12 : 16); set('--right', low && hit(W - 340, W) ? H - y + 12 : 16); set('--deed', low && hit(W / 2 - 170, W / 2 + 170) ? H - y + 14 : 18);
  set('--dashTop', small ? Math.max(row.bottom + 10, top && hit(W - 260, W) ? y + h + 12 : 0) : 14);
  document.querySelectorAll('[data-place]').forEach(b => b.setAttribute('aria-pressed', b.dataset.place === settings.map));
}
/** The map can be dragged. A click without moving goes to that place (main.js). */
let grip = null; export const dragged = { on: false };
map.addEventListener('pointerdown', e => { dragged.on = false; if (e.button) return; const r = map.getBoundingClientRect(); grip = { id: e.pointerId, x: e.clientX, y: e.clientY, dx: e.clientX - r.left, dy: e.clientY - r.top, w: r.width, h: r.height }; });
addEventListener('pointermove', e => {
  if (!grip || e.pointerId !== grip.id) return;
  if (!dragged.on) { if (Math.hypot(e.clientX - grip.x, e.clientY - grip.y) < 9) return; dragged.on = true; map.setPointerCapture(e.pointerId); map.classList.add('drag'); }
  settings.map = 'free'; settings.x = clamp((e.clientX - grip.dx) / Math.max(1, innerWidth - grip.w), 0, 1); settings.y = clamp((e.clientY - grip.dy) / Math.max(1, innerHeight - grip.h), 0, 1); arrange();
});
for (const k of ['pointerup', 'pointercancel']) addEventListener(k, e => { if (!grip || e.pointerId !== grip.id) return; grip = null; map.classList.remove('drag'); if (dragged.on) { save(); setTimeout(() => { dragged.on = false; }, 0); } });
for (const b of document.querySelectorAll('[data-place]')) b.addEventListener('click', () => { settings.map = b.dataset.place; save(); arrange(); });
const sizes = document.querySelectorAll('[data-size]'), pickSize = () => sizes.forEach(b => b.setAttribute('aria-pressed', +b.dataset.size === settings.size));
for (const b of sizes) b.addEventListener('click', () => { settings.size = +b.dataset.size; save(); pickSize(); arrange(); }); pickSize();
$('showKeys').checked = settings.keys; $('showKeys').addEventListener('change', e => { settings.keys = e.target.checked; save(); body.classList.toggle('nokeys', !settings.keys); }); body.classList.toggle('nokeys', !settings.keys);
addEventListener('resize', arrange); { const o = new ResizeObserver(arrange); for (const b of $('tools').children) o.observe(b); }

// ------------------------------------------------------------------ the hour
export const NAMES = { auto: 'Auto', dhaka: 'Dhaka time', morning: 'Morning', noon: 'Noon', afternoon: 'Afternoon', evening: 'Evening', night: 'Night' };
const slide = $('hour'), chips = document.querySelectorAll('[data-day]');
function mark() { chips.forEach(b => b.setAttribute('aria-pressed', b.dataset.day === String(day.how))); }
export function pickDay(how, soft = true) { settings.day = String(how); save(); setDay(settings.day, soft); mark(); }
for (const b of chips) b.addEventListener('click', () => pickDay(b.dataset.day));
slide.addEventListener('input', () => { pickDay((slide.value / 10).toFixed(1), false); });
/** The next one in the row, for the button at the top and the key T. */
export function nextDay() { const l = Object.keys(NAMES).filter(k => k !== 'dhaka'), i = l.indexOf(day.how); pickDay(l[(i + 1) % l.length]); return NAMES[day.how]; }
export const showHour = () => { if (document.activeElement !== slide) slide.value = Math.round(day.hour * 10); };
setDay(settings.day, false); mark();
