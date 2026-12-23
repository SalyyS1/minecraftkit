// Small sums for effects: curves over a life, colours, chance with a seed, vectors. Runs in Node and in the browser page.

export const lerp = (a, b, t) => a + (b - a) * t;
export const clamp = (x, lo = 0, hi = 1) => (x < lo ? lo : x > hi ? hi : x);

// The same seed gives the same numbers on every computer.
export function chance(seed) {
  let state = (seed * 2654435761) >>> 0;
  const next = () => {
    state = (state + 0x6d2b79f5) >>> 0;
    let t = Math.imul(state ^ (state >>> 15), 1 | state);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
  next.between = (lo, hi) => lo + (hi - lo) * next();
  next.whole = (lo, hi) => lo + Math.floor(next() * (hi - lo + 1));
  return next;
}

// A value over a life: one number, or [[time, value], [time, value, spread] ...]. spin (-1 to 1) moves inside the spread.
export function curve(value, t, spin = 0, missing = 0) {
  if (value === undefined || value === null) return missing;
  if (typeof value === "number") return value;
  let before = value[0];
  if (t <= before[0]) return before[1] + (before[2] ?? 0) * spin;
  for (let i = 1; i < value.length; i++) {
    const point = value[i];
    if (t <= point[0]) {
      const k = point[0] === before[0] ? 1 : (t - before[0]) / (point[0] - before[0]);
      return lerp(before[1], point[1], k) + lerp(before[2] ?? 0, point[2] ?? 0, k) * spin;
    }
    before = point;
  }
  return before[1] + (before[2] ?? 0) * spin;
}

// A colour over a life: [r, g, b] from 0 to 255, or [[time, [r, g, b]] ...]. Gives three numbers from 0 to 1.
export function colourAt(value, t) {
  if (!value) return [1, 1, 1];
  if (typeof value[0] === "number") return [value[0] / 255, value[1] / 255, value[2] / 255];
  let before = value[0];
  if (t <= before[0]) return before[1].map((c) => c / 255);
  for (let i = 1; i < value.length; i++) {
    const point = value[i];
    if (t <= point[0]) {
      const k = point[0] === before[0] ? 1 : (t - before[0]) / (point[0] - before[0]);
      return [0, 1, 2].map((c) => lerp(before[1][c], point[1][c], k) / 255);
    }
    before = point;
  }
  return before[1].map((c) => c / 255);
}

export const range = (value, missing = [0, 0]) => (value === undefined ? missing : typeof value === "number" ? [value, value] : value);

// Vectors are plain lists of three numbers.
export const add = (a, b, k = 1) => [a[0] + b[0] * k, a[1] + b[1] * k, a[2] + b[2] * k];
export const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
export const times = (a, k) => [a[0] * k, a[1] * k, a[2] * k];
export const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
export const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
export const long = (a) => Math.sqrt(dot(a, a));
export const unit = (a) => times(a, 1 / Math.max(long(a), 1e-9));
export const mix = (a, b, t) => [lerp(a[0], b[0], t), lerp(a[1], b[1], t), lerp(a[2], b[2], t)];

// Two directions across d, so that (side, d, up) stand like the axes of an Attachment whose upper side looks along d.
export function frameOf(way) {
  const d = unit(way);
  const help = Math.abs(d[0]) < 0.9 ? [1, 0, 0] : [0, 0, 1];
  const up = unit(cross(help, d));
  return { d, side: unit(cross(d, up)), up };
}

// Turning a vector around an axis (degrees).
export function turn(v, axis, degrees) {
  const w = (degrees * Math.PI) / 180, a = unit(axis), c = Math.cos(w), s = Math.sin(w);
  return add(add(times(v, c), cross(a, v), s), a, dot(a, v) * (1 - c));
}
