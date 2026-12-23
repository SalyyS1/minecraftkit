// What colour a point of the world has: material, sun and shadow, sky light, lamps, haze. Works in linear light.
// One Shader object per thread; all big lists are shared between the threads.
import { FORCE, GROUND_MATERIALS, MATERIALS, NEON, materialFacts } from "./materials.mjs";
import { skyAt } from "./light.mjs";
import { hash, lin3 } from "./maths.mjs";
import { BLADE, LAND, MESHED, ownerOf } from "./raster.mjs";
import { BOTH, FACE_AXES, FACES, GLOWS, SIGNED, STUDS, UNKNOWN } from "./world.mjs";

// Results are written into these lists instead of new objects, because this runs a million times.
export const S = new Float64Array(20); // 0 normal, 3 normal of the body, 6 colour, 9 rough, 10 metal, 11 own light, 14 opacity, 15 shine
export const C = new Float64Array(4); // colour, opacity
const T = new Float64Array(8), K = [0, 0, 0], DIAL = [0, 0, 0];
const GROUND_SLOT = GROUND_MATERIALS.map((name) => MATERIALS.indexOf(name)), BROKEN = new Set(["Rock", "Slate", "Basalt", "Limestone", "Sandstone", "Glacier"].map((n) => GROUND_MATERIALS.indexOf(n)));
const NEON_POWER = 50, LINEAR = Float32Array.from({ length: 256 }, (_, i) => { const v = i / 255; return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; });

// ---------------------------------------------------------------------------------------------- the store of all patterns
// One long list per kind, every pattern with its smaller copies behind it.
export function patternStore(names, size) {
  const levels = Math.log2(size) - 1, starts = []; // down to 4 x 4
  let texels = 0;
  for (let l = 0; l < levels; l++) { starts.push(texels); texels += (size >> l) ** 2; }
  const slot = new Int32Array(MATERIALS.length).fill(-1);
  names.forEach((name, i) => { slot[MATERIALS.indexOf(name)] = i; });
  return { size, levels, starts, texels, slot, names, color: new Uint8Array(new SharedArrayBuffer(texels * 4 * names.length)), shape: new Uint8Array(new SharedArrayBuffer(texels * 4 * names.length)) };
}
export function putPattern(store, i, tile) {
  for (const key of ["color", "shape"]) {
    const list = store[key], base = i * store.texels * 4;
    list.set(tile[key], base);
    for (let l = 1; l < store.levels; l++) {
      const from = base + store.starts[l - 1] * 4, to = base + store.starts[l] * 4, n = store.size >> l, m = n * 2;
      for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) for (let c = 0; c < 4; c++) { const a = from + (y * 2 * m + x * 2) * 4 + c; list[to + (y * n + x) * 4 + c] = (list[a] + list[a + 4] + list[a + m * 4] + list[a + m * 4 + 4] + 2) >> 2; }
    }
  }
}

export class Shader {
  constructor({ world, store, sky, signs }) {
    this.world = world; this.store = store; this.skyTile = sky; this.signImages = signs;
    const { size, levels, starts, texels } = store;
    this.base = new Float64Array(MATERIALS.length); this.has = new Uint8Array(MATERIALS.length); this.flat = new Float64Array(MATERIALS.length * 5);
    MATERIALS.forEach((name, i) => { const s = store.slot[i], f = materialFacts(name); this.has[i] = s >= 0 && !["SmoothPlastic", "Neon", "ForceField"].includes(name) ? 1 : 0; this.base[i] = Math.max(0, s) * texels * 4; this.flat.set([...f.mean, f.rough, f.metal ?? 0], i * 5); });
    this.texSize = size; this.texLevels = levels; this.texStarts = Float64Array.from(starts);
    const colors = world.colors ?? {};
    this.landColor = new Float64Array(64 * 3).fill(0.3);
    GROUND_MATERIALS.forEach((name, i) => { if (colors[name]) this.landColor.set(lin3(colors[name]), i * 3); });
    this.axes = FACES.map((f) => FACE_AXES[f]);
  }
  setLight(light) { this.light = light; }
  setMaps(maps) { this.maps = maps; }

  // Pattern of a material at a place (studs, right and down) with softness `lod`: T = colour 3, rough, normal 2, metal.
  sample(material, u, v, lod) {
    const n0 = this.texSize, l = lod <= 0 ? 0 : lod >= this.texLevels - 1 ? this.texLevels - 1 : Math.round(lod), n = n0 >> l, mask = n - 1, color = this.store.color, shape = this.store.shape;
    const x = u * 0.125 * n - 0.5, y = v * 0.125 * n - 0.5, i = Math.floor(x), j = Math.floor(y), a = x - i, b = y - j, base = this.base[material] + this.texStarts[l] * 4;
    const x0 = i & mask, x1 = (i + 1) & mask, y0 = (j & mask) * n, y1 = ((j + 1) & mask) * n, p = base + (y0 + x0) * 4, q = base + (y0 + x1) * 4, r = base + (y1 + x0) * 4, s = base + (y1 + x1) * 4;
    const wp = (1 - a) * (1 - b), wq = a * (1 - b), wr = (1 - a) * b, ws = a * b;
    T[0] = (color[p] * wp + color[q] * wq + color[r] * wr + color[s] * ws) * 0.0078125;
    T[1] = (color[p + 1] * wp + color[q + 1] * wq + color[r + 1] * wr + color[s + 1] * ws) * 0.0078125;
    T[2] = (color[p + 2] * wp + color[q + 2] * wq + color[r + 2] * wr + color[s + 2] * ws) * 0.0078125;
    T[3] = (color[p + 3] * wp + color[q + 3] * wq + color[r + 3] * wr + color[s + 3] * ws) * 0.00392157;
    T[4] = (shape[p] * wp + shape[q] * wq + shape[r] * wr + shape[s] * ws - 128) * 0.007874;
    T[5] = (shape[p + 1] * wp + shape[q + 1] * wq + shape[r + 1] * wr + shape[s + 1] * ws - 128) * 0.007874;
    T[6] = (shape[p + 2] * wp + shape[q + 2] * wq + shape[r + 2] * wr + shape[s + 2] * ws) * 0.00392157;
  }

  // Everything about the surface at a point. (ex, ey, ez) goes from the eye to the point, length 1; foot: size of a pixel there in studs.
  surface(id, x, y, z, ex, ey, ez, foot, jitter) {
    S[11] = S[12] = S[13] = 0; S[14] = 1; S[15] = 0;
    if (id >= LAND) return this.landSurface(id - LAND, x, y, z, ex, ey, ez, foot, jitter);
    if (id >= BLADE) return this.bladeSurface(id - BLADE, x, y, z);
    if (id >= MESHED) return this.meshSurface(id, x, y, z, ex, ey, ez, foot, jitter);
    const { place, turn, half, color, shape, material, flags, alpha, shine, sign, studs } = this.world.parts, item = (id - 1) >>> 3, face = (id - 1) & 7, a = item * 3, b = item * 9;
    const dx = x - place[a], dy = y - place[a + 1], dz = z - place[a + 2], hx = half[a], hy = half[a + 1], hz = half[a + 2];
    const r0 = turn[b], r1 = turn[b + 1], r2 = turn[b + 2], r3 = turn[b + 3], r4 = turn[b + 4], r5 = turn[b + 5], r6 = turn[b + 6], r7 = turn[b + 7], r8 = turn[b + 8];
    const lx = r0 * dx + r3 * dy + r6 * dz, ly = r1 * dx + r4 * dy + r7 * dz, lz = r2 * dx + r5 * dy + r8 * dz;
    // normal n, direction of the pattern to the right U and down W, all in the frame of the part
    let nx = 0, ny = 0, nz = 0, ux = 0, uy = 0, uz = 0, wx = 0, wy = 0, wz = 0, u = 0, w = 0, f = face;
    const kind = shape[item];
    if (face === 7) {
      if (kind === 3) { const l = 1 / Math.sqrt(ly * ly + lz * lz + 1e-12); ny = ly * l; nz = lz * l; ux = 1; wy = -nz; wz = ny; u = lx + hx; w = Math.atan2(lz, ly) * hy; }
      else {
        if (kind === 4) { nx = lx / (hx * hx); ny = ly / (hy * hy); nz = lz / (hz * hz); }
        else { const k = 0.42, q = Math.sqrt(lx * lx + lz * lz), ra = q / hx - (1 - k), va = Math.abs(ly) / hy - (1 - k), side = Math.max(0, ra), up = Math.max(0, va); nx = (lx / (q + 1e-9)) * side; nz = (lz / (q + 1e-9)) * side; ny = Math.sign(ly) * up; if (side === 0 && up === 0) ny = Math.sign(ly); }
        const l = 1 / Math.sqrt(nx * nx + ny * ny + nz * nz + 1e-12); nx *= l; ny *= l; nz *= l;
        const ax = Math.abs(nx), ay = Math.abs(ny), az = Math.abs(nz);
        f = ay >= ax && ay >= az ? (ny > 0 ? 2 : 3) : ax >= az ? (nx > 0 ? 0 : 1) : nz > 0 ? 4 : 5;
      }
    }
    if (kind === 1 && face === 2) { const l = 1 / Math.sqrt(hy * hy + hz * hz); ny = hz * l; nz = -hy * l; ux = 1; wy = -hy * l; wz = -hz * l; u = lx + hx; w = (hy - ly) * hy * l + (hz - lz) * hz * l; }
    else if (kind === 2 && face === 2) { const l = 1 / Math.sqrt(hy * hy + hz * hz); ny = hz * l; nz = hy * l; ux = 1; wy = -hy * l; wz = hz * l; u = lx + hx; w = (hy - ly) * hy * l + (hz + lz) * hz * l; }
    else if (face === 6) { const l = 1 / Math.sqrt(hy * hy + hx * hx); nx = -hy * l; ny = hx * l; uz = 1; wx = -hx * l; wy = -hy * l; u = lz + hz; w = (hy - ly) * hy * l + (hx - lx) * hx * l; }
    else if (!(face === 7 && kind === 3)) {
      const flat = face !== 7;
      if (f === 0) { if (flat) nx = 1; uz = -1; wy = -1; u = hz - lz; w = hy - ly; } else if (f === 1) { if (flat) nx = -1; uz = 1; wy = -1; u = lz + hz; w = hy - ly; }
      else if (f === 2) { if (flat) ny = 1; ux = 1; wz = 1; u = lx + hx; w = lz + hz; } else if (f === 3) { if (flat) ny = -1; ux = 1; wz = -1; u = lx + hx; w = hz - lz; }
      else if (f === 4) { if (flat) nz = 1; ux = 1; wy = -1; u = lx + hx; w = hy - ly; } else { if (flat) nz = -1; ux = -1; wy = -1; u = hx - lx; w = hy - ly; }
      if (kind === 3) { uz = 1; ux = 0; wy = -1; wz = 0; wx = 0; u = lz + hz; w = hy - ly; } // the two ends of a cylinder
    }
    const m = material[item], flag = flags[item];
    let red = color[a], green = color[a + 1], blue = color[a + 2], rough, metal, tu = 0, tw = 0;
    const gx = r0 * nx + r1 * ny + r2 * nz, gy = r3 * nx + r4 * ny + r5 * nz, gz = r6 * nx + r7 * ny + r8 * nz;
    S[3] = gx; S[4] = gy; S[5] = gz; S[15] = shine[item]; S[14] = alpha[item];
    if (this.has[m] && kind !== 5) {
      const slant = Math.max(0.12, Math.abs(gx * ex + gy * ey + gz * ez)), lod = Math.log2((foot * this.texSize * 0.125) / Math.sqrt(slant) + 1e-9) + 0.25 + (jitter - 0.5) * 0.9;
      this.sample(m, u, w, lod);
      red *= T[0]; green *= T[1]; blue *= T[2]; rough = T[3]; metal = T[6]; tu = T[4]; tw = T[5];
    } else { const o = m * 5; red *= this.flat[o]; green *= this.flat[o + 1]; blue *= this.flat[o + 2]; rough = this.flat[o + 3]; metal = this.flat[o + 4]; }
    if (flag & STUDS && f < 4 && foot < 0.5) { // round knobs (Studs) or square holes (Inlet), one per stud
      const how = (studs[item] >> (f * 2)) & 3;
      if (how) { const px = u - Math.floor(u) - 0.5, py = w - Math.floor(w) - 0.5, d = (how === 1 ? Math.sqrt(px * px + py * py) : Math.max(Math.abs(px), Math.abs(py))) - 0.3, near = 1 - Math.min(1, foot * 3), rim = Math.max(0, 1 - Math.abs(d) / 0.06) * near, s = how === 1 ? 0.9 : -0.9; tu += px * 2.2 * rim * s; tw += py * 2.2 * rim * s; const k = 1 + (d < 0 ? (how === 1 ? 0.07 : -0.1) : 0) * near; red *= k; green *= k; blue *= k; }
    }
    if (tu !== 0 || tw !== 0) {
      const up = Math.sqrt(Math.max(0.05, 1 - tu * tu - tw * tw)); nx = nx * up + ux * tu + wx * tw; ny = ny * up + uy * tu + wy * tw; nz = nz * up + uz * tu + wz * tw;
      const l = 1 / Math.sqrt(nx * nx + ny * ny + nz * nz); nx *= l; ny *= l; nz *= l;
      S[0] = r0 * nx + r1 * ny + r2 * nz; S[1] = r3 * nx + r4 * ny + r5 * nz; S[2] = r6 * nx + r7 * ny + r8 * nz;
    } else { S[0] = gx; S[1] = gy; S[2] = gz; }
    if (flag & GLOWS) { S[11] = Math.pow(color[a], 2.2) * NEON_POWER; S[12] = Math.pow(color[a + 1], 2.2) * NEON_POWER; S[13] = Math.pow(color[a + 2], 2.2) * NEON_POWER; red = green = blue = 0; }
    else if (m === FORCE) { const rim = 1 - Math.abs(gx * ex + gy * ey + gz * ez); S[14] = 0.12 + rim * rim * 0.75; S[11] = color[a] * 1.6 * S[14]; S[12] = color[a + 1] * 1.6 * S[14]; S[13] = color[a + 2] * 1.6 * S[14]; }
    if (flag & UNKNOWN) { const e = Math.min(hx - Math.abs(lx), 9) < 0.06 * hx || hy - Math.abs(ly) < 0.06 * hy || hz - Math.abs(lz) < 0.06 * hz ? 0.86 : 1; red *= e; green *= e; blue *= e; }
    S[6] = red; S[7] = green; S[8] = blue; S[9] = rough; S[10] = metal;
    if (flag & SIGNED) for (let s = sign[item]; s >= 0; s = this.world.signs[s].next) {
      const board = this.world.signs[s], image = this.signImages[s];
      if (!image || board.face !== f) continue;
      const axis = this.axes[f], w2 = Math.abs(axis.u[0]) * hx + Math.abs(axis.u[1]) * hy + Math.abs(axis.u[2]) * hz, h2 = Math.abs(axis.v[0]) * hx + Math.abs(axis.v[1]) * hy + Math.abs(axis.v[2]) * hz;
      let pu = (lx * axis.u[0] + ly * axis.u[1] + lz * axis.u[2]) / w2 / 2 + 0.5, pv = 0.5 - (lx * axis.v[0] + ly * axis.v[1] + lz * axis.v[2]) / h2 / 2;
      if (board.tile) { pu = (pu * w2 * 2) / board.tile[0]; pv = (pv * h2 * 2) / board.tile[1]; pu -= Math.floor(pu); pv -= Math.floor(pv); }
      const cover = readImage(image, pu, pv, (foot * image.w) / (w2 * 2)) * board.alpha;
      if (cover <= 0) continue;
      const keep = 1 - cover, glow = board.glow;
      S[6] = S[6] * keep + DIAL[0] * cover * (1 - glow); S[7] = S[7] * keep + DIAL[1] * cover * (1 - glow); S[8] = S[8] * keep + DIAL[2] * cover * (1 - glow);
      S[11] = S[11] * keep + DIAL[0] * cover * glow; S[12] = S[12] * keep + DIAL[1] * cover * glow; S[13] = S[13] * keep + DIAL[2] * cover * glow;
      S[14] = S[14] + (1 - S[14]) * cover; S[10] *= keep;
    }
  }

  // A triangle of a shape from a file: its picture, the colours of its corners, or the material of the part laid on from six sides.
  meshSurface(id, x, y, z, ex, ey, ez, foot, jitter) {
    const { parts, meshes } = this.world, item = ownerOf(this.world, id), mesh = meshes[parts.shape[item] - 6], t = (id - MESHED - parts.first[item]) * 3, a = item * 3, b = item * 9, R = parts.turn, { place, normal, uv, tint, tri, size, picture } = mesh, i0 = tri[t], i1 = tri[t + 1], i2 = tri[t + 2];
    const hx = parts.half[a], hy = parts.half[a + 1], hz = parts.half[a + 2], dx = x - parts.place[a], dy = y - parts.place[a + 1], dz = z - parts.place[a + 2], lx = R[b] * dx + R[b + 3] * dy + R[b + 6] * dz, ly = R[b + 1] * dx + R[b + 4] * dy + R[b + 7] * dz, lz = R[b + 2] * dx + R[b + 5] * dy + R[b + 8] * dz;
    // where in the triangle: from the areas of its two sides
    const ax = place[i0 * 3] * hx, ay = place[i0 * 3 + 1] * hy, az = place[i0 * 3 + 2] * hz, ux = place[i1 * 3] * hx - ax, uy = place[i1 * 3 + 1] * hy - ay, uz = place[i1 * 3 + 2] * hz - az, vx = place[i2 * 3] * hx - ax, vy = place[i2 * 3 + 1] * hy - ay, vz = place[i2 * 3 + 2] * hz - az, fx = uy * vz - uz * vy, fy = uz * vx - ux * vz, fz = ux * vy - uy * vx, all = 1 / (fx * fx + fy * fy + fz * fz + 1e-18), px = lx - ax, py = ly - ay, pz = lz - az;
    const w1 = Math.max(0, Math.min(1, ((py * vz - pz * vy) * fx + (pz * vx - px * vz) * fy + (px * vy - py * vx) * fz) * all)), w2 = Math.max(0, Math.min(1, ((uy * pz - uz * py) * fx + (uz * px - ux * pz) * fy + (ux * py - uy * px) * fz) * all)), w0 = Math.max(0, 1 - w1 - w2), mixed = (list, n, k) => list[i0 * n + k] * w0 + list[i1 * n + k] * w1 + list[i2 * n + k] * w2;
    // a mesh that is stretched turns its normals the other way
    let nx = (mixed(normal, 3, 0) * size[0]) / hx, ny = (mixed(normal, 3, 1) * size[1]) / hy, nz = (mixed(normal, 3, 2) * size[2]) / hz; let l = 1 / Math.sqrt(nx * nx + ny * ny + nz * nz + 1e-18); nx *= l; ny *= l; nz *= l;
    const world = (o, u, v, w) => { S[o] = R[b] * u + R[b + 1] * v + R[b + 2] * w; S[o + 1] = R[b + 3] * u + R[b + 4] * v + R[b + 5] * w; S[o + 2] = R[b + 6] * u + R[b + 7] * v + R[b + 8] * w; }; world(0, nx, ny, nz); l = Math.sqrt(all); world(3, fx * l, fy * l, fz * l); if (S[0] * S[3] + S[1] * S[4] + S[2] * S[5] > 0.35) { S[3] = S[0]; S[4] = S[1]; S[5] = S[2]; }
    if (parts.flags[item] & BOTH && S[3] * ex + S[4] * ey + S[5] * ez > 0) for (let c = 0; c < 6; c++) S[c] = -S[c]; // the back of a leaf looks back
    const m = parts.material[item], o = m * 5; let red = parts.color[a], green = parts.color[a + 1], blue = parts.color[a + 2], rough = this.flat[o + 3], metal = this.flat[o + 4]; S[14] = parts.alpha[item]; S[15] = parts.shine[item];
    if (picture && uv) {
      const area = Math.abs((uv[i1 * 2] - uv[i0 * 2]) * (uv[i2 * 2 + 1] - uv[i0 * 2 + 1]) - (uv[i2 * 2] - uv[i0 * 2]) * (uv[i1 * 2 + 1] - uv[i0 * 2 + 1])) * picture.w * picture.h, step = foot * Math.sqrt(area * l), u = mixed(uv, 2, 0), v = mixed(uv, 2, 1), cover = readImage(picture, u - Math.floor(u), v - Math.floor(v), step);
      const keep = mesh.hole ? 0 : 1 - cover, whole = 1 - keep, { over } = parts;
      red = red * keep + DIAL[0] * whole * over[a]; green = green * keep + DIAL[1] * whole * over[a + 1]; blue = blue * keep + DIAL[2] * whole * over[a + 2]; if (m < 2) rough = mesh.hole ? 0.9 : 0.62;
    } else if (this.has[m]) {
      const gx = Math.abs(nx), gy = Math.abs(ny), gz = Math.abs(nz), top = gy >= gx && gy >= gz, side = !top && gx >= gz, slant = Math.max(0.12, Math.abs(S[0] * ex + S[1] * ey + S[2] * ez)); this.sample(m, top ? lx : side ? lz : lx, top ? lz : -ly, Math.log2((foot * this.texSize * 0.125) / Math.sqrt(slant) + 1e-9) + 0.25 + (jitter - 0.5) * 0.9); red *= T[0]; green *= T[1]; blue *= T[2]; rough = T[3]; metal = T[6];
    } else { red *= this.flat[o]; green *= this.flat[o + 1]; blue *= this.flat[o + 2]; }
    if (tint) { red *= LINEAR[Math.round(mixed(tint, 4, 0))]; green *= LINEAR[Math.round(mixed(tint, 4, 1))]; blue *= LINEAR[Math.round(mixed(tint, 4, 2))]; }
    if (parts.flags[item] & GLOWS) { S[11] = red ** 2.2 * NEON_POWER; S[12] = green ** 2.2 * NEON_POWER; S[13] = blue ** 2.2 * NEON_POWER; red = green = blue = 0; }
    S[6] = red; S[7] = green; S[8] = blue; S[9] = rough; S[10] = metal;
  }

  landSurface(tri, x, y, z, ex, ey, ez, foot, jitter) {
    const { place, normal, ground, index } = this.world.mesh, o = tri * 3, i0 = index[o], i1 = index[o + 1], i2 = index[o + 2], p = i0 * 3, q = i1 * 3, r = i2 * 3;
    const ax = place[p], ay = place[p + 1], az = place[p + 2], ux = place[q] - ax, uy = place[q + 1] - ay, uz = place[q + 2] - az, vx = place[r] - ax, vy = place[r + 1] - ay, vz = place[r + 2] - az;
    let fx = uy * vz - uz * vy, fy = uz * vx - ux * vz, fz = ux * vy - uy * vx;
    const full = 1 / Math.sqrt(fx * fx + fy * fy + fz * fz + 1e-12); fx *= full; fy *= full; fz *= full;
    // place inside the triangle from the areas of its two sides
    const px = x - ax, py = y - ay, pz = z - az, b1 = ((py * vz - pz * vy) * fx + (pz * vx - px * vz) * fy + (px * vy - py * vx) * fz) * full, b2 = ((uy * pz - uz * py) * fx + (uz * px - ux * pz) * fy + (ux * py - uy * px) * fz) * full;
    const w1 = b1 < 0 ? 0 : b1 > 1 ? 1 : b1, w2 = b2 < 0 ? 0 : b2 > 1 ? 1 : b2, w0 = Math.max(0, 1 - w1 - w2);
    let nx = normal[p] * w0 + normal[q] * w1 + normal[r] * w2, ny = normal[p + 1] * w0 + normal[q + 1] * w1 + normal[r + 1] * w2, nz = normal[p + 2] * w0 + normal[q + 2] * w1 + normal[r + 2] * w2;
    const m0 = ground[i0], m1 = ground[i1], m2 = ground[i2], broken = (BROKEN.has(m0) ? w0 : 0) + (BROKEN.has(m1) ? w1 : 0) + (BROKEN.has(m2) ? w2 : 0);
    if (broken > 0) { const k = broken * 0.8; nx += (fx - nx) * k; ny += (fy - ny) * k; nz += (fz - nz) * k; }
    let l = 1 / Math.sqrt(nx * nx + ny * ny + nz * nz + 1e-12); nx *= l; ny *= l; nz *= l;
    S[3] = nx; S[4] = ny; S[5] = nz;
    // the pattern comes from the side the ground looks to: from above on meadows, from the side on cliffs
    const gx = Math.abs(nx), gy = Math.abs(ny) * 1.25, gz = Math.abs(nz), top = gy >= gx && gy >= gz, sideX = !top && gx >= gz;
    const u = top ? x : sideX ? z : x, v = top ? z : -y, slant = Math.max(0.15, Math.abs(nx * ex + ny * ey + nz * ez)), lod = Math.log2((foot * this.texSize * 0.125) / Math.sqrt(slant) + 1e-9) + 0.25 + (jitter - 0.5) * 0.9;
    // corners with different ground: a soft seam with an uneven edge
    let c0 = w0, c1 = w1, c2 = w2;
    if (m0 !== m1 || m0 !== m2) {
      const wave = this.wave(x * 0.19, z * 0.19 + y * 0.13) - 0.5, fine = this.wave(x * 0.9 + 7, z * 0.9 + y) - 0.5;
      c0 = w0 + hash(m0, 3) * 0.02; c1 = w1; c2 = w2;
      if (m1 === m0) { c0 += c1; c1 = 0; } if (m2 === m0) { c0 += c2; c2 = 0; } if (m2 === m1 && c1 > 0) { c1 += c2; c2 = 0; }
      const push = (wave * 0.7 + fine * 0.5); // the one with the higher number creeps over the other
      const s0 = c0 > 0 ? Math.max(0, c0 + (m0 & 1 ? push : -push) * 0.5 * (c0 < 1 ? 1 : 0)) : 0, s1 = c1 > 0 ? Math.max(0, c1 + (m1 & 1 ? push : -push) * 0.5) : 0, s2 = c2 > 0 ? Math.max(0, c2 + (m2 & 1 ? push : -push) * 0.5) : 0;
      c0 = s0 * s0 * s0; c1 = s1 * s1 * s1; c2 = s2 * s2 * s2; const sum = 1 / (c0 + c1 + c2 + 1e-9); c0 *= sum; c1 *= sum; c2 *= sum;
    } else { c0 = 1; c1 = c2 = 0; }
    let red = 0, green = 0, blue = 0, rough = 0, tu = 0, tv = 0;
    for (let k = 0; k < 3; k++) {
      const c = k === 0 ? c0 : k === 1 ? c1 : c2;
      if (c < 0.004) continue;
      const m = k === 0 ? m0 : k === 1 ? m1 : m2, slot = GROUND_SLOT[m];
      this.sample(slot < 0 ? 1 : slot, u, v, lod);
      red += this.landColor[m * 3] * T[0] * c; green += this.landColor[m * 3 + 1] * T[1] * c; blue += this.landColor[m * 3 + 2] * T[2] * c; rough += T[3] * c; tu += T[4] * c; tv += T[5] * c;
    }
    const tone = 0.86 + this.wave(x * 0.031, z * 0.031) * 0.28; // big soft patches, so that meadows do not look printed
    S[6] = red * tone; S[7] = green * tone; S[8] = blue * tone; S[9] = rough; S[10] = 0;
    if (top) { nx += tu; nz += tv; } else if (sideX) { nz += tu; ny -= tv; } else { nx += tu; ny -= tv; }
    l = 1 / Math.sqrt(nx * nx + ny * ny + nz * nz + 1e-12);
    S[0] = nx * l; S[1] = ny * l; S[2] = nz * l;
  }

  bladeSurface(n, x, y, z) {
    const { place, tone, blades } = this.world.grassNet, p = n * 9, foot = (place[p + 1] + place[p + 4]) / 2, high = Math.max(0, Math.min(1, (y - foot) / Math.max(0.05, place[p + 7] - foot))), t = n * 4, k = (0.5 + high * 0.75) * tone[t + 3];
    S[0] = S[3] = 0; S[1] = S[4] = 1; S[2] = S[5] = 0;
    S[6] = tone[t] * k; S[7] = tone[t + 1] * k; S[8] = tone[t + 2] * k; S[9] = 0.9; S[10] = 0;
    void x; void z; void blades;
  }

  // Smooth random hills from the shared cloud tile, 0 to 1. One step is one hill or so.
  wave(x, y) {
    const { data, n } = this.skyTile, u = x * 8, v = y * 8, i = Math.floor(u), j = Math.floor(v), a = u - i, b = v - j, m = n - 1, p = (j & m) * n, q = ((j + 1) & m) * n, l = i & m, r = (i + 1) & m;
    const t = data[p + l] + (data[p + r] - data[p + l]) * a, s = data[q + l] + (data[q + r] - data[q + l]) * a;
    return t + (s - t) * b;
  }

  // How much of the sun reaches a point, 0 to 1. n: normal of the body, facing: cosine between it and the sun.
  sunAt(x, y, z, nx, ny, nz, facing) {
    const list = this.maps.sun;
    for (let c = 0; c < list.length; c++) {
      const m = list[c], { axes, lo, scale, n, data } = m, X = axes[0], Y = axes[1], Z = axes[2], off = (1.1 + 1.6 * (1 - facing)) / scale, px = x + nx * off, py = y + ny * off, pz = z + nz * off;
      const u = (px * X[0] + py * X[1] + pz * X[2] - lo[0]) * scale - 0.5, v = (px * Y[0] + py * Y[1] + pz * Y[2] - lo[1]) * scale - 0.5, i = Math.floor(u), j = Math.floor(v);
      if (i < 2 || j < 2 || i > n - 4 || j > n - 4) continue;
      const d = px * Z[0] + py * Z[1] + pz * Z[2] + 0.4 / scale, a = u - i, b = v - j, a0 = 1 - a, b0 = 1 - b;
      let o = (j - 1) * n + i - 1, sum = 0;
      sum += ((data[o] <= d ? a0 : 0) + (data[o + 1] <= d ? 1 : 0) + (data[o + 2] <= d ? 1 : 0) + (data[o + 3] <= d ? a : 0)) * b0; o += n;
      sum += (data[o] <= d ? a0 : 0) + (data[o + 1] <= d ? 1 : 0) + (data[o + 2] <= d ? 1 : 0) + (data[o + 3] <= d ? a : 0); o += n;
      sum += (data[o] <= d ? a0 : 0) + (data[o + 1] <= d ? 1 : 0) + (data[o + 2] <= d ? 1 : 0) + (data[o + 3] <= d ? a : 0); o += n;
      sum += ((data[o] <= d ? a0 : 0) + (data[o + 1] <= d ? 1 : 0) + (data[o + 2] <= d ? 1 : 0) + (data[o + 3] <= d ? a : 0)) * b;
      return sum / 9;
    }
    return 1;
  }
  // How much of the sky a point sees, 0 to 1, from depth maps in many directions.
  skyAtPoint(x, y, z, nx, ny, nz) {
    const list = this.maps.sky;
    let sum = 0, all = 0;
    for (let c = 0; c < list.length; c++) {
      const m = list[c], { axes, lo, scale, n, data } = m, X = axes[0], Y = axes[1], Z = axes[2], facing = nx * Z[0] + ny * Z[1] + nz * Z[2] + 0.2;
      if (facing <= 0) continue;
      const w = facing * m.weight, off = 0.9 / scale, px = x + nx * off, py = y + ny * off, pz = z + nz * off, u = (px * X[0] + py * X[1] + pz * X[2] - lo[0]) * scale - 0.5, v = (px * Y[0] + py * Y[1] + pz * Y[2] - lo[1]) * scale - 0.5, i = Math.floor(u), j = Math.floor(v);
      all += w;
      if (i < 0 || j < 0 || i > n - 2 || j > n - 2) { sum += w; continue; }
      const d = px * Z[0] + py * Z[1] + pz * Z[2] + 0.35 / scale, a = u - i, b = v - j, o = j * n + i;
      sum += w * ((data[o] <= d ? (1 - a) * (1 - b) : 0) + (data[o + 1] <= d ? a * (1 - b) : 0) + (data[o + n] <= d ? (1 - a) * b : 0) + (data[o + n + 1] <= d ? a * b : 0));
    }
    return all > 0 ? sum / all : 1;
  }
  lampAt(map, x, y, z) { // 1 lit, 0 in the shadow of something
    const { data, n, p } = map, dx = x - p[0], dy = y - p[1], dz = z - p[2], ax = Math.abs(dx), ay = Math.abs(dy), az = Math.abs(dz), k = ax >= ay && ax >= az ? 0 : ay >= az ? 1 : 2, m = k === 0 ? ax : k === 1 ? ay : az, neg = (k === 0 ? dx : k === 1 ? dy : dz) < 0;
    const q = 1 / Math.max(m, 0.01), a = (k === 0 ? dy : dx) * q, b = (k === 2 ? dy : dz) * q, u = (a * 0.5 + 0.5) * n - 0.5, v = (b * 0.5 + 0.5) * n - 0.5, i = Math.max(0, Math.min(n - 2, Math.floor(u))), j = Math.max(0, Math.min(n - 2, Math.floor(v))), fu = Math.min(1, Math.max(0, u - i)), fv = Math.min(1, Math.max(0, v - j));
    const o = (k * 2 + (neg ? 1 : 0)) * n * n + j * n + i, d = 1 / Math.max(0.02, m - 0.12 - m * 0.02);
    return (data[o] <= d ? (1 - fu) * (1 - fv) : 0) + (data[o + 1] <= d ? fu * (1 - fv) : 0) + (data[o + n] <= d ? (1 - fu) * fv : 0) + (data[o + n + 1] <= d ? fu * fv : 0);
  }

  // Light on the surface S at a point: writes C. sky: part of the sky it sees, corner: darkness of near corners (1 = open), lamps: list of lamp numbers.
  lit(x, y, z, ex, ey, ez, sky, corner, lamps, from, to) {
    const L = this.light, nx = S[0], ny = S[1], nz = S[2], rough = S[9], metal = S[10], red = S[6], green = S[7], blue = S[8], open = sky * corner, dull = 1 - metal;
    const mixed = open < 1 ? open * (2 - open) : 1, o0 = L.ambient[0] + (L.outdoor[0] - L.ambient[0]) * mixed, o1 = L.ambient[1] + (L.outdoor[1] - L.ambient[1]) * mixed, o2 = L.ambient[2] + (L.outdoor[2] - L.ambient[2]) * mixed, shade = corner * (0.55 + 0.45 * sky), up = 0.86 + 0.14 * ny;
    let r = o0 * shade + L.env[0] * open * up, g = o1 * shade + L.env[1] * open * up, b = o2 * shade + L.env[2] * open * up, sr = 0, sg = 0, sb = 0;
    const facing = S[3] * L.dir[0] + S[4] * L.dir[1] + S[5] * L.dir[2], bent = nx * L.dir[0] + ny * L.dir[1] + nz * L.dir[2], a2 = Math.max(0.002, rough ** 4), nv = Math.max(0.05, -(nx * ex + ny * ey + nz * ez));
    if (L.sun[0] + L.sun[1] + L.sun[2] > 0) {
      if (facing > 0 && bent > 0) {
        const lit = L.shadows ? this.sunAt(x, y, z, S[3], S[4], S[5], facing) : 1;
        if (lit > 0) {
          const e = bent * lit * Math.min(1, facing * 8), hx = L.dir[0] - ex, hy = L.dir[1] - ey, hz = L.dir[2] - ez, hl = 1 / Math.sqrt(hx * hx + hy * hy + hz * hz + 1e-9), nh = Math.max(0, (nx * hx + ny * hy + nz * hz) * hl), q = nh * nh * (a2 - 1) + 1, s = Math.min(8, (a2 / (q * q)) * 0.25 / (0.3 + nv)) * e;
          r += L.sun[0] * e; g += L.sun[1] * e; b += L.sun[2] * e; sr += L.sun[0] * s; sg += L.sun[1] * s; sb += L.sun[2] * s;
        }
      } else if (facing < 0) { r -= L.back[0] * facing * open; g -= L.back[1] * facing * open; b -= L.back[2] * facing * open; }
    }
    for (let t = from; t < to; t++) {
      const n = lamps[t], lamp = this.world.lamps[n], dx = lamp.p[0] - x, dy = lamp.p[1] - y, dz = lamp.p[2] - z, d2 = dx * dx + dy * dy + dz * dz;
      if (d2 >= lamp.range * lamp.range) continue;
      const d = Math.sqrt(d2) + 1e-6, q = 1 / d, side = (S[3] * dx + S[4] * dy + S[5] * dz) * q, nl = (nx * dx + ny * dy + nz * dz) * q;
      if (nl <= 0 || side <= 0) continue;
      let k = d / lamp.range, cut = k < 0.7 ? 1 : 1 - (k - 0.7) / 0.3; cut = cut * cut * (3 - 2 * cut);
      if (lamp.kind) { const c = -(dx * lamp.d[0] + dy * lamp.d[1] + dz * lamp.d[2]) * q, s = (c - lamp.cos) / (1 - lamp.cos); if (s <= 0) continue; cut *= lamp.kind === 1 ? s * s : s * Math.sqrt(s); }
      const map = this.maps.lamps[n];
      if (map) { cut *= this.lampAt(map, x, y, z); if (cut <= 0) continue; }
      const e = nl * cut * Math.min(1, side * 8), hx = dx * q - ex, hy = dy * q - ey, hz = dz * q - ez, hl = 1 / Math.sqrt(hx * hx + hy * hy + hz * hz + 1e-9), nh = Math.max(0, (nx * hx + ny * hy + nz * hz) * hl), w = nh * nh * (a2 - 1) + 1, s = Math.min(6, (a2 / (w * w)) * 0.25 / (0.3 + nv)) * e;
      r += lamp.color[0] * e; g += lamp.color[1] * e; b += lamp.color[2] * e; sr += lamp.color[0] * s; sg += lamp.color[1] * s; sb += lamp.color[2] * s;
    }
    // what the surface mirrors: a blurred sky; metal takes its own colour for it
    const fres = 0.04 + 0.96 * (1 - nv) ** 5 * (1 - rough) ** 2, shine = S[15], dot = 2 * (nx * ex + ny * ey + nz * ez), mx = ex - dot * nx, my = ey - dot * ny, mz = ez - dot * nz;
    this.mirrored(mx, my, mz, rough);
    const m0 = K[0] * L.envSpecular * open, m1 = K[1] * L.envSpecular * open, m2 = K[2] * L.envSpecular * open;
    C[0] = (red * r * dull + (fres * dull + red * metal) * (m0 + sr)) * (1 - shine) + shine * m0 + S[11];
    C[1] = (green * g * dull + (fres * dull + green * metal) * (m1 + sg)) * (1 - shine) + shine * m1 + S[12];
    C[2] = (blue * b * dull + (fres * dull + blue * metal) * (m2 + sb)) * (1 - shine) + shine * m2 + S[13];
  }
  mirrored(x, y, z, rough) {
    const L = this.light;
    skyAt(L, x, Math.max(y, 0.02), z, K);
    if (y < 0.05) { const t = Math.min(1, (0.05 - y) * 2.2); for (let c = 0; c < 3; c++) K[c] += (L.mean[c] * 0.42 - K[c]) * t; }
    const t = Math.min(1, rough * 1.5); K[0] += (L.mean[0] - K[0]) * t; K[1] += (L.mean[1] - K[1]) * t; K[2] += (L.mean[2] - K[2]) * t;
  }

  // Haze between the eye and a point: changes C. (ex, ey, ez): direction, d: distance.
  air(ex, ey, ez, d) {
    const L = this.light;
    let f = 0, c = null;
    if (L.density > 0) {
      f = 1 - Math.exp(-L.density * d);
      if (f < 0.002) return;
      c = skyAt(L, ex, Math.max(ey, 0.004), ez, K); // far things fade into the sky that stands behind them
    } else if (L.fog) { f = Math.min(1, Math.max(0, (d - L.fog.near) / (L.fog.far - L.fog.near))); c = L.fog.color; }
    if (!c) return;
    C[0] += (c[0] - C[0]) * f; C[1] += (c[1] - C[1]) * f; C[2] += (c[2] - C[2]) * f;
  }

  // Sky with clouds, stars, sun and moon: writes C.
  skyPoint(x, y, z, plain = false) {
    const L = this.light;
    skyAt(L, x, y, z, K);
    let r = K[0], g = K[1], b = K[2];
    if (L.fog && L.fog.far < 3000) { const t = Math.min(1, 1.15 - Math.max(0, y) * 1.4 * Math.min(1, L.fog.far / 1500 + 0.3)); if (t > 0) { r += (L.fog.color[0] - r) * t; g += (L.fog.color[1] - g) * t; b += (L.fog.color[2] - b) * t; } }
    const haze = L.band > 0 && y > 0 ? Math.exp(-L.band / Math.max(0.004, y)) : 1;
    if (y > 0.005 && !plain) {
      if (L.night > 0.05 && L.disc.stars > 0) {
        const s = 120, i = Math.floor(x * s), j = Math.floor(y * s), k = Math.floor(z * s), h = hash(i, j, k), many = (L.disc.stars / 3000) * 0.012;
        if (h < many) { const px = x * s - i - 0.5, py = y * s - j - 0.5, pz = z * s - k - 0.5, d = px * px + py * py + pz * pz, v = Math.max(0, 1 - d * 9) * L.night * Math.min(1, y * 5) * haze * (0.15 + (h / many) * 0.6); r += v; g += v; b += v * 1.05; }
      }
      const sun = L.sunDir, up = L.disc.shown;
      if (up && sun[1] > -0.1 && L.day > 0) {
        const c = x * sun[0] + y * sun[1] + z * sun[2];
        if (c > 0.8) { const a = Math.acos(Math.min(1, c)) * 57.3, e = a - L.disc.sun / 2, v = (e < 0 ? 9 : Math.exp(-e / 0.7) * 5 + Math.exp(-e / 5) * 0.35) * L.day * haze; r += v; g += v * 0.97; b += v * 0.9; }
      }
      const c = -(x * sun[0] + y * sun[1] + z * sun[2]);
      if (up && L.night > 0.2 && c > 0.98) { const e = Math.acos(Math.min(1, c)) * 57.3 - L.disc.moon / 2; if (e < 0.3) { const t = Math.min(1, (0.3 - e) / 0.3) * L.night * haze, spots = 0.42 + this.wave(x * 1.7 + 5, y * 1.7 + z) * 0.5; r += (spots - r) * t; g += (spots - g) * t; b += (spots * 1.04 - b) * t; } }
      const q = this.cloudAt(x, y, z);
      if (q > 0) { const w = q * haze; r += (CLOUD[0] - r) * w; g += (CLOUD[1] - g) * w; b += (CLOUD[2] - b) * w; }
    }
    C[0] = r; C[1] = g; C[2] = b;
  }
  // Thin fair weather clouds; a Clouds object of the place makes them thicker. Gives the cover, CLOUD the colour.
  cloudAt(x, y, z) {
    const L = this.light, k = 1 / (y + 0.16), u = x * k + 3.1, v = z * k + 7.7, own = L.clouds;
    const big = this.wave(u * 0.55, v * 0.8), warp = this.wave(u * 1.7 + 11, v * 1.7 + 11), a = this.wave(u * 1.9 + warp * 0.9, v * 2.6 + big * 0.7), b = this.wave(u * 5.3 + a * 1.3, v * 6.7 - warp), e = this.wave(u * 14 + b * 1.6, v * 17), d = big * 0.4 + a * 0.32 + b * 0.19 + e * 0.09;
    let c = (d - (own ? 0.74 - own.cover * 0.42 : 0.575)) / (own ? 0.13 : 0.17);
    if (c <= 0) return 0;
    c = Math.min(1, c) ** 1.25 * Math.min(1, y * 6) * (own ? 0.35 + own.density * 0.65 : 0.8);
    const side = this.wave((u + L.sunDir[0] * 0.16) * 1.9 + warp * 0.9, (v + L.sunDir[2] * 0.16) * 2.6 + big * 0.7), light = Math.max(0.45, Math.min(1.15, 0.78 + (a - side) * 0.9 + (b - 0.5) * 0.35 - c * 0.12)), day = L.day, warm = L.dusk;
    CLOUD[0] = (0.5 + warm * 0.18) * light * day + 0.012; CLOUD[1] = (0.55 - warm * 0.08) * light * day + 0.014; CLOUD[2] = (0.58 - warm * 0.06) * light * day + 0.02;
    if (own) for (let i = 0; i < 3; i++) CLOUD[i] *= own.color[i] * 1.15;
    return c;
  }
}
const CLOUD = [0, 0, 0];

// Colour of an image (RGBA, linear in DIAL) at u, v from 0 to 1; step: how many image points fall on one pixel. Gives the opacity.
export function readImage(image, u, v, step) {
  let level = 0;
  while (level < image.levels.length - 1 && step > 1.4) { level++; step /= 2; }
  const { w, h, data } = image.levels[level], x = Math.min(w - 1.001, Math.max(0, u * w - 0.5)), y = Math.min(h - 1.001, Math.max(0, v * h - 0.5)), i = Math.floor(x), j = Math.floor(y), a = x - i, b = y - j, i1 = Math.min(w - 1, i + 1), j1 = Math.min(h - 1, j + 1);
  const p = (j * w + i) * 4, q = (j * w + i1) * 4, r = (j1 * w + i) * 4, s = (j1 * w + i1) * 4, wp = (1 - a) * (1 - b), wq = a * (1 - b), wr = (1 - a) * b, ws = a * b;
  const alpha = (data[p + 3] * wp + data[q + 3] * wq + data[r + 3] * wr + data[s + 3] * ws) / 255;
  for (let c = 0; c < 3; c++) DIAL[c] = data[p + c] * wp + data[q + c] * wq + data[r + c] * wr + data[s + c] * ws;
  return alpha;
}
export { DIAL };
// Image from the painter (shown colours) to linear light with smaller copies.
export function readyImage({ w, h, data }) {
  const out = new Float32Array(w * h * 4), curve = Float32Array.from({ length: 256 }, (_, i) => { const v = i / 255; return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; });
  for (let i = 0; i < data.length; i += 4) { out[i] = curve[data[i]]; out[i + 1] = curve[data[i + 1]]; out[i + 2] = curve[data[i + 2]]; out[i + 3] = data[i + 3]; }
  const levels = [{ w, h, data: out }];
  for (let k = 0; k < 7; k++) {
    const last = levels[levels.length - 1];
    if (last.w < 4 || last.h < 4) break;
    const nw = last.w >> 1, nh = last.h >> 1, next = new Float32Array(nw * nh * 4);
    for (let y = 0; y < nh; y++) for (let x = 0; x < nw; x++) {
      const o = (y * nw + x) * 4, a = (y * 2 * last.w + x * 2) * 4, list = [a, a + 4, a + last.w * 4, a + last.w * 4 + 4];
      let sum = 0; for (const p of list) sum += last.data[p + 3];
      for (let c = 0; c < 3; c++) { let v = 0; for (const p of list) v += last.data[p + c] * (sum > 0 ? last.data[p + 3] / sum : 0.25); next[o + c] = v; }
      next[o + 3] = sum / 4;
    }
    levels.push({ w: nw, h: nh, data: next });
  }
  return { w, h, levels };
}
void NEON;
