// Turns the scene file into plain lists of numbers that a renderer can run through quickly.
// Shared by the picture maker (Node) and the walk page (browser): no imports from Node here.
//
//   const world = makeWorld(scene, voxelBytes)      parts, lamps, signs, terrain, water, particles, beams; { meshes } from meshes.mjs
//   world.parts.count, .place (x y z), .turn (3 x 3, row by row), .half, .color (linear), .alpha, .shape, .material, .flags, .source
//
// source is the number of the part in scene.parts (0 first), or -1 for the figure that stands there for scale.
import { FORCE, GLASS, MATERIALS, NEON, materialNumber } from "./materials.mjs";
import { LAMP } from "./light.mjs";
import { hash, lin3, numbers } from "./maths.mjs";
import { meshOf } from "./meshes.mjs";
import { readTerrain } from "./terrain.mjs";

export const SHAPES = ["block", "wedge", "corner", "cylinder", "ball", "head"]; // from 6 on: world.meshes[shape - 6]
export const CASTS = 1, CLEAR = 2, GLOWS = 4, FIGURE = 8, SIGNED = 16, STUDS = 32, UNKNOWN = 64, BOTH = 128;
// Faces of a block and the directions of a face: out, to the right and up for somebody who looks at it (signs, decals).
export const FACES = ["Right", "Left", "Top", "Bottom", "Back", "Front"];
export const FACE_AXES = {
  Right: { u: [0, 0, -1], v: [0, 1, 0] }, Left: { u: [0, 0, 1], v: [0, 1, 0] }, Top: { u: [0, 0, -1], v: [-1, 0, 0] }, Bottom: { u: [0, 0, -1], v: [1, 0, 0] }, Back: { u: [1, 0, 0], v: [0, 1, 0] }, Front: { u: [-1, 0, 0], v: [0, 1, 0] },
};
const STUD_FACES = { Studs: 1, Inlet: 2, Universal: 1, Weld: 0, Glue: 0 };

class Parts {
  constructor(room) { this.count = 0; this.grow(room); }
  grow(room) {
    const old = this.place ? this : null, copy = (Kind, n, key) => { const next = new Kind(room * n); if (old) next.set(old[key].subarray(0, this.count * n)); this[key] = next; };
    copy(Float32Array, 3, "place"); copy(Float32Array, 9, "turn"); copy(Float32Array, 3, "half"); copy(Float32Array, 3, "color"); copy(Float32Array, 3, "over"); copy(Float32Array, 1, "alpha"); copy(Float32Array, 1, "shine");
    copy(Uint16Array, 1, "shape"); copy(Uint8Array, 1, "material"); copy(Uint8Array, 1, "flags"); copy(Uint8Array, 1, "studs"); copy(Int32Array, 1, "source"); copy(Int32Array, 1, "sign"); copy(Int32Array, 1, "first");
    this.room = room;
  }
  add(c, size, shape, color, material, alpha, flags, source) {
    if (this.count === this.room) this.grow(this.room * 2);
    const i = this.count++, a = i * 3;
    this.place[a] = c[0]; this.place[a + 1] = c[1]; this.place[a + 2] = c[2];
    for (let k = 0; k < 9; k++) this.turn[i * 9 + k] = c[3 + k];
    for (let k = 0; k < 3; k++) { this.half[a + k] = Math.max(0.005, size[k] / 2); this.color[a + k] = color[k]; this.over[a + k] = 1; }
    this.alpha[i] = alpha; this.shape[i] = shape; this.material[i] = material; this.flags[i] = flags; this.source[i] = source; this.sign[i] = -1; this.first[i] = -1;
    return i;
  }
}
// A place inside a part: CFrame times an offset, optionally turned about z by an angle.
export function inside(c, x, y, z, angle = 0, axis = "z") {
  const out = [c[0] + c[3] * x + c[4] * y + c[5] * z, c[1] + c[6] * x + c[7] * y + c[8] * z, c[2] + c[9] * x + c[10] * y + c[11] * z];
  const s = Math.sin(angle), k = Math.cos(angle), r = axis === "z" ? [k, -s, 0, s, k, 0, 0, 0, 1] : axis === "x" ? [1, 0, 0, 0, k, -s, 0, s, k] : [k, 0, s, 0, 1, 0, -s, 0, k];
  for (let i = 0; i < 3; i++) for (let j = 0; j < 3; j++) out.push(c[3 + i * 3] * r[j] + c[4 + i * 3] * r[3 + j] + c[5 + i * 3] * r[6 + j]);
  return out;
}

// A truss is drawn as posts, rungs and braces, two studs a field.
function truss(parts, c, size, color, material, source, budget) {
  const tall = size[1] >= size[0] && size[1] >= size[2] ? 1 : size[0] >= size[2] ? 0 : 2, side = [0, 1, 2].filter((k) => k !== tall), t = 0.22, fields = Math.max(1, Math.round(size[tall] / 2)), step = size[tall] / fields;
  const at = (along, a, b) => { const p = [0, 0, 0]; p[tall] = along; p[side[0]] = a; p[side[1]] = b; return p; };
  const bar = (p, s) => parts.add(inside(c, ...p), s, 0, color, material, 1, CASTS, source);
  const wa = size[side[0]] / 2 - t / 2, wb = size[side[1]] / 2 - t / 2;
  for (const a of [-1, 1]) for (const b of [-1, 1]) bar(at(0, a * wa, b * wb), at(size[tall], t, t).map(Math.abs));
  for (let f = 0; f <= fields; f++) { const y = Math.min(size[tall] / 2 - t / 2, Math.max(-size[tall] / 2 + t / 2, -size[tall] / 2 + f * step)); for (const b of [-1, 1]) { bar(at(y, 0, b * wb), at(t, size[side[0]] - t * 2, t).map(Math.abs)); bar(at(y, b * wa, 0), at(t, t, size[side[1]] - t * 2).map(Math.abs)); } }
  if (!budget) return;
  for (let f = 0; f < fields; f++) for (const s of [-1, 1]) for (const [k, w, other] of [[side[0], size[side[0]], wb], [side[1], size[side[1]], wa]]) for (const d of f % 2 ? [1] : [-1]) {
    const long = Math.hypot(w - t, step - t), angle = Math.atan2(step - t, w - t) * d, y = -size[tall] / 2 + (f + 0.5) * step, p = k === side[0] ? at(y, 0, s * other) : at(y, s * other, 0), third = 3 - tall - k, r = [0, 0, 0, 0, 0, 0, 0, 0, 0];
    // a frame whose first axis runs along the brace, in the plane of k and tall
    const e = [[0, 0, 0], [0, 0, 0], [0, 0, 0]]; e[0][k] = Math.cos(angle); e[0][tall] = Math.sin(angle); e[1][k] = -Math.sin(angle); e[1][tall] = Math.cos(angle);
    e[2] = [e[0][1] * e[1][2] - e[0][2] * e[1][1], e[0][2] * e[1][0] - e[0][0] * e[1][2], e[0][0] * e[1][1] - e[0][1] * e[1][0]];
    for (let i = 0; i < 3; i++) for (let j = 0; j < 3; j++) for (let m = 0; m < 3; m++) r[i * 3 + j] += c[3 + i * 3 + m] * e[j][m];
    const q = inside(c, ...p); parts.add([q[0], q[1], q[2], ...r], [long, t * 0.8, t * 0.8], 0, color, material, 1, CASTS, source); void third;
  }
}

// A player of usual size (5 studs), to see how big things are: a small round person with a backpack.
// c: place of the feet, looking along -z of the frame; walk: phase of the steps in radians, stride 0 (stands) to 1 (runs), air: jumps.
export function addFigure(parts, x, y, z, turn = 0, walk = 0.9, stride = 0.45, air = 0) {
  const s = Math.sin(turn), k = Math.cos(turn), c = [x, y, z, k, 0, s, 0, 1, 0, -s, 0, k], tone = TONES, from = parts.count, swing = Math.sin(walk) * stride, bob = Math.abs(Math.cos(walk)) * stride * 0.16;
  const add = (frame, px, py, pz, size, color, shape) => parts.add(inside(frame, px, py, pz), size, shape, color, 1, 1, CASTS | FIGURE, -1);
  const upright = (frame, px, py, pz, d, long, color) => parts.add(inside(frame, px, py, pz, Math.PI / 2, "z"), [long, d, d], 3, color, 1, 1, CASTS | FIGURE, -1);
  for (const side of [-1, 1]) {
    const leg = inside(c, side * 0.42, 1.95 + bob, 0, -swing * side * 0.95 + air * 0.35 * side, "x"), arm = inside(inside(c, side * 0.98, 3.42 + bob, 0, swing * side * 1.05 - air * 0.5, "x"), 0, 0, 0, side * (0.16 + air * 1.1), "z");
    upright(leg, 0, -0.78, 0, 0.74, 1.7, tone.trousers); add(leg, 0, -1.72, -0.12, [0.8, 0.46, 1.08], tone.shoes, 4);
    upright(arm, 0, -0.42, 0, 0.6, 0.95, tone.shirt); upright(arm, 0, -1.02, 0, 0.46, 0.5, tone.skin); add(arm, 0, -1.34, 0, [0.56, 0.56, 0.56], tone.skin, 4); add(arm, 0, 0.02, 0, [0.68, 0.68, 0.68], tone.shirt, 4);
  }
  const body = inside(c, 0, bob, 0, -stride * 0.09, "x");
  add(body, 0, 2.72, 0, [1.62, 1.86, 1.62], tone.shirt, 5); add(body, 0, 2.02, 0, [1.5, 0.5, 1.5], tone.trousers, 5); add(body, 0, 2.86, 0.86, [1.16, 1.3, 1.16], tone.bag, 5); add(body, 0, 2.62, 1.32, [0.72, 0.56, 0.5], tone.flap, 4);
  const head = inside(body, 0, 4.24, -0.04, stride * 0.06, "x");
  add(head, 0, 0, 0, [1.52, 1.44, 1.5], tone.skin, 4); add(head, 0, 0.17, 0.13, [1.64, 1.42, 1.56], tone.hair, 4); add(head, 0.1, 0.62, -0.3, [1.16, 0.52, 0.9], tone.hair, 4);
  for (const side of [-1, 1]) add(head, side * 0.27, 0.0, -0.69, [0.17, 0.27, 0.12], tone.eyes, 4);
  return { from, count: parts.count - from };
}
const TONES = { skin: lin3([0.93, 0.73, 0.57]), shirt: lin3([0.96, 0.93, 0.86]), trousers: lin3([0.2, 0.33, 0.46]), shoes: lin3([0.86, 0.36, 0.25]), hair: lin3([0.3, 0.18, 0.12]), bag: lin3([0.93, 0.52, 0.2]), flap: lin3([0.8, 0.4, 0.15]), eyes: lin3([0.09, 0.08, 0.1]) };

export function makeWorld(scene, bytes = null, options = {}) {
  const parts = new Parts(Math.max(64, scene.parts.length + 64)), signs = [], decals = new Map(), boards = new Map();
  for (const d of scene.decal ?? []) { if (!decals.has(d.part)) decals.set(d.part, []); decals.get(d.part).push(d); }
  for (const t of scene.text ?? []) if (t.k === "surface") { if (!boards.has(t.part)) boards.set(t.part, []); boards.get(t.part).push(t); }
  let trussFields = 0, unknown = 0, triangles = 0; const meshes = [], numbered = new Map();
  for (const p of scene.parts) if (p.k === "truss") trussFields += Math.max(...p.s) / 2;
  const indexOf = new Int32Array(scene.parts.length + 1).fill(-1);
  scene.parts.forEach((p, i) => {
    const own = [...(decals.get(p.id) ?? []), ...(boards.get(p.id) ?? [])], seen = p.t < 0.98;
    if (!seen && !own.length) return;
    const material = materialNumber(p.m), color = lin3(p.rgb), alpha = seen ? 1 - p.t : 0, first = parts.count;
    let flags = p.sh && p.t < 0.5 ? CASTS : 0;
    if (alpha < 0.98 || material === FORCE) flags |= CLEAR;
    if (material === NEON) flags |= GLOWS;
    const mesh = p.k === "mesh" ? meshOf(options.meshes, p) : null;
    if (p.k === "mesh" && !mesh) { flags |= UNKNOWN; unknown++; }
    if (p.k === "truss" && trussFields < 4000) truss(parts, p.c, p.s, color, material, i, trussFields < 600);
    else {
      let shape = SHAPES.indexOf(p.k), size = p.s;
      if (shape < 0) shape = 0;
      if (p.k === "ball" && !p.box) { const d = Math.min(...p.s); size = [d, d, d]; } // a Ball part is always round
      if (p.k === "head") { const d = Math.min(p.s[0], p.s[2]); size = [d, p.s[1], d]; }
      if (p.k === "cylinder" && !p.box) { const d = Math.min(p.s[1], p.s[2]); size = [p.s[0], d, d]; }
      const n = parts.add(p.c, size, shape, color, material, alpha, flags, i);
      if (mesh) { if (!numbered.has(mesh)) { numbered.set(mesh, meshes.length); meshes.push(mesh); } parts.shape[n] = 6 + numbered.get(mesh); if (p.both || mesh.hole) parts.flags[n] |= BOTH; if (p.over) lin3(p.over).forEach((v, k) => { parts.over[n * 3 + k] = v; }); parts.first[n] = triangles; triangles += mesh.tri.length / 3; }
      parts.shine[n] = p.r ?? 0;
      if (p.surf) { let bits = 0; FACES.forEach((face, f) => { const kind = STUD_FACES[p.surf[face]] ?? 0; if (kind && f < 4) bits |= kind << (f * 2); }); if (bits) { parts.studs[n] = bits; parts.flags[n] |= STUDS; } }
    }
    indexOf[p.id] = first;
    for (const s of own) { signs.push({ part: first, face: FACES.indexOf(s.face), entry: s, next: parts.sign[first] }); parts.sign[first] = signs.length - 1; parts.flags[first] |= SIGNED; }
  });
  const lamps = (scene.lights ?? []).filter((l) => l.b > 0 && l.r > 0.1).map((l) => {
    const kind = l.k === "SpotLight" ? 1 : l.k === "SurfaceLight" ? 2 : 0, c = lin3(l.rgb), power = l.b * (kind ? 1 : LAMP);
    return { kind, p: l.p, d: l.d ?? [0, -1, 0], color: c.map((v) => v * power), range: Math.min(60, l.r), cos: Math.cos(((l.angle ?? 90) * Math.PI) / 360), shadows: l.shadows === true, part: indexOf[l.part] ?? -1 };
  });
  const land = options.land === undefined ? readTerrain(bytes) : options.land;
  const billboards = (scene.text ?? []).filter((t) => t.k === "billboard" && t.items.length).map((t) => ({ p: t.p, size: t.size, top: t.top, glow: t.glow, far: t.far ?? 0, entry: t }));
  return { parts, meshes, triangles, signs, lamps, land, billboards, sparks: sparksAt(readySparks(scene), options.moment ?? 3), ribbons: ribbons(scene), indexOf, unknown, water: scene.terrain?.water ?? null, colors: scene.terrain?.colors ?? {}, grass: scene.terrain?.grass ? scene.terrain.grassLength : 0 };
}
export const usedMaterials = (world) => { const set = new Set([1]); for (let i = 0; i < world.parts.count; i++) set.add(world.parts.material[i]); return set; };
export { GLASS, MATERIALS, NEON };

// ---------------------------------------------------------------------------------------------- particles: one frozen moment
const along = (list, t, k = 1) => { for (let i = 1; i < list.length; i++) if (t <= list[i][0]) { const a = list[i - 1], b = list[i], f = (t - a[0]) / Math.max(1e-6, b[0] - a[0]); return a[k] + (b[k] - a[k]) * f; } return list[list.length - 1]?.[k] ?? 0; };
export const SPRITES = ["dot", "puff", "star", "flame", "ring", "drop"];
export function spriteOf(tex = "") {
  const t = tex.toLowerCase();
  return /smoke|fog|dust|cloud|puff|steam|mist/.test(t) ? 1 : /spark|star|glint|shine|twinkle/.test(t) ? 2 : /fire|flame/.test(t) ? 3 : /ring|wave|shock|circle/.test(t) ? 4 : /rain|drop|water|splash/.test(t) ? 5 : 0;
}
// Every emitter as a list of sprites { p, size, rgb (linear), a, kind, glow, lit, turn }. The same place gives the same picture.
//   const ready = readySparks(scene);  const now = sparksAt(ready, 3.2)      any moment in seconds; the walk page asks sixty times a second
export function readySparks(scene, most = 9000) {
  const out = []; let all = 0;
  (scene.emit ?? []).forEach((e, n) => {
    const next = numbers(977 + n * 131), life = e.life ? (e.life[0] + e.life[1]) / 2 : e.k === "Fire" ? 1 : e.k === "Smoke" ? 5 : 1.6, many = Math.min(most - all, e.k === "ParticleEmitter" ? Math.min(400, Math.round(e.rate * life)) : e.k === "Fire" ? 26 : e.k === "Smoke" ? 18 : 22);
    if (many <= 0) return;
    all += many; const seeds = new Float32Array(many * 9); for (let i = 0; i < seeds.length; i++) seeds[i] = next();
    const face = { Top: [0, 1, 0], Bottom: [0, -1, 0], Left: [-1, 0, 0], Right: [1, 0, 0], Front: [0, 0, -1], Back: [0, 0, 1] }[e.face] ?? [0, 1, 0], side = face[1] ? [1, 0, 0] : [0, 1, 0];
    out.push({ e, many, seeds, kind: e.k === "ParticleEmitter" ? spriteOf(e.tex) : e.k === "Fire" ? 3 : e.k === "Smoke" ? 1 : 2, face, side, up: [face[1] * side[2] - face[2] * side[1], face[2] * side[0] - face[0] * side[2], face[0] * side[1] - face[1] * side[0]] });
  });
  return out;
}
export function sparksAt(ready, time) {
  const out = [], between = (r, t) => r[0] + (r[1] - r[0]) * t;
  for (const { e, many, seeds, kind, face, side, up } of ready) {
    const c = e.c;
    for (let i = 0; i < many; i++) {
      const s = seeds.subarray(i * 9, i * 9 + 9);
      if (e.k === "ParticleEmitter") {
        const lives = Math.max(0.05, between(e.life, s[0])), age = (time / lives + s[1] + i / many) % 1 * lives, t = age / lives, size = along(e.size, t), alpha = 1 - along(e.t, t);
        if (size <= 0.01 || alpha <= 0.01) continue;
        const b = [0, 1, 2].map((k) => (face[k] ? face[k] * 0.5 : s[2 + k] - 0.5) * e.s[k]), speed = between(e.speed, s[5]), ax = ((s[6] - 0.5) * 2 * e.spread[0] * Math.PI) / 180, ay = ((s[7] - 0.5) * 2 * e.spread[1] * Math.PI) / 180, cx = Math.cos(ax), dir = [0, 1, 2].map((k) => face[k] * cx * Math.cos(ay) + side[k] * Math.sin(ax) + up[k] * Math.sin(ay) * cx);
        const way = speed * (e.drag > 0.001 ? (1 - Math.exp(-e.drag * age * 0.69)) / (e.drag * 0.69) : age), m = b.map((v, k) => v + dir[k] * way), bright = e.bright ?? 1;
        out.push({ p: [0, 1, 2].map((k) => c[k] + c[3 + k * 3] * m[0] + c[4 + k * 3] * m[1] + c[5 + k * 3] * m[2] + 0.5 * e.accel[k] * age * age), size, a: alpha, rgb: lin3([along(e.rgb, t, 1), along(e.rgb, t, 2), along(e.rgb, t, 3)]).map((x) => x * bright), kind, glow: e.glow, lit: e.lit ?? 1, turn: ((between(e.rot, s[8]) + (e.spin ? between(e.spin, s[4]) * age : 0)) * Math.PI) / 180 });
      } else if (e.k === "Fire") {
        const size = e.size[0][1], heat = e.heat ?? 9, t = (time * 0.9 + i / many + s[0] * 0.03) % 1, spread = size * 0.16 * (1 - t * 0.4);
        out.push({ p: [c[0] + (s[1] - 0.5) * 2 * spread, c[1] + size * 0.0363 * heat * t * 1.6 + e.s[1] * 0.3, c[2] + (s[2] - 0.5) * 2 * spread], size: size * (0.42 - t * 0.3), a: 0.75 * (1 - t), rgb: lin3([0, 1, 2].map((k) => e.rgb[0][k + 1] + (e.rgb[1][k + 1] - e.rgb[0][k + 1]) * t)).map((v) => v * 2.4), kind, glow: 1, lit: 0, turn: (s[3] - 0.5) * 0.5 });
      } else if (e.k === "Smoke") {
        const size = e.size[0][1], t = (time / 5 + (i + s[0]) / many) % 1, age = t * 5, k = size * 0.7 * (1 + t);
        out.push({ p: [c[0] + (s[1] - 0.5) * k + age * 0.25, c[1] + e.s[1] * 0.4 + (e.rise ?? 1) * age * 0.42, c[2] + (s[2] - 0.5) * k], size: size * (1.1 + t * 3.2) + 0.6, a: Math.min(0.85, (e.opacity ?? 0.5) * 1.6) * (1 - t) * Math.min(1, t * 8), rgb: lin3([e.rgb[0][1], e.rgb[0][2], e.rgb[0][3]]), kind, glow: 0, lit: 1, turn: s[3] * 6 });
      } else {
        const t = (time * 0.6 + s[0]) % 1, a = s[1] * 6.283, r = 1.2 + s[2] * 2.6;
        out.push({ p: [c[0] + Math.cos(a) * r, c[1] + s[3] * 3.4 - 0.5 + t * 0.6, c[2] + Math.sin(a) * r], size: 0.5 * (1 - t) + 0.12, a: 0.9 * Math.min(1, t * 6), rgb: lin3([e.rgb[0][1], e.rgb[0][2], e.rgb[0][3]]).map((v) => v * 2.5), kind, glow: 1, lit: 0, turn: a });
      }
    }
  }
  return out;
}
// Beams as bands of small pieces: { p, side, w, rgb, a, glow }.
export function ribbons(scene) {
  return (scene.beam ?? []).slice(0, 400).map((b) => {
    const steps = Math.max(2, Math.min(24, Math.round(b.segments))), points = [];
    const c1 = b.p0.map((v, k) => v + b.t0[k]), c2 = b.p1.map((v, k) => v - b.t1[k]);
    for (let i = 0; i <= steps; i++) {
      const t = i / steps, u = 1 - t, p = [0, 1, 2].map((k) => u ** 3 * b.p0[k] + 3 * u * u * t * c1[k] + 3 * u * t * t * c2[k] + t ** 3 * b.p1[k]);
      points.push({ p, w: b.w0 + (b.w1 - b.w0) * t, a: 1 - along(b.t, t), rgb: lin3([along(b.rgb, t, 1), along(b.rgb, t, 2), along(b.rgb, t, 3)]).map((v) => v * (b.bright ?? 1)) });
    }
    return { points, glow: b.glow, face: b.face, up: b.up, kind: b.tex ? 1 : 0, seed: hash(b.p0[0] * 10, b.p0[2] * 10) };
  });
}
