// A soft piece of music (our own, tools/music/make_music.py), the engine of your vehicle and its horn. Browsers allow sound only after the first click.
const LOOP = 64.8649;                                      // seconds of the piece without the extra bit at both ends
let ctx = null, music = null, engine = null, asked = false;
export const sound = { on: true, loud: 60 };
try { sound.on = localStorage.getItem('city.sound') !== 'off'; const l = parseInt(localStorage.getItem('city.loud'), 10); if (l >= 0 && l <= 100) sound.loud = l; } catch (e) { /* no storage: sound stays on */ }

export function wake() {
  if (!sound.on || typeof AudioContext === 'undefined') return;
  if (!ctx) { ctx = new AudioContext(); music = ctx.createGain(); music.gain.value = 0; music.connect(ctx.destination); }
  if (ctx.state === 'suspended') ctx.resume();
  if (asked) return; asked = true;
  fetch('music/stroll.mp3').then(r => { if (!r.ok) throw new Error('HTTP ' + r.status); return r.arrayBuffer(); }).then(b => ctx.decodeAudioData(b)).then(b => {
    const s = ctx.createBufferSource(); s.buffer = b; s.loop = true; s.loopStart = 0.2; s.loopEnd = 0.2 + LOOP; s.connect(music); s.start(0, 0.2); level();
  }).catch(e => { asked = false; console.warn('Music:', e.message); });
}
let quiet = false;
function level(slow = 1.8) { if (music) music.gain.setTargetAtTime(sound.on && !quiet ? sound.loud / 200 : 0, ctx.currentTime, sound.on ? slow : 0.15); }
export function loud(v) { sound.loud = v; try { localStorage.setItem('city.loud', v); } catch (e) { /* nothing */ } level(0.1); }
/** The music goes away softly in the mosque, and comes back outside. */
export function hush(on) { if (on !== quiet) { quiet = on; level(0.7); } }
export function toggle() { sound.on = !sound.on; try { localStorage.setItem('city.sound', sound.on ? 'on' : 'off'); } catch (e) { /* nothing */ } wake(); level(); if (!sound.on) motor(null); return sound.on; }
addEventListener('visibilitychange', () => { if (!ctx) return; if (document.hidden) ctx.suspend(); else if (sound.on) ctx.resume(); });

/** share: how fast compared to the fastest speed (0 to 1), gas: 0 to 1; null: no engine. big: a bus or a truck. */
export function motor(share, gas = 0, big = false, silent = false) {
  if (!ctx || !sound.on && !engine) return;
  if (share === null || silent) { if (engine) engine.out.gain.setTargetAtTime(0, ctx.currentTime, 0.12); return; }
  if (!engine) {
    const a = ctx.createOscillator(), b = ctx.createOscillator(), f = ctx.createBiquadFilter(), out = ctx.createGain(); a.type = 'sawtooth'; b.type = 'triangle'; f.type = 'lowpass'; f.frequency.value = 260; out.gain.value = 0;
    a.connect(f); b.connect(f); f.connect(out); out.connect(ctx.destination); a.start(); b.start(); engine = { a, b, f, out };
  }
  const gear = share * 4.2, r = share < 0.04 ? 0 : 0.35 + (gear % 1) * 0.65, hz = (big ? 34 : 48) * (1 + r * 1.5), t = ctx.currentTime;
  engine.a.frequency.setTargetAtTime(hz, t, 0.08); engine.b.frequency.setTargetAtTime(hz * 0.5, t, 0.08); engine.f.frequency.setTargetAtTime(170 + 420 * share + 260 * gas, t, 0.08);
  engine.out.gain.setTargetAtTime(sound.on ? 0.035 + 0.05 * gas + 0.03 * share : 0, t, 0.1);
}
export function horn(kind = 'car', far = 0) {
  if (!ctx || !sound.on) return; const t = ctx.currentTime, g = ctx.createGain(), v = 0.10 / (1 + far * 0.12), long = kind === 'rickshaw' ? 0.5 : 0.32;
  g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(v, t + 0.02); g.gain.setValueAtTime(v, t + long - 0.06); g.gain.linearRampToValueAtTime(0, t + long); g.connect(ctx.destination);
  for (const f of kind === 'rickshaw' ? [2100, 2640] : kind === 'bus' ? [230, 290] : kind === 'cng' ? [620, 660] : [410, 515]) { const o = ctx.createOscillator(); o.type = kind === 'rickshaw' ? 'sine' : 'square'; o.frequency.value = f; const q = ctx.createBiquadFilter(); q.type = 'lowpass'; q.frequency.value = kind === 'rickshaw' ? 5000 : 1500; o.connect(q); q.connect(g); o.start(t); o.stop(t + long); }
}
