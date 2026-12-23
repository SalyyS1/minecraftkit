// Reads the table of effects (data/effects.json) and makes one effect ready to draw or to check.
//   const list = readEffects(kitRoot)            the table as written
//   ready(effect, { radius, color, time })       short words written out, colours as numbers, scaled to another radius
// Runs in Node; ready() and its helpers also run in the browser page.
import { PICTURES } from "./pictures.mjs";
import { clamp } from "./numbers.mjs";

const hex = (text) => { const n = parseInt(text.slice(1), 16); return [(n >> 16) & 255, (n >> 8) & 255, n & 255]; };
export const isHex = (text) => typeof text === "string" && /^#[0-9a-fA-F]{6}$/.test(text);

// From one colour to the four roles of an effect: pale (hot, near), full, deep (cooling), dark (the end).
export function palette(color) {
  const [r, g, b] = isHex(color) ? hex(color) : color, mix = (a, z, t) => a + (z - a) * t;
  return { pale: [r, g, b].map((c) => mix(c, 255, 0.62)), full: [r, g, b], deep: [r * 0.72, g * 0.62, b * 0.7], dark: [r * 0.3, g * 0.27, b * 0.3] };
}

// "full", "#FF8420" or [[time, colour] ...] as numbers.
export function colourOf(value, roles) {
  if (value === undefined) return undefined;
  if (typeof value === "string") {
    if (value in roles) return roles[value];
    if (isHex(value)) return hex(value);
    throw new Error(`unknown colour "${value}": use pale, full, deep, dark or #RRGGBB`);
  }
  if (typeof value[0] === "number") return value;
  if (typeof value[0] === "string") return value.map((one) => colourOf(one, roles)); // a list to pick from (Pieces)
  return value.map(([at, one]) => [at, colourOf(one, roles)]);
}

const grow = (value, k) => (value === undefined ? undefined : typeof value === "number" ? value * k : value.map((v) => (Array.isArray(v) ? [v[0], ...v.slice(1).map((n) => n * k)] : v * k)));
const vector = (value, k) => (Array.isArray(value) ? value.map((v) => (typeof v === "number" ? v * k : v)) : value); // "to" stays a word

// Moments with a name: "hit" = the flying thing arrives, "end" = a lasting effect is stopped. Late adds seconds.
const moment = (at, effect, holds) => (at === "hit" ? effect.travel ?? 0 : at === "end" ? holds ?? 0 : at ?? 0);

export function ready(effect, { radius, color, time } = {}) {
  const k = radius ? radius / effect.radius : 1, pace = time && effect.strike ? time / effect.strike : 1, holds = effect.holds && (time ?? effect.holds);
  const roles = Object.fromEntries(Object.entries(Object.assign({ pale: "#FFFFFF", full: "#FFFFFF", deep: "#A0A0A0", dark: "#303030" }, effect.colors)).map(([name, value]) => [name, isHex(value) ? hex(value) : value]));
  if (color) Object.assign(roles, palette(color));
  const layers = effect.layers.map((from) => {
    const x = Object.assign({}, from);
    x.ends = x.At === "end";
    x.At = Array.isArray(x.At) ? x.At.map((at) => at + (x.Late ?? 0)) : moment(x.At, effect, holds) + (x.Late ?? 0);
    if (holds && !x.ends && x.class === "ParticleEmitter" && x.Rate !== undefined && x.Duration === undefined) x.Duration = Math.max(holds - (Array.isArray(x.At) ? x.At[0] : x.At), 0.01);
    if (holds && !x.ends && x.class !== "ParticleEmitter" && (x.Lifetime === undefined || x.Repeat)) x.Until = holds;
    if (x.Rides && effect.travel && x.Rate !== undefined && x.Duration === undefined) x.Duration = effect.travel;
    if (x.Flat) Object.assign(x, { Orientation: "VelocityPerpendicular", Speed: 0.01, Dir: [0, 1, 0] });
    if (x.Way === "out") Object.assign(x, { Dir: [1, 0, 0], SpreadAngle: [180, x.Lean ?? 6] });
    if (x.Way === "all") Object.assign(x, { SpreadAngle: [180, 180] });
    if (x.Way === "down") Object.assign(x, { Dir: [0, -1, 0] });
    x.Color = colourOf(x.Color ?? "full", roles);
    if (x.class === "ParticleEmitter" && !(x.picture in PICTURES)) throw new Error(`${effect.id}, ${x.name}: there is no picture "${x.picture}"`);
    if (k !== 1) {
      for (const key of ["Radius", "Width", "Width0", "Width1", "Speed", "Piece", "Out", "Up", "Start", "Sway", "Size"]) if (x[key] !== undefined) x[key] = grow(x[key], k);
      for (const key of ["Offset", "From", "To", "Acceleration"]) if (x[key] !== undefined) x[key] = vector(x[key], k);
      if (x.Shape) x.Shape = Object.assign({}, x.Shape, { size: vector(x.Shape.size, k) });
      if (x.Crystals) x.Crystals = x.Crystals.map(([w, far, high, thick, lean]) => [w, far * k, high * k, thick * k, lean]);
      if (x.Range) x.Range = Math.min(x.Range * k, 60);
    }
    if (pace !== 1) {
      x.At = Array.isArray(x.At) ? x.At.map((at) => at * pace) : (x.At ?? 0) * pace;
      if (typeof x.Lifetime === "number" && x.class !== "ParticleEmitter") x.Lifetime *= pace;
      if (x.Duration) x.Duration *= pace;
    }
    return x;
  });
  return Object.assign({}, effect, { layers, roles, radius: radius ?? effect.radius, time: holds ? holds + Math.max(effect.time - effect.holds, 0) : effect.time * pace, holds, scale: k });
}

// Six moments that show an effect best: its own list, or spread over its time (more at the start).
export const momentsOf = (effect) => effect.moments ?? [0.03, 0.1, 0.22, 0.42, 0.68, 0.92].map((k) => Math.round(clamp(k) * effect.time * 100) / 100);
