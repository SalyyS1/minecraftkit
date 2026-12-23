// The built-in materials of Roblox as patterns made by code: planks, brick, slate, grass, marble ...
// Shared by the picture maker (Node) and the walk page (browser): no imports from Node here.
//
//   const tile = paintMaterial("Wood", 512)       tile.color  RGBA: colour factor (128 = 1, linear) and roughness
//                                                 tile.shape  RGBA: normal x, normal y (128 = 0), metal, shade in the cracks
//
// A tile covers 8 x 8 studs and repeats without a seam, like the real ones. The part's own colour is multiplied with it.
// `mean` and `rough` of each entry were tuned against pictures of a grey test wall, so a wall keeps its overall brightness;
// the patterns themselves are our own drawings and only resemble the real pictures.
import { clamp, mix, numbers, smooth } from "./maths.mjs";

const TAU = Math.PI * 2;

// ---------------------------------------------------------------------------------------------- a painter for one tile
class Painter {
  constructor(size, seed) {
    this.n = size;
    this.count = size * size;
    this.seed = seed;
    this.made = new Map();
    this.r = new Float32Array(this.count).fill(1);
    this.g = new Float32Array(this.count).fill(1);
    this.b = new Float32Array(this.count).fill(1);
    this.h = new Float32Array(this.count); // height in studs
    this.q = new Float32Array(this.count); // change of the roughness
    this.m = null; // metal, 0 to 1, when it changes over the tile
  }
  // Smooth random hills, cx by cy of them on the tile, 0 to 1.
  noise(cx, cy = cx, seed = 1) {
    const key = `${cx},${cy},${seed}`;
    if (this.made.has(key)) return this.made.get(key);
    const { n } = this, next = numbers(seed * 7919 + this.seed), lattice = new Float32Array(cx * cy), out = new Float32Array(this.count);
    for (let i = 0; i < lattice.length; i++) lattice[i] = next();
    const left = new Int32Array(n), right = new Int32Array(n), part = new Float32Array(n);
    for (let x = 0; x < n; x++) { const v = (x / n) * cx, i = Math.floor(v), f = v - i; left[x] = i % cx; right[x] = (i + 1) % cx; part[x] = f * f * (3 - 2 * f); }
    for (let y = 0, o = 0; y < n; y++) {
      const v = (y / n) * cy, j = Math.floor(v), f = v - j, s = f * f * (3 - 2 * f), a = (j % cy) * cx, b = ((j + 1) % cy) * cx;
      for (let x = 0; x < n; x++, o++) {
        const l = left[x], r = right[x], t = part[x];
        const up = lattice[a + l] + (lattice[a + r] - lattice[a + l]) * t, low = lattice[b + l] + (lattice[b + r] - lattice[b + l]) * t;
        out[o] = up + (low - up) * s;
      }
    }
    this.made.set(key, out);
    return out;
  }
  // Several sizes of hills on top of each other, 0 to 1, middle .5.
  cloud(cx, cy = cx, layers = 4, keep = 0.5, seed = 1) {
    const out = new Float32Array(this.count);
    let power = 1, sum = 0;
    for (let k = 0; k < layers; k++) {
      const x = cx << k, y = cy << k;
      if (x > this.n / 2 || y > this.n / 2) break;
      const hills = this.noise(x, y, seed + k * 13);
      for (let i = 0; i < out.length; i++) out[i] += hills[i] * power;
      sum += power;
      power *= keep;
    }
    if (sum === 0) return out.fill(0.5); // finer than the points of a small tile: an even grey
    for (let i = 0; i < out.length; i++) out[i] /= sum;
    return out;
  }
  // Stones: for every point the distance to the nearest and to the second middle point, and the number of the nearest.
  stones(cx, cy = cx, loose = 0.9, seed = 1, bend = null, bendBy = 0) {
    const { n } = this, next = numbers(seed * 104729 + this.seed), px = new Float32Array(cx * cy), py = new Float32Array(cx * cy);
    for (let i = 0; i < px.length; i++) { px[i] = 0.5 + (next() - 0.5) * loose; py[i] = 0.5 + (next() - 0.5) * loose; }
    const near = new Float32Array(this.count), second = new Float32Array(this.count), id = new Uint16Array(this.count);
    for (let y = 0, o = 0; y < n; y++) for (let x = 0; x < n; x++, o++) {
      const w = bend ? (bend[o] - 0.5) * bendBy : 0;
      const u = ((x + 0.5) / n) * cx + w + cx, v = ((y + 0.5) / n) * cy - w + cy, i = Math.floor(u), j = Math.floor(v), fu = u - i, fv = v - j;
      let a = 9, b = 9, best = 0;
      for (let dj = -1; dj <= 1; dj++) {
        const row = ((j + dj + cy) % cy) * cx;
        for (let di = -1; di <= 1; di++) {
          const c = row + ((i + di + cx) % cx), ex = px[c] + di - fu, ey = py[c] + dj - fv, d = ex * ex + ey * ey;
          if (d < a) { b = a; a = d; best = c; } else if (d < b) b = d;
        }
      }
      near[o] = Math.sqrt(a); second[o] = Math.sqrt(b); id[o] = best;
    }
    return { near, second, id };
  }
  // The same change for every point: f(index, u, v) with u to the right and v down, both in studs (0 to 8).
  each(f) {
    const { n } = this, step = 8 / n;
    for (let y = 0, i = 0; y < n; y++) for (let x = 0; x < n; x++, i++) f(i, (x + 0.5) * step, (y + 0.5) * step);
  }
  tone(i, v) { this.r[i] = this.g[i] = this.b[i] = v; }
  color(i, r, g, b) { this.r[i] = r; this.g[i] = g; this.b[i] = b; }
}
const pick = (id, seed) => { let h = Math.imul(id + 1, 2654435761) ^ Math.imul(seed + 11, 1597334677); h = Math.imul(h ^ (h >>> 15), 2246822519); return ((h ^ (h >>> 13)) >>> 0) / 4294967296; };
const ridge = (v) => 1 - Math.abs(v * 2 - 1);

// Rows of boards, bricks or tiles: gives for a point the row, the piece and its own place inside the piece.
// `ends` holds for every row the places where pieces meet, in studs.
function rows(count, seed, ends) {
  const next = numbers(seed), list = [];
  for (let k = 0; k < count; k++) list.push(ends(k, next).sort((a, b) => a - b));
  return (u, v, out) => {
    const tall = 8 / count, k = Math.min(count - 1, Math.floor(v / tall)), cuts = list[k];
    let j = cuts.length - 1;
    for (let c = 0; c < cuts.length; c++) if (u < cuts[c]) { j = c - 1; break; }
    const from = j < 0 ? cuts[cuts.length - 1] - 8 : cuts[j], to = j + 1 < cuts.length ? cuts[j + 1] : cuts[0] + 8;
    out.row = k; out.piece = k * 64 + ((j + cuts.length) % cuts.length); out.x = u - from; out.w = to - from; out.y = v - k * tall; out.t = tall;
  };
}
const at = { row: 0, piece: 0, x: 0, w: 0, y: 0, t: 0 };
const edge = (p) => Math.min(p.x, p.w - p.x, p.y, p.t - p.y);

// ---------------------------------------------------------------------------------------------- the drawings
const DRAW = {
  Plastic(p) { const fine = p.noise(128, 128, 3); p.each((i) => { p.h[i] = fine[i] * 0.004; }); },
  SmoothPlastic() {},
  Wood(p) {
    // long fibres that swing a little, with darker veins and a few eyes
    const swing = p.cloud(2, 5, 3, 0.5, 2), broad = p.cloud(1, 12, 3, 0.55, 4), hue = p.cloud(1, 6, 2, 0.5, 9), { n } = p;
    const fibre = p.cloud(4, 96, 2, 0.5, 7), vein = p.cloud(2, 40, 2, 0.5, 5);
    p.each((i, u, v) => {
      const shift = Math.round((swing[i] - 0.5) * n * 0.1), y = Math.floor(i / n), x = i % n, j = ((y + shift + n) % n) * n + x;
      const dark = smooth(0.52, 0.86, ridge(vein[j])) * 0.3, f = 0.94 + (fibre[j] - 0.5) * 0.42 + (broad[j] - 0.5) * 0.36 - dark;
      const warm = (hue[j] - 0.5) * 0.14;
      p.color(i, f * (1 + warm), f, f * (1 - warm));
      p.h[i] = (fibre[j] - 0.5) * 0.05 - dark * 0.07;
      p.q[i] = dark * 0.2;
    });
  },
  WoodPlanks(p) {
    const cut = rows(8, 41, (k, next) => (next() > 0.35 ? [next() * 8, (next() * 0.35 + 0.45) * 8].map((c) => c % 8) : [next() * 8]));
    const fibre = p.cloud(3, 80, 2, 0.5, 3), spots = p.cloud(3, 8, 3, 0.55, 8), { n } = p;
    p.each((i, u, v) => {
      cut(u, v, at);
      const own = pick(at.piece, 5), y = Math.floor(i / n), j = ((y + ((at.piece * 37) % n)) % n) * n + (i % n), e = edge(at);
      const gap = 1 - smooth(0.012, 0.05, e), light = smooth(0.02, 0.05, e) * (1 - smooth(0.05, 0.11, e));
      const f = (0.86 + own * 0.3) * (0.93 + (fibre[j] - 0.5) * 0.34 + (spots[j] - 0.5) * 0.3) * (1 - gap * 0.62) + light * 0.1;
      const warm = (pick(at.piece, 9) - 0.5) * 0.12;
      p.color(i, f * (1 + warm), f, f * (1 - warm));
      p.h[i] = (fibre[j] - 0.5) * 0.03 - gap * 0.06;
      p.q[i] = gap * 0.2;
    });
  },
  Brick(p) {
    const cut = rows(16, 7, (k) => Array.from({ length: 7 }, (_, j) => (j * (8 / 7) + (k % 2) * (4 / 7) + ((k * 5) % 3) * 0.03) % 8));
    const rough = p.cloud(24, 24, 3, 0.55, 3), wear = p.cloud(6, 6, 3, 0.5, 6);
    p.each((i, u, v) => {
      cut(u, v, at);
      const own = pick(at.piece, 3), tint = pick(at.piece, 8), e = edge(at) + (rough[i] - 0.5) * 0.05, stone = smooth(0.03, 0.065, e);
      const f = (0.8 + own * 0.42) * (0.86 + rough[i] * 0.28);
      const pale = tint > 0.8 ? 0.16 : 0, mortar = 0.6 + rough[i] * 0.3;
      p.color(i, mix(mortar * 0.92, f * (1.08 + pale * 0.4), stone), mix(mortar, f * (0.86 + tint * 0.12 + pale), stone), mix(mortar * 0.82, f * (0.76 + tint * 0.1 + pale * 1.5), stone));
      p.h[i] = smooth(0.015, 0.09, e) * 0.075 + (rough[i] - 0.5) * 0.03 * stone - wear[i] * 0.01;
      p.q[i] = 0.05;
    });
  },
  Slate(p) {
    const big = p.cloud(3, 9, 5, 0.52, 2), fine = p.cloud(32, 48, 3, 0.55, 5), { n } = p;
    p.each((i) => {
      const below = big[(i + n * 7) % p.count], step = (big[i] - below) * 3.2;
      p.tone(i, 0.98 + step + (fine[i] - 0.5) * 0.2 + (big[i] - 0.5) * 0.3);
      p.h[i] = big[i] * 0.42 + fine[i] * 0.035;
    });
  },
  Concrete(p) { const a = p.cloud(4, 4, 5, 0.6, 2), b = p.noise(150, 150, 3); p.each((i) => { p.tone(i, 0.86 + a[i] * 0.22 + b[i] * 0.06); p.h[i] = a[i] * 0.02 + b[i] * 0.008; }); },
  Grass(p) {
    const fine = p.cloud(56, 56, 3, 0.75, 2), patch = p.cloud(3, 3, 3, 0.5, 5), hue = p.cloud(10, 10, 3, 0.6, 9), blades = p.cloud(90, 40, 2, 0.7, 12), red = p.cloud(9, 9, 2, 0.6, 21);
    p.each((i) => {
      const f = 0.5 + fine[i] * 0.62 + (blades[i] - 0.5) * 0.5 + (patch[i] - 0.5) * 0.5, y = (hue[i] - 0.5) * 0.7, spot = smooth(0.68, 0.8, red[i]) * 0.35;
      p.color(i, f * (1 + y * 0.45 + spot), f * (1 + y * 0.1 - spot * 0.5), f * (0.95 - y * 0.5));
      p.h[i] = fine[i] * 0.07 + blades[i] * 0.05;
    });
  },
  LeafyGrass(p) {
    const fine = p.cloud(48, 48, 3, 0.75, 2), patch = p.cloud(4, 4, 3, 0.5, 5), hue = p.cloud(9, 9, 2, 0.6, 9), leaf = p.stones(46, 46, 1, 4), where = p.cloud(6, 6, 3, 0.55, 30);
    p.each((i) => {
      let f = 0.42 + fine[i] * 0.85 + (patch[i] - 0.5) * 0.6;
      const y = (hue[i] - 0.5) * 0.6;
      let r = f * (1 + y * 0.3), g = f, b = f * (0.95 - y * 0.4);
      const id = leaf.id[i], fallen = pick(id, 2) + (where[i] - 0.5) * 1.1 > 0.9 && leaf.near[i] < 0.42 ? 1 : 0;
      if (fallen) { const k = 0.7 + pick(id, 4) * 0.8; r = k * 1.6; g = k * (0.5 + pick(id, 6) * 0.45); b = k * 0.32; } else if (leaf.near[i] < 0.36) { const k = 0.82 + pick(id, 7) * 0.5; r *= k; g *= k; b *= k; }
      p.color(i, r, g, b);
      p.h[i] = fine[i] * 0.06 + (leaf.near[i] < 0.45 ? (0.45 - leaf.near[i]) * 0.11 : 0);
    });
  },
  Sand(p) {
    // low dunes: slowly up on one side, short on the other
    const warp = p.cloud(2, 3, 3, 0.5, 2), fine = p.noise(170, 170, 4), soft = p.cloud(6, 8, 3, 0.5, 6);
    p.each((i, u, v) => {
      const t = (((v + (warp[i] - 0.5) * 3.4 + soft[i] * 0.3) * 1.125) % 1 + 1) % 1, wave = t < 0.72 ? t / 0.72 : (1 - t) / 0.28;
      const keep = smooth(0.25, 0.6, soft[i]);
      p.tone(i, 0.93 + (wave - 0.5) * 0.11 * keep + (fine[i] - 0.5) * 0.16 + (warp[i] - 0.5) * 0.1);
      p.h[i] = wave * 0.075 * keep + fine[i] * 0.014;
    });
  },
  Fabric(p) {
    const a = p.cloud(5, 5, 3, 0.5, 3), { n } = p, k = Math.max(4, Math.round(n / 84));
    p.each((i, u, v) => {
      const x = i % n, y = Math.floor(i / n), over = (Math.floor(x / k) + Math.floor(y / k)) % 2, w = Math.abs(((over ? x : y) % k) / k - 0.5 + 0.5 / k) * 2;
      p.tone(i, 0.95 - w * 0.14 + (a[i] - 0.5) * 0.14 + over * 0.03);
      p.h[i] = (1 - w) * 0.018;
    });
  },
  Metal(p) { const a = p.cloud(2, 60, 2, 0.5, 2), b = p.cloud(5, 5, 4, 0.55, 6); p.each((i) => { p.tone(i, 0.94 + (a[i] - 0.5) * 0.12 + (b[i] - 0.5) * 0.12); p.h[i] = a[i] * 0.004; p.q[i] = (b[i] - 0.5) * 0.24; }); },
  DiamondPlate(p) {
    const b = p.cloud(5, 5, 4, 0.55, 6);
    p.each((i, u, v) => {
      const cx = u * 2, cy = v * 2, odd = (Math.floor(cx) + Math.floor(cy)) % 2, x = (cx % 1) - 0.5, y = (cy % 1) - 0.5, s = Math.SQRT1_2, a = (x + (odd ? y : -y)) * s, c = (x - (odd ? y : -y)) * s;
      const tread = clamp(1.15 - Math.hypot(a / 0.42, c / 0.12), 0, 1);
      p.tone(i, 0.92 + tread * 0.2 + (b[i] - 0.5) * 0.14);
      p.h[i] = smooth(0, 0.5, tread) * 0.055; p.q[i] = (b[i] - 0.5) * 0.16;
    });
  },
  CorrodedMetal(p) {
    const where = p.cloud(3, 3, 5, 0.62, 2), fine = p.cloud(40, 40, 3, 0.6, 4), hue = p.cloud(8, 8, 3, 0.6, 7);
    p.m = new Float32Array(p.count);
    p.each((i) => {
      const rust = smooth(0.4, 0.55, where[i] + (fine[i] - 0.5) * 0.18), k = 0.72 + fine[i] * 0.55;
      p.color(i, mix(0.92, k * (1.12 + hue[i] * 0.3), rust), mix(0.92, k * (0.38 + hue[i] * 0.5), rust), mix(0.94, k * (0.12 + hue[i] * 0.32), rust));
      p.h[i] = rust * (0.02 + fine[i] * 0.05); p.m[i] = 1 - rust; p.q[i] = rust * 0.35;
    });
  },
  Foil(p) { const w = p.cloud(6, 6, 2, 0.5, 2), a = p.stones(13, 20, 1, 3, w, 1.8), b = p.stones(24, 34, 1, 5, w, 2); p.each((i) => { p.tone(i, 0.98); p.h[i] = a.near[i] * 0.16 + b.near[i] * 0.05; }); },
  Marble(p) {
    const bend = p.cloud(4, 4, 4, 0.55, 2), a = p.stones(5, 5, 1, 3, bend, 2.2), b = p.stones(10, 9, 1, 6, bend, 3.2), soft = p.cloud(3, 3, 4, 0.5, 8);
    p.each((i) => {
      const vein = (1 - smooth(0, 0.075, a.second[i] - a.near[i])) * 0.95 + (1 - smooth(0, 0.05, b.second[i] - b.near[i])) * 0.5 * smooth(0.35, 0.65, soft[i]);
      const f = 0.78 + (soft[i] - 0.5) * 0.4 + vein * 0.62;
      p.color(i, f, f, f * 1.05);
    });
  },
  Granite(p) { const a = p.cloud(5, 5, 4, 0.6, 2), b = p.cloud(70, 70, 2, 0.8, 5), c = p.stones(64, 64, 1, 3); p.each((i) => { const grain = pick(c.id[i], 4); p.tone(i, 0.55 + a[i] * 0.6 + (b[i] - 0.5) * 0.4 + (grain > 0.8 ? 0.26 : grain < 0.18 ? -0.26 : 0)); p.h[i] = b[i] * 0.01; }); },
  Pebble(p) {
    const s = p.stones(27, 27, 0.85, 3), soft = p.cloud(4, 4, 3, 0.5, 5);
    p.each((i) => {
      const d = s.second[i] - s.near[i], top = smooth(0.02, 0.4, d), own = pick(s.id[i], 3);
      p.tone(i, (0.34 + smooth(0, 0.2, d) * 0.7) * (0.82 + own * 0.4) * (0.85 + soft[i] * 0.3)); p.h[i] = top * 0.11;
    });
  },
  Cobblestone(p) {
    const bend = p.cloud(9, 9, 2, 0.5, 2), big = p.stones(10, 13, 0.72, 3, bend, 0.5), small = p.stones(20, 26, 0.8, 5, bend, 0.7), rough = p.cloud(22, 22, 3, 0.6, 7);
    p.each((i) => {
      const own = pick(big.id[i], 3), split = own > 0.62, s = split ? small : big, d = Math.min((s.second[i] - s.near[i]) * (split ? 0.55 : 1), big.second[i] - big.near[i]);
      const stone = smooth(0.03, 0.14, d), tone = pick(s.id[i], split ? 8 : 6);
      p.tone(i, (0.38 + stone * 0.62) * (0.84 + tone * 0.34) * (0.86 + rough[i] * 0.28)); p.h[i] = smooth(0.01, 0.22, d) * 0.13 + rough[i] * 0.035;
    });
  },
  Ice(p) { const a = p.cloud(3, 3, 5, 0.6, 2), b = p.stones(6, 6, 1, 4, p.cloud(5, 5, 3, 0.5, 6), 1.6); p.each((i) => { p.tone(i, 0.72 + a[i] * 0.56 + (1 - smooth(0, 0.05, b.second[i] - b.near[i])) * 0.12); p.h[i] = a[i] * 0.03; }); },
  Glacier(p) {
    const warp = p.cloud(2, 2, 3, 0.5, 2), fine = p.cloud(20, 20, 3, 0.5, 4);
    p.each((i, u, v) => {
      const t = Math.sin(((u * 0.5 + v) * 0.75 + (warp[i] - 0.5) * 3) * TAU * 0.6667) * 0.5 + 0.5, w = t * t;
      p.color(i, 0.62 + w * 0.8 + (fine[i] - 0.5) * 0.1, 0.72 + w * 0.62 + (fine[i] - 0.5) * 0.1, 0.84 + w * 0.42 + (fine[i] - 0.5) * 0.1); p.h[i] = t * 0.2 + fine[i] * 0.02;
    });
  },
  Snow(p) { const a = p.cloud(4, 4, 4, 0.5, 2), b = p.noise(160, 160, 4); p.each((i) => { p.tone(i, 0.9 + a[i] * 0.16 + (b[i] - 0.5) * 0.1); p.h[i] = a[i] * 0.16 + b[i] * 0.012; }); },
  Limestone(p) { stone(p, 5, 0.3, 0.26); },
  Sandstone(p) { stone(p, 4, 0.34, 0.32, 1.04); },
  Basalt(p) { stone(p, 6, 0.42, 0.4); },
  Rock(p) {
    const a = p.cloud(4, 4, 6, 0.62, 2), b = p.cloud(9, 7, 5, 0.6, 5), { n } = p;
    p.each((i) => { const step = (b[i] - b[(i + n * 5) % p.count]) * 3; p.tone(i, 0.36 + smooth(0.3, 0.66, a[i]) * 0.86 + step + (b[i] - 0.5) * 0.4); p.h[i] = b[i] * 0.34 + a[i] * 0.12; });
  },
  Ground(p) {
    const a = p.cloud(4, 4, 5, 0.6, 2), fine = p.cloud(60, 60, 2, 0.7, 4), s = p.stones(40, 40, 1, 6), hue = p.cloud(3, 3, 3, 0.5, 11);
    p.each((i) => {
      const peb = pick(s.id[i], 3) > 0.87 && s.near[i] < 0.34 ? 1 : 0, y = (hue[i] - 0.5) * 0.35, f = 0.62 + a[i] * 0.55 + (fine[i] - 0.5) * 0.4 + peb * 0.4;
      p.color(i, f * (1 + y * 0.3), f, f * (0.92 - y * 0.7)); p.h[i] = a[i] * 0.08 + fine[i] * 0.03 + peb * 0.05;
    });
  },
  Mud(p) { const a = p.cloud(7, 7, 5, 0.65, 2), b = p.cloud(40, 40, 2, 0.6, 4); p.each((i) => { p.tone(i, 0.5 + smooth(0.25, 0.75, a[i]) * 0.8 + (b[i] - 0.5) * 0.34); p.h[i] = a[i] * 0.14 + b[i] * 0.03; p.q[i] = -smooth(0.55, 0.35, a[i]) * 0.3; }); },
  Asphalt(p) { const a = p.cloud(3, 3, 3, 0.5, 2), s = p.stones(80, 80, 1, 4); p.each((i) => { p.tone(i, 0.8 + pick(s.id[i], 3) * 0.3 + (a[i] - 0.5) * 0.16); p.h[i] = (0.6 - s.near[i]) * 0.03; }); },
  Pavement(p) {
    // herringbone of stones 1 x 0.5
    const rough = p.cloud(30, 30, 3, 0.6, 3);
    p.each((i, u, v) => {
      const x = u * 2, y = v * 2, cx = Math.floor(x), cy = Math.floor(y), k = (((cx - cy) % 4) + 4) % 4, fx = x - cx, fy = y - cy;
      let a, b, id; // place inside a stone of 2 x 1 cells
      if (k === 0) { a = fx; b = fy; id = cx * 31 + cy * 57; } else if (k === 1) { a = fx + 1; b = fy; id = (cx - 1) * 31 + cy * 57; } else if (k === 2) { a = fy + 1; b = fx; id = cx * 31 + (cy - 1) * 57 + 9000; } else { a = fy; b = fx; id = cx * 31 + cy * 57 + 9000; }
      const e = Math.min(a, 2 - a, b, 1 - b) * 0.5, top = smooth(0.012, 0.05, e);
      p.tone(i, (0.26 + top * 0.8) * (0.9 + pick(((id % 4096) + 4096) % 4096, 3) * 0.16) * (0.92 + rough[i] * 0.16)); p.h[i] = smooth(0.005, 0.07, e) * 0.07 + rough[i] * 0.012;
    });
  },
  Salt(p) { const w = p.cloud(8, 8, 3, 0.5, 2), s = p.stones(19, 19, 1, 3, w, 1.2); p.each((i) => { const d = smooth(0, 0.12, s.second[i] - s.near[i]); p.tone(i, 0.86 + d * 0.12 + (w[i] - 0.5) * 0.2); p.h[i] = d * 0.035 + w[i] * 0.06; }); },
  CrackedLava(p) {
    const w = p.cloud(6, 6, 4, 0.55, 2), s = p.stones(6, 7, 0.95, 3, w, 1.5), r = p.cloud(16, 16, 4, 0.6, 7);
    p.each((i) => { const d = s.second[i] - s.near[i], crack = 1 - smooth(0.015, 0.1, d); p.tone(i, 0.55 + r[i] * 0.6 + crack * 3.6 * (0.5 + w[i])); p.h[i] = smooth(0, 0.3, d) * 0.22 + r[i] * 0.12; });
  },
  Cardboard(p) { const a = p.cloud(3, 90, 2, 0.6, 2), b = p.cloud(4, 4, 3, 0.5, 5); p.each((i) => p.tone(i, 0.92 + (a[i] - 0.5) * 0.14 + (b[i] - 0.5) * 0.12)); },
  Carpet(p) { const a = p.cloud(40, 110, 2, 0.8, 2), b = p.cloud(5, 5, 3, 0.5, 5); p.each((i) => { p.tone(i, 0.66 + a[i] * 0.62 + (b[i] - 0.5) * 0.14); p.h[i] = a[i] * 0.07; }); },
  CeramicTiles(p) {
    const cut = rows(16, 5, (k, next) => { const out = []; for (let x = (next() > 0.5 ? 0.5 : 0); x < 8; x += next() > 0.55 ? 1 : 0.5) out.push(x); return out; });
    p.each((i, u, v) => { cut(u, v, at); const e = edge(at), top = smooth(0.006, 0.03, e); p.tone(i, (0.72 + top * 0.28) * (0.9 + pick(at.piece, 3) * 0.18)); p.h[i] = top * 0.02; p.q[i] = (1 - top) * 0.3; });
  },
  ClayRoofTiles(p) {
    // round tiles, eight across and eight rows; the lower end of each lies over the next row
    const rough = p.cloud(20, 20, 3, 0.6, 3);
    p.each((i, u, v) => {
      const row = Math.floor(v), y = v - row, col = Math.floor(u), x = u - col, d = (x - 0.5) * 2;
      const bulge = Math.sqrt(Math.max(0, 1 - d * d * 0.9)), low = 0.8 + 0.18 * Math.sqrt(Math.max(0, 1 - d * d)), under = y > low ? 1 : 0;
      const id = row * 8 + col, own = pick(id, 3), hue = (pick(id, 8) - 0.5) * 0.22, rim = under ? 0 : smooth(low - 0.12, low - 0.03, y);
      const f = under ? 0.3 + (y - low) * 0.8 : (0.5 + bulge * 0.62) * (0.85 + own * 0.3) * (0.9 + rough[i] * 0.2) + rim * 0.16;
      p.color(i, f * (1 + hue), f, f * (1 - hue)); p.h[i] = under ? 0.02 + bulge * 0.05 : 0.08 + bulge * 0.26 + y * 0.12; p.q[i] = under * 0.15;
    });
  },
  RoofShingles(p) {
    const cut = rows(16, 23, (k, next) => { const out = []; for (let x = next() * 0.5; x < 7.7; x += 0.42 + next() * 0.62) out.push(x); return out; }), grain = p.cloud(70, 10, 2, 0.6, 3);
    p.each((i, u, v) => {
      cut(u, v, at);
      const side = Math.min(at.x, at.w - at.x), gap = 1 - smooth(0.008, 0.035, side), shade = smooth(0.13, 0, at.y), own = pick(at.piece, 3);
      p.tone(i, (0.78 + own * 0.4) * (0.88 + grain[i] * 0.24) * (1 - gap * 0.55) * (1 - shade * 0.55) + smooth(0.42, 0.48, at.y) * 0.08); p.h[i] = at.y * 0.16 - gap * 0.05 + own * 0.02 + grain[i] * 0.012;
    });
  },
  Leather(p) { const w = p.cloud(6, 6, 3, 0.5, 2), s = p.stones(17, 12, 1, 3, w, 1.8), soft = p.cloud(3, 3, 3, 0.5, 6); p.each((i) => { const d = smooth(0, 0.3, s.second[i] - s.near[i]); p.tone(i, 0.88 + d * 0.13 + (soft[i] - 0.5) * 0.2); p.h[i] = d * 0.045; }); },
  Plaster(p) { const a = p.cloud(5, 5, 5, 0.55, 2); p.each((i) => { p.tone(i, 0.92 + (a[i] - 0.5) * 0.24); p.h[i] = a[i] * 0.07; }); },
  Rubber(p) { const a = p.cloud(60, 60, 2, 0.5, 2), b = p.cloud(4, 4, 3, 0.5, 5); p.each((i) => { p.tone(i, 0.93 + (b[i] - 0.5) * 0.12 + (a[i] - 0.5) * 0.06); p.h[i] = a[i] * 0.006; }); },
  Glass(p) { const a = p.cloud(3, 3, 3, 0.5, 2); p.each((i) => { p.tone(i, 0.98 + (a[i] - 0.5) * 0.05); }); },
  Neon() {}, ForceField() {},
};
// Broken stone: folds that are lit from above, used for three materials.
function stone(p, size, height, step, warm = 1) {
  const bend = p.cloud(3, 3, 3, 0.5, 9), a = p.cloud(size, size + 2, 5, 0.55, 2), fine = p.cloud(36, 36, 3, 0.6, 5), fold = p.stones(size, size + 1, 1, 7, bend, 2.4), { n } = p;
  p.each((i) => {
    const slope = (a[i] - a[(i + n * 5) % p.count]) * 10 * step, crease = 1 - smooth(0, 0.16, fold.second[i] - fold.near[i]), f = 0.95 + slope + (fine[i] - 0.5) * 0.22 - crease * step * 0.36;
    p.color(i, f * warm, f, f / warm); p.h[i] = a[i] * height + fine[i] * 0.04 - crease * 0.05;
  });
}

// mean: how bright a wall gets compared with smooth plastic of the same colour; rough 0 mirror to 1 dull; metal 0 or 1; bump: strength of the relief
const LIST = {
  Plastic: { mean: [1, 1, 1], rough: 0.42 }, SmoothPlastic: { mean: [1, 1, 1], rough: 0.36 },
  Wood: { mean: [0.71, 0.63, 0.61], rough: 0.62 }, WoodPlanks: { mean: [0.65, 0.63, 0.61], rough: 0.62 }, Brick: { mean: [0.91, 0.77, 0.67], rough: 0.85 },
  Slate: { mean: [0.86, 0.84, 0.83], rough: 0.7 }, Concrete: { mean: [0.72, 0.71, 0.7], rough: 0.8 }, Grass: { mean: [0.61, 0.58, 0.52], rough: 0.95 }, LeafyGrass: { mean: [0.48, 0.44, 0.4], rough: 0.95 },
  Sand: { mean: [0.79, 0.76, 0.69], rough: 0.95 }, Fabric: { mean: [0.69, 0.68, 0.66], rough: 0.95 }, Metal: { mean: [0.72, 0.72, 0.72], rough: 0.36, metal: 1 }, DiamondPlate: { mean: [0.76, 0.76, 0.76], rough: 0.34, metal: 1 },
  CorrodedMetal: { mean: [0.9, 0.58, 0.44], rough: 0.55, metal: 1 }, Foil: { mean: [0.86, 0.86, 0.86], rough: 0.2, metal: 1 }, Marble: { mean: [0.47, 0.47, 0.5], rough: 0.18 }, Granite: { mean: [0.59, 0.54, 0.49], rough: 0.4 },
  Pebble: { mean: [0.66, 0.64, 0.61], rough: 0.75 }, Cobblestone: { mean: [0.69, 0.68, 0.67], rough: 0.85 }, Ice: { mean: [0.82, 0.82, 0.82], rough: 0.14 }, Glacier: { mean: [0.78, 0.78, 0.76], rough: 0.25 }, Snow: { mean: [0.81, 0.79, 0.77], rough: 0.8 },
  Limestone: { mean: [0.96, 0.91, 0.85], rough: 0.85 }, Sandstone: { mean: [0.95, 0.86, 0.8], rough: 0.9 }, Basalt: { mean: [0.39, 0.38, 0.35], rough: 0.7 }, Rock: { mean: [0.65, 0.62, 0.58], rough: 0.85 }, Ground: { mean: [0.4, 0.38, 0.33], rough: 0.95 },
  Mud: { mean: [0.52, 0.49, 0.47], rough: 0.6 }, Asphalt: { mean: [0.87, 0.84, 0.81], rough: 0.85 }, Pavement: { mean: [0.71, 0.69, 0.67], rough: 0.8 }, Salt: { mean: [0.91, 0.88, 0.86], rough: 0.7 }, CrackedLava: { mean: [0.13, 0.13, 0.13], rough: 0.7 },
  Cardboard: { mean: [0.38, 0.36, 0.34], rough: 0.9 }, Carpet: { mean: [0.72, 0.68, 0.64], rough: 0.95 }, CeramicTiles: { mean: [0.81, 0.77, 0.74], rough: 0.22 }, ClayRoofTiles: { mean: [0.44, 0.41, 0.4], rough: 0.65 }, RoofShingles: { mean: [0.56, 0.53, 0.48], rough: 0.85 },
  Leather: { mean: [0.68, 0.64, 0.61], rough: 0.45 }, Plaster: { mean: [0.66, 0.62, 0.59], rough: 0.85 }, Rubber: { mean: [0.52, 0.49, 0.46], rough: 0.7 }, Glass: { mean: [0.95, 0.95, 0.95], rough: 0.08 }, Neon: { mean: [1, 1, 1], rough: 0.5 }, ForceField: { mean: [1, 1, 1], rough: 0.3 },
};
export const MATERIALS = Object.keys(LIST);
export const materialNumber = (name) => { const i = MATERIALS.indexOf(name); return i < 0 ? 0 : i; };
export const materialFacts = (name) => LIST[name] ?? LIST.Plastic;
export const NEON = MATERIALS.indexOf("Neon"), GLASS = MATERIALS.indexOf("Glass"), FORCE = MATERIALS.indexOf("ForceField");
// Which built-in material stands for which ground of the terrain (same names, so this is only the list).
export const GROUND_MATERIALS = ["Air", "Water", "Grass", "Slate", "Concrete", "Brick", "Sand", "WoodPlanks", "Rock", "Glacier", "Snow", "Sandstone", "Mud", "Basalt", "Ground", "CrackedLava", "Asphalt", "Cobblestone", "Ice", "LeafyGrass", "Salt", "Limestone", "Pavement"];

export function paintMaterial(name, size = 512, into = {}) {
  const facts = materialFacts(name), draw = DRAW[name] ?? DRAW.Plastic, p = new Painter(size, 1000 + materialNumber(name) * 17), count = size * size;
  draw(p);
  const color = into.color ?? new Uint8Array(count * 4), shape = into.shape ?? new Uint8Array(count * 4);
  const scale = [p.r, p.g, p.b].map((list, c) => { let sum = 0; for (let i = 0; i < count; i++) sum += list[i]; return facts.mean[c] / (sum / count); });
  // the slope of the height gives the normal; the tile goes on at its edges. Fine tiles would get steeper walls, so a step is one stud / 32 at least.
  const step = Math.max(1, Math.round(size / 256)), slope = size / 8 / (2 * step), metal = facts.metal ?? 0;
  for (let y = 0, i = 0; y < size; y++) {
    const up = ((y - step + size) % size) * size, low = ((y + step) % size) * size;
    for (let x = 0; x < size; x++, i++) {
      const nx = (p.h[y * size + ((x - step + size) % size)] - p.h[y * size + ((x + step) % size)]) * slope, ny = (p.h[up + x] - p.h[low + x]) * slope, l = 1 / Math.sqrt(nx * nx + ny * ny + 1), o = i * 4;
      color[o] = clamp(p.r[i] * scale[0] * 128, 0, 255); color[o + 1] = clamp(p.g[i] * scale[1] * 128, 0, 255); color[o + 2] = clamp(p.b[i] * scale[2] * 128, 0, 255); color[o + 3] = clamp((facts.rough + p.q[i]) * 255, 8, 255);
      shape[o] = clamp(128 + nx * l * 127, 0, 255); shape[o + 1] = clamp(128 + ny * l * 127, 0, 255); shape[o + 2] = (p.m ? p.m[i] : metal) * 255; shape[o + 3] = 255;
    }
  }
  return { size, color, shape };
}
