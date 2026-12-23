// Finds out which face of which part is in front at every point of a picture, and draws the depth maps for shadows.
// Four points per pixel, each in its own quarter row, so edges come out smooth.
//
// Every point gets a number: 0 sky, 1 + part * 8 + face for a part, MESHED + triangle for a part with a shape from a file (parts.first
// says where its triangles begin), LAND + triangle for terrain, BLADE + number for grass.
import { BOTH, CASTS, CLEAR, FIGURE } from "./world.mjs";
import { sidesFor, solid } from "./solids.mjs";

export const LAND = 0x80000000, BLADE = 0x40000000, MESHED = 0x20000000, POINTS = 4;
export const DOWN = new Float64Array([0.125, 0.375, 0.625, 0.875]), ACROSS = new Float64Array([0.375, 0.875, 0.125, 0.625]);
const NEAR = 0.2;

// One triangle with corners in pixels and z = 1 / depth, nearest wins. Rows y0 (first) to y1 (one after the last).
function fill(depth, ids, W, y0, y1, ax, ay, az, bx, by, bz, cx, cy, cz, id) {
  const area = (bx - ax) * (cy - ay) - (cx - ax) * (by - ay);
  if (area >= -1e-7) return; // turned away, or a line
  const inv = 1 / area, zx = ((bz - az) * (cy - ay) - (cz - az) * (by - ay)) * inv, zy = ((cz - az) * (bx - ax) - (bz - az) * (cx - ax)) * inv, z0 = az - ax * zx - ay * zy;
  let t;
  if (by < ay) { t = ax; ax = bx; bx = t; t = ay; ay = by; by = t; }
  if (cy < ay) { t = ax; ax = cx; cx = t; t = ay; ay = cy; cy = t; }
  if (cy < by) { t = bx; bx = cx; cx = t; t = by; by = cy; cy = t; }
  if (cy <= y0 || ay >= y1) return;
  const long = (cx - ax) / (cy - ay || 1), up = by > ay ? (bx - ax) / (by - ay) : 0, low = cy > by ? (cx - bx) / (cy - by) : 0, left = bx < ax + (by - ay) * long;
  for (let s = 0; s < 4; s++) {
    const down = DOWN[s], across = ACROSS[s];
    let r = Math.ceil(ay - down), end = Math.ceil(cy - down);
    if (r < y0) r = y0;
    if (end > y1) end = y1;
    for (; r < end; r++) {
      const y = r + down, xl = ax + (y - ay) * long, xs = y < by ? ax + (y - ay) * up : bx + (y - by) * low;
      let k = Math.ceil((left ? xs : xl) - across), last = Math.ceil((left ? xl : xs) - across);
      if (k < 0) k = 0;
      if (last > W) last = W;
      if (k >= last) continue;
      let z = z0 + (k + across) * zx + y * zy, i = (r * W + k) * 4 + s;
      for (; k < last; k++, i += 4, z += zx) if (z > depth[i]) { depth[i] = z; ids[i] = id; }
    }
  }
}
// The same for a map with one point per cell and any straight depth; bigger is nearer to the light.
function fillMap(map, W, H, ax, ay, az, bx, by, bz, cx, cy, cz) {
  const area = (bx - ax) * (cy - ay) - (cx - ax) * (by - ay);
  if (area > -1e-9 && area < 1e-9) return;
  const inv = 1 / area, zx = ((bz - az) * (cy - ay) - (cz - az) * (by - ay)) * inv, zy = ((cz - az) * (bx - ax) - (bz - az) * (cx - ax)) * inv, z0 = az - ax * zx - ay * zy;
  let t;
  if (by < ay) { t = ax; ax = bx; bx = t; t = ay; ay = by; by = t; }
  if (cy < ay) { t = ax; ax = cx; cx = t; t = ay; ay = cy; cy = t; }
  if (cy < by) { t = bx; bx = cx; cx = t; t = by; by = cy; cy = t; }
  let r = Math.ceil(ay - 0.5), end = Math.ceil(cy - 0.5);
  if (r < 0) r = 0;
  if (end > H) end = H;
  if (r >= end) return;
  const long = (cx - ax) / (cy - ay || 1), up = by > ay ? (bx - ax) / (by - ay) : 0, low = cy > by ? (cx - bx) / (cy - by) : 0, left = bx < ax + (by - ay) * long;
  for (; r < end; r++) {
    const y = r + 0.5, xl = ax + (y - ay) * long, xs = y < by ? ax + (y - ay) * up : bx + (y - by) * low;
    let k = Math.ceil((left ? xs : xl) - 0.5), last = Math.ceil((left ? xl : xs) - 0.5);
    if (k < 0) k = 0;
    if (last > W) last = W;
    let z = z0 + (k + 0.5) * zx + y * zy, i = r * W + k;
    for (; k < last; k++, i++, z += zx) if (z > map[i]) map[i] = z;
  }
}

// A triangle of leaves: a point counts only where the picture of the mesh is not see-through. Drawn from both sides. hole { w, h, data },
// uv of the three corners in UV. `each` says which points: four a pixel for the picture, one a cell for a map (z straight).
const UV = new Float64Array(6);
function fillHoles(depth, ids, W, y0, y1, ax, ay, az, bx, by, bz, cx, cy, cz, id, hole) {
  const area = (bx - ax) * (cy - ay) - (cx - ax) * (by - ay);
  if (area > -1e-7 && area < 1e-7) return;
  const inv = 1 / area, map = ids === null, points = map ? 1 : 4, x0 = Math.max(0, Math.floor(Math.min(ax, bx, cx))), x1 = Math.min(W - 1, Math.ceil(Math.max(ax, bx, cx))), r0 = Math.max(y0, Math.floor(Math.min(ay, by, cy))), r1 = Math.min(y1 - 1, Math.ceil(Math.max(ay, by, cy)));
  const qa = map ? 1 : az, qb = map ? 1 : bz, qc = map ? 1 : cz, { w, h, data } = hole;
  for (let r = r0; r <= r1; r++) for (let x = x0; x <= x1; x++) for (let s = 0; s < points; s++) {
    const px = x + (map ? 0.5 : ACROSS[s]), py = r + (map ? 0.5 : DOWN[s]), wb = ((px - ax) * (cy - ay) - (cx - ax) * (py - ay)) * inv, wc = ((bx - ax) * (py - ay) - (px - ax) * (by - ay)) * inv, wa = 1 - wb - wc;
    if (wa < 0 || wb < 0 || wc < 0) continue;
    const z = az * wa + bz * wb + cz * wc, i = map ? r * W + x : (r * W + x) * 4 + s;
    if (z <= depth[i]) continue;
    const q = 1 / (qa * wa + qb * wb + qc * wc); let u = (UV[0] * qa * wa + UV[2] * qb * wb + UV[4] * qc * wc) * q, v = (UV[1] * qa * wa + UV[3] * qb * wb + UV[5] * qc * wc) * q;
    u -= Math.floor(u); v -= Math.floor(v);
    if (data[Math.min(h - 1, (v * h) | 0) * w + Math.min(w - 1, (u * w) | 0)] < 110) continue;
    depth[i] = z; if (!map) ids[i] = id;
  }
}
const cornersOf = (uv, A, B, C) => { UV[0] = uv[A * 2]; UV[1] = uv[A * 2 + 1]; UV[2] = uv[B * 2]; UV[3] = uv[B * 2 + 1]; UV[4] = uv[C * 2]; UV[5] = uv[C * 2 + 1]; };

const VX = new Float64Array(65536), VY = new Float64Array(65536), VZ = new Float64Array(65536), CUT = new Float64Array(64), CUT2 = new Float64Array(64);
// Cuts a polygon (x y z in a row) by the plane a x + b y + c z + d >= 0. Gives the new length.
function cut(from, n, to, a, b, c, d) {
  let m = 0;
  for (let i = 0; i < n; i += 3) {
    const j = i + 3 < n ? i + 3 : 0, p = from[i] * a + from[i + 1] * b + from[i + 2] * c + d, q = from[j] * a + from[j + 1] * b + from[j + 2] * c + d;
    if (p >= 0) { to[m++] = from[i]; to[m++] = from[i + 1]; to[m++] = from[i + 2]; }
    if (p >= 0 !== q >= 0) { const t = p / (p - q); to[m++] = from[i] + (from[j] - from[i]) * t; to[m++] = from[i + 1] + (from[j + 1] - from[i + 1]) * t; to[m++] = from[i + 2] + (from[j + 2] - from[i + 2]) * t; }
  }
  return m;
}
// A triangle that runs through the plane just before the eye is cut there first; in a mirror picture also at the water.
function cutFill(depth, ids, cam, y0, y1, a, b, c, id) {
  CUT[0] = VX[a]; CUT[1] = VY[a]; CUT[2] = VZ[a]; CUT[3] = VX[b]; CUT[4] = VY[b]; CUT[5] = VZ[b]; CUT[6] = VX[c]; CUT[7] = VY[c]; CUT[8] = VZ[c];
  let n = cut(CUT, 9, CUT2, 0, 0, 1, -NEAR), list = CUT2;
  if (n >= 9 && cam.plane) { n = cut(CUT2, n, CUT, cam.plane[0], cam.plane[1], cam.plane[2], cam.plane[3]); list = CUT; }
  if (n < 9) return;
  const { k, mx, my, w } = cam;
  for (let i = 0; i < n; i += 3) { const z = 1 / list[i + 2]; list[i] = mx + list[i] * k * z; list[i + 1] = my - list[i + 1] * k * z; list[i + 2] = z; }
  for (let i = 3; i + 5 < n; i += 3) fill(depth, ids, w, y0, y1, list[0], list[1], list[2], list[i], list[i + 1], list[i + 2], list[i + 3], list[i + 4], list[i + 5], id);
}

// Camera as the renderer uses it. eye and look in studs, fov: height of the picture in degrees.
export function camera(eye, look, fov, w, h, mirror = null) {
  let f = [look[0] - eye[0], look[1] - eye[1], look[2] - eye[2]];
  const l = Math.hypot(...f) || 1;
  f = f.map((v) => v / l);
  const up = Math.abs(f[1]) > 0.9995 ? [0, 0, f[1] < 0 ? -1 : 1] : [0, 1, 0]; // straight down: north (-z) is up
  let r = [f[1] * up[2] - f[2] * up[1], f[2] * up[0] - f[0] * up[2], f[0] * up[1] - f[1] * up[0]];
  const rl = Math.hypot(...r) || 1;
  r = r.map((v) => v / rl);
  const u = [r[1] * f[2] - r[2] * f[1], r[2] * f[0] - r[0] * f[2], r[0] * f[1] - r[1] * f[0]];
  const cam = { eye: eye.slice(), r, u, f, k: h / 2 / Math.tan((fov * Math.PI) / 360), mx: w / 2, my: h / 2, w, h, fov, mirror: null, plane: null };
  if (mirror !== null) { // the same picture as seen in a flat lake at height `mirror`: everything turned upside down below it
    cam.mirror = mirror; cam.eye[1] = 2 * mirror - eye[1];
    for (const v of [cam.r, cam.u, cam.f]) v[1] = -v[1];
    cam.u = cam.u.map((v) => -v); // keeps the frame right-handed; whoever reads the picture projects his point with this camera
    cam.plane = [cam.r[1], cam.u[1], cam.f[1], cam.eye[1] - mirror]; // only what is above the water is mirrored
  }
  return cam;
}

// The part that owns a triangle of a mesh: parts.first grows from one to the next, so halving finds it.
export function ownerOf(world, id) {
  const list = world.meshed, t = id - MESHED, { first } = world.parts; let lo = 0, hi = list.length - 1;
  while (lo < hi) { const m = (lo + hi + 1) >> 1; if (first[list[m]] <= t) lo = m; else hi = m - 1; }
  return list[lo];
}

export class Raster {
  constructor(world) { this.world = world; }
  body(kind, sides) { return kind > 5 ? this.world.meshes[kind - 6] : solid(kind, kind > 2 ? sides : 0); }

  // Rows y0 to y1 of the picture. `figure` draws the figure for scale, `clear` only the see-through parts through `emit` instead of the depth buffer.
  draw(cam, depth, ids, y0, y1, options = {}) {
    const { parts, mesh } = this.world, { place, turn, half, shape, flags, alpha } = parts, { eye, r, u, f, k, mx, my, w } = cam;
    const topSlope = (my - y0) / k, lowSlope = (my - y1) / k, side = mx / k, topLen = Math.sqrt(1 + topSlope * topSlope), lowLen = Math.sqrt(1 + lowSlope * lowSlope), sideLen = Math.sqrt(1 + side * side);
    const under = cam.mirror;
    for (let i = 0; i < parts.count; i++) {
      const flag = flags[i];
      if (flag & CLEAR || alpha[i] < 0.02) continue;
      if (flag & FIGURE && !options.figure) continue;
      const a = i * 3, hx = half[a], hy = half[a + 1], hz = half[a + 2], dx = place[a] - eye[0], dy = place[a + 1] - eye[1], dz = place[a + 2] - eye[2], cz = dx * f[0] + dy * f[1] + dz * f[2], size = Math.sqrt(hx * hx + hy * hy + hz * hz);
      if (cz + size < NEAR) continue;
      const cx = dx * r[0] + dy * r[1] + dz * r[2], cy = dx * u[0] + dy * u[1] + dz * u[2];
      if (cy - topSlope * cz > size * topLen || cy - lowSlope * cz < -size * lowLen || cx - side * cz > size * sideLen || cx + side * cz < -size * sideLen) continue;
      const pixels = (size * k) / Math.max(cz, NEAR);
      if (pixels < 0.2) continue;
      if (under !== null && place[a + 1] + size < under) continue;
      const kind = shape[i], body = this.body(kind, sidesFor(kind === 3 ? (Math.max(hy, hz) * k) / Math.max(cz, NEAR) : pixels));
      const b = i * 9, p = body.place, t = body.tri, faces = body.face, n = p.length;
      const xx = turn[b] * hx, xy = turn[b + 3] * hx, xz = turn[b + 6] * hx, yx = turn[b + 1] * hy, yy = turn[b + 4] * hy, yz = turn[b + 7] * hy, zx = turn[b + 2] * hz, zy = turn[b + 5] * hz, zz = turn[b + 8] * hz;
      const m0 = xx * r[0] + xy * r[1] + xz * r[2], m1 = yx * r[0] + yy * r[1] + yz * r[2], m2 = zx * r[0] + zy * r[1] + zz * r[2], m3 = xx * u[0] + xy * u[1] + xz * u[2], m4 = yx * u[0] + yy * u[1] + yz * u[2], m5 = zx * u[0] + zy * u[1] + zz * u[2], m6 = xx * f[0] + xy * f[1] + xz * f[2], m7 = yx * f[0] + yy * f[1] + yz * f[2], m8 = zx * f[0] + zy * f[1] + zz * f[2];
      const near = cz - size <= NEAR || (under !== null && place[a + 1] - size < under), own = kind > 5, code = own ? MESHED + parts.first[i] : 1 + i * 8;
      for (let o = 0, v = 0; o < n; o += 3, v++) {
        const lx = p[o], ly = p[o + 1], lz = p[o + 2], z = cz + lx * m6 + ly * m7 + lz * m8, x = cx + lx * m0 + ly * m1 + lz * m2, y = cy + lx * m3 + ly * m4 + lz * m5;
        if (near) { VX[v] = x; VY[v] = y; VZ[v] = z; } else { const q = 1 / z; VX[v] = mx + x * k * q; VY[v] = my - y * k * q; VZ[v] = q; }
      }
      for (let o = 0, c = 0; o < t.length; o += 3, c++) {
        const A = t[o], B = t[o + 1], C = t[o + 2];
        const id = code + (own ? c : faces[c]);
        if (near) { cutFill(depth, ids, cam, y0, y1, A, B, C, id); if (flag & BOTH && !body.hole) cutFill(depth, ids, cam, y0, y1, A, C, B, id); }
        else if (body.hole) { cornersOf(body.uv, A, B, C); fillHoles(depth, ids, w, y0, y1, VX[A], VY[A], VZ[A], VX[B], VY[B], VZ[B], VX[C], VY[C], VZ[C], id, body.hole); }
        else { fill(depth, ids, w, y0, y1, VX[A], VY[A], VZ[A], VX[B], VY[B], VZ[B], VX[C], VY[C], VZ[C], id); if (flag & BOTH) fill(depth, ids, w, y0, y1, VX[A], VY[A], VZ[A], VX[C], VY[C], VZ[C], VX[B], VY[B], VZ[B], id); }
      }
    }
    if (mesh) this.net(cam, depth, ids, y0, y1, mesh.place, mesh.index, mesh.blocks, LAND);
    if (options.blades) this.net(cam, depth, ids, y0, y1, options.blades.place, null, options.blades.blocks, BLADE);
  }

  // A net of triangles (terrain, grass): places, corners by index or in a row, and blocks that can be skipped as a whole.
  net(cam, depth, ids, y0, y1, place, index, blocks, base) {
    const { eye, r, u, f, k, mx, my, w } = cam, topSlope = (my - y0) / k, lowSlope = (my - y1) / k, side = mx / k, topLen = Math.sqrt(1 + topSlope * topSlope), lowLen = Math.sqrt(1 + lowSlope * lowSlope), sideLen = Math.sqrt(1 + side * side);
    for (const block of blocks) {
      const { lo, hi } = block, size = Math.hypot(hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2]) / 2, dx = (lo[0] + hi[0]) / 2 - eye[0], dy = (lo[1] + hi[1]) / 2 - eye[1], dz = (lo[2] + hi[2]) / 2 - eye[2];
      const cz = dx * f[0] + dy * f[1] + dz * f[2], cx = dx * r[0] + dy * r[1] + dz * r[2], cy = dx * u[0] + dy * u[1] + dz * u[2];
      if (cz + size < NEAR || cy - topSlope * cz > size * topLen || cy - lowSlope * cz < -size * lowLen || cx - side * cz > size * sideLen || cx + side * cz < -size * sideLen) continue;
      if (cam.mirror !== null && hi[1] < cam.mirror) continue;
      const near = cz - size <= NEAR || (cam.mirror !== null && lo[1] < cam.mirror);
      for (let o = block.from, end = block.from + block.count; o < end; o += 3) {
        let out = 0;
        for (let v = 0; v < 3; v++) {
          const p = (index ? index[o + v] : o + v) * 3, x = place[p] - eye[0], y = place[p + 1] - eye[1], z = place[p + 2] - eye[2], q = x * f[0] + y * f[1] + z * f[2], a = x * r[0] + y * r[1] + z * r[2], b = x * u[0] + y * u[1] + z * u[2];
          if (near) { VX[v] = a; VY[v] = b; VZ[v] = q; if (q <= NEAR) out++; } else { const i = 1 / q; VX[v] = mx + a * k * i; VY[v] = my - b * k * i; VZ[v] = i; }
        }
        const id = (base + o / 3) >>> 0;
        if (near) { if (out < 3) cutFill(depth, ids, cam, y0, y1, 0, 1, 2, id); } else fill(depth, ids, w, y0, y1, VX[0], VY[0], VZ[0], VX[1], VY[1], VZ[1], VX[2], VY[2], VZ[2], id);
      }
    }
  }

  // Depth seen from a far light. map: { data, n, axes [x, y, toward the light], lo [x, y], scale (cells per stud), reach }.
  // Everything between the light and the window is drawn, also what stands far outside the picture.
  shadow(map, options = {}) {
    const { parts, mesh } = this.world, { place, turn, half, shape, flags } = parts, { data, n: N, axes: [X, Y, Z], lo, scale } = map;
    data.fill(-1e9);
    const x1 = lo[0] + N / scale, y1 = lo[1] + N / scale;
    for (let i = 0; i < parts.count; i++) {
      if (!(flags[i] & CASTS) || (flags[i] & FIGURE && !options.figure)) continue;
      const a = i * 3, hx = half[a], hy = half[a + 1], hz = half[a + 2], size = Math.sqrt(hx * hx + hy * hy + hz * hz);
      if (size * scale < (options.least ?? 0.4)) continue;
      const cx = place[a] * X[0] + place[a + 1] * X[1] + place[a + 2] * X[2], cy = place[a] * Y[0] + place[a + 1] * Y[1] + place[a + 2] * Y[2];
      if (cx + size < lo[0] || cx - size > x1 || cy + size < lo[1] || cy - size > y1) continue;
      const cz = place[a] * Z[0] + place[a + 1] * Z[1] + place[a + 2] * Z[2], kind = shape[i], body = this.body(kind, Math.min(24, sidesFor(size * scale))), b = i * 9, p = body.place, t = body.tri;
      const xx = turn[b] * hx, xy = turn[b + 3] * hx, xz = turn[b + 6] * hx, yx = turn[b + 1] * hy, yy = turn[b + 4] * hy, yz = turn[b + 7] * hy, zx = turn[b + 2] * hz, zy = turn[b + 5] * hz, zz = turn[b + 8] * hz;
      const m0 = xx * X[0] + xy * X[1] + xz * X[2], m1 = yx * X[0] + yy * X[1] + yz * X[2], m2 = zx * X[0] + zy * X[1] + zz * X[2], m3 = xx * Y[0] + xy * Y[1] + xz * Y[2], m4 = yx * Y[0] + yy * Y[1] + yz * Y[2], m5 = zx * Y[0] + zy * Y[1] + zz * Y[2], m6 = xx * Z[0] + xy * Z[1] + xz * Z[2], m7 = yx * Z[0] + yy * Z[1] + yz * Z[2], m8 = zx * Z[0] + zy * Z[1] + zz * Z[2];
      for (let o = 0, v = 0; o < p.length; o += 3, v++) { const lx = p[o], ly = p[o + 1], lz = p[o + 2]; VX[v] = (cx + lx * m0 + ly * m1 + lz * m2 - lo[0]) * scale; VY[v] = (cy + lx * m3 + ly * m4 + lz * m5 - lo[1]) * scale; VZ[v] = cz + lx * m6 + ly * m7 + lz * m8; }
      for (let o = 0; o < t.length; o += 3) { const A = t[o], B = t[o + 1], C = t[o + 2]; if (body.hole) { cornersOf(body.uv, A, B, C); fillHoles(data, null, N, 0, N, VX[A], VY[A], VZ[A], VX[B], VY[B], VZ[B], VX[C], VY[C], VZ[C], 0, body.hole); } else if (flags[i] & BOTH || (VX[B] - VX[A]) * (VY[C] - VY[A]) - (VX[C] - VX[A]) * (VY[B] - VY[A]) > 0) fillMap(data, N, N, VX[A], VY[A], VZ[A], VX[B], VY[B], VZ[B], VX[C], VY[C], VZ[C]); }
    }
    if (!mesh) return;
    const P = mesh.place, I = mesh.index;
    for (const { lo: a, hi: b, from, count } of mesh.blocks) {
      const size = Math.hypot(b[0] - a[0], b[1] - a[1], b[2] - a[2]) / 2, mxx = (a[0] + b[0]) / 2, myy = (a[1] + b[1]) / 2, mzz = (a[2] + b[2]) / 2, cx = mxx * X[0] + myy * X[1] + mzz * X[2], cy = mxx * Y[0] + myy * Y[1] + mzz * Y[2];
      if (cx + size < lo[0] || cx - size > x1 || cy + size < lo[1] || cy - size > y1) continue;
      for (let o = from; o < from + count; o += 3) {
        for (let v = 0; v < 3; v++) { const p = I[o + v] * 3, x = P[p], y = P[p + 1], z = P[p + 2]; VX[v] = (x * X[0] + y * X[1] + z * X[2] - lo[0]) * scale; VY[v] = (x * Y[0] + y * Y[1] + z * Y[2] - lo[1]) * scale; VZ[v] = x * Z[0] + y * Z[1] + z * Z[2]; }
        fillMap(data, N, N, VX[0], VY[0], VZ[0], VX[1], VY[1], VZ[1], VX[2], VY[2], VZ[2]);
      }
    }
  }

  // Six small pictures around a lamp: 1 / depth of the nearest thing on every side, for its shadow.
  lampShadow(data, N, lamp, options = {}) {
    data.fill(0);
    const { parts, mesh } = this.world, { place, turn, half, shape, flags } = parts, [px, py, pz] = lamp.p, reach = lamp.range, near = 0.15;
    const tri = (ax, ay, az, bx, by, bz, cx, cy, cz) => { // corners seen from the lamp
      for (let s = 0; s < 6; s++) {
        const k = s >> 1, sign = s & 1 ? -1 : 1, az2 = sign * (k === 0 ? ax : k === 1 ? ay : az), bz2 = sign * (k === 0 ? bx : k === 1 ? by : bz), cz2 = sign * (k === 0 ? cx : k === 1 ? cy : cz);
        if (az2 < near && bz2 < near && cz2 < near) continue;
        const u = [k === 0 ? ay : ax, k === 0 ? by : bx, k === 0 ? cy : cx], v = [k === 2 ? ay : az, k === 2 ? by : bz, k === 2 ? cy : cz], z = [az2, bz2, cz2];
        const pts = [];
        for (let i = 0; i < 3; i++) { const j = (i + 1) % 3; if (z[i] > near) pts.push(u[i], v[i], z[i]); if (z[i] > near !== z[j] > near) { const t = (near - z[i]) / (z[j] - z[i]); pts.push(u[i] + (u[j] - u[i]) * t, v[i] + (v[j] - v[i]) * t, near); } }
        for (let i = 0; i < pts.length; i += 3) { const q = 1 / pts[i + 2]; pts[i] = (pts[i] * q * 0.5 + 0.5) * N; pts[i + 1] = (pts[i + 1] * q * 0.5 + 0.5) * N; pts[i + 2] = q; }
        const map = data.subarray(s * N * N, (s + 1) * N * N);
        for (let i = 3; i + 5 < pts.length; i += 3) fillMap(map, N, N, pts[0], pts[1], pts[2], pts[i], pts[i + 1], pts[i + 2], pts[i + 3], pts[i + 4], pts[i + 5]);
      }
    };
    for (let i = 0; i < parts.count; i++) {
      if (!(flags[i] & CASTS) || i === lamp.part || (flags[i] & FIGURE && !options.figure)) continue;
      const a = i * 3, hx = half[a], hy = half[a + 1], hz = half[a + 2], size = Math.sqrt(hx * hx + hy * hy + hz * hz), dx = place[a] - px, dy = place[a + 1] - py, dz = place[a + 2] - pz;
      if (dx * dx + dy * dy + dz * dz > (reach + size) ** 2) continue;
      const body = this.body(shape[i], 10), b = i * 9, p = body.place, t = body.tri;
      for (let o = 0, v = 0; o < p.length; o += 3, v++) { const lx = p[o] * hx, ly = p[o + 1] * hy, lz = p[o + 2] * hz; VX[v] = dx + turn[b] * lx + turn[b + 1] * ly + turn[b + 2] * lz; VY[v] = dy + turn[b + 3] * lx + turn[b + 4] * ly + turn[b + 5] * lz; VZ[v] = dz + turn[b + 6] * lx + turn[b + 7] * ly + turn[b + 8] * lz; }
      // a lamp inside of its own glass or housing would be dark: bodies around the lamp are left out
      if (Math.abs((dx * turn[b] + dy * turn[b + 3] + dz * turn[b + 6]) / hx) < 1 && Math.abs((dx * turn[b + 1] + dy * turn[b + 4] + dz * turn[b + 7]) / hy) < 1 && Math.abs((dx * turn[b + 2] + dy * turn[b + 5] + dz * turn[b + 8]) / hz) < 1) continue;
      for (let o = 0; o < t.length; o += 3) { const A = t[o], B = t[o + 1], C = t[o + 2]; tri(VX[A], VY[A], VZ[A], VX[B], VY[B], VZ[B], VX[C], VY[C], VZ[C]); }
    }
    if (!mesh) return;
    for (const { lo, hi, from, count } of mesh.blocks) {
      if (px + reach < lo[0] || px - reach > hi[0] || py + reach < lo[1] || py - reach > hi[1] || pz + reach < lo[2] || pz - reach > hi[2]) continue;
      for (let o = from; o < from + count; o += 3) {
        const a = mesh.index[o] * 3, b = mesh.index[o + 1] * 3, c = mesh.index[o + 2] * 3, P = mesh.place;
        if (Math.abs(P[a] - px) > reach + 4 || Math.abs(P[a + 2] - pz) > reach + 4 || Math.abs(P[a + 1] - py) > reach + 4) continue;
        tri(P[a] - px, P[a + 1] - py, P[a + 2] - pz, P[b] - px, P[b + 1] - py, P[b + 2] - pz, P[c] - px, P[c + 1] - py, P[c + 2] - pz);
      }
    }
  }
}
export { fill, fillMap };
