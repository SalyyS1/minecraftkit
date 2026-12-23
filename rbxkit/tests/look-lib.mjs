// Helpers of the tests look-*: small scenes in memory, terrain bytes from a height function, one picture without files.
import { GROUND_MATERIALS } from "../scripts/lib/look/materials.mjs";
import { PictureMaker } from "../scripts/lib/look/picture.mjs";

export const FLAT = [1, 0, 0, 0, 1, 0, 0, 0, 1];
export const turned = (degrees) => { const a = (degrees * Math.PI) / 180, c = Math.cos(a), s = Math.sin(a); return [c, 0, s, 0, 1, 0, -s, 0, c]; };
let next = 1;
export function part(more = {}) {
  const { at = [0, 0, 0], turn = 0, ...own } = more;
  return { id: next++, n: "Part", path: `World/Props/${own.n ?? "Part"}`, cls: "Part", k: "block", s: [4, 4, 4], c: [...at, ...turned(turn)], rgb: [0.6, 0.6, 0.6], m: "SmoothPlastic", t: 0, r: 0, sh: true, anchored: true, collide: true, ...own };
}
export const NOON = { time: 13, latitude: 20, brightness: 2.5, ambient: [0.3, 0.3, 0.3], outdoor: [0.45, 0.45, 0.5], exposure: 0, shiftTop: [0, 0, 0], shiftBottom: [0, 0, 0], diffuse: 1, specular: 1, shadows: true, softness: 0.2, fog: { rgb: [0.75, 0.75, 0.75], near: 0, far: 100000 }, colors: [] };
export const scene = (parts, more = {}) => ({ format: "rbxkit-scene", version: 1, parts, groups: [], lights: [], emit: [], beam: [], text: [], decal: [], prompt: [], lighting: NOON, settings: { walkSpeed: 16, jumpHeight: 7.2, gravity: 196.2, fallen: -500 }, counts: { parts: parts.length }, ...more });
export const ground = (more = {}) => part({ n: "Ground", path: "World/Ground/Ground", s: [200, 1, 200], at: [0, -0.5, 0], rgb: [0.5, 0.5, 0.5], ...more });

export async function take(content, view, { w = 160, h = 90, threads = 1, quality = "quick", ...more } = {}) {
  const maker = await PictureMaker.open(content, { quality, threads, ...more });
  try { return { picture: await maker.take({ fov: 60, ...view }, { w, h }), maker }; } finally { await maker.close(); }
}
// The mean colour (0 to 255) of a small square around a point given as share of the picture.
export function colourAt({ rgb, w, h }, x, y, r = 2) {
  const cx = Math.round(x * w), cy = Math.round(y * h), sum = [0, 0, 0]; let n = 0;
  for (let j = cy - r; j <= cy + r; j++) for (let i = cx - r; i <= cx + r; i++) { if (i < 0 || j < 0 || i >= w || j >= h) continue; for (let c = 0; c < 3; c++) sum[c] += rgb[(j * w + i) * 3 + c]; n++; }
  return sum.map((v) => v / n);
}
export const bright = ([r, g, b]) => (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255;
export const kindAt = (p, x, y) => p.thing(p.main[Math.round(y * p.h) * p.w + Math.round(x * p.w)]);

// Terrain as Roblox stores it, from column(x, z) -> [height, material] and a level of water (or null). from, to: corners in chunks of 128 studs.
export function terrainBytes(column, { water = null, from = [-1, -1, -1], to = [1, 1, 1] } = {}) {
  const out = [1, 5]; let last = [0, 0, 0];
  for (let cx = from[0]; cx < to[0]; cx++) for (let cy = from[1]; cy < to[1]; cy++) for (let cz = from[2]; cz < to[2]; cz++) {
    const cells = [];
    for (let y = 0; y < 32; y++) for (let z = 0; z < 32; z++) for (let x = 0; x < 32; x++) {
      const middle = (cy * 32 + y + 0.5) * 4, [height, name] = column((cx * 32 + x + 0.5) * 4, (cz * 32 + z + 0.5) * 4), full = Math.max(0, Math.min(1, (height - middle) / 4)), wet = water === null ? 0 : Math.max(0, Math.min(1, (water - middle) / 4));
      cells.push(full > 0.016 ? [GROUND_MATERIALS.indexOf(name), Math.round(full * 256) - 1, wet > full ? Math.round(wet * 256) - 1 : 0] : wet > 0.016 ? [1, Math.round(wet * 256) - 1, 0] : [0, 0, 0]);
    }
    if (cells.every((c) => c[0] === 0)) continue;
    const d = [cx - last[0], cy - last[1], cz - last[2]]; last = [cx, cy, cz];
    for (let i = 24; i >= 0; i -= 8) for (const v of d) out.push((v >> i) & 255);
    for (let i = 0; i < cells.length; ) {
      const [m, s, w] = cells[i]; let n = 1; while (!w && n < 256 && i + n < cells.length && cells[i + n].every((v, k) => v === cells[i][k])) n++;
      const part2 = m > 0 && s < 255; out.push(m | (part2 ? 64 : 0) | (n > 1 || w ? 128 : 0)); if (part2) out.push(s); if (w) out.push(0, w); else if (n > 1) out.push(n - 1); i += n;
    }
  }
  return new Uint8Array(out);
}
