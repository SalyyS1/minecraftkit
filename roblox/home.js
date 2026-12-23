const M_bodies_mjs = (() => { "use strict";
const CELL = 8, BIG = 600; // studs a field of the grid; parts that cover more fields than BIG are asked every time
const KIND = { block: 0, wedge: 1, corner: 2, cylinder: 3, ball: 4, head: 0, truss: 0, mesh: 0 };
const N = [0, 0, 0], P = [0, 0, 0]; // results of the last question, in the frame of the part
class Bodies {
constructor(parts, land = null, want = (p) => p.collide !== false) {
const list = [];
parts.forEach((p, i) => { if (want(p) && p.s) list.push(i); });
this.land = land; this.count = list.length; this.part = Int32Array.from(list); this.kind = new Uint8Array(list.length); this.place = new Float64Array(list.length * 3); this.turn = new Float64Array(list.length * 9); this.half = new Float64Array(list.length * 3);
this.lo = new Float64Array(list.length * 3); this.hi = new Float64Array(list.length * 3); this.climb = new Uint8Array(list.length); this.grid = new Map(); this.big = []; this.seen = new Uint32Array(list.length); this.asked = 0;
list.forEach((index, i) => {
const p = parts[index], s = p.box ?? p.s;
this.kind[i] = KIND[p.k] ?? 0; this.climb[i] = p.k === "truss" ? 1 : 0;
for (let k = 0; k < 3; k++) { this.place[i * 3 + k] = p.c[k]; this.half[i * 3 + k] = s[k] / 2; }
for (let k = 0; k < 9; k++) this.turn[i * 9 + k] = p.c[3 + k];
this.put(i);
});
}
put(i) { // box around the part, then into the fields it touches
const { place, turn, half, lo, hi } = this;
for (let k = 0; k < 3; k++) { const r = Math.abs(turn[i * 9 + k * 3]) * half[i * 3] + Math.abs(turn[i * 9 + k * 3 + 1]) * half[i * 3 + 1] + Math.abs(turn[i * 9 + k * 3 + 2]) * half[i * 3 + 2]; lo[i * 3 + k] = place[i * 3 + k] - r; hi[i * 3 + k] = place[i * 3 + k] + r; }
const x0 = Math.floor(lo[i * 3] / CELL), x1 = Math.floor(hi[i * 3] / CELL), z0 = Math.floor(lo[i * 3 + 2] / CELL), z1 = Math.floor(hi[i * 3 + 2] / CELL);
if ((x1 - x0 + 1) * (z1 - z0 + 1) > BIG) { this.big.push(i); return; }
for (let x = x0; x <= x1; x++) for (let z = z0; z <= z1; z++) { const key = x * 65536 + z; const field = this.grid.get(key); if (field) field.push(i); else this.grid.set(key, [i]); }
}
shift(i, x, y, z) {
if (!this.loose) this.loose = new Set();
if (!this.loose.has(i)) { this.loose.add(i); for (const field of this.grid.values()) { const at = field.indexOf(i); if (at >= 0) field.splice(at, 1); } if (!this.big.includes(i)) this.big.push(i); }
const to = [x, y, z]; for (let k = 0; k < 3; k++) { const d = to[k] - this.place[i * 3 + k]; this.place[i * 3 + k] = to[k]; this.lo[i * 3 + k] += d; this.hi[i * 3 + k] += d; }
}
near(x0, y0, z0, x1, y1, z1, each) {
const { lo, hi, seen } = this, turn = ++this.asked, ask = (i) => { if (seen[i] === turn) return; seen[i] = turn; const a = i * 3; if (lo[a] <= x1 && hi[a] >= x0 && lo[a + 1] <= y1 && hi[a + 1] >= y0 && lo[a + 2] <= z1 && hi[a + 2] >= z0) each(i); };
for (const i of this.big) ask(i);
for (let x = Math.floor(x0 / CELL), xe = Math.floor(x1 / CELL); x <= xe; x++) for (let z = Math.floor(z0 / CELL), ze = Math.floor(z1 / CELL); z <= ze; z++) { const field = this.grid.get(x * 65536 + z); if (field) for (const i of field) ask(i); }
}
ray(from, to) {
const dx = to[0] - from[0], dy = to[1] - from[1], dz = to[2] - from[2];
let best = null;
const test = (i) => {
const t = this.rayPart(i, from[0], from[1], from[2], dx, dy, dz);
if (t >= 0 && t <= 1 && (!best || t < best.t)) best = { t, part: this.part[i], body: i, n: this.outside(i) };
};
const long = Math.hypot(dx, dz), steps = Math.max(1, Math.ceil(long / 48));
for (let s = 0; s < steps; s++) {
const a = s / steps, b = (s + 1) / steps, xa = from[0] + dx * a, xb = from[0] + dx * b, ya = from[1] + dy * a, yb = from[1] + dy * b, za = from[2] + dz * a, zb = from[2] + dz * b;
this.near(Math.min(xa, xb), Math.min(ya, yb), Math.min(za, zb), Math.max(xa, xb), Math.max(ya, yb), Math.max(za, zb), test);
if (best && best.t <= b) break;
}
if (this.land) {
const all = Math.hypot(dx, dy, dz), n = Math.min(400, Math.ceil(all / 1.5)), end = best ? best.t : 1;
let last = this.land.solidAt(from[0], from[1], from[2]);
for (let s = 1; s <= n; s++) {
const t = s / n;
if (t > end + 1 / n) break;
const now = this.land.solidAt(from[0] + dx * t, from[1] + dy * t, from[2] + dz * t);
if (now >= 0.5 && last < 0.5) { const at = t - ((now - 0.5) / (now - last)) / n; if (!best || at < best.t) best = { t: at, part: -1, body: -1, n: this.slope(from[0] + dx * at, from[1] + dy * at, from[2] + dz * at) }; break; }
last = now;
}
}
return best;
}
slope(x, y, z) { const { land } = this, e = 1.5, n = [land.solidAt(x - e, y, z) - land.solidAt(x + e, y, z), land.solidAt(x, y - e, z) - land.solidAt(x, y + e, z), land.solidAt(x, y, z - e) - land.solidAt(x, y, z + e)], l = Math.hypot(...n) || 1; return n.map((v) => v / l); }
floor(x, y, z, up = 1.5, down = 60, land = true) { // land false: only parts
const top = y + up;
let best = null;
this.near(x, y - down, z, x, top, z, (i) => {
const t = this.rayPart(i, x, top, z, 0, -(up + down), 0);
if (t < 0 || t > 1) return;
const at = top - t * (up + down);
if (!best || at > best.y) { const n = this.outside(i); if (n[1] > 0.3) best = { y: at, part: this.part[i], body: i, n }; }
});
if (land && this.land) {
const g = this.land.groundBelow(x, top, z);
if (g && g.y > y - down && g.y < top - 0.001 && (!best || g.y > best.y)) best = { y: g.y, part: -1, body: -1, n: null, material: g.material };
}
return best;
}
rayPart(i, ox, oy, oz, dx, dy, dz) {
const { place, turn, half } = this, a = i * 3, b = i * 9, R = turn, px = ox - place[a], py = oy - place[a + 1], pz = oz - place[a + 2];
const x = R[b] * px + R[b + 3] * py + R[b + 6] * pz, y = R[b + 1] * px + R[b + 4] * py + R[b + 7] * pz, z = R[b + 2] * px + R[b + 5] * py + R[b + 8] * pz;
const u = R[b] * dx + R[b + 3] * dy + R[b + 6] * dz, v = R[b + 1] * dx + R[b + 4] * dy + R[b + 7] * dz, w = R[b + 2] * dx + R[b + 5] * dy + R[b + 8] * dz, hx = half[a], hy = half[a + 1], hz = half[a + 2], kind = this.kind[i];
let enter = -Infinity, leave = Infinity;
if (kind === 4) {
const r = hx * hx, A = u * u + v * v + w * w, B = x * u + y * v + z * w, C = x * x + y * y + z * z - r, D = B * B - A * C;
if (D < 0) return 2;
const t = (-B - Math.sqrt(D)) / A; if (t < 0) return C < 0 ? -1 : 2;
N[0] = x + u * t; N[1] = y + v * t; N[2] = z + w * t; return t;
}
const clip = (nx, ny, nz, d) => { const speed = nx * u + ny * v + nz * w, far = d - (nx * x + ny * y + nz * z); if (Math.abs(speed) < 1e-12) { if (far < 0) leave = -Infinity; return; } const t = far / speed; if (speed < 0) { if (t > enter) { enter = t; N[0] = nx; N[1] = ny; N[2] = nz; } } else if (t < leave) leave = t; };
clip(1, 0, 0, hx); clip(-1, 0, 0, hx);
if (kind === 3) {
const A = v * v + w * w, B = y * v + z * w, C = y * y + z * z - hy * hy, D = B * B - A * C;
if (A < 1e-12) { if (C > 0) return 2; } else { if (D < 0) return 2; const t = (-B - Math.sqrt(D)) / A; if (t > enter) { enter = t; N[0] = 0; N[1] = y + v * t; N[2] = z + w * t; } leave = Math.min(leave, (-B + Math.sqrt(D)) / A); }
} else {
clip(0, 1, 0, hy); clip(0, -1, 0, hy); clip(0, 0, 1, hz); clip(0, 0, -1, hz);
if (kind === 1) { const l = Math.hypot(hy, hz); clip(0, hz / l, -hy / l, 0); }
else if (kind === 2) { const l = Math.hypot(hy, hz), m = Math.hypot(hy, hx); clip(0, hz / l, hy / l, 0); clip(-hy / m, hx / m, 0, 0); }
}
return enter > leave || leave < 0 ? 2 : enter < 0 ? -1 : enter;
}
outside(i) { const R = this.turn, b = i * 9, l = Math.hypot(N[0], N[1], N[2]) || 1, x = N[0] / l, y = N[1] / l, z = N[2] / l; return [R[b] * x + R[b + 1] * y + R[b + 2] * z, R[b + 3] * x + R[b + 4] * y + R[b + 5] * z, R[b + 6] * x + R[b + 7] * y + R[b + 8] * z]; }
push(p, radius, hit = null, walls = false) {
let touched = false;
this.near(p[0] - radius, p[1] - radius, p[2] - radius, p[0] + radius, p[1] + radius, p[2] + radius, (i) => {
const depth = this.nearest(i, p[0], p[1], p[2], radius);
if (depth <= 0) return;
const n = this.outside(i);
if (walls && n[1] > 0.7) return;
touched = true;
let push = depth;
if (walls && Math.abs(n[1]) < 0.7) { const flat = Math.hypot(n[0], n[2]) || 1; push = depth / flat; p[0] += (n[0] / flat) * push * flat; p[2] += (n[2] / flat) * push * flat; } // a wall never lifts
else { p[0] += n[0] * push; p[1] += n[1] * push; p[2] += n[2] * push; }
if (hit) hit(this.part[i], n[0], n[1], n[2], i);
});
return touched;
}
nearest(i, ox, oy, oz, radius) {
const { place, turn, half } = this, a = i * 3, b = i * 9, R = turn, px = ox - place[a], py = oy - place[a + 1], pz = oz - place[a + 2], hx = half[a], hy = half[a + 1], hz = half[a + 2], kind = this.kind[i];
const x = R[b] * px + R[b + 3] * py + R[b + 6] * pz, y = R[b + 1] * px + R[b + 4] * py + R[b + 7] * pz, z = R[b + 2] * px + R[b + 5] * py + R[b + 8] * pz;
if (kind === 4) { const l = Math.hypot(x, y, z) || 1e-6; N[0] = x; N[1] = y; N[2] = z; return hx + radius - l; }
if (kind === 3) {
const r = Math.hypot(y, z) || 1e-6, cx = Math.max(-hx, Math.min(hx, x)), k = Math.min(1, hy / r);
if (cx === x && k === 1) { const side = hy - r, end = hx - Math.abs(x); if (side < end) { N[0] = 0; N[1] = y; N[2] = z; return side + radius; } N[0] = Math.sign(x) || 1; N[1] = N[2] = 0; return end + radius; }
N[0] = x - cx; N[1] = y - y * k; N[2] = z - z * k; return radius - Math.hypot(N[0], N[1], N[2]);
}
P[0] = Math.max(-hx, Math.min(hx, x)); P[1] = Math.max(-hy, Math.min(hy, y)); P[2] = Math.max(-hz, Math.min(hz, z));
if (kind === 1 || kind === 2) {
const l = Math.hypot(hy, hz), m = Math.hypot(hy, hx), planes = kind === 1 ? [[0, hz / l, -hy / l]] : [[0, hz / l, hy / l], [-hy / m, hx / m, 0]];
let inside = P[0] === x && P[1] === y && P[2] === z, least = Infinity, way = null;
for (let round = 0; round < 3; round++) for (const n of planes) { const d = P[0] * n[0] + P[1] * n[1] + P[2] * n[2]; if (d > 1e-9) { P[0] = Math.max(-hx, Math.min(hx, P[0] - n[0] * d)); P[1] = Math.max(-hy, Math.min(hy, P[1] - n[1] * d)); P[2] = Math.max(-hz, Math.min(hz, P[2] - n[2] * d)); inside = false; } else if (inside && -d < least) { least = -d; way = n; } }
if (inside) { const boxes = [[hx - Math.abs(x), [Math.sign(x) || 1, 0, 0]], [hy + y, [0, -1, 0]], [hz - Math.abs(z), [0, 0, Math.sign(z) || 1]]]; for (const [d, n] of boxes) if (d < least) { least = d; way = n; } [N[0], N[1], N[2]] = way; return least + radius; }
} else if (P[0] === x && P[1] === y && P[2] === z) { // the middle is inside: out through the nearest side
const dx = hx - Math.abs(x), dy = hy - Math.abs(y), dz = hz - Math.abs(z); N[0] = N[1] = N[2] = 0;
if (dx <= dy && dx <= dz) { N[0] = Math.sign(x) || 1; return dx + radius; }
if (dy <= dz) { N[1] = Math.sign(y) || 1; return dy + radius; }
N[2] = Math.sign(z) || 1; return dz + radius;
}
N[0] = x - P[0]; N[1] = y - P[1]; N[2] = z - P[2];
return radius - Math.hypot(N[0], N[1], N[2]);
}
}
return { Bodies };
})();
const M_maths_mjs = (() => { "use strict";
const clamp = (v, lo = 0, hi = 1) => (v < lo ? lo : v > hi ? hi : v);
const mix = (a, b, t) => a + (b - a) * t;
const smooth = (a, b, v) => { const t = clamp((v - a) / (b - a)); return t * t * (3 - 2 * t); };
const toLinear = (v) => (v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4);
const toShown = (v) => (v <= 0.0031308 ? v * 12.92 : 1.055 * v ** (1 / 2.4) - 0.055);
const lin3 = (c) => [toLinear(c[0]), toLinear(c[1]), toLinear(c[2])];
const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const add = (a, b, s = 1) => [a[0] + b[0] * s, a[1] + b[1] * s, a[2] + b[2] * s];
const length = (a) => Math.hypot(a[0], a[1], a[2]);
const unit = (a) => { const l = length(a) || 1; return [a[0] / l, a[1] / l, a[2] / l]; };
function numbers(seed = 1) {
let s = seed >>> 0 || 1;
return () => {
s = (s + 0x6d2b79f5) >>> 0;
let t = Math.imul(s ^ (s >>> 15), 1 | s);
t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
};
}
function hash(x, y = 0, z = 0) {
let h = Math.imul(x | 0, 374761393) ^ Math.imul(y | 0, 668265263) ^ Math.imul(z | 0, 2147483647);
h = Math.imul(h ^ (h >>> 13), 1274126177);
h = Math.imul(h ^ (h >>> 16), 2246822519);
return ((h ^ (h >>> 13)) >>> 0) / 4294967296;
}
function hsv(r, g, b) {
const hi = Math.max(r, g, b), lo = Math.min(r, g, b), d = hi - lo;
const h = d === 0 ? 0 : hi === r ? ((g - b) / d + 6) % 6 : hi === g ? (b - r) / d + 2 : (r - g) / d + 4;
return [h * 60, hi === 0 ? 0 : d / hi, hi];
}
function cloudTile(n = 256) {
const out = new Float32Array(n * n), at = (x, y, s, seed) => { let h = Math.imul(((x % s) + s) % s, 374761393) ^ Math.imul(((y % s) + s) % s, 668265263) ^ Math.imul(seed + 1, 1442695040); h = Math.imul(h ^ (h >>> 13), 1274126177); return ((h ^ (h >>> 16)) >>> 0) / 4294967296; };
let sum = 0;
for (let o = 0, cells = 32, a = 1; o < 3; o++, cells *= 2, a *= 0.45) {
sum += a;
for (let y = 0; y < n; y++) {
const v = (y / n) * cells, j = Math.floor(v), fv = v - j, s = fv * fv * (3 - 2 * fv);
for (let x = 0; x < n; x++) {
const u = (x / n) * cells, i = Math.floor(u), fu = u - i, t = fu * fu * (3 - 2 * fu), p = at(i, j, cells, o) + (at(i + 1, j, cells, o) - at(i, j, cells, o)) * t, q = at(i, j + 1, cells, o) + (at(i + 1, j + 1, cells, o) - at(i, j + 1, cells, o)) * t;
out[y * n + x] += (p + (q - p) * s) * a;
}
}
}
for (let i = 0; i < out.length; i++) out[i] /= sum;
return { data: out, n };
}
return { add, clamp, cloudTile, cross, dot, hash, hsv, length, lin3, mix, numbers, smooth, sub, toLinear, toShown, unit };
})();
const M_letters_mjs = (() => { "use strict";
const { clamp } = M_maths_mjs;
const P = {
A: [8, "M0 0L4 10L8 0M1.4 3.4L6.6 3.4"], B: [6.4, "M0 0L0 10L3.2 10o3.2 7.6 2.7 2.4 90 -90L0 5.2M3.2 5.2L3.6 5.2o3.6 2.6 2.8 2.6 90 -90L0 0"], C: [7.8, "O4.5 5 4.5 5 46 314"],
D: [7.6, "M0 0L0 10L2.8 10o2.8 5 4.8 5 90 -90L0 0"], E: [5.8, "M5.6 10L0 10L0 0L5.8 0M0 5.2L5 5.2"], F: [5.4, "M5.4 10L0 10L0 0M0 5L4.8 5"], G: [8.6, "O4.5 5 4.5 5 46 322L8.5 4.7L5 4.7"],
H: [7, "M0 0L0 10M7 0L7 10M0 5.2L7 5.2"], I: [0, "M0 0L0 10"], J: [4.6, "M4.6 10L4.6 3o2.3 2.9 2.3 2.9 0 -165"], K: [6.6, "M0 0L0 10M6.2 10L.2 4.2M2.4 6.3L6.6 0"], L: [5.4, "M0 10L0 0L5.4 0"],
M: [8.6, "M0 0L0 10L4.3 3.6L8.6 10L8.6 0"], N: [7.2, "M0 0L0 10L7.2 0L7.2 10"], O: [9, "O4.5 5 4.5 5 0 360"], P: [6.1, "M0 0L0 10L3.2 10o3.2 7.1 2.9 2.9 90 -90L0 4.2"], Q: [9, "O4.5 5 4.5 5 0 360M5.8 2.6L8.8 -.6"],
R: [6.6, "M0 0L0 10L3.2 10o3.2 7.2 2.8 2.8 90 -90L0 4.4M3.2 4.4L6.6 0"], S: [6.2, "M5.8 8.3C5.2 9.6 4.2 10 3.1 10C1.4 10 .3 9 .3 7.6C.3 5.9 1.7 5.5 3.1 5.1C4.7 4.7 6.1 4.2 6.1 2.6C6.1 1 4.8 0 3.1 0C1.6 0 .5 .6 0 2"],
T: [7, "M0 10L7 10M3.5 10L3.5 0"], U: [7, "M0 10L0 3.4o3.5 3.4 3.5 3.4 180 360L7 10"], V: [7.6, "M0 10L3.8 0L7.6 10"], W: [11, "M0 10L2.6 0L5.5 8.6L8.4 0L11 10"], X: [7, "M0 0L7 10M0 10L7 0"], Y: [7, "M0 10L3.5 4.8L7 10M3.5 4.8L3.5 0"], Z: [6.6, "M0 10L6.6 10L0 0L6.6 0"],
a: [5.8, "O2.9 3.5 2.9 3.5 0 360M5.8 7L5.8 0"], b: [5.8, "O2.9 3.5 2.9 3.5 0 360M0 10.4L0 0"], c: [5.2, "O2.9 3.5 2.9 3.5 46 314"], d: [5.8, "O2.9 3.5 2.9 3.5 0 360M5.8 10.4L5.8 0"], e: [5.9, "M.1 3.6L5.9 3.6o2.95 3.5 2.95 3.5 4 318"],
f: [3.4, "M3.9 10C2.2 10.8 1.3 9.8 1.3 8.2L1.3 0M0 6.6L3.4 6.6"], g: [5.8, "O2.9 3.5 2.9 3.5 0 360M5.8 7L5.8 -.6o2.9 -.6 2.9 2.6 0 -150"], h: [5.4, "M0 10.4L0 0M0 4.2o2.7 4.3 2.7 2.7 180 0L5.4 0"], i: [0, "M0 7L0 0M0 9.9L0 10"],
j: [1.6, "M1.6 7L1.6 -1.2C1.6 -2.6 .8 -3.2 -.4 -3M1.6 9.9L1.6 10"], k: [5, "M0 10.4L0 0M4.6 7L.1 2.8M1.8 4.3L5 0"], l: [1.2, "M0 10.4L0 1.5C0 .4 .5 0 1.3 0"], m: [8.8, "M0 7L0 0M0 4.6o2.2 4.7 2.2 2.3 180 0L4.4 0M4.4 4.6o6.6 4.7 2.2 2.3 180 0L8.8 0"],
n: [5.4, "M0 7L0 0M0 4.2o2.7 4.3 2.7 2.7 180 0L5.4 0"], o: [6, "O3 3.5 3 3.5 0 360"], p: [5.8, "O2.9 3.5 2.9 3.5 0 360M0 7L0 -3"], q: [5.8, "O2.9 3.5 2.9 3.5 0 360M5.8 7L5.8 -3"], r: [3.6, "M0 7L0 0M0 4.2C.4 6.2 1.8 7.2 3.7 6.9"],
s: [4.6, "M4.3 5.9C3.9 6.7 3.1 7 2.3 7C1.1 7 .3 6.3 .3 5.3C.3 4.2 1.2 3.9 2.3 3.6C3.5 3.3 4.5 2.9 4.5 1.8C4.5 .7 3.5 0 2.3 0C1.2 0 .4 .4 0 1.3"], t: [3.5, "M1.3 9L1.3 1.9C1.3 .4 2.2 -.2 3.6 .2M0 6.6L3.4 6.6"], u: [5.4, "M0 7L0 2.7o2.7 2.7 2.7 2.7 180 360M5.4 7L5.4 0"],
v: [5.6, "M0 7L2.8 0L5.6 7"], w: [8.4, "M0 7L2.1 0L4.2 6L6.3 0L8.4 7"], x: [5.2, "M0 0L5.2 7M0 7L5.2 0"], y: [5.6, "M0 7L2.8 .2M5.6 7L2.2 -1.6C1.8 -2.7 1 -3.1 0 -2.9"], z: [5, "M0 7L5 7L0 0L5 0"],
0: [6.4, "O3.2 5 3.2 5 0 360"], 1: [3, "M0 7.8L3 10L3 0"], 2: [6.2, "M.2 7.6C.4 9.2 1.6 10 3 10C4.7 10 5.9 8.9 5.9 7.3C5.9 5.4 4.4 4.3 0 0L6.2 0"], 3: [5.9, "M.2 8.4C.8 9.5 1.8 10 2.9 10C4.5 10 5.5 9 5.5 7.6C5.5 6.2 4.4 5.4 2.4 5.4C4.6 5.4 5.9 4.3 5.9 2.7C5.9 1.1 4.6 0 2.9 0C1.5 0 .5 .6 0 1.9"],
4: [6.8, "M5 0L5 10L0 3L6.8 3"], 5: [5.9, "M5.4 10L1 10L.5 5.6C1.2 6.1 2 6.4 2.9 6.4C4.7 6.4 5.9 5.1 5.9 3.2C5.9 1.3 4.6 0 2.8 0C1.5 0 .5 .6 0 1.7"], 6: [6.2, "O3.1 3.1 3.1 3.1 0 360M0 3.3C0 7.2 1.8 9.6 5 10"], 7: [6, "M0 10L6 10L2.2 0"], 8: [6, "O3 7.6 2.5 2.4 0 360O3 2.6 3 2.6 0 360"], 9: [6.2, "O3.1 6.9 3.1 3.1 0 360M6.2 6.7C6.2 2.8 4.4 .4 1.2 0"],
".": [0, "M0 0L0 .1"], ",": [0.6, "M.5 .2L-.2 -1.8"], "!": [0, "M0 10L0 3.2M0 0L0 .1"], "?": [5.3, "M0 8C.4 9.3 1.4 10 2.7 10C4.3 10 5.3 9 5.3 7.6C5.3 5.6 2.6 5.4 2.6 3M2.6 0L2.6 .1"], ":": [0, "M0 5.8L0 5.9M0 0L0 .1"], ";": [0.6, "M.4 5.8L.4 5.9M.5 .2L-.2 -1.8"],
"'": [0, "M0 10L0 7.6"], '"': [2, "M0 10L0 7.6M2 10L2 7.6"], "-": [3.8, "M0 4L3.8 4"], _: [6, "M0 -1.4L6 -1.4"], "+": [6, "M0 4.2L6 4.2M3 1.2L3 7.2"], "=": [6, "M0 5.6L6 5.6M0 2.8L6 2.8"], "/": [4.4, "M0 -1L4.4 10.6"], "\\": [4.4, "M0 10.6L4.4 -1"],
"(": [2, "M2.2 11C-.6 7.6 -.6 2 2.2 -1.4"], ")": [2, "M0 11C2.8 7.6 2.8 2 0 -1.4"], "[": [2, "M2.2 11L0 11L0 -1.4L2.2 -1.4"], "]": [2, "M0 11L2.2 11L2.2 -1.4L0 -1.4"], "{": [2.6, "M2.6 11C.6 11 1.8 5.4 0 4.8C1.8 4.2 .6 -1.4 2.6 -1.4"], "}": [2.6, "M0 11C2 11 .8 5.4 2.6 4.8C.8 4.2 2 -1.4 0 -1.4"],
"<": [5, "M5 7.6L0 4.2L5 .8"], ">": [5, "M0 7.6L5 4.2L0 .8"], "*": [4.2, "M2.1 10L2.1 5.6M.1 8.9L4.1 6.7M4.1 8.9L.1 6.7"], "&": [7.6, "M7.6 0L1.7 6.6C.6 8 1.1 10 3 10C4.8 10 5.4 8 4.2 6.7C3.4 5.8 0 5 0 2.6C0 1 1.2 0 3 0C5.4 0 6.8 1.8 7.2 4.4"],
"%": [8.2, "O1.7 7.9 1.7 2.1 0 360O6.5 2.1 1.7 2.1 0 360M6.6 10L1.6 0"], $: [6.2, "M5.8 8C5.2 9 4.2 9.3 3.1 9.3C1.4 9.3 .3 8.6 .3 7.3C.3 5.8 1.7 5.4 3.1 5.1C4.7 4.7 6.1 4.2 6.1 2.8C6.1 1.4 4.8 .7 3.1 .7C1.6 .7 .5 1.1 0 2.3M3.1 11L3.1 -1"],
"#": [7.6, "M1.6 0L2.8 10M5 0L6.2 10M0 6.8L7.6 6.8M0 3.2L7.2 3.2"], "@": [10, "O5 4.4 4.9 5.4 -40 -320O5 4.4 2 2.2 0 360M7 6.6L7 3.6C7 2 9.4 1.9 9.9 4.4"], "^": [5, "M0 7L2.5 10L5 7"], "~": [6.4, "M0 4C1.2 5.6 2.4 5.2 3.2 4.4C4 3.6 5.2 3.2 6.4 4.8"], "|": [0, "M0 -2L0 11"], "`": [1.4, "M0 10.4L1.4 8.8"],
"•": [1, "M.5 4.4L.5 4.5"], "×": [5, "M0 1.6L5 6.6M0 6.6L5 1.6"], "–": [5.6, "M0 4L5.6 4"], "—": [8, "M0 4L8 4"], "…": [6, "M0 0L0 .1M3 0L3 .1M6 0L6 .1"], "✓": [7.4, "M0 4L2.6 .8L7.4 8"], "✔": [7.4, "M0 4L2.6 .8L7.4 8"], "✕": [6, "M0 1L6 8M0 8L6 1"], "→": [8, "M0 4.4L8 4.4M4.8 7.6L8 4.4L4.8 1.2"], "←": [8, "M8 4.4L0 4.4M3.2 7.6L0 4.4L3.2 1.2"],
"↑": [6, "M3 0L3 9M0 6L3 9L6 6"], "↓": [6, "M3 9L3 0M0 3L3 0L6 3"], "▶": [6, "M0 1L6 4.6L0 8.2L0 1M1.4 3L1.4 6.2L4 4.6"], "∞": [10, "O2.4 4.4 2.4 2.4 0 360O7.6 4.4 2.4 2.4 0 360"], "★": [9, "M4.5 9.4L5.8 6.1L9.2 5.9L6.5 3.7L7.4 .4L4.5 2.3L1.6 .4L2.5 3.7L-.2 5.9L3.2 6.1L4.5 9.4M4.5 8L4.5 3.4M4 7L4 3M5 7L5 3M2 5L7 5M2 4.6L7 4.6M3 3.6L6 3.6M2.6 2L4.4 3.4L6.4 2"], "☆": [9, "M4.5 9.4L5.8 6.1L9.2 5.9L6.5 3.7L7.4 .4L4.5 2.3L1.6 .4L2.5 3.7L-.2 5.9L3.2 6.1L4.5 9.4"],
"♥": [8, "M4 1L.6 4.8C-1 7.4 2.4 9.8 4 7.2C5.6 9.8 9 7.4 7.4 4.8L4 1M4 2.4L4 6.4M3 3.4L3 7M5 3.4L5 7M2 4.4L6 4.4M1.6 5.6L6.4 5.6M1.6 7L2.6 7M5.4 7L6.4 7"], "°": [2.4, "O1.2 8.8 1.2 1.2 0 360"], "€": [6.8, "O4.6 5 4 5 46 314M-.4 6L4.6 6M-.4 4L4.2 4"], "£": [6, "M5.6 8.6C4.8 10.4 1.8 10.4 1.8 7.4L1.8 3C1.8 1.4 1.2 .4 0 0L6 0M0 5L4.4 5"],
đ: [6.4, "O2.9 3.5 2.9 3.5 0 360M5.8 10.4L5.8 0M3.6 8.8L7.4 8.8"], Đ: [8, "M.6 0L.6 10L3.4 10o3.4 5 4.8 5 90 -90L.6 0M-.8 5.2L3.6 5.2"], ß: [5.6, "M0 0L0 7.6C0 11 5 11 5 8C5 6.4 3.4 6 3.4 5.4C3.4 4.6 5.8 4 5.8 2C5.8 .4 4 -.4 2.4 .4"], ø: [6, "O3 3.5 3 3.5 0 360M.6 -.4L5.4 7.4"], Ø: [9, "O4.5 5 4.5 5 0 360M1 -.6L8 10.6"], ı: [0, "M0 7L0 0"], æ: [9.4, "O2.6 3.5 2.6 3.5 0 360M5.2 7L5.2 0M5.2 3.6L9.6 3.6o7.4 3.5 2.2 3.5 4 318"],
};
const MARK = {
"\u0300": "M-1.4 1.9L.6 .3", "\u0301": "M1.4 1.9L-.6 .3", "\u0302": "M-1.8 .3L0 1.9L1.8 .3", "\u0303": "M-2 .6C-1 2.2 0 1.4 0 1.1C0 .8 1 0 2 1.6", "\u0306": "M-1.8 1.8C-1.2 0 1.2 0 1.8 1.8", "\u0307": "M0 1L0 1.1",
"\u0308": "M-1.4 1L-1.4 1.1M1.4 1L1.4 1.1", "\u0309": "M-1 1.8C.4 2.8 1.6 1.4 0 .4", "\u030a": "O0 1.2 1 1 0 360", "\u030c": "M-1.8 1.9L0 .3L1.8 1.9", "\u0304": "M-1.8 1L1.8 1",
};
const shapes = new Map();
function lines(path) { // path text -> list of short straight pieces
if (shapes.has(path)) return shapes.get(path);
const out = [];
let x = 0, y = 0;
const line = (a, b) => { out.push([x, y, a, b]); x = a; y = b; };
for (const [, kind, rest] of path.matchAll(/([MLCOo])([^MLCOo]*)/g)) {
const n = (rest.match(/-?(?:\d+\.?\d*|\.\d+)/g) ?? []).map(Number);
if (kind === "M") [x, y] = n; else if (kind === "L") line(n[0], n[1]);
else if (kind === "C") { const sx = x, sy = y; for (let i = 1; i <= 8; i++) { const t = i / 8, u = 1 - t; line(u ** 3 * sx + 3 * u * u * t * n[0] + 3 * u * t * t * n[2] + t ** 3 * n[4], u ** 3 * sy + 3 * u * u * t * n[1] + 3 * u * t * t * n[3] + t ** 3 * n[5]); } }
else {
const [cx, cy, rx, ry, a, b] = n, steps = Math.max(4, Math.ceil(Math.abs(b - a) / 18));
for (let i = 0; i <= steps; i++) { const t = ((a + ((b - a) * i) / steps) * Math.PI) / 180, px = cx + rx * Math.cos(t), py = cy + ry * Math.sin(t); if (i === 0 && kind === "O") { x = px; y = py; } else line(px, py); }
}
}
shapes.set(path, out);
return out;
}
const glyphs = new Map();
function glyph(char) { // one letter with its accents: width and pieces
if (glyphs.has(char)) return glyphs.get(char);
let done = null;
if (P[char]) done = { w: P[char][0], lines: lines(P[char][1]) };
else {
const [base, ...marks] = char.normalize("NFD");
if (P[base] && marks.length) {
const tall = base >= "A" && base <= "Z", w = P[base][0], list = (base === "i" || base === "j" ? lines(P.ı[1]).map((l) => l.map((v, i) => (i % 2 ? v : v + (base === "j" ? 1.6 : 0)))) : lines(P[base][1])).slice();
let foot = tall ? 11.2 : "bdfhklt".includes(base) ? 11.4 : 8.2;
for (const mark of marks) {
if (mark === "\u0323") list.push([w / 2, -2.2, w / 2, -2.1]);
else if (mark === "\u031b") list.push([w - 0.3, tall ? 8.8 : 6, w + 1, tall ? 9.8 : 7], [w + 1, tall ? 9.8 : 7, w + 1.1, tall ? 11 : 8.2]);
else if (mark === "\u0327") list.push([w / 2, 0, w / 2 - 0.2, -1.2], [w / 2 - 0.2, -1.2, w / 2 + 0.7, -2]);
else if (MARK[mark]) { for (const [a, b, c, d] of lines(MARK[mark])) list.push([a + w / 2, b + foot, c + w / 2, d + foot]); foot += 2.3; }
}
done = { w, lines: list };
}
}
if (!done) done = char.trim() === "" ? { w: 1.4, lines: [], space: true } : { w: 6, lines: lines("M0 1L6 1L6 8L0 8L0 1") }; // a picture sign we do not know: an empty box
glyphs.set(char, done);
return done;
}
function fontLook(name = "", bold = false) {
const n = name.toLowerCase().replace(/[^a-z0-9]/g, "");
let pen = 0.55, wide = 1, slant = 0;
if (/fredoka|luckiest|baloo|grandstander|patrick/.test(n)) { pen = 0.98; wide = 0.95; } else if (/bangers|titan|bungee|creepster|denk|knewave|permanent/.test(n)) { pen = 1; slant = /bangers/.test(n) ? 0.12 : 0; }
else if (/black|heavy/.test(n)) pen = 1.05; else if (/gotham|builder|montserrat|nunito|rubik|poppins|ubuntu/.test(n)) pen = 0.66; else if (/light|thin/.test(n)) pen = 0.36;
if (/oswald|condensed|extended|arial|sourcesans/.test(n)) wide = /oswald|condensed/.test(n) ? 0.8 : 0.94;
if (bold) pen = Math.max(pen, 0.92);
return { pen, wide, slant };
}
const GAP = 2.1; // room between letters, on the grid
function widthOf(text, look) { let w = 0; for (const c of text.normalize("NFC")) w += glyph(c).w * look.wide + GAP + look.pen * 0.6; return Math.max(0, w - GAP - look.pen * 0.6) + look.pen * 2; }
const textWidth = (text, size, look = fontLook()) => (widthOf(text, look) * size * 0.7) / 10;
const blank = (w, h, color = [0, 0, 0, 0]) => {
w = Math.max(1, Math.round(w)); h = Math.max(1, Math.round(h));
const data = new Uint8ClampedArray(w * h * 4);
if (color[3] || color[0]) for (let i = 0; i < data.length; i += 4) { data[i] = color[0]; data[i + 1] = color[1]; data[i + 2] = color[2]; data[i + 3] = color[3] ?? 255; }
return { w, h, data };
};
function put(image, i, color, a) { // colour over what is there
const d = image.data, under = d[i + 3] / 255, all = a + under * (1 - a);
if (all <= 0) return;
for (let c = 0; c < 3; c++) d[i + c] = (color[c] * a + d[i + c] * under * (1 - a)) / all;
d[i + 3] = all * 255;
}
function breakLines(text, size, width, look, wrap) {
const out = [];
for (const line of text.split(/\r?\n/)) {
if (!wrap) { out.push(line); continue; }
let now = "";
for (const word of line.split(/ +/)) { const next = now ? now + " " + word : word; if (now && textWidth(next, size, look) > width) { out.push(now); now = word; } else now = next; }
out.push(now);
}
return out;
}
function write(image, text, options) {
const { x = 0, y = 0, w = image.w, h = image.h, color = [255, 255, 255], alpha = 1, ax = "Center", ay = "Center", wrap = false, line = null } = options;
const look = options.look ?? fontLook(options.font, options.bold);
let size = options.size ?? 24, rows;
const spare = line ? line.w * 2 : 0;
if (options.scaled) {
let lo = 1, hi = Math.min(options.most || 1e4, h * 1.12);
const fits = (s) => { const r = breakLines(text, s, w - spare, look, wrap); return r.length * s <= h * (r.length > 1 ? 1 : 1.12) && r.every((l) => textWidth(l, s, look) <= w - spare); };
for (let i = 0; i < 14; i++) { const m = (lo + hi) / 2; if (fits(m)) lo = m; else hi = m; }
size = lo;
}
rows = breakLines(text, size, w - spare, look, wrap);
const unit = (size * 0.7) / 10, tall = rows.length * size, top = ay === "Top" ? y : ay === "Bottom" ? y + h - tall : y + (h - tall) / 2;
const cover = new Float32Array(image.w * image.h), edge = line ? new Float32Array(image.w * image.h) : null;
let x0 = image.w, x1 = 0, y0 = image.h, y1 = 0;
const stroke = (list, r, ax1, ay1, bx, by) => { // a line with a round pen: distance of every pixel to it
const lx = Math.max(0, Math.floor(Math.min(ax1, bx) - r - 1)), rx = Math.min(image.w - 1, Math.ceil(Math.max(ax1, bx) + r + 1)), ty = Math.max(0, Math.floor(Math.min(ay1, by) - r - 1)), ly = Math.min(image.h - 1, Math.ceil(Math.max(ay1, by) + r + 1));
if (lx < x0) x0 = lx; if (rx > x1) x1 = rx; if (ty < y0) y0 = ty; if (ly > y1) y1 = ly;
const dx = bx - ax1, dy = by - ay1, l = dx * dx + dy * dy || 1e-9;
for (let py = ty; py <= ly; py++) for (let px = lx, i = py * image.w + lx; px <= rx; px++, i++) {
const ux = px + 0.5 - ax1, uy = py + 0.5 - ay1, t = clamp((ux * dx + uy * dy) / l), ex = ux - t * dx, ey = uy - t * dy, c = r + 0.5 - Math.sqrt(ex * ex + ey * ey);
if (c > 0) { const v = c > 1 ? 1 : c; if (v > list[i]) list[i] = v; }
}
};
rows.forEach((row, k) => {
const wide = textWidth(row, size, look), left = ax === "Left" ? x : ax === "Right" ? x + w - wide : x + (w - wide) / 2, base = top + k * size + size * 0.82;
let at = left + look.pen * unit;
for (const c of row.normalize("NFC")) {
const g = glyph(c);
for (const [a, b, e, f] of g.lines) {
const p = [at + (a * look.wide + b * look.slant) * unit, base - b * unit, at + (e * look.wide + f * look.slant) * unit, base - f * unit];
stroke(cover, Math.max(0.35, look.pen * unit), ...p);
if (edge) stroke(edge, Math.max(0.35, look.pen * unit) + line.w, ...p);
}
at += (g.w * look.wide + GAP + look.pen * 0.6) * unit;
}
});
for (let py = y0; py <= y1; py++) for (let px = x0, i = py * image.w + x0; px <= x1; px++, i++) {
if (edge && edge[i] > 0) put(image, i * 4, line.color, edge[i] * (line.alpha ?? 1));
if (cover[i] > 0) put(image, i * 4, color, cover[i] * alpha);
}
return { size, rows, width: Math.max(...rows.map((r) => textWidth(r, size, look))) };
}
function box(image, { x, y, w, h, color, alpha = 1, round = 0, line = null, turn = 0 }) {
const cx = x + w / 2, cy = y + h / 2, out = line ? line.w : 0, r = Math.min(round, w / 2, h / 2), c = Math.cos((-turn * Math.PI) / 180), s = Math.sin((-turn * Math.PI) / 180);
const reach = turn ? Math.hypot(w, h) / 2 + out + 1 : 0, x0 = Math.max(0, Math.floor(turn ? cx - reach : x - out - 1)), x1 = Math.min(image.w - 1, Math.ceil(turn ? cx + reach : x + w + out + 1)), y0 = Math.max(0, Math.floor(turn ? cy - reach : y - out - 1)), y1 = Math.min(image.h - 1, Math.ceil(turn ? cy + reach : y + h + out + 1));
for (let py = y0; py <= y1; py++) for (let px = x0, i = (py * image.w + x0) * 4; px <= x1; px++, i += 4) {
const ux = px + 0.5 - cx, uy = py + 0.5 - cy, dx = Math.abs(ux * c - uy * s) - w / 2 + r, dy = Math.abs(ux * s + uy * c) - h / 2 + r;
const d = Math.hypot(Math.max(dx, 0), Math.max(dy, 0)) + Math.min(Math.max(dx, dy), 0) - r;
if (line && d < out + 0.5) { const a = clamp(out + 0.5 - d) * clamp(d + 0.5) * (line.alpha ?? 1); if (a > 0) put(image, i, line.color, a); }
const a = clamp(0.5 - d) * alpha;
if (a > 0) put(image, i, color, a);
}
}
function paintBoard(entry, most = 512) {
const [pw, ph] = entry.px, scale = Math.min(1.5, most / Math.max(pw, ph)), w = Math.max(2, Math.round(pw * scale)), h = Math.max(2, Math.round(ph * scale)), image = blank(w, h), bytes = (c) => c.map((v) => v * 255);
for (const item of entry.items ?? []) {
const place = { x: item.x * scale, y: item.y * scale, w: item.w * scale, h: item.h * scale };
const line = item.line && item.line.t < 0.98 ? { color: bytes(item.line.rgb), alpha: 1 - item.line.t, w: item.line.w * scale } : null;
if (item.k === "box") box(image, { ...place, color: bytes(item.rgb), alpha: 1 - item.t, round: (item.round ?? 0) * scale, turn: item.turn ?? 0, line });
else if (item.k === "text") write(image, item.say, { ...place, color: bytes(item.rgb), alpha: 1 - item.t, size: item.px * scale, scaled: !item.px, most: (item.most ?? 0) * scale, font: item.font, bold: item.bold, ax: item.ax, ay: item.ay, wrap: item.wrap, line });
else if (item.k === "image") box(image, { ...place, color: bytes(item.rgb.map((v) => v * 0.8 + 0.1)), alpha: (1 - item.t) * 0.35, round: Math.min(place.w, place.h) * 0.12 }); // a picture from the internet: only its place
}
return image;
}
return { blank, box, fontLook, paintBoard, textWidth, write };
})();
const M_decals_mjs = (() => { "use strict";
const { blank, box: drawBox } = M_letters_mjs;
function decalImage(tex) {
const name = tex.toLowerCase();
if (name.endsWith("face.png")) {
const image = blank(128, 128), black = [12, 12, 14];
drawBox(image, { x: 41, y: 38, w: 11, h: 25, color: black, round: 6 }); drawBox(image, { x: 76, y: 38, w: 11, h: 25, color: black, round: 6 });
for (let i = 0; i <= 26; i++) { const a = Math.PI * (0.13 + (0.74 * i) / 26), w = 3 + 4.4 * Math.sin((i / 26) * Math.PI); drawBox(image, { x: 64 + Math.cos(a) * 31 - w, y: 62 + Math.sin(a) * 25 - w, w: w * 2, h: w * 2, color: black, round: w }); }
return image;
}
if (name.includes("stud")) { const image = blank(64, 64, [150, 150, 150, 255]); for (const [x, y] of [[16, 16], [48, 16], [16, 48], [48, 48]]) { drawBox(image, { x: x - 10, y: y - 9, w: 21, h: 21, color: [96, 96, 96], alpha: 0.8, round: 11 }); drawBox(image, { x: x - 10, y: y - 11, w: 20, h: 20, color: [176, 176, 176], round: 10 }); } return image; }
if (name.startsWith("rbxasset:") && (name.includes("checker") || name.includes("grid"))) { const image = blank(64, 64, [235, 235, 235, 255]); drawBox(image, { x: 0, y: 0, w: 32, h: 32, color: [150, 150, 150] }); drawBox(image, { x: 32, y: 32, w: 32, h: 32, color: [150, 150, 150] }); return image; }
return null;
}
return { decalImage };
})();
const M_light_mjs = (() => { "use strict";
const { clamp, lin3, mix, smooth } = M_maths_mjs;
const SUN = 0.36, MOON = 0.075, LAMP = 0.73;
const DAY = [
[0, 0.23, 0.45, 0.525], [2, 0.19, 0.405, 0.48], [5, 0.17, 0.38, 0.475], [8, 0.14, 0.39, 0.53], [12, 0.115, 0.38, 0.575], [20, 0.1, 0.33, 0.55],
[30, 0.088, 0.28, 0.5], [45, 0.074, 0.21, 0.43], [90, 0.06, 0.16, 0.36],
];
const NIGHT_LOW = [0.006, 0.011, 0.02], NIGHT_HIGH = [0.0025, 0.005, 0.0105], AIR = [0.143, 0.363, 0.541];
function sunDirection(time, latitude) {
const a = (Math.PI * 2 * time) / 24, tilt = ((23.5 - latitude) * Math.PI) / 180;
return [Math.sin(a), -Math.cos(a) * Math.cos(tilt), Math.cos(a) * Math.sin(tilt)];
}
function lightOf(L = {}) {
const time = (((L.time ?? 14) % 24) + 24) % 24, sunDir = sunDirection(time, L.latitude ?? 0);
const day = smooth(5.95, 6.45, time) * (1 - smooth(17.55, 18.05, time));
const dusk = Math.max(0, 1 - Math.abs(time - 6.1) / 0.9) + Math.max(0, 1 - Math.abs(time - 17.95) / 0.9);
const bySun = sunDir[1] > 0 && day > 0.02, dir = bySun ? sunDir.slice() : [-sunDir[0], -sunDir[1], -sunDir[2]];
if (dir[1] < 0.035) { dir[1] = 0.035; const l = Math.hypot(...dir); dir.forEach((v, i) => (dir[i] = v / l)); }
const power = L.brightness ?? 2, top = lin3(L.shiftTop ?? [0, 0, 0]), low = lin3(L.shiftBottom ?? [0, 0, 0]);
const strength = bySun ? SUN * day * smooth(-0.02, 0.06, sunDir[1]) : MOON * smooth(0.02, 0.6, dir[1]) * (1 - day);
const sun = [0, 1, 2].map((c) => power * strength * (1 + top[c] * 0.55));
const a = L.atmosphere, haze = a?.haze ?? 0, hazy = 1 - Math.exp(-0.6 * haze), glare = a?.glare ?? 0;
const color = a ? lin3(a.color) : [1, 1, 1], decay = a ? lin3(a.decay) : [1, 1, 1];
const night = 1 - day, air = AIR.map((v, c) => v * day + NIGHT_LOW[c] * night);
const byDay = haze > 0 ? 0.026 * Math.exp(0.7 * (haze - 1) + 0.4 * (haze - 1) ** 2 * (haze > 1 ? 1 : -1)) * smooth(0, 0.6, haze) * (1 + 3.6 * smooth(1.8, 2.35, haze)) : 0; // from about 2 on it climbs up the whole sky
const byNight = haze > 0 ? 0.57 * Math.log(1 + Math.exp(3.6 * (haze - 1.85))) * smooth(0, 0.6, haze) : 0, band = byDay * day + byNight * night; // the dark sky is covered far sooner
const light = {
time, day, night, dusk: clamp(dusk), sunDir, dir, bySun, sun, back: low.map((v) => v * 0.12 * power * (bySun ? day : 0.2)),
ambient: lin3(L.ambient ?? [0.27, 0.27, 0.27]), outdoor: lin3(L.outdoor ?? [0.27, 0.27, 0.27]),
env: [0, 0, 0], envDiffuse: L.diffuse ?? 1, envSpecular: L.specular ?? 1, shadows: L.shadows !== false && power > 0, softness: clamp(L.softness ?? 0.2, 0, 1),
color, decay, haze, hazy, glare, band, air, dust: AIR.slice(), // air: what lies between without Haze, dark at night; dust: with Haze, the same by day and night
fogColor: air.map((v, c) => v * mix(1, color[c], hazy)), density: a ? 0.0767 * (a.density ?? 0) ** 3.7 : 0, offset: a?.offset ?? 0,
fog: !a && L.fog && L.fog.far < 20000 ? { color: lin3(L.fog.rgb), near: L.fog.near, far: Math.max(L.fog.near + 1, L.fog.far) } : null,
exposure: 2 ** (L.exposure ?? 0),
disc: { sun: L.sky?.sun ?? 11, moon: L.sky?.moon ?? 11, stars: L.sky?.stars ?? 3000, shown: L.sky?.bodies !== false },
clouds: L.clouds ? { cover: L.clouds.cover, density: L.clouds.density, color: lin3(L.clouds.rgb) } : null,
bloom: L.bloom ? { intensity: L.bloom.intensity, size: L.bloom.size, threshold: L.bloom.threshold } : { intensity: 0.4, size: 24, threshold: 2.4 },
rays: L.rays ?? null, focus: L.focus ?? null, blur: L.blur ?? 0, retro: L.grading === "Retro",
colors: (L.colors ?? []).map((c) => ({ brightness: c.brightness ?? 0, contrast: c.contrast ?? 0, saturation: c.saturation ?? 0, tint: c.tint ?? [1, 1, 1] })),
};
const seen = [0, 0, 0], sum = [0, 0, 0], shining = { ...light, band: byDay * day + byNight * night * 0.008 }; // hazy air at night is seen, but gives hardly any light
for (const [h, w] of [[4, 0.18], [14, 0.24], [30, 0.28], [60, 0.3]]) for (const side of [0, 1, 2, 3]) {
const e = (h * Math.PI) / 180, p = (side * Math.PI) / 2 + 0.4;
skyAt(shining, Math.cos(p) * Math.cos(e), Math.sin(e), Math.sin(p) * Math.cos(e), seen);
for (let c = 0; c < 3; c++) sum[c] += (seen[c] * w) / 4;
}
light.env = sum.map((v) => v * 1.18 * light.envDiffuse);
light.mean = sum;
return light;
}
function skyAt(light, x, y, z, out) {
const el = Math.asin(clamp(y, -1, 1)) * 57.2958, e = Math.max(0, el);
let i = 1;
while (i < DAY.length - 1 && e > DAY[i][0]) i++;
const a = DAY[i - 1], b = DAY[i], t = clamp((e - a[0]) / (b[0] - a[0])), up = clamp(e / 50), n = light.night, d = light.day;
let r = (a[1] + (b[1] - a[1]) * t) * d + (NIGHT_LOW[0] + (NIGHT_HIGH[0] - NIGHT_LOW[0]) * up) * n;
let g = (a[2] + (b[2] - a[2]) * t) * d + (NIGHT_LOW[1] + (NIGHT_HIGH[1] - NIGHT_LOW[1]) * up) * n;
let l = (a[3] + (b[3] - a[3]) * t) * d + (NIGHT_LOW[2] + (NIGHT_HIGH[2] - NIGHT_LOW[2]) * up) * n;
const s = light.sunDir, flat = Math.hypot(x, z) * Math.hypot(s[0], s[2]), toSun = flat > 1e-4 ? (x * s[0] + z * s[2]) / flat : 0;
if (light.dusk > 0) { // a warm strip where the sun rises and sets
const w = light.dusk * Math.exp(-e / 9) * (0.35 + 0.65 * Math.max(0, toSun)) * 0.5;
r += 0.22 * w; g += 0.07 * w; l += 0.05 * w;
}
if (light.band > 0) {
const w = 1 - Math.exp(-light.band / Math.max(0.004, Math.sin(e / 57.2958))), k = hazeColor(light, toSun);
r += (k[0] - r) * w; g += (k[1] - g) * w; l += (k[2] - l) * w;
}
out[0] = r; out[1] = g; out[2] = l;
return out;
}
const tint = [0, 0, 0], GREY = [0.184, 0.242, 0.347], FULL = 0.82;
const shining = (v) => clamp((Math.max(0, v) ** (1 / 2.2) - 0.64) / 0.36) ** 1.15;
function hazeColor(light, toSun) {
const g = Math.min(1.1, 1.227 * (1 - Math.exp(-2.25 * light.glare))) * light.day, near = 0.72 * Math.sqrt(clamp((toSun + 0.35) / 1.3));
for (let c = 0; c < 3; c++) {
const dust = mix(light.dust[c], GREY[c], Math.min(1, g)) * light.color[c];
tint[c] = dust + g * mix(shining(light.decay[c]), shining(light.color[c]), near) * Math.max(0, FULL - dust);
}
return tint;
}
const curve = (x) => clamp((x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14));
const three = (c, usual) => {
if (c === undefined || c === null) return usual;
if (typeof c === "string") { const h = c.replace("#", ""); return [0, 2, 4].map((i) => parseInt(h.slice(i, i + 2), 16) / 255); }
const list = Array.isArray(c) ? c : [c.r ?? c.R, c.g ?? c.G, c.b ?? c.B];
return list.some((v) => v > 1.001) ? list.map((v) => v / 255) : list.slice();
};
const PLAIN = {
ClockTime: "time", GeographicLatitude: "latitude", Brightness: "brightness", ExposureCompensation: "exposure", EnvironmentDiffuseScale: "diffuse", EnvironmentSpecularScale: "specular",
GlobalShadows: "shadows", ShadowSoftness: "softness", LightingStyle: "style", PrioritizeLightingQuality: "quality", Technology: "technology",
};
const COLOR = { Ambient: "ambient", OutdoorAmbient: "outdoor", ColorShift_Top: "shiftTop", ColorShift_Bottom: "shiftBottom" };
const lower = (list, item) => Object.fromEntries(list.filter((k) => item[k] !== undefined).map((k) => [k[0].toLowerCase() + k.slice(1), item[k]]));
function withMood(base = {}, mood) {
if (!mood) return base;
if (mood.time !== undefined && !mood.Lighting) return { ...base, ...mood }; // already in the short form of the scene file
const find = (...names) => { for (const n of names) if (mood[n]) return mood[n]; return null; };
const on = (item) => item && item.Enabled !== false ? item : null;
const props = mood.Lighting ?? mood.lighting ?? {}, out = { ...base, colors: [] };
for (const key of ["atmosphere", "bloom", "rays", "focus", "blur", "grading", "clouds"]) delete out[key];
for (const [from, to] of Object.entries(PLAIN)) if (props[from] !== undefined) out[to] = props[from];
for (const [from, to] of Object.entries(COLOR)) if (props[from] !== undefined) out[to] = three(props[from]);
const clock = /^(\d+):(\d+)(?::(\d+))?$/.exec(props.TimeOfDay ?? mood.TimeOfDay_for_place_files ?? "");
if (props.ClockTime === undefined && clock) out.time = Number(clock[1]) + Number(clock[2]) / 60;
if (mood.LightingStyle && /^(Soft|Realistic)/.test(mood.LightingStyle)) out.style = mood.LightingStyle.split(" ")[0];
out.fog = props.FogEnd !== undefined ? { rgb: three(props.FogColor, [0.75, 0.75, 0.75]), near: props.FogStart ?? 0, far: props.FogEnd } : { rgb: [0.75, 0.75, 0.75], near: 0, far: 100000 };
const air = on(find("Atmosphere", "atmosphere"));
if (air) out.atmosphere = { density: air.Density ?? air.density ?? 0.395, offset: air.Offset ?? air.offset ?? 0, color: three(air.Color ?? air.color, [0.78, 0.66, 0.42]), decay: three(air.Decay ?? air.decay, [0.36, 0.24, 0.05]), glare: air.Glare ?? air.glare ?? 0, haze: air.Haze ?? air.haze ?? 0 };
const bloom = on(find("BloomEffect", "Bloom"));
if (bloom) out.bloom = { intensity: 1, size: 24, threshold: 0.95, ...lower(["Intensity", "Size", "Threshold"], bloom) };
const rays = on(find("SunRaysEffect", "SunRays"));
if (rays) out.rays = { intensity: 0.25, spread: 1, ...lower(["Intensity", "Spread"], rays) };
const colors = find("ColorCorrectionEffect", "ColorCorrection", "Colors", "Color");
for (const c of Array.isArray(colors) ? colors : colors ? [colors] : []) if (on(c)) out.colors.push({ brightness: c.Brightness ?? 0, contrast: c.Contrast ?? 0, saturation: c.Saturation ?? 0, tint: three(c.TintColor, [1, 1, 1]) });
const sky = find("Sky"), clouds = on(find("Clouds")), grading = on(find("ColorGradingEffect"));
if (sky) out.sky = { ...(base.sky ?? {}), sun: sky.SunAngularSize ?? base.sky?.sun ?? 11, moon: sky.MoonAngularSize ?? base.sky?.moon ?? 11, stars: sky.StarCount ?? base.sky?.stars ?? 3000, bodies: sky.CelestialBodiesShown ?? true };
if (clouds) out.clouds = { cover: clouds.Cover ?? 0.5, density: clouds.Density ?? 0.7, rgb: three(clouds.Color, [1, 1, 1]) };
if (grading) out.grading = grading.TonemapperPreset;
return out;
}
return { DAY, LAMP, MOON, SUN, curve, hazeColor, lightOf, skyAt, sunDirection, withMood };
})();
const M_meshes_mjs = (() => { "use strict";
const MOST = 65535; // corners; Roblox itself takes at most 20,000 triangles in one mesh
const meshKey = (id) => String(id ?? "").split(/[?#]/)[0].split(/[/\\=]/).pop().replace(/\.(mesh|fbx|obj|glb|gltf|png|jpe?g|tga|bin)$/i, "").trim();
function packMesh({ place, index, normal = null, uv = null, tint = null }) {
const corners = place.length / 3, triangles = index.length / 3, lo = [Infinity, Infinity, Infinity], hi = [-Infinity, -Infinity, -Infinity];
if (!Number.isInteger(corners) || !Number.isInteger(triangles) || !triangles) throw new Error("a mesh needs x y z for every corner and three corners for every triangle");
if (corners > MOST) throw new Error(`a mesh may have ${MOST} corners, this one has ${corners}: cut it into two`);
for (let i = 0; i < place.length; i++) { const k = i % 3; if (place[i] < lo[k]) lo[k] = place[i]; if (place[i] > hi[k]) hi[k] = place[i]; }
for (const i of index) if (!(i >= 0 && i < corners)) throw new Error(`a triangle names corner ${i}, there are only ${corners}`);
const lists = [[place, 3, Float32Array], [normal, 3, Float32Array], [uv, 2, Float32Array], [tint, 4, Uint8Array], [index, 3, Uint32Array]].map(([list, n, Kind], i) => { if (!list) return null; if (i < 4 && list.length !== corners * n) throw new Error(`${["place", "normal", "uv", "tint"][i]} has ${list.length} numbers, ${corners * n} are needed`); return Kind.from(list); });
const out = new Uint8Array(40 + lists.reduce((sum, l) => sum + (l?.byteLength ?? 0), 0)), view = new DataView(out.buffer); [82, 75, 77, 49].forEach((c, i) => { out[i] = c; });
view.setUint32(4, corners, true); view.setUint32(8, triangles, true); view.setUint32(12, (normal ? 1 : 0) | (uv ? 2 : 0) | (tint ? 4 : 0), true); [...lo, ...hi].forEach((v, i) => view.setFloat32(16 + i * 4, v, true));
let at = 40; for (const l of lists) if (l) { out.set(new Uint8Array(l.buffer, l.byteOffset, l.byteLength), at); at += l.byteLength; }
return out;
}
function openMesh(bytes) {
const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength); if (bytes.byteLength < 40 || view.getUint32(0, false) !== 0x524b4d31) throw new Error("this is no mesh file of the kit (RKM1)");
const corners = view.getUint32(4, true), triangles = view.getUint32(8, true), flags = view.getUint32(12, true), box = Array.from({ length: 6 }, (_, i) => view.getFloat32(16 + i * 4, true)); let at = 40;
const need = 40 + corners * (12 + (flags & 1 ? 12 : 0) + (flags & 2 ? 8 : 0) + (flags & 4 ? 4 : 0)) + triangles * 12; if (bytes.byteLength < need) throw new Error("the mesh file ends too early");
const read = (Kind, n) => { const size = n * Kind.BYTES_PER_ELEMENT, list = new Kind(bytes.slice(at, at + size).buffer); at += size; return list; };
const place = read(Float32Array, corners * 3), normal = flags & 1 ? read(Float32Array, corners * 3) : null, uv = flags & 2 ? read(Float32Array, corners * 2) : null, tint = flags & 4 ? read(Uint8Array, corners * 4) : null, index = read(Uint32Array, triangles * 3);
return { place, normal, uv, tint, index, lo: box.slice(0, 3), hi: box.slice(3) };
}
function readyMesh(mesh, picture = null, cut = false) {
let { place, normal, uv, tint, index, lo, hi } = mesh; const size = lo.map((v, k) => Math.max(1e-6, hi[k] - v)), out = new Float32Array(place.length);
for (let i = 0; i < place.length; i++) out[i] = ((place[i] - lo[i % 3]) / size[i % 3]) * 2 - 1;
let list = out;
if (!normal) { // every triangle gets corners of its own, all looking the way the triangle does
const n = Math.min(index.length, MOST - (MOST % 3)), P = new Float32Array(n * 3), N = new Float32Array(n * 3), U = uv ? new Float32Array(n * 2) : null, T = tint ? new Uint8Array(n * 4) : null;
for (let t = 0; t < n; t += 3) {
const [a, b, c] = [index[t] * 3, index[t + 1] * 3, index[t + 2] * 3], u = [0, 1, 2].map((k) => place[b + k] - place[a + k]), v = [0, 1, 2].map((k) => place[c + k] - place[a + k]), w = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]], l = Math.hypot(...w) || 1;
for (let k = 0; k < 3; k++) { const i = index[t + k]; for (let c2 = 0; c2 < 3; c2++) { P[(t + k) * 3 + c2] = out[i * 3 + c2]; N[(t + k) * 3 + c2] = w[c2] / l; } if (U) U.set(uv.subarray(i * 2, i * 2 + 2), (t + k) * 2); if (T) T.set(tint.subarray(i * 4, i * 4 + 4), (t + k) * 4); }
}
list = P; normal = N; uv = U; tint = T; index = Uint32Array.from({ length: n }, (_, i) => i);
}
return { place: list, normal, uv, tint, tri: index, size, picture, hole: cut && picture && uv ? holeOf(picture) : null };
}
function holeOf({ w, h, data }) {
let k = 1; while (w / k > 512 || h / k > 512) k *= 2;
const nw = Math.max(1, Math.floor(w / k)), nh = Math.max(1, Math.floor(h / k)), out = new Uint8Array(nw * nh); let open = false;
for (let y = 0; y < nh; y++) for (let x = 0; x < nw; x++) { let sum = 0; for (let j = 0; j < k; j++) for (let i = 0; i < k; i++) sum += data[((y * k + j) * w + x * k + i) * 4 + 3]; out[y * nw + x] = sum / (k * k); if (out[y * nw + x] < 128) open = true; }
return open ? { w: nw, h: nh, data: out } : null;
}
const nameOf = (p) => `${meshKey(p.mesh)} ${p.tex ? meshKey(p.tex) : ""}${p.cut ? " cut" : ""}`;
function smallMesh(mesh) {
const { place, uv, tri, picture } = mesh, n = tri.length, P = new Int16Array(n * 3), tone = picture && uv ? new Uint8Array(n) : null, wrap = (v) => v - Math.floor(v);
for (let t = 0; t < n; t += 3) {
for (let k = 0; k < 3; k++) for (let c = 0; c < 3; c++) P[(t + k) * 3 + c] = Math.round(place[tri[t + k] * 3 + c] * 32767);
if (tone) { const u = wrap((uv[tri[t] * 2] + uv[tri[t + 1] * 2] + uv[tri[t + 2] * 2]) / 3), v = wrap((uv[tri[t] * 2 + 1] + uv[tri[t + 1] * 2 + 1] + uv[tri[t + 2] * 2 + 1]) / 3), o = (Math.min(picture.h - 1, (v * picture.h) | 0) * picture.w + Math.min(picture.w - 1, (u * picture.w) | 0)) * 4; for (let c = 0; c < 3; c++) tone[t + c] = picture.data[o + c] >> 2; }
}
const text = (list) => Buffer.from(list.buffer, list.byteOffset, list.byteLength).toString("base64");
return { p: text(P), ...(tone ? { c: text(tone) } : {}) };
}
function wideMesh({ p, c }) {
const bytes = (text) => Uint8Array.from(atob(text), (v) => v.charCodeAt(0)), P = new Int16Array(bytes(p).buffer);
return { place: Float32Array.from(P, (v) => v / 32767), tri: Uint32Array.from({ length: P.length / 3 }, (_, i) => i), tone: c ? bytes(c) : null, hole: null };
}
function gatherMeshes(scene, read, decode) {
const found = new Map(), missing = new Set(), pictures = new Map(); let triangles = 0;
for (const p of scene.parts) {
if (p.k !== "mesh" || !p.mesh) continue; const key = meshKey(p.mesh), tex = p.tex ? meshKey(p.tex) : "", both = nameOf(p); if (found.has(both) || missing.has(key)) continue;
const bytes = key ? read(`${key}.bin`) : null; if (!bytes) { missing.add(key); continue; }
if (tex && !pictures.has(tex)) { const image = read(`${tex}.png`); pictures.set(tex, image ? decode(image) : null); }
try { const mesh = readyMesh(openMesh(bytes), pictures.get(tex) ?? null, p.cut); triangles += mesh.tri.length / 3; found.set(both, mesh); } catch (error) { missing.add(key); (scene.notes ??= []).push(`${key}.bin: ${error.message}`); }
}
return { meshes: found, missing: [...missing], triangles };
}
const meshOf = (meshes, p) => (p.mesh ? meshes?.get(nameOf(p)) ?? null : null);
return { gatherMeshes, holeOf, meshKey, meshOf, nameOf, openMesh, packMesh, readyMesh, smallMesh, wideMesh };
})();
const M_walk_cells_mjs = (() => { "use strict";
function lampCells(lamps, most = 60000) {
if (!lamps.length) return { data: new Uint8Array(16), lo: [0, -1e6, 0], count: [1, 1, 1], size: 1 };
const lo = [Infinity, Infinity, Infinity], hi = [-Infinity, -Infinity, -Infinity];
for (const l of lamps) for (let k = 0; k < 3; k++) { lo[k] = Math.min(lo[k], l.p[k] - l.range); hi[k] = Math.max(hi[k], l.p[k] + l.range); }
let size = 8, count;
for (;;) { count = lo.map((v, k) => Math.max(1, Math.ceil((hi[k] - v) / size))); if (count[0] * count[1] * count[2] <= most) break; size *= 1.25; }
const cells = count[0] * count[1] * count[2], data = new Uint8Array(cells * 16), power = new Float32Array(cells * 16);
lamps.forEach((l, n) => {
if (n > 254) return;
const from = lo.map((v, k) => Math.max(0, Math.floor((l.p[k] - l.range - v) / size))), to = lo.map((v, k) => Math.min(count[k] - 1, Math.floor((l.p[k] + l.range - v) / size))), strong = Math.max(...l.color);
for (let y = from[1]; y <= to[1]; y++) for (let z = from[2]; z <= to[2]; z++) for (let x = from[0]; x <= to[0]; x++) {
const cell = [x, y, z]; let d2 = 0;
for (let k = 0; k < 3; k++) { const a = lo[k] + cell[k] * size, d = Math.max(a - l.p[k], 0, l.p[k] - a - size); d2 += d * d; }
if (d2 >= l.range * l.range) continue;
const w = strong * (1.02 - Math.sqrt(d2) / l.range), o = (x + count[0] * (z + count[2] * y)) * 16;
for (let i = 0; i < 16; i++) if (w > power[o + i]) { data.copyWithin(o + i + 1, o + i, o + 15); power.copyWithin(o + i + 1, o + i, o + 15); data[o + i] = n + 1; power[o + i] = w; break; }
}
});
return { data, lo, count, size };
}
return { lampCells };
})();
const M_materials_mjs = (() => { "use strict";
const { clamp, mix, numbers, smooth } = M_maths_mjs;
const TAU = Math.PI * 2;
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
each(f) {
const { n } = this, step = 8 / n;
for (let y = 0, i = 0; y < n; y++) for (let x = 0; x < n; x++, i++) f(i, (x + 0.5) * step, (y + 0.5) * step);
}
tone(i, v) { this.r[i] = this.g[i] = this.b[i] = v; }
color(i, r, g, b) { this.r[i] = r; this.g[i] = g; this.b[i] = b; }
}
const pick = (id, seed) => { let h = Math.imul(id + 1, 2654435761) ^ Math.imul(seed + 11, 1597334677); h = Math.imul(h ^ (h >>> 15), 2246822519); return ((h ^ (h >>> 13)) >>> 0) / 4294967296; };
const ridge = (v) => 1 - Math.abs(v * 2 - 1);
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
const DRAW = {
Plastic(p) { const fine = p.noise(128, 128, 3); p.each((i) => { p.h[i] = fine[i] * 0.004; }); },
SmoothPlastic() {},
Wood(p) {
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
function stone(p, size, height, step, warm = 1) {
const bend = p.cloud(3, 3, 3, 0.5, 9), a = p.cloud(size, size + 2, 5, 0.55, 2), fine = p.cloud(36, 36, 3, 0.6, 5), fold = p.stones(size, size + 1, 1, 7, bend, 2.4), { n } = p;
p.each((i) => {
const slope = (a[i] - a[(i + n * 5) % p.count]) * 10 * step, crease = 1 - smooth(0, 0.16, fold.second[i] - fold.near[i]), f = 0.95 + slope + (fine[i] - 0.5) * 0.22 - crease * step * 0.36;
p.color(i, f * warm, f, f / warm); p.h[i] = a[i] * height + fine[i] * 0.04 - crease * 0.05;
});
}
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
const MATERIALS = Object.keys(LIST);
const materialNumber = (name) => { const i = MATERIALS.indexOf(name); return i < 0 ? 0 : i; };
const materialFacts = (name) => LIST[name] ?? LIST.Plastic;
const NEON = MATERIALS.indexOf("Neon"), GLASS = MATERIALS.indexOf("Glass"), FORCE = MATERIALS.indexOf("ForceField");
const GROUND_MATERIALS = ["Air", "Water", "Grass", "Slate", "Concrete", "Brick", "Sand", "WoodPlanks", "Rock", "Glacier", "Snow", "Sandstone", "Mud", "Basalt", "Ground", "CrackedLava", "Asphalt", "Cobblestone", "Ice", "LeafyGrass", "Salt", "Limestone", "Pavement"];
function paintMaterial(name, size = 512, into = {}) {
const facts = materialFacts(name), draw = DRAW[name] ?? DRAW.Plastic, p = new Painter(size, 1000 + materialNumber(name) * 17), count = size * size;
draw(p);
const color = into.color ?? new Uint8Array(count * 4), shape = into.shape ?? new Uint8Array(count * 4);
const scale = [p.r, p.g, p.b].map((list, c) => { let sum = 0; for (let i = 0; i < count; i++) sum += list[i]; return facts.mean[c] / (sum / count); });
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
return { FORCE, GLASS, GROUND_MATERIALS, MATERIALS, NEON, materialFacts, materialNumber, paintMaterial };
})();
const M_walk_shaders_mjs = (() => { "use strict";
const HEAD = `#version 300 es
precision highp float; precision highp int; precision highp sampler2DArray; precision highp sampler2DShadow; precision highp sampler3D; precision highp sampler2D; precision highp usampler2D;
`;
const LIGHT = `
uniform vec3 uEye, uSunDir, uDir, uSun, uBack, uAmbient, uOutdoor, uEnv, uMean, uColor, uDecay, uAir, uFog, uCloudColor;
uniform vec4 uDay;      // day, night, dusk, band
uniform vec4 uHaze;     // density, hazy, glare, has fog (0 or 1)
uniform vec4 uFogRange; // near, far, stars, time in seconds
uniform vec4 uDisc;     // size of the sun, size of the moon, shown, exposure
uniform vec4 uCloud;    // own clouds (0 or 1), cover, density, envSpecular
uniform sampler2D uNoise;
const vec4 DAY[9] = vec4[9](vec4(0.,.23,.45,.525), vec4(2.,.19,.405,.48), vec4(5.,.17,.38,.475), vec4(8.,.14,.39,.53), vec4(12.,.115,.38,.575), vec4(20.,.1,.33,.55), vec4(30.,.088,.28,.5), vec4(45.,.074,.21,.43), vec4(90.,.06,.16,.36));
const vec3 NIGHT_LOW = vec3(.006,.011,.02), NIGHT_HIGH = vec3(.0025,.005,.0105);
float wave(vec2 p) { return texture(uNoise, p * .00390625).r; } // 8 points a hill, the tile has 32 hills
float toSun(vec3 d) { float flat2 = length(d.xz) * length(uSunDir.xz); return flat2 > 1e-4 ? dot(d.xz, uSunDir.xz) / flat2 : 0.; }
vec3 shining(vec3 v) { return pow(clamp((pow(max(v, 0.), vec3(1. / 2.2)) - .64) / .36, 0., 1.), vec3(1.15)); }
vec3 hazeColor(float s) { // the same sum as in light.mjs
float g = min(1.1, 1.227 * (1. - exp(-2.25 * uHaze.z))) * uDay.x; vec3 dust = mix(uAir, vec3(.184,.242,.347), min(1., g)) * uColor;
return dust + g * mix(shining(uDecay), shining(uColor), .72 * sqrt(clamp((s + .35) / 1.3, 0., 1.))) * max(vec3(0.), .82 - dust);
}
vec3 skyAt(vec3 d) {
float e = max(0., degrees(asin(clamp(d.y, -1., 1.)))); vec4 a = DAY[0], b = DAY[1];
for (int i = 1; i < 9; i++) { a = DAY[i - 1]; b = DAY[i]; if (e <= b.x) break; }
vec3 c = mix(a.yzw, b.yzw, clamp((e - a.x) / (b.x - a.x), 0., 1.)) * uDay.x + mix(NIGHT_LOW, NIGHT_HIGH, clamp(e / 50., 0., 1.)) * uDay.y;
float s = toSun(d);
if (uDay.z > 0.) c += vec3(.22,.07,.05) * uDay.z * exp(-e / 9.) * (.35 + .65 * max(0., s)) * .5;
if (uDay.w > 0.) c = mix(c, hazeColor(s), 1. - exp(-uDay.w / max(.004, sin(radians(e)))));
return c;
}
vec3 air(vec3 c, vec3 d, float far) {
if (uHaze.x > 0.) return mix(c, skyAt(vec3(d.x, max(d.y, .004), d.z)), 1. - exp(-uHaze.x * far));
if (uHaze.w > 0.) return mix(c, uFog, clamp((far - uFogRange.x) / (uFogRange.y - uFogRange.x), 0., 1.));
return c;
}
float hash3(vec3 p) { p = fract(p * vec3(.1031,.1030,.0973)); p += dot(p, p.yxz + 33.33); return fract((p.x + p.y) * p.z); }
vec4 cloudAt(vec3 d) {
float k = 1. / (d.y + .16); vec2 q = vec2(d.x, d.z) * k + vec2(3.1 + uFogRange.w * .008, 7.7); bool own = uCloud.x > .5;
float big = wave(q * vec2(.55, .8) * 8.), warp = wave((q * 1.7 + 11.) * 8.), a = wave(vec2(q.x * 1.9 + warp * .9, q.y * 2.6 + big * .7) * 8.), b = wave(vec2(q.x * 5.3 + a * 1.3, q.y * 6.7 - warp) * 8.), e = wave(vec2(q.x * 14. + b * 1.6, q.y * 17.) * 8.), m = big * .4 + a * .32 + b * .19 + e * .09;
float lo = own ? .74 - uCloud.y * .42 : .575, c = clamp((m - lo) / (own ? .13 : .17), 0., 1.), side = wave(vec2((q.x + uSunDir.x * .16) * 1.9 + warp * .9, (q.y + uSunDir.z * .16) * 2.6 + big * .7) * 8.);
c = pow(c, 1.25) * min(1., d.y * 6.) * (own ? .35 + uCloud.z * .65 : .8);
float light = clamp(.78 + (a - side) * .9 + (b - .5) * .35 - c * .12, .45, 1.15); vec3 col = vec3((.5 + uDay.z * .18) * light * uDay.x + .012, (.55 - uDay.z * .08) * light * uDay.x + .014, (.58 - uDay.z * .06) * light * uDay.x + .02);
return vec4(uCloud.x > .5 ? col * uCloudColor * 1.15 : col, c);
}
vec3 skyPoint(vec3 d) {
vec3 c = skyAt(d);
if (uHaze.w > 0. && uFogRange.y < 3000.) { float t = clamp(1.15 - max(0., d.y) * 1.4 * min(1., uFogRange.y / 1500. + .3), 0., 1.); c = mix(c, uFog, t); }
float haze = uDay.w > 0. && d.y > 0. ? exp(-uDay.w / max(.004, d.y)) : 1.;
if (d.y > .005) {
if (uDay.y > .05 && uFogRange.z > 0.) { vec3 s = d * 120., i = floor(s), f = s - i - .5; float h = hash3(i + 200.), many = uFogRange.z / 3000. * .012; if (h < many) c += max(0., 1. - dot(f, f) * 9.) * uDay.y * min(1., d.y * 5.) * haze * (.15 + h / many * .6) * (.75 + .25 * sin(uFogRange.w * 2. + h * 9000.)); }
float toward = dot(d, uSunDir);
if (uDisc.z > .5 && uDay.x > 0. && uSunDir.y > -.1 && toward > .8) { float e = degrees(acos(min(1., toward))) - uDisc.x * .5, v = (e < 0. ? 9. : exp(-e / .7) * 5. + exp(-e / 5.) * .35) * uDay.x * haze; c += v * vec3(1., .97, .9); }
if (uDisc.z > .5 && uDay.y > .2 && -toward > .98) { float e = degrees(acos(min(1., -toward))) - uDisc.y * .5; if (e < .3) { float s = .42 + wave(vec2(d.x * 13.6 + 40., (d.y * 1.7 + d.z) * 8.)) * .5; c = mix(c, vec3(s, s, s * 1.04), min(1., (.3 - e) / .3) * uDay.y * haze); } }
vec4 cloud = cloudAt(d); c = mix(c, cloud.rgb, cloud.a * haze);
}
return c;
}
`;
const SHADE = `
uniform sampler2DShadow uSunMap0, uSunMap1, uSunMap2, uLampMap;
uniform mat4 uSunView[3];
uniform vec4 uSunSize; // studs a point of the three maps, softness
uniform sampler3D uOpen; uniform vec3 uOpenLo, uOpenSize; uniform float uOpenCell;
uniform usampler2D uLampCells; uniform sampler2D uLamps; uniform vec3 uCellLo, uCellCount; uniform float uCellSize;
uniform float uShadows, uFrame;
float jitter(vec2 p) { return fract(52.9829189 * fract(.06711056 * p.x + .00583715 * p.y)); }
float soft(sampler2DShadow map, vec3 p, float step2) {
float s = 0.; for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) s += texture(map, vec3(p.xy + vec2(x, y) * step2, p.z)); return s / 9.;
}
float sunAt(vec3 p, vec3 n, float facing) {
if (uShadows < .5) return 1.;
float bias = 1.1 + 1.8 * (1. - facing);
for (int c = 0; c < 3; c++) {
float size = uSunSize[c]; vec4 q = uSunView[c] * vec4(p + n * size * bias, 1.); vec3 v = q.xyz * .5 + .5;
if (min(v.x, v.y) < .01 || max(v.x, v.y) > .99 || v.z > 1.) continue;
float s = 1.2 * uSunSize.w; vec2 at = v.xy; float r = c == 0 ? soft(uSunMap0, v, s / float(textureSize(uSunMap0, 0).x)) : c == 1 ? soft(uSunMap1, v, s / float(textureSize(uSunMap1, 0).x)) : soft(uSunMap2, v, s / float(textureSize(uSunMap2, 0).x));
return r;
}
return 1.;
}
float openAt(vec3 p, vec3 n) { // share of the sky a place sees, from a coarse net of places over the whole world
vec3 q = (p + n * uOpenCell * .85 - uOpenLo) / uOpenSize; vec4 v = texture(uOpen, clamp(q, .002, .998));
if (v.b < .02) return .55;
float mean = v.r / v.b, up = v.g / v.b, open = clamp((.55 * mean + .38 * n.y * up) / (.55 + .38 * n.y), 0., 1.);
float edge = clamp(min(min(min(q.x, q.z), min(1. - q.x, 1. - q.z)) * 12., 1.), 0., 1.); return mix(1., open, edge);
}
float lampShade(int tile, vec3 v) { // six pictures a lamp, side by side on one large map
vec3 a = abs(v); int k = a.x >= a.y && a.x >= a.z ? 0 : a.y >= a.z ? 1 : 2; float m = a[k]; bool neg = v[k] < 0.; int face = k * 2 + (neg ? 1 : 0);
vec2 q = (k == 0 ? v.yz : k == 1 ? v.xz : v.xy) / max(m, .01);
int wide = textureSize(uLampMap, 0).x / ${"TILE"}, at = tile * 6 + face; vec2 corner = vec2(at % wide, at / wide);
vec2 uv = (corner + clamp(q * .5 + .5, .012, .988)) / float(wide); float depth = m - .14 - m * .02;
return texture(uLampMap, vec3(uv, 1. - .05 / max(.05, depth)));
}
struct Surface { vec3 normal, body, color, own; float rough, metal, shine; };
vec3 mirrored(vec3 d, float rough) {
vec3 c = skyAt(vec3(d.x, max(d.y, .02), d.z));
if (d.y < .05) c = mix(c, uMean * .42, min(1., (.05 - d.y) * 2.2));
return mix(c, uMean, min(1., rough * 1.5));
}
vec3 lit(Surface s, vec3 p, vec3 ray, float sky, float corner) {
float open = sky * corner, dull = 1. - s.metal, mixed = open < 1. ? open * (2. - open) : 1.;
vec3 low = uAmbient + (uOutdoor - uAmbient) * mixed, light = low * corner * (.55 + .45 * sky) + uEnv * open * (.86 + .14 * s.normal.y), shine = vec3(0.);
float facing = dot(s.body, uDir), bent = dot(s.normal, uDir), a2 = max(.002, pow(s.rough, 4.)), nv = max(.05, -dot(s.normal, ray));
if (facing > 0. && bent > 0.) {
float l = sunAt(p, s.body, facing), e = bent * l * min(1., facing * 8.); vec3 h = normalize(uDir - ray); float nh = max(0., dot(s.normal, h)), q = nh * nh * (a2 - 1.) + 1.;
light += uSun * e; shine += uSun * min(8., a2 / (q * q) * .25 / (.3 + nv)) * e;
} else if (facing < 0.) light -= uBack * facing * open;
vec3 cell = floor((p - uCellLo) / uCellSize);
if (all(greaterThanEqual(cell, vec3(0.))) && all(lessThan(cell, uCellCount))) {
int n = int(cell.x + uCellCount.x * (cell.z + uCellCount.z * cell.y)) * 4, wide = textureSize(uLampCells, 0).x;
for (int t = 0; t < 4; t++) {
uvec4 four = texelFetch(uLampCells, ivec2((n + t) % wide, (n + t) / wide), 0);
for (int i = 0; i < 4; i++) {
int id = int(four[i]) - 1; if (id < 0) { t = 4; break; }
vec4 A = texelFetch(uLamps, ivec2(0, id), 0), B = texelFetch(uLamps, ivec2(1, id), 0), D = texelFetch(uLamps, ivec2(2, id), 0);
vec3 v = A.xyz - p; float d2 = dot(v, v); if (d2 >= A.w * A.w) continue;
float d = sqrt(d2) + 1e-6; v /= d; float side = dot(s.body, v), nl = dot(s.normal, v); if (nl <= 0. || side <= 0.) continue;
float k = d / A.w, cut = k < .7 ? 1. : 1. - (k - .7) / .3; cut = cut * cut * (3. - 2. * cut);
if (B.w > .5) { float c = (-dot(v, D.xyz) - D.w) / (1. - D.w); if (c <= 0.) continue; cut *= B.w < 1.5 ? c * c : c * sqrt(c); }
float tile = texelFetch(uLamps, ivec2(3, id), 0).x; if (tile >= 0.) cut *= lampShade(int(tile), p + s.body * .06 - A.xyz);
if (cut <= 0.) continue;
float e = nl * cut * min(1., side * 8.); vec3 h = normalize(v - ray); float nh = max(0., dot(s.normal, h)), w = nh * nh * (a2 - 1.) + 1.;
light += B.rgb * e; shine += B.rgb * min(6., a2 / (w * w) * .25 / (.3 + nv)) * e;
}
}
}
float fres = .04 + .96 * pow(1. - nv, 5.) * (1. - s.rough) * (1. - s.rough); vec3 m = mirrored(reflect(ray, s.normal), s.rough) * uCloud.w * open;
return (s.color * light * dull + (fres * dull + s.color * s.metal) * (m + shine)) * (1. - s.shine) + s.shine * m + s.own;
}
`;
const PATTERN = `
uniform sampler2DArray uPattern, uShape; uniform float uTexture;
uniform vec4 uFlat[48]; // mean colour factor and roughness of every material, for the time until its pattern is painted
`;
const PART_IN = `
layout(location=0) in vec4 aCorner; layout(location=1) in vec3 iPlace; layout(location=2) in vec4 iTurn; layout(location=3) in vec3 iHalf; layout(location=4) in vec4 iColor; layout(location=5) in uvec4 iInfo;
vec3 turned(vec4 q, vec3 v) { return v + 2. * cross(q.xyz, cross(q.xyz, v) + q.w * v); }
`;
const partVertex = `${HEAD}${PART_IN}
uniform mat4 uView;
out vec3 vWorld, vLocal; flat out vec3 vHalf; flat out vec4 vTurn, vColor; flat out ivec4 vInfo; flat out int vFace;
void main() {
vLocal = aCorner.xyz * iHalf; vHalf = iHalf; vTurn = iTurn; vFace = int(aCorner.w + .5); vWorld = iPlace + turned(iTurn, vLocal);
vColor = vec4(mix(iColor.rgb / 12.92, pow((iColor.rgb + .055) / 1.055, vec3(2.4)), step(.04045, iColor.rgb)), iColor.a); vInfo = ivec4(iInfo);
if (vFace >= 16) { int t = vFace - 16; vColor.rgb *= pow(vec3(t >> 12, (t >> 6) & 63, t & 63) / 63., vec3(2.2)); }
gl_Position = uView * vec4(vWorld, 1.);
}`;
const partFragment = `${HEAD}${LIGHT}${SHADE}${PATTERN}
in vec3 vWorld, vLocal; flat in vec3 vHalf; flat in vec4 vTurn, vColor; flat in ivec4 vInfo; flat in int vFace;
uniform int uKind; uniform float uClear; uniform vec4 uCut;
out vec4 color;
vec3 turned(vec4 q, vec3 v) { return v + 2. * cross(q.xyz, cross(q.xyz, v) + q.w * v); }
void main() {
if (uCut.w > .5 && vWorld.y < uCut.y) discard; // the mirror picture shows only what is over the water
vec3 l = vLocal, h = vHalf, n = vec3(0.), U = vec3(0.), W = vec3(0.); int f = vFace, m = vInfo.x, flags = vInfo.y; vec2 uv = vec2(0.);
if (vFace == 7) {
if (uKind == 3) { n = normalize(vec3(0., l.yz) + vec3(0., 1e-9, 0.)); U = vec3(1., 0., 0.); W = vec3(0., -n.z, n.y); uv = vec2(l.x + h.x, atan(l.z, l.y) * h.y); }
else {
if (uKind == 4) n = l / (h * h); else { const float k = .42; float q = length(l.xz), ra = q / h.x - (1. - k), va = abs(l.y) / h.y - (1. - k), side = max(0., ra), up = max(0., va); n = vec3(l.x / (q + 1e-9) * side, sign(l.y) * up, l.z / (q + 1e-9) * side); if (side == 0. && up == 0.) n.y = sign(l.y); }
n = normalize(n); vec3 a = abs(n); f = a.y >= a.x && a.y >= a.z ? (n.y > 0. ? 2 : 3) : a.x >= a.z ? (n.x > 0. ? 0 : 1) : n.z > 0. ? 4 : 5;
}
}
if (vFace >= 8) { // a shape from a file: flat facets, their direction read from the picture itself
n = normalize(cross(dFdx(vLocal), dFdy(vLocal))); if (dot(turned(vTurn, n), vWorld - uEye) > 0.) n = -n;
vec3 a = abs(n); f = a.y >= a.x && a.y >= a.z ? (n.y > 0. ? 2 : 3) : a.x >= a.z ? (n.x > 0. ? 0 : 1) : n.z > 0. ? 4 : 5;
}
if (uKind == 1 && vFace == 2) { float s = 1. / length(h.yz); n = vec3(0., h.z, -h.y) * s; U = vec3(1., 0., 0.); W = vec3(0., -h.y, -h.z) * s; uv = vec2(l.x + h.x, (h.y - l.y) * h.y * s + (h.z - l.z) * h.z * s); }
else if (uKind == 2 && vFace == 2) { float s = 1. / length(h.yz); n = vec3(0., h.z, h.y) * s; U = vec3(1., 0., 0.); W = vec3(0., -h.y, h.z) * s; uv = vec2(l.x + h.x, (h.y - l.y) * h.y * s + (h.z + l.z) * h.z * s); }
else if (vFace == 6) { float s = 1. / length(h.xy); n = vec3(-h.y, h.x, 0.) * s; U = vec3(0., 0., 1.); W = vec3(-h.x, -h.y, 0.) * s; uv = vec2(l.z + h.z, (h.y - l.y) * h.y * s + (h.x - l.x) * h.x * s); }
else if (!(vFace == 7 && uKind == 3)) {
bool own = vFace < 7; vec3 o = vec3(0.);
if (f == 0) { o.x = 1.; U.z = -1.; W.y = -1.; uv = vec2(h.z - l.z, h.y - l.y); } else if (f == 1) { o.x = -1.; U.z = 1.; W.y = -1.; uv = vec2(l.z + h.z, h.y - l.y); }
else if (f == 2) { o.y = 1.; U.x = 1.; W.z = 1.; uv = l.xz + h.xz; } else if (f == 3) { o.y = -1.; U.x = 1.; W.z = -1.; uv = vec2(l.x + h.x, h.z - l.z); }
else if (f == 4) { o.z = 1.; U.x = 1.; W.y = -1.; uv = vec2(l.x + h.x, h.y - l.y); } else { o.z = -1.; U.x = -1.; W.y = -1.; uv = vec2(h.x - l.x, h.y - l.y); }
if (own) n = o;
if (uKind == 3) { U = vec3(0., 0., 1.); W = vec3(0., -1., 0.); uv = vec2(l.z + h.z, h.y - l.y); }
}
vec3 dx = dFdx(l), dy = dFdy(l); vec2 gx = vec2(dot(dx, U), dot(dx, W)), gy = vec2(dot(dy, U), dot(dy, W)); vec3 ray = normalize(vWorld - uEye);
Surface s; s.color = vColor.rgb; s.body = turned(vTurn, n); s.own = vec3(0.); s.metal = 0.; s.shine = float(vInfo.w) / 255.; vec2 bend = vec2(0.); float alpha = vColor.a;
vec4 mean = uFlat[m]; bool painted = uTexture > .5 && mean.w >= 1. && uKind != 5;
if (painted) { float layer = floor(mean.w) - 1.; vec4 c = textureGrad(uPattern, vec3(uv * .125, layer), gx * .125, gy * .125), g = textureGrad(uShape, vec3(uv * .125, layer), gx * .125, gy * .125); s.color *= c.rgb * 1.9921875; s.rough = c.a; s.metal = g.b; bend = (g.rg * 255. - 128.) * .007874; }
else { s.color *= mean.rgb; s.rough = fract(mean.w) * 1.00001; s.metal = (flags & 64) != 0 ? 1. : 0.; }
if ((flags & 32) != 0 && f < 4) {
int how = (vInfo.z >> (f * 2)) & 3; float foot = length(vec2(length(gx), length(gy))) * .7;
if (how != 0 && foot < .5) { vec2 p = fract(uv) - .5; float d = (how == 1 ? length(p) : max(abs(p.x), abs(p.y))) - .3, near = 1. - min(1., foot * 3.), rim = max(0., 1. - abs(d) / .06) * near; bend += p * 2.2 * rim * (how == 1 ? .9 : -.9); s.color *= 1. + (d < 0. ? (how == 1 ? .07 : -.1) : 0.) * near; }
}
n = normalize(n * sqrt(max(.05, 1. - dot(bend, bend))) + U * bend.x + W * bend.y); s.normal = turned(vTurn, n);
if ((flags & 4) != 0) { s.own = pow(vColor.rgb, vec3(2.2)) * 50.; color = vec4(air(s.own, ray, distance(vWorld, uEye)), 1.); return; }
if ((flags & 16) != 0) { float rim = 1. - abs(dot(s.body, ray)); alpha = .12 + rim * rim * .75; s.own = vColor.rgb * 1.6 * alpha; }
float far = distance(vWorld, uEye); vec3 c = lit(s, vWorld, ray, openAt(vWorld, s.body), 1.);
if (uClear > .5) { float nv = abs(dot(s.normal, ray)); alpha = min(1., alpha + (.04 + .5 * pow(1. - nv, 4.)) * (1. - s.rough)); }
color = vec4(air(c, ray, far), uClear > .5 ? alpha : 1.);
}`;
const depthPartVertex = `${HEAD}${PART_IN}
uniform mat4 uView; void main() { gl_Position = uView * vec4(iPlace + turned(iTurn, aCorner.xyz * iHalf), 1.); }`;
const depthLandVertex = `${HEAD}
layout(location=0) in vec3 aPlace; uniform mat4 uView; void main() { gl_Position = uView * vec4(aPlace, 1.); }`;
const depthFragment = `${HEAD} void main() {}`;
const landVertex = `${HEAD}
layout(location=0) in vec3 aPlace; layout(location=1) in vec3 aNormal; layout(location=2) in uvec4 aGround; layout(location=3) in vec3 aShare;
uniform mat4 uView; out vec3 vWorld, vNormal, vShare; flat out ivec3 vGround;
void main() { vWorld = aPlace; vNormal = aNormal; vShare = aShare; vGround = ivec3(aGround.xyz); gl_Position = uView * vec4(aPlace, 1.); }`;
const landFragment = `${HEAD}${LIGHT}${SHADE}${PATTERN}
in vec3 vWorld, vNormal, vShare; flat in ivec3 vGround; uniform vec4 uGround[24]; uniform vec4 uCut; // linear colour, number of the material + .5 when it breaks into edges
out vec4 color;
void main() {
if (uCut.w > .5 && vWorld.y < uCut.y) discard;
vec3 p = vWorld, px = dFdx(p), py = dFdy(p), face = normalize(cross(px, py)), n = normalize(vNormal), w = vShare, ray = normalize(p - uEye); if (dot(face, n) < 0.) face = -face;
float broken = 0.; for (int i = 0; i < 3; i++) if (fract(uGround[vGround[i]].w) > .25) broken += w[i];
n = normalize(mix(n, face, broken * .8));
Surface s; s.body = n; s.own = vec3(0.); s.metal = 0.; s.shine = 0.;
vec3 a = abs(n) * vec3(1., 1.25, 1.); bool top = a.y >= a.x && a.y >= a.z, sideX = !top && a.x >= a.z; vec2 uv = top ? p.xz : sideX ? vec2(p.z, -p.y) : vec2(p.x, -p.y), gx = top ? px.xz : sideX ? vec2(px.z, -px.y) : vec2(px.x, -px.y), gy = top ? py.xz : sideX ? vec2(py.z, -py.y) : vec2(py.x, -py.y);
if (vGround.x != vGround.y || vGround.x != vGround.z) {
float push = (wave(vec2(p.x * .19, p.z * .19 + p.y * .13) * 8.) - .5) * .7 + (wave(vec2(p.x * .9 + 7., p.z * .9 + p.y) * 8.) - .5) * .5;
if (vGround.y == vGround.x) { w.x += w.y; w.y = 0.; } if (vGround.z == vGround.x) { w.x += w.z; w.z = 0.; } if (vGround.z == vGround.y && w.y > 0.) { w.y += w.z; w.z = 0.; }
for (int i = 0; i < 3; i++) if (w[i] > 0.) w[i] = max(0., w[i] + ((vGround[i] & 1) == 1 ? push : -push) * .5 * (w[i] < 1. ? 1. : 0.));
w = w * w * w; w /= w.x + w.y + w.z + 1e-6;
} else w = vec3(1., 0., 0.);
vec3 c = vec3(0.); float rough = 0.; vec2 bend = vec2(0.);
for (int i = 0; i < 3; i++) if (w[i] > .004) {
vec4 g = uGround[vGround[i]], mean = uFlat[int(g.w)];
if (uTexture > .5 && mean.w >= 1.) { float layer = floor(mean.w) - 1.; vec4 t = textureGrad(uPattern, vec3(uv * .125, layer), gx * .125, gy * .125), h = textureGrad(uShape, vec3(uv * .125, layer), gx * .125, gy * .125); c += g.rgb * t.rgb * 1.9921875 * w[i]; rough += t.a * w[i]; bend += (h.rg * 255. - 128.) * .007874 * w[i]; }
else { c += g.rgb * mean.rgb * w[i]; rough += fract(mean.w) * w[i]; }
}
s.color = c * (.86 + wave(p.xz * .031 * 8.) * .28); s.rough = rough;
if (top) n += vec3(bend.x, 0., bend.y); else if (sideX) n += vec3(0., -bend.y, bend.x); else n += vec3(bend.x, -bend.y, 0.);
s.normal = normalize(n);
color = vec4(air(lit(s, p, ray, openAt(p, s.body), 1.), ray, distance(p, uEye)), 1.);
}`;
const grassVertex = `${HEAD}${LIGHT}
layout(location=0) in vec4 aBlade; layout(location=1) in vec4 aLook; // place + size, turn + lean + tone + chance
uniform mat4 uView; uniform vec4 uGrass; uniform vec3 uGrassColor, uFeet; out vec3 vWorld, vTone; out float vHigh;
void main() {
vec3 p = aBlade.xyz; float d = distance(p.xz, uEye.xz), k = gl_VertexID == 2 ? 1. : 0., share = 1. / (1. + pow(d / uGrass.y, 2.)), far = clamp((uGrass.x - d) / (uGrass.x * .3), 0., 1.);
float high = uGrass.z * aBlade.w * step(aLook.w, share) * far * smoothstep(0., .18, share - aLook.w + .12), wide = (.055 + d * .0032) * (.8 + aLook.x * .5);
vec2 to = normalize(uEye.xz - p.xz + 1e-4); float turn = (aLook.x - .5) * 1.5, cs = cos(turn), sn = sin(turn); vec2 side = vec2(-to.y * cs - to.x * sn, to.x * cs - to.y * sn);
float gust = wave(p.xz * .3 + uFogRange.w * vec2(6., 3.6)) - .5, t = uFogRange.w * 2.2 + p.x * .7 + p.z * .5; vec2 lean = vec2((aLook.y - .5) * .7 + .12, (fract(aLook.y * 7.3) - .5) * .7) * high + (gust * 1.5 + sin(t) * .08) * high * vec2(.8, .5);
vec2 away = p.xz - uFeet.xz; float near = length(away); if (near < 2.2 && abs(p.y - uFeet.y) < 2.5) { lean += away / (near + .1) * (2.2 - near) * .55 * high; high *= .55 + near * .2; }
p.xz += side * wide * (gl_VertexID == 0 ? -1. : gl_VertexID == 1 ? 1. : 0.) * step(.001, high) + lean * k; p.y += high * k - .05;
float dark = fract(aLook.z * 13.7); vHigh = k; vTone = uGrassColor * .62 * (.8 + aLook.z * .45) * (1. + (fract(aLook.z * 5.1) - .45) * .3 * vec3(.8, .25, -.4)) * (.9 + dark * .3); vWorld = p; gl_Position = uView * vec4(p, 1.);
}`;
const grassFragment = `${HEAD}${LIGHT}${SHADE}
in vec3 vWorld, vTone; in float vHigh; out vec4 color;
void main() { vec3 ray = normalize(vWorld - uEye); Surface s; s.normal = s.body = vec3(0., 1., 0.); s.color = vTone * (.5 + vHigh * .75); s.own = vec3(0.); s.rough = .9; s.metal = 0.; s.shine = 0.; color = vec4(air(lit(s, vWorld, ray, openAt(vWorld, s.body), 1.), ray, distance(vWorld, uEye)), 1.); }`;
const signVertex = `${HEAD}
layout(location=0) in vec3 aPlace; layout(location=1) in vec2 aUv; layout(location=2) in vec3 aNormal; layout(location=3) in vec4 aLook; uniform mat4 uView; out vec3 vWorld, vNormal; out vec2 vUv; flat out vec4 vLook;
void main() { vWorld = aPlace; vUv = aUv; vNormal = aNormal; vLook = aLook; gl_Position = uView * vec4(aPlace, 1.); gl_Position.z -= .0004 * gl_Position.w; }`;
const signFragment = `${HEAD}${LIGHT}${SHADE}
in vec3 vWorld, vNormal; in vec2 vUv; flat in vec4 vLook; uniform sampler2D uAtlas; uniform vec4 uCut; out vec4 color;
void main() { if (uCut.w > .5 && vWorld.y < uCut.y) discard; vec4 t = texture(uAtlas, vUv); if (t.a < .01) discard; t.rgb /= t.a; vec3 ray = normalize(vWorld - uEye); Surface s; s.normal = s.body = normalize(vNormal); s.color = t.rgb * (1. - vLook.x); s.own = t.rgb * vLook.x; s.rough = .55; s.metal = 0.; s.shine = 0.; color = vec4(air(lit(s, vWorld, ray, openAt(vWorld, s.body), 1.), ray, distance(vWorld, uEye)), t.a * vLook.y); }`;
const spriteVertex = `${HEAD}${LIGHT}
layout(location=0) in vec4 aPlace; layout(location=1) in vec4 aColor; layout(location=2) in vec4 aLook; // place + size; colour + opacity; kind, glow, turn, lit
uniform mat4 uView; uniform vec3 uRight, uUp; out vec2 vUv; out vec4 vColor; flat out vec4 vLook; out float vDeep; out vec3 vWorld;
void main() { vec2 c = vec2(gl_VertexID & 1, gl_VertexID >> 1) * 2. - 1.; float s = sin(aLook.z), k = cos(aLook.z); vec2 q = vec2(c.x * k + c.y * s, c.y * k - c.x * s) * aPlace.w * .5; vWorld = aPlace.xyz + uRight * q.x + uUp * q.y; vUv = c; vLook = aLook; vec3 light = uOutdoor + uEnv + uSun * .5; vColor = vec4(aColor.rgb * mix(vec3(1.2), light, aLook.w * (1. - aLook.y)), aColor.a); gl_Position = uView * vec4(vWorld, 1.); vDeep = gl_Position.w; }`;
const SPRITE = `
float spriteAlpha(int kind, vec2 p, float turn) {
float r = length(p);
if (kind == 2) return max(0., 1. - r) * (max(0., 1. - abs(p.x * p.y) * 26.) * .9 + max(0., 1. - r * 3.2));
if (kind == 1) return pow(max(0., 1. - r), 1.2) * (.45 + wave(vec2(p.x * .21 + turn * .4, p.y * .21) * 8.));
if (kind == 3) return min(1., max(0., 1. - sqrt(pow(p.x * (1.3 + p.y * .7), 2.) + p.y * p.y * .8)) * 1.8);
if (kind == 4) return max(0., 1. - abs(r - .8) / .16);
if (kind == 5) return max(0., 1. - sqrt(pow(p.x * 5., 2.) + p.y * p.y)) * 1.4;
return pow(max(0., 1. - r), 1.6);
}`;
const spriteFragment = `${HEAD}${LIGHT}${SPRITE}
in vec2 vUv; in vec4 vColor; flat in vec4 vLook; in float vDeep; in vec3 vWorld; uniform sampler2D uDepth; uniform vec2 uNearFar; out vec4 color;
void main() { float z = texelFetch(uDepth, ivec2(gl_FragCoord.xy), 0).r, behind = uNearFar.x * uNearFar.y / (uNearFar.y - z * (uNearFar.y - uNearFar.x)), a = clamp(spriteAlpha(int(vLook.x + .5), vUv, vLook.z), 0., 1.) * vColor.a * clamp((behind - vDeep) / .8, 0., 1.); if (a < .003) discard; vec3 c = air(vColor.rgb, normalize(vWorld - uEye), distance(vWorld, uEye)); color = vec4(c * a, a * (1. - vLook.y)); }`;
const ribbonVertex = `${HEAD}
layout(location=0) in vec3 aPlace; layout(location=1) in vec4 aColor; layout(location=2) in vec2 aSide; uniform mat4 uView; out vec4 vColor; out vec2 vSide; out vec3 vWorld; void main() { vColor = aColor; vSide = aSide; vWorld = aPlace; gl_Position = uView * vec4(aPlace, 1.); }`;
const ribbonFragment = `${HEAD}${LIGHT}
in vec4 vColor; in vec2 vSide; in vec3 vWorld; out vec4 color; void main() { float a = vColor.a * max(0., 1. - vSide.x * vSide.x); color = vec4(air(vColor.rgb * (.8 + vSide.y), normalize(vWorld - uEye), distance(vWorld, uEye)) * a, a * (1. - vSide.y)); }`;
const screenVertex = `${HEAD} out vec2 vUv; void main() { vec2 p = vec2((gl_VertexID << 1) & 2, gl_VertexID & 2); vUv = p; gl_Position = vec4(p * 2. - 1., 1., 1.); }`;
const skyFragment = `${HEAD}${LIGHT}
in vec2 vUv; uniform vec3 uRight, uUp, uFront; uniform vec2 uLens; out vec4 color;
void main() { vec2 p = (vUv * 2. - 1.) * uLens; vec3 d = normalize(uFront + uRight * p.x + uUp * p.y); color = vec4(skyPoint(d), 1.); }`;
const waterVertex = `${HEAD} layout(location=0) in vec3 aPlace; uniform mat4 uView; out vec3 vWorld; void main() { vWorld = aPlace; gl_Position = uView * vec4(aPlace, 1.); }`;
const waterFragment = `${HEAD}${LIGHT}${SHADE}
in vec3 vWorld; uniform sampler2D uScene, uDepth, uMirror; uniform vec4 uSea, uSeaLook; // colour + transparency; reflect, wave, speed, mirror picture (0 or 1)
uniform vec2 uNearFar, uSize; uniform mat4 uMirrorView; uniform vec3 uFront; out vec4 color;
float deepAt(vec2 uv) { float z = texture(uDepth, uv).r; return uNearFar.x * uNearFar.y / (uNearFar.y - z * (uNearFar.y - uNearFar.x)); }
void main() {
vec3 p = vWorld, ray = normalize(p - uEye); float d = distance(p, uEye), flatD = d * dot(ray, uFront), foot = d / uSize.y, calm = 1. / (1. + foot * 5.), t = uFogRange.w * uSeaLook.z * .05, power = .35 + min(1., uSeaLook.y) * 2.6;
vec2 q = p.xz; const float E = .02;
float a = wave(vec2(q.x * .021 + t * .11, q.y * .03 - t * .08) * 8.), b = wave(vec2(q.x * .06 - t * .2, q.y * .047 + t * .12) * 8.), c = wave(vec2(q.x * .021 + E + t * .11, q.y * .03 - t * .08) * 8.), e = wave(vec2(q.x * .06 - t * .2, q.y * .047 + E + t * .12) * 8.);
vec2 g = vec2(q.x * .21 + t * .3, q.y * .17 + t * .1); float fa = wave(g * 8.), fb = wave((g + vec2(E, 0.)) * 8.), fc = wave((g + vec2(0., E)) * 8.);
vec3 n = normalize(vec3(((a - c) * 1.5 + (fa - fb) * .8 * calm) * power * (.35 + calm), 1., ((b - e) * 1.5 + (fa - fc) * .8 * calm) * power * (.35 + calm)));
vec2 uv = gl_FragCoord.xy / uSize; float deep0 = deepAt(uv), push = min(1., max(0., deep0 - flatD) * .35) * (uSize.y / max(4., d)) * .55; vec2 moved = clamp(uv + vec2(n.x, -n.z) * push / uSize, .001, .999); float deep = deepAt(moved); vec3 under;
if (deep > flatD) under = texture(uScene, moved).rgb; else { deep = deep0; under = texture(uScene, uv).rgb; }
float way = max(0., deep - flatD) * (d / flatD), thick = (1.02 - uSea.w) * .16; vec3 through = exp(-way * thick * vec3(1.9, .95, .8));
float s = uDir.y > 0. ? sunAt(p, vec3(0., 1., 0.), uDir.y) : 1., glow = .42 * uDir.y * (.35 + .65 * s); vec3 deepColor = uSea.rgb * (uOutdoor + uEnv + uSun * glow), r = under * through + deepColor * (1. - through);
float nv = max(.02, -dot(n, ray)), fres = min(1., (.03 + .97 * pow(1. - nv, 4.2)) * (.45 + uSeaLook.x * .6)); vec3 m;
if (uSeaLook.w > .5) { vec4 k = uMirrorView * vec4(p + vec3(n.x, 0., n.z) * 5., 1.); m = min(vec3(3.), texture(uMirror, clamp(k.xy / k.w * .5 + .5, .002, .998)).rgb); } else { vec3 f = reflect(ray, n); f.y = abs(f.y); m = skyAt(f); vec4 cl = cloudAt(normalize(f + vec3(0., .01, 0.))); m = mix(m, cl.rgb, cl.a * .8 * uDay.x); }
r = mix(r, m, fres);
if (s > 0. && uDir.y > 0.) { vec3 h = normalize(uDir - ray); float nh = max(0., dot(n, h)); r += uSun * (pow(nh, 260.) * 1.4 + pow(nh, 60.) * .12) * s * (.3 + uSeaLook.x); }
float below = way * -ray.y, breath = .1 * sin(uFogRange.w * .8 + q.x * .05 + q.y * .04), seam = below < 1.1 ? max(0., 1. - below / (.35 + fa * .9 + breath)) * .42 : 0.;
if (seam > 0.) r = mix(r, vec3((uOutdoor.g + uEnv.g * .8 + uSun.g * uDir.y * s) * .85) * vec3(1., 1.02, 1.03), seam);
color = vec4(air(r, ray, d), 1.);
}`;
const openFragment = `${HEAD} // one direction for one layer of the net: is the way to the sky free?
in vec2 vUv; uniform sampler2DShadow uMap; uniform mat4 uTurn; uniform vec3 uLo, uSize; uniform float uLayer, uWeight, uUpward, uCell; uniform sampler3D uSolid; out vec4 color;
void main() { vec3 q = vec3(vUv.x, uLayer, vUv.y), p = uLo + q * uSize; if (texture(uSolid, q).r > .5) { color = vec4(0.); return; } vec3 v = (uTurn * vec4(p, 1.)).xyz * .5 + .5; float s = 0.; float e = 1.2 / float(textureSize(uMap, 0).x); for (int i = 0; i < 4; i++) s += texture(uMap, vec3(v.xy + vec2(i & 1, i >> 1) * e - e * .5, v.z - .0008)); s *= .25 * uWeight; color = vec4(s, s * uUpward, uWeight, 1.); }`;
const copyFragment = `${HEAD} in vec2 vUv; uniform sampler3D uFrom; uniform float uLayer; uniform vec2 uScale; out vec4 color; void main() { vec4 v = texelFetch(uFrom, ivec3(ivec2(gl_FragCoord.xy), int(uLayer)), 0); color = v.b < .001 ? vec4(0.) : vec4(clamp(v.r / uScale.x, 0., 1.), clamp(v.g / uScale.y, 0., 1.), 1., 1.); }`;
const brightFragment = `${HEAD} in vec2 vUv; uniform sampler2D uFrom; uniform vec4 uGlow; uniform vec2 uStep; out vec4 color; // threshold, exposure
void main() { vec3 s = vec3(0.); for (int i = 0; i < 4; i++) { vec3 c = min(vec3(60.), texture(uFrom, vUv + (vec2(i & 1, i >> 1) - .5) * uStep).rgb); float m = max(c.r, max(c.g, c.b)) * uGlow.y, e = m > uGlow.x ? min(1., (m - uGlow.x) / m) * min(1., 5. / m) * uGlow.y : 0.; if (e > 0.) { float q = m / uGlow.y; s += pow(max(c, vec3(0.)) / q, vec3(.4545)) * q * e; } } color = vec4(s * .25, 1.); }`;
const blurFragment = `${HEAD} in vec2 vUv; uniform sampler2D uFrom; uniform vec2 uStep; uniform float uKeep; out vec4 color;
void main() { vec3 s = texture(uFrom, vUv).rgb * .1964; s += (texture(uFrom, vUv + uStep * 1.4118).rgb + texture(uFrom, vUv - uStep * 1.4118).rgb) * .2969; s += (texture(uFrom, vUv + uStep * 3.2941).rgb + texture(uFrom, vUv - uStep * 3.2941).rgb) * .0945; s += (texture(uFrom, vUv + uStep * 5.1765).rgb + texture(uFrom, vUv - uStep * 5.1765).rgb) * .0104; color = vec4(s * uKeep, 1.); }`;
const cornerFragment = `${HEAD} // shade in near corners, from the depth picture alone, at half size
in vec2 vUv; uniform sampler2D uDepth; uniform vec2 uNearFar, uLens, uSize; out vec4 color;
float deep(vec2 uv) { float z = texture(uDepth, uv).r; return uNearFar.x * uNearFar.y / (uNearFar.y - z * (uNearFar.y - uNearFar.x)); }
vec3 at(vec2 uv) { float z = deep(uv); return vec3((uv * 2. - 1.) * uLens * z, z); }
void main() {
vec3 p = at(vUv); if (p.z > 140.) { color = vec4(1.); return; } vec2 px = 1. / uSize;
vec3 r = at(vUv + vec2(px.x, 0.)) - p, l = p - at(vUv - vec2(px.x, 0.)), u = at(vUv + vec2(0., px.y)) - p, d = p - at(vUv - vec2(0., px.y)); vec3 n = normalize(cross(abs(r.z) < abs(l.z) ? r : l, abs(u.z) < abs(d.z) ? u : d)); if (n.z > 0.) n = -n;
float dark = 0., start = fract(52.9829189 * fract(dot(floor(gl_FragCoord.xy), vec2(.06711056, .00583715)))) * 6.283, size = min(.12, 1.2 / (p.z * uLens.y));
for (int i = 0; i < 9; i++) { float a = start + float(i) * 2.39996, k = size * sqrt((float(i) + .6) / 9.); vec3 v = at(vUv + vec2(cos(a) * uLens.y / uLens.x, sin(a)) * k) - p; float d2 = dot(v, v); dark += max(0., dot(v, n) - .03 - p.z * .002) / (d2 + .12) * max(0., 1. - d2 / 11.5); }
color = vec4(vec3(max(.22, 1. - dark / 9. * 1.15)), 1.);
}`;
const cornerLayFragment = `${HEAD} in vec2 vUv; uniform sampler2D uFrom, uDepth; uniform vec2 uStep, uNearFar; uniform vec4 uHaze; out vec4 color; // smooths over 4 x 4 points, stops at edges, fades with the haze
float deep(vec2 uv) { float z = texture(uDepth, uv).r; return uNearFar.x * uNearFar.y / (uNearFar.y - z * (uNearFar.y - uNearFar.x)); }
void main() { float z = deep(vUv), s = 0., w = 0.; for (int y = -2; y < 2; y++) for (int x = -2; x < 2; x++) { vec2 q = vUv + (vec2(x, y) + .5) * uStep; float k = max(.001, 1. - abs(deep(q) - z) / z * 14.); s += texture(uFrom, q).r * k; w += k; } float a = mix(1., s / w, clamp(1.3 - z / 110., 0., 1.) * exp(-uHaze.x * z) * .72); color = vec4(vec3(a), 1.); }`;
const finishFragment = `${HEAD} in vec2 vUv; uniform sampler2D uFrom, uBloomA, uBloomB, uBloomC; uniform vec4 uLook; uniform vec4 uTone[3]; uniform vec4 uTint[3]; uniform int uTones; uniform vec4 uRays; uniform vec2 uSunAt; uniform sampler2D uDepth; out vec4 color; // exposure, bloom, retro, fade
vec3 shown(vec3 v) { return mix(v * 12.92, 1.055 * pow(max(v, vec3(1e-5)), vec3(1. / 2.4)) - .055, step(.0031308, v)); }
void main() {
vec3 c = texture(uFrom, vUv).rgb * uLook.x + (texture(uBloomA, vUv).rgb * .42 + texture(uBloomB, vUv).rgb * .32 + texture(uBloomC, vUv).rgb * .2) * uLook.y;
if (uRays.x > .004) { vec2 to = uSunAt - vUv; float fall = max(0., 1. - length(to * vec2(uRays.z, 1.)) / uRays.y); if (fall > 0.) { float s = 0.; for (int i = 0; i < 16; i++) { vec2 q = vUv + to * (float(i) + .5) / 16.; s += q.x < 0. || q.y < 0. || q.x > 1. || q.y > 1. ? .6 : step(.99999, texture(uDepth, q).r); } c += pow(s / 16., 1.5) * fall * fall * uRays.x * .9 * vec3(1., .94, .8); } }
c = uLook.z > .5 ? min(vec3(1.), c / (c + vec3(.75, .72, .72)) * 1.35) : clamp((c * (2.51 * c + .03)) / (c * (2.43 * c + .59) + .14), 0., 1.);
c = shown(c);
for (int i = 0; i < uTones; i++) { float g = dot(c, vec3(.2126, .7152, .0722)); c = ((g + (c - g) * (1. + uTone[i].z) - .5) * (1. + uTone[i].y) + .5 + uTone[i].x) * uTint[i].rgb; }
color = vec4(c * uLook.w + (fract(52.9829189 * fract(dot(floor(gl_FragCoord.xy), vec2(.06711056, .00583715)))) - .5) / 255., 1.);
}`;
const LAMP_TILE = 96;
const programs = {
part: [partVertex, partFragment], partDepth: [depthPartVertex, depthFragment], landDepth: [depthLandVertex, depthFragment], land: [landVertex, landFragment], grass: [grassVertex, grassFragment], sign: [signVertex, signFragment], sprite: [spriteVertex, spriteFragment],
ribbon: [ribbonVertex, ribbonFragment], sky: [screenVertex, skyFragment], water: [waterVertex, waterFragment], open: [screenVertex, openFragment], copy: [screenVertex, copyFragment], bright: [screenVertex, brightFragment], blur: [screenVertex, blurFragment],
corner: [screenVertex, cornerFragment], cornerLay: [screenVertex, cornerLayFragment], finish: [screenVertex, finishFragment],
};
const SHADERS = Object.fromEntries(Object.entries(programs).map(([name, [v, f]]) => [name, [v, f].map((text) => text.replaceAll("TILE", String(LAMP_TILE)))]));
return { LAMP_TILE, SHADERS };
})();
const M_solids_mjs = (() => { "use strict";
const made = new Map();
function solid(shape, sides = 0) {
const key = shape * 256 + sides;
if (made.has(key)) return made.get(key);
const place = [], tri = [], face = [];
const corner = (x, y, z) => place.push(x, y, z) / 3 - 1, flat = (f, ...c) => { for (let i = 2; i < c.length; i++) { tri.push(c[0], c[i - 1], c[i]); face.push(f); } };
if (shape === 0) {
const c = [];
for (const x of [-1, 1]) for (const y of [-1, 1]) for (const z of [-1, 1]) c.push(corner(x, y, z)); // 0 --- 1 --+ 2 -+- 3 -++ 4 +-- 5 +-+ 6 ++- 7 +++
flat(0, 4, 6, 7, 5); flat(1, 0, 1, 3, 2); flat(2, 2, 3, 7, 6); flat(3, 0, 4, 5, 1); flat(4, 1, 5, 7, 3); flat(5, 0, 2, 6, 4);
} else if (shape === 1) {
const a = corner(-1, -1, -1), b = corner(1, -1, -1), c = corner(1, -1, 1), d = corner(-1, -1, 1), e = corner(-1, 1, 1), f = corner(1, 1, 1);
flat(3, a, b, c, d); flat(4, d, c, f, e); flat(0, b, f, c); flat(1, a, d, e); flat(2, a, e, f, b);
} else if (shape === 2) { // the high corner stands right (+x) and in front (-z)
const a = corner(-1, -1, -1), b = corner(1, -1, -1), c = corner(1, -1, 1), d = corner(-1, -1, 1), t = corner(1, 1, -1);
flat(3, a, b, c, d); flat(0, b, t, c); flat(5, a, t, b); flat(2, d, c, t); flat(6, a, d, t);
} else if (shape === 3) {
const n = sides || 24, l = [], r = [];
for (let i = 0; i < n; i++) { const a = (i / n) * Math.PI * 2, y = Math.cos(a), z = Math.sin(a); l.push(corner(-1, y, z)); r.push(corner(1, y, z)); }
for (let i = 0; i < n; i++) { const j = (i + 1) % n; flat(7, l[i], l[j], r[j], r[i]); }
flat(0, ...r); flat(1, ...l.slice().reverse());
} else {
const n = sides || 24, rows = shape === 4 ? Math.max(4, n >> 1) : 10, rings = [];
for (let j = 0; j <= rows; j++) {
const t = (j / rows) * Math.PI - Math.PI / 2;
let y = Math.sin(t), r = Math.cos(t);
if (shape === 5) { const k = 0.42, s = [[0, -1], [1 - k, -1]]; for (let q = 1; q < 4; q++) { const a = ((q / 4) * Math.PI) / 2; s.push([1 - k + k * Math.sin(a), -1 + k - k * Math.cos(a)]); } const all = [...s, [1, -1 + k], ...[[1, -1 + k], ...s.slice().reverse()].slice(0).map(([a, b]) => [a, -b])]; const p = all[Math.round((j / rows) * (all.length - 1))]; [r, y] = p; }
const ring = [];
if (r < 1e-4) ring.push(corner(0, y, 0)); else for (let i = 0; i < n; i++) { const a = (i / n) * Math.PI * 2; ring.push(corner(Math.cos(a) * r, y, Math.sin(a) * r)); }
rings.push(ring);
}
for (let j = 0; j < rows; j++) { const a = rings[j], b = rings[j + 1]; for (let i = 0; i < n; i++) { const k = (i + 1) % n; if (a.length === 1) flat(7, a[0], b[i], b[k]); else if (b.length === 1) flat(7, a[i], b[0], a[k]); else flat(7, a[i], b[i], b[k], a[k]); } }
}
const out = { place: new Float32Array(place), tri: new Uint16Array(tri), face: new Uint8Array(face) };
made.set(key, out);
return out;
}
const sidesFor = (pixels) => (pixels < 3 ? 6 : pixels < 8 ? 10 : pixels < 22 ? 16 : pixels < 60 ? 24 : pixels < 160 ? 36 : 56);
return { sidesFor, solid };
})();
const M_terrain_mjs = (() => { "use strict";
const { GROUND_MATERIALS } = M_materials_mjs;
const { hash } = M_maths_mjs;
const VOXEL = 4, CHUNK = 32;
const CELLS = CHUNK * CHUNK * CHUNK;
const chunkKey = (x, y, z) => ((x + 512) * 1024 + (y + 512)) * 1024 + (z + 512);
const FULL = Float32Array.from({ length: 256 }, (_, i) => (i + 1) / 256);
const ROUGH = { Rock: 0.3, Slate: 0.24, Basalt: 0.28, Limestone: 0.16, Sandstone: 0.18, Glacier: 0.22, CrackedLava: 0.14, Ice: 0.08, Cobblestone: 0.1 };
function readTerrain(bytes) {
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
for (let cy = this.chunkHi[1]; cy >= this.chunkLo[1]; cy--) {
if (this.chunks.has(chunkKey(Math.floor(x / 128), cy, Math.floor(z / 128)))) return this.groundBelow(x, (cy + 1) * CHUNK * VOXEL + 2, z);
}
return null;
}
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
for (let r = 0, i = 0; r < N2; r++) { const first = field[i] > 0; let same = true; for (const end = i + N; i < end; i++) if (field[i] > 0 !== first) same = false; row[r] = same ? (first ? 1 : 0) : 2; }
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
floor() {
let lowest = Infinity;
for (const chunk of this.chunks.values()) {
if (chunk.y * CHUNK >= lowest || (chunk.one >= 0 && chunk.one >> 16 < 2)) continue;
const { matter } = chunk;
for (let i = 0; i < CELLS; i++) if (matter[i] > 1) { lowest = Math.min(lowest, chunk.y * CHUNK + (i >> 10)); break; }
}
return lowest;
}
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
for (let o = field.length - 1; o >= 0; o--) { const full = field[o], over = o + 1296 < field.length ? field[o + 1296] > 0 : full === 1; field[o] = full > 0 ? (over ? 1 : full) : (o >= 1296 ? field[o - 1296] : 0) - 1; }
return true;
}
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
class Grow {
constructor(Kind, room) { this.list = new Kind(room); this.size = 0; this.Kind = Kind; }
room(more) { if (this.size + more > this.list.length) { const next = new this.Kind(Math.max(this.list.length * 2, this.size + more)); next.set(this.list.subarray(0, this.size)); this.list = next; } }
add(v) { if (this.size >= this.list.length) this.room(1); this.list[this.size++] = v; }
add3(a, b, c) { if (this.size + 3 > this.list.length) this.room(3); const { list } = this; let s = this.size; list[s++] = a; list[s++] = b; list[s++] = c; this.size = s; }
done() { return this.list.slice(0, this.size); }
}
return { CHUNK, Grow, VOXEL, readTerrain };
})();
const M_world_mjs = (() => { "use strict";
const { FORCE, GLASS, MATERIALS, NEON, materialNumber } = M_materials_mjs;
const { LAMP } = M_light_mjs;
const { hash, lin3, numbers } = M_maths_mjs;
const { meshOf } = M_meshes_mjs;
const { readTerrain } = M_terrain_mjs;
const SHAPES = ["block", "wedge", "corner", "cylinder", "ball", "head"]; // from 6 on: world.meshes[shape - 6]
const CASTS = 1, CLEAR = 2, GLOWS = 4, FIGURE = 8, SIGNED = 16, STUDS = 32, UNKNOWN = 64, BOTH = 128;
const FACES = ["Right", "Left", "Top", "Bottom", "Back", "Front"];
const FACE_AXES = {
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
function inside(c, x, y, z, angle = 0, axis = "z") {
const out = [c[0] + c[3] * x + c[4] * y + c[5] * z, c[1] + c[6] * x + c[7] * y + c[8] * z, c[2] + c[9] * x + c[10] * y + c[11] * z];
const s = Math.sin(angle), k = Math.cos(angle), r = axis === "z" ? [k, -s, 0, s, k, 0, 0, 0, 1] : axis === "x" ? [1, 0, 0, 0, k, -s, 0, s, k] : [k, 0, s, 0, 1, 0, -s, 0, k];
for (let i = 0; i < 3; i++) for (let j = 0; j < 3; j++) out.push(c[3 + i * 3] * r[j] + c[4 + i * 3] * r[3 + j] + c[5 + i * 3] * r[6 + j]);
return out;
}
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
const e = [[0, 0, 0], [0, 0, 0], [0, 0, 0]]; e[0][k] = Math.cos(angle); e[0][tall] = Math.sin(angle); e[1][k] = -Math.sin(angle); e[1][tall] = Math.cos(angle);
e[2] = [e[0][1] * e[1][2] - e[0][2] * e[1][1], e[0][2] * e[1][0] - e[0][0] * e[1][2], e[0][0] * e[1][1] - e[0][1] * e[1][0]];
for (let i = 0; i < 3; i++) for (let j = 0; j < 3; j++) for (let m = 0; m < 3; m++) r[i * 3 + j] += c[3 + i * 3 + m] * e[j][m];
const q = inside(c, ...p); parts.add([q[0], q[1], q[2], ...r], [long, t * 0.8, t * 0.8], 0, color, material, 1, CASTS, source); void third;
}
}
function addFigure(parts, x, y, z, turn = 0, walk = 0.9, stride = 0.45, air = 0) {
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
function makeWorld(scene, bytes = null, options = {}) {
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
const usedMaterials = (world) => { const set = new Set([1]); for (let i = 0; i < world.parts.count; i++) set.add(world.parts.material[i]); return set; };
const along = (list, t, k = 1) => { for (let i = 1; i < list.length; i++) if (t <= list[i][0]) { const a = list[i - 1], b = list[i], f = (t - a[0]) / Math.max(1e-6, b[0] - a[0]); return a[k] + (b[k] - a[k]) * f; } return list[list.length - 1]?.[k] ?? 0; };
const SPRITES = ["dot", "puff", "star", "flame", "ring", "drop"];
function spriteOf(tex = "") {
const t = tex.toLowerCase();
return /smoke|fog|dust|cloud|puff|steam|mist/.test(t) ? 1 : /spark|star|glint|shine|twinkle/.test(t) ? 2 : /fire|flame/.test(t) ? 3 : /ring|wave|shock|circle/.test(t) ? 4 : /rain|drop|water|splash/.test(t) ? 5 : 0;
}
function readySparks(scene, most = 9000) {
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
function sparksAt(ready, time) {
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
function ribbons(scene) {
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
return { BOTH, CASTS, CLEAR, FACES, FACE_AXES, FIGURE, GLASS, GLOWS, MATERIALS, NEON, SHAPES, SIGNED, SPRITES, STUDS, UNKNOWN, addFigure, inside, makeWorld, readySparks, ribbons, sparksAt, spriteOf, usedMaterials };
})();
const M_walk_stage_mjs = (() => { "use strict";
const { lampCells } = M_walk_cells_mjs;
const { cloudTile, lin3, toShown } = M_maths_mjs;
const { FORCE, GROUND_MATERIALS, MATERIALS, materialFacts, paintMaterial } = M_materials_mjs;
const { SHADERS, LAMP_TILE } = M_walk_shaders_mjs;
const { solid } = M_solids_mjs;
const { CASTS, CLEAR, FACE_AXES, FACES, GLOWS, STUDS, readySparks, sparksAt } = M_world_mjs;
const { paintBoard } = M_letters_mjs;
const BROKEN = new Set(["Rock", "Slate", "Basalt", "Limestone", "Sandstone", "Glacier"]), STRIDE = 48, CELL = 96, SIDES = [0, 0, 0, 20, 20, 20], FAR = 7000, NEAR = 0.3;
const DETAIL = [
{ name: "low", scale: 0.75, samples: 0, sun: [1024, 1024], mirror: 0, corners: false, grass: [42, 11, 0.4], pattern: 128, atlas: 1024, dirs: 12 },
{ name: "middle", scale: 1, samples: 2, sun: [1536, 1536, 1024], mirror: 0, corners: false, grass: [58, 14, 0.7], pattern: 256, atlas: 2048, dirs: 18 },
{ name: "high", scale: 1, samples: 4, sun: [2048, 2048, 1536], mirror: 0.5, corners: true, grass: [76, 17, 1], pattern: 256, atlas: 2048, dirs: 24 },
];
const times = (a, b) => { const o = new Float32Array(16); for (let c = 0; c < 4; c++) for (let r = 0; r < 4; r++) o[c * 4 + r] = a[r] * b[c * 4] + a[4 + r] * b[c * 4 + 1] + a[8 + r] * b[c * 4 + 2] + a[12 + r] * b[c * 4 + 3]; return o; };
function lens(eye, look, fov, ratio, near = NEAR, far = FAR) {
let f = [look[0] - eye[0], look[1] - eye[1], look[2] - eye[2]]; const l = Math.hypot(...f) || 1; f = f.map((v) => v / l); if (Math.abs(f[1]) > 0.9999) f = [0, f[1], -0.001];
const n = Math.hypot(f[0], f[2]), r = [-f[2] / n, 0, f[0] / n], u = [r[1] * f[2] - r[2] * f[1], r[2] * f[0] - r[0] * f[2], r[0] * f[1] - r[1] * f[0]], k = 1 / Math.tan((fov * Math.PI) / 360);
const place = new Float32Array([r[0], u[0], -f[0], 0, r[1], u[1], -f[1], 0, r[2], u[2], -f[2], 0, -(r[0] * eye[0] + r[1] * eye[1] + r[2] * eye[2]), -(u[0] * eye[0] + u[1] * eye[1] + u[2] * eye[2]), f[0] * eye[0] + f[1] * eye[1] + f[2] * eye[2], 1]);
const glass = new Float32Array([k / ratio, 0, 0, 0, 0, k, 0, 0, 0, 0, (far + near) / (near - far), -1, 0, 0, (2 * far * near) / (near - far), 0]);
return { eye, r, u, f, view: times(glass, place), glass, place, tall: 1 / k, wide: ratio / k, fov };
}
function flatLens(axes, x, y, z, half, deep) { // looks along -Z of the axes at the place x, y, z (in the axes)
const [X, Y, Z] = axes; return new Float32Array([X[0] / half, Y[0] / half, -Z[0] / deep, 0, X[1] / half, Y[1] / half, -Z[1] / deep, 0, X[2] / half, Y[2] / half, -Z[2] / deep, 0, -x / half, -y / half, z / deep, 1]);
}
function axesOf(z) { const l = Math.hypot(...z), Z = z.map((v) => v / l), up = Math.abs(Z[1]) > 0.99 ? [0, 0, -1] : [0, 1, 0], x = [up[1] * Z[2] - up[2] * Z[1], up[2] * Z[0] - up[0] * Z[2], up[0] * Z[1] - up[1] * Z[0]], n = Math.hypot(...x), X = x.map((v) => v / n); return [X, [Z[1] * X[2] - Z[2] * X[1], Z[2] * X[0] - Z[0] * X[2], Z[0] * X[1] - Z[1] * X[0]], Z]; }
const planesOf = (m) => [[1, 0], [-1, 0], [1, 1], [-1, 1], [1, 2], [-1, 2]].map(([s, r]) => [m[3] + s * m[r], m[7] + s * m[4 + r], m[11] + s * m[8 + r], m[15] + s * m[12 + r]]);
const inside = (planes, lo, hi) => planes.every(([a, b, c, d]) => a * (a > 0 ? hi[0] : lo[0]) + b * (b > 0 ? hi[1] : lo[1]) + c * (c > 0 ? hi[2] : lo[2]) + d > 0);
function turnOf(t, o = 0) { // three rows of a turn as four numbers
const a = t[o], b = t[o + 1], c = t[o + 2], d = t[o + 3], e = t[o + 4], f = t[o + 5], g = t[o + 6], h = t[o + 7], i = t[o + 8], s = a + e + i; let x, y, z, w;
if (s > 0) { const k = Math.sqrt(s + 1) * 2; w = k / 4; x = (h - f) / k; y = (c - g) / k; z = (d - b) / k; } else if (a > e && a > i) { const k = Math.sqrt(1 + a - e - i) * 2; w = (h - f) / k; x = k / 4; y = (b + d) / k; z = (c + g) / k; } else if (e > i) { const k = Math.sqrt(1 + e - a - i) * 2; w = (c - g) / k; x = (b + d) / k; y = k / 4; z = (f + h) / k; } else { const k = Math.sqrt(1 + i - a - e) * 2; w = (d - b) / k; x = (c + g) / k; y = (f + h) / k; z = k / 4; }
return [x, y, z, w];
}
class Stage {
constructor(canvas, world, { detail = 2, moving = {}, scene = null } = {}) {
const gl = canvas.getContext("webgl2", { antialias: false, alpha: false, depth: false, powerPreference: "high-performance", preserveDrawingBuffer: false });
if (!gl) throw new Error("no-webgl2");
this.gl = gl; this.canvas = canvas; this.world = world; this.detail = detail; this.set = DETAIL[detail]; this.time = 0; this.scale = this.set.scale; this.programs = new Map(); this.targets = new Map(); this.textures = {}; this.left = []; this.frame = 0; this.calls = 0;
this.float = gl.getExtension("EXT_color_buffer_float"); this.half = this.float || gl.getExtension("EXT_color_buffer_half_float"); if (!this.half) throw new Error("no-float");
this.sharp = gl.getExtension("EXT_texture_filter_anisotropic"); this.empty = gl.createVertexArray();
gl.enable(gl.DEPTH_TEST); gl.enable(gl.CULL_FACE); gl.clearColor(0, 0, 0, 1);
this.makeParts(moving); this.makeLand(); this.makeWater(); this.makeSigns(); this.makeLamps(); this.makeStore();
this.ready = readySparks(scene ?? {}, detail ? 1600 : 500); this.spriteData = new Float32Array(12 * 4000); this.spriteBuffer = this.buffer(this.spriteData, gl.DYNAMIC_DRAW); this.spriteArray = this.array([[0, 4, 0, 0], [1, 4, 16, 0], [2, 4, 32, 0]], this.spriteBuffer, 48, 1); this.makeRibbons();
this.left.push(...this.openSteps());
}
program(name) {
if (this.programs.has(name)) return this.programs.get(name);
const { gl } = this, made = gl.createProgram(), shaders = SHADERS[name].map((text, i) => { const s = gl.createShader(i ? gl.FRAGMENT_SHADER : gl.VERTEX_SHADER); gl.shaderSource(s, text); gl.compileShader(s); gl.attachShader(made, s); return s; });
gl.linkProgram(made);
if (!gl.getProgramParameter(made, gl.LINK_STATUS)) throw new Error(`${name}: ${shaders.map((s) => gl.getShaderInfoLog(s)).filter(Boolean).join("\n") || gl.getProgramInfoLog(made)}`);
const spots = {}; let unit = 0;
for (let i = 0, n = gl.getProgramParameter(made, gl.ACTIVE_UNIFORMS); i < n; i++) { const u = gl.getActiveUniform(made, i), key = u.name.replace("[0]", ""), at = gl.getUniformLocation(made, u.name), sampler = [gl.SAMPLER_2D, gl.SAMPLER_3D, gl.SAMPLER_2D_ARRAY, gl.SAMPLER_2D_SHADOW, gl.UNSIGNED_INT_SAMPLER_2D].includes(u.type); spots[key] = { at, type: u.type, many: u.size > 1, unit: sampler ? unit++ : -1 }; }
const program = { made, spots }; this.programs.set(name, program); return program;
}
use(name, ...values) {
const { gl } = this, program = this.program(name); if (this.now !== program) { gl.useProgram(program.made); this.now = program; }
for (const list of values) for (const key in list) this.uniform(key, list[key]);
return program;
}
uniform(key, v) {
const { gl } = this, u = this.now.spots[key]; if (!u || v === undefined || v === null) return;
if (u.unit >= 0) { gl.activeTexture(gl.TEXTURE0 + u.unit); gl.bindTexture(u.type === gl.SAMPLER_3D ? gl.TEXTURE_3D : u.type === gl.SAMPLER_2D_ARRAY ? gl.TEXTURE_2D_ARRAY : gl.TEXTURE_2D, v); gl.uniform1i(u.at, u.unit); return; }
switch (u.type) {
case gl.FLOAT: u.many ? gl.uniform1fv(u.at, v) : gl.uniform1f(u.at, v); break; case gl.INT: gl.uniform1i(u.at, v); break; case gl.FLOAT_VEC2: gl.uniform2fv(u.at, v); break; case gl.FLOAT_VEC3: gl.uniform3fv(u.at, v); break;
case gl.FLOAT_VEC4: gl.uniform4fv(u.at, v); break; case gl.FLOAT_MAT4: gl.uniformMatrix4fv(u.at, false, v); break;
}
}
buffer(data, how, kind) { const { gl } = this, b = gl.createBuffer(), target = kind ?? gl.ARRAY_BUFFER; gl.bindVertexArray(null); gl.bindBuffer(target, b); gl.bufferData(target, data, how ?? gl.STATIC_DRAW); return b; }
attributes(list, buffer, stride, step = 0, from = 0) { const { gl } = this; gl.bindBuffer(gl.ARRAY_BUFFER, buffer); for (const [at, n, offset, kind] of list) { gl.enableVertexAttribArray(at); if (kind === 2) gl.vertexAttribIPointer(at, n, gl.UNSIGNED_BYTE, stride, offset + from); else gl.vertexAttribPointer(at, n, kind ? gl.UNSIGNED_BYTE : gl.FLOAT, kind === 1, stride, offset + from); gl.vertexAttribDivisor(at, step); } }
array(list, buffer, stride, step = 0, index = null) { const { gl } = this, v = gl.createVertexArray(); gl.bindVertexArray(v); this.attributes(list, buffer, stride, step); if (index) gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, index); gl.bindVertexArray(null); return v; }
texture({ target, w, h, d = 0, format, from = null, kind, type, filter, wrap, mips = false, compare = false, sharp = false }) {
const { gl } = this, t = gl.createTexture(), at = target ?? gl.TEXTURE_2D; gl.activeTexture(gl.TEXTURE0); gl.bindTexture(at, t); this.now = null;
if (d) gl.texImage3D(at, 0, format, w, h, d, 0, kind, type, from); else gl.texImage2D(at, 0, format, w, h, 0, kind, type, from);
gl.texParameteri(at, gl.TEXTURE_MAG_FILTER, filter ?? gl.LINEAR); gl.texParameteri(at, gl.TEXTURE_MIN_FILTER, mips ? gl.LINEAR_MIPMAP_LINEAR : filter ?? gl.LINEAR);
for (const side of [gl.TEXTURE_WRAP_S, gl.TEXTURE_WRAP_T, ...(d ? [gl.TEXTURE_WRAP_R] : [])]) gl.texParameteri(at, side, wrap ?? gl.CLAMP_TO_EDGE);
if (compare) { gl.texParameteri(at, gl.TEXTURE_COMPARE_MODE, gl.COMPARE_REF_TO_TEXTURE); gl.texParameteri(at, gl.TEXTURE_COMPARE_FUNC, gl.LEQUAL); }
if (sharp && this.sharp) gl.texParameterf(at, this.sharp.TEXTURE_MAX_ANISOTROPY_EXT, Math.min(8, gl.getParameter(this.sharp.MAX_TEXTURE_MAX_ANISOTROPY_EXT)));
if (mips) gl.generateMipmap(at); return t;
}
depthMap(n, compare = true) { const { gl } = this; return this.texture({ w: n, h: n, format: gl.DEPTH_COMPONENT24, kind: gl.DEPTH_COMPONENT, type: gl.UNSIGNED_INT, filter: compare ? gl.LINEAR : gl.NEAREST, compare }); }
target(name, w, h, { samples = 0, depth = false, bytes = false } = {}) {
const key = `${w} ${h} ${samples}`, old = this.targets.get(name); if (old?.key === key) return old;
const { gl } = this; if (old) { gl.deleteFramebuffer(old.frame); for (const t of [old.color, old.depth]) if (t) (old.samples ? gl.deleteRenderbuffer(t) : gl.deleteTexture(t)); }
const made = { key, w, h, samples, frame: gl.createFramebuffer(), color: null, depth: null }, format = bytes ? gl.RGBA8 : this.float ? gl.R11F_G11F_B10F : gl.RGBA16F;
if (samples) {
for (const [which, f, at] of [["color", format, gl.COLOR_ATTACHMENT0], ["depth", gl.DEPTH_COMPONENT24, gl.DEPTH_ATTACHMENT]]) { made[which] = gl.createRenderbuffer(); gl.bindRenderbuffer(gl.RENDERBUFFER, made[which]); gl.renderbufferStorageMultisample(gl.RENDERBUFFER, samples, f, w, h); gl.bindFramebuffer(gl.FRAMEBUFFER, made.frame); gl.framebufferRenderbuffer(gl.FRAMEBUFFER, at, gl.RENDERBUFFER, made[which]); }
} else {
made.color = this.texture({ w, h, format, kind: bytes ? gl.RGBA : this.float ? gl.RGB : gl.RGBA, type: bytes ? gl.UNSIGNED_BYTE : this.float ? gl.FLOAT : gl.HALF_FLOAT }); gl.bindFramebuffer(gl.FRAMEBUFFER, made.frame); gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, made.color, 0);
if (depth) { made.depth = this.texture({ w, h, format: gl.DEPTH_COMPONENT24, kind: gl.DEPTH_COMPONENT, type: gl.UNSIGNED_INT, filter: gl.NEAREST }); gl.bindFramebuffer(gl.FRAMEBUFFER, made.frame); gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.TEXTURE_2D, made.depth, 0); }
}
this.targets.set(name, made); return made;
}
into(target) { const { gl } = this; gl.bindFramebuffer(gl.FRAMEBUFFER, target ? target.frame : null); gl.viewport(0, 0, target ? target.w : this.canvas.width, target ? target.h : this.canvas.height); }
screen(name, ...values) { const { gl } = this; this.use(name, ...values); gl.bindVertexArray(this.empty); gl.disable(gl.CULL_FACE); gl.drawArrays(gl.TRIANGLES, 0, 3); gl.enable(gl.CULL_FACE); }
makeParts(moving) {
const { gl, world, world: { parts } } = this, group = new Int32Array(parts.count).fill(-1), names = Object.keys(moving);
names.forEach((name, g) => { for (const i of moving[name]) group[i] = g; });
this.bodies = SIDES.map((sides, shape) => { const s = solid(shape, sides), out = new Float32Array(s.tri.length * 4); for (let t = 0; t < s.tri.length; t++) { const v = s.tri[t] * 3; out.set([s.place[v], s.place[v + 1], s.place[v + 2], s.face[(t / 3) | 0]], t * 4); } return { buffer: this.buffer(out), count: s.tri.length }; });
for (const { place, tri, tone } of world.meshes) { // shapes from files: the last number says 8, or 16 and the colour of the triangle
const out = new Float32Array(tri.length * 4); for (let t = 0; t < tri.length; t++) { const v = tri[t] * 3, k = t - (t % 3); out.set([place[v], place[v + 1], place[v + 2], tone ? 16 + tone[k] * 4096 + tone[k + 1] * 64 + tone[k + 2] : 8], t * 4); }
this.bodies.push({ buffer: this.buffer(out), count: tri.length });
}
const write = (list) => { const data = new ArrayBuffer(Math.max(1, list.length) * STRIDE), f = new Float32Array(data), b = new Uint8Array(data); list.forEach((i, n) => this.writePart(f, b, n, i)); return data; };
const cells = new Map(), clear = []; this.casts = [];
for (let i = 0; i < parts.count; i++) {
if (group[i] >= 0) continue;
if (parts.flags[i] & CLEAR) { if (parts.alpha[i] > 0.02) clear.push(i); continue; }
const big = Math.max(parts.half[i * 3], parts.half[i * 3 + 1], parts.half[i * 3 + 2]) > CELL, key = `${parts.shape[i]} ${big ? "big" : `${Math.floor(parts.place[i * 3] / CELL)} ${Math.floor(parts.place[i * 3 + 2] / CELL)}`}`; if (!cells.has(key)) cells.set(key, []); cells.get(key).push(i);
}
const all = []; this.cells = [];
for (const list of [...cells.values()].sort((a, b) => parts.shape[a[0]] - parts.shape[b[0]])) { list.sort((a, b) => (parts.flags[b] & CASTS) - (parts.flags[a] & CASTS)); const box = this.boxOf(list); this.cells.push({ shape: parts.shape[list[0]], from: all.length, count: list.length, casts: list.filter((i) => parts.flags[i] & CASTS).length, ...box }); all.push(...list); }
this.still = this.partArrays(this.buffer(write(all)));
this.clear = clear; this.clearData = new ArrayBuffer(Math.max(1, clear.length) * STRIDE); this.clearArrays = this.partArrays(this.buffer(this.clearData, gl.DYNAMIC_DRAW)); this.clearSorted = "";
this.moving = {};
names.forEach((name) => { const list = [...moving[name]].sort((a, b) => parts.shape[a] - parts.shape[b]), data = write(list), runs = []; list.forEach((i, n) => { const last = runs[runs.length - 1]; if (last?.shape === parts.shape[i]) last.count++; else runs.push({ shape: parts.shape[i], from: n, count: 1 }); }); this.moving[name] = { list, data, runs, arrays: this.partArrays(this.buffer(data, gl.DYNAMIC_DRAW)), shown: true, casts: true }; });
}
writePart(f, b, n, i) {
const { parts } = this.world, o = n * 12, c = n * STRIDE, m = parts.material[i], facts = materialFacts(MATERIALS[m]);
f.set(parts.place.subarray(i * 3, i * 3 + 3), o); f.set(turnOf(parts.turn, i * 9), o + 3); f.set(parts.half.subarray(i * 3, i * 3 + 3), o + 7);
for (let k = 0; k < 3; k++) b[c + 40 + k] = Math.round(Math.min(1, toShown(parts.color[i * 3 + k])) * 255);
b[c + 43] = Math.round(parts.alpha[i] * 255); b[c + 44] = m; b[c + 45] = (parts.flags[i] & GLOWS ? 4 : 0) | (m === FORCE ? 16 : 0) | (parts.flags[i] & STUDS ? 32 : 0) | (facts.metal ? 64 : 0); b[c + 46] = parts.studs[i]; b[c + 47] = Math.round(Math.min(1, parts.shine[i]) * 255);
}
boxOf(list) { const { place, turn, half } = this.world.parts, lo = [Infinity, Infinity, Infinity], hi = [-Infinity, -Infinity, -Infinity]; for (const i of list) for (let k = 0; k < 3; k++) { const r = Math.abs(turn[i * 9 + k * 3]) * half[i * 3] + Math.abs(turn[i * 9 + k * 3 + 1]) * half[i * 3 + 1] + Math.abs(turn[i * 9 + k * 3 + 2]) * half[i * 3 + 2]; lo[k] = Math.min(lo[k], place[i * 3 + k] - r); hi[k] = Math.max(hi[k], place[i * 3 + k] + r); } return { lo, hi }; }
partArrays(buffer) { const { gl } = this; return { buffer, list: this.bodies.map((body) => { const v = gl.createVertexArray(); gl.bindVertexArray(v); this.attributes([[0, 4, 0, 0]], body.buffer, 16); this.attributes(PART, buffer, STRIDE, 1); gl.bindVertexArray(null); return v; }) }; }
runs(arrays, shape, from, count) { // so many bodies of one shape, from a place in the list on
const { gl } = this; if (!count) return; gl.bindVertexArray(arrays.list[shape]); this.attributes(PART, arrays.buffer, STRIDE, 1, from * STRIDE); gl.drawArraysInstanced(gl.TRIANGLES, 0, this.bodies[shape].count, count); this.calls++;
}
move(name, change) { // change(parts, list) writes new places into world.parts; then the card gets them
const m = this.moving[name]; if (!m) return; const { gl, world: { parts } } = this; change?.(parts, m.list);
const f = new Float32Array(m.data), b = new Uint8Array(m.data); m.list.forEach((i, n) => this.writePart(f, b, n, i)); gl.bindBuffer(gl.ARRAY_BUFFER, m.arrays.buffer); gl.bufferSubData(gl.ARRAY_BUFFER, 0, m.data);
}
makeLand() {
const { gl, world } = this, mesh = world.land?.mesh(); this.land = null; this.mesh = mesh; if (!mesh?.index.length) return;
const { place, normal, ground, index } = mesh, n = place.length / 3, data = new ArrayBuffer(n * 28), f = new Float32Array(data), b = new Uint8Array(data);
for (let i = 0; i < n; i++) { f.set(place.subarray(i * 3, i * 3 + 3), i * 7); f.set(normal.subarray(i * 3, i * 3 + 3), i * 7 + 3); b.fill(ground[i], i * 28 + 24, i * 28 + 27); }
const same = [], mixed = [], blocks = [];
for (const block of mesh.blocks) {
const from = same.length, start = mixed.length; for (let t = block.from; t < block.from + block.count; t += 3) { const a = index[t], c = index[t + 1], d = index[t + 2]; if (ground[a] === ground[c] && ground[a] === ground[d]) same.push(a, c, d); else mixed.push(a, c, d); }
blocks.push({ lo: block.lo, hi: block.hi, from, count: same.length - from, start, many: mixed.length - start });
}
const wide = new ArrayBuffer(Math.max(1, mixed.length) * 40), wf = new Float32Array(wide), wb = new Uint8Array(wide);
for (let t = 0; t < mixed.length; t++) { const i = mixed[t], tri = t - (t % 3); wf.set(place.subarray(i * 3, i * 3 + 3), t * 10); wf.set(normal.subarray(i * 3, i * 3 + 3), t * 10 + 3); for (let k = 0; k < 3; k++) { wb[t * 40 + 24 + k] = ground[mixed[tri + k]]; wf[t * 10 + 7 + k] = t % 3 === k ? 1 : 0; } }
const buffer = this.buffer(data), list = this.buffer(new Uint32Array(same), gl.STATIC_DRAW, gl.ELEMENT_ARRAY_BUFFER);
this.land = { blocks, plain: this.array([[0, 3, 0, 0], [1, 3, 12, 0], [2, 4, 24, 2]], buffer, 28, 0, list), mixed: this.array([[0, 3, 0, 0], [1, 3, 12, 0], [2, 4, 24, 2], [3, 3, 28, 0]], this.buffer(wide), 40) };
this.ground = new Float32Array(24 * 4); GROUND_MATERIALS.forEach((name, i) => { const c = lin3(world.colors[name] ?? [0.58, 0.58, 0.58]); this.ground.set([...c, Math.max(0, MATERIALS.indexOf(name)) + (BROKEN.has(name) ? 0.5 : 0)], i * 4); });
if (world.grass > 0) this.makeGrass();
}
makeGrass() {
const { place, normal, ground, index } = this.mesh, fields = new Map(), F = 16;
for (let t = 0; t < index.length; t += 3) { const a = index[t], b = index[t + 1], c = index[t + 2]; if ((ground[a] !== 2 && ground[b] !== 2 && ground[c] !== 2) || normal[a * 3 + 1] < 0.72) continue; const key = `${Math.floor((place[a * 3] + place[b * 3] + place[c * 3]) / 3 / F)} ${Math.floor((place[a * 3 + 2] + place[b * 3 + 2] + place[c * 3 + 2]) / 3 / F)}`; if (!fields.has(key)) fields.set(key, []); fields.get(key).push(t); }
this.meadow = { fields: [...fields].map(([key, list]) => { const [x, z] = key.split(" ").map(Number); return { x: (x + 0.5) * F, z: (z + 0.5) * F, list, array: null, count: 0, lo: null, hi: null }; }), high: 0.25 + this.world.grass * 1.35, color: lin3(this.world.colors.Grass ?? [0.44, 0.49, 0.24]), seed: 7 };
}
sow(field) {
const { place, ground, index } = this.mesh, out = []; let s = (field.x * 92821 + field.z * 68917) | 0; const next = () => { s = (Math.imul(s ^ (s >>> 15), 2246822519) + 0x6d2b79f5) | 0; const v = s ^ (s >>> 13); return ((v ^ (v >>> 16)) >>> 0) / 4294967296; }, thick = 8 * this.set.grass[2], lo = [Infinity, Infinity, Infinity], hi = [-Infinity, -Infinity, -Infinity];
for (const t of field.list) {
const [a, b, c] = [index[t] * 3, index[t + 1] * 3, index[t + 2] * 3], u = [0, 1, 2].map((k) => place[b + k] - place[a + k]), v = [0, 1, 2].map((k) => place[c + k] - place[a + k]), area = Math.hypot(u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]) / 2;
for (let n = Math.floor(area * thick + next()); n > 0; n--) { let p = next(), q = next(); if (p + q > 1) { p = 1 - p; q = 1 - q; } const near = 1 - p - q > p && 1 - p - q > q ? index[t] : p > q ? index[t + 1] : index[t + 2]; if (ground[near] !== 2) continue; const x = place[a] + u[0] * p + v[0] * q, y = place[a + 1] + u[1] * p + v[1] * q, z = place[a + 2] + u[2] * p + v[2] * q; out.push(x, y, z, 0.55 + next() * 0.7, next(), next(), next(), next()); [x, y, z].forEach((w, k) => { if (w < lo[k]) lo[k] = w; if (w > hi[k]) hi[k] = w; }); }
}
field.count = out.length / 8; field.lo = lo.map((v) => v - 1.5); field.hi = hi.map((v) => v + 1.5); field.array = field.count ? this.array([[0, 4, 0, 0], [1, 4, 16, 0]], this.buffer(new Float32Array(out)), 32, 1) : this.empty;
}
makeWater() {
const { world, gl } = this, pieces = world.land?.water() ?? [], sea = world.water ?? {}, points = []; this.sea = null; if (!pieces.length) return;
let level = null, most = 0; const sum = new Map(), lo = [Infinity, Infinity, Infinity], hi = [-Infinity, -Infinity, -Infinity];
for (const p of pieces) { points.push(p.x0, p.y, p.z0, p.x0, p.y, p.z1, p.x1, p.y, p.z1, p.x0, p.y, p.z0, p.x1, p.y, p.z1, p.x1, p.y, p.z0); const a = (sum.get(p.y) ?? 0) + (p.x1 - p.x0) * (p.z1 - p.z0); sum.set(p.y, a); if (a > most) { most = a; level = p.y; } [[p.x0, p.y, p.z0], [p.x1, p.y, p.z1]].forEach((q) => q.forEach((v, k) => { lo[k] = Math.min(lo[k], v); hi[k] = Math.max(hi[k], v); })); }
this.sea = { array: this.array([[0, 3, 0, 0]], this.buffer(new Float32Array(points)), 12), count: points.length / 3, level, lo, hi, color: lin3(sea.rgb ?? [0.05, 0.33, 0.36]), t: sea.t ?? 0.3, reflect: sea.reflect ?? 1, wave: sea.wave ?? 0.15, speed: sea.speed ?? 10 }; void gl;
}
makeSigns() {
const { gl, world } = this, size = this.set.atlas, jobs = [], count = world.signs.length + world.billboards.length; this.signs = null; this.boards = []; if (!count) return;
const most = count > 160 ? 96 : count > 50 ? 192 : 384;
for (const s of world.signs) { const e = s.entry, image = e.k === "surface" ? (e.items.length ? paintBoard(e, most) : null) : world.decalImage?.(e.tex) ?? null; if (image) jobs.push({ image, sign: s }); }
for (const b of world.billboards) jobs.push({ image: paintBoard(b.entry, most), board: b });
if (!jobs.length) return;
const canvas = new Uint8Array(size * size * 4), pad = 6; let x = pad, y = pad, row = 0; jobs.sort((a, b) => b.image.h - a.image.h);
for (const job of jobs) {
const { w, h, data } = job.image; if (x + w + pad > size) { x = pad; y += row + pad * 2; row = 0; } if (y + h + pad > size) { job.lost = true; continue; }
for (let v = -pad; v < h + pad; v++) for (let u = -pad; u < w + pad; u++) { const from = (Math.max(0, Math.min(h - 1, v)) * w + Math.max(0, Math.min(w - 1, u))) * 4, to = ((y + v) * size + x + u) * 4, a = data[from + 3] / 255; for (let c = 0; c < 3; c++) canvas[to + c] = a === 1 ? data[from + c] : Math.round(255 * toShown(lin3([data[from + c] / 255, 0, 0])[0] * a)); canvas[to + 3] = data[from + 3]; }
job.uv = [x / size, y / size, (x + w) / size, (y + h) / size]; x += w + pad * 2; row = Math.max(row, h);
}
this.atlas = this.texture({ w: size, h: size, format: gl.SRGB8_ALPHA8, kind: gl.RGBA, type: gl.UNSIGNED_BYTE, from: canvas, mips: true, sharp: true }); gl.bindTexture(gl.TEXTURE_2D, this.atlas); gl.texParameterf(gl.TEXTURE_2D, gl.TEXTURE_MAX_LOD, 3);
const out = [], { parts } = world;
for (const { sign: s, uv, lost } of jobs) {
if (!s || lost) continue;
const i = s.part, a = i * 3, axis = FACE_AXES[FACES[s.face]], n = [axis.u[1] * axis.v[2] - axis.u[2] * axis.v[1], axis.u[2] * axis.v[0] - axis.u[0] * axis.v[2], axis.u[0] * axis.v[1] - axis.u[1] * axis.v[0]], h = parts.half.subarray(a, a + 3), R = parts.turn.subarray(i * 9, i * 9 + 9), long = (v) => Math.abs(v[0]) * h[0] + Math.abs(v[1]) * h[1] + Math.abs(v[2]) * h[2], turned = (v) => [0, 1, 2].map((k) => R[k * 3] * v[0] + R[k * 3 + 1] * v[1] + R[k * 3 + 2] * v[2]), U = turned(axis.u), V = turned(axis.v), N = turned(n), wu = long(axis.u), wv = long(axis.v), deep = long(n) + 0.015, e = s.entry, glow = e.k === "surface" ? e.glow * 0.9 : 0, alpha = e.k === "surface" ? 1 : 1 - e.t, nu = e.tile ? Math.min(24, Math.max(1, Math.round((wu * 2) / e.tile[0]))) : 1, nv = e.tile ? Math.min(24, Math.max(1, Math.round((wv * 2) / e.tile[1]))) : 1;
for (let q = 0; q < nu; q++) for (let r = 0; r < nv; r++) for (const [p, t] of [[0, 1], [1, 1], [1, 0], [0, 1], [1, 0], [0, 0]]) { const su = (((q + p) / nu) * 2 - 1) * wu, sv = (1 - ((r + t) / nv) * 2) * wv; out.push(...[0, 1, 2].map((k) => parts.place[a + k] + U[k] * su + V[k] * sv + N[k] * deep), uv[0] + (uv[2] - uv[0]) * p, uv[1] + (uv[3] - uv[1]) * t, ...N, glow, alpha, 0, 0); }
}
const list = [[0, 3, 0, 0], [1, 2, 12, 0], [2, 3, 20, 0], [3, 4, 32, 0]]; this.signs = { array: this.array(list, this.buffer(new Float32Array(out)), 48), count: out.length / 12 };
this.boards = jobs.filter((j) => j.board && !j.lost).map((j) => ({ ...j.board, uv: j.uv })); this.boardData = new Float32Array(Math.max(1, this.boards.length) * 72); this.boardBuffer = this.buffer(this.boardData, gl.DYNAMIC_DRAW); this.boardArray = this.array(list, this.boardBuffer, 48);
}
makeRibbons() { // beams: flat pieces, turned to the camera once a frame when they want to be
const pieces = this.world.ribbons.reduce((n, r) => n + r.points.length - 1, 0); if (!pieces) return;
this.ribbonData = new Float32Array(pieces * 6 * 9); this.ribbonBuffer = this.buffer(this.ribbonData, this.gl.DYNAMIC_DRAW); this.ribbonArray = this.array([[0, 3, 0, 0], [1, 4, 12, 0], [2, 2, 28, 0]], this.ribbonBuffer, 36); this.ribbonCount = pieces * 6;
}
makeLamps() {
const { gl, world } = this, lamps = world.lamps.slice(0, 250), cells = lampCells(lamps); this.lamps = lamps;
const wide = 128, data = new Uint8Array(wide * Math.max(1, Math.ceil(cells.data.length / 4 / wide)) * 4); data.set(cells.data);
this.lampCells = this.texture({ w: wide, h: data.length / 4 / wide, format: gl.RGBA8UI, kind: gl.RGBA_INTEGER, type: gl.UNSIGNED_BYTE, from: data, filter: gl.NEAREST }); this.cellInfo = { uCellLo: cells.lo, uCellCount: cells.count, uCellSize: cells.size };
const n = 1536, room = Math.floor(((n / LAMP_TILE) | 0) ** 2 / 6), list = lamps.map((l, i) => ({ l, i })).filter(({ l }) => l.shadows && l.range > 3).sort((a, b) => b.l.range * Math.max(...b.l.color) - a.l.range * Math.max(...a.l.color)).slice(0, this.detail ? room : 12), table = new Float32Array(Math.max(1, lamps.length) * 16);
this.lampMap = this.depthMap(n); this.lampFrame = gl.createFramebuffer(); lamps.forEach((l, i) => { table.set([...l.p, l.range, ...l.color, l.kind, ...l.d, l.cos, -1, 0, 0, 0], i * 16); }); list.forEach(({ i }, tile) => { table[i * 16 + 12] = tile; });
this.lampTable = this.texture({ w: 4, h: Math.max(1, lamps.length), format: gl.RGBA32F, kind: gl.RGBA, type: gl.FLOAT, from: table, filter: gl.NEAREST });
gl.bindFramebuffer(gl.FRAMEBUFFER, this.lampFrame); gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.TEXTURE_2D, this.lampMap, 0); gl.drawBuffers([gl.NONE]); gl.readBuffer(gl.NONE); gl.clear(gl.DEPTH_BUFFER_BIT);
list.forEach(({ l }, tile) => this.left.push(() => this.lampShadow(l, tile, n)));
}
lampShadow(lamp, tile, size) {
const { gl } = this, across = (size / LAMP_TILE) | 0, [x, y, z] = lamp.p; gl.bindFramebuffer(gl.FRAMEBUFFER, this.lampFrame); gl.disable(gl.CULL_FACE);
for (let face = 0; face < 6; face++) {
const k = face >> 1, s = face & 1 ? -1 : 1, a = k === 0 ? 1 : 0, b = k === 2 ? 1 : 2, at = tile * 6 + face, m = new Float32Array(16), rows = [[a, 1], [b, 1], [k, s], [k, s]]; rows.forEach(([axis, sign], r) => { m[axis * 4 + r] = sign; m[12 + r] = -sign * lamp.p[axis]; }); m[14] -= 0.1;
gl.viewport((at % across) * LAMP_TILE, Math.floor(at / across) * LAMP_TILE, LAMP_TILE, LAMP_TILE); this.depth(m, { lo: [x - lamp.range, y - lamp.range, z - lamp.range], hi: [x + lamp.range, y + lamp.range, z + lamp.range] }, lamp.part);
}
gl.enable(gl.CULL_FACE);
}
makeStore() {
const { gl, world: { parts }, mesh } = this, used = new Set(), size = this.set.pattern; for (let i = 0; i < parts.count; i++) used.add(MATERIALS[parts.material[i]]);
if (mesh) { const seen = new Uint8Array(64); for (const g of mesh.ground) seen[g] = 1; seen.forEach((v, i) => { if (v && i > 1 && GROUND_MATERIALS[i]) used.add(GROUND_MATERIALS[i]); }); }
const names = [...used].filter((n) => !["SmoothPlastic", "Neon", "ForceField"].includes(n)), levels = Math.log2(size) - 1; this.flat = new Float32Array(48 * 4); MATERIALS.forEach((name, i) => { const f = materialFacts(name); this.flat.set([...f.mean, Math.min(0.99, f.rough)], i * 4); });
const make = () => { const t = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D_ARRAY, t); gl.texStorage3D(gl.TEXTURE_2D_ARRAY, levels, gl.RGBA8, size, size, Math.max(1, names.length)); gl.texParameteri(gl.TEXTURE_2D_ARRAY, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR); gl.texParameteri(gl.TEXTURE_2D_ARRAY, gl.TEXTURE_MAG_FILTER, gl.LINEAR); if (this.sharp) gl.texParameterf(gl.TEXTURE_2D_ARRAY, this.sharp.TEXTURE_MAX_ANISOTROPY_EXT, this.detail > 1 ? 6 : 2); return t; };
this.pattern = make(); this.shape = make();
names.forEach((name, layer) => this.left.push(() => {
const tile = paintMaterial(name, size), i = MATERIALS.indexOf(name); gl.activeTexture(gl.TEXTURE0);
for (const [texture, data] of [[this.pattern, tile.color], [this.shape, tile.shape]]) { gl.bindTexture(gl.TEXTURE_2D_ARRAY, texture); let now = data, n = size; for (let l = 0; l < levels; l++) { gl.texSubImage3D(gl.TEXTURE_2D_ARRAY, l, 0, 0, layer, n, n, 1, gl.RGBA, gl.UNSIGNED_BYTE, now); const half = n >> 1, less = new Uint8Array(half * half * 4); for (let y = 0; y < half; y++) for (let x = 0; x < half; x++) for (let c = 0; c < 4; c++) { const p = (y * 2 * n + x * 2) * 4 + c; less[(y * half + x) * 4 + c] = (now[p] + now[p + 4] + now[p + n * 4] + now[p + n * 4 + 4] + 2) >> 2; } now = less; n = half; } }
this.flat[i * 4 + 3] = layer + 1 + Math.min(0.99, materialFacts(name).rough); this.now = null;
}));
const noise = cloudTile(256); this.noise = this.texture({ w: 256, h: 256, format: gl.R16F, kind: gl.RED, type: gl.FLOAT, from: noise.data, wrap: gl.REPEAT, mips: true });
}
paint() { const step = this.left.shift(); if (step) step(); return this.left.length; }
openSteps() {
const { gl, world: { parts } } = this, lo = [Infinity, Infinity, Infinity], hi = [-Infinity, -Infinity, -Infinity], limit = this.detail ? 420 : 260; let mid = [0, 0, 0], n = 0;
for (let i = 0; i < parts.count; i++) { if (parts.half[i * 3] > 120 || parts.half[i * 3 + 2] > 120 || parts.place[i * 3 + 1] < -9000) continue; for (let k = 0; k < 3; k++) mid[k] += parts.place[i * 3 + k]; n++; } mid = mid.map((v) => v / Math.max(1, n));
for (let i = 0; i < parts.count; i++) { if (parts.half[i * 3] > 120 || parts.half[i * 3 + 2] > 120) continue; for (let k = 0; k < 3; k++) { const v = parts.place[i * 3 + k], r = Math.max(parts.half[i * 3], parts.half[i * 3 + 1], parts.half[i * 3 + 2]); if (Math.abs(v - mid[k]) > limit / 2) continue; lo[k] = Math.min(lo[k], v - r); hi[k] = Math.max(hi[k], v + r); } }
if (lo[0] > hi[0]) { lo.fill(-60); hi.fill(60); lo[1] = -10; }
for (const k of [0, 2]) { lo[k] = Math.max(lo[k] - 14, mid[k] - limit / 2); hi[k] = Math.min(hi[k] + 14, mid[k] + limit / 2); } lo[1] -= 5; hi[1] = Math.min(hi[1] + 6, lo[1] + 150);
const long = Math.max(hi[0] - lo[0], hi[2] - lo[2]), cell = Math.max(2, long / (this.detail ? 160 : 96), (hi[1] - lo[1]) / 48), dims = [0, 1, 2].map((k) => Math.max(4, Math.ceil((hi[k] - lo[k]) / cell))), size = dims.map((d) => d * cell), three = (format, kind, type, from, filter) => this.texture({ target: gl.TEXTURE_3D, w: dims[0], h: dims[2], d: dims[1], format, kind, type, from, filter });
gl.pixelStorei(gl.UNPACK_ALIGNMENT, 1); const blocked = three(gl.R8, gl.RED, gl.UNSIGNED_BYTE, this.filled(lo, cell, dims), gl.NEAREST); gl.pixelStorei(gl.UNPACK_ALIGNMENT, 4);
const sum = three(gl.RGBA16F, gl.RGBA, gl.HALF_FLOAT, null, gl.NEAREST), done = three(gl.RGBA8, gl.RGBA, gl.UNSIGNED_BYTE, null, gl.LINEAR), frames = Array.from({ length: dims[1] }, (_, y) => [sum, done].map((t) => { const f = gl.createFramebuffer(); gl.bindFramebuffer(gl.FRAMEBUFFER, f); gl.framebufferTextureLayer(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, t, 0, y); gl.clearBufferfv(gl.COLOR, 0, t === done ? [1, 1, 1, 1] : [0, 0, 0, 0]); return f; }));
this.open = { uOpen: done, uOpenLo: lo, uOpenSize: size, uOpenCell: cell };
const map = this.depthMap(this.detail ? 512 : 384), look = gl.createFramebuffer(), many = this.set.dirs, golden = Math.PI * (3 - Math.sqrt(5)), weights = [0, 0], c = lo.map((v, k) => v + size[k] / 2), reach = Math.hypot(...size) / 2 + 2; gl.bindFramebuffer(gl.FRAMEBUFFER, look); gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.TEXTURE_2D, map, 0); gl.drawBuffers([gl.NONE]);
const steps = Array.from({ length: many }, (_, i) => () => {
const y = 0.1 + 0.9 * ((i + 0.5) / many), s = Math.sqrt(1 - y * y), a = i * golden, axes = axesOf([Math.cos(a) * s, y, Math.sin(a) * s]), p = axes.map((v) => v[0] * c[0] + v[1] * c[1] + v[2] * c[2]), turn = flatLens(axes, p[0], p[1], p[2], reach, reach), w = 0.4 + 0.6 * y, side = gl.getTexParameter ? map : map;
weights[0] += w; weights[1] += w * y; gl.bindFramebuffer(gl.FRAMEBUFFER, look); gl.viewport(0, 0, this.detail ? 512 : 384, this.detail ? 512 : 384); gl.clear(gl.DEPTH_BUFFER_BIT); gl.disable(gl.CULL_FACE); this.depth(turn, null); gl.enable(gl.CULL_FACE); gl.disable(gl.DEPTH_TEST); gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE); gl.viewport(0, 0, dims[0], dims[2]);
frames.forEach(([into], q) => { gl.bindFramebuffer(gl.FRAMEBUFFER, into); this.screen("open", { uMap: side, uTurn: turn, uLo: [lo[0], lo[1], lo[2]], uSize: size, uLayer: (q + 0.5) / dims[1], uWeight: w, uUpward: y, uSolid: blocked }); }); gl.disable(gl.BLEND); gl.enable(gl.DEPTH_TEST);
if (i === many - 1 || i === (many >> 1)) this.layOpen(frames, sum, weights, dims);
});
return steps;
}
layOpen(frames, sum, weights, dims) { const { gl } = this; gl.disable(gl.DEPTH_TEST); gl.viewport(0, 0, dims[0], dims[2]); frames.forEach(([, into], q) => { gl.bindFramebuffer(gl.FRAMEBUFFER, into); this.screen("copy", { uFrom: sum, uLayer: q, uScale: weights }); }); gl.enable(gl.DEPTH_TEST); }
filled(lo, cell, dims) {
const { parts } = this.world, { land } = this.world, out = new Uint8Array(dims[0] * dims[1] * dims[2]), [nx, ny, nz] = dims, { place, turn, half, shape, alpha } = parts;
for (let i = 0; i < parts.count; i++) {
if (alpha[i] < 0.6 || place[i * 3 + 1] < -9000) continue; const a = i * 3, b = i * 9, h = [half[a], half[a + 1], half[a + 2]], from = [], to = []; let any = true;
for (let k = 0; k < 3; k++) { const r = Math.abs(turn[b + k * 3]) * h[0] + Math.abs(turn[b + k * 3 + 1]) * h[1] + Math.abs(turn[b + k * 3 + 2]) * h[2]; from[k] = Math.max(0, Math.ceil((place[a + k] - r - lo[k]) / cell - 0.5)); to[k] = Math.min(dims[k] - 1, Math.floor((place[a + k] + r - lo[k]) / cell - 0.5)); if (from[k] > to[k]) any = false; } if (!any) continue;
for (let y = from[1]; y <= to[1]; y++) for (let z = from[2]; z <= to[2]; z++) for (let x = from[0]; x <= to[0]; x++) { const dx = lo[0] + (x + 0.5) * cell - place[a], dy = lo[1] + (y + 0.5) * cell - place[a + 1], dz = lo[2] + (z + 0.5) * cell - place[a + 2], lx = (turn[b] * dx + turn[b + 3] * dy + turn[b + 6] * dz) / h[0], ly = (turn[b + 1] * dx + turn[b + 4] * dy + turn[b + 7] * dz) / h[1], lz = (turn[b + 2] * dx + turn[b + 5] * dy + turn[b + 8] * dz) / h[2], k = shape[i]; if (Math.abs(lx) > 1 || Math.abs(ly) > 1 || Math.abs(lz) > 1 || (k === 1 && ly > lz) || (k === 2 && (ly > -lz || ly > lx)) || (k === 3 && ly * ly + lz * lz > 1) || (k > 3 && lx * lx + ly * ly + lz * lz > 1)) continue; out[x + nx * (z + nz * y)] = 255; }
}
if (land) for (let z = 0; z < nz; z++) for (let x = 0; x < nx; x++) { const g = land.groundAt(lo[0] + (x + 0.5) * cell, lo[2] + (z + 0.5) * cell); if (g) for (let y = 0; y < ny && lo[1] + (y + 0.5) * cell < g.y; y++) out[x + nx * (z + nz * y)] = 255; }
return out;
}
depth(view, box = null, not = -1) {
const { gl } = this, planes = planesOf(view), seen = (c) => (box ? c.lo[0] < box.hi[0] && c.hi[0] > box.lo[0] && c.lo[1] < box.hi[1] && c.hi[1] > box.lo[1] && c.lo[2] < box.hi[2] && c.hi[2] > box.lo[2] : inside(planes, c.lo, c.hi)); void not;
if (this.land) { this.use("landDepth", { uView: view }); this.landRuns(seen); }
this.use("partDepth", { uView: view }); for (const c of this.cells) if (c.casts && seen(c)) this.runs(this.still, c.shape, c.from, c.casts);
for (const m of Object.values(this.moving)) if (m.shown && m.casts && !box) for (const r of m.runs) this.runs(m.arrays, r.shape, r.from, r.count);
}
landRuns(seen) {
const { gl, land } = this; gl.bindVertexArray(land.plain); gl.vertexAttrib3f(3, 1, 0, 0);
for (const b of land.blocks) if (b.count && seen(b)) { gl.drawElements(gl.TRIANGLES, b.count, gl.UNSIGNED_INT, b.from * 4); this.calls++; }
gl.bindVertexArray(land.mixed); for (const b of land.blocks) if (b.many && seen(b)) { gl.drawArrays(gl.TRIANGLES, b.start, b.many); this.calls++; }
}
setLight(light) {
const L = light, fog = L.fog; this.light = L; this.sunMaps = null; this.sunAt = null;
this.lightInfo = {
uSunDir: L.sunDir, uDir: L.dir, uSun: L.sun, uBack: L.back, uAmbient: L.ambient, uOutdoor: L.outdoor, uEnv: L.env, uMean: L.mean, uColor: L.color, uDecay: L.decay, uAir: L.dust, uFog: fog ? fog.color : L.air, uCloudColor: L.clouds?.color ?? [1, 1, 1],
uDay: [L.day, L.night, L.dusk, L.band], uHaze: [L.density, L.hazy, L.glare, fog ? 1 : 0], uDisc: [L.disc.sun, L.disc.moon, L.disc.shown ? 1 : 0, L.exposure], uCloud: [L.clouds ? 1 : 0, L.clouds?.cover ?? 0, L.clouds?.density ?? 0, L.envSpecular], uShadows: L.shadows ? 1 : 0,
};
this.fogRange = [fog?.near ?? 0, fog?.far ?? 1e5, L.disc.stars, 0];
}
sun(focus, front) {
const { gl, light: L } = this, sizes = this.set.sun, reach = [26, 85, 270], axes = axesOf(L.dir); this.sunMaps ??= sizes.map(() => ({ at: null })); this.sunStore ??= sizes.map((n) => { const map = this.depthMap(n), frame = gl.createFramebuffer(); gl.bindFramebuffer(gl.FRAMEBUFFER, frame); gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.TEXTURE_2D, map, 0); gl.drawBuffers([gl.NONE]); return { map, frame, n }; });
const views = new Float32Array(48), sizesNow = [1, 1, 1];
this.sunStore.forEach(({ frame, n }, c) => {
const half = reach[Math.min(2, c + (sizes.length < 3 && c ? 1 : 0))], step = (half * 2) / n, m = this.sunMaps[c], ahead = c === 0 ? 0.55 : 0.6, aim = focus.map((v, k) => v + front[k] * half * ahead * (k === 1 ? 0 : 1)), p = axes.map((v) => v[0] * aim[0] + v[1] * aim[1] + v[2] * aim[2]), far = c === 0 ? 0 : half * 0.22;
if (!m.at || Math.hypot(p[0] - m.at[0], p[1] - m.at[1], (p[2] - m.at[2]) * 0.3) > far || (c === 0 && this.live)) {
m.at = [Math.round(p[0] / step) * step, Math.round(p[1] / step) * step, p[2]]; m.view = flatLens(axes, m.at[0], m.at[1], m.at[2], half, 600);
gl.bindFramebuffer(gl.FRAMEBUFFER, frame); gl.viewport(0, 0, n, n); gl.clear(gl.DEPTH_BUFFER_BIT); gl.enable(gl.POLYGON_OFFSET_FILL); gl.polygonOffset(1.2, 2); this.depth(m.view); gl.disable(gl.POLYGON_OFFSET_FILL);
}
views.set(m.view, c * 16); sizesNow[c] = step;
});
if (sizes.length < 3) { views.set(this.sunMaps[1].view, 32); sizesNow[2] = sizesNow[1]; }
const maps = this.sunStore; this.sunInfo = { uSunMap0: maps[0].map, uSunMap1: maps[1].map, uSunMap2: (maps[2] ?? maps[1]).map, uSunView: views, uSunSize: [...sizesNow, 0.6 + L.softness * 2.4] };
}
shared(cam) { this.fogRange[3] = this.time; return { ...this.lightInfo, ...this.sunInfo, ...this.open, ...this.cellInfo, uFogRange: this.fogRange, uNoise: this.noise, uLampCells: this.lampCells, uLamps: this.lampTable, uLampMap: this.lampMap, uEye: cam.eye, uFrame: this.frame % 64 }; }
store() { return { uPattern: this.pattern, uShape: this.shape, uTexture: 1, uFlat: this.flat }; }
solidThings(cam, view, cut, { grass = true, feet = null } = {}) {
const { gl } = this, planes = planesOf(view), seen = (c) => inside(planes, c.lo, c.hi) && (!cut || c.hi[1] > cut), common = this.shared(cam), store = this.store(), uCut = [0, cut ?? 0, 0, cut === null ? 0 : 1];
this.use("part", common, store, { uView: view, uCut, uClear: 0 }); for (const c of this.cells) if (seen(c)) { this.uniform("uKind", c.shape); this.runs(this.still, c.shape, c.from, c.count); }
for (const m of Object.values(this.moving)) if (m.shown) for (const r of m.runs) { this.uniform("uKind", r.shape); this.runs(m.arrays, r.shape, r.from, r.count); }
if (this.land) { this.use("land", common, store, { uView: view, uCut, uGround: this.ground }); this.landRuns(seen); }
if (this.meadow && grass && this.set.grass[2]) this.drawGrass(cam, view, planes, common, feet);
if (this.signs) { this.use("sign", common, { uView: view, uCut, uAtlas: this.atlas }); gl.enable(gl.BLEND); gl.blendFuncSeparate(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA, gl.ONE, gl.ONE); gl.bindVertexArray(this.signs.array); gl.drawArrays(gl.TRIANGLES, 0, this.signs.count); gl.disable(gl.BLEND); }
gl.depthFunc(gl.LEQUAL); this.screen("sky", common, { uRight: cam.r, uUp: cam.u, uFront: cam.f, uLens: [cam.wide, cam.tall] }); gl.depthFunc(gl.LESS);
}
drawGrass(cam, view, planes, common, feet) {
const { gl, meadow } = this, [far, thin] = this.set.grass; this.use("grass", common, { uView: view, uGrass: [far, thin, meadow.high, 0], uGrassColor: meadow.color, uFeet: feet ?? [0, -9999, 0] }); gl.disable(gl.CULL_FACE); let sown = 0;
for (const f of meadow.fields) { const d = Math.hypot(f.x - cam.eye[0], f.z - cam.eye[2]); if (d > far + 12) continue; if (!f.array) { if (sown++ > (this.patient ? 200 : 5)) continue; this.sow(f); } if (!f.count || !inside(planes, f.lo, f.hi)) continue; const share = 1 / (1 + (Math.max(0, d - 12) / thin) ** 2), count = Math.min(f.count, Math.ceil(f.count * Math.min(1, share * 1.25))); gl.bindVertexArray(f.array); gl.drawArraysInstanced(gl.TRIANGLES, 0, 3, share < 0.6 ? f.count : count); this.calls++; }
gl.enable(gl.CULL_FACE);
}
clearThings(cam, view, common) { // glass and other see-through parts, far ones first
const { gl, clear, world: { parts } } = this; if (!clear.length) return; const order = clear.map((i) => [i, Math.hypot(parts.place[i * 3] - cam.eye[0], parts.place[i * 3 + 1] - cam.eye[1], parts.place[i * 3 + 2] - cam.eye[2]) - (parts.half[i * 3] + parts.half[i * 3 + 1] + parts.half[i * 3 + 2]) * 0.3]).sort((a, b) => b[1] - a[1]).map((p) => p[0]), sign = order.slice(0, 400).join(" ");
if (sign !== this.clearSorted) { this.clearSorted = sign; const f = new Float32Array(this.clearData), b = new Uint8Array(this.clearData); order.forEach((i, n) => this.writePart(f, b, n, i)); gl.bindBuffer(gl.ARRAY_BUFFER, this.clearArrays.buffer); gl.bufferSubData(gl.ARRAY_BUFFER, 0, this.clearData); this.clearOrder = order; }
this.use("part", common, this.store(), { uView: view, uCut: [0, 0, 0, 0], uClear: 1 }); gl.enable(gl.BLEND); gl.blendFuncSeparate(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA, gl.ONE, gl.ONE); gl.depthMask(false);
for (let n = 0; n < order.length;) { const shape = parts.shape[order[n]]; let m = n; while (m < order.length && parts.shape[order[m]] === shape) m++; this.uniform("uKind", shape); this.runs(this.clearArrays, shape, n, m - n); n = m; }
gl.depthMask(true); gl.disable(gl.BLEND);
}
floating(cam, view, common, depth, seconds) { // particles, beams, words that hang in the air
const { gl } = this, list = this.ready.length ? sparksAt(this.ready, seconds) : []; if (this.extra?.length) list.push(...this.extra);
if (list.length) {
const d = this.spriteData, far = (s) => (s.p[0] - cam.eye[0]) * cam.f[0] + (s.p[1] - cam.eye[1]) * cam.f[1] + (s.p[2] - cam.eye[2]) * cam.f[2], shown = list.map((s) => [far(s), s]).filter((s) => s[0] > 0.3 && s[0] < 320).sort((a, b) => b[0] - a[0]).slice(0, 4000);
shown.forEach(([, s], n) => { const o = n * 12; d[o] = s.p[0]; d[o + 1] = s.p[1]; d[o + 2] = s.p[2]; d[o + 3] = s.size; d[o + 4] = s.rgb[0]; d[o + 5] = s.rgb[1]; d[o + 6] = s.rgb[2]; d[o + 7] = s.a; d[o + 8] = s.kind; d[o + 9] = s.glow; d[o + 10] = s.turn; d[o + 11] = s.lit; });
gl.bindBuffer(gl.ARRAY_BUFFER, this.spriteBuffer); gl.bufferSubData(gl.ARRAY_BUFFER, 0, d.subarray(0, shown.length * 12)); this.use("sprite", common, { uView: view, uRight: cam.r, uUp: cam.u, uDepth: depth, uNearFar: [NEAR, FAR] }); gl.bindVertexArray(this.spriteArray); gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA); gl.depthMask(false); gl.disable(gl.CULL_FACE); gl.drawArraysInstanced(gl.TRIANGLE_STRIP, 0, 4, shown.length); gl.enable(gl.CULL_FACE); gl.depthMask(true); gl.disable(gl.BLEND);
}
if (this.ribbonArray) {
let o = 0; const d = this.ribbonData; for (const b of this.world.ribbons) for (let i = 1; i < b.points.length; i++) { const p = b.points[i - 1], q = b.points[i], t = [0, 1, 2].map((k) => q.p[k] - p.p[k]), to = [0, 1, 2].map((k) => cam.eye[k] - (p.p[k] + q.p[k]) / 2), s = b.face ? [t[1] * to[2] - t[2] * to[1], t[2] * to[0] - t[0] * to[2], t[0] * to[1] - t[1] * to[0]] : b.up, l = Math.hypot(...s) || 1; for (const [c, side] of [[p, -1], [p, 1], [q, 1], [p, -1], [q, 1], [q, -1]]) { for (let k = 0; k < 3; k++) d[o++] = c.p[k] + (s[k] / l) * side * c.w * 0.5; d[o++] = c.rgb[0]; d[o++] = c.rgb[1]; d[o++] = c.rgb[2]; d[o++] = c.a; d[o++] = side; d[o++] = b.glow; } }
gl.bindBuffer(gl.ARRAY_BUFFER, this.ribbonBuffer); gl.bufferSubData(gl.ARRAY_BUFFER, 0, d); this.use("ribbon", common, { uView: view }); gl.bindVertexArray(this.ribbonArray); gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA); gl.depthMask(false); gl.disable(gl.CULL_FACE); gl.drawArrays(gl.TRIANGLES, 0, this.ribbonCount); gl.enable(gl.CULL_FACE); gl.depthMask(true); gl.disable(gl.BLEND);
}
for (const top of [false, true]) {
const show = this.boards.filter((b) => b.top === top && (!b.far || Math.hypot(b.p[0] - cam.eye[0], b.p[1] - cam.eye[1], b.p[2] - cam.eye[2]) < b.far)); if (!show.length) continue; let o = 0; const d = this.boardData, N = cam.f.map((v) => -v);
for (const b of show) for (const [p, t] of [[0, 1], [1, 1], [1, 0], [0, 1], [1, 0], [0, 0]]) { const x = (p - 0.5) * b.size[0], y = (0.5 - t) * b.size[1]; for (let k = 0; k < 3; k++) d[o++] = b.p[k] + cam.r[k] * x + cam.u[k] * y; d[o++] = b.uv[0] + (b.uv[2] - b.uv[0]) * p; d[o++] = b.uv[1] + (b.uv[3] - b.uv[1]) * t; d[o++] = N[0]; d[o++] = N[1]; d[o++] = N[2]; d[o++] = Math.max(b.glow, 0.6); d[o++] = 1; d[o++] = 0; d[o++] = 0; }
gl.bindBuffer(gl.ARRAY_BUFFER, this.boardBuffer); gl.bufferSubData(gl.ARRAY_BUFFER, 0, d.subarray(0, o)); this.use("sign", common, { uView: view, uCut: [0, 0, 0, 0], uAtlas: this.atlas }); gl.bindVertexArray(this.boardArray); if (top) gl.disable(gl.DEPTH_TEST); gl.enable(gl.BLEND); gl.blendFuncSeparate(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA, gl.ONE, gl.ONE); gl.depthMask(false); gl.drawArrays(gl.TRIANGLES, 0, o / 12); gl.depthMask(true); gl.disable(gl.BLEND); gl.enable(gl.DEPTH_TEST);
}
}
draw(view, seconds, options = {}) { const W = Math.max(2, Math.round(this.canvas.width * this.scale)), H = Math.max(2, Math.round(this.canvas.height * this.scale)); this.render(view, seconds, W, H, null, options); }
render(where, seconds, W, H, into, { feet = null, fade = 1, grass = true, clear = false } = {}) {
const { gl, light: L, set } = this, cam = lens(where.eye, where.look, where.fov ?? 70, W / H), view = cam.view, name = into ? "photo" : "main", samples = Math.min(set.samples, gl.getParameter(gl.MAX_SAMPLES)); this.time = seconds; this.frame++; this.calls = 0; this.now = null;
const keep = this.lightInfo; if (clear) this.lightInfo = { ...keep, uHaze: [L.density * 0.12, L.hazy, L.glare, 0] };
const focus = where.focus ?? where.eye.map((v, k) => v + cam.f[k] * 12); this.sun(focus, cam.f);
const { sea } = this, water = sea && inside(planesOf(view), sea.lo, sea.hi) && where.eye[1] > sea.level; let mirror = null, turned = null;
if (water && set.mirror && sea.reflect > 0.02 && !into) {
mirror = this.target(`${name}-mirror`, Math.round(W * set.mirror), Math.round(H * set.mirror), { depth: true }); const flip = new Float32Array([1, 0, 0, 0, 0, -1, 0, 0, 0, 0, 1, 0, 0, 2 * sea.level, 0, 1]); turned = times(view, flip);
this.into(mirror); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT); gl.frontFace(gl.CW); const low = (v) => [v[0], -v[1], v[2]]; this.solidThings({ ...cam, eye: [cam.eye[0], 2 * sea.level - cam.eye[1], cam.eye[2]], r: low(cam.r), u: low(cam.u), f: low(cam.f) }, turned, sea.level - 0.05, { grass: false }); gl.frontFace(gl.CCW);
}
const main = this.target(name, W, H, { samples, depth: true }); this.into(main); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT); this.solidThings(cam, view, null, { grass, feet });
const copy = this.target(`${name}-copy`, W, H, { depth: true }), both = () => { gl.bindFramebuffer(gl.READ_FRAMEBUFFER, main.frame); gl.bindFramebuffer(gl.DRAW_FRAMEBUFFER, copy.frame); gl.blitFramebuffer(0, 0, W, H, 0, 0, W, H, gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT, gl.NEAREST); }; both();
const common = this.shared(cam), range = [NEAR, FAR];
if (set.corners && !into) { // darker corners, laid over the picture
const small = this.target(`${name}-corner`, W >> 1, H >> 1, { bytes: true }); gl.disable(gl.DEPTH_TEST); this.into(small); this.screen("corner", { uDepth: copy.depth, uNearFar: range, uLens: [cam.wide, cam.tall], uSize: [W >> 1, H >> 1] });
this.into(main); gl.enable(gl.BLEND); gl.blendFunc(gl.DST_COLOR, gl.ZERO); this.screen("cornerLay", { uFrom: small.color, uDepth: copy.depth, uStep: [2 / W, 2 / H], uNearFar: range, uHaze: this.lightInfo.uHaze }); gl.disable(gl.BLEND); gl.enable(gl.DEPTH_TEST); both();
}
this.into(main);
if (water) { this.use("water", common, { uView: view, uScene: copy.color, uDepth: copy.depth, uMirror: mirror?.color ?? copy.color, uMirrorView: turned ?? view, uSea: [...sea.color, sea.t], uSeaLook: [sea.reflect, sea.wave, sea.speed, mirror ? 1 : 0], uNearFar: range, uSize: [W, H], uFront: cam.f }); gl.disable(gl.CULL_FACE); gl.bindVertexArray(sea.array); gl.drawArrays(gl.TRIANGLES, 0, sea.count); gl.enable(gl.CULL_FACE); }
this.clearThings(cam, view, common); this.floating(cam, view, common, copy.depth, seconds); both();
const steps = []; let from = copy; gl.disable(gl.DEPTH_TEST);
for (let i = 0; i < 3; i++) { const w = Math.max(2, W >> (i + 2)), h = Math.max(2, H >> (i + 2)), a = this.target(`${name}-glow${i}a`, w, h), b = this.target(`${name}-glow${i}b`, w, h); this.into(a); if (i === 0) this.screen("bright", { uFrom: from.color, uGlow: [L.bloom.threshold, L.exposure, 0, 0], uStep: [1 / W * 2, 1 / H * 2] }); else this.screen("blur", { uFrom: from.color, uStep: [0, 0], uKeep: 1 }); const wide = Math.max(0.8, L.bloom.size / 24); this.into(b); this.screen("blur", { uFrom: a.color, uStep: [wide / w, 0], uKeep: 1 }); this.into(a); this.screen("blur", { uFrom: b.color, uStep: [0, wide / h], uKeep: 1 }); steps.push(a); from = a; }
const s = L.sunDir, z = s[0] * cam.f[0] + s[1] * cam.f[1] + s[2] * cam.f[2], rays = L.rays && z > 0.15 && L.day > 0.3 && this.detail ? [L.rays.intensity, 0.35 + L.rays.spread * 0.6, W / H, 0] : [0, 1, 1, 0], tones = L.colors.slice(0, 3), tone = new Float32Array(12), tint = new Float32Array(12); tones.forEach((c, i) => { tone.set([c.brightness, c.contrast, c.saturation, 0], i * 4); tint.set([...c.tint, 1], i * 4); });
this.into(into); if (!into) gl.viewport(0, 0, this.canvas.width, this.canvas.height);
this.screen("finish", { uFrom: copy.color, uDepth: copy.depth, uBloomA: steps[0].color, uBloomB: steps[1].color, uBloomC: steps[2].color, uLook: [L.exposure, L.bloom.intensity * 0.55, L.retro ? 1 : 0, fade], uTone: tone, uTint: tint, uTones: tones.length, uRays: rays, uSunAt: z > 0 ? [((s[0] * cam.r[0] + s[1] * cam.r[1] + s[2] * cam.r[2]) / z / cam.wide) * 0.5 + 0.5, ((s[0] * cam.u[0] + s[1] * cam.u[1] + s[2] * cam.u[2]) / z / cam.tall) * 0.5 + 0.5] : [0, 0] }); gl.enable(gl.DEPTH_TEST);
this.lightInfo = keep;
}
photo(view, w, h, options = {}) {
const { gl } = this, into = this.target("shot", w, h, { bytes: true }), data = new Uint8Array(w * h * 4), out = new Uint8ClampedArray(w * h * 4), old = this.patient; this.patient = true; this.sunMaps = null; this.render(view, options.seconds ?? 3, w, h, into, options); this.patient = old; this.sunMaps = null;
gl.bindFramebuffer(gl.FRAMEBUFFER, into.frame); gl.readPixels(0, 0, w, h, gl.RGBA, gl.UNSIGNED_BYTE, data); for (let y = 0; y < h; y++) out.set(data.subarray((h - 1 - y) * w * 4, (h - y) * w * 4), y * w * 4); for (let i = 3; i < out.length; i += 4) out[i] = 255; return out;
}
}
const PART = [[1, 3, 0, 0], [2, 4, 12, 0], [3, 3, 28, 0], [4, 4, 40, 1], [5, 4, 44, 2]];
return { DETAIL, Stage, lens, times, turnOf };
})();
const M_walk_player_mjs = (() => { "use strict";
const STEP = 1.7, RADIUS = 0.95, TALL = 5, SIDES = [[0.62, 0], [-0.62, 0], [0, 0.62], [0, -0.62]];
function moverShare(now, way, wait) { const turn = (now % (2 * (way + wait))) / (way + wait), a = Math.min(1, Math.max(0, ((turn % 1) * (way + wait)) / way)), s = a * a * (3 - 2 * a); return turn < 1 ? s : 1 - s; }
class Player {
constructor({ bodies, land = null, start, settings = {}, marks = {} }) {
this.bodies = bodies; this.land = land; this.gravity = settings.gravity > 1 ? settings.gravity : 196.2; this.speed = settings.walkSpeed > 0 ? settings.walkSpeed : 16; this.jump = Math.sqrt(2 * this.gravity * (settings.jumpHeight > 0 ? settings.jumpHeight : 7.2)); this.bottom = Math.max(settings.fallen ?? -500, (land ? land.lo[1] : 0) - 120);
this.marks = { coins: [], checkpoints: [], goals: [], kills: [], bounces: [], conveyors: [], movers: [], zones: [], places: [], ...marks }; this.home = { p: start.p.slice(), dir: start.dir.slice() }; this.time = 0; this.taken = new Set(); this.passed = new Set(); this.zone = null; this.close = null; this.quiet = 0;
for (const m of this.marks.movers) { m.body = bodies.part.indexOf(m.part); m.home = m.p.slice(); m.by = [0, 0, 0]; }
this.place(this.home);
}
place({ p, dir }) { this.p = p.slice(); this.v = [0, 0, 0]; this.yaw = Math.atan2(-dir[0], -dir[2]); this.grounded = false; this.swims = false; this.walk = 0; this.stride = 0; this.air = 0; this.under = null; this.quiet = 0.25; }
back() { this.place(this.home); }
platforms(dt) {
for (const m of this.marks.movers) {
const s = moverShare(this.time, m.time, m.wait), to = m.home.map((v, k) => v + m.to[k] * s); m.by = to.map((v, k) => v - m.p[k]); m.p = to;
if (m.body >= 0) { this.bodies.shift(m.body, ...to); if (this.grounded && this.under === m.body) for (let k = 0; k < 3; k++) this.p[k] += m.by[k]; }
}
void dt;
}
step(dt, want = {}) {
const events = []; dt = Math.min(dt, 0.1); const parts = Math.max(1, Math.ceil(dt / 0.012));
this.time += dt; this.quiet = Math.max(0, this.quiet - dt); this.platforms(dt);
for (let i = 0; i < parts; i++) this.small(dt / parts, want, events);
this.touch(events);
if (this.p[1] < this.bottom) { events.push({ kind: "fall" }); this.back(); }
const fast = Math.hypot(this.v[0], this.v[2]) / this.speed, ease = 1 - Math.exp(-dt * 12); this.walk += dt * (this.swims ? 5 : 5 + fast * 6.5) * (fast > 0.05 ? 1 : 0); this.stride += ((fast > 0.05 ? Math.min(1, 0.25 + fast * 0.6) : 0) - this.stride) * ease; this.air += ((this.grounded || this.swims ? 0 : 1) - this.air) * ease;
if (fast > 0.05) { const goal = Math.atan2(-this.v[0], -this.v[2]); let d = goal - this.yaw; d -= Math.round(d / (Math.PI * 2)) * Math.PI * 2; this.yaw += d * (1 - Math.exp(-dt * 14)); }
return events;
}
small(dt, want, events) {
const { p, v, bodies, land } = this, level = land ? land.waterAt(p[0], p[2]) : null, deep = level === null ? -1 : level - p[1], swim = deep > 3.1, pace = this.speed * (swim ? 0.7 : deep > 1 ? 0.8 : 1), pull = 1 - Math.exp(-dt * (this.grounded ? 14 : swim ? 5 : 6)); let wx = (want.x ?? 0) * pace, wz = (want.z ?? 0) * pace;
if (this.grounded && this.under !== null && this.under >= 0) { const c = this.marks.conveyors.find((q) => q.part === bodies.part[this.under]); if (c) { wx += c.v[0]; wz += c.v[2]; } }
v[0] += (wx - v[0]) * pull; v[2] += (wz - v[2]) * pull;
if (swim) { const goal = Math.max(-14, Math.min(14, (deep - 3.4) * 5)); v[1] += (goal - v[1]) * (1 - Math.exp(-dt * 7)); if (want.jump && deep < 4.6) v[1] = this.jump * 0.72; } else if (!this.grounded) v[1] = Math.max(-160, v[1] - this.gravity * dt);
if (this.grounded && want.jump && !this.held) { v[1] = this.jump - this.gravity * dt; this.grounded = false; this.held = true; this.quiet = Math.max(this.quiet, 0.06); events.push({ kind: "jump" }); }
if (!want.jump) this.held = false;
this.swims = swim;
const fromX = p[0], fromZ = p[2]; p[0] += v[0] * dt; p[2] += v[2] * dt; let climbs = false;
for (const high of [STEP + RADIUS, TALL - RADIUS]) { const ball = [p[0], p[1] + high, p[2]]; bodies.push(ball, RADIUS, (part, nx, ny, nz, body) => { if (bodies.climb[body] && nx * wx + nz * wz < -1) climbs = true; const into = v[0] * nx + v[2] * nz; if (into < 0) { v[0] -= nx * into; v[2] -= nz * into; } }, true); p[0] = ball[0]; p[2] = ball[2]; }
if (land) for (let k = 0; k < 3 && land.solidAt(p[0], p[1] + STEP + 0.5, p[2]) > 0.5; k++) { const n = bodies.slope(p[0], p[1] + STEP + 0.5, p[2]), flat = Math.hypot(n[0], n[2]) || 1; p[0] += (n[0] / flat) * 0.12; p[2] += (n[2] / flat) * 0.12; const into = (v[0] * n[0] + v[2] * n[2]) / flat; if (into < 0) { v[0] -= (n[0] / flat) * into; v[2] -= (n[2] / flat) * into; } }
if (land && this.grounded) { const g = land.groundBelow(p[0], p[1] + STEP, p[2]), rise = g ? g.y - p[1] : 0; if (rise > 0.06 && rise > 2.7 * Math.hypot(p[0] - fromX, p[2] - fromZ)) { const n = bodies.slope(p[0], g.y, p[2]), flat = Math.hypot(n[0], n[2]) || 1, into = (v[0] * n[0] + v[2] * n[2]) / flat; p[0] = fromX; p[2] = fromZ; if (into < 0) { v[0] -= (n[0] / flat) * into; v[2] -= (n[2] / flat) * into; } } }
if (climbs) { v[1] = 11; this.grounded = false; }
const reach = this.grounded ? 1.1 : 0.05, floor = this.floor(reach + Math.max(0, -v[1] * dt)); const was = p[1];
if (this.grounded) { if (floor && floor.y > p[1] - 1.1) { p[1] = floor.y; v[1] = 0; this.under = floor.body; } else { this.grounded = false; v[1] = 0; } }
if (!this.grounded) {
if (v[1] > 0) { const roof = bodies.ray([p[0], p[1] + 3, p[2]], [p[0], p[1] + TALL + 0.2 + v[1] * dt, p[2]]); if (roof && roof.t >= 0) v[1] = 0; }
p[1] += v[1] * dt + (swim || climbs ? 0 : 0.5 * this.gravity * dt * dt);
if (v[1] <= 0 && !climbs && floor && p[1] <= floor.y + 0.02 && !(swim && floor.y < p[1])) { const hard = -v[1]; p[1] = floor.y; v[1] = 0; this.grounded = true; this.under = floor.body; if (hard > 30 && !this.quiet) events.push({ kind: "land", hard }); }
}
void was;
}
floor(down) {
const { p, bodies } = this; let best = bodies.floor(p[0], p[1], p[2], STEP, down + 0.4);
for (const [x, z] of SIDES) { const f = bodies.floor(p[0] + x, p[1], p[2] + z, STEP, down + 0.4, false); if (f && (!best || f.y > best.y)) best = f; }
return best;
}
meets(m, more = 0.9) { const d = [this.p[0] - m.p[0], this.p[1] + 2.5 - m.p[1], this.p[2] - m.p[2]], c = m.c; for (let k = 0; k < 3; k++) { const l = c ? c[3 + k] * d[0] + c[6 + k] * d[1] + c[9 + k] * d[2] : d[k], up = c ? Math.abs(c[6 + k]) : k === 1 ? 1 : 0; if (Math.abs(l) > m.half[k] + more + up * 1.9) return false; } return true; }
touch(events) {
const { marks, p } = this;
for (const c of marks.coins) if (!this.taken.has(c) && Math.hypot(c.p[0] - p[0], c.p[1] - p[1] - 2.5, c.p[2] - p[2]) < 3.6) { this.taken.add(c); events.push({ kind: "coin", mark: c, value: c.value, left: marks.coins.length - this.taken.size }); }
if (this.quiet > 0.1) return;
for (const c of marks.checkpoints) if (!this.passed.has(c) && this.meets(c, 1)) { this.passed.add(c); this.home = { p: [c.p[0], this.p[1], c.p[2]], dir: [-Math.sin(this.yaw), 0, -Math.cos(this.yaw)] }; events.push({ kind: "checkpoint", mark: c, order: c.order, count: marks.checkpoints.length }); }
for (const c of marks.goals) if (!this.passed.has(c) && this.meets(c, 0.6)) { this.passed.add(c); events.push({ kind: "goal", mark: c }); }
for (const c of marks.kills) if (this.meets(c, 0.25)) { events.push({ kind: "kill", mark: c, p: p.slice() }); this.back(); return; }
for (const c of marks.bounces) if (this.meets(c, 0.5) && this.v[1] <= 1) { this.v[1] = c.power; this.grounded = false; this.p[1] += 0.1; events.push({ kind: "bounce", mark: c }); }
let zone = null; for (const c of marks.zones) if (this.meets(c, 0)) zone = c; if (zone !== this.zone) { this.zone = zone; if (zone) events.push({ kind: "zone", mark: zone, name: zone.name }); }
let near = null, best = 11; for (const c of marks.places) { const d = Math.hypot(c.p[0] - p[0], (c.p[1] - p[1] - 2.5) * 0.7, c.p[2] - p[2]); if (d < best) { best = d; near = c; } } if (near !== this.close) { this.close = near; events.push({ kind: "near", mark: near }); }
}
}
class Follow {
constructor(eyes, yaw = 0) { this.eyes = eyes; this.yaw = yaw; this.pitch = -0.24; this.far = 13; this.now = 13; this.high = null; this.still = 0; }
turn(dx, dy) { this.yaw -= dx; this.pitch = Math.max(-1.35, Math.min(0.75, this.pitch - dy)); this.still = 2.2; }
step(dt, player, want) {
const { p } = player, goal = p[1] + 4.4; this.high = this.high === null || Math.abs(goal - this.high) > 9 ? goal : this.high + (goal - this.high) * (1 - Math.exp(-dt * (player.grounded ? 11 : 16))); this.still = Math.max(0, this.still - dt);
if (!this.still && want.side && player.stride > 0.2) this.yaw -= want.side * dt * 1.15;
const c = Math.cos(this.pitch), dir = [-Math.sin(this.yaw) * c, Math.sin(this.pitch), -Math.cos(this.yaw) * c], look = [p[0], this.high, p[2]], end = look.map((v, k) => v - dir[k] * (this.far + 0.8)), hit = this.eyes.ray(look, end), free = hit && hit.t > 0 ? Math.max(1.6, hit.t * (this.far + 0.8) - 0.8) : this.far;
this.now = free < this.now ? free : this.now + (free - this.now) * (1 - Math.exp(-dt * 5));
return { eye: look.map((v, k) => v - dir[k] * this.now), look: look.map((v, k) => v + dir[k]), fov: 70, focus: look };
}
}
return { Follow, Player, moverShare };
})();
const M__fx_numbers_mjs = (() => { "use strict";
const lerp = (a, b, t) => a + (b - a) * t;
const clamp = (x, lo = 0, hi = 1) => (x < lo ? lo : x > hi ? hi : x);
function chance(seed) {
let state = (seed * 2654435761) >>> 0;
const next = () => {
state = (state + 0x6d2b79f5) >>> 0;
let t = Math.imul(state ^ (state >>> 15), 1 | state);
t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
};
next.between = (lo, hi) => lo + (hi - lo) * next();
next.whole = (lo, hi) => lo + Math.floor(next() * (hi - lo + 1));
return next;
}
function curve(value, t, spin = 0, missing = 0) {
if (value === undefined || value === null) return missing;
if (typeof value === "number") return value;
let before = value[0];
if (t <= before[0]) return before[1] + (before[2] ?? 0) * spin;
for (let i = 1; i < value.length; i++) {
const point = value[i];
if (t <= point[0]) {
const k = point[0] === before[0] ? 1 : (t - before[0]) / (point[0] - before[0]);
return lerp(before[1], point[1], k) + lerp(before[2] ?? 0, point[2] ?? 0, k) * spin;
}
before = point;
}
return before[1] + (before[2] ?? 0) * spin;
}
function colourAt(value, t) {
if (!value) return [1, 1, 1];
if (typeof value[0] === "number") return [value[0] / 255, value[1] / 255, value[2] / 255];
let before = value[0];
if (t <= before[0]) return before[1].map((c) => c / 255);
for (let i = 1; i < value.length; i++) {
const point = value[i];
if (t <= point[0]) {
const k = point[0] === before[0] ? 1 : (t - before[0]) / (point[0] - before[0]);
return [0, 1, 2].map((c) => lerp(before[1][c], point[1][c], k) / 255);
}
before = point;
}
return before[1].map((c) => c / 255);
}
const range = (value, missing = [0, 0]) => (value === undefined ? missing : typeof value === "number" ? [value, value] : value);
const add = (a, b, k = 1) => [a[0] + b[0] * k, a[1] + b[1] * k, a[2] + b[2] * k];
const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const times = (a, k) => [a[0] * k, a[1] * k, a[2] * k];
const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const long = (a) => Math.sqrt(dot(a, a));
const unit = (a) => times(a, 1 / Math.max(long(a), 1e-9));
const mix = (a, b, t) => [lerp(a[0], b[0], t), lerp(a[1], b[1], t), lerp(a[2], b[2], t)];
function frameOf(way) {
const d = unit(way);
const help = Math.abs(d[0]) < 0.9 ? [1, 0, 0] : [0, 0, 1];
const up = unit(cross(help, d));
return { d, side: unit(cross(d, up)), up };
}
function turn(v, axis, degrees) {
const w = (degrees * Math.PI) / 180, a = unit(axis), c = Math.cos(w), s = Math.sin(w);
return add(add(times(v, c), cross(a, v), s), a, dot(a, v) * (1 - c));
}
return { add, chance, clamp, colourAt, cross, curve, dot, frameOf, lerp, long, mix, range, sub, times, turn, unit };
})();
const M__fx_fly_mjs = (() => { "use strict";
const { add, chance, clamp, curve, frameOf, long, range, times, unit } = M__fx_numbers_mjs;
const DEGREE = Math.PI / 180;
function wayAt(move, t) {
if (!move) return [0, 0, 0];
const k = clamp((t - move.t0) / Math.max(move.t1 - move.t0, 1e-6));
const at = [0, 1, 2].map((i) => move.from[i] + (move.to[i] - move.from[i]) * k);
if (move.arc) at[1] += move.arc * 4 * k * (1 - k);
return at;
}
const timesOf = (layer) => (Array.isArray(layer.At) ? layer.At : [layer.At ?? 0]);
function births(layer, end = 60) {
if (layer.Emit !== undefined) return timesOf(layer).flatMap((at) => Array.from({ length: layer.Emit }, () => at));
const from = timesOf(layer)[0], until = Math.min(from + (layer.Duration ?? end), end), list = [];
for (let t = from; t < until; t += 1 / Math.min(layer.Rate ?? 20, 400)) list.push(t);
return list;
}
function bear(layer, seed, { end = 60, move } = {}) {
const next = chance(seed), born = births(layer, end), n = born.length;
const { d, side, up } = frameOf(layer.Dir ?? [0, 1, 0]);
const spread = layer.SpreadAngle ?? [0, 0], sx = Math.min(spread[0], 180) * DEGREE, sy = Math.min(spread[1], 180) * DEGREE;
const lean = Math.sin(Math.min(sy, Math.PI / 2)), back = Math.max(0, sy - Math.PI / 2) / Math.PI;
const life = range(layer.Lifetime, [5, 10]), speed = range(layer.Speed, [5, 5]);
const turns = range(layer.Rotation), spins = range(layer.RotSpeed);
const place = layer.Offset ?? [0, 0, 0];
const list = [];
for (let i = 0; i < n; i++) {
const w = next.between(-1, 1) * sx, z = next.between(-1, 1) * lean;
const flat = Math.sqrt(Math.max(0, 1 - z * z)) * (next() < back ? -1 : 1);
let way = add(add(times(d, Math.cos(w) * flat), side, Math.sin(w) * flat), up, z);
let at = place;
const shape = layer.Shape;
if (shape) {
const half = times(shape.size, 0.5);
let out;
if (shape.type === "Sphere") {
out = unit([gauss(next), gauss(next), gauss(next)]);
at = add(at, [out[0] * half[0], out[1] * half[1], out[2] * half[2]], shape.style === "Surface" ? 1 : Math.cbrt(next()));
} else if (shape.type === "Box") {
at = add(at, [next.between(-1, 1) * half[0], next.between(-1, 1) * half[1], next.between(-1, 1) * half[2]]);
} else {
const r = (half[0] + half[2]) / 2, end = shape.type === "Cylinder" && next() < r / (r + 2 * half[1]) ? (next() < 0.5 ? -1 : 1) : 0;
const a = next() * 2 * Math.PI, q = shape.style === "Surface" && !end ? 1 : Math.sqrt(next());
out = end ? [0, end, 0] : [Math.cos(a), 0, Math.sin(a)];
at = add(at, [Math.cos(a) * half[0] * q, end ? end * half[1] : next.between(-1, 1) * half[1], Math.sin(a) * half[2] * q]);
}
if (out && shape.type !== "Disc") way = times(out, shape.inout === "Inward" ? -1 : 1);
}
if (move && layer.Rides) at = add(at, wayAt(move, born[i])); // born where the moving thing is
list.push({
born: born[i], life: next.between(life[0], life[1]), at, velocity: times(way, next.between(speed[0], speed[1])),
turn: next.between(turns[0], turns[1]), spin: next.between(spins[0], spins[1]),
spreads: [next.between(-1, 1), next.between(-1, 1), next.between(-1, 1)], pick: next.whole(0, 1000),
});
}
return list;
}
function gauss(next) {
return Math.sqrt(-2 * Math.log(Math.max(next(), 1e-9))) * Math.cos(2 * Math.PI * next());
}
function atTime(layer, one, t, move) {
const age = t - one.born;
if (age < 0 || age >= one.life) return null;
const pull = layer.Acceleration ?? [0, 0, 0], k = (layer.Drag ?? 0) * Math.LN2;
let velocity, at;
if (Math.abs(k) > 1e-6) {
const fade = Math.exp(-k * age), rest = times(pull, 1 / k), start = [one.velocity[0] - rest[0], one.velocity[1] - rest[1], one.velocity[2] - rest[2]];
velocity = add(times(start, fade), rest);
at = add(add(one.at, start, (1 - fade) / k), rest, age);
} else {
velocity = add(one.velocity, pull, age);
at = add(add(one.at, one.velocity, age), pull, 0.5 * age * age);
}
if (layer.LockedToPart && move && layer.Rides) {
const now = wayAt(move, t), then = wayAt(move, one.born);
at = add(at, [now[0] - then[0], now[1] - then[1], now[2] - then[2]]);
}
const f = age / one.life;
return {
f, at, velocity, speed: long(velocity),
radius: Math.max(0, curve(layer.Radius, f, one.spreads[0], 1)),
alpha: 1 - clamp(curve(layer.Transparency, f, one.spreads[1], 0)),
squash: curve(layer.Squash, f, one.spreads[2], 0),
turn: one.turn + one.spin * age,
};
}
const squashed = (s) => (s <= 0 ? [1 - s, 1 / (1 - s)] : [1 / (1 + s), 1 + s]);
function throwPieces(layer, seed) {
const next = chance(seed), list = [];
const out = range(layer.Out, [6, 14]), up = range(layer.Up, [14, 26]), size = range(layer.Piece, [0.3, 0.6]), life = range(layer.Lifetime, [0.8, 1.2]);
const place = layer.Offset ?? [0, 0, 0];
for (let i = 0; i < layer.Count; i++) {
const w = (2 * Math.PI * (i + next.between(-0.35, 0.35))) / layer.Count;
list.push({
way: [Math.cos(w), 0, Math.sin(w)], out: next.between(out[0], out[1]), up: next.between(up[0], up[1]), size: next.between(size[0], size[1]),
from: add(place, [Math.cos(w), 0, Math.sin(w)], layer.Start ?? 0.5), axis: unit([gauss(next), gauss(next), gauss(next)]),
turn: next() * 360, spin: next.between(230, 690), life: next.between(life[0], life[1]), pick: i,
});
}
return list;
}
function pieceAt(layer, one, t, floor = 0) {
const age = t - timesOf(layer)[0];
if (age < 0 || age >= one.life) return null;
const g = layer.Gravity ?? 196.2, low = floor + one.size / 2, high = one.from[1];
if (g <= 0) return { at: add(add(one.from, one.way, one.out * age), [0, 1, 0], one.up * age), turn: one.turn + one.spin * age, size: one.size * clamp(Math.min(age / 0.12, (one.life - age) / 0.25), 0.01, 1) };
const lands = (one.up + Math.sqrt(one.up * one.up + 2 * g * Math.max(high - low, 0))) / g, a = Math.min(age, lands);
const at = add(one.from, one.way, one.out * a);
at[1] = Math.max(low, high + one.up * a - 0.5 * g * a * a);
return { at, turn: one.turn + one.spin * a, size: one.size * clamp((one.life - age) / 0.22, 0.01, 1) };
}
return { atTime, bear, births, pieceAt, squashed, throwPieces, timesOf, wayAt };
})();
const M__fx_body_mjs = (() => { "use strict";
const { add, clamp } = M__fx_numbers_mjs;
const RAD = Math.PI / 180;
const about = (axis, degrees) => { const c = Math.cos(degrees * RAD), s = Math.sin(degrees * RAD); return axis === 0 ? [[1, 0, 0], [0, c, s], [0, -s, c]] : axis === 1 ? [[c, 0, -s], [0, 1, 0], [s, 0, c]] : [[c, s, 0], [-s, c, 0], [0, 0, 1]]; };
const apply = (m, p) => [0, 1, 2].map((i) => m[0][i] * p[0] + m[1][i] * p[1] + m[2][i] * p[2]);
const product = (a, b) => b.map((column) => apply(a, column));
const STILL = [[1, 0, 0], [0, 1, 0], [0, 0, 1]];
const frame = (turn = STILL, at = [0, 0, 0]) => ({ turn, at });
const chain = (...list) => list.reduce((a, b) => frame(product(a.turn, b.turn), add(a.at, apply(a.turn, b.at))));
const around = (pivot, turn) => chain(frame(STILL, pivot), frame(turn), frame(STILL, pivot.map((v) => -v)));
const limb = ([x = 0, z = 0, y = 0], side) => product(product(about(2, z * side), about(1, -y * side)), about(0, x));
const trunk = ([x = 0, z = 0, y = 0]) => product(product(about(1, -y), about(0, x)), about(2, -z));
function poseAt(motion, t, { speed, scale = 1 } = {}) {
const pose = {}, rate = speed && motion.stride ? speed / ((motion.stride * scale) / motion.time) : 1, share = motion.loop ? ((t * rate) / motion.time) % 1 : clamp((t * rate) / motion.time);
for (const [joint, points] of Object.entries(motion.joints)) {
let a = points[0], value = a.slice(1);
if (share > a[0]) for (const b of points.slice(1)) {
if (share <= b[0]) { let k = (share - a[0]) / Math.max(b[0] - a[0], 1e-4); k = k * k * (3 - 2 * k); value = [0, 1, 2].map((i) => (a[i + 1] ?? 0) + ((b[i + 1] ?? 0) - (a[i + 1] ?? 0)) * k); break; }
a = b; value = b.slice(1);
}
pose[joint] = value;
}
return pose;
}
const mixPoses = (below, above) => Object.assign({}, below, above); // wave over walk: named joints win
function joints(pose, foot, turned) {
const [right = 0, up = 0, ahead = 0] = pose.move ?? [], whole = chain(frame(about(1, turned), foot), frame(trunk(pose.turn ?? []), [right, up, -ahead]));
const body = chain(whole, around([0, 2, 0], trunk(pose.body ?? []))), out = { whole, body, head: chain(body, around([0, 4, 0], trunk(pose.head ?? []))) };
for (const [name, side] of [["L", -1], ["R", 1]]) {
out[`arm${name}`] = chain(body, around([side * 1.5, 3.72, 0], limb(pose[`arm${name}`] ?? [], side)));
out[`fore${name}`] = chain(out[`arm${name}`], around([side * 1.5, 2.95, 0], limb(pose[`fore${name}`] ?? [], side)));
out[`leg${name}`] = chain(whole, around([side * 0.5, 2, 0], limb(pose[`leg${name}`] ?? [], side)));
out[`shin${name}`] = chain(out[`leg${name}`], around([side * 0.5, 1.05, 0], limb(pose[`shin${name}`] ?? [], side)));
}
return out;
}
const boxFaces = (put, at, [w, h, d], centre, turn = STILL) => {
const corner = (x, y, z) => add(at.at, apply(at.turn, add(centre, apply(turn, [(x * w) / 2, (y * h) / 2, (z * d) / 2])))), middle = corner(0, 0, 0);
for (const [a, b, k] of [[0, 1, 2], [1, 2, 0], [2, 0, 1]]) for (const way of [1, -1]) put([[1, 1], [1, -1], [-1, -1], [-1, 1]].map(([u, v]) => { const p = [0, 0, 0]; p[a] = u; p[b] = v; p[k] = way; return corner(...p); }), middle);
};
const eggFaces = (put, at, [w, h, d], centre, turn = STILL, n = 12, m = 8) => {
const point = (i, j) => { const a = (i / n) * 2 * Math.PI, b = (j / m) * Math.PI, r = Math.sin(b); return add(at.at, apply(at.turn, add(centre, apply(turn, [(Math.cos(a) * r * w) / 2, (Math.cos(b) * h) / 2, (Math.sin(a) * r * d) / 2])))); }, middle = add(at.at, apply(at.turn, centre));
for (let j = 0; j < m; j++) for (let i = 0; i < n; i++) { const all = [point(i, j), point(i + 1, j), point(i + 1, j + 1), point(i, j + 1)]; put(j === 0 ? [all[0], all[2], all[3]] : j === m - 1 ? all.slice(0, 3) : all, middle); }
};
const coneFaces = (put, at, [w, h, d], centre, turn = STILL) => { // four corner wedges: a pyramid
const spot = (x, y, z) => add(at.at, apply(at.turn, add(centre, apply(turn, [(x * w) / 2, (y * h) / 2, (z * d) / 2])))), top = spot(0, 1, 0), foot = [spot(-1, -1, -1), spot(1, -1, -1), spot(1, -1, 1), spot(-1, -1, 1)], middle = spot(0, -0.5, 0);
foot.forEach((p, i) => put([p, foot[(i + 1) % 4], top], middle)); put(foot, middle);
};
const tubeFaces = (put, at, [w, h, d], centre, turn = STILL, n = 14) => {
const point = (i, x) => { const a = (i / n) * 2 * Math.PI; return add(at.at, apply(at.turn, add(centre, apply(turn, [(x * w) / 2, (Math.cos(a) * h) / 2, (Math.sin(a) * d) / 2])))); }, middle = add(at.at, apply(at.turn, centre));
for (let i = 0; i < n; i++) put([point(i, -1), point(i + 1, -1), point(i + 1, 1), point(i, 1)], middle);
for (const x of [-1, 1]) put(Array.from({ length: n }, (_, i) => point(i, x)), middle);
};
function person(put, pose, { foot = [0, 0, 0], turned = 0, shirt = [60, 112, 184], tool, crate } = {}) {
const j = joints(pose, foot, turned), skin = [226, 180, 142], legs = [62, 66, 84], shoes = [44, 40, 46], c = (colour) => (corners, middle) => put(corners, middle, colour);
boxFaces(c(shirt), j.body, [2, 1.9, 1], [0, 3.05, 0]); boxFaces(c(legs), j.body, [2.04, 0.3, 1.04], [0, 2.08, 0]);
boxFaces(c(skin), j.head, [1.24, 1.2, 1.2], [0, 4.62, 0]); boxFaces(c([92, 60, 40]), j.head, [1.34, 0.42, 1.32], [0, 5.12, 0.02]); boxFaces(c([92, 60, 40]), j.head, [1.34, 0.7, 0.4], [0, 4.86, 0.5]);
for (const x of [-0.26, 0.26]) boxFaces(c([36, 30, 34]), j.head, [0.16, 0.26, 0.06], [x, 4.68, -0.62]);
for (const [name, side] of [["L", -1], ["R", 1]]) {
boxFaces(c(shirt), j[`arm${name}`], [0.9, 1.15, 0.92], [side * 1.5, 3.4, 0]); boxFaces(c(skin), j[`fore${name}`], [0.82, 1.1, 0.84], [side * 1.5, 2.45, 0]);
boxFaces(c(legs), j[`leg${name}`], [0.94, 1.05, 0.96], [side * 0.5, 1.5, 0]); boxFaces(c(legs), j[`shin${name}`], [0.88, 0.75, 0.9], [side * 0.5, 0.7, 0]); boxFaces(c(shoes), j[`shin${name}`], [0.94, 0.36, 1.2], [side * 0.5, 0.18, -0.12]);
}
if (tool) { boxFaces(c([150, 104, 62]), j.foreR, [0.22, 0.22, 3.2], [1.5, 1.95, -1.1]); boxFaces(c([170, 176, 184]), j.foreR, [0.26, 1.1, 0.5], [1.5, 1.95, -2.5]); }
if (crate) boxFaces(c([182, 132, 82]), j.body, [1.9, 1.5, 1.5], [0, 3.1, -1.9]);
}
const NAMED = { black: "#241C22", white: "#FFFFFF", pink: "#FF9FB0" };
const rgb = (hex) => { const n = parseInt(hex.slice(1), 16); return [(n >> 16) & 255, (n >> 8) & 255, n & 255]; };
const FORMS = { egg: eggFaces, box: boxFaces, cone: coneFaces, tube: tubeFaces };
function creature(put, figure, pose, { foot = [0, 0, 0], turned = 0, size = 1 } = {}) {
const [right = 0, up = 0, ahead = 0] = pose.move ?? [], flat = (pose.flat ?? [0])[0], tall = 1 - flat, wide = 1 / Math.sqrt(Math.max(1 - flat, 0.3));
const whole = chain(frame(about(1, turned), foot), frame(trunk(pose.turn ?? []), [right * size, up * size, -ahead * size])), body = chain(whole, frame(trunk(pose.body ?? [])));
const heads = figure.shapes.filter((s) => s[12] === "Head" || s[12] === "Eye+"), neck = heads.length ? [0, heads[0][3] - heads[0][6] / 2, heads[0][4] + heads[0][7] / 4] : [0, 1, 0];
for (const [form, joint, x, y, z, w, h, d, rx, ry, rz, colour, name] of figure.shapes) for (const side of name.endsWith("+") ? [1, -1] : [1]) {
const at = [x * side * wide * size, y * tall * size, z * wide * size], limbName = joint.startsWith("arm") ? (side < 0 ? "armL" : "armR") : joint, lefty = limbName.endsWith("L") ? -1 : 1;
const pivot = joint === "head" ? neck.map((v) => v * size) : joint.startsWith("leg") ? [at[0], 0.4 * size, at[2]] : joint.startsWith("arm") ? [at[0] - 0.3 * side * size, at[1], at[2]] : joint === "tail" ? [0, 0.6 * size, 0.7 * size] : [0, 0, 0];
const turn = joint === "head" ? trunk(pose.head ?? []) : joint === "body" ? STILL : joint === "tail" ? trunk(pose.tail ?? []) : limb((pose[limbName] ?? []).map((v) => v * 0.6), lefty);
const place = chain(joint.startsWith("leg") ? whole : body, around(pivot, turn)), own = product(product(about(1, ry * side), about(0, rx)), about(2, rz * side));
FORMS[form]((corners, middle) => put(corners, middle, rgb(NAMED[colour] ?? figure.colours[colour])), place, [w * wide * size, h * tall * size, d * wide * size], at, own);
}
}
return { creature, mixPoses, person, poseAt };
})();
const M__fx_stage_mjs = (() => { "use strict";
const { add, clamp, cross, curve, dot, sub, times, turn, unit } = M__fx_numbers_mjs;
const { creature, mixPoses, person, poseAt } = M__fx_body_mjs;
const SUN = unit([0.45, 0.8, 0.5]);
function side(list, corners, middle, colour, who, glow) {
let normal = unit(cross(sub(corners[1], corners[0]), sub(corners[2], corners[0])));
if (dot(normal, sub(corners[0], middle)) < 0) normal = times(normal, -1);
const shade = glow ? 1 : 0.62 + 0.38 * clamp(dot(normal, SUN));
list.push({ corners, normal, colour: colour.map((c) => (c / 255) * shade), who, glow });
}
function block(list, c, s, colour, { who = 9, glow = 0, turns = [] } = {}) {
const corner = (x, y, z) => { let p = add(c, [(x * s[0]) / 2, (y * s[1]) / 2, (z * s[2]) / 2]); for (const { axis, degrees, around = c } of turns) p = add(around, turn(sub(p, around), axis, degrees)); return p; };
let middle = c;
for (const { axis, degrees, around = c } of turns) middle = add(around, turn(sub(middle, around), axis, degrees));
for (const [a, b, k] of [[0, 1, 2], [1, 2, 0], [2, 0, 1]]) for (const way of [1, -1]) {
const at = [[1, 1], [1, -1], [-1, -1], [-1, 1]].map(([u, v]) => { const p = [0, 0, 0]; p[a] = u; p[b] = v; p[k] = way; return corner(...p); });
side(list, at, middle, colour, who, glow);
}
}
function round(list, foot, rings, colour, { sides = 10, who = 9, glow = 0, turns = [], colours } = {}) {
const point = (h, r, i) => { const w = (i / sides) * 2 * Math.PI; let p = add(foot, [Math.cos(w) * r, h, Math.sin(w) * r]); for (const { axis, degrees, around = foot } of turns) p = add(around, turn(sub(p, around), axis, degrees)); return p; };
const heart = (rings[0][0] + rings.at(-1)[0]) / 2;
for (let k = 0; k + 1 < rings.length; k++) {
const [h0, r0] = rings[k], [h1, r1] = rings[k + 1];
for (let i = 0; i < sides; i++) {
const at = [point(h0, r0, i), point(h0, r0, i + 1), point(h1, r1, i + 1), point(h1, r1, i)];
side(list, r0 < 1e-4 ? [at[0], at[2], at[3]] : r1 < 1e-4 ? at.slice(0, 3) : at, point(h0 === h1 ? heart : (h0 + h1) / 2, 0, 0), colours?.[k] ?? colour, who, glow);
}
}
}
function figure(list, x, z, shirt, who, { ice, sit } = {}) {
const legs = ice ?? [62, 66, 84], skin = ice ?? [226, 180, 142], top = ice ?? shirt, y = sit ? -1 : 0;
block(list, [x - 0.52, 1 + y / 2, z], [0.96, 2 + y, 1], legs, { who }); block(list, [x + 0.52, 1 + y / 2, z], [0.96, 2 + y, 1], legs, { who });
block(list, [x, 3 + y, z], [2, 2, 1], top, { who });
block(list, [x - 1.52, 3 + y, z], [0.96, 2, 1], skin, { who }); block(list, [x + 1.52, 3 + y, z], [0.96, 2, 1], skin, { who });
block(list, [x, 4.6 + y, z], [1.2, 1.2, 1.2], skin, { who });
}
const WOOD = [150, 104, 62], GREEN = [92, 158, 66], SOIL = [112, 78, 52], STONE = [142, 140, 138];
const THINGS = {
coin(list, o, t, s) { const k = curve(s.Scale, t, 0, 1); if (k > 0.02) round(list, add(o, [0, 2.6, -0.15]), [[0, 0], [0, 0.9 * k], [0.3, 0.9 * k], [0.3, 0]], [250, 196, 60], { sides: 14, turns: [{ axis: [1, 0, 0], degrees: 90 }, { axis: [0, 1, 0], degrees: 30 + t * 140 }] }); },
chest(list, o, t, s) {
const open = curve(s.Open, t, 0, 0), hinge = add(o, [0, 1.6, -1]);
block(list, add(o, [0, 0.8, 0]), [3.2, 1.6, 2], WOOD); block(list, add(o, [0, 0.8, 1.02]), [0.6, 0.7, 0.1], [236, 190, 80]);
for (const x of [-1.62, 1.62]) block(list, add(o, [x, 0.8, 0]), [0.14, 1.7, 2.1], [104, 72, 44]);
if (open > 5) block(list, add(o, [0, 1.56, 0]), [2.8, 0.1, 1.6], [255, 226, 130], { glow: 0.6 });
block(list, add(o, [0, 1.95, 0]), [3.3, 0.7, 2.1], [172, 122, 74], { turns: [{ axis: [1, 0, 0], degrees: -open, around: hinge }] });
},
egg(list, o, t, s) {
const k = curve(s.Scale, t, 0, 1); if (k <= 0.02) return;
const egg = [[0, 0.5], [0.35, 1.15], [1, 1.5], [1.9, 1.45], [2.7, 1.05], [3.2, 0.5], [3.4, 0]].map(([h, r]) => [h * k, r * k]);
round(list, o, egg, [244, 236, 214], { sides: 12, turns: [{ axis: [0, 0, 1], degrees: curve(s.Tilt, t, 0, 0) }], colours: [null, null, [248, 176, 90], null, [120, 190, 226], null].map((c) => c ?? [244, 236, 214]) });
},
block(list, o, t, s) {
const k = curve(s.Squash, t, 0, 1), big = curve(s.Scale, t, 0, 1), size = s.size ?? [3.4, 3.4, 3.4]; if (big <= 0.02) return;
const w = big / Math.sqrt(Math.max(k, 0.05));
block(list, add(o, [0, (size[1] * k * big) / 2, 0]), [size[0] * w, size[1] * k * big, size[2] * w], s.color ?? STONE, { turns: [{ axis: [0, 1, 0], degrees: 28 }, { axis: [0, 0, 1], degrees: curve(s.Tilt, t, 0, 0), around: o }] });
},
plant(list, o, t, s) {
const k = curve(s.Scale, t, 0, 1), ripe = s.ripe;
round(list, o, [[0, 1.5], [0.35, 1.2], [0.4, 0]], SOIL, { sides: 9 });
if (k <= 0.02) return;
const squash = curve(s.Squash, t, 0, 1), up = (h) => 0.3 + h * k * squash;
block(list, add(o, [0, up(1), 0]), [0.28 * k, 2 * k * squash, 0.28 * k], [82, 140, 58]);
for (let i = 0; i < 5; i++) { const w = i * 72 + 20, h = 0.8 + 0.28 * i; block(list, add(o, [0, up(h), 0.75 * k]), [0.55 * k, 0.12, 1.4 * k], GREEN, { turns: [{ axis: [1, 0, 0], degrees: -24, around: add(o, [0, up(h), 0]) }, { axis: [0, 1, 0], degrees: w, around: o }] }); }
if (ripe) round(list, add(o, [0, up(1.9), 0]), [[0, 0.2 * k], [0.3 * k, 0.72 * k], [0.9 * k, 0.7 * k], [1.2 * k, 0]], ripe, { sides: 9 });
},
tower(list, o) { round(list, o, [[0, 2], [6, 1.6], [6, 2.1], [7, 2.1], [7, 0]], STONE, { sides: 8 }); block(list, add(o, [0, 8, 0]), [1.2, 1.2, 2.4], [96, 74, 56], { turns: [{ axis: [0, 1, 0], degrees: 18 }] }); },
house(list, o, t, s) {
const k = curve(s.Scale, t, 0, 1); if (k <= 0.02) return;
block(list, add(o, [0, 2 * k, 0]), [6, 4 * k, 5], [236, 224, 200]); block(list, add(o, [0, 1.4 * k, 2.55]), [1.6, 2.8 * k, 0.1], WOOD);
for (const x of [-1, 1]) block(list, add(o, [x * 1.7, 5 * k, 0]), [4.2, 0.4, 5.8], [196, 88, 60], { turns: [{ axis: [0, 0, 1], degrees: -x * 34 }] });
},
car(list, o) {
block(list, add(o, [0, 1.3, 0]), [3.4, 1.4, 7], [226, 84, 60]); block(list, add(o, [0, 2.5, 0.3]), [2.9, 1.2, 3.4], [246, 240, 228]);
for (const x of [-1.6, 1.6]) for (const z of [-2.2, 2.2]) round(list, add(o, [x, 0.75, z]), [[-0.35, 0], [-0.35, 0.75], [0.35, 0.75], [0.35, 0]], [44, 44, 50], { sides: 10, turns: [{ axis: [0, 0, 1], degrees: 90 }] });
},
torch(list, o) { block(list, add(o, [0, 1.6, 0]), [0.4, 3.2, 0.4], [104, 72, 44]); round(list, add(o, [0, 3.1, 0]), [[0, 0.3], [0.5, 0.5], [0.5, 0]], [70, 60, 56], { sides: 8 }); },
fire(list, o) { for (let i = 0; i < 4; i++) block(list, add(o, [0, 0.35, 0]), [0.55, 0.55, 3.2], [104, 72, 44], { turns: [{ axis: [0, 1, 0], degrees: i * 45 }] }); },
gate(list, o) { for (const x of [-4.6, 4.6]) block(list, add(o, [x, 4.6, 0]), [1.2, 9.2, 1.4], STONE); block(list, add(o, [0, 9.6, 0]), [10.6, 1.2, 1.6], STONE); round(list, add(o, [0, 4.6, 0]), [[-0.05, 0], [-0.05, 3.9], [0.05, 3.9], [0.05, 0]], [20, 12, 48], { sides: 20, turns: [{ axis: [1, 0, 0], degrees: 90 }] }); },
flag(list, o, t, s) { round(list, o, [[0, 1.6], [0.3, 1.6], [0.3, 0]], STONE, { sides: 10 }); block(list, add(o, [0, 4, 0]), [0.25, 8, 0.25], [230, 226, 216]); block(list, add(o, [1.5, curve(s.Raise, t, 0, 6.6), 0]), [2.8, 1.8, 0.12], [88, 196, 96]); },
float(list, o, t, s) { const y = curve(s.Dive, t, 0, 0); round(list, add(o, [0, y, 0]), [[-0.4, 0], [0, 0.45], [0.1, 0.45]], [250, 250, 250], { sides: 9 }); round(list, add(o, [0, y, 0]), [[0.1, 0.45], [0.55, 0.2], [0.55, 0]], [226, 66, 54], { sides: 9 }); block(list, add(o, [0, y + 0.9, 0]), [0.1, 0.7, 0.1], [40, 40, 40]); },
chimney(list, o) { block(list, add(o, [0, 2, 0]), [2.2, 4, 2.2], [170, 92, 74]); block(list, add(o, [0, 4.2, 0]), [2.7, 0.5, 2.7], STONE); },
pad(list, o, t, s) { const k = curve(s.Glow, t, 0, 0); round(list, o, [[0, 3], [0.3, 3], [0.3, 0]], [96 + 100 * k, 110 + 100 * k, 130 + 120 * k], { sides: 16 }); },
slab(list, o) { block(list, add(o, [0, 4, 0]), [8, 1, 8], [230, 226, 216]); },
wall(list, o) { block(list, add(o, [0, 4, 0]), [10, 8, 1], [196, 176, 150]); },
tree(list, o, t, s) { const w = curve(s.Tilt, t, 0, 0), turns = [{ axis: [0, 0, 1], degrees: w, around: o }]; round(list, o, [[0, 0.9], [4, 0.6]], [120, 84, 54], { sides: 7, turns }); round(list, add(o, [0, 3.6, 0]), [[0, 0.6], [1, 2.6], [3, 2.9], [4.6, 1.8], [5.2, 0]], GREEN, { sides: 9, turns: [{ axis: [0, 0, 1], degrees: w, around: o }] }); },
prize(list, o, t, s) { const k = curve(s.Scale, t, 0, 0), y = curve(s.Height, t, 0, 4); if (k > 0.02) block(list, add(o, [0, y, 0]), [1.5 * k, 1.5 * k, 1.5 * k], s.color ?? [255, 196, 70], { glow: 0.25, turns: [{ axis: [1, 0, 1], degrees: 40 }, { axis: [0, 1, 0], degrees: t * 90 }] }); },
};
THINGS.body = (list, o, t, s) => {
const put = (corners, middle, colour) => side(list, corners, middle, colour, 9, 0), pose = mixPoses(s.under ? poseAt(s.under, t, s) : {}, poseAt(s.motion, t, s));
if (s.figure) creature(put, s.figure, pose, { foot: o, turned: s.turned ?? 0, size: s.size ?? 1 });
else person(put, pose, { foot: o, turned: s.turned ?? 0, tool: s.tool, crate: s.crate, shirt: s.shirt });
};
const THING_NAMES = Object.keys(THINGS);
const placeOf = (stage = {}) => stage.at ?? (stage.on === "self" ? [0, 0, 0] : [0, 0, -9]);
function still(stage = {}, t = 0) {
const list = [], o = placeOf(stage);
const hidden = (stage.gone ?? []).some(([from, to]) => t >= from && t < to);
const ice = stage.tint && t >= stage.tint[0] && t < stage.tint[1] ? stage.tint[2] : undefined; // the body in one colour: frozen, turned to stone
if (stage.player !== false && !(stage.on === "self" && hidden)) figure(list, 0, 0, [60, 112, 184], 1, { ice: stage.on === "self" ? ice : undefined });
if (stage.on !== "self" && stage.on !== "ground" && !stage.thing && !hidden) figure(list, o[0], o[2], [186, 74, 62], 2, { ice });
if (stage.end && t >= (stage.end[3] ?? 0)) figure(list, stage.end[0], stage.end[2], [60, 112, 184], 1);
for (const thing of [stage.thing ?? []].flat()) THINGS[thing.kind]?.(list, add(o, thing.at ?? [0, 0, 0]), t, thing);
return list;
}
function cameras(stage = {}, wide, high) {
const o = placeOf(stage), yaw = ((stage.yaw ?? 24) * Math.PI) / 180, far = stage.distance ?? 12.5, pitch = (17 * Math.PI) / 180;
const eye = [Math.sin(yaw) * Math.cos(pitch) * far, 4.5 + Math.sin(pitch) * far, Math.cos(yaw) * Math.cos(pitch) * far];
const near = stage.close ?? 13;
return [
{ eye, look: [Math.sin(yaw) * -2, 3.4, -Math.cos(yaw) * 4], wide, high, fov: 70 },
{ eye: add(o, [near * 0.92, stage.eye ?? 3.6, near * 0.38]), look: add(o, [0, stage.look ?? 2.4, 0]), wide, high, fov: 55 },
];
}
return { THING_NAMES, block, cameras, placeOf, round, still };
})();
const M__fx_pictures_mjs = (() => { "use strict";
const { chance, clamp, lerp } = M__fx_numbers_mjs;
const PICTURES = {
glow: { file: "explosion01_implosion_main.dds", fill: 0.5, see: "soft white disc" },
ring: { file: "forcefield_vortex_main.dds", fill: 0.845, see: "thin bubble line with a few bright dots" },
wave: { file: "explosion01_shockwave_main.dds", fill: 0.56, see: "broad soft ring, faint" },
fire: { file: "explosion01_core_main.dds", fill: 0.62, see: "ball of fire, orange itself: give it white to pale orange" },
flames: { file: "fire_main.dds", fill: 0.72, see: "many thin tongues, dark orange itself" },
puff: { file: "smoke_main.dds", fill: 0.78, see: "grey cloud, very faint" },
soot: { file: "explosion01_smoke_main.dds", fill: 0.78, see: "nearly black cloud, very faint" },
star: { file: "sparkles_main.dds", fill: 0.6, see: "star with eight points" },
square: { file: "SquareParticle.png", fill: 0.62, see: "white square with a grey lower edge" },
};
const ADDRESS = "rbxasset://textures/particles/";
function noiseField(seed, cells) {
const next = chance(seed), grid = Array.from({ length: (cells + 1) ** 2 }, () => next());
const at = (x, y) => grid[(y % cells) * (cells + 1) + (x % cells)];
return (u, v) => {
const x = clamp(u, 0, 0.9999) * cells, y = clamp(v, 0, 0.9999) * cells, i = Math.floor(x), j = Math.floor(y);
const a = (x - i) ** 2 * (3 - 2 * (x - i)), b = (y - j) ** 2 * (3 - 2 * (y - j));
return lerp(lerp(at(i, j), at(i + 1, j), a), lerp(at(i, j + 1), at(i + 1, j + 1), a), b);
};
}
function clouds(seed) {
const layers = [4, 9, 19, 37].map((cells, i) => noiseField(seed + i, cells));
return (u, v) => layers.reduce((sum, field, i) => sum + field(u, v) * 0.5 ** i, 0) / 1.875;
}
const bell = (x, width) => Math.exp(-((x / width) ** 2));
const step = (x, lo, hi) => { const t = clamp((x - lo) / (hi - lo)); return t * t * (3 - 2 * t); };
const along = (list, x) => { const p = clamp(x) * (list.length - 1), i = Math.min(Math.floor(p), list.length - 2); return lerp(list[i], list[i + 1], p - i); };
const DRAW = {
glow: () => (x, y, r) => [0.975, 0.985, 0.975, 0.89 * bell(r, 0.365)],
ring: () => {
const dots = [[0.57, -0.461, 1], [-0.352, -0.367, 0.97], [-0.367, 0.68, 0.88], [-0.008, 0.414, 0.79], [0.79, 0.01, 0.5], [-0.32, -0.66, 0.6], [-0.7, 0.13, 0.25]];
return (x, y, r, w) => {
let a = 0.25 * bell(r - 0.832, 0.022) + 0.12 * bell(r - 0.735, 0.06) * (0.65 + 0.35 * Math.sin(2 * w + 1)) + 0.03 * bell(r - 0.5, 0.12);
for (const [dx, dy, s] of dots) a = Math.max(a, s * bell(Math.hypot(x - dx, y - dy), 0.032));
return [0.95, 0.955, 0.95, a];
};
},
wave: () => (x, y, r) => [0.975, 0.985, 0.975, 0.21 * bell(r - 0.375, 0.07) + 0.2 * bell(r - 0.5, 0.075) + 0.02 * step(r, 0.1, 0.4) * (1 - step(r, 0.55, 0.85))],
fire: () => {
const cloud = clouds(31), hot = clouds(47);
return (x, y, r, w) => {
const n = cloud((x + 1) / 2, (y + 1) / 2), edge = 0.52 + 0.5 * (n - 0.5) + 0.06 * Math.sin(3 * w + 1);
const a = 0.68 * (1 - step(r, edge - 0.3, edge + 0.24)) * (0.75 + 0.5 * n);
const h = clamp(1.25 - r * 1.35 + 1.5 * (hot((x + 1) / 2, (y + 1) / 2) - 0.5));
return [along([0.1, 0.55, 0.8, 0.92], h), along([0.03, 0.17, 0.4, 0.62], h), along([0.01, 0.08, 0.2, 0.3], h), a];
};
},
flames: () => {
const a1 = clouds(71), a2 = clouds(83), body = clouds(97), warp = clouds(103);
const bend = (u) => ((u % 1) + 1) % 1;
return (x, y) => {
const u = (x + 1) / 2, v = (y + 1) / 2, m = 0.5 * (warp(u, v) - 0.5);
const strand = 1 - Math.abs(2 * a1(bend(2.1 * u + m), bend(1.3 * v)) - 1) * 4, fine = 1 - Math.abs(2 * a2(bend(1.7 * v + m), bend(2.6 * u)) - 1) * 5;
const s = clamp(Math.max(strand, 0) ** 2 * 0.7 + Math.max(fine, 0) ** 2 * 0.5);
const a = clamp(0.2 + 0.85 * s) * (1 - step(Math.max(Math.abs(x), Math.abs(y)) + 0.7 * (body(u, v) - 0.5), 0.5, 0.86));
return [0.17 + 0.3 * s, 0.13 + 0.27 * s, 0.11 + 0.2 * s, a];
};
},
puff: () => {
const cloud = clouds(11);
return (x, y, r, w) => {
const n = cloud((x + 1) / 2, (y + 1) / 2), edge = 0.78 + 0.3 * (n - 0.5) + 0.05 * Math.sin(6 * w) + 0.03 * Math.sin(4 * w + 2);
const light = 0.97 - 0.25 * step(r, 0.55, 1);
return [light, light, light, (0.255 + 0.07 * n) * (1 - step(r, edge - 0.17, edge + 0.13))];
};
},
soot: () => { const cloud = DRAW.puff(); return (x, y, r, w) => { const c = 0.11 * (1 - step(r, 0.55, 0.9)); return [c, c, c, cloud(x, y, r, w)[3]]; }; },
star: () => (x, y, r) => {
const ray = (a, b, width, length) => 0.74 * bell(a, width * (1.1 - clamp(Math.abs(b) / length))) * clamp(1 - Math.abs(b) / length) ** 1.35;
const p = (x + y) / Math.SQRT2, q = (x - y) / Math.SQRT2;
const body = 0.62 * (1 - step(r + 0.05 * Math.cos(8 * Math.atan2(y, x) + Math.PI), 0.08, 0.6));
const rays = Math.max(ray(x, y, 0.045, 1), ray(y, x, 0.045, 1), ray(p, q, 0.045, 0.92), ray(q, p, 0.045, 0.92));
const light = 1 - 0.75 * step(r, 0.25, 0.95);
return [light, light, light, Math.max(body, rays)];
},
square: () => (x, y) => {
const inside = Math.abs(x) < 0.62 && y > -0.67 && y < 0.57, lip = y >= 0.57 && y < 0.66 && Math.abs(x) < 0.62 - (y - 0.57) * 0.5;
return inside ? [1, 1, 1, 1] : lip ? [0.5, 0.5, 0.5, 1] : [1, 1, 1, 0];
},
};
function drawPicture(name, size = 128) {
const paint = DRAW[name]?.();
if (!paint) throw new Error(`There is no picture "${name}". Known: ${Object.keys(PICTURES).join(", ")}.`);
const data = new Float32Array(size * size * 4), border = 3 / size;
for (let j = 0, k = 0; j < size; j++) {
for (let i = 0; i < size; i++, k += 4) {
const x = ((i + 0.5) / size) * 2 - 1, y = ((j + 0.5) / size) * 2 - 1;
const [r, g, b, a] = paint(x, y, Math.hypot(x, y), Math.atan2(y, x));
const rim = clamp((1 - Math.max(Math.abs(x), Math.abs(y))) / border);
data[k] = r; data[k + 1] = g; data[k + 2] = b; data[k + 3] = clamp(a) * rim;
}
}
return { size, data };
}
function smaller(picture) {
const list = [picture];
for (let now = picture; now.size > 4; ) {
const half = now.size / 2, data = new Float32Array(half * half * 4);
for (let j = 0; j < half; j++) {
for (let i = 0; i < half; i++) {
let r = 0, g = 0, b = 0, a = 0;
for (const [x, y] of [[0, 0], [1, 0], [0, 1], [1, 1]]) {
const k = ((2 * j + y) * now.size + 2 * i + x) * 4, w = now.data[k + 3];
r += now.data[k] * w; g += now.data[k + 1] * w; b += now.data[k + 2] * w; a += w;
}
const k = (j * half + i) * 4, w = Math.max(a, 1e-6);
data[k] = r / w; data[k + 1] = g / w; data[k + 2] = b / w; data[k + 3] = a / 4;
}
}
list.push((now = { size: half, data }));
}
return list;
}
return { ADDRESS, PICTURES, drawPicture, smaller };
})();
const M__fx_scene_mjs = (() => { "use strict";
const { atTime, bear, pieceAt, squashed, throwPieces, timesOf, wayAt } = M__fx_fly_mjs;
const { add, chance, clamp, colourAt, cross, curve, dot, frameOf, lerp, long, mix, sub, times, turn, unit } = M__fx_numbers_mjs;
const { block, cameras, placeOf, round, still } = M__fx_stage_mjs;
const { PICTURES } = M__fx_pictures_mjs;
const endless = (layer) => layer.class === "ParticleEmitter" ? layer.Rate !== undefined && layer.Duration === undefined : layer.Lifetime === undefined || layer.Repeat === true;
function lifeAt(layer, t) {
for (const at of timesOf(layer).toReversed?.() ?? timesOf(layer).slice().reverse()) { // the latest start counts
const age = t - at;
if (age < 0 || (layer.Until !== undefined && t >= layer.Until)) continue;
if (layer.Lifetime === undefined) return { f: layer.Arrive ? clamp(age / layer.Arrive) : 0, age }; // stays until it is stopped
if (layer.Repeat) return { f: (age / layer.Lifetime) % 1, age };
if (age < layer.Lifetime) return { f: age / layer.Lifetime, age };
}
return null;
}
function prepare(effect, { seed = 7, end = effect.time } = {}) {
const stage = Object.assign({}, effect.stage), origin = placeOf(stage);
if (effect.travel) stage.move = { from: [0, 0, 0], to: sub(stage.to ?? [0, 3, -12], origin), t0: 0, t1: effect.travel, arc: effect.arc ?? 0 };
const layers = effect.layers.map((layer, i) => {
const own = { layer, order: (layer.ZOffset ?? 0) - (isFlat(layer) ? 5 : 0) + i * 1e-4 };
if (layer.class === "ParticleEmitter") own.particles = bear(layer, seed * 100 + i, { end, move: stage.move });
if (layer.class === "Pieces") own.pieces = throwPieces(layer, seed * 100 + 50 + i);
if (layer.class === "Cracks") own.cracks = crackLines(layer, seed + i);
if (layer.class === "Bolt") own.bolt = boltLines(layer, seed + i);
return own;
});
return { effect, stage, layers: layers.sort((a, b) => a.order - b.order), origin };
}
const isFlat = (layer) => ["Ring", "Disc", "Cracks"].includes(layer.class) || (layer.Orientation === "VelocityPerpendicular" && (layer.Dir?.[1] ?? 1) > 0.9);
function crackLines(layer, seed) {
const next = chance(seed), lines = [];
for (let i = 0; i < layer.Arms; i++) {
let w = ((i + next.between(-0.28, 0.28)) / layer.Arms) * 2 * Math.PI, p = [0, 0], wide = layer.Width ?? 0.5;
const reach = layer.Radius * next.between(0.62, 1);
for (let k = 0; k < 3; k++) {
w += next.between(-0.45, 0.45);
const length = (reach / 3) * next.between(0.85, 1.15), q = [p[0] + Math.cos(w) * length, p[1] + Math.sin(w) * length];
lines.push({ from: p, to: q, wide, late: k / 3 });
p = q; wide *= 0.62;
}
}
return lines;
}
function boltLines(layer, seed) {
const next = chance(seed), n = layer.Segments ?? 6, sway = layer.Sway ?? 1.6, points = [[0, 0, 0]], lines = [];
for (let i = 1; i < n; i++) points.push([i / n + next.between(-0.05, 0.05), next.between(-sway, sway), next.between(-sway, sway)]);
points.push([1, 0, 0]);
for (let i = 0; i < n; i++) lines.push({ from: points[i], to: points[i + 1], wide: 1 });
for (let i = 0; i < (layer.Branches ?? 2); i++) {
const p = points[1 + Math.floor(((i + 0.5) / (layer.Branches ?? 2)) * (n - 1))], way = i % 2 ? 1 : -1;
lines.push({ from: p, to: [p[0] + 0.7 / n, p[1] + way * sway * next.between(0.9, 1.5), p[2] + next.between(-1, 1) * sway * 0.6], wide: 0.5 });
}
return lines;
}
const place = (scene, value, t) => (value?.[0] === "to" ? add(place(scene, "to", t), value.slice(1)) : value === "to" ? sub(scene.stage.to ?? [0, 3, -12], scene.origin) : value === "ride" ? wayAt(scene.stage.move, t) : value ?? [0, 0, 0]);
const gone = (layer, scene, t) => layer.Rides && scene.stage.move && scene.effect.travel && t >= scene.stage.move.t1; // the flying thing has arrived
function frameAt(scene, t, view, { amb = 1, light = false } = {}) {
const out = { faces: still(scene.stage, t), quads: [], bands: [], lights: [], tints: [], alive: 0 };
const seen = unit(sub(view.look, view.eye)), right = unit(cross(seen, [0, 1, 0])), above = cross(right, seen);
for (const own of scene.layers) {
const x = own.layer;
if (light && x.extra) continue;
const o = x.Place === "to" ? add(scene.origin, place(scene, "to", t)) : scene.origin;
const base = { bright: x.Brightness ?? 1, emission: x.LightEmission ?? 0, influence: x.LightInfluence ?? 0, zoff: x.ZOffset ?? 0, flat: isFlat(x) };
if (x.class === "ParticleEmitter") {
const list = [], fill = PICTURES[x.picture].fill; // Radius is what one sees; the picture has an empty border around it
own.particles.forEach((one, i) => { if (light && i % 2) return; const p = atTime(x, one, t, scene.stage.move); if (p && p.radius > 0 && p.alpha > 0.004) list.push(p); });
out.alive += list.length;
for (const p of list) p.at = add(p.at, o);
list.sort((a, b) => dot(sub(b.at, view.eye), seen) - dot(sub(a.at, view.eye), seen));
for (const p of list) {
const [sa, sb] = squashed(p.squash), w = (p.turn * Math.PI) / 180;
const h = p.radius / fill; let ax = right, ay = above, soft = h * 0.8;
if (x.Orientation === "VelocityParallel") {
if (p.speed < 1e-3) continue;
ax = times(p.velocity, 1 / p.speed); ay = cross(seen, ax); ay = long(ay) > 1e-3 ? unit(ay) : above; soft = 0;
} else if (x.Orientation === "VelocityPerpendicular") {
if (p.speed < 1e-4) continue;
const f = frameOf(p.velocity); ax = f.side; ay = f.up; soft = 0;
}
const c = Math.cos(w), s = Math.sin(w);
out.quads.push(Object.assign({}, base, { at: p.at, e1: times(add(times(ax, c), ay, s), h * sa), e2: times(add(times(ax, -s), ay, c), h * sb), picture: x.picture, colour: colourAt(x.Color, p.f), alpha: p.alpha, soft }));
}
continue;
}
if (x.class === "Pieces") {
for (const one of own.pieces) {
if (light && one.pick % 2) continue;
const p = pieceAt(x, one, t, -o[1]);
if (!p) continue;
out.alive++;
const colour = (Array.isArray(x.Color?.[0]) ? x.Color[one.pick % x.Color.length] : x.Color ?? [200, 200, 200]).map((c) => c * (x.Material === "Neon" ? 1 : amb));
if (x.Sign === "plus") { // two crossed bars that turn slowly around the upright line
for (const form of [[1, 0.32, 0.32], [0.32, 1, 0.32]]) block(out.faces, add(p.at, o), form.map((f) => f * p.size), colour, { who: 0, glow: 0.8, turns: [{ axis: [0, 1, 0], degrees: 65 + p.turn * 0.12 }] });
continue;
}
block(out.faces, add(p.at, o), (x.Form ?? [1, 1, 1]).map((f) => f * p.size), colour, { who: 0, glow: x.Material === "Neon" ? 1.2 : 0, turns: [{ axis: one.axis, degrees: p.turn }] });
}
continue;
}
const life = lifeAt(x, t);
if (!life || gone(x, scene, t)) continue;
const { f, age } = life, alpha = 1 - clamp(curve(x.Transparency, f, 0, 0)), colour = colourAt(x.Color, f), at = add(add(o, place(scene, x.Offset, t)), x.Rides ? wayAt(scene.stage.move, t) : [0, 0, 0]);
if (x.class === "PointLight") out.lights.push({ at, colour, bright: curve(x.Brightness, f, 0, 1), range: x.Range });
else if (x.class === "Highlight") out.tints.push({ colour, alpha, who: x.on === "self" || scene.stage.on === "self" ? 1 : 2 });
else if (x.class === "Ring" || x.class === "Disc") {
out.alive++;
const r = curve(x.Radius, f), wide = x.class === "Ring" ? Math.min(curve(x.Width, f, 0, 0.5), r) : r, arc = x.Angle ?? 360, n = Math.max(6, Math.round(arc / 7.5));
const { side, up } = frameOf(x.Dir ?? [0, 1, 0]), left = [], other = [];
for (let i = 0; i <= n; i++) {
const w = (((i / n) * arc - arc / 2 + 90) * Math.PI) / 180, way = add(times(side, Math.cos(w)), up, -Math.sin(w));
left.push(add(at, way, r - wide)); other.push(add(at, way, r));
}
out.bands.push(Object.assign({}, base, { left, right: other, picture: null, us: left.map(() => 0), colours: left.map(() => colour), alphas: left.map(() => alpha) }));
} else if (x.class === "Ball") {
out.alive++;
const r = curve(x.Radius, f), rim = x.Material === "ForceField";
out.quads.push(Object.assign({}, base, { at, e1: times(right, r), e2: times(above, r), picture: rim ? "_rim" : "_ball", colour, alpha, bright: (x.Brightness ?? 1) * (rim ? 1.6 : 1), emission: rim ? 0.5 : 0, soft: r * 0.5 }));
} else if (x.class === "Box") {
out.alive++;
const half = x.Size.map((v) => (v * curve(x.Scale, f, 0, 1)) / 2);
for (const [a, b, c] of [[0, 1, 2], [1, 2, 0], [2, 0, 1]]) for (const way of [1, -1]) {
const axis = (i, v) => { const p = [0, 0, 0]; p[i] = v; return p; }, normal = axis(c, way), middle = add(at, axis(c, way * half[c]));
if (dot(normal, sub(view.eye, middle)) <= 0) continue;
out.quads.push(Object.assign({}, base, { at: middle, e1: axis(a, half[a]), e2: axis(b, half[b]), picture: "_flat", colour: colour.map((v) => v * (0.72 + 0.28 * Math.max(normal[1], 0)) * (x.Material === "Neon" ? 1 : amb)), alpha, soft: 0, zoff: 0.02 }));
}
} else if (x.class === "Beam") {
const from = add(o, place(scene, x.From, t)), to = add(o, place(scene, x.To, t)), n = x.Segments ?? 10, w0 = curve(x.Width0, f, 0, 1), w1 = curve(x.Width1 ?? x.Width0, f, 0, 1);
const reach = long(sub(to, from)), across = unit(cross(sub(to, from), sub(view.eye, mix(from, to, 0.5))));
const band = Object.assign({}, base, { left: [], right: [], picture: x.picture ?? null, us: [], colours: [], alphas: [] });
for (let i = 0; i <= n; i++) {
const q = i / n, p = mix(from, to, q), w = lerp(w0, w1, q) / 2;
band.left.push(add(p, across, -w)); band.right.push(add(p, across, w));
band.us.push((q * reach) / (x.TextureLength ?? reach) - (x.TextureSpeed ?? 0) * age);
band.colours.push(colourAt(x.Color, q)); band.alphas.push(alpha * (1 - clamp(curve(x.Fade, q, 0, 0))));
}
out.bands.push(band);
} else if (x.class === "Arc") {
const r = curve(x.Radius, f), wide = curve(x.Width, f, 0, 1), spin = curve(x.Turn, f, 0, 0), n = 28, band = Object.assign({}, base, { left: [], right: [], picture: null, us: [], colours: [], alphas: [] });
const plane = frameOf(turn([0, 1, 0], [0, 0, 1], x.Tilt ?? 0)), ahead = [0, 0, -1], flat = unit(sub(ahead, times(plane.d, dot(ahead, plane.d)))), beside = cross(plane.d, flat);
for (let i = 0; i <= n; i++) {
const q = i / n, w = ((lerp(-0.5, 0.5, q) * x.Angle + spin) * Math.PI) / 180, way = add(times(flat, Math.cos(w)), beside, Math.sin(w)), half = (wide * (1 - Math.abs(2 * q - 1))) / 2;
band.left.push(add(at, way, r - wide / 2 - half)); band.right.push(add(at, way, r - wide / 2 + half));
band.us.push(q); band.colours.push(colourAt(x.Color, q)); band.alphas.push(alpha * (1 - clamp(curve(x.Fade, q, 0, 0))));
}
out.bands.push(band);
} else if (x.class === "Bolt") {
const from = add(o, place(scene, x.From, t)), to = add(o, place(scene, x.To, t)), way = sub(to, from), { side, up } = frameOf(way), wide = curve(x.Width, f, 0, 0.5);
const spot = ([q, a, b]) => add(add(add(from, way, q), side, a), up, b);
if (alpha > 0.05) for (const line of own.bolt) bar(out.faces, spot(line.from), spot(line.to), wide * line.wide, colour.map((c) => c * 255), 1.8 * (x.Brightness ?? 1) * alpha);
} else if (x.class === "Cracks") {
const shrink = 1 - clamp((f - 0.8) / 0.2), grown = clamp(age / 0.07);
for (const line of own.cracks) if (grown > line.late && shrink > 0.02) {
const a = [line.from[0], 0.04, line.from[1]], b = [line.to[0], 0.04, line.to[1]], middle = mix(a, b, 0.5), length = long(sub(b, a)) + line.wide * 0.4;
block(out.faces, add(at, middle), [length, 0.08, line.wide * shrink], colour.map((c) => c * 255 * amb), { who: 0, turns: [{ axis: [0, 1, 0], degrees: (-Math.atan2(b[2] - a[2], b[0] - a[0]) * 180) / Math.PI }] });
}
} else if (x.class === "Crystals") {
x.Crystals.forEach(([degrees, far, high, thick, lean], i) => {
const q = age - i * (x.Stagger ?? 0);
if (q < 0) return;
out.alive++;
const k = clamp(q / (x.Grow ?? 0.12)), grow = (1 - (1 - k) ** 3) * (1 + 0.14 * Math.sin(k * Math.PI)), w = (degrees * Math.PI) / 180, foot = add(at, [Math.cos(w) * far, -0.2, Math.sin(w) * far]);
const h = high * grow, low = colourAt(x.Color, 0.25).map((c) => c * 255 * Math.max(amb, 0.8)), tip = colourAt(x.Color, 0.85).map((c) => c * 255 * Math.max(amb, 0.8));
round(out.faces, foot, [[0, thick * 0.8], [h * 0.7, thick], [h, 0]], low, { sides: 4, who: 0, glow: 0, colours: [low, tip], turns: [{ axis: [0, 1, 0], degrees: degrees * 3 }, { axis: [Math.sin(w), 0, -Math.cos(w)], degrees: lean }] });
});
}
}
return out;
}
function bar(faces, a, b, wide, colour, glow) {
const way = sub(b, a), middle = mix(a, b, 0.5), length = long(way), axis = cross([0, 1, 0], way), s = long(axis) / length, degrees = (Math.atan2(s, dot([0, 1, 0], way) / length) * 180) / Math.PI;
block(faces, middle, [wide, length + wide * 0.5, wide], colour, { who: 0, glow, turns: s > 1e-4 ? [{ axis, degrees }] : [] });
}
const CALLS = { ParticleEmitter: 1, Beam: 1, Arc: 2, Ring: 1, Disc: 1, Ball: 1, Box: 1, Bolt: 1, Pieces: 1, Cracks: 1, Crystals: 2, Highlight: 1, PointLight: 0 };
const CLASSES = Object.keys(CALLS);
const drawCalls = (effect, light = false) => effect.layers.reduce((sum, layer) => sum + (light && layer.extra ? 0 : CALLS[layer.class] ?? 1), 0);
const pictureCount = (effect) => new Set(effect.layers.map((layer) => layer.picture).filter(Boolean)).size;
return { CLASSES, boltLines, cameras, crackLines, drawCalls, endless, frameAt, lifeAt, pictureCount, prepare };
})();
const M__fx_list_mjs = (() => { "use strict";
const { PICTURES } = M__fx_pictures_mjs;
const { clamp } = M__fx_numbers_mjs;
const hex = (text) => { const n = parseInt(text.slice(1), 16); return [(n >> 16) & 255, (n >> 8) & 255, n & 255]; };
const isHex = (text) => typeof text === "string" && /^#[0-9a-fA-F]{6}$/.test(text);
function palette(color) {
const [r, g, b] = isHex(color) ? hex(color) : color, mix = (a, z, t) => a + (z - a) * t;
return { pale: [r, g, b].map((c) => mix(c, 255, 0.62)), full: [r, g, b], deep: [r * 0.72, g * 0.62, b * 0.7], dark: [r * 0.3, g * 0.27, b * 0.3] };
}
function colourOf(value, roles) {
if (value === undefined) return undefined;
if (typeof value === "string") {
if (value in roles) return roles[value];
if (isHex(value)) return hex(value);
throw new Error(`unknown colour "${value}": use pale, full, deep, dark or #RRGGBB`);
}
if (typeof value[0] === "number") return value;
if (typeof value[0] === "string") return value.map((one) => colourOf(one, roles)); // a list to pick from (Pieces)
return value.map(([at, one]) => [at, colourOf(one, roles)]);
}
const grow = (value, k) => (value === undefined ? undefined : typeof value === "number" ? value * k : value.map((v) => (Array.isArray(v) ? [v[0], ...v.slice(1).map((n) => n * k)] : v * k)));
const vector = (value, k) => (Array.isArray(value) ? value.map((v) => (typeof v === "number" ? v * k : v)) : value); // "to" stays a word
const moment = (at, effect, holds) => (at === "hit" ? effect.travel ?? 0 : at === "end" ? holds ?? 0 : at ?? 0);
function ready(effect, { radius, color, time } = {}) {
const k = radius ? radius / effect.radius : 1, pace = time && effect.strike ? time / effect.strike : 1, holds = effect.holds && (time ?? effect.holds);
const roles = Object.fromEntries(Object.entries(Object.assign({ pale: "#FFFFFF", full: "#FFFFFF", deep: "#A0A0A0", dark: "#303030" }, effect.colors)).map(([name, value]) => [name, isHex(value) ? hex(value) : value]));
if (color) Object.assign(roles, palette(color));
const layers = effect.layers.map((from) => {
const x = Object.assign({}, from);
x.ends = x.At === "end";
x.At = Array.isArray(x.At) ? x.At.map((at) => at + (x.Late ?? 0)) : moment(x.At, effect, holds) + (x.Late ?? 0);
if (holds && !x.ends && x.class === "ParticleEmitter" && x.Rate !== undefined && x.Duration === undefined) x.Duration = Math.max(holds - (Array.isArray(x.At) ? x.At[0] : x.At), 0.01);
if (holds && !x.ends && x.class !== "ParticleEmitter" && (x.Lifetime === undefined || x.Repeat)) x.Until = holds;
if (x.Rides && effect.travel && x.Rate !== undefined && x.Duration === undefined) x.Duration = effect.travel;
if (x.Flat) Object.assign(x, { Orientation: "VelocityPerpendicular", Speed: 0.01, Dir: [0, 1, 0] });
if (x.Way === "out") Object.assign(x, { Dir: [1, 0, 0], SpreadAngle: [180, x.Lean ?? 6] });
if (x.Way === "all") Object.assign(x, { SpreadAngle: [180, 180] });
if (x.Way === "down") Object.assign(x, { Dir: [0, -1, 0] });
x.Color = colourOf(x.Color ?? "full", roles);
if (x.class === "ParticleEmitter" && !(x.picture in PICTURES)) throw new Error(`${effect.id}, ${x.name}: there is no picture "${x.picture}"`);
if (k !== 1) {
for (const key of ["Radius", "Width", "Width0", "Width1", "Speed", "Piece", "Out", "Up", "Start", "Sway", "Size"]) if (x[key] !== undefined) x[key] = grow(x[key], k);
for (const key of ["Offset", "From", "To", "Acceleration"]) if (x[key] !== undefined) x[key] = vector(x[key], k);
if (x.Shape) x.Shape = Object.assign({}, x.Shape, { size: vector(x.Shape.size, k) });
if (x.Crystals) x.Crystals = x.Crystals.map(([w, far, high, thick, lean]) => [w, far * k, high * k, thick * k, lean]);
if (x.Range) x.Range = Math.min(x.Range * k, 60);
}
if (pace !== 1) {
x.At = Array.isArray(x.At) ? x.At.map((at) => at * pace) : (x.At ?? 0) * pace;
if (typeof x.Lifetime === "number" && x.class !== "ParticleEmitter") x.Lifetime *= pace;
if (x.Duration) x.Duration *= pace;
}
return x;
});
return Object.assign({}, effect, { layers, roles, radius: radius ?? effect.radius, time: holds ? holds + Math.max(effect.time - effect.holds, 0) : effect.time * pace, holds, scale: k });
}
const momentsOf = (effect) => effect.moments ?? [0.03, 0.1, 0.22, 0.42, 0.68, 0.92].map((k) => Math.round(clamp(k) * effect.time * 100) / 100);
return { colourOf, isHex, momentsOf, palette, ready };
})();
const M__site_live_effects_mjs = (() => { "use strict";
const { frameAt, prepare } = M__fx_scene_mjs;
const { ready } = M__fx_list_mjs;
const { drawPicture, PICTURES } = M__fx_pictures_mjs;
const TILE = 64, NAMES = Object.keys(PICTURES), ACROSS = 4, DOWN = Math.ceil((NAMES.length + 1) / ACROSS);
const VERTEX = `#version 300 es
layout(location=0) in vec3 aPlace; layout(location=1) in vec2 aAt; layout(location=2) in vec4 aColor; uniform mat4 uView; out vec2 vAt; out vec4 vColor;
void main() { vAt = aAt; vColor = aColor; gl_Position = uView * vec4(aPlace, 1.0); }`;
const FRAGMENT = `#version 300 es
precision highp float; in vec2 vAt; in vec4 vColor; uniform sampler2D uPictures; out vec4 color;
void main() { vec4 p = texture(uPictures, vAt); vec3 light = pow(max(p.rgb, 0.0), vec3(2.2)) * vColor.rgb * p.a; color = vec4(light, p.a * vColor.a); }`;
const linear = (v) => Math.max(0, v) ** 2.2;
class Bursts {
constructor(gl) {
this.gl = gl; this.list = []; this.lines = []; this.data = new Float32Array(9 * 30000); this.kept = new Map();
const made = gl.createProgram(); [VERTEX, FRAGMENT].forEach((text, i) => { const s = gl.createShader(i ? gl.FRAGMENT_SHADER : gl.VERTEX_SHADER); gl.shaderSource(s, text); gl.compileShader(s); if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s)); gl.attachShader(made, s); }); gl.linkProgram(made); this.program = made; this.view = gl.getUniformLocation(made, "uView"); this.pictures = gl.getUniformLocation(made, "uPictures");
this.buffer = gl.createBuffer(); this.array = gl.createVertexArray(); gl.bindVertexArray(this.array); gl.bindBuffer(gl.ARRAY_BUFFER, this.buffer); gl.bufferData(gl.ARRAY_BUFFER, this.data.byteLength, gl.DYNAMIC_DRAW);
[[0, 3, 0], [1, 2, 12], [2, 4, 20]].forEach(([at, n, from]) => { gl.enableVertexAttribArray(at); gl.vertexAttribPointer(at, n, gl.FLOAT, false, 36, from); }); gl.bindVertexArray(null);
const w = TILE * ACROSS, h = TILE * DOWN, sheet = new Uint8Array(w * h * 4);
[...NAMES, null].forEach((name, n) => { const one = name ? drawPicture(name, TILE).data : null, x0 = (n % ACROSS) * TILE, y0 = Math.floor(n / ACROSS) * TILE; for (let y = 0; y < TILE; y++) for (let x = 0; x < TILE; x++) for (let k = 0; k < 4; k++) sheet[((y0 + y) * w + x0 + x) * 4 + k] = one ? Math.round(Math.min(1, one[(y * TILE + x) * 4 + k]) * 255) : 255; });
this.sheet = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, this.sheet); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, w, h, 0, gl.RGBA, gl.UNSIGNED_BYTE, sheet); for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_2D, k, v);
}
play(effect, at, { radius, color, again = false, scale = 1 } = {}) {
const one = ready(effect, { radius, color }), scene = prepare(one, { seed: 1 + Math.floor(Math.random() * 90) }); const mine = { scene, at, age: 0, time: one.time, again, scale }; this.list.push(mine); return mine;
}
stop(one) { this.list = this.list.filter((q) => q !== one); }
step(dt) { for (const one of this.list) { one.age += dt; if (one.again && one.age > one.time) one.age %= one.time; } this.list = this.list.filter((one) => one.again || one.age <= one.time + 0.4); }
get busy() { return this.list.length > 0 || this.lines.some((l) => l.share > 0); }
draw(cam, view) {
if (!this.busy) return; const { gl, data } = this; let o = 0; const most = data.length - 60;
const tile = (name) => { const n = name ? NAMES.indexOf(name) : NAMES.length, pad = 0.5 / TILE; return [((n % ACROSS) + pad) / ACROSS, (Math.floor(n / ACROSS) + pad) / DOWN, (1 - 2 * pad) / ACROSS, (1 - 2 * pad) / DOWN]; };
const put = (p, u, v, c) => { data[o++] = p[0]; data[o++] = p[1]; data[o++] = p[2]; data[o++] = u; data[o++] = v; data[o++] = c[0]; data[o++] = c[1]; data[o++] = c[2]; data[o++] = c[3]; };
const four = (a, b, c, d, t, ca, cb = ca, cc = ca, cd = ca) => { if (o > most) return; const [u, v, w, h] = t; put(a, u, v, ca); put(b, u + w, v, cb); put(c, u + w, v + h, cc); put(a, u, v, ca); put(c, u + w, v + h, cc); put(d, u, v + h, cd); };
const plain = tile(null);
for (const line of this.lines) {
const { points, wide = 1, rgb = [1, 0.62, 0.12], share = 1 } = line, long = points.slice(1).map((p, i) => Math.hypot(p[0] - points[i][0], p[2] - points[i][2])), whole = long.reduce((a, b) => a + b, 0); let left = whole * share;
const c = [...rgb.map((v) => v * 1.25), 1], dark = [0.02, 0.03, 0.07, 1];
for (const [k, tone, lift] of [[1.75, dark, 0], [1, c, 0.04]]) { left = whole * share; for (let i = 0; i < long.length && left > 0; i++) { const p = points[i], q = points[i + 1], s = Math.min(1, left / (long[i] || 1)), to = p.map((v, n) => v + (q[n] - v) * s), dx = (q[2] - p[2]) / (long[i] || 1), dz = -(q[0] - p[0]) / (long[i] || 1), w = (wide * k) / 2; left -= long[i]; const at = (v, side) => [v[0] + dx * w * side, v[1] + lift, v[2] + dz * w * side]; four(at(p, -1), at(p, 1), at(to, 1), at(to, -1), plain, tone); for (let a = 0; a < 6; a++) { const a0 = (a / 6) * Math.PI * 2, a1 = ((a + 1) / 6) * Math.PI * 2, r = (v, b) => [v[0] + Math.sin(b) * w, v[1] + lift, v[2] + Math.cos(b) * w]; four([to[0], to[1] + lift, to[2]], r(to, a0), r(to, a1), r(to, a1), plain, tone); } } }
}
for (const one of this.list) {
const k = one.scale, own = (p) => [one.at[0] + p[0] * k, one.at[1] + p[1] * k, one.at[2] + p[2] * k], eye = cam.eye.map((v, i) => (v - one.at[i]) / k), look = eye.map((v, i) => v + cam.f[i]);
const f = frameAt(one.scene, one.age, { eye, look, wide: 16, high: 9, fov: 60 });
for (const s of f.faces) { if (s.who) continue; const m = 0.75 + (s.glow || 0) * 1.6, c = [...s.colour.map((v) => linear(v) * m), 1], [a, b, d, e] = s.corners.map(own); four(a, b, d, e ?? d, plain, c); }
const quads = [...f.quads].sort((a, b) => b.zoff - a.zoff ? a.zoff - b.zoff : 0);
for (const b of f.bands) { const t = tile(b.picture); for (let i = 1; i < b.left.length; i++) { const tone = (n) => { const a = b.alphas[n], m = a * b.bright * 1.15; return [...b.colours[n].map((v) => linear(v) * m), a * (1 - b.emission)]; }; four(own(b.left[i - 1]), own(b.right[i - 1]), own(b.right[i]), own(b.left[i]), t, tone(i - 1), tone(i - 1), tone(i), tone(i)); } }
for (const q of quads) { const m = q.alpha * q.bright * 1.15, c = [...q.colour.map((v) => linear(v) * m), q.alpha * (1 - q.emission)], at = (x, y) => own([0, 1, 2].map((n) => q.at[n] + q.e1[n] * x + q.e2[n] * y)); four(at(-1, 1), at(1, 1), at(1, -1), at(-1, -1), tile(q.picture), c); }
}
if (!o) return;
gl.useProgram(this.program); gl.uniformMatrix4fv(this.view, false, view); gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, this.sheet); gl.uniform1i(this.pictures, 0); gl.bindSampler?.(0, null);
gl.bindBuffer(gl.ARRAY_BUFFER, this.buffer); gl.bufferSubData(gl.ARRAY_BUFFER, 0, data.subarray(0, o)); gl.bindVertexArray(this.array); gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA); gl.depthMask(false); gl.disable(gl.CULL_FACE); gl.drawArrays(gl.TRIANGLES, 0, o / 9); gl.enable(gl.CULL_FACE); gl.depthMask(true); gl.disable(gl.BLEND); gl.bindVertexArray(null);
}
}
return { Bursts };
})();
const M__site_live_place_mjs = (() => { "use strict";
const { Bodies } = M_bodies_mjs;
const { decalImage } = M_decals_mjs;
const { lightOf, withMood } = M_light_mjs;
const { wideMesh } = M_meshes_mjs;
const { lens, Stage } = M_walk_stage_mjs;
const { Follow, Player } = M_walk_player_mjs;
const { addFigure, makeWorld } = M_world_mjs;
const { Bursts } = M__site_live_effects_mjs;
const clamp = (v, a, b) => Math.max(a, Math.min(b, v)), ease = (t) => (t < 0.5 ? 4 * t * t * t : 1 - (2 - 2 * t) ** 3 / 2);
const AWAY = -1e5, wait = () => new Promise((done) => setTimeout(done, 0));
const between = (a, b, t) => { if (typeof a === "number" && typeof b === "number") return a + (b - a) * t; if (Array.isArray(a) && Array.isArray(b) && a.length === b.length) return a.map((v, i) => between(v, b[i], t)); if (a && b && typeof a === "object" && typeof b === "object" && !Array.isArray(a)) return Object.fromEntries(Object.keys(b).map((k) => [k, k in a ? between(a[k], b[k], t) : b[k]])); return t < 0.5 ? a : b; };
const grow = (t) => { const c = 1.35, q = t - 1; return t <= 0 ? 0 : t >= 1 ? 1 : 1 + (c + 1) * q * q * q + c * q * q; }; // comes up a little too far and settles
async function fetchPacked(address) {
const answer = await fetch(address); if (!answer.ok) throw new Error(`${address}: ${answer.status}`);
const bytes = new Uint8Array(await answer.arrayBuffer()); if (bytes[0] !== 0x1f) return bytes; // the server has unpacked it already
return new Uint8Array(await new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream("gzip"))).arrayBuffer());
}
function cardName() { try { const gl = document.createElement("canvas").getContext("webgl2"); if (!gl) return null; const e = gl.getExtension("WEBGL_debug_renderer_info"), name = String(gl.getParameter(e ? e.UNMASKED_RENDERER_WEBGL : gl.RENDERER)); gl.getExtension("WEBGL_lose_context")?.loseContext(); return name; } catch { return null; } }
class Scene extends Stage {
makeSigns() { const plain = this.buffer; this.buffer = (data, ...more) => { const made = plain.call(this, data, ...more); if (!this.words) this.words = { data, made }; return made; }; super.makeSigns(); delete this.buffer; }
boardsAway(boxes) { const { gl, words } = this; if (!words || !this.signs) return; const now = words.data.slice(); for (let i = 0; i < now.length; i += 12) if (boxes.some(({ lo, hi }) => [0, 1, 2].every((k) => now[i + k] > lo[k] - 1 && now[i + k] < hi[k] + 1))) { now[i] = 0; now[i + 1] = -1e5; now[i + 2] = 0; } gl.bindBuffer(gl.ARRAY_BUFFER, words.made); gl.bufferSubData(gl.ARRAY_BUFFER, 0, now); }
floating(cam, view, common, depth, seconds) { super.floating(cam, view, common, depth, seconds); this.bursts ??= new Bursts(this.gl); this.bursts.draw(cam, view); this.now = null; }
}
class Place {
static async load(canvas, files, options = {}) {
const [file, land] = await Promise.all([fetchPacked(files.file), files.land ? fetchPacked(files.land) : null]);
return new Place(canvas, JSON.parse(new TextDecoder().decode(file)), land, options);
}
constructor(canvas, { scene, info }, voxels, { detail = 2, hidden = [], moods = {}, still = false, soft = false } = {}) {
this.canvas = canvas; this.info = info; this.still = still; this.soft = soft; this.moods = moods; this.base = info.light; this.clock = 0; this.fade = 1; this.speed = 16; this.frames = 0; this.running = false; this.walking = false; this.taken = new Map(); this.heard = () => {};
const world = makeWorld(scene, voxels, { meshes: new Map(Object.entries(scene.shapes ?? {}).map(([name, one]) => [name, wideMesh(one)])) }); world.decalImage = decalImage; this.world = world;
const { parts } = world, figure = addFigure(parts, 0, AWAY, 0), own = new Map(); for (let i = 0; i < parts.count; i++) { const s = parts.source[i]; if (s >= 0) own.set(s, [...(own.get(s) ?? []), i]); }
const moving = { player: Array.from({ length: figure.count }, (_, i) => figure.from + i) }; this.groups = {};
const CLEAR = 2; this.clear = {}; // see-through parts are drawn in another way: they only get another place
const take = (name, all, more) => { const list = all.filter((i) => !(parts.flags[i] & CLEAR)), glass = all.filter((i) => parts.flags[i] & CLEAR); if (glass.length) this.clear[name] = glass.map((i) => ({ i, place: parts.place.slice(i * 3, i * 3 + 3), turn: parts.turn.slice(i * 9, i * 9 + 9) })); if (!list.length) return; moving[name] = list; const home = { place: list.map((i) => parts.place.slice(i * 3, i * 3 + 3)), turn: list.map((i) => parts.turn.slice(i * 9, i * 9 + 9)), half: list.map((i) => parts.half.slice(i * 3, i * 3 + 3)) }, lo = [1e9, 1e9, 1e9], hi = [-1e9, -1e9, -1e9]; home.place.forEach((p, n) => p.forEach((v, k) => { const r = Math.max(...home.half[n]); lo[k] = Math.min(lo[k], v - (k === 1 ? home.half[n][1] : r)); hi[k] = Math.max(hi[k], v + r); })); this.groups[name] = { name, home, foot: [(lo[0] + hi[0]) / 2, lo[1], (lo[2] + hi[2]) / 2], high: hi[1] - lo[1], lo, hi, here: 1, want: 1, ...more }; };
for (const [name, list] of Object.entries(info.moving ?? {})) take(name, list.flatMap((s) => own.get(s) ?? []), { waits: hidden.includes(name) });
info.marks.coins.forEach((mark, n) => take(`coin${n}`, mark.parts.flatMap((s) => own.get(s) ?? []), { coin: mark }));
for (const g of Object.values(this.groups)) if (g.waits) { g.here = g.want = 0; for (const i of [...moving[g.name], ...(this.clear[g.name] ?? []).map((q) => q.i)]) if (!(parts.flags[i] & 16)) parts.place[i * 3 + 1] = AWAY; } // nothing that waits may throw a shadow into the measured sky
this.stage = new Scene(canvas, world, { detail, moving, scene }); this.allReady = this.stage.ready;
for (const g of Object.values(this.groups)) if (g.waits) this.stage.moving[g.name].shown = false;
this.solid = new Bodies(scene.parts, world.land); this.eyes = new Bodies(scene.parts, world.land, (p) => p.t < 0.5 && p.k !== "truss" && !p.tags); this.settings = scene.settings;
this.light = this.lightFor(null); this.stage.setLight(this.light); this.shift = null; this.flight = null; this.cam = null; this.view = null; this.trail = null; this.ticks = [];
this.fresh();
}
get detail() { return this.stage.detail; }
lightFor(id) { const light = lightOf(id && this.moods[id] ? withMood(this.base, this.moods[id]) : this.base); return this.soft ? { ...light, rays: null, glare: light.glare * 0.2, disc: { ...light.disc, sun: light.disc.sun * 0.35 } } : light; }
async paint(say = () => {}, turn = 14) {
const { stage } = this, all = Math.max(1, stage.left.length);
while (stage.left.length) { const t = performance.now(); do stage.paint(); while (stage.left.length && performance.now() - t < turn); say(1 - stage.left.length / all); await wait(); }
this.painted = true; stage.sunMaps = null; this.fresh();
}
fresh() {
const { stage, groups, info } = this; stage.ready = this.allReady.filter((r) => !r.e.group || (groups[r.e.group]?.want ?? 1) > 0);
stage.boardsAway(Object.values(groups).filter((g) => g.waits && !g.want));
const { gl } = stage, off = new Set(Object.entries(info.lights ?? {}).filter(([name]) => groups[name] && !groups[name].want).flatMap(([, list]) => list));
stage.lamps.forEach((l, i) => { gl.bindTexture(gl.TEXTURE_2D, stage.lampTable); gl.texSubImage2D(gl.TEXTURE_2D, 0, 1, i, 1, 1, gl.RGBA, gl.FLOAT, new Float32Array([...(off.has(i) ? [0, 0, 0] : l.color), l.kind])); });
for (const [name, list] of Object.entries(this.clear)) { const here = groups[name]?.want ?? 1; for (const q of list) this.world.parts.place.set(here ? q.place : [0, AWAY, 0], q.i * 3); } stage.clearSorted = "";
stage.sunMaps = null;
}
sweep(name, a, [x, , z], which = () => true) { const c = Math.cos(a), s = Math.sin(a), { parts } = this.world; if (!this.groups[name]?.want) return; (this.clear[name] ?? []).forEach((q, n) => { if (!which(q, n)) return; const dx = q.place[0] - x, dz = q.place[2] - z; parts.place.set([x + c * dx + s * dz, q.place[1], z - s * dx + c * dz], q.i * 3); for (let k = 0; k < 3; k++) { parts.turn[q.i * 9 + k] = c * q.turn[k] + s * q.turn[6 + k]; parts.turn[q.i * 9 + 6 + k] = -s * q.turn[k] + c * q.turn[6 + k]; } }); this.stage.clearSorted = ""; }
show(name, yes, { quick = false } = {}) { const g = this.groups[name]; if (!g || g.want === (yes ? 1 : 0)) return false; g.want = yes ? 1 : 0; if (quick || this.still) g.here = g.want; this.put(g); this.fresh(); return true; }
put(g, { by = [0, 0, 0], tilt = 0, roll = 0, turn = 0, at = null } = {}) {
const k = g.waits || g.falls ? Math.max(0.0001, grow(g.here)) : 1, foot = at ?? g.foot, c = Math.cos(turn), s = Math.sin(turn), m = this.stage.moving[g.name]; if (!m) return; m.shown = g.here > 0.001;
this.stage.move(g.name, (parts) => { const list = Object.values(this.order(g.name)); list.forEach((i, n) => { const p = g.home.place[n], t = g.home.turn[n], h = g.home.half[n], x = (p[0] - foot[0]) * k, y = (p[1] - foot[1]) * k, z = (p[2] - foot[2]) * k; for (let q = 0; q < 3; q++) parts.half[i * 3 + q] = Math.max(0.0005, h[q] * k);
const w = (a, b, d) => { let X = c * a + s * d, Z = -s * a + c * d, Y = b; [Y, Z] = [Y * Math.cos(tilt) - Z * Math.sin(tilt), Y * Math.sin(tilt) + Z * Math.cos(tilt)]; [X, Y] = [X * Math.cos(roll) - Y * Math.sin(roll), X * Math.sin(roll) + Y * Math.cos(roll)]; return [X, Y, Z]; }, [X, Y, Z] = w(x, y, z);
parts.place.set([foot[0] + X + by[0], foot[1] + Y + by[1], foot[2] + Z + by[2]], i * 3); for (let q = 0; q < 3; q++) { const [a, b, d] = w(t[q], t[3 + q], t[6 + q]); parts.turn[i * 9 + q] = a; parts.turn[i * 9 + 3 + q] = b; parts.turn[i * 9 + 6 + q] = d; } }); });
}
order(name) { this.orders ??= {}; if (!this.orders[name]) { const g = this.groups[name], list = this.info.moving?.[name], { parts } = this.world, of = new Set(list ?? g.coin.parts); this.orders[name] = []; for (const s of list ?? g.coin.parts) for (let i = 0; i < parts.count; i++) if (parts.source[i] === s && !(parts.flags[i] & 2)) this.orders[name].push(i); void of; } return this.orders[name]; }
mood(id, seconds = 0.9) { const to = this.lightFor(id); this.now = id; if (this.still || !this.cam) { this.light = to; this.stage.setLight(to); this.shift = null; return; } this.shift = { from: this.light, to, t: 0, seconds }; }
go(view, seconds = 1.6) { this.view = view; if (this.still || !this.cam || seconds <= 0) { this.flight = null; this.cam = null; return; } this.flight = { from: this.cam, t: 0, seconds }; }
shape(v) {
const ratio = this.canvas.width / Math.max(1, this.canvas.height), fov = v.fov ?? 55, k = lens(v.eye, v.look, fov, ratio), [ax, ay] = v.aside ?? [0, 0], f = [0, 1, 2].map((i) => k.f[i] - k.r[i] * k.wide * ax - k.u[i] * k.tall * ay), s = this.still ? 0 : (v.drift ?? 1), t = this.clock * 0.13, l = Math.hypot(...v.look.map((q, i) => q - v.eye[i])), sway = Math.min(3.4, l * 0.018) * s, eye = v.eye.map((q, i) => q + k.r[i] * Math.sin(t) * sway + k.u[i] * Math.sin(t * 0.7 + 1) * sway * 0.4);
const at = v.eye.map((q, i) => q + f[i] * l); return { eye, look: at, fov, focus: v.focus ?? v.look };
}
begin(from = null) {
const start = from ?? this.info.start; this.player ??= new Player({ bodies: this.solid, land: this.world.land, start, settings: this.settings, marks: this.info.marks }); if (from) this.player.place(from); this.follow = new Follow(this.eyes, this.player.yaw); this.follow.pitch = -0.2; this.walking = true; this.stage.live = true; this.flight = { from: this.cam ?? this.shape(this.view), t: 0, seconds: this.still ? 0.01 : 1.5 };
}
end() { this.walking = false; this.stage.live = false; this.flight = this.still ? null : { from: this.cam, t: 0, seconds: 1.4 }; }
figure(p, yaw, walk = 0.9, stride = 0, air = 0) { let n = 0; const { stage, world: { parts } } = this, list = stage.moving.player.list.slice().sort((a, b) => a - b), fake = { count: 0, add: (c) => { const i = list[n++]; parts.place.set(c.slice(0, 3), i * 3); parts.turn.set(c.slice(3), i * 9); return i; } }; stage.move("player", () => addFigure(fake, p[0], p[1], p[2], yaw, walk, stride, air)); }
step(dt, want = {}) {
const { stage } = this; this.clock += dt;
if (this.shift) { const s = this.shift; s.t = Math.min(1, s.t + dt / s.seconds); const light = between(s.from, s.to, ease(s.t)); light.bySun = s.to.bySun; if (s.from.bySun !== s.to.bySun) { const k = Math.abs(s.t * 2 - 1); light.dir = s.t < 0.5 ? s.from.dir : s.to.dir; light.sun = (s.t < 0.5 ? s.from.sun : s.to.sun).map((v) => v * k); } this.light = light; stage.setLight(light); if (s.t === 1) { this.light = s.to; stage.setLight(s.to); this.shift = null; } }
for (const g of Object.values(this.groups)) if (g.here !== g.want) { g.here = g.want ? Math.min(1, g.here + dt / 0.85) : Math.max(0, g.here - dt / 0.32); this.put(g); if (g.here === g.want) stage.sunMaps = null; else if (g.high > 6) stage.sunMaps = null; }
if (!this.still) for (const tick of this.ticks) tick(this.clock, dt);
if (this.walking) for (const e of this.player.step(dt, want)) this.heard(e);
for (const g of Object.values(this.groups)) if (g.coin) { const m = g.coin, taken = this.player?.taken.has(m); let k = 1, up = Math.sin(this.clock * 2 + m.p[0]) * 0.22, a = this.clock * 2.2 + m.p[2]; if (this.still) { up = 0; a = 0.6; } if (taken) { const t = (this.taken.get(m) ?? 0) + dt; this.taken.set(m, t); if (t > 1.2) { stage.moving[g.name].shown = false; continue; } k = Math.max(0, 1 - t * 2.4); up = t * 9; a += t * 14; } else stage.moving[g.name].shown = true; g.falls = true; g.here = 1; const own = g.home, c = Math.cos(a), s = Math.sin(a), f = m.middle; stage.move(g.name, (parts) => this.order(g.name).forEach((i, n) => { const p = own.place[n], t = own.turn[n], x = (p[0] - f[0]) * k, y = (p[1] - f[1]) * k, z = (p[2] - f[2]) * k; parts.place.set([f[0] + c * x + s * z, f[1] + y + up, f[2] - s * x + c * z], i * 3); for (let q = 0; q < 3; q++) { parts.half[i * 3 + q] = Math.max(0.001, own.half[n][q] * k); parts.turn[i * 9 + q] = c * t[q] + s * t[6 + q]; parts.turn[i * 9 + 3 + q] = t[3 + q]; parts.turn[i * 9 + 6 + q] = -s * t[q] + c * t[6 + q]; } })); }
stage.bursts?.step(dt);
let next = this.walking ? this.follow.step(dt, this.player, want) : this.shape(this.view);
if (this.flight) { const f = this.flight; f.t = Math.min(1, f.t + dt / f.seconds); const k = ease(f.t), from = f.from, far = (v) => { const d = v.look.map((q, i) => q - v.eye[i]), l = Math.hypot(...d) || 1; return d.map((q) => q / l); }; if (from) { const a = far(from), b = far(next), eye = from.eye.map((v, i) => v + (next.eye[i] - v) * k); eye[1] += Math.sin(Math.PI * k) * Math.min(16, Math.hypot(...from.eye.map((v, i) => v - next.eye[i])) * 0.12); next = { eye, look: eye.map((v, i) => v + (a[i] + (b[i] - a[i]) * k) * 10), fov: from.fov + (next.fov - from.fov) * k, focus: next.focus }; } if (f.t === 1) this.flight = null; }
this.cam = next; if (this.walking) { this.figure(this.player.p, this.player.yaw, this.player.walk, this.player.stride, this.player.air); stage.moving.player.shown = this.follow.now > 2.4; } else stage.moving.player.shown = Boolean(this.someone);
}
draw() { this.stage.draw(this.cam, this.clock, { feet: this.walking ? this.player.p : null, fade: this.fade }); }
tune(ms) { const { stage } = this; this.speed += (ms - this.speed) * 0.06; if (++this.frames < 45) return; if (this.speed > 23 && stage.scale > 0.5) { stage.scale = Math.max(0.5, stage.scale * 0.84); this.frames = 0; } else if (this.speed > 27 && !this.plain) { this.plain = true; stage.set = { ...stage.set, mirror: 0, corners: false, grass: [38, 10, stage.set.grass[2]] }; this.frames = 0; } else if (this.speed > 110) this.crawls = true; else if (this.speed < 17.4 && stage.scale < stage.set.scale) { stage.scale = Math.min(stage.set.scale, stage.scale * 1.07); this.frames = 8; } }
fit(most = 1.75) { const box = this.canvas.getBoundingClientRect(), k = Math.min(devicePixelRatio || 1, most), w = Math.max(2, Math.round(box.width * k)), h = Math.max(2, Math.round(box.height * k)); if (this.canvas.width !== w || this.canvas.height !== h) { this.canvas.width = w; this.canvas.height = h; return true; } return false; }
start(want = () => ({})) {
if (this.running) return; this.running = true; let last = performance.now(), due = 0;
const turn = (now) => { if (!this.running) return; requestAnimationFrame(turn); const real = now - last; if (this.crawls && !this.walking && real < 700) return; last = now; const dt = Math.min(0.1, real / 1000 || 0.016); this.step(dt, want()); this.draw(); if (document.visibilityState === "visible" && real < 900) this.tune(real); void due; };
requestAnimationFrame(turn);
}
stop() { this.running = false; }
}
return { Place, cardName, clamp, ease, fetchPacked };
})();
const M__fx_synth_mjs = (() => { "use strict";
const { chance, clamp } = M__fx_numbers_mjs;
const RATE = 44100;
const TAU = Math.PI * 2;
const NAMES = { C: 0, D: 2, E: 4, F: 5, G: 7, A: 9, B: 11 };
function pitch(note) {
if (typeof note === "number") return note;
const [, letter, sign, octave] = /^([A-G])([#b]?)(-?\d)$/.exec(note);
return 440 * 2 ** ((NAMES[letter] + (sign === "#" ? 1 : sign === "b" ? -1 : 0) + (Number(octave) + 1) * 12 - 69) / 12);
}
const over = (value, t) => {
if (typeof value === "number") return value;
let a = value[0];
for (const b of value) { if (t <= b[0]) return b[0] === a[0] ? b[1] : a[1] + ((b[1] - a[1]) * (t - a[0])) / (b[0] - a[0]); a = b; }
return a[1];
};
const corner = (p, d) => (p < d ? ((p /= d), p + p - p * p - 1) : p > 1 - d ? ((p = (p - 1) / d), p * p + p + p + 1) : 0);
const SINE = Float32Array.from({ length: 4098 }, (_, i) => Math.sin((TAU * i) / 4096)); // reading a table is three times faster than Math.sin
const sine = (p) => { const x = p * 4096, i = x | 0; return SINE[i] + (SINE[i + 1] - SINE[i]) * (x - i); };
const WAVES = {
sine,
triangle: (p) => 1 - 4 * Math.abs(p - 0.5),
saw: (p, d) => 2 * p - 1 - corner(p, d),
square: (p, d) => (p < 0.5 ? 1 : -1) + corner(p, d) - corner((p + 0.5) % 1, d),
};
const BODIES = {
bell: [[1, 1, 1], [2, 0.6, 0.8], [2.76, 0.4, 0.55], [5.4, 0.25, 0.35], [8.93, 0.12, 0.2]],
metal: [[1, 0.8, 1], [1.51, 0.9, 0.85], [1.99, 0.6, 0.7], [2.44, 0.7, 0.6], [3.01, 0.4, 0.5], [4.24, 0.35, 0.35], [5.61, 0.2, 0.25]],
coin: [[1, 0.9, 1], [2.32, 0.5, 0.7], [3.83, 0.35, 0.5], [5.2, 0.2, 0.3]],
wood: [[1, 1, 1], [2.57, 0.45, 0.55], [4.16, 0.2, 0.35]],
glass: [[1, 1, 1], [1.83, 0.5, 0.8], [2.71, 0.45, 0.6], [4.4, 0.25, 0.4]],
marimba: [[1, 1, 1], [3.93, 0.28, 0.35], [9.2, 0.08, 0.12]],
stone: [[1, 1, 0.6], [1.41, 0.8, 0.5], [2.09, 0.6, 0.4], [2.93, 0.4, 0.3]],
};
class Track {
constructor(seconds, { seed = 1, stereo = false, loop = false, rate = RATE } = {}) {
this.rate = rate; this.n = Math.round(seconds * rate); this.loop = loop; this.next = chance(seed);
this.left = new Float32Array(this.n); this.right = stereo ? new Float32Array(this.n) : null;
}
put(i, value, pan = 0) {
if (i >= this.n) { if (!this.loop) return; i %= this.n; }
if (!this.right) this.left[i] += value;
else { this.left[i] += value * Math.min(1, 1 - pan); this.right[i] += value * Math.min(1, 1 + pan); }
}
shape(t, { attack = 0.002, hold = 0, fall = 0.2, cut }) {
const rise = t < attack ? t / attack : 1, rest = t - attack - hold;
return rise * (rest > 0 ? Math.exp((-6.9 * rest) / fall) : 1) * (cut ? clamp((cut - t) / 0.01) : 1);
}
length(o) { return Math.round(((o.cut ?? (o.attack ?? 0.002) + (o.hold ?? 0) + (o.fall ?? 0.2)) + 0.002) * this.rate); }
tone(o) {
const start = Math.round((o.at ?? 0) * this.rate), hz = pitch(o.hz), to = o.to === undefined ? hz : pitch(o.to), wave = WAVES[o.wave ?? "sine"];
const e = Object.assign({}, o, o.time ? { fall: Math.max(o.time - (o.attack ?? 0.002) - (o.hold ?? 0), 0.004) } : {}), n = o.bed ? this.n : this.length(e), glide = o.glide ?? o.time ?? e.fall ?? 0.2, vol = o.vol ?? 0.5;
const moves = o.curve || to !== hz || o.shake, bend = o.bend ?? 1, rise = Math.max((o.attack ?? 0.002) * this.rate, 1), flat = rise + (o.hold ?? 0) * this.rate, fade = Math.exp(-6.9 / ((e.fall ?? 0.2) * this.rate)), dim = o.fm ? Math.exp(-6.9 / ((o.fm[2] ?? e.fall ?? 0.2) * this.rate)) : 1;
let p = o.phase ?? 0, q = 0, f = hz, body = 1, depth = o.fm ? o.fm[1] / TAU : 0;
for (let i = 0; i < n; i++) {
const t = i / this.rate;
if (moves && i % 8 === 0) {
f = Array.isArray(o.curve) ? over(o.curve, t) : t >= glide ? to : hz * (to / hz) ** (t / glide) ** bend;
if (o.shake) f *= 1 + o.shake[1] * Math.sin(TAU * o.shake[0] * t) * clamp(t / (o.shake[2] ?? 0.01));
}
let at = (p += f / this.rate);
if (o.fm) { q += (f * o.fm[0]) / this.rate; at += depth * sine(q - Math.floor(q)); depth *= dim; }
let loud = vol;
if (!o.bed) { if (i < rise) loud *= i / rise; else if (i > flat) loud *= body *= fade; if (o.cut) loud *= clamp((o.cut - t) / 0.01); }
if (o.wobble) loud *= 1 - o.wobble[1] * (0.5 + 0.5 * Math.sin(TAU * o.wobble[0] * t));
this.put(start + i, wave(at - Math.floor(at), Math.min(f / this.rate, 0.4)) * loud, o.pan);
}
return this;
}
noise(o) {
const start = Math.round((o.at ?? 0) * this.rate), e = Object.assign({}, o, o.time ? { fall: Math.max(o.time - (o.attack ?? 0.002) - (o.hold ?? 0), 0.004) } : {}), join = o.bed ? Math.round(1.2 * this.rate) : 0;
const n = o.bed ? this.n + join : this.length(e), vol = o.vol ?? 0.5, kind = o.kind ?? "band", q = o.q ?? 1, out = o.bed ? new Float32Array(n) : null;
let low = 0, band = 0, b0 = 0, b1 = 0, b2 = 0, g = 0, a1 = 0;
for (let i = 0; i < n; i++) {
let x = this.next() * 2 - 1;
if (o.pink) { b0 = 0.99765 * b0 + x * 0.099046; b1 = 0.963 * b1 + x * 0.2965164; b2 = 0.57 * b2 + x * 1.0526913; x = (b0 + b1 + b2 + x * 0.1848) * 0.24; }
const t = i / this.rate;
if (i % 32 === 0) { g = Math.tan((Math.PI * clamp(over(o.hz ?? 1000, t), 20, this.rate * 0.45)) / this.rate); a1 = 1 / (1 + g * (g + 1 / q)); }
const v = (band + g * (x - low)) * a1, l = low + g * v; // a filter that stays calm while its corner moves
band = 2 * v - band; low = 2 * l - low;
const y = kind === "low" ? l : kind === "high" ? x - v / q - l : v / Math.sqrt(q) * 1.4;
if (out) out[i] = y; else this.put(start + i, y * this.shape(t, e) * vol * (o.grain ? (this.next() < o.grain ? 1 : 0.12) : 1), o.pan);
}
if (out) for (let i = 0; i < this.n; i++) {
const k = i < join ? i / join : 1, y = k < 1 ? out[i] * Math.sin((k * Math.PI) / 2) + out[this.n + i] * Math.cos((k * Math.PI) / 2) : out[i];
this.put(i, y * vol * (o.swell ? o.swell(i / this.n) : 1), o.pan);
}
return this;
}
strike(o) {
const body = typeof o.body === "string" ? BODIES[o.body] : o.body ?? BODIES.bell, hz = pitch(o.hz), fall = o.fall ?? 0.5, vol = (o.vol ?? 0.5) / Math.sqrt(body.length);
for (const [ratio, strong, rings] of body) if (hz * ratio < this.rate * 0.45) this.tone({ at: o.at, hz: hz * ratio * (1 + (this.next() - 0.5) * (o.loose ?? 0)), fall: fall * rings, attack: o.attack ?? 0.001, vol: vol * strong, pan: o.pan, phase: this.next() * 0.1 });
return this;
}
pluck(o) {
const hz = pitch(o.hz), size = Math.max(2, Math.round(this.rate / hz)), ring = Float32Array.from({ length: size }, () => this.next() * 2 - 1), start = Math.round((o.at ?? 0) * this.rate), fall = o.fall ?? 1, n = Math.round(fall * this.rate), soft = o.soft ?? 0.5, keep = 0.001 ** (1 / (fall * hz));
for (let k = 0; k < 2; k++) for (let i = 0; i < size; i++) ring[i] = (ring[i] + ring[(i + 1) % size]) / 2;
for (let i = 0, at = 0; i < n; i++) { const now = ring[at], next = (at + 1) % size; ring[at] = (now * (1 - soft) + ring[next] * soft) * keep; this.put(start + i, now * (o.vol ?? 0.5) * clamp((n - i) / 400), o.pan); at = next; }
return this;
}
drops({ from = 0, until, count, low = 400, high = 1200, vol = 0.3, fall = 0.07, up = 1.7, wide = 0 }) {
for (let i = 0; i < count; i++) { const hz = low * (high / low) ** this.next(); this.tone({ at: from + (until - from) * this.next(), hz, to: hz * up, time: fall * (0.6 + 0.8 * this.next()), vol: vol * (0.4 + 0.6 * this.next()), pan: (this.next() * 2 - 1) * wide }); }
return this;
}
room({ size = 0.8, wet = 0.2, soft = 0.4 } = {}) {
const lanes = this.right ? [this.left, this.right] : [this.left], turns = this.loop ? 2 : 1;
lanes.forEach((lane, side) => {
const n = lane.length, sum = new Float32Array(n);
for (const ms of [29.7, 37.1, 41.1, 43.7]) {
const d = Math.round(((ms + side * 0.6) / 1000) * this.rate), line = new Float32Array(d), keep = 0.001 ** (ms / 1000 / size);
let last = 0, k = 0; // k goes on from lap to lap, otherwise a loop clicks at its seam
for (let turn = 0; turn < turns; turn++) for (let i = 0; i < n; i++) { const y = line[k]; last = y * (1 - soft) + last * soft; line[k] = lane[i] + last * keep; if (turn === turns - 1) sum[i] += y; k = k + 1 === d ? 0 : k + 1; }
}
for (const ms of [5, 1.7]) { // makes the echo thicker
const d = Math.round((ms / 1000) * this.rate), line = new Float32Array(d), dry = sum.slice();
let k = 0;
for (let turn = 0; turn < turns; turn++) for (let i = 0; i < n; i++) { const y = line[k]; line[k] = dry[i] + y * 0.7; sum[i] = y - line[k] * 0.7; k = k + 1 === d ? 0 : k + 1; }
}
for (let i = 0; i < n; i++) lane[i] = lane[i] * (1 - wet * 0.5) + sum[i] * wet * 0.32;
});
return this;
}
drive(strong = 2) { for (const lane of this.lanes()) for (let i = 0; i < lane.length; i++) lane[i] = Math.tanh(lane[i] * strong); return this; }
dull(hz) {
const g = 1 - Math.exp((-TAU * hz) / this.rate);
for (const lane of this.lanes()) { let a = 0, b = 0; for (let turn = 0; turn < (this.loop ? 2 : 1); turn++) for (let i = 0; i < lane.length; i++) { a += g * (lane[i] - a); b += g * (a - b); if (turn === (this.loop ? 1 : 0)) lane[i] = b; } }
return this;
}
lanes() { return this.right ? [this.left, this.right] : [this.left]; }
done(peak = 0.8) {
const lanes = this.lanes();
if (!this.loop) for (const lane of lanes) { let x0 = 0, y0 = 0; for (let i = 0; i < lane.length; i++) { const x = lane[i]; y0 = x - x0 + 0.9975 * y0; x0 = x; lane[i] = y0; } } // no direct current
let most = 1e-9;
for (const lane of lanes) for (const v of lane) most = Math.max(most, Math.abs(v));
let end = this.n;
if (!this.loop) { while (end > 1000 && lanes.every((lane) => Math.abs(lane[end - 1]) < most * 0.0015)) end--; end = Math.min(end + 200, this.n); }
const cut = lanes.map((lane) => { const out = lane.slice(0, end); for (let i = 0; i < end; i++) out[i] *= (peak / most) * (this.loop ? 1 : Math.min(1, i / 24, (end - 1 - i) / 180)); return out; });
return { rate: this.rate, left: cut[0], right: cut[1] ?? null, loop: this.loop, seconds: end / this.rate };
}
}
function wav({ rate, left, right }) {
const lanes = right ? [left, right] : [left], n = left.length, bytes = new Uint8Array(44 + n * lanes.length * 2), view = new DataView(bytes.buffer);
const word = (at, text) => { for (let i = 0; i < text.length; i++) bytes[at + i] = text.charCodeAt(i); };
word(0, "RIFF"); view.setUint32(4, bytes.length - 8, true); word(8, "WAVEfmt "); view.setUint32(16, 16, true); view.setUint16(20, 1, true); view.setUint16(22, lanes.length, true);
view.setUint32(24, rate, true); view.setUint32(28, rate * lanes.length * 2, true); view.setUint16(32, lanes.length * 2, true); view.setUint16(34, 16, true); word(36, "data"); view.setUint32(40, n * lanes.length * 2, true);
for (let i = 0, at = 44; i < n; i++) for (const lane of lanes) { view.setInt16(at, Math.round(clamp(lane[i], -1, 1) * 32767), true); at += 2; }
return bytes;
}
function measure({ rate, left, right, loop }) {
const n = left.length, mono = right ? left.map((v, i) => (v + right[i]) / 2) : left;
let sum = 0, peak = 0;
for (const v of mono) { sum += v * v; peak = Math.max(peak, Math.abs(v)); }
const c = 1 / (1 + (TAU * 350) / rate); let y1 = 0, x1 = 0, y2 = 0, x2 = 0, left2 = 0;
for (const v of mono) { y1 = c * (y1 + v - x1); x1 = v; const w = c * (y2 + y1 - x2); x2 = y1; y2 = w; left2 += w * w; }
const size = Math.round(rate * 0.01); let heavy = 0, weight = 0, loudest = 0, loudAt = 0;
for (let i = 0; i + size < n; i += size) { let s = 0, c = 0; for (let k = 1; k < size; k++) { s += mono[i + k] ** 2; if (mono[i + k] >= 0 !== mono[i + k - 1] >= 0) c++; } heavy += s * (c / 2 / 0.01); weight += s; if (s > loudest) { loudest = s; loudAt = i / rate; } }
let jump = 1e-9; for (let i = 1; i < n; i++) jump = Math.max(jump, Math.abs(mono[i] - mono[i - 1]));
const seam = loop ? Math.abs(mono[0] - mono[n - 1]) / jump : Math.abs(mono[n - 1]);
return { seconds: Math.round((n / rate) * 1000) / 1000, peak: Math.round(peak * 100) / 100, loud: Math.round(Math.sqrt(sum / n) * 1000) / 1000, phone: Math.round(Math.sqrt(left2 / Math.max(sum, 1e-9)) * 100) / 100, bright: Math.round(heavy / Math.max(weight, 1e-9)), loudest: Math.round(loudAt * 1000) / 1000, seam: Math.round(seam * 1000) / 1000 };
}
return { BODIES, RATE, Track, measure, pitch, wav };
})();
const M__fx_recipes_mjs = (() => { "use strict";
const { Track, pitch } = M__fx_synth_mjs;
const pick = (list, v) => list[v % list.length];
const off = (v, step = 0.06) => 1 + [0, step, -step, step * 1.8, -step * 1.7][v % 5]; // variants differ in pitch, a little
function step(v, { hz, q = 0.8, fall = 0.05, thump = 90, body = 0.5, grain, kind = "band", late = 0.045, air = 0 }) {
const t = new Track(0.32, { seed: 40 + v * 7 }), k = off(v, 0.09);
t.tone({ hz: thump * k, to: thump * 0.55, time: 0.06, vol: body });
t.noise({ hz: hz * k, q, kind, time: fall, vol: 0.6, grain, pink: true });
t.noise({ at: late + v * 0.004, hz: hz * 1.3 * k, q, kind, time: fall * 0.8, vol: 0.42, grain, pink: true });
if (air) t.noise({ at: 0.01, hz: 5200, q: 0.7, time: fall * 1.6, vol: air, grain });
return t.done(0.6);
}
function whoosh(time, low, high, { seed = 5, q = 1.6, peak = 0.7, end = low * 1.2, body = 0, late = 0.45 } = {}) {
const t = new Track(time + 0.05, { seed });
t.noise({ hz: [[0, low], [time * late, high], [time, end]], q, attack: time * late, fall: time * (1 - late) * 1.25, vol: 0.8, pink: true });
if (body) t.tone({ hz: 170, to: 80, time, attack: time * 0.3, vol: body });
return t.done(peak);
}
const bells = (t, notes, { at = 0, gap = 0.09, fall = 0.8, vol = 0.5, body = "bell", pan = 0 } = {}) => (notes.forEach((note, i) => t.strike({ at: at + i * gap, hz: note, fall, vol, body, pan })), t);
const chord = (t, notes, o) => (notes.forEach((note, i) => t.tone(Object.assign({}, o, { hz: note, at: (o.at ?? 0) + i * (o.gap ?? 0) }))), t);
const RECIPES = {
click: (v) => new Track(0.08, { seed: 1 + v }).tone({ hz: 1500, to: 900, time: 0.022, vol: 0.5 }).noise({ hz: 3400, q: 1.2, time: 0.012, vol: 0.5 }).done(0.5),
press: (v) => new Track(0.16, { seed: 2 + v }).tone({ hz: pitch("G4") * off(v, 0.02), to: "C5", time: 0.07, vol: 0.7, wave: "triangle" }).tone({ hz: 180, to: 110, time: 0.05, vol: 0.5 }).noise({ hz: 2400, q: 1, time: 0.01, vol: 0.3 }).done(0.6),
hover: () => new Track(0.05, { seed: 3 }).tone({ hz: "C7", time: 0.03, attack: 0.004, vol: 0.4 }).done(0.18),
toggle: () => new Track(0.16, { seed: 4 }).tone({ hz: "E5", time: 0.05, vol: 0.5, wave: "triangle" }).tone({ at: 0.06, hz: "A5", time: 0.08, vol: 0.5, wave: "triangle" }).done(0.5),
switch: () => new Track(0.1, { seed: 5 }).noise({ hz: 2600, q: 2.5, time: 0.008, vol: 0.8 }).strike({ hz: 620, body: "wood", fall: 0.05, vol: 0.5 }).noise({ at: 0.028, hz: 1900, q: 3, time: 0.01, vol: 0.5 }).done(0.55),
open: () => new Track(0.3, { seed: 6 }).tone({ hz: "C5", to: "G5", time: 0.1, vol: 0.5 }).tone({ at: 0.07, hz: "G5", to: "C6", time: 0.13, vol: 0.5 }).noise({ hz: [[0, 700], [0.2, 2600]], q: 1.2, attack: 0.08, fall: 0.14, vol: 0.14, pink: true }).done(0.5),
close: () => new Track(0.26, { seed: 7 }).tone({ hz: "G5", to: "D5", time: 0.09, vol: 0.5 }).tone({ at: 0.06, hz: "D5", to: "G4", time: 0.12, vol: 0.5 }).done(0.42),
wood: (v) => new Track(0.16, { seed: 8 + v }).strike({ hz: 520 * off(v), body: "wood", fall: 0.11, vol: 0.9 }).noise({ hz: 1800, q: 1, time: 0.012, vol: 0.35 }).done(0.55),
paper: (v) => new Track(0.3, { seed: 11 + v }).noise({ hz: [[0, 2600], [0.1, 5200], [0.24, 3000]], q: 0.7, attack: 0.05, fall: 0.2, vol: 0.6, grain: 0.35 }).noise({ at: 0.03, hz: 900, q: 0.8, attack: 0.03, fall: 0.12, vol: 0.2, pink: true }).done(0.36),
cloth: (v) => new Track(0.34, { seed: 14 + v }).noise({ hz: [[0, 500], [0.13, 1500], [0.3, 600]], q: 0.8, attack: 0.09, fall: 0.22, vol: 0.7, pink: true }).noise({ hz: 3800, q: 0.6, attack: 0.06, fall: 0.12, vol: 0.1, grain: 0.4 }).done(0.4),
whoosh: (v) => whoosh(0.3, 480, 2100, { seed: 17 + v, q: 1.1, peak: 0.42 }),
air: () => new Track(0.34, { seed: 20 }).noise({ hz: [[0, 1200], [0.3, 4200]], q: 0.6, attack: 0.05, fall: 0.26, vol: 0.5 }).tone({ hz: "C5", to: "E5", time: 0.24, attack: 0.05, vol: 0.12 }).done(0.36),
blip: (v) => new Track(0.12, { seed: 21 }).tone({ hz: pick(["E6", "G6", "D6"], v), time: 0.06, vol: 0.4, fm: [2, 1.2, 0.04] }).tone({ at: 0.03, hz: pick(["A6", "C7", "G6"], v), time: 0.07, vol: 0.3 }).done(0.42),
tick: () => new Track(0.05, { seed: 22 }).strike({ hz: 1900, body: "wood", fall: 0.03, vol: 0.7 }).noise({ hz: 4200, q: 1.4, time: 0.006, vol: 0.4 }).done(0.4),
type: (v) => new Track(0.05, { seed: 23 + v }).tone({ hz: 620 * off(v, 0.12), to: 480, time: 0.03, vol: 0.6, wave: "triangle" }).done(0.24),
pop: (v) => new Track(0.12, { seed: 26 }).tone({ hz: 380 * off(v), to: 940 * off(v), time: 0.075, bend: 0.7, vol: 0.8 }).noise({ hz: 2600, q: 1, time: 0.006, vol: 0.2 }).done(0.6),
deny: () => new Track(0.3, { seed: 27 }).tone({ hz: "D#4", time: 0.09, hold: 0.04, vol: 0.4, wave: "square" }).tone({ at: 0.12, hz: "C4", time: 0.15, hold: 0.05, vol: 0.45, wave: "square" }).dull(1500).done(0.45),
notice: () => bells(new Track(0.9, { seed: 28 }), ["G5", "C6"], { gap: 0.11, fall: 0.6, body: "marimba", vol: 0.7 }).room({ size: 0.6, wet: 0.2 }).done(0.5),
beep: () => new Track(0.16, { seed: 29 }).tone({ hz: "G5", hold: 0.07, fall: 0.06, attack: 0.004, vol: 0.5, fm: [1, 0.6, 0.1] }).done(0.5),
go: () => { const t = new Track(0.75, { seed: 30 }); for (const [note, vol] of [["C5", 0.4], ["G5", 0.4], ["C6", 0.5]]) t.tone({ hz: note, attack: 0.006, hold: 0.22, fall: 0.35, vol, wave: "saw", shake: [6, 0.004, 0.2] }); return t.dull(4200).room({ size: 0.7, wet: 0.2 }).done(0.65); },
coin: (v) => { const t = new Track(0.6, { seed: 60 + v }), k = off(v, 0.015); t.strike({ hz: pitch("E6") * k, body: "coin", fall: 0.12, vol: 0.7 }).strike({ at: 0.055, hz: pitch("A6") * k, body: "coin", fall: 0.45, vol: 0.9 }).noise({ hz: 7000, q: 1, time: 0.01, vol: 0.2 }); return t.done(0.6); },
coins: () => { const t = new Track(1.2, { seed: 64 }); for (let i = 0; i < 13; i++) t.strike({ at: 0.02 + 0.8 * (i / 13) ** 1.2 + t.next() * 0.03, hz: pitch(pick(["E6", "A6", "G6", "C7", "D6"], i)) * (1 + (t.next() - 0.5) * 0.02), body: "coin", fall: 0.25, vol: 0.35 + 0.3 * t.next() }); return t.room({ size: 0.4, wet: 0.12 }).done(0.6); },
buy: () => { const t = new Track(0.95, { seed: 65 }); t.noise({ hz: 2600, q: 1.6, time: 0.02, vol: 0.6 }).strike({ hz: 420, body: "wood", fall: 0.07, vol: 0.5 }); t.strike({ at: 0.09, hz: "E6", body: "bell", fall: 0.6, vol: 0.6 }).strike({ at: 0.15, hz: "C7", body: "bell", fall: 0.7, vol: 0.55 }); for (let i = 0; i < 4; i++) t.strike({ at: 0.2 + i * 0.05, hz: 2300 + 700 * t.next(), body: "coin", fall: 0.16, vol: 0.2 }); return t.done(0.6); },
reward: () => { const t = new Track(1.4, { seed: 66 }); bells(t, ["C5", "E5", "G5", "C6"], { gap: 0.07, fall: 0.9, body: "marimba", vol: 0.8 }); bells(t, ["E6", "G6", "C7"], { at: 0.3, gap: 0.05, fall: 0.6, vol: 0.22 }); return t.room({ size: 0.9, wet: 0.25 }).done(0.62); },
"level-up": () => { const t = new Track(1.9, { seed: 67 }); ["C5", "E5", "G5", "C6", "E6"].forEach((note, i) => { t.pluck({ at: i * 0.075, hz: note, fall: 1, vol: 0.6, soft: 0.35 }); t.strike({ at: i * 0.075, hz: note, body: "bell", fall: 0.7, vol: 0.3 }); }); chord(t, ["C4", "G4", "C5", "E5"], { at: 0.36, attack: 0.05, hold: 0.25, fall: 0.9, vol: 0.16, wave: "saw" }); return t.dull(6500).room({ size: 1.1, wet: 0.25 }).done(0.66); },
rare: () => { const t = new Track(3, { seed: 68 }); ["C5", "D5", "E5", "G5", "A5", "C6", "D6", "E6", "G6", "A6", "C7"].forEach((note, i) => t.pluck({ at: 0.03 + i * 0.052, hz: note, fall: 1.4, vol: 0.4, soft: 0.25 })); chord(t, ["C4", "G4", "E5", "A5"], { at: 0.5, attack: 0.35, hold: 0.5, fall: 1.4, vol: 0.16, wave: "triangle", shake: [5, 0.004, 0.6] }); for (let i = 0; i < 12; i++) t.strike({ at: 0.6 + 1.5 * t.next(), hz: pitch(pick(["C7", "E7", "G7", "A7", "D7"], i)), body: "glass", fall: 0.5, vol: 0.12 }); return t.room({ size: 1.8, wet: 0.35 }).done(0.66); },
chest: () => { const t = new Track(1.7, { seed: 69 }); for (let i = 0; i < 9; i++) t.strike({ at: 0.02 + i * 0.034 + t.next() * 0.012, hz: 240 + i * 22, body: "wood", fall: 0.035, vol: 0.3 }); t.strike({ at: 0.36, hz: 150, body: "wood", fall: 0.16, vol: 0.9 }).noise({ at: 0.36, hz: 700, q: 0.8, time: 0.06, vol: 0.5, pink: true }); bells(t, ["G5", "C6", "E6", "G6"], { at: 0.44, gap: 0.06, fall: 0.8, vol: 0.32 }); return t.room({ size: 0.9, wet: 0.2 }).done(0.64); },
crack: (v) => { const t = new Track(0.5, { seed: 70 + v }); for (const [at, vol] of [[0, 0.7], [0.06, 0.4], [0.13, 0.9], [0.17, 0.5]]) { t.noise({ at, hz: 3000 + 1800 * t.next(), q: 1.4, time: 0.018, vol }); t.strike({ at, hz: 900 + 500 * t.next(), body: "wood", fall: 0.035, vol: vol * 0.7 }); } t.tone({ at: 0.17, hz: 300, to: 760, time: 0.09, vol: 0.4 }); return t.done(0.6); },
win: () => { const t = new Track(3.2, { seed: 73, stereo: false }), horn = (at, note, long, vol = 0.2) => { for (const k of [0.997, 1.003]) t.tone({ at, hz: pitch(note) * k, attack: 0.02, hold: long, fall: 0.35, vol, wave: "saw", shake: [5.5, 0.004, 0.3] }); };
for (const [at, notes, long] of [[0, ["C4", "G4", "E5"], 0.1], [0.17, ["C4", "G4", "E5"], 0.05], [0.28, ["C4", "G4", "E5"], 0.05], [0.4, ["D4", "A4", "G5"], 0.22], [0.78, ["E4", "C5", "G5"], 0.1], [0.96, ["C4", "G4", "C5", "E5", "C6"], 0.9]]) notes.forEach((note) => horn(at, note, long));
t.dull(3600); bells(t, ["C6", "E6", "G6", "C7"], { at: 0.96, gap: 0.06, fall: 1.2, vol: 0.25 }); t.tone({ at: 0.96, hz: 98, to: 62, time: 0.4, vol: 0.5 }); return t.room({ size: 1.5, wet: 0.28 }).done(0.68); },
lose: () => { const t = new Track(2, { seed: 74 }); [["E4", 0], ["D4", 0.26], ["C4", 0.52]].forEach(([note, at], i) => t.tone({ at, hz: note, to: i === 2 ? "A3" : note, glide: 0.5, attack: 0.02, hold: 0.14 + i * 0.12, fall: 0.4 + i * 0.3, vol: 0.5, wave: "triangle", shake: [5, 0.008, 0.3] })); return t.dull(1400).room({ size: 1, wet: 0.25 }).done(0.52); },
checkpoint: () => bells(new Track(1.5, { seed: 75 }), ["C5", "G5", "E6"], { gap: 0.1, fall: 1.1, vol: 0.6 }).room({ size: 1, wet: 0.22 }).done(0.6),
star: (v) => bells(new Track(0.8, { seed: 76 }), [pick(["C6", "E6", "G6"], v), pick(["G6", "C7", "E7"], v)], { gap: 0.06, fall: 0.6, vol: 0.5 }).done(0.58),
jump: (v) => new Track(0.24, { seed: 90 }).tone({ hz: 250 * off(v), to: 560 * off(v), time: 0.15, bend: 0.8, vol: 0.7, wave: "triangle" }).noise({ hz: 1100, q: 0.8, attack: 0.02, fall: 0.09, vol: 0.18, pink: true }).done(0.5),
land: (v) => new Track(0.26, { seed: 91 + v }).tone({ hz: 150 * off(v), to: 52, time: 0.13, vol: 0.8 }).noise({ hz: [[0, 1900], [0.09, 600]], q: 0.7, time: 0.1, vol: 0.9, pink: true }).drive(1.5).done(0.65),
dash: (v) => whoosh(0.32, 420, 2600, { seed: 95 + v, q: 1.4, peak: 0.6, body: 0.3, late: 0.3 }),
bump: (v) => new Track(0.24, { seed: 98 + v }).tone({ hz: 190 * off(v), to: 80, time: 0.11, vol: 0.7 }).strike({ hz: 330, body: "wood", fall: 0.1, vol: 0.9 }).noise({ hz: 1300, q: 0.7, time: 0.05, vol: 0.7, pink: true }).done(0.62),
bounce: (v) => new Track(0.55, { seed: 101 }).tone({ curve: [[0, 190], [0.09, 430], [0.2, 300], [0.5, 340]], hz: 300, time: 0.45, vol: 0.7, wave: "triangle", shake: [17 + v, 0.07, 0.02] }).tone({ hz: 95, to: 60, time: 0.09, vol: 0.5 }).done(0.6),
splash: (v) => { const t = new Track(0.95, { seed: 102 + v }); t.noise({ hz: [[0, 3800], [0.12, 1900], [0.7, 700]], q: 0.6, attack: 0.006, fall: 0.6, vol: 0.8, pink: true }).tone({ hz: 150, to: 60, time: 0.14, vol: 0.5 }).drops({ from: 0.1, until: 0.7, count: 16, low: 500, high: 1900, vol: 0.18 }); return t.done(0.65); },
"step-plain": (v) => step(v, { hz: 1500, q: 1, fall: 0.034, thump: 150, body: 0.3 }),
"step-stone": (v) => step(v, { hz: 2300, q: 1.3, fall: 0.03, thump: 140, body: 0.16 }),
"step-wood": (v) => { const t = new Track(0.26, { seed: 150 + v }), k = off(v, 0.08); return t.strike({ hz: 210 * k, body: "wood", fall: 0.09, vol: 0.9 }).strike({ at: 0.05, hz: 280 * k, body: "wood", fall: 0.06, vol: 0.5 }).noise({ hz: 1400, q: 0.9, time: 0.02, vol: 0.3, pink: true }).done(0.6); },
"step-grass": (v) => step(v, { hz: 2600, q: 0.6, fall: 0.085, thump: 80, body: 0.25, grain: 0.5, air: 0.16 }),
"step-sand": (v) => step(v, { hz: 1900, q: 0.6, fall: 0.1, thump: 70, body: 0.2, grain: 0.7, air: 0.1 }),
"step-snow": (v) => { const t = new Track(0.34, { seed: 160 + v }); for (let i = 0; i < 9; i++) t.noise({ at: i * 0.014 + t.next() * 0.006, hz: 900 + 1500 * t.next(), q: 2.2, time: 0.022, vol: 0.5 * (1 - i / 11) }); return t.tone({ hz: 85, to: 50, time: 0.07, vol: 0.4 }).done(0.55); },
"step-metal": (v) => { const t = new Track(0.4, { seed: 170 + v }); return t.strike({ hz: 410 * off(v, 0.07), body: "metal", fall: 0.2, vol: 0.6 }).strike({ at: 0.05, hz: 520 * off(v, 0.07), body: "metal", fall: 0.13, vol: 0.35 }).noise({ hz: 3000, q: 1, time: 0.012, vol: 0.4 }).done(0.5); },
"step-water": (v) => { const t = new Track(0.4, { seed: 180 + v }); return t.noise({ hz: [[0, 1700], [0.2, 700]], q: 0.7, attack: 0.012, fall: 0.17, vol: 0.7, pink: true }).drops({ from: 0.03, until: 0.2, count: 6, low: 450, high: 1300, vol: 0.2 }).done(0.55); },
swing: (v) => whoosh(0.24, 700, 3300, { seed: 200 + v, q: 2.4, peak: 0.6 }),
hit: (v) => new Track(0.24, { seed: 205 + v }).tone({ hz: 210 * off(v), to: 62, time: 0.12, vol: 1 }).noise({ hz: [[0, 3200], [0.07, 900]], q: 0.7, time: 0.07, vol: 0.9, pink: true }).noise({ hz: 5200, q: 1, time: 0.008, vol: 0.5 }).drive(1.7).done(0.72),
hurt: (v) => new Track(0.32, { seed: 210 + v }).tone({ hz: 330 * off(v), to: 170, time: 0.2, vol: 0.6, wave: "triangle", shake: [28, 0.05] }).tone({ hz: 140, to: 60, time: 0.12, vol: 0.8 }).noise({ hz: 1200, q: 0.8, time: 0.05, vol: 0.4 }).done(0.6),
crit: () => new Track(0.6, { seed: 214 }).tone({ hz: 240, to: 55, time: 0.16, vol: 1 }).noise({ hz: 3600, q: 0.7, time: 0.08, vol: 0.9 }).drive(1.8).strike({ at: 0.02, hz: "E6", body: "bell", fall: 0.45, vol: 0.4 }).strike({ at: 0.05, hz: "C7", body: "bell", fall: 0.45, vol: 0.3 }).done(0.74),
block: (v) => new Track(0.8, { seed: 215 + v }).strike({ hz: 640 * off(v, 0.04), body: "metal", fall: 0.55, vol: 1 }).noise({ hz: 4400, q: 0.9, time: 0.014, vol: 0.8 }).tone({ hz: 180, to: 90, time: 0.05, vol: 0.4 }).room({ size: 0.5, wet: 0.15 }).done(0.66),
slam: (v) => { const t = new Track(1.3, { seed: 220 + v }); t.tone({ hz: 110, to: 36, time: 0.55, vol: 0.9 }).tone({ hz: 300, to: 120, time: 0.16, vol: 0.5 }).noise({ hz: [[0, 3200], [0.4, 420]], q: 0.7, kind: "low", time: 0.7, vol: 1.2, pink: true }).noise({ hz: 2600, q: 0.8, time: 0.03, vol: 0.6 }).drive(2.2); for (let i = 0; i < 12; i++) t.strike({ at: 0.16 + 0.7 * t.next(), hz: 500 + 900 * t.next(), body: "stone", fall: 0.05, vol: 0.12 }); return t.done(0.8); },
explosion: (v) => { const t = new Track(2.4, { seed: 225 + v }); t.noise({ hz: [[0, 7000], [0.08, 2600], [0.5, 700], [2, 160]], q: 0.7, kind: "low", attack: 0.003, hold: 0.04, fall: 1.9, vol: 1.3, pink: true }).tone({ hz: 88, to: 30, time: 0.8, vol: 1 }).drive(2.6); for (let i = 0; i < 16; i++) t.noise({ at: 0.3 + 1.4 * t.next(), hz: 1500 + 2500 * t.next(), q: 1.5, time: 0.03, vol: 0.12 * t.next() }); return t.room({ size: 1.3, wet: 0.25, soft: 0.6 }).done(0.85); },
cannon: (v) => { const t = new Track(1.1, { seed: 230 + v }); t.noise({ hz: [[0, 5200], [0.05, 1300], [0.6, 220]], q: 0.7, kind: "low", time: 0.7, vol: 1.2, pink: true }).tone({ hz: 130 * off(v), to: 40, time: 0.35, vol: 1 }).drive(2.2); return t.room({ size: 0.8, wet: 0.2, soft: 0.6 }).done(0.75); },
shot: (v) => new Track(0.32, { seed: 235 + v }).noise({ hz: [[0, 6200], [0.03, 2400], [0.15, 700]], q: 0.6, time: 0.15, vol: 1, pink: true }).tone({ hz: 900 * off(v), to: 120, time: 0.07, vol: 0.7, wave: "saw" }).drive(1.8).done(0.66),
laser: () => { const t = new Track(1, { seed: 240 }); for (const k of [1, 1.006, 0.5]) t.tone({ hz: 440 * k, to: 392 * k, glide: 0.9, attack: 0.02, hold: 0.5, fall: 0.35, vol: 0.4, wave: "saw", shake: [31, 0.012] }); return t.noise({ hz: 3400, q: 1, attack: 0.02, hold: 0.45, fall: 0.3, vol: 0.18 }).dull(5200).done(0.5); },
zap: (v) => { const t = new Track(0.8, { seed: 242 + v }); t.noise({ hz: 5200, q: 0.6, time: 0.03, vol: 1.1 }); for (let i = 0; i < 26; i++) t.noise({ at: 0.02 + 0.5 * (i / 26) + 0.012 * t.next(), hz: 1600 + 4200 * t.next(), q: 1.2, time: 0.01 + 0.014 * t.next(), vol: (1 - i / 30) * (0.3 + 0.7 * t.next()) }); return t.tone({ hz: 110, hold: 0.25, fall: 0.25, vol: 0.35, wave: "saw", shake: [60, 0.2] }).tone({ hz: 90, to: 40, time: 0.25, vol: 0.6 }).done(0.7); },
ice: (v) => { const t = new Track(1.1, { seed: 246 + v }); t.noise({ hz: 4600, q: 1.1, time: 0.05, vol: 0.7 }).strike({ hz: 1100, body: "glass", fall: 0.3, vol: 0.5 }); for (let i = 0; i < 14; i++) t.strike({ at: 0.02 + 0.5 * t.next() ** 1.5, hz: 1900 + 3300 * t.next(), body: "glass", fall: 0.22, vol: 0.26 * t.next() + 0.06 }); return t.room({ size: 0.9, wet: 0.24, soft: 0.2 }).done(0.6); },
"fire-cast": (v) => { const t = new Track(0.7, { seed: 250 + v }); return t.noise({ hz: [[0, 500], [0.14, 2200], [0.6, 500]], q: 0.7, attack: 0.09, fall: 0.5, vol: 0.9, pink: true }).tone({ hz: 95, to: 60, time: 0.4, attack: 0.05, vol: 0.5 }).noise({ hz: 3200, q: 0.8, attack: 0.05, fall: 0.35, vol: 0.2, grain: 0.15 }).done(0.6); },
"fire-hit": (v) => { const t = new Track(1, { seed: 253 + v }); t.noise({ hz: [[0, 4200], [0.08, 1500], [0.8, 300]], q: 0.7, kind: "low", time: 0.8, vol: 1.1, pink: true }).tone({ hz: 105, to: 38, time: 0.32, vol: 0.9 }).drive(1.9); return t.noise({ at: 0.1, hz: 3600, q: 0.8, time: 0.6, vol: 0.25, grain: 0.06 }).done(0.7); },
heal: () => { const t = new Track(1.6, { seed: 256 }); chord(t, ["C5", "E5", "G5", "C6"], { gap: 0.07, attack: 0.05, hold: 0.12, fall: 0.8, vol: 0.3 }); bells(t, ["G6", "C7", "E7"], { at: 0.16, gap: 0.09, fall: 0.6, vol: 0.14, body: "glass" }); return t.room({ size: 1.1, wet: 0.3 }).done(0.55); },
revive: () => { const t = new Track(2.1, { seed: 257 }); chord(t, ["C4", "G4", "C5", "E5"], { gap: 0.05, attack: 0.4, hold: 0.25, fall: 1, vol: 0.2, wave: "saw" }); t.dull(2600); bells(t, ["C5", "G5", "C6", "E6", "G6"], { at: 0.35, gap: 0.07, fall: 1, vol: 0.34 }); return t.room({ size: 1.4, wet: 0.3 }).done(0.62); },
shield: () => { const t = new Track(1.1, { seed: 258 }); for (const [hz, vol] of [[196, 0.5], [294, 0.35], [392.8, 0.25]]) t.tone({ hz: hz * 0.7, to: hz, glide: 0.22, attack: 0.05, hold: 0.25, fall: 0.6, vol, wave: "triangle", shake: [7, 0.01] }); return t.noise({ hz: [[0, 700], [0.25, 3000]], q: 1.4, attack: 0.12, fall: 0.35, vol: 0.2 }).room({ size: 0.8, wet: 0.2 }).done(0.55); },
charge: () => { const t = new Track(1.4, { seed: 259 }); for (const k of [1, 1.007, 2]) t.tone({ hz: 98 * k, to: 392 * k, glide: 1.2, bend: 1.4, attack: 0.25, hold: 0.95, fall: 0.12, vol: k === 2 ? 0.14 : 0.3, wave: "saw", wobble: [14, 0.35] }); return t.noise({ hz: [[0, 400], [1.2, 3600]], q: 1.6, attack: 0.9, hold: 0.3, fall: 0.12, vol: 0.3, pink: true }).dull(4000).done(0.55); },
blink: (v) => new Track(0.4, { seed: 260 + v }).noise({ hz: [[0, 900], [0.14, 3800], [0.3, 1500]], q: 1.8, attack: 0.12, fall: 0.18, vol: 0.6 }).tone({ hz: 1500 * off(v), to: 420, time: 0.2, vol: 0.35, fm: [1.5, 1.4, 0.2] }).done(0.5),
teleport: () => { const t = new Track(1.3, { seed: 263 }); t.tone({ hz: 220, to: 1320, glide: 0.5, bend: 1.5, attack: 0.2, hold: 0.28, fall: 0.16, vol: 0.35, fm: [2.01, 1.6, 0.8] }).noise({ hz: [[0, 500], [0.5, 4200], [0.9, 1600]], q: 1.4, attack: 0.4, fall: 0.4, vol: 0.4 }); bells(t, ["C6", "G6", "C7"], { at: 0.5, gap: 0.045, fall: 0.6, vol: 0.2, body: "glass" }); return t.room({ size: 1, wet: 0.28 }).done(0.55); },
poof: (v) => new Track(0.4, { seed: 264 + v }).noise({ hz: [[0, 2100], [0.3, 420]], q: 0.6, attack: 0.012, fall: 0.3, vol: 0.9, pink: true }).tone({ hz: 260 * off(v), to: 110, time: 0.1, vol: 0.5 }).done(0.55),
warn: () => { const t = new Track(0.75, { seed: 267 }); for (const at of [0, 0.2, 0.4]) t.tone({ at, hz: "A5", to: "E5", glide: 0.12, attack: 0.004, hold: 0.06, fall: 0.09, vol: 0.5, wave: "square" }); return t.dull(3200).done(0.5); },
bubble: (v) => new Track(0.7, { seed: 268 + v }).drops({ from: 0, until: 0.55, count: 9, low: 180, high: 520, vol: 0.5, fall: 0.09, up: 1.9 }).done(0.5),
boom: () => { const t = new Track(1.6, { seed: 271 }); return t.tone({ hz: 74, to: 36, time: 1, vol: 1 }).tone({ hz: 260, to: 110, time: 0.4, vol: 0.5 }).noise({ hz: [[0, 1900], [0.3, 500]], q: 0.7, kind: "low", time: 0.6, vol: 0.9, pink: true }).drive(2.4).room({ size: 1.8, wet: 0.35, soft: 0.7 }).done(0.75); },
bite: () => { const t = new Track(0.75, { seed: 300 }); t.tone({ hz: 320, to: 130, time: 0.07, vol: 0.8 }).noise({ hz: 1500, q: 0.7, attack: 0.01, fall: 0.16, vol: 0.5, pink: true }).drops({ from: 0.05, until: 0.24, count: 5, low: 350, high: 900, vol: 0.3 }); for (let i = 0; i < 6; i++) t.strike({ at: 0.28 + i * 0.05, hz: 2600, body: "metal", fall: 0.025, vol: 0.35 }); return t.done(0.6); },
reel: () => { const t = new Track(0.6, { seed: 301, loop: true }); for (let i = 0; i < 12; i++) t.strike({ at: i * 0.05, hz: 2300 + (i % 2) * 260, body: "metal", fall: 0.028, vol: 0.5 }).noise({ at: i * 0.05, hz: 3600, q: 1.5, time: 0.006, vol: 0.4 }); return t.done(0.4); },
pour: () => { const t = new Track(2.4, { seed: 302, loop: true }); return t.noise({ bed: true, hz: 1500, q: 0.7, vol: 0.4, pink: true }).noise({ bed: true, hz: 4200, q: 0.6, vol: 0.1 }).drops({ from: 0, until: 2.4, count: 70, low: 420, high: 1500, vol: 0.2, fall: 0.05 }).done(0.42); },
grow: (v) => { const t = new Track(0.75, { seed: 303 + v }); [0, 0.11, 0.22, 0.33].forEach((at, i) => t.tone({ at, hz: 260 * 1.26 ** i, to: 330 * 1.26 ** i, time: 0.1, vol: 0.45, wave: "triangle" })); return t.noise({ hz: 2600, q: 0.6, attack: 0.1, fall: 0.35, vol: 0.14, grain: 0.4 }).tone({ at: 0.45, hz: 520, to: 1040, time: 0.08, vol: 0.6 }).done(0.55); },
harvest: (v) => { const t = new Track(0.5, { seed: 306 + v }); return t.noise({ hz: 2700, q: 1.6, time: 0.014, vol: 0.8 }).strike({ hz: 520 * off(v), body: "wood", fall: 0.05, vol: 0.6 }).noise({ at: 0.02, hz: 3400, q: 0.6, attack: 0.02, fall: 0.18, vol: 0.4, grain: 0.4 }).tone({ at: 0.05, hz: pick(["E5", "G5", "D5"], v), to: pick(["A5", "C6", "G5"], v), time: 0.11, vol: 0.5 }).done(0.6); },
dig: (v) => { const t = new Track(0.45, { seed: 310 + v }); return t.noise({ hz: [[0, 1700], [0.14, 900]], q: 0.7, attack: 0.02, fall: 0.17, vol: 0.8, grain: 0.75, pink: true }).tone({ at: 0.1, hz: 130 * off(v), to: 60, time: 0.1, vol: 0.7 }).noise({ at: 0.17, hz: 1100, q: 0.6, time: 0.16, vol: 0.35, grain: 0.3 }).done(0.6); },
chop: (v) => new Track(0.34, { seed: 314 + v }).strike({ hz: 330 * off(v), body: "wood", fall: 0.12, vol: 1 }).strike({ hz: 760 * off(v), body: "wood", fall: 0.05, vol: 0.5 }).noise({ hz: 2600, q: 0.9, time: 0.022, vol: 0.7 }).tone({ hz: 140, to: 80, time: 0.06, vol: 0.5 }).done(0.68),
mine: (v) => new Track(0.5, { seed: 318 + v }).strike({ hz: 1750 * off(v, 0.04), body: "metal", fall: 0.2, vol: 0.5 }).strike({ hz: 480 * off(v), body: "stone", fall: 0.09, vol: 0.9 }).noise({ hz: 3400, q: 0.9, time: 0.016, vol: 0.7 }).done(0.64),
break: (v) => { const t = new Track(1, { seed: 322 + v }); t.noise({ hz: [[0, 2600], [0.1, 900]], q: 0.7, time: 0.12, vol: 0.9, pink: true }).tone({ hz: 150, to: 55, time: 0.16, vol: 0.7 }); for (let i = 0; i < 20; i++) { const at = 0.03 + 0.7 * t.next() ** 1.7; t.strike({ at, hz: 350 + 1100 * t.next(), body: "stone", fall: 0.06, vol: 0.34 * (1 - at) }); t.noise({ at, hz: 1400 + 2200 * t.next(), q: 1, time: 0.02, vol: 0.25 * (1 - at) }); } return t.done(0.68); },
build: (v) => { const t = new Track(0.75, { seed: 326 + v }); [0, 0.13, 0.26].forEach((at, i) => t.strike({ at, hz: 380 * (1 + i * 0.12), body: "wood", fall: 0.08, vol: 0.8 }).noise({ at, hz: 2400, q: 1, time: 0.012, vol: 0.45 })); return t.tone({ at: 0.4, hz: "C5", to: "G5", time: 0.1, vol: 0.5 }).strike({ at: 0.43, hz: "C6", body: "bell", fall: 0.3, vol: 0.25 }).done(0.6); },
door: () => { const t = new Track(0.75, { seed: 329 }); return t.noise({ hz: [[0, 500], [0.35, 900], [0.5, 600]], q: 1.2, attack: 0.08, hold: 0.3, fall: 0.1, vol: 0.5, pink: true }).tone({ hz: 70, to: 90, glide: 0.4, attack: 0.05, hold: 0.32, fall: 0.08, vol: 0.4, wave: "saw" }).dull(1800).strike({ at: 0.47, hz: 140, body: "wood", fall: 0.13, vol: 0.9 }).done(0.6); },
fire: () => { const t = new Track(4, { seed: 340, loop: true }); t.noise({ bed: true, hz: 260, q: 0.6, kind: "low", vol: 0.8, pink: true, swell: (x) => 0.75 + 0.25 * Math.sin(2 * Math.PI * 3 * x) }).noise({ bed: true, hz: 1200, q: 0.6, vol: 0.12, pink: true }); for (let i = 0; i < 46; i++) t.noise({ at: 4 * t.next(), hz: 1800 + 3800 * t.next(), q: 1.6, time: 0.006 + 0.012 * t.next(), vol: 0.7 * t.next() ** 2 }); return t.done(0.5); },
lava: () => { const t = new Track(5, { seed: 341, loop: true }); return t.noise({ bed: true, hz: 170, q: 0.7, kind: "low", vol: 0.9, pink: true, swell: (x) => 0.7 + 0.3 * Math.sin(2 * Math.PI * 2 * x) }).drops({ from: 0, until: 5, count: 26, low: 110, high: 330, vol: 0.5, fall: 0.17, up: 1.9 }).noise({ bed: true, hz: 620, q: 0.6, vol: 0.4, pink: true, swell: (x) => 0.5 + 0.5 * Math.sin(2 * Math.PI * 3 * x) }).done(0.5); },
portal: () => { const t = new Track(6, { seed: 342, loop: true }); for (const [n, vol, beats] of [[882, 0.24, 2], [888, 0.24, 2], [1764, 0.18, 3], [2646, 0.12, 4], [3528, 0.07, 5]]) t.tone({ hz: n / 6, bed: true, vol, wave: "triangle", wobble: [beats / 6, 0.5] }); return t.noise({ bed: true, hz: 1300, q: 2, vol: 0.16, pink: true, swell: (x) => 0.5 + 0.5 * Math.sin(2 * Math.PI * 2 * x) }).done(0.42); },
hum: () => { const t = new Track(3, { seed: 343, loop: true }); for (const [n, vol] of [[180, 0.3], [360, 0.3], [720, 0.2], [1083, 0.14], [1440, 0.06]]) t.tone({ hz: n / 3, bed: true, vol, wobble: [2 / 3, 0.25] }); return t.noise({ bed: true, hz: 420, q: 0.8, vol: 0.12, pink: true }).done(0.38); },
engine: () => { const t = new Track(1.5, { seed: 344, loop: true }); for (let i = 0; i < 42; i++) t.tone({ at: i / 28, hz: 84 + (i % 3) * 5, to: 52, time: 0.05, vol: 0.8 }).noise({ at: i / 28, hz: 900 + (i % 2) * 260, q: 0.7, time: 0.026, vol: 0.9, pink: true }); return t.drive(1.8).dull(2800).done(0.5); },
boost: () => { const t = new Track(2, { seed: 345, loop: true }); return t.noise({ bed: true, hz: 700, q: 0.5, vol: 0.8, pink: true }).noise({ bed: true, hz: 130, q: 0.8, kind: "low", vol: 0.7, pink: true }).noise({ bed: true, hz: 3200, q: 0.6, vol: 0.12 }).done(0.5); },
rain: () => { const t = new Track(8, { seed: 346, stereo: true, loop: true }); for (const pan of [-0.6, 0.6]) t.noise({ bed: true, hz: 5200, q: 0.5, vol: 0.22, pan }).noise({ bed: true, hz: 1500, q: 0.5, vol: 0.25, pink: true, pan }); return t.drops({ from: 0, until: 8, count: 220, low: 900, high: 3200, vol: 0.07, fall: 0.018, up: 1.2, wide: 0.9 }).done(0.4); },
wind: () => { const t = new Track(12, { seed: 347, stereo: true, loop: true }); [[-0.7, 420, 1, 0], [0.7, 520, 2, 1], [0, 240, 1, 2.2]].forEach(([pan, hz, turns, late]) => t.noise({ bed: true, hz, q: 1.3, vol: 0.5, pink: true, pan, swell: (x) => 0.35 + 0.65 * (0.5 + 0.5 * Math.sin(2 * Math.PI * turns * x + late)) ** 2 })); return t.done(0.42); },
};
const LONG = 24;
const birds = (t, count, { low = 2300, high = 4200, vol = 0.1 } = {}) => {
for (let i = 0; i < count; i++) {
const at = LONG * ((i + 0.15 + 0.7 * t.next()) / count), hz = low * (high / low) ** t.next(), pan = (t.next() * 2 - 1) * 0.85, notes = 2 + Math.floor(t.next() * 4), kind = t.next(), loud = vol * (0.35 + 0.65 * t.next());
for (let k = 0; k < notes; k++) t.tone({ at: at + k * (0.1 + 0.05 * kind), curve: kind < 0.5 ? [[0, hz], [0.03, hz * 1.22], [0.08, hz * 0.94]] : [[0, hz * 1.15], [0.08, hz * 0.88]], hz, attack: 0.012, fall: 0.075, vol: loud * (1 - k * 0.12), pan });
}
return t;
};
const HALF = 22050; // soft long things need no high tones: half the work, half the file
const place = (seed, fill, peak = 0.34) => () => { const t = new Track(LONG, { seed, stereo: true, loop: true, rate: HALF }); fill(t); return t.done(peak); };
const breeze = (t, hz, vol, turns = 2) => { for (const pan of [-0.7, 0.7]) t.noise({ bed: true, hz: hz * (1 + pan * 0.12), q: 0.7, vol, pink: true, pan, swell: (x) => 0.45 + 0.55 * (0.5 + 0.5 * Math.sin(2 * Math.PI * turns * x + pan * 2)) }); return t; };
Object.assign(RECIPES, {
"place-sunny": place(400, (t) => birds(breeze(t, 700, 0.22), 13, { low: 2400, high: 4400, vol: 0.13 })),
"place-island": place(401, (t) => { for (const [pan, late] of [[-0.6, 0], [0.6, 0.8]]) { t.noise({ bed: true, hz: 620, q: 0.5, vol: 0.62, pink: true, pan, swell: (x) => 0.12 + 0.88 * (0.5 + 0.5 * Math.sin(2 * Math.PI * 3 * x - late)) ** 3 }); t.noise({ bed: true, hz: 3400, q: 0.5, vol: 0.1, pan, swell: (x) => (0.5 + 0.5 * Math.sin(2 * Math.PI * 3 * x - late - 0.6)) ** 5 }); } birds(t, 3, { low: 1500, high: 2100, vol: 0.05 }); }),
"place-hearth": place(402, (t) => { breeze(t, 520, 0.2); birds(t, 7, { low: 1900, high: 3300, vol: 0.08 }); for (const [at, note] of [[3.1, "G4"], [3.6, "C5"], [15.2, "E5"], [15.6, "D5"], [16.3, "G4"]]) t.strike({ at, hz: note, body: "marimba", fall: 1.6, vol: 0.05, pan: 0.5 }); for (const at of [8.2, 8.75, 9.3, 20.1, 20.7]) t.strike({ at, hz: 900, body: "metal", fall: 0.25, vol: 0.035, pan: -0.7 }); }),
"place-lantern": place(403, (t) => { breeze(t, 300, 0.3, 1); for (const [hz, pan, rate] of [[4300, -0.6, 1.5], [4650, 0.7, 2]]) for (let at = 0.1; at < LONG - 0.3; at += 1 / rate) for (let k = 0; k < 3; k++) t.tone({ at: at + k * 0.045, hz, attack: 0.01, fall: 0.03, vol: 0.05 * (0.6 + 0.4 * Math.sin((2 * Math.PI * at) / 12)), pan }); for (const at of [6, 6.7, 18.4]) t.tone({ at, hz: 392, to: 370, attack: 0.08, hold: at === 6.7 ? 0.35 : 0.14, fall: 0.25, vol: 0.09, pan: 0.4 }); t.room({ size: 1.6, wet: 0.2, soft: 0.6 }); }),
"place-neon": place(404, (t) => { t.noise({ bed: true, hz: 150, q: 0.6, kind: "low", vol: 0.45, pink: true }); breeze(t, 760, 0.2, 3); for (const [n, vol] of [[1440, 0.05], [2880, 0.03]]) t.tone({ hz: n / LONG, bed: true, vol, pan: 0.6 }); for (const [at, pan] of [[4, -1], [11.5, 1], [19, -0.6]]) t.noise({ at, hz: [[0, 300], [1.4, 760], [3, 260]], q: 0.8, attack: 1.4, fall: 2.6, vol: 0.3, pink: true, pan }); t.drops({ from: 0, until: LONG, count: 30, low: 1100, high: 2600, vol: 0.05, fall: 0.03, up: 1.2, wide: 0.9 }); }),
"place-orbit": place(405, (t) => { for (const [n, vol, beats, pan] of [[1560, 0.2, 2, -0.3], [3120, 0.16, 3, 0.3], [4704, 0.14, 2, 0.5], [7872, 0.1, 5, -0.5], [9408, 0.07, 3, 0.4], [12528, 0.04, 4, -0.7]]) t.tone({ hz: n / LONG, bed: true, vol, wobble: [beats / LONG, 0.5], pan }); breeze(t, 480, 0.2, 1); for (const [at, note, pan] of [[5, "C6", 0.8], [5.16, "G6", 0.8], [14.2, "E6", -0.8], [20.5, "C6", 0.4]]) t.tone({ at, hz: note, attack: 0.01, hold: 0.04, fall: 0.3, vol: 0.022, pan }); t.room({ size: 1.8, wet: 0.2 }); }),
});
function song({ seed, beat, chords, scale, lead, bass, pad, busy, low }) {
const bar = beat * 4, long = bar * chords.length, t = new Track(long, { seed, stereo: true, loop: true, rate: HALF });
chords.forEach((notes, i) => {
const at = i * bar;
notes.forEach((note, k) => pad(t, at, note, bar, (k - 1) * 0.4));
bass(t, at, notes[0], beat);
});
const motif = Array.from({ length: 8 }, () => (t.next() < busy ? Math.floor(t.next() * scale.length) : -1));
motif[0] = 2;
for (let i = 0; i < chords.length; i++) {
if (i % 8 === 7) continue; // one bar of rest before each half
const turn = i % 4, sky = chords[i].map((note) => pitch(note));
for (let k = 0; k < 8; k++) {
let n = motif[k];
if (turn === 1) n = n < 0 ? n : (n + 2) % scale.length;
if (turn === 3) n = k % 2 ? -1 : motif[7 - k];
if (n < 0) continue;
let hz = pitch(scale[n]);
if (k === 0) hz = sky.map((note) => note * 2 ** Math.round(Math.log2(hz / note))).reduce((a, b) => (Math.abs(b - hz) < Math.abs(a - hz) ? b : a)); // the first beat rests in the chord
lead(t, i * bar + (k * beat) / 2 + (k % 2 ? beat * 0.04 : 0), hz * (low && i >= 8 ? 0.5 : 1), 0.75 + 0.25 * (k % 4 === 0), k % 2 ? 0.25 : -0.2);
}
}
return t;
}
Object.assign(RECIPES, {
"music-day": () => song({ seed: 501, beat: 60 / 88, busy: 0.62, scale: ["G4", "A4", "C5", "D5", "E5", "G5", "A5"],
chords: [["C3", "G3", "E4"], ["A2", "E3", "C4"], ["F3", "C4", "A4"], ["G3", "D4", "B4"], ["C3", "G3", "E4"], ["E3", "B3", "G4"], ["F3", "C4", "A4"], ["G3", "D4", "G4"], ["A2", "E3", "C4"], ["F3", "C4", "A4"], ["C3", "G3", "E4"], ["G3", "D4", "B4"], ["F3", "C4", "A4"], ["G3", "D4", "B4"], ["C3", "G3", "E4"], ["C3", "G3", "C4"]],
lead: (t, at, hz, vol, pan) => t.strike({ at, hz, body: "marimba", fall: 0.7, vol: 0.62 * vol, pan }),
pad: (t, at, note, bar, pan) => { [0, bar * 0.375, bar * 0.75].forEach((late, i) => t.pluck({ at: at + late + 0.012 * (pan + 1), hz: note, fall: 1.4, vol: 0.2 - i * 0.03, soft: 0.6, pan })); t.tone({ at, hz: pitch(note) * 2, attack: bar * 0.3, hold: bar * 0.4, fall: bar * 0.6, vol: 0.022, pan: -pan }); },
bass: (t, at, note, beat) => [0, 2.5].forEach((b) => t.tone({ at: at + b * beat, hz: pitch(note) / 2, attack: 0.01, hold: beat * 0.8, fall: 0.35, vol: 0.34, wave: "triangle" })) }).room({ size: 1.4, wet: 0.24 }).done(0.6),
"music-evening": () => song({ seed: 507, beat: 60 / 70, busy: 0.45, low: true, scale: ["E4", "G4", "A4", "C5", "D5", "E5", "G5"],
chords: [["A2", "E3", "C4", "G4"], ["F2", "C3", "A3", "E4"], ["C3", "G3", "E4", "B4"], ["G2", "D3", "B3", "D4"], ["A2", "E3", "C4", "G4"], ["D3", "A3", "F4", "C5"], ["F2", "C3", "A3", "E4"], ["E3", "B3", "D4", "G4"], ["F2", "C3", "A3", "E4"], ["G2", "D3", "B3", "D4"], ["A2", "E3", "C4", "G4"], ["C3", "G3", "E4", "G4"], ["F2", "C3", "A3", "E4"], ["D3", "A3", "F4", "C5"], ["A2", "E3", "C4", "E4"], ["A2", "E3", "A3", "E4"]],
lead: (t, at, hz, vol, pan) => t.tone({ at, hz, attack: 0.006, fall: 1.7, vol: 0.2 * vol, fm: [1, 1.1, 0.7], pan }).tone({ at, hz: hz * 2, attack: 0.004, fall: 0.5, vol: 0.03 * vol, pan }),
pad: (t, at, note, bar, pan) => t.tone({ at: at + 0.02 * (pan + 1), hz: note, attack: 0.012, hold: bar * 0.3, fall: bar * 1.1, vol: 0.11, fm: [2, 0.5, 0.8], pan }).tone({ at, hz: note, attack: bar * 0.35, hold: bar * 0.35, fall: bar * 0.7, vol: 0.03, wave: "triangle", pan: -pan }),
bass: (t, at, note, beat) => t.tone({ at, hz: pitch(note) / (pitch(note) > 120 ? 2 : 1), attack: 0.02, hold: beat * 2.2, fall: 1, vol: 0.3 }) }).dull(5200).room({ size: 2, wet: 0.32, soft: 0.5 }).done(0.55),
});
const render = (id, variant = 0) => {
const how = RECIPES[id];
if (!how) throw new Error(`There is no recipe for the sound "${id}".`);
return how(variant);
};
return { RECIPES, render };
})();
const M__site_live_ears_mjs = (() => { "use strict";
const { render } = M__fx_recipes_mjs;
class Ears {
constructor(on = true) { this.on = on; this.kept = new Map(); this.playing = new Set(); }
async play(id, { loop = false, loud = 0.7, long = 0 } = {}) {
if (!this.on) return null; let sound; try { this.audio ??= new AudioContext(); if (this.audio.state === "suspended") this.audio.resume(); sound = this.kept.get(id) ?? this.make(id); } catch { return null; } // no sound card, or a name without a sound: then it stays quiet
if (!sound) return null; const node = this.audio.createBufferSource(), gain = this.audio.createGain(); node.buffer = sound.buffer; node.loop = loop && sound.loop; gain.gain.value = loud; node.connect(gain).connect(this.audio.destination); node.start(); const one = { node, gain, id }; this.playing.add(one); node.onended = () => this.playing.delete(one); if (sound.loop && !loop) this.fade(one, long || 3); return one;
}
make(id) { const s = render(id, 0); if (!s) return null; const buffer = this.audio.createBuffer(s.right ? 2 : 1, s.left.length, s.rate); buffer.copyToChannel(s.left, 0); if (s.right) buffer.copyToChannel(s.right, 1); const kept = { buffer, loop: Boolean(s.loop) }; this.kept.set(id, kept); return kept; }
fade(one, after = 0) { const t = this.audio.currentTime + after; one.gain.gain.setTargetAtTime(0, t, 0.12); one.node.stop(t + 0.7); }
quiet() { for (const one of this.playing) this.fade(one); }
}
return { Ears };
})();
(() => { "use strict";
const { cardName, clamp, Place } = M__site_live_place_mjs;
const { Ears } = M__site_live_ears_mjs;
const $ = (id) => document.getElementById(id), all = (q, from = document) => [...from.querySelectorAll(q)], data = JSON.parse($("home-data").textContent), W = data.words;
const calm = matchMedia("(prefers-reduced-motion: reduce)").matches, thumb = matchMedia("(pointer: coarse)").matches, root = document.documentElement, body = document.body;
const PIECES = Object.keys(data.pieces), WAIT = ["lighthouse", "noodles", "lanterns", ...PIECES], tall = () => innerWidth / innerHeight < 0.95, narrow = () => innerWidth < 900;
const VIEWS = {
talk: { wide: { eye: [92, 24, 82], look: [-50, 14, -6], fov: 50, aside: [0.2, -0.02] }, low: { eye: [104, 27, 98], look: [-40, 14, -2], fov: 58, aside: [0.1, 0.02] } },
pieces: { wide: { eye: [-92, 21, 92], look: [-130, 21, -10], fov: 54, aside: [0.24, 0] }, low: { eye: [-96, 24, 128], look: [-131, 17, -10], fov: 56, aside: [0, 0.42] } },
light: { wide: { eye: [-58, 26, 104], look: [-14, 13, -20], fov: 56, aside: [-0.22, 0] }, low: { eye: [-54, 32, 128], look: [-14, 10, -10], fov: 58, aside: [0, 0.4] } },
effects: { wide: { eye: [-52, 13, 58], look: [-64, 9, 6], fov: 52, aside: [0.28, -0.06] }, low: { eye: [-60, 18, 74], look: [-64, 6, 6], fov: 56, aside: [0, 0.4] } },
newcomer: { wide: { eye: [54, 222, 78], look: [54, 0, -4], fov: 46, drift: 0 }, low: { eye: [16, 330, 172], look: [16, 0, 66], fov: 50, drift: 0 } },
release: { wide: { eye: [-20, 34, 58], look: [-88, 40, -26], fov: 52, aside: [0.22, 0] }, low: { eye: [-6, 34, 84], look: [-88, 36, -26], fov: 58, aside: [0, 0.38] } },
};
const NIGHT = new Set(["blue-hour", "storm", "moon-fog", "lantern-night", "show-night", "neon-night", "neon-rain", "campfire-evening", "cave-glow", "dark-rooms", "orbit-night", "red-alert", "warm-room"]);
const ears = new Ears();
let place = null, stop = "talk", busy = false, said = 0, own = null, rain = [], visitor = null, covered = false, seen = null;
function viewOf(id) { const v = VIEWS[id] ?? VIEWS.talk; let one = tall() || narrow() ? v.low : v.wide; if (id === "pieces") { const high = data.pieces[shown]?.size[1] ?? 40, k = clamp(high / 46, 0.62, 2.1); one = { ...one, eye: [one.look[0] + (one.eye[0] - one.look[0]) * k, Math.max(9, one.eye[1] * (0.6 + k * 0.4)), one.look[2] + (one.eye[2] - one.look[2]) * k], look: [one.look[0], 9 + high * 0.42, one.look[2]] }; } return one; }
function mood(id, seconds) { place?.mood(id === "golden" ? null : id, seconds); root.classList.toggle("dark-sky", NIGHT.has(id)); seen = id; all("[data-mood]").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.mood === id))); }
const base = () => own ?? "golden";
function weather(on) {
const bursts = place?.stage.bursts; if (!bursts) return; for (const r of rain) bursts.stop(r); rain = []; if (!on || calm) return;
const v = viewOf("talk"), d = v.look.map((q, k) => q - v.eye[k]), l = Math.hypot(d[0], d[2]), f = [d[0] / l, d[2] / l];
for (const [far, side] of [[14, -7], [14, 9], [24, -20], [24, 0], [24, 20], [40, -34], [40, -12], [40, 12], [40, 34], [64, -40], [64, 0], [64, 40]]) { const one = bursts.play(data.effects.rain, [v.eye[0] + f[0] * far - f[1] * side, v.eye[1] - 11 - far * 0.12, v.eye[2] + f[1] * far + f[0] * side], { again: true, scale: 0.8 + far / 50, color: "#EAF6FF" }); one.age = Math.random() * one.time; rain.push(one); }
}
const log = $("log"), line = $("line");
const DO = {
lighthouse: () => place.show("lighthouse", true), noodles: () => place.show("noodles", true), night: () => { own = "blue-hour"; mood("blue-hour", 1.4); },
lanterns: () => { place.show("lanterns", true); if (!NIGHT.has(base())) { own = "blue-hour"; mood("blue-hour", 1.4); } }, rain: () => { own = "storm"; mood("storm", 1.4); weather(true); },
undo: () => { const last = past.pop(); if (!last) return false; for (const name of ["lighthouse", "noodles", "lanterns"]) place.show(name, last.here.includes(name)); own = last.own; weather(last.wet); mood(base(), 1.1); return true; },
};
const past = []; const state = () => ({ here: ["lighthouse", "noodles", "lanterns"].filter((n) => place.groups[n].want), own, wet: rain.length > 0 });
const add = (kind, text) => { const p = document.createElement("p"); p.className = kind; p.textContent = text; log.append(p); while (log.children.length > 2) log.firstElementChild.remove(); return p; };
const nap = (ms) => new Promise((done) => setTimeout(done, ms));
async function say(id, byHand) {
if (busy || !place) return; busy = true; const s = data.say.find((q) => q.id === id), button = document.querySelector(`[data-say="${id}"]`); body.classList.add("talking");
if (!calm) { line.value = ""; for (const letter of s.words) { line.value += letter; await nap(byHand ? 11 : 34); } await nap(byHand ? 90 : 320); } line.value = "";
add("me", s.words); if (id !== "undo") past.push(state()); const done = DO[id](); if (byHand) ears.play(id === "undo" ? "whoosh" : id === "night" || id === "lanterns" ? "air" : id === "rain" ? "wind" : "build");
await nap(calm ? 0 : 650); add("kit", id === "undo" && done === false ? W.nothing : s.answer); if (id !== "undo" && button) button.hidden = true; else again(); $("undo").disabled = !past.length; said++; busy = false;
}
function again() {
all("[data-say]").forEach((b) => { const g = place.groups[b.dataset.say]; if (b.dataset.say === "undo") return; const still = g ? g.want : b.dataset.say === "night" ? own === "blue-hour" : own === "storm"; b.hidden = Boolean(still); });
$("undo").disabled = !past.length; said++; busy = false;
}
const flatten = (text) => ` ${text.toLowerCase().replace(/đ/g, "d").normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/[^a-z0-9]+/g, " ")} `;
$("own").addEventListener("submit", (e) => {
e.preventDefault(); const text = line.value.trim(); if (!text || busy || !place) return; line.value = ""; said++; const flat_ = flatten(text), hit = data.understand.find(([, words]) => words.split("|").some((w) => flat_.includes(` ${w}`)))?.[0]; add("me", text); let answer = W.lost;
if (hit && DO[hit]) { if (hit !== "undo") past.push(state()); answer = DO[hit]() === false ? W.nothing : data.say.find((q) => q.id === hit).answer; } else if (hit?.startsWith("mood:")) { past.push(state()); own = hit.slice(5); weather(own === "storm"); mood(own, 1.4); answer = `${W.light} “${document.querySelector(`[data-mood="${own}"]`).dataset.name}”.`; } else if (hit?.startsWith("piece:")) { shown = hit.slice(6); piece(shown); answer = W.stands; }
ears.play(hit ? "build" : "deny"); setTimeout(() => add("kit", answer), calm ? 0 : 500); again();
});
let shown = "windmill";
function piece(id) { shown = id; if (stop === "pieces") for (const name of PIECES) place?.show(name, name === id); all("[data-piece]").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.piece === id))); const p = data.pieces[id]; $("piece-size").textContent = p.words; if (stop === "pieces" && place) place.go(viewOf("pieces"), 1.1); }
const BEACH = [-68, 0, 13]; let ground = null;
function effect(id) { if (!place?.stage.bursts) return; ground ??= place.world.land?.heightAt?.(BEACH[0], BEACH[2]) ?? place.solid.ray([BEACH[0], 60, BEACH[2]], [BEACH[0], -20, BEACH[2]]) ?? null; const y = typeof ground === "number" ? ground : ground ? 60 - 80 * ground.t : 2.4; place.stage.bursts.play(data.effects[id], [BEACH[0], y, BEACH[2]], { scale: 2.1 }); ears.play(data.effects[id].sound ?? id); const card = $("effect-say"); card.textContent = data.effects[id].words; }
function newcomer(on) {
if (!place) return; const bursts = place.stage.bursts; if (!on) { if (visitor) { visitor.on = false; bursts.lines = []; place.someone = false; } return; }
if (visitor?.on) return; const v = data.visit, line2 = { points: v.steps.map((s) => [s.at[0], s.at[1] + 0.35, s.at[2]]), share: 0, wide: 1.5 }; bursts.lines = [line2]; const long = [0]; line2.points.slice(1).forEach((p, i) => long.push(long[i] + Math.hypot(p[0] - line2.points[i][0], p[2] - line2.points[i][2]))); const whole = long[long.length - 1];
visitor = { on: true, now: calm ? v.until : 0, line: line2, long, whole, row: -1 }; place.someone = true; if (calm) visit(0);
}
function visit(dt) {
if (!visitor?.on) return; const v = data.visit, { line: l, long, whole } = visitor; visitor.now = Math.min(v.until, visitor.now + dt * v.pace); const t = visitor.now; let i = 0; while (i + 1 < v.steps.length && v.steps[i + 1].time <= t) i++;
const a = v.steps[i], b = v.steps[Math.min(i + 1, v.steps.length - 1)], took = Math.max(0.6, b.took), k = b === a ? 1 : clamp((t - (b.time - took)) / took, 0, 1); l.share = (long[i] + ((long[i + 1] ?? long[i]) - long[i]) * k) / whole;
const p = l.points[i], q = l.points[Math.min(i + 1, l.points.length - 1)], at = p.map((n, c) => n + (q[c] - n) * k), yaw = Math.atan2(-(q[0] - p[0]), -(q[2] - p[2])), big = 1; void big; place.figure([at[0], at[1] - 0.3, at[2]], yaw, place.clock * 9, k > 0 && k < 1 ? 0.7 : 0); place.stage.moving.player.shown = true;
const clock = `${Math.floor(t / 60)}:${String(Math.floor(t % 60)).padStart(2, "0")}`; if ($("clock").textContent !== clock) $("clock").textContent = clock; $("clock-hand").style.transform = `rotate(${(t / 180) * 360}deg)`;
let row = -1; v.rows.forEach((r, n) => { if (r.time <= t) row = n; }); if (row !== visitor.row) { visitor.row = row; all("#visit li").forEach((li, n) => { li.classList.toggle("now", n === row); li.classList.toggle("past", n < row); }); }
}
const keys = new Set(), stick = [0, 0]; let jumping = false, coins = 0;
const want = () => { if (!place?.walking) return {}; const has = (...n) => n.some((q) => keys.has(q)), yaw = place.follow.yaw, side = (has("KeyD", "ArrowRight") ? 1 : 0) - (has("KeyA", "ArrowLeft") ? 1 : 0) + stick[0], ahead = (has("KeyW", "ArrowUp") ? 1 : 0) - (has("KeyS", "ArrowDown") ? 1 : 0) - stick[1], l = Math.max(1, Math.hypot(side, ahead)), x = side / l, z = ahead / l; return { x: Math.cos(yaw) * x - Math.sin(yaw) * z, z: -Math.sin(yaw) * x - Math.cos(yaw) * z, side: Math.abs(x) > 0.2 ? x : 0, any: Math.hypot(x, z) > 0.08, jump: jumping || has("Space") }; };
let back = null;
function walkIn() {
if (!place || place.walking) return; back = document.activeElement; scrollTo({ top: 0, behavior: "instant" }); newcomer(false); body.classList.add("walking"); root.classList.add("held"); place.begin(); $("walk-bar").hidden = false; $("page").inert = true; $("top").inert = true; $("world").focus({ preventScroll: true }); $("coins").textContent = `0 / ${data.coins}`; tell(thumb ? W.walkThumb : W.walkKeys, 6);
}
function walkOut() { if (!place?.walking) return; place.end(); body.classList.remove("walking"); root.classList.remove("held"); $("walk-bar").hidden = true; $("page").inert = false; $("top").inert = false; keys.clear(); place.go(viewOf(stop), 1.4); (back && back !== body ? back : document.querySelector("[data-walk]")).focus({ preventScroll: true }); }
let telling = 0; function tell(text, seconds = 3) { const box = $("tell"); box.textContent = text; box.classList.add("on"); clearTimeout(telling); telling = setTimeout(() => box.classList.remove("on"), seconds * 1000); }
function happened(e) { if (e.kind === "coin") { coins = place.player.taken.size; $("coins").textContent = `${coins} / ${data.coins}`; ears.play("coin"); if (coins === data.coins) tell(W.allCoins, 5); } else if (e.kind === "goal") { tell(W.goal, 4); ears.play("win"); } else if (["jump", "land", "bounce", "splash"].includes(e.kind)) ears.play(e.kind); }
addEventListener("keydown", (e) => {
if (e.ctrlKey || e.metaKey || e.altKey || document.querySelector("dialog[open]")) return; const typing = /^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName);
if (place?.walking) { if (e.code === "Escape") { e.preventDefault(); walkOut(); return; } if (/^(Arrow|Space|Key[WASD])/.test(e.code)) { if (!(e.code === "Space" && e.target.tagName === "BUTTON")) e.preventDefault(); keys.add(e.code); } if (e.code === "KeyR") place.player.back(); return; }
if (!typing && /^Key[WASD]$/.test(e.code) && stop === "talk" && !e.repeat && place) { walkIn(); keys.add(e.code); }
});
addEventListener("keyup", (e) => keys.delete(e.code)); addEventListener("blur", () => keys.clear());
function hands(canvas) {
const held = new Map(); canvas.addEventListener("pointerdown", (e) => { if (!place?.walking) return; canvas.setPointerCapture(e.pointerId); held.set(e.pointerId, [e.clientX, e.clientY]); });
canvas.addEventListener("pointermove", (e) => { const last = held.get(e.pointerId); if (!last || !place?.walking) return; const k = e.pointerType === "touch" ? 0.0062 : 0.0044; place.follow.turn((e.clientX - last[0]) * k, (e.clientY - last[1]) * k); held.set(e.pointerId, [e.clientX, e.clientY]); });
for (const end of ["pointerup", "pointercancel"]) canvas.addEventListener(end, (e) => held.delete(e.pointerId)); canvas.addEventListener("wheel", (e) => { if (!place?.walking) return; e.preventDefault(); place.follow.far = clamp(place.follow.far * Math.exp(clamp(e.deltaY, -120, 120) * 0.0016), 4, 40); }, { passive: false });
const pad = $("stick"), knob = pad.firstElementChild, drag = (e) => { const r = pad.getBoundingClientRect(), h = r.width / 2, x = (e.clientX - r.left - h) / h, y = (e.clientY - r.top - h) / h, l = Math.max(1, Math.hypot(x, y)); stick[0] = x / l; stick[1] = y / l; knob.style.transform = `translate(${stick[0] * h * 0.6}px, ${stick[1] * h * 0.6}px)`; }; let finger = null;
pad.addEventListener("pointerdown", (e) => { finger = e.pointerId; pad.setPointerCapture(e.pointerId); drag(e); }); pad.addEventListener("pointermove", (e) => { if (e.pointerId === finger) drag(e); }); for (const end of ["pointerup", "pointercancel"]) pad.addEventListener(end, () => { finger = null; stick[0] = stick[1] = 0; knob.style.transform = ""; });
$("jump").addEventListener("pointerdown", (e) => { e.preventDefault(); jumping = true; }); for (const end of ["pointerup", "pointercancel", "pointerleave"]) $("jump").addEventListener(end, () => { jumping = false; });
}
const stops = all("[data-stop]"), lids = all("[data-lid]");
function look() {
if (place?.walking) return; const mid = innerHeight * 0.5; let near = stop, best = 1e9;
for (const s of stops) { const r = s.getBoundingClientRect(), d = r.top > mid ? r.top - mid : r.bottom < mid ? mid - r.bottom : 0; if (d < best) { best = d; near = s.dataset.stop; } }
covered = lids.some((l) => { const r = l.getBoundingClientRect(); return r.top <= 0 && r.bottom >= innerHeight; });
if (near !== stop) arrive(near);
}
function arrive(id) {
const left = stop; stop = id; body.dataset.at = id; if (!place) return; if (left === "newcomer") newcomer(false); place.go(viewOf(id), calm ? 0 : 1.9);
for (const name of PIECES) place.show(name, id === "pieces" && name === shown);
if (id === "newcomer") { weather(false); if (NIGHT.has(seen)) mood("golden"); newcomer(true); } else if (id === "release") { place.show("lighthouse", true); mood("story-dusk", 1.6); } else if (id === "light") mood(own ?? "golden"); else if (id === "pieces") mood("golden"); else if (id === "effects") mood("campfire-evening", 1.4); else { mood(base()); weather(own === "storm"); }
}
function flat() { root.classList.add("no-world"); const img = document.querySelector(".still img"); img.removeAttribute("srcset"); img.src = data.flat; for (const b of all("[data-mood]")) b.addEventListener("click", () => { img.src = data.light.replace("golden", b.dataset.mood); root.classList.toggle("dark-sky", NIGHT.has(b.dataset.mood)); for (const q of all("[data-mood]")) q.setAttribute("aria-pressed", String(q === b)); }); root.dataset.ready = "yes"; }
async function open() {
const card = cardName(), canvas = $("world"); if (!card) { flat(); return; }
const slow = /SwiftShader|llvmpipe|Software|Basic Render/i.test(card), asked = new URLSearchParams(location.search).get("detail");
const made = await Place.load(canvas, data.world, { detail: asked !== null ? Number(asked) : slow ? 0 : thumb ? 1 : 2, hidden: WAIT, moods: data.moods, still: calm, soft: true });
made.fit(thumb ? 1.5 : 1.6); made.go(viewOf(stop), 0); await made.paint(() => {}, 12);
const { groups } = made, floats = Object.keys(groups).filter((n) => /^(boat|ship|buoy|duck)\d/.test(n) && groups[n].lo[1] < 1), tower = groups.lighthouse.foot;
made.ticks.push((t) => { floats.forEach((n, i) => { const g = groups[n], heavy = n.startsWith("ship") ? 0.4 : 1; made.put(g, { by: [0, Math.sin(t * 1.1 + i * 1.7) * 0.16 * heavy, 0], roll: Math.sin(t * 0.9 + i) * 0.035 * heavy, tilt: Math.sin(t * 0.7 + i * 2) * 0.025 * heavy }); }); if (groups.lanterns.here === 1) made.put(groups.lanterns, { by: [Math.sin(t * 0.2) * 3, Math.sin(t * 0.33) * 1.6, 0], turn: t * 0.012 }); if (groups.lighthouse.here === 1) made.sweep("lighthouse", t * 0.5, tower, (q) => q.place[1] > data.beam); visit(made.dt ?? 0.016); });
const step = made.step.bind(made); made.step = (dt, w) => { made.dt = dt; step(dt, w); };
made.heard = happened; place = made; window.island = made; made.step(0.016, {}); made.draw(); root.classList.add("world-on"); hands(canvas);
addEventListener("resize", () => { made.fit(thumb ? 1.5 : 1.6); if (!made.walking) made.go(viewOf(stop), 0.3); if (calm) made.draw(); });
piece(shown); arrive(stop); mood(base(), 0.01); stop === "newcomer" && newcomer(true);
const still = new URLSearchParams(location.search).has("still"); // for tests: they step the island themselves
if (!still) made.start(want); const halt = () => { if (still) return; if ((covered || document.hidden) && !made.walking) made.stop(); else made.start(want); }; addEventListener("scroll", () => { look(); halt(); }, { passive: true }); document.addEventListener("visibilitychange", halt); look(); halt();
root.dataset.ready = "yes";
if (!calm && !still && scrollY < 40) { await nap(1700); if (!said && !busy && !made.walking && stop === "talk") await say("lighthouse", false); }
}
all("[data-say]").forEach((b) => b.addEventListener("click", () => say(b.dataset.say, true))); all("[data-mood]").forEach((b) => { const pick = () => { own = b.dataset.mood; mood(own, 0.8); $("mood-say").textContent = b.dataset.words; $("mood-name").textContent = b.dataset.name; }; b.addEventListener("click", pick); });
all("[data-piece]").forEach((b) => b.addEventListener("click", () => { piece(b.dataset.piece); ears.play("build"); })); all("[data-effect]").forEach((b) => b.addEventListener("click", () => effect(b.dataset.effect)));
all("[data-walk]").forEach((b) => b.addEventListener("click", walkIn)); $("leave").addEventListener("click", walkOut); $("again").addEventListener("click", () => { newcomer(false); visitor = null; newcomer(true); });
$("ears").addEventListener("click", () => { ears.on = !ears.on; $("ears").setAttribute("aria-pressed", String(ears.on)); if (ears.on) ears.play("click"); });
const six = all("[data-game]"); const pick = (n) => { six.forEach((b, i) => b.setAttribute("aria-selected", String(i === n))); six.forEach((b, i) => { b.tabIndex = i === n ? 0 : -1; }); all(".six-pictures > *").forEach((p, i) => p.classList.toggle("on", i === n)); }; let turn = 0, touched = false;
six.forEach((b, i) => { b.addEventListener("click", () => { touched = true; turn = i; pick(i); }); b.addEventListener("keydown", (e) => { const d = { ArrowDown: 1, ArrowRight: 1, ArrowUp: -1, ArrowLeft: -1 }[e.key]; if (!d) return; e.preventDefault(); touched = true; turn = (i + d + six.length) % six.length; pick(turn); six[turn].focus(); }); });
if (six.length && !calm) { let near = false; new IntersectionObserver(([e]) => { near = e.isIntersecting; }, { threshold: 0.3 }).observe(six[0].closest("section")); setInterval(() => { if (near && !touched && !document.hidden) pick((turn = (turn + 1) % six.length)); }, 4200); }
open().catch((error) => { console.error(error); flat(); });
})();