// A small synthesiser: tones, noise, struck and plucked things, a room. Every sound of the kit is made with it (recipes.mjs).
// Runs in Node and in the browser page. No recordings, no samples: what comes out belongs to whoever runs it.
//   const t = new Track(0.4, { seed: 3 });
//   t.tone({ hz: 380, to: 920, time: 0.07, vol: 0.8 });      a pop: a sine that jumps up
//   t.noise({ hz: 2400, q: 1.5, time: 0.03, vol: 0.3 });     a click on top
//   t.done(0.8)  ->  { rate, left, right, loop }             loudest point 0.8, no bump at the start and the end
import { chance, clamp } from "./numbers.mjs";

export const RATE = 44100;
const TAU = Math.PI * 2;
const NAMES = { C: 0, D: 2, E: 4, F: 5, G: 7, A: 9, B: 11 };

// "C4" = 261.6 Hz, "F#3", "Bb5"; numbers pass through.
export function pitch(note) {
  if (typeof note === "number") return note;
  const [, letter, sign, octave] = /^([A-G])([#b]?)(-?\d)$/.exec(note);
  return 440 * 2 ** ((NAMES[letter] + (sign === "#" ? 1 : sign === "b" ? -1 : 0) + (Number(octave) + 1) * 12 - 69) / 12);
}
// A value over the time of one tone: number, or [[seconds, value] ...] with straight lines between.
const over = (value, t) => {
  if (typeof value === "number") return value;
  let a = value[0];
  for (const b of value) { if (t <= b[0]) return b[0] === a[0] ? b[1] : a[1] + ((b[1] - a[1]) * (t - a[0])) / (b[0] - a[0]); a = b; }
  return a[1];
};
// The corner of a saw or square, rounded so that it does not whistle.
const corner = (p, d) => (p < d ? ((p /= d), p + p - p * p - 1) : p > 1 - d ? ((p = (p - 1) / d), p * p + p + p + 1) : 0);
const SINE = Float32Array.from({ length: 4098 }, (_, i) => Math.sin((TAU * i) / 4096)); // reading a table is three times faster than Math.sin
const sine = (p) => { const x = p * 4096, i = x | 0; return SINE[i] + (SINE[i + 1] - SINE[i]) * (x - i); };
const WAVES = {
  sine,
  triangle: (p) => 1 - 4 * Math.abs(p - 0.5),
  saw: (p, d) => 2 * p - 1 - corner(p, d),
  square: (p, d) => (p < 0.5 ? 1 : -1) + corner(p, d) - corner((p + 0.5) % 1, d),
};
// Ringing bodies: [times the first tone, strength, how long it rings].
export const BODIES = {
  bell: [[1, 1, 1], [2, 0.6, 0.8], [2.76, 0.4, 0.55], [5.4, 0.25, 0.35], [8.93, 0.12, 0.2]],
  metal: [[1, 0.8, 1], [1.51, 0.9, 0.85], [1.99, 0.6, 0.7], [2.44, 0.7, 0.6], [3.01, 0.4, 0.5], [4.24, 0.35, 0.35], [5.61, 0.2, 0.25]],
  coin: [[1, 0.9, 1], [2.32, 0.5, 0.7], [3.83, 0.35, 0.5], [5.2, 0.2, 0.3]],
  wood: [[1, 1, 1], [2.57, 0.45, 0.55], [4.16, 0.2, 0.35]],
  glass: [[1, 1, 1], [1.83, 0.5, 0.8], [2.71, 0.45, 0.6], [4.4, 0.25, 0.4]],
  marimba: [[1, 1, 1], [3.93, 0.28, 0.35], [9.2, 0.08, 0.12]],
  stone: [[1, 1, 0.6], [1.41, 0.8, 0.5], [2.09, 0.6, 0.4], [2.93, 0.4, 0.3]],
};

export class Track {
  constructor(seconds, { seed = 1, stereo = false, loop = false, rate = RATE } = {}) {
    this.rate = rate; this.n = Math.round(seconds * rate); this.loop = loop; this.next = chance(seed);
    this.left = new Float32Array(this.n); this.right = stereo ? new Float32Array(this.n) : null;
  }
  // Adds one value; what is longer than a loop goes on at its beginning.
  put(i, value, pan = 0) {
    if (i >= this.n) { if (!this.loop) return; i %= this.n; }
    if (!this.right) this.left[i] += value;
    else { this.left[i] += value * Math.min(1, 1 - pan); this.right[i] += value * Math.min(1, 1 + pan); }
  }
  shape(t, { attack = 0.002, hold = 0, fall = 0.2, cut }) {
    const rise = t < attack ? t / attack : 1, rest = t - attack - hold;
    return rise * (rest > 0 ? Math.exp((-6.9 * rest) / fall) : 1) * (cut ? clamp((cut - t) / 0.01) : 1);
  }
  length(o) { return Math.round(((o.cut ?? (o.attack ?? 0.002) + (o.hold ?? 0) + (o.fall ?? 0.2)) + 0.002) * this.rate); }

  // hz to `to` within `glide` seconds. shake = [per second, share], fm = [ratio, depth, fall]: a second tone that bends the first.
  // bed = true: sounds through a whole loop without begin and end; hz must then fit into the loop a whole number of times.
  tone(o) {
    const start = Math.round((o.at ?? 0) * this.rate), hz = pitch(o.hz), to = o.to === undefined ? hz : pitch(o.to), wave = WAVES[o.wave ?? "sine"];
    const e = Object.assign({}, o, o.time ? { fall: Math.max(o.time - (o.attack ?? 0.002) - (o.hold ?? 0), 0.004) } : {}), n = o.bed ? this.n : this.length(e), glide = o.glide ?? o.time ?? e.fall ?? 0.2, vol = o.vol ?? 0.5;
    const moves = o.curve || to !== hz || o.shake, bend = o.bend ?? 1, rise = Math.max((o.attack ?? 0.002) * this.rate, 1), flat = rise + (o.hold ?? 0) * this.rate, fade = Math.exp(-6.9 / ((e.fall ?? 0.2) * this.rate)), dim = o.fm ? Math.exp(-6.9 / ((o.fm[2] ?? e.fall ?? 0.2) * this.rate)) : 1;
    let p = o.phase ?? 0, q = 0, f = hz, body = 1, depth = o.fm ? o.fm[1] / TAU : 0;
    for (let i = 0; i < n; i++) {
      const t = i / this.rate;
      if (moves && i % 8 === 0) {
        f = Array.isArray(o.curve) ? over(o.curve, t) : t >= glide ? to : hz * (to / hz) ** (t / glide) ** bend;
        if (o.shake) f *= 1 + o.shake[1] * Math.sin(TAU * o.shake[0] * t) * clamp(t / (o.shake[2] ?? 0.01));
      }
      let at = (p += f / this.rate);
      if (o.fm) { q += (f * o.fm[0]) / this.rate; at += depth * sine(q - Math.floor(q)); depth *= dim; }
      let loud = vol;
      if (!o.bed) { if (i < rise) loud *= i / rise; else if (i > flat) loud *= body *= fade; if (o.cut) loud *= clamp((o.cut - t) / 0.01); }
      if (o.wobble) loud *= 1 - o.wobble[1] * (0.5 + 0.5 * Math.sin(TAU * o.wobble[0] * t));
      this.put(start + i, wave(at - Math.floor(at), Math.min(f / this.rate, 0.4)) * loud, o.pan);
    }
    return this;
  }
  // Noise through a filter. kind: band, low, high. hz may be a list [[seconds, hz] ...]. bed = true: fills a whole loop without a seam.
  noise(o) {
    const start = Math.round((o.at ?? 0) * this.rate), e = Object.assign({}, o, o.time ? { fall: Math.max(o.time - (o.attack ?? 0.002) - (o.hold ?? 0), 0.004) } : {}), join = o.bed ? Math.round(1.2 * this.rate) : 0;
    const n = o.bed ? this.n + join : this.length(e), vol = o.vol ?? 0.5, kind = o.kind ?? "band", q = o.q ?? 1, out = o.bed ? new Float32Array(n) : null;
    let low = 0, band = 0, b0 = 0, b1 = 0, b2 = 0, g = 0, a1 = 0;
    for (let i = 0; i < n; i++) {
      let x = this.next() * 2 - 1;
      if (o.pink) { b0 = 0.99765 * b0 + x * 0.099046; b1 = 0.963 * b1 + x * 0.2965164; b2 = 0.57 * b2 + x * 1.0526913; x = (b0 + b1 + b2 + x * 0.1848) * 0.24; }
      const t = i / this.rate;
      if (i % 32 === 0) { g = Math.tan((Math.PI * clamp(over(o.hz ?? 1000, t), 20, this.rate * 0.45)) / this.rate); a1 = 1 / (1 + g * (g + 1 / q)); }
      const v = (band + g * (x - low)) * a1, l = low + g * v; // a filter that stays calm while its corner moves
      band = 2 * v - band; low = 2 * l - low;
      const y = kind === "low" ? l : kind === "high" ? x - v / q - l : v / Math.sqrt(q) * 1.4;
      if (out) out[i] = y; else this.put(start + i, y * this.shape(t, e) * vol * (o.grain ? (this.next() < o.grain ? 1 : 0.12) : 1), o.pan);
    }
    if (out) for (let i = 0; i < this.n; i++) {
      const k = i < join ? i / join : 1, y = k < 1 ? out[i] * Math.sin((k * Math.PI) / 2) + out[this.n + i] * Math.cos((k * Math.PI) / 2) : out[i];
      this.put(i, y * vol * (o.swell ? o.swell(i / this.n) : 1), o.pan);
    }
    return this;
  }
  // Something is struck and rings.
  strike(o) {
    const body = typeof o.body === "string" ? BODIES[o.body] : o.body ?? BODIES.bell, hz = pitch(o.hz), fall = o.fall ?? 0.5, vol = (o.vol ?? 0.5) / Math.sqrt(body.length);
    for (const [ratio, strong, rings] of body) if (hz * ratio < this.rate * 0.45) this.tone({ at: o.at, hz: hz * ratio * (1 + (this.next() - 0.5) * (o.loose ?? 0)), fall: fall * rings, attack: o.attack ?? 0.001, vol: vol * strong, pan: o.pan, phase: this.next() * 0.1 });
    return this;
  }
  // A string: a short burst of noise that runs in a circle and gets softer.
  pluck(o) {
    const hz = pitch(o.hz), size = Math.max(2, Math.round(this.rate / hz)), ring = Float32Array.from({ length: size }, () => this.next() * 2 - 1), start = Math.round((o.at ?? 0) * this.rate), fall = o.fall ?? 1, n = Math.round(fall * this.rate), soft = o.soft ?? 0.5, keep = 0.001 ** (1 / (fall * hz));
    for (let k = 0; k < 2; k++) for (let i = 0; i < size; i++) ring[i] = (ring[i] + ring[(i + 1) % size]) / 2;
    for (let i = 0, at = 0; i < n; i++) { const now = ring[at], next = (at + 1) % size; ring[at] = (now * (1 - soft) + ring[next] * soft) * keep; this.put(start + i, now * (o.vol ?? 0.5) * clamp((n - i) / 400), o.pan); at = next; }
    return this;
  }
  // Bubbles, drops: short sines that jump up. count of them between from and until, low to high Hz.
  drops({ from = 0, until, count, low = 400, high = 1200, vol = 0.3, fall = 0.07, up = 1.7, wide = 0 }) {
    for (let i = 0; i < count; i++) { const hz = low * (high / low) ** this.next(); this.tone({ at: from + (until - from) * this.next(), hz, to: hz * up, time: fall * (0.6 + 0.8 * this.next()), vol: vol * (0.4 + 0.6 * this.next()), pan: (this.next() * 2 - 1) * wide }); }
    return this;
  }
  // A small room: wet = share of the echo, size in seconds until it is gone.
  room({ size = 0.8, wet = 0.2, soft = 0.4 } = {}) {
    const lanes = this.right ? [this.left, this.right] : [this.left], turns = this.loop ? 2 : 1;
    lanes.forEach((lane, side) => {
      const n = lane.length, sum = new Float32Array(n);
      for (const ms of [29.7, 37.1, 41.1, 43.7]) {
        const d = Math.round(((ms + side * 0.6) / 1000) * this.rate), line = new Float32Array(d), keep = 0.001 ** (ms / 1000 / size);
        let last = 0, k = 0; // k goes on from lap to lap, otherwise a loop clicks at its seam
        for (let turn = 0; turn < turns; turn++) for (let i = 0; i < n; i++) { const y = line[k]; last = y * (1 - soft) + last * soft; line[k] = lane[i] + last * keep; if (turn === turns - 1) sum[i] += y; k = k + 1 === d ? 0 : k + 1; }
      }
      for (const ms of [5, 1.7]) { // makes the echo thicker
        const d = Math.round((ms / 1000) * this.rate), line = new Float32Array(d), dry = sum.slice();
        let k = 0;
        for (let turn = 0; turn < turns; turn++) for (let i = 0; i < n; i++) { const y = line[k]; line[k] = dry[i] + y * 0.7; sum[i] = y - line[k] * 0.7; k = k + 1 === d ? 0 : k + 1; }
      }
      for (let i = 0; i < n; i++) lane[i] = lane[i] * (1 - wet * 0.5) + sum[i] * wet * 0.32;
    });
    return this;
  }
  // Presses loud parts together: more body for blows and booms.
  drive(strong = 2) { for (const lane of this.lanes()) for (let i = 0; i < lane.length; i++) lane[i] = Math.tanh(lane[i] * strong); return this; }
  // Takes away what is above hz (warm, dull, behind a wall).
  dull(hz) {
    const g = 1 - Math.exp((-TAU * hz) / this.rate);
    for (const lane of this.lanes()) { let a = 0, b = 0; for (let turn = 0; turn < (this.loop ? 2 : 1); turn++) for (let i = 0; i < lane.length; i++) { a += g * (lane[i] - a); b += g * (a - b); if (turn === (this.loop ? 1 : 0)) lane[i] = b; } }
    return this;
  }
  lanes() { return this.right ? [this.left, this.right] : [this.left]; }

  done(peak = 0.8) {
    const lanes = this.lanes();
    if (!this.loop) for (const lane of lanes) { let x0 = 0, y0 = 0; for (let i = 0; i < lane.length; i++) { const x = lane[i]; y0 = x - x0 + 0.9975 * y0; x0 = x; lane[i] = y0; } } // no direct current
    let most = 1e-9;
    for (const lane of lanes) for (const v of lane) most = Math.max(most, Math.abs(v));
    let end = this.n;
    if (!this.loop) { while (end > 1000 && lanes.every((lane) => Math.abs(lane[end - 1]) < most * 0.0015)) end--; end = Math.min(end + 200, this.n); }
    const cut = lanes.map((lane) => { const out = lane.slice(0, end); for (let i = 0; i < end; i++) out[i] *= (peak / most) * (this.loop ? 1 : Math.min(1, i / 24, (end - 1 - i) / 180)); return out; });
    return { rate: this.rate, left: cut[0], right: cut[1] ?? null, loop: this.loop, seconds: end / this.rate };
  }
}

// 16 bit WAV, the plainest file Roblox takes (wav, ogg, mp3, flac; at most 20 MB, 7 minutes, 48 kHz).
export function wav({ rate, left, right }) {
  const lanes = right ? [left, right] : [left], n = left.length, bytes = new Uint8Array(44 + n * lanes.length * 2), view = new DataView(bytes.buffer);
  const word = (at, text) => { for (let i = 0; i < text.length; i++) bytes[at + i] = text.charCodeAt(i); };
  word(0, "RIFF"); view.setUint32(4, bytes.length - 8, true); word(8, "WAVEfmt "); view.setUint32(16, 16, true); view.setUint16(20, 1, true); view.setUint16(22, lanes.length, true);
  view.setUint32(24, rate, true); view.setUint32(28, rate * lanes.length * 2, true); view.setUint16(32, lanes.length * 2, true); view.setUint16(34, 16, true); word(36, "data"); view.setUint32(40, n * lanes.length * 2, true);
  for (let i = 0, at = 44; i < n; i++) for (const lane of lanes) { view.setInt16(at, Math.round(clamp(lane[i], -1, 1) * 32767), true); at += 2; }
  return bytes;
}

// What a sound is like in numbers, for people and programs that cannot hear it.
export function measure({ rate, left, right, loop }) {
  const n = left.length, mono = right ? left.map((v, i) => (v + right[i]) / 2) : left;
  let sum = 0, peak = 0;
  for (const v of mono) { sum += v * v; peak = Math.max(peak, Math.abs(v)); }
  // what is left on the speaker of a phone, which plays nothing below about 350 Hz
  const c = 1 / (1 + (TAU * 350) / rate); let y1 = 0, x1 = 0, y2 = 0, x2 = 0, left2 = 0;
  for (const v of mono) { y1 = c * (y1 + v - x1); x1 = v; const w = c * (y2 + y1 - x2); x2 = y1; y2 = w; left2 += w * w; }
  // brightness: middle of the spectrum, from crossings of zero weighted by strength in windows of 10 ms
  const size = Math.round(rate * 0.01); let heavy = 0, weight = 0, loudest = 0, loudAt = 0;
  for (let i = 0; i + size < n; i += size) { let s = 0, c = 0; for (let k = 1; k < size; k++) { s += mono[i + k] ** 2; if (mono[i + k] >= 0 !== mono[i + k - 1] >= 0) c++; } heavy += s * (c / 2 / 0.01); weight += s; if (s > loudest) { loudest = s; loudAt = i / rate; } }
  // the step from the end back to the beginning, measured against the biggest step inside: above 1 a loop would click
  let jump = 1e-9; for (let i = 1; i < n; i++) jump = Math.max(jump, Math.abs(mono[i] - mono[i - 1]));
  const seam = loop ? Math.abs(mono[0] - mono[n - 1]) / jump : Math.abs(mono[n - 1]);
  return { seconds: Math.round((n / rate) * 1000) / 1000, peak: Math.round(peak * 100) / 100, loud: Math.round(Math.sqrt(sum / n) * 1000) / 1000, phone: Math.round(Math.sqrt(left2 / Math.max(sum, 1e-9)) * 100) / 100, bright: Math.round(heavy / Math.max(weight, 1e-9)), loudest: Math.round(loudAt * 1000) / 1000, seam: Math.round(seam * 1000) / 1000 };
}
