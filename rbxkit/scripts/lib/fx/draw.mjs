// Draws one moment of an effect in plain numbers, without a graphics card.
// Light follows the way of Roblox as measured by others and checked in the research (average error 15 of 255):
// colour = square root of (Color x Color x Brightness), mixed as new x a + old x (1 - a x (1 - LightEmission)); then glow and the tone curve.
import { drawPicture, smaller } from "./pictures.mjs";
import { clamp, cross, dot, sub, times, unit } from "./numbers.mjs";
import { frameAt } from "./scene.mjs";

const tone = (x) => clamp((x * (0.3 * x + 0.4)) / (x * (0.3 * x + 0.38) + 0.12));
const TONE = new Float32Array(4097), BACK = new Float32Array(1025);
for (let i = 0; i <= 4096; i++) TONE[i] = tone((i / 4096) * 16);
for (let i = 0; i <= 1024; i++) { let lo = 0, hi = 60; for (let k = 0; k < 40; k++) { const m = (lo + hi) / 2; if (tone(m) < i / 1024) lo = m; else hi = m; } BACK[i] = lo; }
const toned = (x) => (x >= 16 ? 1 : TONE[Math.round(x * 256)]);
const light = (y) => BACK[Math.round(clamp(y, 0, 0.97) * 1024)]; // the light that shows as y on the screen

const pictures = new Map();
let source = null; // (name) => picture or null: real files of an installed Studio
export function useRealPictures(read) { source = read; pictures.clear(); }
function mips(name) {
  if (!pictures.has(name)) pictures.set(name, smaller(name === "_rim" ? shell(true) : name === "_ball" ? shell(false) : name === "_flat" ? { size: 4, data: new Float32Array(64).fill(1) } : source?.(name) ?? drawPicture(name)));
  return pictures.get(name);
}
function shell(rim) { // a ball: ForceField is bright at the edge, others are even
  const size = 64, data = new Float32Array(size * size * 4);
  for (let j = 0, k = 0; j < size; j++) for (let i = 0; i < size; i++, k += 4) {
    const r = Math.hypot(((i + 0.5) / size) * 2 - 1, ((j + 0.5) / size) * 2 - 1);
    data[k] = data[k + 1] = data[k + 2] = 1;
    data[k + 3] = r > 1 ? 0 : clamp((1 - r) * 30) * (rim ? 0.12 + 0.75 * r ** 7 : 1);
  }
  return { size, data };
}

export class View {
  constructor({ eye, look, wide, high, fov = 70 }) {
    Object.assign(this, { eye, look, wide, high });
    this.f = unit(sub(look, eye)); this.r = unit(cross(this.f, [0, 1, 0])); this.u = cross(this.r, this.f);
    this.ty = Math.tan((fov * Math.PI) / 360); this.tx = (this.ty * wide) / high; this.px = high / 2 / this.ty;
    const n = wide * high; this.D = new Float32Array(n * 3);
    for (let j = 0, k = 0; j < high; j++) for (let i = 0; i < wide; i++, k += 3) {
      const a = (((i + 0.5) / wide) * 2 - 1) * this.tx, b = (1 - ((j + 0.5) / high) * 2) * this.ty;
      for (let c = 0; c < 3; c++) this.D[k + c] = this.f[c] + a * this.r[c] + b * this.u[c];
    }
  }
  project(p) { const q = sub(p, this.eye), z = Math.max(dot(q, this.f), 1e-3); return [this.wide / 2 + (dot(q, this.r) / z) * this.px, this.high / 2 - (dot(q, this.u) / z) * this.px, dot(q, this.f)]; }
}

const grounds = new WeakMap();
function ground(view, day, colour) {
  const key = `${day}${colour}`;
  if (!grounds.has(view)) grounds.set(view, new Map());
  const store = grounds.get(view);
  if (store.has(key)) return store.get(key);
  const n = view.wide * view.high, lin = new Float32Array(n * 3), depth = new Float32Array(n), albedo = new Float32Array(n * 3), up = new Float32Array(n * 3), D = view.D;
  const sky = (day ? [[150, 190, 225], [205, 222, 235]] : [[12, 14, 26], [30, 34, 54]]).map((c) => c.map((v) => v / 255)), amb = day ? 1 : 0.42, base = colour.map((c) => c / 255);
  for (let i = 0, k = 0; i < n; i++, k += 3) {
    const dy = D[k + 1], high = clamp((dy / view.ty) * 1.2), z = dy < -1e-4 ? -view.eye[1] / dy : 1e6;
    if (z < 400) {
      const check = (Math.floor((view.eye[0] + D[k] * z) / 4) + Math.floor((view.eye[2] + D[k + 2] * z) / 4)) & 1, far = clamp(z / 160);
      for (let c = 0; c < 3; c++) { lin[k + c] = light(base[c] * (1 - 0.05 * check) * amb * (1 - far) + sky[1][c] * far); albedo[k + c] = base[c] * base[c]; }
      up[k + 1] = 1; depth[i] = z;
    } else { for (let c = 0; c < 3; c++) lin[k + c] = light(sky[1][c] * (1 - high) + sky[0][c] * high); depth[i] = 1e6; }
  }
  const made = { lin, depth, albedo, up, amb };
  store.set(key, made);
  return made;
}

export function draw(scene, view, t, { day = true, effect = true, light: weak = false } = {}) {
  const stage = scene.stage, back = ground(view, day, stage.ground ?? (stage.water ? (day ? [74, 146, 186] : [48, 84, 116]) : day ? [112, 148, 92] : [92, 98, 112]));
  const W = view.wide, H = view.high, D = view.D, lin = back.lin.slice(), depth = back.depth.slice(), albedo = back.albedo.slice(), up = back.up.slice(), who = new Uint8Array(W * H);
  const frame = frameAt(scene, t, view, { amb: back.amb, light: weak });
  if (!effect) { frame.faces = frame.faces.filter((one) => one.who); frame.quads = []; frame.bands = []; frame.lights = []; frame.tints = []; }
  let over = 0;

  // Runs over the pixels of a flat many-sided shape. visit(index, depth) decides what happens there.
  const cover = (corners, visit) => {
    const at = corners.map((p) => view.project(p));
    if (at.some((p) => p[2] < 0.3)) return;
    const x0 = Math.max(0, Math.floor(Math.min(...at.map((p) => p[0])))), x1 = Math.min(W - 1, Math.ceil(Math.max(...at.map((p) => p[0])))), y0 = Math.max(0, Math.floor(Math.min(...at.map((p) => p[1])))), y1 = Math.min(H - 1, Math.ceil(Math.max(...at.map((p) => p[1]))));
    if (x1 < x0 || y1 < y0) return;
    let area = 0; at.forEach((p, i) => { const q = at[(i + 1) % at.length]; area += p[0] * q[1] - q[0] * p[1]; });
    const s = Math.sign(area) || 1, edges = at.map((p, i) => { const q = at[(i + 1) % at.length]; return [-(q[1] - p[1]) * s, (q[0] - p[0]) * s, ((q[1] - p[1]) * p[0] - (q[0] - p[0]) * p[1]) * s]; });
    let n = cross(sub(corners[1], corners[0]), sub(corners[2], corners[0]));
    if (dot(n, n) < 1e-12 && corners[3]) n = cross(sub(corners[2], corners[0]), sub(corners[3], corners[0])); // two corners in one place
    const d = dot(sub(corners[0], view.eye), n);
    for (let y = y0; y <= y1; y++) for (let x = x0; x <= x1; x++) {
      let inside = true;
      for (const [a, b, c] of edges) if (a * (x + 0.5) + b * (y + 0.5) + c < -1e-3) { inside = false; break; }
      if (!inside) continue;
      const i = y * W + x, k = i * 3, den = D[k] * n[0] + D[k + 1] * n[1] + D[k + 2] * n[2];
      visit(i, Math.abs(den) < 1e-7 ? at[0][2] : d / den, x, y);
    }
  };

  for (const face of frame.faces) {
    if (dot(face.normal, sub(view.eye, face.corners[0])) <= 0) continue;
    const c = face.colour.map((v) => clamp(v * (face.who && !face.glow ? back.amb : 1))), l = c.map((v) => light(Math.min(v, 0.97)) + (face.glow ?? 0) * v * v);
    cover(face.corners, (i, z) => {
      if (z >= depth[i] || z < 0.3) return;
      depth[i] = z; who[i] = face.who;
      for (let q = 0; q < 3; q++) { lin[i * 3 + q] = l[q]; albedo[i * 3 + q] = c[q] * c[q]; up[i * 3 + q] = face.normal[q]; }
    });
  }
  for (const lamp of frame.lights) {
    if (lamp.bright <= 0) continue;
    for (let i = 0, k = 0; i < depth.length; i++, k += 3) {
      const z = Math.min(depth[i], 300), x = lamp.at[0] - view.eye[0] - D[k] * z, y = lamp.at[1] - view.eye[1] - D[k + 1] * z, w = lamp.at[2] - view.eye[2] - D[k + 2] * z, far = Math.sqrt(x * x + y * y + w * w);
      if (far >= lamp.range) continue;
      const g = (1 - far / lamp.range) ** 2 * (0.35 + 0.65 * clamp((x * up[k] + y * up[k + 1] + w * up[k + 2]) / Math.max(far, 1e-3))) * lamp.bright * 0.55;
      for (let q = 0; q < 3; q++) lin[k + q] += albedo[k + q] * lamp.colour[q] ** 2 * g;
    }
  }
  for (const tint of frame.tints) { const l = tint.colour.map((v) => light(Math.min(v, 0.97))); for (let i = 0; i < who.length; i++) if (who[i] === tint.who) for (let q = 0; q < 3; q++) lin[i * 3 + q] = lin[i * 3 + q] * (1 - tint.alpha) + l[q] * tint.alpha; }

  const buf = lin; for (let i = 0; i < buf.length; i++) buf[i] = Math.sqrt(buf[i]);
  const blend = (i, r, g, b, a, look, colour) => {
    const s = a * (1 - look.emission), k = i * 3, gain = look.gain;
    buf[k] = Math.max(0, colour[0] * r * gain * a + buf[k] * (1 - s)); buf[k + 1] = Math.max(0, colour[1] * g * gain * a + buf[k + 1] * (1 - s)); buf[k + 2] = Math.max(0, colour[2] * b * gain * a + buf[k + 2] * (1 - s));
    over++;
  };
  const gainOf = (look) => Math.sqrt(look.bright * (1 - look.influence + look.influence * back.amb));
  const taste = [0, 0, 0, 0];
  const sample = (levels, pixels, u, v) => {
    const level = levels[clamp(Math.round(Math.log2(Math.max(levels[0].size / Math.max(pixels, 1), 1))), 0, levels.length - 1)], n = level.size, x = clamp(u * n - 0.5, 0, n - 1.001), y = clamp(v * n - 0.5, 0, n - 1.001), i = x | 0, j = y | 0, a = x - i, b = y - j, d = level.data, k = (j * n + i) * 4, m = k + n * 4;
    for (let c = 0; c < 4; c++) taste[c] = (d[k + c] * (1 - a) + d[k + 4 + c] * a) * (1 - b) + (d[m + c] * (1 - a) + d[m + 4 + c] * a) * b;
  };

  const quad = (look) => {
    const { at, e1, e2 } = look, corners = [[-1, 1], [1, 1], [1, -1], [-1, -1]].map(([a, b]) => [0, 1, 2].map((c) => at[c] + e1[c] * a + e2[c] * b));
    const levels = mips(look.picture), l1 = dot(e1, e1), l2 = dot(e2, e2), pixels = (2 * Math.sqrt(Math.max(l1, l2)) * view.px) / Math.max(dot(sub(at, view.eye), view.f), 0.3), o = sub(at, view.eye);
    if (l1 < 1e-9 || l2 < 1e-9) return;
    look.gain = gainOf(look);
    cover(corners, (i, z) => {
      const near = z - look.zoff - (look.flat ? 0.05 : 0);
      if (near >= depth[i]) return;
      const k = i * 3, x = D[k] * z - o[0], y = D[k + 1] * z - o[1], w = D[k + 2] * z - o[2], u = (x * e1[0] + y * e1[1] + w * e1[2]) / l1, v = (x * e2[0] + y * e2[1] + w * e2[2]) / l2;
      if (u < -1 || u > 1 || v < -1 || v > 1) return;
      sample(levels, pixels, u * 0.5 + 0.5, 0.5 - v * 0.5);
      const a = taste[3] * look.alpha * (look.soft ? clamp((depth[i] - near) / look.soft) : 1);
      if (a > 0.003) blend(i, taste[0], taste[1], taste[2], a, look, look.colour);
    });
  };
  const band = (look) => {
    look.gain = gainOf(look);
    const levels = look.picture ? mips(look.picture) : null;
    for (let s = 0; s + 1 < look.left.length; s++) {
      if (Math.max(look.alphas[s], look.alphas[s + 1]) < 0.004) continue;
      const a = look.left[s], b = look.left[s + 1], c = look.right[s + 1], d = look.right[s], pa = view.project(a), pb = view.project(b), pc = view.project(c), pd = view.project(d);
      const mid = [(pa[0] + pd[0]) / 2, (pa[1] + pd[1]) / 2], end = [(pb[0] + pc[0]) / 2, (pb[1] + pc[1]) / 2], wx = end[0] - mid[0], wy = end[1] - mid[1], ww = Math.max(wx * wx + wy * wy, 1e-6), wide = Math.hypot(pa[0] - pd[0], pa[1] - pd[1]) / 2 + Math.hypot(pb[0] - pc[0], pb[1] - pc[1]) / 2, thick = Math.max(wide, 0.05);
      const thin = clamp(wide / 0.9, 0.2, 1), colour = [0, 1, 2].map((q) => (look.colours[s][q] + look.colours[s + 1][q]) / 2);
      const grow = wide < 1.2 ? (1.2 - wide) / 2 / view.px : 0; // very thin bands still touch a pixel, but paler
      const fat = grow ? [a, b, c, d].map((p, i) => { const other = [d, c, b, a][i], w = sub(p, other), l = Math.hypot(...w) || 1, z = [pa, pb, pc, pd][i][2]; return [0, 1, 2].map((q) => p[q] + (w[q] / l) * grow * z); }) : [a, b, c, d];
      cover(fat, (i, z, x, y) => {
        const near = z - look.zoff - (look.flat ? 0.05 : 0);
        if (near >= depth[i]) return;
        const q = clamp(((x + 0.5 - mid[0]) * wx + (y + 0.5 - mid[1]) * wy) / ww), cx = mid[0] + wx * q, cy = mid[1] + wy * q, v = clamp(0.5 + (((x + 0.5 - cx) * -wy + (y + 0.5 - cy) * wx) / Math.sqrt(ww)) / thick);
        let r = 1, g = 1, e = 1, a4 = 1;
        if (levels) { const u = look.us[s] + (look.us[s + 1] - look.us[s]) * q; sample(levels, thick, ((u % 1) + 1) % 1, v); [r, g, e, a4] = taste; }
        const alpha = a4 * (look.alphas[s] + (look.alphas[s + 1] - look.alphas[s]) * q) * thin;
        if (alpha > 0.003) blend(i, r, g, e, alpha, look, colour);
      });
    }
  };
  // Lower ZOffset first, flat things before all others; the lists come sorted by layer.
  const order = [...frame.bands.map((look) => [look, band]), ...frame.quads.map((look) => [look, quad])].sort((a, b) => a[0].zoff - (a[0].flat ? 5 : 0) - (b[0].zoff - (b[0].flat ? 5 : 0)));
  for (const [look, paint] of order) paint(look);
  return { bytes: finish(buf, W, H), wide: W, high: H, alive: frame.alive, over: over / (W * H) };
}

// Glow of everything brighter than 2, then the tone curve.
function finish(buf, W, H) {
  const n = W * H, hot = new Float32Array(n * 3), out = new Uint8Array(n * 3);
  let any = false;
  for (let i = 0; i < n * 3; i++) { const v = buf[i] * buf[i]; buf[i] = v; const h = Math.min(v, 4.5) - 2; if (h > 0) { hot[i] = h; any = true; } }
  if (any) {
    const k = H / 675, near = blur(hot, W, H, Math.max(3.28 * k, 0.6)), far = blur(hot, W, H, Math.max(8.72 * k, 1.2));
    for (let i = 0; i < n * 3; i++) buf[i] += 1.49 * (near[i] * 0.467 + far[i] * 0.533);
  }
  for (let i = 0; i < n * 3; i++) out[i] = Math.round(255 * toned(buf[i]));
  return out;
}
function blur(from, W, H, width) {
  const r = Math.max(1, Math.floor(3 * width)), w = Array.from({ length: 2 * r + 1 }, (_, i) => Math.exp(-0.5 * ((i - r) / width) ** 2)), sum = w.reduce((a, b) => a + b, 0);
  const pass = (src, along, other, step, jump) => {
    const dst = new Float32Array(src.length);
    for (let o = 0; o < other; o++) for (let i = 0; i < along; i++) {
      let a = 0, b = 0, c = 0;
      for (let k = -r; k <= r; k++) { const q = (o * jump + clamp(i + k, 0, along - 1) * step) * 3, g = w[k + r]; a += src[q] * g; b += src[q + 1] * g; c += src[q + 2] * g; }
      const q = (o * jump + i * step) * 3; dst[q] = a / sum; dst[q + 1] = b / sum; dst[q + 2] = c / sum;
    }
    return dst;
  };
  return pass(pass(from, W, H, 1, W), H, W, W, 1);
}
