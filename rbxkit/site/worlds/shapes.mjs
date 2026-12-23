// Shapes of our own for every "form" of the world kit: leaves, trunks, rocks, paving stones, limbs. All of it is calculated here.
// The kit usually names meshes that may only be used on Roblox. The worlds of this site are sent to a browser, so they may not hold them.
//   const { forms, files } = ownForms(kitForms, packMesh)     forms goes into world/kit/meshes.json, files: Map name -> bytes for gen/meshes
import { createHash } from "node:crypto";

const TAU = Math.PI * 2, clamp = (v, a, b) => Math.max(a, Math.min(b, v)), mix = (a, b, t) => a + (b - a) * t;
function chance(word) { let s = createHash("sha256").update(word).digest().readUInt32LE(0) || 1; return () => { s ^= s << 13; s >>>= 0; s ^= s >>> 17; s ^= s << 5; s >>>= 0; return s / 4294967296; }; }

// ---- solids: { p: [[x, y, z]], t: [[a, b, c]] }, corners against the clock seen from outside
const join = (...list) => { const p = [], t = []; for (const one of list) { const from = p.length; p.push(...one.p); t.push(...one.t.map((q) => q.map((i) => i + from))); } return { p, t }; };
const change = (one, f) => ({ p: one.p.map((v, i) => f(v, i)), t: one.t });
const move = (one, x, y, z) => change(one, (v) => [v[0] + x, v[1] + y, v[2] + z]);
const size = (one, x, y = x, z = x) => change(one, (v) => [v[0] * x, v[1] * y, v[2] * z]);
const spin = (one, a, axis = "y") => { const c = Math.cos(a), s = Math.sin(a), [i, j] = { y: [2, 0], x: [1, 2], z: [0, 1] }[axis]; return change(one, (v) => { const q = [...v]; q[i] = c * v[i] - s * v[j]; q[j] = s * v[i] + c * v[j]; return q; }); };
const twice = (one) => ({ p: one.p, t: [...one.t, ...one.t.map(([a, b, c]) => [a, c, b])] });

function ball(fine) {
  const g = (1 + Math.sqrt(5)) / 2, unit = (v) => { const l = Math.hypot(...v); return v.map((q) => q / l); };
  let p = [[-1, g, 0], [1, g, 0], [-1, -g, 0], [1, -g, 0], [0, -1, g], [0, 1, g], [0, -1, -g], [0, 1, -g], [g, 0, -1], [g, 0, 1], [-g, 0, -1], [-g, 0, 1]].map(unit);
  let t = [[0, 11, 5], [0, 5, 1], [0, 1, 7], [0, 7, 10], [0, 10, 11], [1, 5, 9], [5, 11, 4], [11, 10, 2], [10, 7, 6], [7, 1, 8], [3, 9, 4], [3, 4, 2], [3, 2, 6], [3, 6, 8], [3, 8, 9], [4, 9, 5], [2, 4, 11], [6, 2, 10], [8, 6, 7], [9, 8, 1]];
  for (let n = 0; n < fine; n++) {
    const seen = new Map(), half = (a, b) => { const key = a < b ? `${a} ${b}` : `${b} ${a}`; if (!seen.has(key)) { seen.set(key, p.length); p.push(unit(p[a].map((v, k) => v + p[b][k]))); } return seen.get(key); };
    t = t.flatMap(([a, b, c]) => { const x = half(a, b), y = half(b, c), z = half(c, a); return [[a, x, z], [b, y, x], [c, z, y], [x, y, z]]; });
  }
  return { p, t };
}
// Rings of points one above the other: [[y, radius or (angle) => radius], ...], closed above and below.
function rings(list, sides, twist = 0) {
  const p = [], t = [], at = (r, i) => r * sides + (i % sides);
  list.forEach(([y, r, x = 0, z = 0], n) => { for (let i = 0; i < sides; i++) { const a = (i / sides) * TAU + twist * n, l = typeof r === "function" ? r(a, i) : r; p.push([Math.sin(a) * l + x, typeof y === "function" ? y(a, i) : y, Math.cos(a) * l + z]); } });
  for (let n = 0; n + 1 < list.length; n++) for (let i = 0; i < sides; i++) t.push([at(n, i), at(n, i + 1), at(n + 1, i)], [at(n, i + 1), at(n + 1, i + 1), at(n + 1, i)]);
  const cap = (n, up) => { const mid = p.length; let s = [0, 0, 0]; for (let i = 0; i < sides; i++) s = s.map((v, k) => v + p[at(n, i)][k] / sides); p.push(s); for (let i = 0; i < sides; i++) t.push(up ? [mid, at(n, i), at(n, i + 1)] : [mid, at(n, i + 1), at(n, i)]); };
  cap(0, false); cap(list.length - 1, true);
  return { p, t };
}
// Pushes every corner that stands beyond a flat cut back onto it: a ball becomes a hewn rock.
const cut = (one, cuts) => change(one, (v) => { let q = v; for (const [n, d] of cuts) { const s = q[0] * n[0] + q[1] * n[1] + q[2] * n[2] - d; if (s > 0) q = q.map((c, k) => c - n[k] * s); } return q; });
const ways = (rnd, n, from, to) => Array.from({ length: n }, () => { const y = rnd() * 1.7 - 0.7, a = rnd() * TAU, r = Math.sqrt(Math.max(0, 1 - y * y)), l = Math.hypot(r, y) || 1; return [[(Math.sin(a) * r) / l, y / l, (Math.cos(a) * r) / l], mix(from, to, rnd())]; });
// A soft bumpiness that depends only on the place.
const bumps = (rnd, n = 5, f = 2.2) => { const w = Array.from({ length: n }, () => [rnd() * 2 - 1, rnd() * 2 - 1, rnd() * 2 - 1, rnd() * TAU]); return (v) => w.reduce((s, [x, y, z, o]) => s + Math.sin((v[0] * x + v[1] * y + v[2] * z) * f + o), 0) / n; };
// A block with broken edges and a little unevenness.
function hewn(rnd, w, h, d, edge = 0.12, loose = 0.03) {
  const e = Math.min(w, h, d) * edge, p = [], t = [], corner = {};
  for (const x of [-1, 1]) for (const y of [-1, 1]) for (const z of [-1, 1]) {
    const own = () => e * mix(0.6, 1.7, rnd()), j = () => (rnd() - 0.5) * 2 * loose * Math.min(w, h, d), c = [(x * w) / 2, (y * h) / 2, (z * d) / 2];
    corner[[x, y, z]] = [0, 1, 2].map((k) => { const q = c.map((v, i) => (i === k ? v : v - Math.sign(v) * own())); q[k] += j(); p.push(q); return p.length - 1; }); // the point on the side that looks along k
  }
  const quad = (a, b, c, q, out) => { const [A, B, C] = [p[a], p[b], p[c]], u = B.map((v, k) => v - A[k]), v = C.map((s, k) => s - A[k]), n = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]]; const ok = n[0] * out[0] + n[1] * out[1] + n[2] * out[2] > 0; const list = q === null ? [[a, b, c]] : [[a, b, c], [a, c, q]]; t.push(...(ok ? list : list.map(([x, y, z]) => [x, z, y]))); };
  for (let k = 0; k < 3; k++) for (const s of [-1, 1]) { const [i, j] = [(k + 1) % 3, (k + 2) % 3], c = (a, b) => { const q = [0, 0, 0]; q[k] = s; q[i] = a; q[j] = b; return corner[q][k]; }, out = [0, 0, 0]; out[k] = s; quad(c(-1, -1), c(1, -1), c(1, 1), c(-1, 1), out); }
  for (let k = 0; k < 3; k++) for (const a of [-1, 1]) for (const b of [-1, 1]) { const [i, j] = [(k + 1) % 3, (k + 2) % 3], c = (s) => { const q = [0, 0, 0]; q[k] = s; q[i] = a; q[j] = b; return corner[q]; }, out = [0, 0, 0]; out[i] = a; out[j] = b; quad(c(-1)[i], c(1)[i], c(1)[j], c(-1)[j], out); }
  for (const x of [-1, 1]) for (const y of [-1, 1]) for (const z of [-1, 1]) quad(...corner[[x, y, z]], null, [x, y, z]);
  return { p, t };
}
// A limb: a box whose edges are round. power 2 = egg, 5 = nearly a box.
const limb = (w, h, d, power = 3.4) => change(ball(3), (v) => { const l = (Math.abs(v[0]) ** power + Math.abs(v[1]) ** power + Math.abs(v[2]) ** power) ** (1 / power); return [(v[0] / l) * w * 0.5, (v[1] / l) * h * 0.5, (v[2] / l) * d * 0.5]; });
const blade = (rnd, high, wide, lean) => { const a = rnd() * TAU, x = Math.sin(a), z = Math.cos(a), at = (k, s) => [x * lean * k * k + z * wide * s * (1 - k), high * k, z * lean * k * k - x * wide * s * (1 - k)]; return twice({ p: [at(0, -1), at(0, 1), at(0.45, 1), at(0.45, -1), at(1, 0)], t: [[0, 1, 2], [0, 2, 3], [3, 2, 4]] }); };

function clump(rnd, fine, flat) {
  const soft = bumps(rnd, 5, 2.6), one = change(ball(fine), (v) => { const k = 1 + soft(v) * 0.2; return [v[0] * k, (v[1] < 0 ? v[1] * flat : v[1]) * k, v[2] * k]; });
  return cut(one, ways(rnd, 9, 0.84, 0.97));
}
const fold = (rnd, sides, depth) => { const own = Array.from({ length: sides }, () => 1 + (rnd() - 0.5) * 0.16); return (r) => (a, i) => r * own[i] * (i % 2 ? 1 - depth : 1); };
function skirt(rnd, sides = 16) { const f = fold(rnd, sides, 0.17), drop = Array.from({ length: sides }, (_, i) => (i % 2 ? 0.09 : 0) + rnd() * 0.04); return rings([[0.12, 0.3], [(a, i) => drop[i], f(1)], [(a, i) => 0.3 + drop[i] * 0.6, f(0.68)], [0.66, (a, i) => 0.33 * (i % 2 ? 0.93 : 1)], [1, 0.02]], sides); }
function firTree(rnd, floors, sides) { const list = []; for (let n = 0; n < floors; n++) { const k = n / floors, r = mix(1, 0.34, k), low = mix(0.1, 0.72, k); list.push(move(size(spin(skirt(rnd, sides), rnd() * TAU), r * 0.5, mix(0.44, 0.3, k), r * 0.5), 0, low, 0)); } list.push(rings([[0, 0.07], [0.2, 0.05]], 6)); return join(...list); }
function rock(rnd, fine = 2) { const soft = bumps(rnd, 4, 1.7); return cut(change(ball(fine), (v) => v.map((q) => q * (1 + soft(v) * 0.16))), [...ways(rnd, 13, 0.6, 0.86), [[0, -1, 0], 0.55]]); }
function mountain(rnd) {
  const sides = 22, ridge = Array.from({ length: sides }, (_, i) => (i % 3 === 0 ? 1.12 : i % 3 === 1 ? 0.86 : 0.95) + (rnd() - 0.5) * 0.2), lean = (rnd() - 0.5) * 0.16;
  const ring = (y, r, rough) => [(a, i) => y + (y > 0.02 ? (ridge[i] - 0.95) * rough : 0), (a, i) => r * mix(1, ridge[i], 0.9), lean * y, lean * y * 0.6];
  return rings([ring(0, 1, 0), ring(0.16, 0.8, 0.22), ring(0.38, 0.55, 0.36), ring(0.6, 0.35, 0.34), ring(0.82, 0.16, 0.2), ring(0.97, 0.05, 0.05)], sides);
}
const dome = (rnd, edge) => { const soft = bumps(rnd, 4, 2); return rings([[0, 1], [0.34, 0.86], [0.72, 0.58], [0.95, 0.28], [1, 0.08]].map(([y, r]) => [y, (a) => r * (1 + soft([Math.sin(a), y, Math.cos(a)]) * edge)]), 18); };
function cliff(rnd) { const soft = bumps(rnd, 5, 3), sides = 13, own = Array.from({ length: sides }, () => mix(0.8, 1.05, rnd())); return rings([[0, (a, i) => own[i] * 1.06], [0.3, (a, i) => own[i] * (1 + soft([a, 0.3, 0]) * 0.1)], [0.34, (a, i) => own[i] * 0.93], [0.66, (a, i) => own[(i + 1) % sides] * 0.95], [0.7, (a, i) => own[i] * 0.86], [0.96, (a, i) => own[i] * 0.9], [1, (a, i) => own[i] * 0.84]], sides); }
function paving(outline, h) { // a stone with this outline (x and z from -0.5 to 0.5), its edge broken
  const n = outline.length / 2, at = (y, k) => Array.from({ length: n }, (_, i) => [outline[i * 2] * k, y, outline[i * 2 + 1] * k]), p = [...at(0, 1), ...at(h - 0.07, 1), ...at(h, 0.93)], t = [];
  let area = 0; for (let i = 0; i < n; i++) { const j = (i + 1) % n; area += outline[i * 2 + 1] * outline[j * 2] - outline[i * 2] * outline[j * 2 + 1]; }
  const quad = (a, b, c, d) => t.push(...(area > 0 ? [[a, b, c], [a, c, d]] : [[a, c, b], [a, d, c]]));
  for (let r = 0; r < 2; r++) for (let i = 0; i < n; i++) { const j = (i + 1) % n; quad(r * n + i, r * n + j, (r + 1) * n + j, (r + 1) * n + i); }
  for (let i = 1; i + 1 < n; i++) t.push(area > 0 ? [2 * n, 2 * n + i, 2 * n + i + 1] : [2 * n, 2 * n + i + 1, 2 * n + i]);
  return { p, t };
}
// An uneven convex outline with chipped corners, as the kit wants it: { x, z, x, z ... } that touches -0.5 and 0.5 on both axes.
function outline(rnd) {
  const n = 5 + Math.floor(rnd() * 3), turn = rnd() * TAU, main = Array.from({ length: n }, (_, i) => { const a = turn + ((i + (rnd() - 0.5) * 0.45) / n) * TAU; return [Math.cos(a), Math.sin(a)]; }), list = [];
  main.forEach((q, i) => { const before = main[(i + n - 1) % n], after = main[(i + 1) % n], k = mix(0.07, 0.2, rnd()), l = mix(0.07, 0.2, rnd()); list.push([mix(q[0], before[0], k), mix(q[1], before[1], k)], [mix(q[0], after[0], l), mix(q[1], after[1], l)]); });
  const lo = [0, 1].map((k) => Math.min(...list.map((q) => q[k]))), hi = [0, 1].map((k) => Math.max(...list.map((q) => q[k])));
  return list.flatMap((q) => q.map((v, k) => Math.round(((v - lo[k]) / (hi[k] - lo[k]) - 0.5) * 1000) / 1000));
}
const staves = (rnd, open) => { const sides = 14, r = (k) => (a, i) => k * (i % 2 ? 0.985 : 1); return rings([[0, r(0.84)], [0.12, r(0.93)], [0.14, 0.97], [0.22, 0.98], [0.24, r(0.95)], [0.5, r(1)], [0.76, r(0.95)], [0.78, 0.98], [0.86, 0.97], [0.88, r(0.93)], [1, r(0.84)], ...(open ? [[1, 0.74], [0.9, 0.74]] : [])], sides); };
const legs = (n, r, low, high, thick) => Array.from({ length: n }, (_, i) => { const a = (i / n) * TAU + 0.4; return rings([[low, thick, Math.sin(a) * r * 1.16, Math.cos(a) * r * 1.16], [high, thick * 1.1, Math.sin(a) * r, Math.cos(a) * r]], 6); });

const MAKE = {
  clump: (rnd, i) => clump(rnd, i === 2 ? 1 : 2, i === 0 ? 0.62 : 0.8),
  skirt: (rnd) => skirt(rnd),
  trunk: (rnd) => { const f = (k) => (a, i) => k * (1 + (i % 2 ? -0.05 : 0.05)); return rings([[0, f(1)], [0.07, f(0.74)], [0.2, f(0.58)], [0.55, f(0.48), 0.05, 0.02], [1, f(0.4), 0.02, -0.03]], 9); },
  root: () => { const f = (k, deep) => (a) => k * (1 + deep * Math.cos(a * 5)); return rings([[0, f(1, 0.34)], [0.1, f(0.74, 0.3)], [0.3, f(0.5, 0.16)], [0.6, f(0.4, 0.06)], [1, f(0.36, 0)]], 20); },
  log: () => spin(rings([[0, 0.8], [0.012, 0.93], [0.3, (a, i) => 1 - (i % 3 ? 0 : 0.05)], [0.7, (a, i) => 0.97 - (i % 4 ? 0 : 0.05)], [0.988, 0.93], [1, 0.8]], 11), Math.PI / 2, "x"),
  stone: (rnd) => hewn(rnd, 2.139, 0.7, 1.264, 0.2, 0.05),
  rock: (rnd, i) => rock(rnd, i === 1 ? 2 : 1),
  cliff: (rnd) => cliff(rnd),
  mountain: (rnd) => mountain(rnd),
  mound: (rnd) => dome(rnd, 0.1),
  swell: (rnd) => dome(rnd, 0.16),
  plank: (rnd) => hewn(rnd, 8.45, 0.29, 1.2, 0.22, 0.05),
  beam: (rnd) => hewn(rnd, 0.91, 1.1, 15.24, 0.13, 0.05),
  slab: (rnd) => { const list = []; for (let x = 0; x < 3; x++) for (let z = 0; z < 3; z++) list.push(move(hewn(rnd, 3.88, 0.3, 3.88, 0.2, 0.05), (x - 1) * 4, 0, (z - 1) * 4)); return join(...list); },
  cloud: (rnd) => { const list = [], n = 5; for (let i = 0; i < n; i++) { const k = i / (n - 1) - 0.5, r = mix(0.6, 0.26, Math.abs(k) * 2) * mix(0.85, 1.15, rnd()); list.push(move(size(clump(rnd, 2, 0.34), r * 1.35, r * 0.95, r), k * 2.1, 0, (rnd() - 0.5) * 0.3)); } return join(...list); },
  tuft: (rnd) => join(...Array.from({ length: 13 }, () => move(blade(rnd, mix(0.55, 1, rnd()), 0.055, mix(0.12, 0.42, rnd())), (rnd() - 0.5) * 0.34, 0, (rnd() - 0.5) * 0.34))),
  reed: (rnd) => join(...Array.from({ length: 11 }, () => move(blade(rnd, mix(0.6, 1, rnd()), 0.03, mix(0.05, 0.34, rnd())), (rnd() - 0.5) * 0.5, 0, (rnd() - 0.5) * 0.5))),
  hewn: (rnd) => hewn(rnd, 0.83, 1.58, 0.83, 0.13, 0.04),
  fir: (rnd, i) => firTree(rnd, i === 0 ? 5 : 4, 14),
  "far-fir": (rnd) => firTree(rnd, 3, 10),
  "leaf-tree": (rnd) => join(move(size(clump(rnd, 2, 0.7), 1, 0.85, 1), 0, 2.1, 0), move(size(clump(rnd, 2, 0.7), 0.7), 0.62, 1.55, 0.3), move(size(clump(rnd, 1, 0.7), 0.62), -0.6, 1.6, -0.25), move(size(clump(rnd, 1, 0.7), 0.6), -0.1, 1.45, 0.62), rings([[0, 0.2], [0.2, 0.13], [1.6, 0.1]], 7)),
  "dry-wall": (rnd) => { const list = []; for (let row = 0; row < 4; row++) { let x = -7 + rnd() * 0.4; while (x < 6.8) { const w = Math.min(mix(0.9, 2.1, rnd()), 7 - x + 0.2), h = row === 3 ? 0.72 : 0.9, d = mix(2.05, 1.35, row / 3) * mix(0.9, 1.05, rnd()); list.push(move(hewn(rnd, w * 0.98, h * mix(0.92, 1.06, rnd()), d, 0.2, 0.06), x + w / 2, row * 0.85 + h / 2, (rnd() - 0.5) * 0.16)); x += w; } } return join(...list); },
  tub: (rnd) => staves(rnd, true),
  jar: () => rings([[0, 0.55], [0.06, 0.66], [0.36, 1], [0.6, 0.92], [0.78, 0.56], [0.86, 0.5], [0.93, 0.62], [1, 0.62], [1, 0.42], [0.9, 0.4]], 14),
  "round-table": () => join(rings([[0.86, 0.96], [0.88, 1], [0.98, 1], [1, 0.97]], 18), rings([[0.1, 0.16], [0.4, 0.11], [0.88, 0.16]], 10), ...[0, 1, 2, 3].map((i) => move(spin(size(hewn(chance(`foot ${i}`), 1, 1, 1, 0.12, 0.02), 0.13, 0.12, 0.62), (i / 4) * TAU), Math.sin((i / 4) * TAU) * 0.32, 0.06, Math.cos((i / 4) * TAU) * 0.32))),
  stool: () => join(rings([[0.86, 0.94], [0.89, 1], [0.97, 1], [1, 0.95]], 14), ...legs(3, 0.6, 0, 0.88, 0.1)),
  flag: (rnd, i, was, line) => paving(line, 1),
  // hips, chest, then upper, lower and hand or foot of every limb
  "body-soft": (rnd, i, was) => limb(...was, [5, 4.2, 3.2, 3.2, 2.8, 3.2, 3.2, 2.8, 4, 4, 4.4, 4, 4, 4.4][i]),
  "body-softer": (rnd, i, was) => limb(...was, [4.4, 3.6, 3, 3, 2.7, 3, 3, 2.7, 3.6, 3.6, 4, 3.6, 3.6, 4][i]),
};

export function ownForms(kitForms, packMesh) {
  const forms = {}, files = new Map();
  for (const [kind, form] of Object.entries(kitForms)) {
    if (!MAKE[kind]) throw new Error(`site/worlds/shapes.mjs has no shape for the form "${kind}" of the world kit`);
    const lines = [];
    const shapes = form.shapes.map(([, was], i) => {
      const name = `own-${kind}-${i + 1}`, rnd = chance(name), line = form.outlines ? outline(chance(`line ${i}`)) : null; if (line) lines.push(line);
      const made = MAKE[kind](rnd, i, was, line), lo = [0, 1, 2].map((k) => Math.min(...made.p.map((v) => v[k]))), hi = [0, 1, 2].map((k) => Math.max(...made.p.map((v) => v[k])));
      const place = Float32Array.from(made.p.flatMap((v) => v.map((q, k) => ((q - lo[k]) / Math.max(1e-6, hi[k] - lo[k]) - 0.5) * was[k]))); // exactly the box the kit expects
      files.set(name, packMesh({ place, index: Uint32Array.from(made.t.flat()) }));
      return [name, was, made.t.length];
    });
    forms[kind] = { say: form.say, base: form.base, from: "own", shapes, ...(form.outlines ? { outlines: lines } : {}) };
  }
  return { forms, files };
}
export { clamp };
