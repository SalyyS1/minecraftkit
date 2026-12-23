// Blades of grass on terrain of the material Grass, when the place has them switched on (Terrain.Decoration).
// Shared by the picture maker (Node) and the walk page (browser): no imports from Node here.
//
//   const net = makeGrass(mesh, color, length, eye, 70)     { place (three corners a blade), tone (4 numbers a blade), blocks, blades }
//
// Only near the eye, thinner with distance; the same place gives the same blades. mesh: the mesh of terrain.mjs, color: linear.
import { hash, numbers } from "./maths.mjs";
import { Grow } from "./terrain.mjs";

const GRASS = 2;

export function makeGrass(mesh, color, length, eye, far = 70, most = 90000, thick = 1) {
  const place = new Grow(Float32Array, 9 * 4000), tone = new Grow(Float32Array, 4 * 4000), P = mesh.place, N = mesh.normal, I = mesh.index, G = mesh.ground, high = 0.25 + length * 1.35;
  let blades = 0;
  for (const block of mesh.blocks) {
    const dx = Math.max(block.lo[0] - eye[0], 0, eye[0] - block.hi[0]), dy = Math.max(block.lo[1] - eye[1], 0, eye[1] - block.hi[1]), dz = Math.max(block.lo[2] - eye[2], 0, eye[2] - block.hi[2]);
    if (dx * dx + dy * dy + dz * dz > far * far) continue;
    for (let o = block.from, end = block.from + block.count; o < end && blades < most; o += 3) {
      const i0 = I[o], i1 = I[o + 1], i2 = I[o + 2];
      if (G[i0] !== GRASS && G[i1] !== GRASS && G[i2] !== GRASS) continue;
      const a = i0 * 3, b = i1 * 3, c = i2 * 3, mx = (P[a] + P[b] + P[c]) / 3 - eye[0], my = (P[a + 1] + P[b + 1] + P[c + 1]) / 3 - eye[1], mz = (P[a + 2] + P[b + 2] + P[c + 2]) / 3 - eye[2], d = Math.sqrt(mx * mx + my * my + mz * mz);
      if (d > far + 3 || N[a + 1] < 0.72) continue;
      const ux = P[b] - P[a], uy = P[b + 1] - P[a + 1], uz = P[b + 2] - P[a + 2], vx = P[c] - P[a], vy = P[c + 1] - P[a + 1], vz = P[c + 2] - P[a + 2], area = Math.hypot(uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx) / 2;
      const next = numbers(1 + o * 7), near = 1 / (1 + (d / 17) ** 2), edge = Math.min(1, (far - d) / (far * 0.3)), many = Math.floor(area * 9 * thick * near * Math.max(0, edge) + next());
      for (let k = 0; k < many && blades < most; k++) {
        let s = next(), t = next();
        if (s + t > 1) { s = 1 - s; t = 1 - t; }
        const kind = 1 - s - t > s && 1 - s - t > t ? G[i0] : s > t ? G[i1] : G[i2];
        if (kind !== GRASS) continue;
        const x = P[a] + ux * s + vx * t, y = P[a + 1] + uy * s + vy * t - 0.05, z = P[a + 2] + uz * s + vz * t, dark = hash(Math.floor(x / 3), Math.floor(z / 3), 5);
        const h = high * (0.55 + next() * 0.6) * (0.75 + dark * 0.4), w = (0.055 + d * 0.0034) * (0.8 + next() * 0.5), lx = (next() - 0.5) * 0.7 * h + 0.12 * h, lz = (next() - 0.5) * 0.7 * h;
        // broad side towards the eye, a little turned
        const ex = x - eye[0], ez = z - eye[2], el = Math.hypot(ex, ez) || 1, turn = (next() - 0.5) * 1.5, cs = Math.cos(turn), sn = Math.sin(turn), rx = (-ez / el) * cs - (ex / el) * sn, rz = (ex / el) * cs - (ez / el) * sn;
        place.add3(x - rx * w, y, z - rz * w); place.add3(x + rx * w, y, z + rz * w); place.add3(x + lx, y + h, z + lz);
        const f = 0.62 * (0.8 + next() * 0.45), hue = (next() - 0.45) * 0.3;
        tone.add(color[0] * f * (1 + hue * 0.8)); tone.add(color[1] * f * (1 + hue * 0.25)); tone.add(color[2] * f * (1 - hue * 0.4)); tone.add(0.9 + dark * 0.3);
        blades++;
      }
    }
  }
  const done = place.done(), blocks = [];
  for (let from = 0; from < done.length / 3; from += 1536) { // boxes, so that blades outside of the picture are skipped together
    const count = Math.min(1536, done.length / 3 - from), lo = [Infinity, Infinity, Infinity], hi = [-Infinity, -Infinity, -Infinity];
    for (let o = from * 3; o < (from + count) * 3; o += 3) for (let k = 0; k < 3; k++) { const v = done[o + k]; if (v < lo[k]) lo[k] = v; if (v > hi[k]) hi[k] = v; }
    blocks.push({ from, count, lo, hi });
  }
  return { place: done, tone: tone.done(), blocks, blades };
}
