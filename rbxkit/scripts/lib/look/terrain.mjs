// Reads the terrain of a place (voxels.bin, the property Terrain.SmoothGrid) and makes a surface of it.
// Shared by the picture maker (Node), the checks and the walk page (browser): no imports from Node here.
//
//   const land = readTerrain(bytes)                 bytes: Uint8Array of voxels.bin
//   land.groundAt(12, -40)                          { y, material } of the highest solid ground there, null above nothing
//   land.groundBelow(12, 30, -40)                   the same, but looking down from y = 30 (under a bridge, in a cave)
//   land.waterAt(12, -40)                           height of the water surface there, or null
//   land.solidAt(x, y, z)                           0 air to 1 rock, .5 is the surface, 4 studs around it the exact distance
//   const mesh = land.mesh()                        { place, normal, ground, index, blocks }  corners, their normals, material number,
//                                                   triangles; blocks: { from, count, lo, hi } the triangles of one chunk and their box
//   const sea = land.water()                        [{ x0, z0, x1, z1, y }]  flat pieces of water, big ones where possible
//
// Format of the file: public description in rbx-dom pull request 444. A voxel is 4 studs, a chunk 32 x 32 x 32 voxels.
import { GROUND_MATERIALS } from "./materials.mjs";
import { hash } from "./maths.mjs";

export const VOXEL = 4, CHUNK = 32;
const CELLS = CHUNK * CHUNK * CHUNK;
const chunkKey = (x, y, z) => ((x + 512) * 1024 + (y + 512)) * 1024 + (z + 512);

// Where the ground lies: a voxel that is `full` (0 to 1) puts the surface at the middle of the voxel + 4 studs * full, water
// the same (measured on official places, 23 December 2026). So every voxel knows how far it is from the surface above or
// below it, from -1 (a voxel out in the air) over 0 (on the surface) to 1 (deep inside); between voxels the distance runs
// straight. For ground made from one height function this gives back exactly that function, also on slopes.
const FULL = Float32Array.from({ length: 256 }, (_, i) => (i + 1) / 256);

// Rock that breaks into edges instead of flowing softly, and how far its corners jump (in voxels).
const ROUGH = { Rock: 0.3, Slate: 0.24, Basalt: 0.28, Limestone: 0.16, Sandstone: 0.18, Glacier: 0.22, CrackedLava: 0.14, Ice: 0.08, Cobblestone: 0.1 };

export function readTerrain(bytes) {
  if (!bytes || bytes.length < 14) return null;
  if (bytes[0] !== 1 || bytes[1] !== 5) throw new Error(`unknown terrain version ${bytes[0]}.${bytes[1]}`);
  const chunks = new Map(), same = new Map();
  let at = 2, cx = 0, cy = 0, cz = 0;
  const axis = (i) => (bytes[at + i] << 24) | (bytes[at + i + 3] << 16) | (bytes[at + i + 6] << 8) | bytes[at + i + 9];
  const lo = [Infinity, Infinity, Infinity], hi = [-Infinity, -Infinity, -Infinity];
  while (at + 12 < bytes.length) {
    cx += axis(0); cy += axis(1); cz += axis(2);
    at += 12;
    const matter = new Uint8Array(CELLS), solid = new Uint8Array(CELLS), water = new Uint8Array(CELLS);
    let i = 0, one = true, first = -1;
    while (i < CELLS && at < bytes.length) {
      const flag = bytes[at++], m = flag & 63;
      let s = 255, w = 0, run = 1;
      if (flag & 64) s = bytes[at++];
      if (flag & 128) { const c = bytes[at++]; if (c) run = c + 1; else w = bytes[at++]; }
      const kind = m * 65536 + s * 256 + w;
      if (first < 0) first = kind; else if (kind !== first) one = false;
      if (m > 0) { const end = i + run; matter.fill(m, i, end); if (m === 1) water.fill(s, i, end); else { solid.fill(s, i, end); if (w) water[i] = w; } }
      i += run;
    }
    // chunks that hold one thing only (deep rock, open sea) share their lists
    let chunk = one ? same.get(first) : null;
    chunk = chunk ? { ...chunk, x: cx, y: cy, z: cz } : { x: cx, y: cy, z: cz, matter, solid, water, one: one ? first : -1 };
    if (one && !same.has(first)) same.set(first, chunk);
    if (one && (first >> 16) === 0) continue;
    chunks.set(chunkKey(cx, cy, cz), chunk);
    [cx, cy, cz].forEach((v, k) => { lo[k] = Math.min(lo[k], v); hi[k] = Math.max(hi[k], v + 1); });
  }
  if (!chunks.size) return null;
  return new Terrain(chunks, lo, hi);
}

class Terrain {
  constructor(chunks, lo, hi) {
    this.chunks = chunks;
    this.chunkLo = lo; this.chunkHi = hi;
    this.lo = lo.map((v) => v * CHUNK * VOXEL); this.hi = hi.map((v) => v * CHUNK * VOXEL);
  }

  // One voxel: [material number, how full of ground 0..1, how full of water 0..1], numbers of voxels, not studs.
  voxel(x, y, z, out = [0, 0, 0]) {
    const chunk = this.chunks.get(chunkKey(x >> 5, y >> 5, z >> 5));
    if (!chunk) { out[0] = out[1] = out[2] = 0; return out; }
    const i = (x & 31) + (z & 31) * 32 + (y & 31) * 1024, m = chunk.matter[i];
    out[0] = m; out[1] = m > 1 ? FULL[chunk.solid[i]] : 0; out[2] = m === 1 || chunk.water[i] ? FULL[chunk.water[i]] : 0;
    return out;
  }
  full(x, y, z) { // 0 for air and water
    const chunk = this.chunks.get(chunkKey(x >> 5, y >> 5, z >> 5));
    if (!chunk) return 0;
    const i = (x & 31) + (z & 31) * 32 + (y & 31) * 1024;
    return chunk.matter[i] > 1 ? FULL[chunk.solid[i]] : 0;
  }
  depth(x, y, z) { // -1 to 1, see above
    const own = this.full(x, y, z);
    return own > 0 ? (this.full(x, y + 1, z) > 0 ? 1 : own) : this.full(x, y - 1, z) - 1;
  }
  solidAt(x, y, z) {
    const u = x / VOXEL - 0.5, v = y / VOXEL - 0.5, w = z / VOXEL - 0.5, i = Math.floor(u), j = Math.floor(v), k = Math.floor(w), a = u - i, b = v - j, c = w - k;
    const row = (dj, dk) => { const p = this.depth(i, j + dj, k + dk); return p + (this.depth(i + 1, j + dj, k + dk) - p) * a; };
    const low = row(0, 0) + (row(0, 1) - row(0, 0)) * c, top = row(1, 0) + (row(1, 1) - row(1, 0)) * c;
    return 0.5 + (low + (top - low) * b) / 2;
  }
  groundBelow(x, y, z) {
    const bottom = this.lo[1];
    let above = this.solidAt(x, y, z);
    if (above >= 0.5) return { y, material: this.materialAt(x, y, z) };
    for (let at = y - 1; at > bottom; at -= 1) {
      const here = this.solidAt(x, at, z);
      if (here >= 0.5) { const top = at + (here - 0.5) / Math.max(1e-6, here - above); return { y: top, material: this.materialAt(x, top, z) }; }
      above = here;
    }
    return null;
  }
  groundAt(x, z) {
    // start at the highest chunk that holds something in this column
    for (let cy = this.chunkHi[1]; cy >= this.chunkLo[1]; cy--) {
      if (this.chunks.has(chunkKey(Math.floor(x / 128), cy, Math.floor(z / 128)))) return this.groundBelow(x, (cy + 1) * CHUNK * VOXEL + 2, z);
    }
    return null;
  }
  // The material one sees on the surface at a point: the topmost solid voxel near it.
  materialAt(x, y, z) {
    const i = Math.floor(x / VOXEL), k = Math.floor(z / VOXEL), out = [0, 0, 0];
    for (let j = Math.floor(y / VOXEL) + 1, end = j - 3; j >= end; j--) { this.voxel(i, j, k, out); if (out[0] > 1 && out[1] > 0.02) return GROUND_MATERIALS[out[0]] ?? "Grass"; }
    return "Grass";
  }
  waterAt(x, z) {
    const i = Math.floor(x / VOXEL), k = Math.floor(z / VOXEL), out = [0, 0, 0];
    for (let j = this.chunkHi[1] * CHUNK - 1; j >= this.chunkLo[1] * CHUNK; j--) { this.voxel(i, j, k, out); if (out[2] > 0) return (j + 0.5 + out[2]) * VOXEL; if (out[0] > 1) return null; }
    return null;
  }

  // Surface nets: one corner in every cell the surface runs through, one square for every crossed edge.
  mesh() {
    const place = new Grow(Float32Array, 3 * 20000), normal = new Grow(Float32Array, 3 * 20000), ground = new Grow(Uint8Array, 20000), index = new Grow(Uint32Array, 6 * 20000);
    const N = 36, N2 = N * N, NN = N * N2; // voxels -2 .. 33 of the chunk
    const field = new Float32Array(NN), matter = new Uint8Array(NN), corner = new Int32Array(NN), cells = [], votes = new Float32Array(64);
    const rough = GROUND_MATERIALS.map((name) => ROUGH[name] ?? 0), row = new Uint8Array(N2), blocks = [], floor = this.floor();
    const kinds = new Set();
    for (const chunk of this.chunks.values()) for (let a = -1; a <= 1; a++) for (let b = -1; b <= 1; b++) for (let c = -1; c <= 1; c++) if (Math.abs(a) + Math.abs(b) + Math.abs(c) <= 1) kinds.add(chunkKey(chunk.x + a, chunk.y + b, chunk.z + c));
    for (const key of [...kinds].sort((a, b) => a - b)) {
      const cz = (key % 1024) - 512, cy = (Math.floor(key / 1024) % 1024) - 512, cx = Math.floor(key / 1048576) - 512;
      if (!this.copy(cx, cy, cz, field, matter)) continue;
      // a row of voxels is all air (0), all solid (1) or mixed (2); most of the work is skipping what is not mixed
      for (let r = 0, i = 0; r < N2; r++) { const first = field[i] > 0; let same = true; for (const end = i + N; i < end; i++) if (field[i] > 0 !== first) same = false; row[r] = same ? (first ? 1 : 0) : 2; }
      // cells from -2 to 32: index of the cell is the index of its lower voxel
      corner.fill(-1); cells.length = 0;
      const from = place.size / 3, px = [], py = [], pz = [], gx = [], gy = [], gz = [], mats = [];
      for (let y = 0; y < N - 1; y++) for (let z = 0; z < N - 1; z++) {
        const r0 = row[z + y * N];
        if (r0 < 2 && r0 === row[z + 1 + y * N] && r0 === row[z + (y + 1) * N] && r0 === row[z + 1 + (y + 1) * N]) continue;
        for (let x = 0, i = z * N + y * N2; x < N - 1; x++, i++) {
        const f0 = field[i], f1 = field[i + 1], f2 = field[i + N], f3 = field[i + N + 1], f4 = field[i + N2], f5 = field[i + N2 + 1], f6 = field[i + N2 + N], f7 = field[i + N2 + N + 1];
        const mask = (f0 > 0 ? 1 : 0) | (f1 > 0 ? 2 : 0) | (f2 > 0 ? 4 : 0) | (f3 > 0 ? 8 : 0) | (f4 > 0 ? 16 : 0) | (f5 > 0 ? 32 : 0) | (f6 > 0 ? 64 : 0) | (f7 > 0 ? 128 : 0);
        if (mask === 0 || mask === 255) continue;
        let sx = 0, sy = 0, sz = 0, n = 0;
        // twelve edges: a and b are the two ends, the place on the edge where the distance is 0
        if (f0 > 0 !== f1 > 0) { sx += f0 / (f0 - f1); n++; vote(i, i + 1); }
        if (f2 > 0 !== f3 > 0) { sx += f2 / (f2 - f3); sz += 1; n++; vote(i + N, i + N + 1); }
        if (f4 > 0 !== f5 > 0) { sx += f4 / (f4 - f5); sy += 1; n++; vote(i + N2, i + N2 + 1); }
        if (f6 > 0 !== f7 > 0) { sx += f6 / (f6 - f7); sy += 1; sz += 1; n++; vote(i + N2 + N, i + N2 + N + 1); }
        if (f0 > 0 !== f2 > 0) { sz += f0 / (f0 - f2); n++; vote(i, i + N); }
        if (f1 > 0 !== f3 > 0) { sz += f1 / (f1 - f3); sx += 1; n++; vote(i + 1, i + N + 1); }
        if (f4 > 0 !== f6 > 0) { sz += f4 / (f4 - f6); sy += 1; n++; vote(i + N2, i + N2 + N); }
        if (f5 > 0 !== f7 > 0) { sz += f5 / (f5 - f7); sx += 1; sy += 1; n++; vote(i + N2 + 1, i + N2 + N + 1); }
        if (f0 > 0 !== f4 > 0) { sy += f0 / (f0 - f4); n++; vote(i, i + N2); }
        if (f1 > 0 !== f5 > 0) { sy += f1 / (f1 - f5); sx += 1; n++; vote(i + 1, i + N2 + 1); }
        if (f2 > 0 !== f6 > 0) { sy += f2 / (f2 - f6); sz += 1; n++; vote(i + N, i + N2 + N); }
        if (f3 > 0 !== f7 > 0) { sy += f3 / (f3 - f7); sx += 1; sz += 1; n++; vote(i + N + 1, i + N2 + N + 1); }
        let best = 2, most = 0;
        for (const v of voted) { if (votes[v] > most) { most = votes[v]; best = v; } votes[v] = 0; }
        voted.length = 0;
        const vx = cx * CHUNK + x - 2, vy = cy * CHUNK + y - 2, vz = cz * CHUNK + z - 2, jump = rough[best];
        let ox = sx / n, oy = sy / n, oz = sz / n;
        if (jump) { ox += (hash(vx, vy, vz) - 0.5) * 2 * jump; oy += (hash(vy + 91, vz, vx) - 0.5) * 1.5 * jump; oz += (hash(vz + 37, vx, vy) - 0.5) * 2 * jump; }
        corner[i] = px.length;
        px.push((vx + ox + 0.5) * VOXEL); py.push((vy + oy + 0.5) * VOXEL); pz.push((vz + oz + 0.5) * VOXEL); gx.push(0); gy.push(0); gz.push(0); mats.push(best);
        }
      }
      if (!px.length) continue;
      const first = index.size;
      const used = new Int32Array(px.length).fill(-1);
      let made = 0;
      const keep = (c) => { if (used[c] < 0) { used[c] = from + made++; place.add3(px[c], py[c], pz[c]); ground.add(mats[c]); } return used[c]; };
      const square = (a, b, c, d, flip, own) => {
        if (a < 0 || b < 0 || c < 0 || d < 0) return;
        if (flip) { const t = b; b = d; d = t; }
        // two halves; the shorter diagonal keeps ridges sharp
        const e = (px[a] - px[c]) ** 2 + (py[a] - py[c]) ** 2 + (pz[a] - pz[c]) ** 2, f = (px[b] - px[d]) ** 2 + (py[b] - py[d]) ** 2 + (pz[b] - pz[d]) ** 2;
        const list = e <= f ? [a, b, c, a, c, d] : [b, c, d, b, d, a];
        for (let t = 0; t < 6; t += 3) {
          const p = list[t], q = list[t + 1], r = list[t + 2];
          const ux = px[q] - px[p], uy = py[q] - py[p], uz = pz[q] - pz[p], wx = px[r] - px[p], wy = py[r] - py[p], wz = pz[r] - pz[p];
          const nx = uy * wz - uz * wy, ny = uz * wx - ux * wz, nz = ux * wy - uy * wx;
          for (const c2 of [p, q, r]) { gx[c2] += nx; gy[c2] += ny; gz[c2] += nz; }
          if (own) { index.add(keep(p)); index.add(keep(q)); index.add(keep(r)); }
        }
      };
      for (let y = 1; y < N - 2; y++) for (let z = 1; z < N - 2; z++) {
        const r0 = row[z + y * N];
        if (r0 < 2 && r0 === row[z + 1 + y * N] && r0 === row[z + (y + 1) * N]) continue;
        const inner = y > 1 && z > 1 && y < 34 && z < 34, under = cy * CHUNK + y - 1 <= floor; // nobody sees the flat bottom of the world
        for (let x = 1, i = 1 + z * N + y * N2; x < N - 2; x++, i++) {
          const here = field[i] > 0, own = inner && x > 1 && x < 34;
          if (here !== field[i + 1] > 0) square(corner[i - N - N2], corner[i - N2], corner[i], corner[i - N], here, own);
          if (here !== field[i + N2] > 0) square(corner[i - 1 - N], corner[i - N], corner[i], corner[i - 1], here, own && !(under && !here));
          if (here !== field[i + N] > 0) square(corner[i - 1 - N2], corner[i - 1], corner[i], corner[i - N2], here, own);
        }
      }
      // normals in the order in which the corners were kept
      const start = normal.size;
      normal.room(made * 3);
      for (let c = 0; c < px.length; c++) if (used[c] >= 0) {
        const l = Math.hypot(gx[c], gy[c], gz[c]) || 1, o = start + (used[c] - from) * 3;
        normal.list[o] = gx[c] / l; normal.list[o + 1] = gy[c] / l; normal.list[o + 2] = gz[c] / l;
      }
      normal.size = start + made * 3;
      if (index.size > first) {
        const lo = [Infinity, Infinity, Infinity], hi = [-Infinity, -Infinity, -Infinity];
        for (let o = from * 3; o < place.size; o += 3) for (let k = 0; k < 3; k++) { const v = place.list[o + k]; if (v < lo[k]) lo[k] = v; if (v > hi[k]) hi[k] = v; }
        blocks.push({ from: first, count: index.size - first, lo, hi });
      }
    }
    return { place: place.done(), normal: normal.done(), ground: ground.done(), index: index.done(), blocks };

    function vote(a, b) {
      const inside = field[a] > 0 ? a : b;
      add(matter[inside], b - a > 1000 ? 1.6 : 1); // the ground one stands on counts more than the side of a step
    }
    function add(m, w) { if (votes[m] === 0) voted.push(m); votes[m] += w; }
  }

  // The lowest layer of voxels that holds ground.
  floor() {
    let lowest = Infinity;
    for (const chunk of this.chunks.values()) {
      if (chunk.y * CHUNK >= lowest || (chunk.one >= 0 && chunk.one >> 16 < 2)) continue;
      const { matter } = chunk;
      for (let i = 0; i < CELLS; i++) if (matter[i] > 1) { lowest = Math.min(lowest, chunk.y * CHUNK + (i >> 10)); break; }
    }
    return lowest;
  }

  // Copies a chunk with a border of two voxels; false when no surface can run through it.
  copy(cx, cy, cz, field, matter) {
    let any = false, all = true;
    for (let dy = -1; dy <= 1; dy++) for (let dz = -1; dz <= 1; dz++) for (let dx = -1; dx <= 1; dx++) {
      const chunk = this.chunks.get(chunkKey(cx + dx, cy + dy, cz + dz));
      const x0 = dx < 0 ? 30 : 0, x1 = dx > 0 ? 2 : 32, y0 = dy < 0 ? 30 : 0, y1 = dy > 0 ? 2 : 32, z0 = dz < 0 ? 30 : 0, z1 = dz > 0 ? 2 : 32;
      for (let y = y0; y < y1; y++) for (let z = z0; z < z1; z++) {
        let o = x0 + dx * 32 + 2 + (z + dz * 32 + 2) * 36 + (y + dy * 32 + 2) * 1296, i = x0 + z * 32 + y * 1024;
        for (let x = x0; x < x1; x++, o++, i++) {
          const m = chunk ? chunk.matter[i] : 0;
          matter[o] = m;
          if (m > 1) { field[o] = FULL[chunk.solid[i]]; any = true; } else { field[o] = 0; all = false; }
        }
      }
    }
    if (!any || all) return false;
    // from "how full" to the distance to the surface, from the top down so that the voxel below is still untouched
    for (let o = field.length - 1; o >= 0; o--) { const full = field[o], over = o + 1296 < field.length ? field[o + 1296] > 0 : full === 1; field[o] = full > 0 ? (over ? 1 : full) : (o >= 1296 ? field[o - 1296] : 0) - 1; }
    return true;
  }

  // Flat pieces of water: every column with water that ends in air, and one column further so that the shore closes.
  water() {
    const out = [];
    for (let cx = this.chunkLo[0]; cx < this.chunkHi[0]; cx++) for (let cz = this.chunkLo[2]; cz < this.chunkHi[2]; cz++) {
      const tops = new Map(); // level -> set of columns of this chunk (with a border of one)
      for (let cy = this.chunkLo[1]; cy < this.chunkHi[1]; cy++) {
        for (let dx = -1; dx <= 1; dx++) for (let dz = -1; dz <= 1; dz++) {
          const chunk = this.chunks.get(chunkKey(cx + dx, cy, cz + dz));
          if (!chunk || (chunk.one >= 0 && chunk.one >> 16 !== 1)) continue;
          const above = this.chunks.get(chunkKey(cx + dx, cy + 1, cz + dz));
          if (chunk.one >= 0 && above && above.one >> 16 === 1) continue;
          for (let y = 31; y >= 0; y--) {
            if (chunk.one >= 0 && y < 31) break;
            for (let z = dz < 0 ? 31 : 0; z < (dz > 0 ? 1 : 32); z++) for (let x = dx < 0 ? 31 : 0; x < (dx > 0 ? 1 : 32); x++) {
              const i = x + z * 32 + y * 1024, w = chunk.water[i], m = chunk.matter[i];
              if (m === 0 || (m > 1 && w === 0)) continue;
              const up = y < 31 ? chunk.matter[i + 1024] : above ? above.matter[x + z * 32] : 0;
              if (up !== 0) continue;
              const level = Math.round((cy * 32 + y + 0.5 + FULL[w]) * VOXEL * 8) / 8;
              let set = tops.get(level);
              if (!set) tops.set(level, (set = new Uint8Array(34 * 34)));
              set[x + dx * 32 + 1 + (z + dz * 32 + 1) * 34] = 1;
            }
          }
        }
      }
      for (const [level, set] of tops) {
        // one column further, then join columns to big rectangles
        const wide = new Uint8Array(32 * 32);
        for (let z = 0; z < 32; z++) for (let x = 0; x < 32; x++) {
          const i = x + 1 + (z + 1) * 34;
          wide[x + z * 32] = set[i] | set[i - 1] | set[i + 1] | set[i - 34] | set[i + 34] | set[i - 35] | set[i - 33] | set[i + 33] | set[i + 35];
        }
        for (let z = 0; z < 32; z++) for (let x = 0; x < 32; x++) {
          if (!wide[x + z * 32]) continue;
          let w = 1, h = 1;
          while (x + w < 32 && wide[x + w + z * 32]) w++;
          grow: while (z + h < 32) { for (let k = 0; k < w; k++) if (!wide[x + k + (z + h) * 32]) break grow; h++; }
          for (let b = 0; b < h; b++) wide.fill(0, x + (z + b) * 32, x + w + (z + b) * 32);
          out.push({ x0: (cx * 32 + x) * VOXEL, z0: (cz * 32 + z) * VOXEL, x1: (cx * 32 + x + w) * VOXEL, z1: (cz * 32 + z + h) * VOXEL, y: level });
        }
      }
    }
    return join(out);
  }
}
const voted = [];

// Whole chunks of open sea become long strips, so that a big sea is a handful of pieces.
function join(list) {
  const rows = new Map(), out = [];
  for (const p of list) { const key = `${p.y},${p.z0},${p.z1}`; if (!rows.has(key)) rows.set(key, []); rows.get(key).push(p); }
  for (const row of rows.values()) {
    row.sort((a, b) => a.x0 - b.x0);
    let last = null;
    for (const p of row) { if (last && last.x1 === p.x0) last.x1 = p.x1; else out.push((last = { ...p })); }
  }
  const columns = new Map(), end = [];
  for (const p of out) { const key = `${p.y},${p.x0},${p.x1}`; if (!columns.has(key)) columns.set(key, []); columns.get(key).push(p); }
  for (const column of columns.values()) {
    column.sort((a, b) => a.z0 - b.z0);
    let last = null;
    for (const p of column) { if (last && last.z1 === p.z0) last.z1 = p.z1; else end.push((last = p)); }
  }
  return end;
}

// A typed list that grows.
export class Grow {
  constructor(Kind, room) { this.list = new Kind(room); this.size = 0; this.Kind = Kind; }
  room(more) { if (this.size + more > this.list.length) { const next = new this.Kind(Math.max(this.list.length * 2, this.size + more)); next.set(this.list.subarray(0, this.size)); this.list = next; } }
  add(v) { if (this.size >= this.list.length) this.room(1); this.list[this.size++] = v; }
  add3(a, b, c) { if (this.size + 3 > this.list.length) this.room(3); const { list } = this; let s = this.size; list[s++] = a; list[s++] = b; list[s++] = c; this.size = s; }
  done() { return this.list.slice(0, this.size); }
}
