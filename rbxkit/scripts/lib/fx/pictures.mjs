// The particle pictures that ship with every Roblox (rbxasset://textures/particles/...), drawn again by code for the preview.
// Shape, strength and colour follow measurements of the real files; nothing of Roblox is copied into the kit.
// When Studio is installed on this computer, real.mjs reads the real files and the preview uses those instead.
// Runs in Node and in the browser page. A picture is { size, data }: data holds r, g, b, a from 0 to 1, row by row.
import { chance, clamp, lerp } from "./numbers.mjs";

// file: name in rbxasset://textures/particles/    fill: how far the visible part reaches, in parts of the half width.
// In data/effects.json "Radius" is what one sees, in studs; the property Size of Roblox is Radius / fill.
export const PICTURES = {
  glow: { file: "explosion01_implosion_main.dds", fill: 0.5, see: "soft white disc" },
  ring: { file: "forcefield_vortex_main.dds", fill: 0.845, see: "thin bubble line with a few bright dots" },
  wave: { file: "explosion01_shockwave_main.dds", fill: 0.56, see: "broad soft ring, faint" },
  fire: { file: "explosion01_core_main.dds", fill: 0.62, see: "ball of fire, orange itself: give it white to pale orange" },
  flames: { file: "fire_main.dds", fill: 0.72, see: "many thin tongues, dark orange itself" },
  puff: { file: "smoke_main.dds", fill: 0.78, see: "grey cloud, very faint" },
  soot: { file: "explosion01_smoke_main.dds", fill: 0.78, see: "nearly black cloud, very faint" },
  star: { file: "sparkles_main.dds", fill: 0.6, see: "star with eight points" },
  square: { file: "SquareParticle.png", fill: 0.62, see: "white square with a grey lower edge" },
};
export const ADDRESS = "rbxasset://textures/particles/";

function noiseField(seed, cells) {
  const next = chance(seed), grid = Array.from({ length: (cells + 1) ** 2 }, () => next());
  const at = (x, y) => grid[(y % cells) * (cells + 1) + (x % cells)];
  return (u, v) => {
    const x = clamp(u, 0, 0.9999) * cells, y = clamp(v, 0, 0.9999) * cells, i = Math.floor(x), j = Math.floor(y);
    const a = (x - i) ** 2 * (3 - 2 * (x - i)), b = (y - j) ** 2 * (3 - 2 * (y - j));
    return lerp(lerp(at(i, j), at(i + 1, j), a), lerp(at(i, j + 1), at(i + 1, j + 1), a), b);
  };
}
function clouds(seed) {
  const layers = [4, 9, 19, 37].map((cells, i) => noiseField(seed + i, cells));
  return (u, v) => layers.reduce((sum, field, i) => sum + field(u, v) * 0.5 ** i, 0) / 1.875;
}
const bell = (x, width) => Math.exp(-((x / width) ** 2));
const step = (x, lo, hi) => { const t = clamp((x - lo) / (hi - lo)); return t * t * (3 - 2 * t); };
// A value read from a short list over 0 to 1.
const along = (list, x) => { const p = clamp(x) * (list.length - 1), i = Math.min(Math.floor(p), list.length - 2); return lerp(list[i], list[i + 1], p - i); };

const DRAW = {
  glow: () => (x, y, r) => [0.975, 0.985, 0.975, 0.89 * bell(r, 0.365)],
  ring: () => {
    const dots = [[0.57, -0.461, 1], [-0.352, -0.367, 0.97], [-0.367, 0.68, 0.88], [-0.008, 0.414, 0.79], [0.79, 0.01, 0.5], [-0.32, -0.66, 0.6], [-0.7, 0.13, 0.25]];
    return (x, y, r, w) => {
      let a = 0.25 * bell(r - 0.832, 0.022) + 0.12 * bell(r - 0.735, 0.06) * (0.65 + 0.35 * Math.sin(2 * w + 1)) + 0.03 * bell(r - 0.5, 0.12);
      for (const [dx, dy, s] of dots) a = Math.max(a, s * bell(Math.hypot(x - dx, y - dy), 0.032));
      return [0.95, 0.955, 0.95, a];
    };
  },
  wave: () => (x, y, r) => [0.975, 0.985, 0.975, 0.21 * bell(r - 0.375, 0.07) + 0.2 * bell(r - 0.5, 0.075) + 0.02 * step(r, 0.1, 0.4) * (1 - step(r, 0.55, 0.85))],
  fire: () => {
    const cloud = clouds(31), hot = clouds(47);
    return (x, y, r, w) => {
      const n = cloud((x + 1) / 2, (y + 1) / 2), edge = 0.52 + 0.5 * (n - 0.5) + 0.06 * Math.sin(3 * w + 1);
      const a = 0.68 * (1 - step(r, edge - 0.3, edge + 0.24)) * (0.75 + 0.5 * n);
      const h = clamp(1.25 - r * 1.35 + 1.5 * (hot((x + 1) / 2, (y + 1) / 2) - 0.5));
      return [along([0.1, 0.55, 0.8, 0.92], h), along([0.03, 0.17, 0.4, 0.62], h), along([0.01, 0.08, 0.2, 0.3], h), a];
    };
  },
  flames: () => {
    const a1 = clouds(71), a2 = clouds(83), body = clouds(97), warp = clouds(103);
    const bend = (u) => ((u % 1) + 1) % 1;
    return (x, y) => {
      const u = (x + 1) / 2, v = (y + 1) / 2, m = 0.5 * (warp(u, v) - 0.5);
      const strand = 1 - Math.abs(2 * a1(bend(2.1 * u + m), bend(1.3 * v)) - 1) * 4, fine = 1 - Math.abs(2 * a2(bend(1.7 * v + m), bend(2.6 * u)) - 1) * 5;
      const s = clamp(Math.max(strand, 0) ** 2 * 0.7 + Math.max(fine, 0) ** 2 * 0.5);
      const a = clamp(0.2 + 0.85 * s) * (1 - step(Math.max(Math.abs(x), Math.abs(y)) + 0.7 * (body(u, v) - 0.5), 0.5, 0.86));
      return [0.17 + 0.3 * s, 0.13 + 0.27 * s, 0.11 + 0.2 * s, a];
    };
  },
  puff: () => {
    const cloud = clouds(11);
    return (x, y, r, w) => {
      const n = cloud((x + 1) / 2, (y + 1) / 2), edge = 0.78 + 0.3 * (n - 0.5) + 0.05 * Math.sin(6 * w) + 0.03 * Math.sin(4 * w + 2);
      const light = 0.97 - 0.25 * step(r, 0.55, 1);
      return [light, light, light, (0.255 + 0.07 * n) * (1 - step(r, edge - 0.17, edge + 0.13))];
    };
  },
  soot: () => { const cloud = DRAW.puff(); return (x, y, r, w) => { const c = 0.11 * (1 - step(r, 0.55, 0.9)); return [c, c, c, cloud(x, y, r, w)[3]]; }; },
  star: () => (x, y, r) => {
    const ray = (a, b, width, length) => 0.74 * bell(a, width * (1.1 - clamp(Math.abs(b) / length))) * clamp(1 - Math.abs(b) / length) ** 1.35;
    const p = (x + y) / Math.SQRT2, q = (x - y) / Math.SQRT2;
    const body = 0.62 * (1 - step(r + 0.05 * Math.cos(8 * Math.atan2(y, x) + Math.PI), 0.08, 0.6));
    const rays = Math.max(ray(x, y, 0.045, 1), ray(y, x, 0.045, 1), ray(p, q, 0.045, 0.92), ray(q, p, 0.045, 0.92));
    const light = 1 - 0.75 * step(r, 0.25, 0.95);
    return [light, light, light, Math.max(body, rays)];
  },
  square: () => (x, y) => {
    const inside = Math.abs(x) < 0.62 && y > -0.67 && y < 0.57, lip = y >= 0.57 && y < 0.66 && Math.abs(x) < 0.62 - (y - 0.57) * 0.5;
    return inside ? [1, 1, 1, 1] : lip ? [0.5, 0.5, 0.5, 1] : [1, 1, 1, 0];
  },
};

export function drawPicture(name, size = 128) {
  const paint = DRAW[name]?.();
  if (!paint) throw new Error(`There is no picture "${name}". Known: ${Object.keys(PICTURES).join(", ")}.`);
  const data = new Float32Array(size * size * 4), border = 3 / size;
  for (let j = 0, k = 0; j < size; j++) {
    for (let i = 0; i < size; i++, k += 4) {
      const x = ((i + 0.5) / size) * 2 - 1, y = ((j + 0.5) / size) * 2 - 1;
      const [r, g, b, a] = paint(x, y, Math.hypot(x, y), Math.atan2(y, x));
      const rim = clamp((1 - Math.max(Math.abs(x), Math.abs(y))) / border);
      data[k] = r; data[k + 1] = g; data[k + 2] = b; data[k + 3] = clamp(a) * rim;
    }
  }
  return { size, data };
}

// Smaller and smaller copies, so that far particles do not flicker.
export function smaller(picture) {
  const list = [picture];
  for (let now = picture; now.size > 4; ) {
    const half = now.size / 2, data = new Float32Array(half * half * 4);
    for (let j = 0; j < half; j++) {
      for (let i = 0; i < half; i++) {
        let r = 0, g = 0, b = 0, a = 0;
        for (const [x, y] of [[0, 0], [1, 0], [0, 1], [1, 1]]) {
          const k = ((2 * j + y) * now.size + 2 * i + x) * 4, w = now.data[k + 3];
          r += now.data[k] * w; g += now.data[k + 1] * w; b += now.data[k + 2] * w; a += w;
        }
        const k = (j * half + i) * 4, w = Math.max(a, 1e-6);
        data[k] = r / w; data[k + 1] = g / w; data[k + 2] = b / w; data[k + 3] = a / 4;
      }
    }
    list.push((now = { size: half, data }));
  }
  return list;
}
