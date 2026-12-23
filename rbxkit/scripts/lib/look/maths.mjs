// Small sums that the picture maker (Node) and the walk page (browser) share. No imports, no Node.

export const clamp = (v, lo = 0, hi = 1) => (v < lo ? lo : v > hi ? hi : v);
export const mix = (a, b, t) => a + (b - a) * t;
export const smooth = (a, b, v) => { const t = clamp((v - a) / (b - a)); return t * t * (3 - 2 * t); };
export const toLinear = (v) => (v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4);
export const toShown = (v) => (v <= 0.0031308 ? v * 12.92 : 1.055 * v ** (1 / 2.4) - 0.055);
export const lin3 = (c) => [toLinear(c[0]), toLinear(c[1]), toLinear(c[2])];
export const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
export const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
export const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
export const add = (a, b, s = 1) => [a[0] + b[0] * s, a[1] + b[1] * s, a[2] + b[2] * s];
export const length = (a) => Math.hypot(a[0], a[1], a[2]);
export const unit = (a) => { const l = length(a) || 1; return [a[0] / l, a[1] / l, a[2] / l]; };

// A number source that gives the same row for the same seed: next() is 0 to 1.
export function numbers(seed = 1) {
  let s = seed >>> 0 || 1;
  return () => {
    s = (s + 0x6d2b79f5) >>> 0;
    let t = Math.imul(s ^ (s >>> 15), 1 | s);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

// Whole numbers in, one number 0 to 1 out, always the same.
export function hash(x, y = 0, z = 0) {
  let h = Math.imul(x | 0, 374761393) ^ Math.imul(y | 0, 668265263) ^ Math.imul(z | 0, 2147483647);
  h = Math.imul(h ^ (h >>> 13), 1274126177);
  h = Math.imul(h ^ (h >>> 16), 2246822519);
  return ((h ^ (h >>> 13)) >>> 0) / 4294967296;
}

// Hue 0 to 360, colour strength 0 to 1, brightness 0 to 1 of a shown colour (0 to 1 each).
export function hsv(r, g, b) {
  const hi = Math.max(r, g, b), lo = Math.min(r, g, b), d = hi - lo;
  const h = d === 0 ? 0 : hi === r ? ((g - b) / d + 6) % 6 : hi === g ? (b - r) / d + 2 : (r - g) / d + 4;
  return [h * 60, hi === 0 ? 0 : d / hi, hi];
}

// One tile of soft random hills for clouds, waves and patches of colour: 32 hills across, repeats without a seam.
export function cloudTile(n = 256) {
  const out = new Float32Array(n * n), at = (x, y, s, seed) => { let h = Math.imul(((x % s) + s) % s, 374761393) ^ Math.imul(((y % s) + s) % s, 668265263) ^ Math.imul(seed + 1, 1442695040); h = Math.imul(h ^ (h >>> 13), 1274126177); return ((h ^ (h >>> 16)) >>> 0) / 4294967296; };
  let sum = 0;
  for (let o = 0, cells = 32, a = 1; o < 3; o++, cells *= 2, a *= 0.45) {
    sum += a;
    for (let y = 0; y < n; y++) {
      const v = (y / n) * cells, j = Math.floor(v), fv = v - j, s = fv * fv * (3 - 2 * fv);
      for (let x = 0; x < n; x++) {
        const u = (x / n) * cells, i = Math.floor(u), fu = u - i, t = fu * fu * (3 - 2 * fu), p = at(i, j, cells, o) + (at(i + 1, j, cells, o) - at(i, j, cells, o)) * t, q = at(i, j + 1, cells, o) + (at(i + 1, j + 1, cells, o) - at(i, j + 1, cells, o)) * t;
        out[y * n + x] += (p + (q - p) * s) * a;
      }
    }
  }
  for (let i = 0; i < out.length; i++) out[i] /= sum;
  return { data: out, n };
}
