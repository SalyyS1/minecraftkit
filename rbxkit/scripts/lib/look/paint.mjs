// The steps from a world to a picture, each cut into small pieces that several threads take one after the other.
// picture.mjs says which step comes when; this file does the work, in the main thread and in the workers alike.
import { MATERIALS, paintMaterial } from "./materials.mjs";
import { curve } from "./light.mjs";
import { BLADE, DOWN, ACROSS, LAND, MESHED, Raster, ownerOf } from "./raster.mjs";
import { C, DIAL, S, Shader, putPattern, readImage } from "./shade.mjs";
import { CLEAR, FIGURE } from "./world.mjs";
import { sidesFor } from "./solids.mjs";

const NEAR = 0.2, TILE = 32;
const jitterOf = (x, y) => { const v = 52.9829189 * ((0.06711056 * x + 0.00583715 * y) % 1); return v - Math.floor(v); };

export class Painter {
  constructor() { this.lists = new Layers(); }
  setWorld(world) { this.world = world; this.raster = new Raster(world); }
  setLook({ store, sky, signs }) { this.shader = new Shader({ world: this.world, store, sky, signs }); this.store = store; }

  // Takes pieces of a step until none is left. counter: shared list with one number, the next piece.
  run(job) {
    const { counter } = this;
    for (let i = Atomics.add(counter, 0, 1); i < job.pieces; i = Atomics.add(counter, 0, 1)) this[job.step](job, i);
  }

  pattern(job, i) { putPattern(job.store, i, paintMaterial(job.store.names[i], job.store.size)); }

  band(job, i) { const h = job.frame.h; return [Math.floor((h * i) / job.pieces), Math.floor((h * (i + 1)) / job.pieces)]; }

  // Which face is in front.
  front(job, i) {
    const { frame } = job, [y0, y1] = this.band(job, i), { w, depth, ids } = frame;
    depth.fill(0, y0 * w * 4, y1 * w * 4); ids.fill(0, y0 * w * 4, y1 * w * 4);
    this.raster.draw(frame.cam, depth, ids, y0, y1, { figure: frame.figure, blades: frame.blades });
  }

  // Depth maps for sun, sky and lamps.
  map(job, i) {
    const m = job.maps[i];
    if (m.kind === "lamp") this.raster.lampShadow(m.data, m.n, this.world.lamps[m.lamp], { figure: job.figure });
    else this.raster.shadow(m, { figure: job.figure, least: m.kind === "sky" ? 0.6 : 0.4 });
  }

  // Shade in corners and the share of the sky each place sees, at half size.
  corners(job, i) {
    const { frame } = job, { w, h, depth, ids, cam, hw, hh, nearZ, corner, open } = frame, y0 = Math.floor((hh * i) / job.pieces), y1 = Math.floor((hh * (i + 1)) / job.pieces), shader = this.shader;
    shader.setLight(job.light); shader.setMaps(job.maps);
    const { r, u, f, k, mx, my, eye } = cam, reach = 2.4, turns = job.samples;
    for (let hy = y0; hy < y1; hy++) for (let hx = 0; hx < hw; hx++) {
      const o = hy * hw + hx, px = Math.min(w - 1, hx * 2 + ((hy & 1) ^ (hx & 1))), py = Math.min(h - 1, hy * 2 + (hx & 1)), q = (py * w + px) * 4, id = ids[q], iz = depth[q];
      nearZ[o] = iz;
      if (id === 0) { corner[o] = 255; open[o] = 255; continue; }
      const z = 1 / iz, vx = ((px + ACROSS[0] - mx) / k) * z, vy = ((my - py - DOWN[0]) / k) * z, x = eye[0] + r[0] * vx + u[0] * vy + f[0] * z, y = eye[1] + r[1] * vx + u[1] * vy + f[1] * z, zz = eye[2] + r[2] * vx + u[2] * vy + f[2] * z;
      this.normalOf(id, x, y, zz);
      const nx = S[3], ny = S[4], nz = S[5];
      open[o] = Math.round(shader.skyAtPoint(x, y, zz, nx, ny, nz) * 255);
      if (id >= BLADE && id < LAND) { corner[o] = 255; continue; }
      // near corners from the depth picture itself: how far do neighbours stand above this surface
      const ax = nx * r[0] + ny * r[1] + nz * r[2], ay = nx * u[0] + ny * u[1] + nz * u[2], az = nx * f[0] + ny * f[1] + nz * f[2], start = jitterOf(hx, hy) * 6.283, size = Math.min(w * 0.12, (reach * k) / z);
      let dark = 0;
      if (size > 1.5) for (let s = 0; s < turns; s++) {
        const a = start + s * 2.39996, l = size * Math.sqrt((s + 0.6) / turns), sx = Math.round(px + Math.cos(a) * l), sy = Math.round(py + Math.sin(a) * l);
        if (sx < 0 || sy < 0 || sx >= w || sy >= h) continue;
        const siz = depth[(sy * w + sx) * 4];
        if (siz === 0) continue;
        const sz = 1 / siz, dx = ((sx + 0.375 - mx) / k) * sz - vx, dy = ((my - sy - 0.125) / k) * sz - vy, dz = sz - z, d2 = dx * dx + dy * dy + dz * dz, up = dx * ax + dy * ay + dz * az;
        if (d2 < reach * reach * 2) dark += Math.max(0, up - 0.03 - z * 0.0012) / (d2 + 0.12) * Math.max(0, 1 - d2 / (reach * reach * 2));
      }
      corner[o] = Math.max(0, 255 - Math.min(200, (dark / turns) * 1.15 * 255));
    }
  }
  // Blur along both ways that stops at edges.
  soften(job, i) {
    const { hw, hh, nearZ, corner, open, corner2, open2 } = job.frame, y0 = Math.floor((hh * i) / job.pieces), y1 = Math.floor((hh * (i + 1)) / job.pieces);
    for (let y = y0; y < y1; y++) for (let x = 0; x < hw; x++) {
      const o = y * hw + x, z = nearZ[o];
      if (z === 0) { corner2[o] = 255; open2[o] = 255; continue; }
      let a = 0, b = 0, sum = 0;
      for (let dy = -2; dy <= 2; dy++) { const yy = y + dy; if (yy < 0 || yy >= hh) continue; for (let dx = -2; dx <= 2; dx++) { const xx = x + dx; if (xx < 0 || xx >= hw) continue; const p = yy * hw + xx, e = Math.abs(nearZ[p] - z) / z; if (e > 0.06) continue; const t = 1 - e * 12; a += corner[p] * t; b += open[p] * t; sum += t; } }
      corner2[o] = a / sum; open2[o] = b / sum;
    }
  }
  normalOf(id, x, y, z) { // only the normal of the body, quick
    const { world } = this;
    if (id >= LAND) { const m = world.mesh, o = (id - LAND) * 3, a = m.index[o] * 3, b = m.index[o + 1] * 3, c = m.index[o + 2] * 3, N = m.normal, nx = N[a] + N[b] + N[c], ny = N[a + 1] + N[b + 1] + N[c + 1], nz = N[a + 2] + N[b + 2] + N[c + 2], l = 1 / Math.sqrt(nx * nx + ny * ny + nz * nz + 1e-12); S[3] = nx * l; S[4] = ny * l; S[5] = nz * l; return; }
    if (id >= BLADE) { S[3] = 0; S[4] = 1; S[5] = 0; return; }
    this.shader.surface(id, x, y, z, 0, -1, 0, 100, 0.5);
  }

  // Colour of everything that is not see-through, and of the sky.
  light(job, i) {
    const { frame, light } = job, [y0, y1] = this.band(job, i), { w, depth, ids, cam, color, main, dist, hw, hh, nearZ, corner2, open2 } = frame, shader = this.shader, half = Boolean(hw);
    shader.setLight(light); shader.setMaps(job.maps);
    const { r, u, f, k, mx, my, eye } = cam, { lamps, start } = frame.tiles, across = Math.ceil(w / TILE), seen = new Float64Array(4), group = new Float64Array(4), size = new Int32Array(4);
    for (let y = y0; y < y1; y++) for (let x = 0; x < w; x++) {
      const p = y * w + x, q = p * 4;
      let n = 0;
      // points of one pixel that show the same thing are painted once
      for (let s = 0; s < 4; s++) {
        const id = ids[q + s];
        let g = 0;
        for (; g < n; g++) { const other = seen[g]; if (other === id || (id >= BLADE && other >= BLADE && id >= LAND === other >= LAND && Math.abs(depth[q + s] - depth[q + group[g]]) < depth[q + s] * 0.05) || (id >= MESHED && id < BLADE && other >= MESHED && other < BLADE && Math.abs(depth[q + s] - depth[q + group[g]]) < depth[q + s] * 0.02 && ownerOf(this.world, id) === ownerOf(this.world, other))) break; }
        if (g === n) { seen[n] = id; group[n] = s; size[n] = 0; n++; }
        size[g]++;
      }
      let red = 0, green = 0, blue = 0, nearest = 0;
      const jitter = jitterOf(x, y), t = Math.floor(y / TILE) * across + Math.floor(x / TILE);
      main[p] = seen[0];
      for (let g = 0; g < n; g++) {
        const id = seen[g], many = size[g] / 4;
        let sx = 0, sy = 0, iz = 0, c = 0;
        if (n === 1) { sx = 0.5; sy = 0.5; for (let s = 0; s < 4; s++) iz += depth[q + s]; iz /= 4; }
        else { for (let s = 0; s < 4; s++) if (ids[q + s] === id || (g === 0 && s === group[0])) { sx += ACROSS[s]; sy += DOWN[s]; iz += depth[q + s]; c++; } if (!c) { sx = ACROSS[group[g]]; sy = DOWN[group[g]]; iz = depth[q + group[g]]; c = 1; } sx /= c; sy /= c; iz /= c; }
        const vx = (x + sx - mx) / k, vy = (my - y - sy) / k;
        let ex = r[0] * vx + u[0] * vy + f[0], ey = r[1] * vx + u[1] * vy + f[1], ez = r[2] * vx + u[2] * vy + f[2];
        const l = Math.sqrt(ex * ex + ey * ey + ez * ez); ex /= l; ey /= l; ez /= l;
        if (id === 0) shader.skyPoint(ex, ey, ez);
        else {
          const d = l / iz, px = eye[0] + ex * d, py = eye[1] + ey * d, pz = eye[2] + ez * d;
          if (iz > nearest) nearest = iz;
          shader.surface(id, px, py, pz, ex, ey, ez, d / k, jitter);
          let sky = 1, dark = 1;
          if (half) { // from the half size picture, only from neighbours at the same depth
            const hx = (x - 0.5) / 2, hy = (y - 0.5) / 2, i0 = Math.max(0, Math.min(hw - 2, Math.floor(hx))), j0 = Math.max(0, Math.min(hh - 2, Math.floor(hy)));
            let a = 0, b = 0, sum = 0;
            for (let c2 = 0; c2 < 4; c2++) { const o = (j0 + (c2 >> 1)) * hw + i0 + (c2 & 1), e = Math.abs(nearZ[o] - iz) / iz, wt = 1 / (0.002 + e * e * 40); a += corner2[o] * wt; b += open2[o] * wt; sum += wt; }
            dark = a / sum / 255; sky = b / sum / 255;
          } else sky = 1;
          shader.lit(px, py, pz, ex, ey, ez, sky, dark, lamps, start[t], start[t + 1]);
          shader.air(ex, ey, ez, d);
        }
        red += C[0] * many; green += C[1] * many; blue += C[2] * many;
      }
      color[p * 3] = red; color[p * 3 + 1] = green; color[p * 3 + 2] = blue; dist[p] = nearest;
    }
  }

  // Glass, water, smoke, beams and floating signs over the finished picture, far things first.
  layers(job, i) {
    const { frame, light } = job, [y0, y1] = this.band(job, i), { w, cam, color, over, depth, main } = frame, L = this.lists, shader = this.shader;
    shader.setLight(light); shader.setMaps(job.maps);
    over.set(color.subarray(y0 * w * 3, y1 * w * 3), y0 * w * 3);
    L.begin(w, y0, y1, depth);
    this.clearParts(cam, L, frame.figure);
    if (job.water) for (let n = 0; n < job.water.length; n++) this.waterPiece(cam, L, job.water[n], n);
    for (let n = 0; n < job.sprites.length; n++) this.billboard(cam, L, job.sprites[n], 3, n);
    for (let n = 0; n < job.boards.length; n++) this.billboard(cam, L, job.boards[n], 4, n);
    for (let n = 0; n < job.strips.length; n++) { const s = job.strips[n]; L.triangle(cam, s.a, s.b, s.c, 5, n); L.triangle(cam, s.a, s.c, s.d, 5, n); }
    const { r, u, f, k, mx, my, eye } = cam, order = [], { lamps, start } = frame.tiles, across = Math.ceil(w / TILE);
    for (let y = y0; y < y1; y++) for (let x = 0; x < w; x++) {
      let head = L.head[(y - y0) * w + x];
      if (head < 0) continue;
      order.length = 0;
      for (; head >= 0; head = L.next[head]) order.push(head);
      if (order.length > 1) order.sort((a, b) => L.z[a] - L.z[b]);
      const p = (y * w + x) * 3, vx = (x + 0.5 - mx) / k, vy = (my - y - 0.5) / k;
      let ex = r[0] * vx + u[0] * vy + f[0], ey = r[1] * vx + u[1] * vy + f[1], ez = r[2] * vx + u[2] * vy + f[2];
      const l = Math.sqrt(ex * ex + ey * ey + ez * ez); ex /= l; ey /= l; ez /= l;
      const t = Math.floor(y / TILE) * across + Math.floor(x / TILE), jitter = jitterOf(x, y);
      let red = over[p], green = over[p + 1], blue = over[p + 2];
      for (const o of order) {
        const kind = L.kind[o], n = L.index[o], iz = L.z[o], d = l / iz, px = eye[0] + ex * d, py = eye[1] + ey * d, pz = eye[2] + ez * d, cover = ((L.mask[o] & 1) + ((L.mask[o] >> 1) & 1) + ((L.mask[o] >> 2) & 1) + (L.mask[o] >> 3)) / 4;
        C[3] = 0;
        let add = 0;
        if (kind === 1) {
          shader.surface(n + 1, px, py, pz, ex, ey, ez, d / k, jitter);
          const a = S[14];
          if (a <= 0.004) continue;
          shader.lit(px, py, pz, ex, ey, ez, shader.skyAtPoint(px, py, pz, S[3], S[4], S[5]), 1, lamps, start[t], start[t + 1]);
          // a clear pane still mirrors the sky at a flat angle
          const nv = Math.abs(S[0] * ex + S[1] * ey + S[2] * ez), rim = (0.04 + 0.5 * (1 - nv) ** 4) * (1 - S[9]);
          shader.air(ex, ey, ez, d); C[3] = Math.min(1, a + rim * (a > 0.02 ? 1 : 0));
        } else if (kind === 2) this.water(job, frame, x, y, px, py, pz, ex, ey, ez, d, red, green, blue);
        else if (kind === 3) { add = this.sprite(job, job.sprites[n], px, py, pz, ex, ey, ez, d, l / Math.max(1e-6, frame.dist[y * w + x] || 1e-6)); }
        else if (kind === 4) this.board(job, job.boards[n], cam, px, py, pz, ex, ey, ez, d);
        else add = this.strip(job, job.strips[n], px, py, pz, ex, ey, ez, d);
        const a = C[3] * cover;
        if (a <= 0) continue;
        const keep = 1 - a * (1 - add);
        red = red * keep + C[0] * a; green = green * keep + C[1] * a; blue = blue * keep + C[2] * a;
        if (kind === 2 && cover > 0.5) main[y * w + x] = 0xffffffff;
      }
      over[p] = red; over[p + 1] = green; over[p + 2] = blue;
    }
  }
  clearParts(cam, L, figure) {
    const { place, turn, half, shape, flags, alpha, count, first } = this.world.parts, { eye, r, u, f, k } = cam, side = cam.mx / k, tall = cam.my / k, sideLen = Math.sqrt(1 + side * side), tallLen = Math.sqrt(1 + tall * tall), P = [[0, 0, 0], [0, 0, 0], [0, 0, 0]];
    for (let i = 0; i < count; i++) {
      if (!(flags[i] & CLEAR) || (flags[i] & FIGURE && !figure)) continue;
      const a = i * 3, hx = half[a], hy = half[a + 1], hz = half[a + 2], dx = place[a] - eye[0], dy = place[a + 1] - eye[1], dz = place[a + 2] - eye[2], cz = dx * f[0] + dy * f[1] + dz * f[2], size = Math.sqrt(hx * hx + hy * hy + hz * hz), cx = dx * r[0] + dy * r[1] + dz * r[2], cy = dx * u[0] + dy * u[1] + dz * u[2];
      if (cz + size < NEAR || Math.abs(cx) - side * cz > size * sideLen || Math.abs(cy) - tall * cz > size * tallLen) continue;
      const kind = shape[i], body = this.raster.body(kind, sidesFor((size * k) / Math.max(NEAR, cz))), b = i * 9, p = body.place, t = body.tri;
      for (let o = 0, c = 0; o < t.length; o += 3, c++) {
        if (alpha[i] < 0.02 && (kind > 5 || !this.signed(i, body.face[c]))) continue;
        for (let v = 0; v < 3; v++) { const q = t[o + v] * 3, x = p[q] * hx, y = p[q + 1] * hy, z = p[q + 2] * hz; P[v][0] = place[a] + turn[b] * x + turn[b + 1] * y + turn[b + 2] * z; P[v][1] = place[a + 1] + turn[b + 3] * x + turn[b + 4] * y + turn[b + 5] * z; P[v][2] = place[a + 2] + turn[b + 6] * x + turn[b + 7] * y + turn[b + 8] * z; }
        L.triangle(cam, P[0], P[1], P[2], 1, kind > 5 ? MESHED + first[i] + c - 1 : i * 8 + body.face[c], true);
      }
    }
  }
  signed(i, face) { for (let s = this.world.parts.sign[i]; s >= 0; s = this.world.signs[s].next) if (this.world.signs[s].face === face) return true; return false; }
  waterPiece(cam, L, q, n) {
    if (cam.eye[1] < q.y) return;
    // big pieces are cut into fields so that the numbers stay exact far away
    const a = [q.x0, q.y, q.z0], b = [q.x0, q.y, q.z1], c = [q.x1, q.y, q.z1], d = [q.x1, q.y, q.z0];
    L.triangle(cam, a, b, c, 2, n); L.triangle(cam, a, c, d, 2, n);
  }
  billboard(cam, L, s, kind, n) {
    const { r, u } = cam, w = s.w / 2, h = s.h / 2, p = s.p, at = (x, y) => [p[0] + r[0] * x + u[0] * y, p[1] + r[1] * x + u[1] * y, p[2] + r[2] * x + u[2] * y], a = at(-w, -h), b = at(w, -h), c = at(w, h), d = at(-w, h);
    L.triangle(cam, a, b, c, kind, n, false, s.top); L.triangle(cam, a, c, d, kind, n, false, s.top);
  }

  // Water: waves bend what is mirrored and what lies below; deep water takes the colour of the water, the shore stays clear.
  water(job, frame, x, y, px, py, pz, ex, ey, ez, d, red, green, blue) {
    const { light: L, sea } = job, shader = this.shader, { w, h, dist, color, cam } = frame, l = d * (cam.f[0] * ex + cam.f[1] * ey + cam.f[2] * ez);
    const calm = 1 / (1 + (d / cam.k) * 5), t = job.moment * sea.speed * 0.05, a = shader.wave(px * 0.021 + t * 0.011, pz * 0.03 - t * 0.008), b = shader.wave(px * 0.06 - t * 0.02, pz * 0.047 + t * 0.012), c = shader.wave(px * 0.021 + 0.02 + t * 0.011, pz * 0.03 - t * 0.008), e = shader.wave(px * 0.06 - t * 0.02, pz * 0.047 + 0.02 + t * 0.012);
    const fa = shader.wave(px * 0.21 + t * 0.03, pz * 0.17), fb = shader.wave(px * 0.21 + 0.02 + t * 0.03, pz * 0.17), fc = shader.wave(px * 0.21 + t * 0.03, pz * 0.17 + 0.02), power = 0.35 + Math.min(1, sea.wave) * 2.6;
    let nx = ((a - c) * 1.5 + (fa - fb) * 0.8 * calm) * power * (0.35 + calm), nz = ((b - e) * 1.5 + (fa - fc) * 0.8 * calm) * power * (0.35 + calm), ny = 1;
    const nl = 1 / Math.sqrt(nx * nx + nz * nz + 1); nx *= nl; ny *= nl; nz *= nl;
    // what lies below, a little moved by the waves
    const deep0 = dist[y * w + x] > 0 ? 1 / dist[y * w + x] : 1e5, push = Math.min(1, Math.max(0, deep0 - l) * 0.35) * (cam.k / Math.max(4, d)) * 0.8, qx = Math.max(0, Math.min(w - 1, Math.round(x + nx * push))), qy = Math.max(0, Math.min(h - 1, Math.round(y + nz * push))), o = qy * w + qx;
    let deep = dist[o] > 0 ? 1 / dist[o] : 1e5;
    if (deep > l) { red = color[o * 3]; green = color[o * 3 + 1]; blue = color[o * 3 + 2]; } else deep = deep0;
    const way = Math.max(0, deep - l) * (d / l), thick = (1.02 - sea.t) * 0.16, tr = Math.exp(-way * thick * 1.9), tg = Math.exp(-way * thick * 0.95), tb = Math.exp(-way * thick * 0.8);
    const lit = L.shadows && L.dir[1] > 0 ? shader.sunAt(px, py, pz, 0, 1, 0, L.dir[1]) : 1, glow = 0.42 * L.dir[1] * (0.35 + 0.65 * lit), wr = sea.color[0] * (L.outdoor[0] + L.env[0] + L.sun[0] * glow), wg = sea.color[1] * (L.outdoor[1] + L.env[1] + L.sun[1] * glow), wb = sea.color[2] * (L.outdoor[2] + L.env[2] + L.sun[2] * glow);
    let r = red * tr + wr * (1 - tr), g = green * tg + wg * (1 - tg), v = blue * tb + wb * (1 - tb);
    const nv = Math.max(0.02, -(nx * ex + ny * ey + nz * ez)), fres = Math.min(1, (0.03 + 0.97 * (1 - nv) ** 4.2) * (0.45 + sea.reflect * 0.6));
    // the mirror picture was drawn with the eye under the water; the same camera tells where this point lies in it
    const m = job.mirror;
    let mr, mg, mb;
    if (m) {
      const M = m.cam, dx = px + nx * 5 - M.eye[0], dy = py - M.eye[1], dz = pz + nz * 5 - M.eye[2], z = Math.max(0.1, dx * M.f[0] + dy * M.f[1] + dz * M.f[2]), u = M.mx + ((dx * M.r[0] + dy * M.r[1] + dz * M.r[2]) / z) * M.k, q = M.my - ((dx * M.u[0] + dy * M.u[1] + dz * M.u[2]) / z) * M.k;
      const i = Math.max(0, Math.min(m.w - 2, Math.floor(u - 0.5))), j = Math.max(0, Math.min(m.h - 2, Math.floor(q - 0.5))), fu = Math.max(0, Math.min(1, u - 0.5 - i)), fv = Math.max(0, Math.min(1, q - 0.5 - j)), s = (j * m.w + i) * 3, s2 = s + m.w * 3, c0 = (1 - fu) * (1 - fv), c1 = fu * (1 - fv), c2 = (1 - fu) * fv, c3 = fu * fv, K = m.color;
      mr = K[s] * c0 + K[s + 3] * c1 + K[s2] * c2 + K[s2 + 3] * c3; mg = K[s + 1] * c0 + K[s + 4] * c1 + K[s2 + 1] * c2 + K[s2 + 4] * c3; mb = K[s + 2] * c0 + K[s + 5] * c1 + K[s2 + 2] * c2 + K[s2 + 5] * c3;
      mr = Math.min(mr, 3); mg = Math.min(mg, 3); mb = Math.min(mb, 3);
    } else { const dot = 2 * (nx * ex + ny * ey + nz * ez); shader.skyPoint(ex - dot * nx, Math.abs(ey - dot * ny), ez - dot * nz, true); mr = C[0]; mg = C[1]; mb = C[2]; }
    r += (mr - r) * fres; g += (mg - g) * fres; v += (mb - v) * fres;
    // sun on the waves
    if (lit > 0 && L.dir[1] > 0) { const hx = L.dir[0] - ex, hy = L.dir[1] - ey, hz = L.dir[2] - ez, hl = 1 / Math.sqrt(hx * hx + hy * hy + hz * hz), nh = Math.max(0, (nx * hx * 1.0 + ny * hy + nz * hz) * hl), s = (nh ** 260 * 1.4 + nh ** 60 * 0.12) * lit * (0.3 + sea.reflect); r += L.sun[0] * s; g += L.sun[1] * s; v += L.sun[2] * s; }
    // a light, uneven seam where the water gets thin
    const under = way * -ey, seam = under < 0.9 ? Math.max(0, 1 - under / (0.35 + fa * 0.9)) * 0.42 : 0;
    if (seam > 0) { const k = (L.outdoor[1] + L.env[1] * 0.8 + L.sun[1] * L.dir[1] * lit) * 0.85; r += (k - r) * seam; g += (k * 1.02 - g) * seam; v += (k * 1.03 - v) * seam; }
    C[0] = r; C[1] = g; C[2] = v; shader.air(ex, ey, ez, d); C[3] = 1;
  }

  // One soft picture of a particle; returns how much of it is added instead of laid over (LightEmission).
  sprite(job, s, px, py, pz, ex, ey, ez, d, behind) {
    const { cam } = job.frame, dx = px - s.p[0], dy = py - s.p[1], dz = pz - s.p[2], size = s.w / 2;
    let u = (dx * cam.r[0] + dy * cam.r[1] + dz * cam.r[2]) / size, v = (dx * cam.u[0] + dy * cam.u[1] + dz * cam.u[2]) / size;
    if (s.turn) { const c = Math.cos(s.turn), q = Math.sin(s.turn), t = u * c - v * q; v = u * q + v * c; u = t; }
    const rr = Math.sqrt(u * u + v * v);
    let a;
    if (s.kind === 2) a = Math.max(0, 1 - rr) * (Math.max(0, 1 - Math.abs(u * v) * 26) * 0.9 + Math.max(0, 1 - rr * 3.2)); // four rays
    else if (s.kind === 1) a = Math.max(0, 1 - rr) ** 1.2 * (0.45 + this.shader.wave(u * 0.21 + s.turn * 0.4, v * 0.21 + s.p[1] * 0.02) * 1.0);
    else if (s.kind === 3) { const t = Math.max(0, 1 - Math.sqrt((u * (1.3 + v * 0.7)) ** 2 + v * v * 0.8)); a = Math.min(1, t * 1.8); }
    else if (s.kind === 4) a = Math.max(0, 1 - Math.abs(rr - 0.8) / 0.16);
    else if (s.kind === 5) a = Math.max(0, 1 - Math.sqrt((u * 5) ** 2 + v * v)) * 1.4;
    else a = Math.max(0, 1 - rr) ** 1.6;
    a = Math.min(1, a) * s.a * Math.min(1, Math.max(0, (behind - d) / (size * 0.6 + 0.05)));
    if (a <= 0.002) return 0;
    const L = job.light, lit = s.lit * (1 - s.glow), k = 1 - lit, day = 0.5;
    C[0] = s.rgb[0] * (k * 1.2 + lit * (L.outdoor[0] + L.env[0] + L.sun[0] * day)); C[1] = s.rgb[1] * (k * 1.2 + lit * (L.outdoor[1] + L.env[1] + L.sun[1] * day)); C[2] = s.rgb[2] * (k * 1.2 + lit * (L.outdoor[2] + L.env[2] + L.sun[2] * day));
    this.shader.air(ex, ey, ez, d); C[3] = a;
    return s.glow;
  }
  board(job, s, cam, px, py, pz, ex, ey, ez, d) {
    const dx = px - s.p[0], dy = py - s.p[1], dz = pz - s.p[2], u = (dx * cam.r[0] + dy * cam.r[1] + dz * cam.r[2]) / s.w + 0.5, v = 0.5 - (dx * cam.u[0] + dy * cam.u[1] + dz * cam.u[2]) / s.h, a = readImage(s.image, u, v, ((d / cam.k) * s.image.w) / s.w);
    if (a <= 0) return;
    const L = job.light, k = s.glow, m = (c) => k * 0.95 + (1 - k) * (L.outdoor[c] + L.env[c] + L.sun[c] * 0.5);
    C[0] = DIAL[0] * m(0); C[1] = DIAL[1] * m(1); C[2] = DIAL[2] * m(2); if (!s.top) this.shader.air(ex, ey, ez, d); C[3] = a;
  }
  strip(job, s, px, py, pz, ex, ey, ez, d) {
    const along = Math.max(0, Math.min(1, ((px - s.p[0]) * s.t[0] + (py - s.p[1]) * s.t[1] + (pz - s.p[2]) * s.t[2]) / s.len)), cx = s.p[0] + s.t[0] * along * s.len, cy = s.p[1] + s.t[1] * along * s.len, cz = s.p[2] + s.t[2] * along * s.len, off = Math.hypot(px - cx, py - cy, pz - cz) / Math.max(0.01, s.w0 + (s.w1 - s.w0) * along) * 2;
    const a = (s.a0 + (s.a1 - s.a0) * along) * Math.max(0, 1 - off * off);
    for (let c = 0; c < 3; c++) C[c] = (s.c0[c] + (s.c1[c] - s.c0[c]) * along) * (0.8 + s.glow);
    this.shader.air(ex, ey, ez, d); C[3] = Math.min(1, a);
    return s.glow;
  }

  // From light to screen: glow, exposure, curve, colour correction, and a little noise against bands in the sky.
  finish(job, i) {
    const { frame, light: L, glow } = job, [y0, y1] = this.band(job, i), { w, h, over, out } = frame, look = L.colors, table = shownTable();
    for (let y = y0; y < y1; y++) for (let x = 0; x < w; x++) {
      const p = (y * w + x) * 3;
      let r = over[p] * L.exposure, g = over[p + 1] * L.exposure, b = over[p + 2] * L.exposure;
      if (glow) {
        const u = ((x + 0.5) / w) * glow.w - 0.5, v = ((y + 0.5) / h) * glow.h - 0.5, i0 = Math.max(0, Math.min(glow.w - 2, Math.floor(u))), j0 = Math.max(0, Math.min(glow.h - 2, Math.floor(v))), fu = Math.max(0, Math.min(1, u - i0)), fv = Math.max(0, Math.min(1, v - j0)), o = (j0 * glow.w + i0) * 3, o2 = o + glow.w * 3, c0 = (1 - fu) * (1 - fv), c1 = fu * (1 - fv), c2 = (1 - fu) * fv, c3 = fu * fv, G = glow.data;
        r += G[o] * c0 + G[o + 3] * c1 + G[o2] * c2 + G[o2 + 3] * c3; g += G[o + 1] * c0 + G[o + 4] * c1 + G[o2 + 1] * c2 + G[o2 + 4] * c3; b += G[o + 2] * c0 + G[o + 5] * c1 + G[o2 + 2] * c2 + G[o2 + 5] * c3;
      }
      if (L.retro) { r = (r / (r + 0.75)) * 1.35; g = (g / (g + 0.72)) * 1.35; b = (b / (b + 0.72)) * 1.35; if (r > 1) r = 1; if (g > 1) g = 1; if (b > 1) b = 1; } else { r = curve(r); g = curve(g); b = curve(b); }
      r = table[(r * 4095 + 0.5) | 0]; g = table[(g * 4095 + 0.5) | 0]; b = table[(b * 4095 + 0.5) | 0];
      for (let c = 0; c < look.length; c++) {
        const { brightness, contrast, saturation, tint } = look[c], grey = 0.2126 * r + 0.7152 * g + 0.0722 * b, s = 1 + saturation, k = 1 + contrast;
        r = ((grey + (r - grey) * s - 0.5) * k + 0.5 + brightness) * tint[0]; g = ((grey + (g - grey) * s - 0.5) * k + 0.5 + brightness) * tint[1]; b = ((grey + (b - grey) * s - 0.5) * k + 0.5 + brightness) * tint[2];
      }
      const n = jitterOf(x, y) - 0.5;
      out[p] = Math.max(0, Math.min(255, r * 255 + 0.5 + n)); out[p + 1] = Math.max(0, Math.min(255, g * 255 + 0.5 + n)); out[p + 2] = Math.max(0, Math.min(255, b * 255 + 0.5 + n));
    }
  }
}
let shown = null;
const shownTable = () => (shown ??= Float32Array.from({ length: 4097 }, (_, i) => { const v = i / 4095; return v <= 0.0031308 ? v * 12.92 : 1.055 * v ** (1 / 2.4) - 0.055; }));

// See-through things at every pixel of a band, as chains. Four points per pixel tell how much of the pixel is covered.
class Layers {
  constructor() { this.room = 1 << 16; this.next = new Int32Array(this.room); this.z = new Float32Array(this.room); this.kind = new Uint8Array(this.room); this.mask = new Uint8Array(this.room); this.index = new Int32Array(this.room); this.head = new Int32Array(0); this.poly = new Float64Array(64); this.poly2 = new Float64Array(64); }
  begin(w, y0, y1, depth) { const n = w * (y1 - y0); if (this.head.length < n) this.head = new Int32Array(n); this.head.fill(-1, 0, n); this.count = 0; this.w = w; this.y0 = y0; this.y1 = y1; this.depth = depth; }
  grow() { for (const key of ["next", "z", "kind", "mask", "index"]) { const old = this[key]; this[key] = new old.constructor(this.room * 2); this[key].set(old); } this.room *= 2; }
  triangle(cam, a, b, c, kind, index, oneSide = false, top = false) {
    const { eye, r, u, f, k, mx, my } = cam, P = this.poly;
    let n = 0;
    for (const p of [a, b, c]) { const x = p[0] - eye[0], y = p[1] - eye[1], z = p[2] - eye[2]; P[n++] = x * r[0] + y * r[1] + z * r[2]; P[n++] = x * u[0] + y * u[1] + z * u[2]; P[n++] = x * f[0] + y * f[1] + z * f[2]; }
    let list = P;
    if (P[2] < NEAR || P[5] < NEAR || P[8] < NEAR) {
      if (P[2] < NEAR && P[5] < NEAR && P[8] < NEAR) return;
      const Q = this.poly2; let m = 0;
      for (let i = 0; i < 9; i += 3) { const j = (i + 3) % 9; if (P[i + 2] >= NEAR) { Q[m++] = P[i]; Q[m++] = P[i + 1]; Q[m++] = P[i + 2]; } if (P[i + 2] >= NEAR !== P[j + 2] >= NEAR) { const t = (NEAR - P[i + 2]) / (P[j + 2] - P[i + 2]); Q[m++] = P[i] + (P[j] - P[i]) * t; Q[m++] = P[i + 1] + (P[j + 1] - P[i + 1]) * t; Q[m++] = NEAR; } }
      list = Q; n = m;
    }
    for (let i = 0; i < n; i += 3) { const q = 1 / list[i + 2]; list[i] = mx + list[i] * k * q; list[i + 1] = my - list[i + 1] * k * q; list[i + 2] = q; }
    for (let i = 3; i + 5 < n; i += 3) this.fill(list[0], list[1], list[2], list[i], list[i + 1], list[i + 2], list[i + 3], list[i + 4], list[i + 5], kind, index, oneSide, top);
  }
  fill(ax, ay, az, bx, by, bz, cx, cy, cz, kind, index, oneSide, top) {
    const area = (bx - ax) * (cy - ay) - (cx - ax) * (by - ay);
    if (oneSide ? area >= -1e-7 : Math.abs(area) < 1e-7) return;
    const inv = 1 / area, zx = ((bz - az) * (cy - ay) - (cz - az) * (by - ay)) * inv, zy = ((cz - az) * (bx - ax) - (bz - az) * (cx - ax)) * inv, z0 = az - ax * zx - ay * zy, { w, y0, y1, depth } = this;
    let t;
    if (by < ay) { t = ax; ax = bx; bx = t; t = ay; ay = by; by = t; }
    if (cy < ay) { t = ax; ax = cx; cx = t; t = ay; ay = cy; cy = t; }
    if (cy < by) { t = bx; bx = cx; cx = t; t = by; by = cy; cy = t; }
    if (cy <= y0 || ay >= y1) return;
    const long = (cx - ax) / (cy - ay || 1), up = by > ay ? (bx - ax) / (by - ay) : 0, low = cy > by ? (cx - bx) / (cy - by) : 0, left = bx < ax + (by - ay) * long;
    const first = [0, 0, 0, 0], last = [0, 0, 0, 0];
    for (let r = Math.max(y0, Math.floor(ay)), end = Math.min(y1, Math.ceil(cy)); r < end; r++) {
      let lo = w, hi = 0;
      for (let s = 0; s < 4; s++) {
        const y = r + DOWN[s];
        if (y < ay || y >= cy) { first[s] = last[s] = 0; continue; }
        const xl = ax + (y - ay) * long, xs = y < by ? ax + (y - ay) * up : bx + (y - by) * low;
        first[s] = Math.max(0, Math.ceil((left ? xs : xl) - ACROSS[s])); last[s] = Math.min(w, Math.ceil((left ? xl : xs) - ACROSS[s]));
        if (first[s] < last[s]) { if (first[s] < lo) lo = first[s]; if (last[s] > hi) hi = last[s]; }
      }
      for (let x = lo, z = z0 + (lo + 0.5) * zx + (r + 0.5) * zy, q = (r * w + lo) * 4, h = (r - y0) * w + lo; x < hi; x++, z += zx, q += 4, h++) {
        let mask = 0;
        for (let s = 0; s < 4; s++) if (x >= first[s] && x < last[s] && (top || z > depth[q + s])) mask |= 1 << s;
        if (!mask) continue;
        const old = this.head[h];
        if (old >= 0 && this.kind[old] === kind && (this.index[old] === index || (kind === 2 && Math.abs(this.z[old] - z) < z * 0.02))) { this.mask[old] |= mask; continue; } // the second half of the same piece
        if (this.count === this.room) this.grow();
        const n = this.count++;
        this.next[n] = old; this.z[n] = Math.max(1e-6, z); this.kind[n] = kind; this.mask[n] = mask; this.index[n] = index; this.head[h] = n;
      }
    }
  }
}
void MATERIALS;
