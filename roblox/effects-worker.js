const M = {};
(() => {
// Small sums for effects: curves over a life, colours, chance with a seed, vectors. Runs in Node and in the browser page.
const lerp = (a, b, t) => a + (b - a) * t;
const clamp = (x, lo = 0, hi = 1) => (x < lo ? lo : x > hi ? hi : x);
// The same seed gives the same numbers on every computer.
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
// A value over a life: one number, or [[time, value], [time, value, spread] ...]. spin (-1 to 1) moves inside the spread.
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
// A colour over a life: [r, g, b] from 0 to 255, or [[time, [r, g, b]] ...]. Gives three numbers from 0 to 1.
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
// Vectors are plain lists of three numbers.
const add = (a, b, k = 1) => [a[0] + b[0] * k, a[1] + b[1] * k, a[2] + b[2] * k];
const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const times = (a, k) => [a[0] * k, a[1] * k, a[2] * k];
const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const long = (a) => Math.sqrt(dot(a, a));
const unit = (a) => times(a, 1 / Math.max(long(a), 1e-9));
const mix = (a, b, t) => [lerp(a[0], b[0], t), lerp(a[1], b[1], t), lerp(a[2], b[2], t)];
// Two directions across d, so that (side, d, up) stand like the axes of an Attachment whose upper side looks along d.
function frameOf(way) {
const d = unit(way);
const help = Math.abs(d[0]) < 0.9 ? [1, 0, 0] : [0, 0, 1];
const up = unit(cross(help, d));
return { d, side: unit(cross(d, up)), up };
}
// Turning a vector around an axis (degrees).
function turn(v, axis, degrees) {
const w = (degrees * Math.PI) / 180, a = unit(axis), c = Math.cos(w), s = Math.sin(w);
return add(add(times(v, c), cross(a, v), s), a, dot(a, v) * (1 - c));
}
M["numbers"] = { lerp, clamp, chance, curve, colourAt, range, add, sub, times, dot, cross, long, unit, mix, frameOf, turn };
})();
(() => {
// The particle pictures that ship with every Roblox (rbxasset://textures/particles/...), drawn again by code for the preview.
// Shape, strength and colour follow measurements of the real files; nothing of Roblox is copied into the kit.
// When Studio is installed on this computer, real.mjs reads the real files and the preview uses those instead.
// Runs in Node and in the browser page. A picture is { size, data }: data holds r, g, b, a from 0 to 1, row by row.
const { chance, clamp, lerp } = M["numbers"];
// file: name in rbxasset://textures/particles/    fill: how far the visible part reaches, in parts of the half width.
// In data/effects.json "Radius" is what one sees, in studs; the property Size of Roblox is Radius / fill.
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
// A value read from a short list over 0 to 1.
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
// Smaller and smaller copies, so that far particles do not flicker.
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
M["pictures"] = { PICTURES, ADDRESS, drawPicture, smaller };
})();
(() => {
// How particles of Roblox are born and fly. Runs in Node and in the browser page.
// Rules (measured by others in Studio, written anew here): speed is halved every 1/Drag seconds, so a particle goes about
// 1.44 x Speed / Drag studs; SpreadAngle X turns inside the plane of the upper side and the right side, Y leans out of it;
// a Rate above 400 counts as 400. Sphere and Cylinder send particles away from their middle (or inward), Box and Disc along Dir;
// a Disc fills the whole height of its part, with style Surface only its rim.
const { add, chance, clamp, curve, frameOf, long, range, times, unit } = M["numbers"];
const DEGREE = Math.PI / 180;
// Where a moving effect is at time t: straight way of the stage from "from" to "to" between t0 and t1.
function wayAt(move, t) {
if (!move) return [0, 0, 0];
const k = clamp((t - move.t0) / Math.max(move.t1 - move.t0, 1e-6));
const at = [0, 1, 2].map((i) => move.from[i] + (move.to[i] - move.from[i]) * k);
if (move.arc) at[1] += move.arc * 4 * k * (1 - k);
return at;
}
const timesOf = (layer) => (Array.isArray(layer.At) ? layer.At : [layer.At ?? 0]);
// Particles alive at one moment at most, for counting (bursts overlap when they live long enough).
function births(layer, end = 60) {
if (layer.Emit !== undefined) return timesOf(layer).flatMap((at) => Array.from({ length: layer.Emit }, () => at));
const from = timesOf(layer)[0], until = Math.min(from + (layer.Duration ?? end), end), list = [];
for (let t = from; t < until; t += 1 / Math.min(layer.Rate ?? 20, 400)) list.push(t);
return list;
}
// All particles of one layer. seed fixes the chance, end cuts endless streams, move is the way of a riding emitter.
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
// Disc: all go along Dir. Cylinder: away from its round side, and from its two flat ends as often as their area says.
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
// Place, speed and looks of one particle at time t, or null when it does not live.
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
// Width and height factors of Squash: above 0 slim and tall, below 0 wide and flat.
const squashed = (s) => (s <= 0 ? [1 - s, 1 / (1 - s)] : [1 / (1 + s), 1 + s]);
// Pieces: solid chips that fly by a throw formula and lie on the ground until they shrink away. No physics of the engine.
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
// floor = height of the ground, measured from the place of the effect.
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
M["fly"] = { wayAt, timesOf, births, bear, atTime, squashed, throwPieces, pieceAt };
})();
(() => {
// Bodies for the preview: a person with elbows and knees, and the pets of data/figures.json, both moved by data/motions.json.
// The sums are the same as in Kit/Client/Motion.luau, so what the sheet shows is what the game does. Runs in Node and in the browser.
const { add, clamp } = M["numbers"];
// Turning as three columns; product(a, b) turns by b first.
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
// The pose of a motion after t seconds. speed (studs per second) makes walking faster.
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
// Frames of the joints of a person of about 5.4 studs, front = -z.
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
// put(corners, middle, colour) takes one side. tool: a stick in the right hand, crate: a box between the hands.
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
// A pet of data/figures.json in a pose.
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
M["body"] = { poseAt, mixPoses, person, creature };
})();
(() => {
// What stands in the preview pictures: two figures of 5 studs, and small things of blocks (chest, egg, plant, ore ...).
// Only for looking at effects; nothing of this goes into a game. Runs in Node and in the browser page.
const { add, clamp, cross, curve, dot, sub, times, turn, unit } = M["numbers"];
const { creature, mixPoses, person, poseAt } = M["body"];
const SUN = unit([0.45, 0.8, 0.5]);
// One flat side: corners, the way it looks, colour 0 to 1. who = 1 player, 2 the other one, 9 thing.
function side(list, corners, middle, colour, who, glow) {
let normal = unit(cross(sub(corners[1], corners[0]), sub(corners[2], corners[0])));
if (dot(normal, sub(corners[0], middle)) < 0) normal = times(normal, -1);
const shade = glow ? 1 : 0.62 + 0.38 * clamp(dot(normal, SUN));
list.push({ corners, normal, colour: colour.map((c) => (c / 255) * shade), who, glow });
}
// A block with the middle c, full size s, turned by { axis, degrees, around }.
function block(list, c, s, colour, { who = 9, glow = 0, turns = [] } = {}) {
const corner = (x, y, z) => { let p = add(c, [(x * s[0]) / 2, (y * s[1]) / 2, (z * s[2]) / 2]); for (const { axis, degrees, around = c } of turns) p = add(around, turn(sub(p, around), axis, degrees)); return p; };
let middle = c;
for (const { axis, degrees, around = c } of turns) middle = add(around, turn(sub(middle, around), axis, degrees));
for (const [a, b, k] of [[0, 1, 2], [1, 2, 0], [2, 0, 1]]) for (const way of [1, -1]) {
const at = [[1, 1], [1, -1], [-1, -1], [-1, 1]].map(([u, v]) => { const p = [0, 0, 0]; p[a] = u; p[b] = v; p[k] = way; return corner(...p); });
side(list, at, middle, colour, who, glow);
}
}
// A round thing from rings: [[height, radius] ...] around an upright line.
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
// Small things. o = place, t = seconds, s = the settings of the thing (curves in seconds).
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
// A moving body: s.motion and s.under (another motion below it) are entries of data/motions.json, s.figure one of data/figures.json.
THINGS.body = (list, o, t, s) => {
const put = (corners, middle, colour) => side(list, corners, middle, colour, 9, 0), pose = mixPoses(s.under ? poseAt(s.under, t, s) : {}, poseAt(s.motion, t, s));
if (s.figure) creature(put, s.figure, pose, { foot: o, turned: s.turned ?? 0, size: s.size ?? 1 });
else person(put, pose, { foot: o, turned: s.turned ?? 0, tool: s.tool, crate: s.crate, shirt: s.shirt });
};
const THING_NAMES = Object.keys(THINGS);
// Where the effect plays in the preview: on the other figure 9 studs away, or on the player himself.
const placeOf = (stage = {}) => stage.at ?? (stage.on === "self" ? [0, 0, 0] : [0, 0, -9]);
// All sides that stand in the picture at time t.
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
// Two cameras: over the shoulder of the player as in a game, and close from the side.
function cameras(stage = {}, wide, high) {
const o = placeOf(stage), yaw = ((stage.yaw ?? 24) * Math.PI) / 180, far = stage.distance ?? 12.5, pitch = (17 * Math.PI) / 180;
const eye = [Math.sin(yaw) * Math.cos(pitch) * far, 4.5 + Math.sin(pitch) * far, Math.cos(yaw) * Math.cos(pitch) * far];
const near = stage.close ?? 13;
return [
{ eye, look: [Math.sin(yaw) * -2, 3.4, -Math.cos(yaw) * 4], wide, high, fov: 70 },
{ eye: add(o, [near * 0.92, stage.eye ?? 3.6, near * 0.38]), look: add(o, [0, stage.look ?? 2.4, 0]), wide, high, fov: 55 },
];
}
M["stage"] = { block, round, THING_NAMES, placeOf, still, cameras };
})();
(() => {
// From an effect of data/effects.json to things that can be drawn: quads, bands, solid sides, lights, tints.
// The same list feeds the drawing in Node (draw.mjs) and the page in the browser (page-gl.mjs), so both show the same.
// Every curve runs from 0 to 1 over the life of its thing, as in Roblox. Colours are 0 to 255 in the file, 0 to 1 here.
const { atTime, bear, pieceAt, squashed, throwPieces, timesOf, wayAt } = M["fly"];
const { add, chance, clamp, colourAt, cross, curve, dot, frameOf, lerp, long, mix, sub, times, turn, unit } = M["numbers"];
const { block, cameras, placeOf, round, still } = M["stage"];
const { PICTURES } = M["pictures"];
const endless = (layer) => layer.class === "ParticleEmitter" ? layer.Rate !== undefined && layer.Duration === undefined : layer.Lifetime === undefined || layer.Repeat === true;
// Life of a thing that is no particle: { f } from 0 to 1, or null when it is not there.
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
// Uneven dark lines on the ground: arms of three straight pieces each. The same seed gives the same cracks.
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
// A zigzag of straight pieces between two places, with short branches. Values are parts of the way and studs across it.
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
// Everything of the effect at time t. view: { eye, look } for things that turn to the camera. amb: light of the place, 1 by day.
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
// A square bar between two places.
function bar(faces, a, b, wide, colour, glow) {
const way = sub(b, a), middle = mix(a, b, 0.5), length = long(way), axis = cross([0, 1, 0], way), s = long(axis) / length, degrees = (Math.atan2(s, dot([0, 1, 0], way) / length) * 180) / Math.PI;
block(faces, middle, [wide, length + wide * 0.5, wide], colour, { who: 0, glow, turns: s > 1e-4 ? [{ axis, degrees }] : [] });
}
// What a phone pays, counted from the values: one call per emitter and band; solid pieces of one shape and material share one.
const CALLS = { ParticleEmitter: 1, Beam: 1, Arc: 2, Ring: 1, Disc: 1, Ball: 1, Box: 1, Bolt: 1, Pieces: 1, Cracks: 1, Crystals: 2, Highlight: 1, PointLight: 0 };
const CLASSES = Object.keys(CALLS);
const drawCalls = (effect, light = false) => effect.layers.reduce((sum, layer) => sum + (light && layer.extra ? 0 : CALLS[layer.class] ?? 1), 0);
const pictureCount = (effect) => new Set(effect.layers.map((layer) => layer.picture).filter(Boolean)).size;
M["scene"] = { cameras, endless, lifeAt, prepare, crackLines, boltLines, frameAt, CLASSES, drawCalls, pictureCount };
})();
(() => {
// Draws one moment of an effect in plain numbers, without a graphics card.
// Light follows the way of Roblox as measured by others and checked in the research (average error 15 of 255):
// colour = square root of (Color x Color x Brightness), mixed as new x a + old x (1 - a x (1 - LightEmission)); then glow and the tone curve.
const { drawPicture, smaller } = M["pictures"];
const { clamp, cross, dot, sub, times, unit } = M["numbers"];
const { frameAt } = M["scene"];
const tone = (x) => clamp((x * (0.3 * x + 0.4)) / (x * (0.3 * x + 0.38) + 0.12));
const TONE = new Float32Array(4097), BACK = new Float32Array(1025);
for (let i = 0; i <= 4096; i++) TONE[i] = tone((i / 4096) * 16);
for (let i = 0; i <= 1024; i++) { let lo = 0, hi = 60; for (let k = 0; k < 40; k++) { const m = (lo + hi) / 2; if (tone(m) < i / 1024) lo = m; else hi = m; } BACK[i] = lo; }
const toned = (x) => (x >= 16 ? 1 : TONE[Math.round(x * 256)]);
const light = (y) => BACK[Math.round(clamp(y, 0, 0.97) * 1024)]; // the light that shows as y on the screen
const pictures = new Map();
let source = null; // (name) => picture or null: real files of an installed Studio
function useRealPictures(read) { source = read; pictures.clear(); }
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
class View {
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
function draw(scene, view, t, { day = true, effect = true, light: weak = false } = {}) {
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
M["draw"] = { useRealPictures, View, draw };
})();
(() => {
// Reads the table of effects (data/effects.json) and makes one effect ready to draw or to check.
//   const list = readEffects(kitRoot)            the table as written
//   ready(effect, { radius, color, time })       short words written out, colours as numbers, scaled to another radius
// Runs in Node; ready() and its helpers also run in the browser page.
const { PICTURES } = M["pictures"];
const { clamp } = M["numbers"];
const hex = (text) => { const n = parseInt(text.slice(1), 16); return [(n >> 16) & 255, (n >> 8) & 255, n & 255]; };
const isHex = (text) => typeof text === "string" && /^#[0-9a-fA-F]{6}$/.test(text);
// From one colour to the four roles of an effect: pale (hot, near), full, deep (cooling), dark (the end).
function palette(color) {
const [r, g, b] = isHex(color) ? hex(color) : color, mix = (a, z, t) => a + (z - a) * t;
return { pale: [r, g, b].map((c) => mix(c, 255, 0.62)), full: [r, g, b], deep: [r * 0.72, g * 0.62, b * 0.7], dark: [r * 0.3, g * 0.27, b * 0.3] };
}
// "full", "#FF8420" or [[time, colour] ...] as numbers.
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
// Moments with a name: "hit" = the flying thing arrives, "end" = a lasting effect is stopped. Late adds seconds.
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
// Six moments that show an effect best: its own list, or spread over its time (more at the start).
const momentsOf = (effect) => effect.moments ?? [0.03, 0.1, 0.22, 0.42, 0.68, 0.92].map((k) => Math.round(clamp(k) * effect.time * 100) / 100);
M["list"] = { isHex, palette, colourOf, ready, momentsOf };
})();
(() => {
// A small synthesiser: tones, noise, struck and plucked things, a room. Every sound of the kit is made with it (recipes.mjs).
// Runs in Node and in the browser page. No recordings, no samples: what comes out belongs to whoever runs it.
//   const t = new Track(0.4, { seed: 3 });
//   t.tone({ hz: 380, to: 920, time: 0.07, vol: 0.8 });      a pop: a sine that jumps up
//   t.noise({ hz: 2400, q: 1.5, time: 0.03, vol: 0.3 });     a click on top
//   t.done(0.8)  ->  { rate, left, right, loop }             loudest point 0.8, no bump at the start and the end
const { chance, clamp } = M["numbers"];
const RATE = 44100;
const TAU = Math.PI * 2;
const NAMES = { C: 0, D: 2, E: 4, F: 5, G: 7, A: 9, B: 11 };
// "C4" = 261.6 Hz, "F#3", "Bb5"; numbers pass through.
function pitch(note) {
if (typeof note === "number") return note;
const [, letter, sign, octave] = /^([A-G])([#b]?)(-?\d)$/.exec(note);
return 440 * 2 ** ((NAMES[letter] + (sign === "#" ? 1 : sign === "b" ? -1 : 0) + (Number(octave) + 1) * 12 - 69) / 12);
}
// A value over the time of one tone: number, or [[seconds, value] ...] with straight lines between.
const over = (value, t) => {
if (typeof value === "number") return value;
let a = value[0];
for (const b of value) { if (t <= b[0]) return b[0] === a[0] ? b[1] : a[1] + ((b[1] - a[1]) * (t - a[0])) / (b[0] - a[0]); a = b; }
return a[1];
};
// The corner of a saw or square, rounded so that it does not whistle.
const corner = (p, d) => (p < d ? ((p /= d), p + p - p * p - 1) : p > 1 - d ? ((p = (p - 1) / d), p * p + p + p + 1) : 0);
const SINE = Float32Array.from({ length: 4098 }, (_, i) => Math.sin((TAU * i) / 4096)); // reading a table is three times faster than Math.sin
const sine = (p) => { const x = p * 4096, i = x | 0; return SINE[i] + (SINE[i + 1] - SINE[i]) * (x - i); };
const WAVES = {
sine,
triangle: (p) => 1 - 4 * Math.abs(p - 0.5),
saw: (p, d) => 2 * p - 1 - corner(p, d),
square: (p, d) => (p < 0.5 ? 1 : -1) + corner(p, d) - corner((p + 0.5) % 1, d),
};
// Ringing bodies: [times the first tone, strength, how long it rings].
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
// Adds one value; what is longer than a loop goes on at its beginning.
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
// hz to `to` within `glide` seconds. shake = [per second, share], fm = [ratio, depth, fall]: a second tone that bends the first.
// bed = true: sounds through a whole loop without begin and end; hz must then fit into the loop a whole number of times.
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
// Noise through a filter. kind: band, low, high. hz may be a list [[seconds, hz] ...]. bed = true: fills a whole loop without a seam.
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
// Something is struck and rings.
strike(o) {
const body = typeof o.body === "string" ? BODIES[o.body] : o.body ?? BODIES.bell, hz = pitch(o.hz), fall = o.fall ?? 0.5, vol = (o.vol ?? 0.5) / Math.sqrt(body.length);
for (const [ratio, strong, rings] of body) if (hz * ratio < this.rate * 0.45) this.tone({ at: o.at, hz: hz * ratio * (1 + (this.next() - 0.5) * (o.loose ?? 0)), fall: fall * rings, attack: o.attack ?? 0.001, vol: vol * strong, pan: o.pan, phase: this.next() * 0.1 });
return this;
}
// A string: a short burst of noise that runs in a circle and gets softer.
pluck(o) {
const hz = pitch(o.hz), size = Math.max(2, Math.round(this.rate / hz)), ring = Float32Array.from({ length: size }, () => this.next() * 2 - 1), start = Math.round((o.at ?? 0) * this.rate), fall = o.fall ?? 1, n = Math.round(fall * this.rate), soft = o.soft ?? 0.5, keep = 0.001 ** (1 / (fall * hz));
for (let k = 0; k < 2; k++) for (let i = 0; i < size; i++) ring[i] = (ring[i] + ring[(i + 1) % size]) / 2;
for (let i = 0, at = 0; i < n; i++) { const now = ring[at], next = (at + 1) % size; ring[at] = (now * (1 - soft) + ring[next] * soft) * keep; this.put(start + i, now * (o.vol ?? 0.5) * clamp((n - i) / 400), o.pan); at = next; }
return this;
}
// Bubbles, drops: short sines that jump up. count of them between from and until, low to high Hz.
drops({ from = 0, until, count, low = 400, high = 1200, vol = 0.3, fall = 0.07, up = 1.7, wide = 0 }) {
for (let i = 0; i < count; i++) { const hz = low * (high / low) ** this.next(); this.tone({ at: from + (until - from) * this.next(), hz, to: hz * up, time: fall * (0.6 + 0.8 * this.next()), vol: vol * (0.4 + 0.6 * this.next()), pan: (this.next() * 2 - 1) * wide }); }
return this;
}
// A small room: wet = share of the echo, size in seconds until it is gone.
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
// Presses loud parts together: more body for blows and booms.
drive(strong = 2) { for (const lane of this.lanes()) for (let i = 0; i < lane.length; i++) lane[i] = Math.tanh(lane[i] * strong); return this; }
// Takes away what is above hz (warm, dull, behind a wall).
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
// 16 bit WAV, the plainest file Roblox takes (wav, ogg, mp3, flac; at most 20 MB, 7 minutes, 48 kHz).
function wav({ rate, left, right }) {
const lanes = right ? [left, right] : [left], n = left.length, bytes = new Uint8Array(44 + n * lanes.length * 2), view = new DataView(bytes.buffer);
const word = (at, text) => { for (let i = 0; i < text.length; i++) bytes[at + i] = text.charCodeAt(i); };
word(0, "RIFF"); view.setUint32(4, bytes.length - 8, true); word(8, "WAVEfmt "); view.setUint32(16, 16, true); view.setUint16(20, 1, true); view.setUint16(22, lanes.length, true);
view.setUint32(24, rate, true); view.setUint32(28, rate * lanes.length * 2, true); view.setUint16(32, lanes.length * 2, true); view.setUint16(34, 16, true); word(36, "data"); view.setUint32(40, n * lanes.length * 2, true);
for (let i = 0, at = 44; i < n; i++) for (const lane of lanes) { view.setInt16(at, Math.round(clamp(lane[i], -1, 1) * 32767), true); at += 2; }
return bytes;
}
// What a sound is like in numbers, for people and programs that cannot hear it.
function measure({ rate, left, right, loop }) {
const n = left.length, mono = right ? left.map((v, i) => (v + right[i]) / 2) : left;
let sum = 0, peak = 0;
for (const v of mono) { sum += v * v; peak = Math.max(peak, Math.abs(v)); }
// what is left on the speaker of a phone, which plays nothing below about 350 Hz
const c = 1 / (1 + (TAU * 350) / rate); let y1 = 0, x1 = 0, y2 = 0, x2 = 0, left2 = 0;
for (const v of mono) { y1 = c * (y1 + v - x1); x1 = v; const w = c * (y2 + y1 - x2); x2 = y1; y2 = w; left2 += w * w; }
// brightness: middle of the spectrum, from crossings of zero weighted by strength in windows of 10 ms
const size = Math.round(rate * 0.01); let heavy = 0, weight = 0, loudest = 0, loudAt = 0;
for (let i = 0; i + size < n; i += size) { let s = 0, c = 0; for (let k = 1; k < size; k++) { s += mono[i + k] ** 2; if (mono[i + k] >= 0 !== mono[i + k - 1] >= 0) c++; } heavy += s * (c / 2 / 0.01); weight += s; if (s > loudest) { loudest = s; loudAt = i / rate; } }
// the step from the end back to the beginning, measured against the biggest step inside: above 1 a loop would click
let jump = 1e-9; for (let i = 1; i < n; i++) jump = Math.max(jump, Math.abs(mono[i] - mono[i - 1]));
const seam = loop ? Math.abs(mono[0] - mono[n - 1]) / jump : Math.abs(mono[n - 1]);
return { seconds: Math.round((n / rate) * 1000) / 1000, peak: Math.round(peak * 100) / 100, loud: Math.round(Math.sqrt(sum / n) * 1000) / 1000, phone: Math.round(Math.sqrt(left2 / Math.max(sum, 1e-9)) * 100) / 100, bright: Math.round(heavy / Math.max(weight, 1e-9)), loudest: Math.round(loudAt * 1000) / 1000, seam: Math.round(seam * 1000) / 1000 };
}
M["synth"] = { RATE, pitch, BODIES, Track, wav, measure };
})();
(() => {
// How every sound of the kit is made, one function per name. Tones of buttons, rewards and music all come from one scale
// (C major without F and B), so nothing that plays at the same time sounds wrong. v = 0, 1, 2 ... is the variant.
//   import { render } from "./recipes.mjs";   const sound = render("coin", 1);   writeFileSync("coin-2.wav", wav(sound))
// Runs in Node and in the browser page.
const { Track, pitch } = M["synth"];
const pick = (list, v) => list[v % list.length];
const off = (v, step = 0.06) => 1 + [0, step, -step, step * 1.8, -step * 1.7][v % 5]; // variants differ in pitch, a little
// Steps: heel and toe, two short bursts. tune = [what it is made of].
function step(v, { hz, q = 0.8, fall = 0.05, thump = 90, body = 0.5, grain, kind = "band", late = 0.045, air = 0 }) {
const t = new Track(0.32, { seed: 40 + v * 7 }), k = off(v, 0.09);
t.tone({ hz: thump * k, to: thump * 0.55, time: 0.06, vol: body });
t.noise({ hz: hz * k, q, kind, time: fall, vol: 0.6, grain, pink: true });
t.noise({ at: late + v * 0.004, hz: hz * 1.3 * k, q, kind, time: fall * 0.8, vol: 0.42, grain, pink: true });
if (air) t.noise({ at: 0.01, hz: 5200, q: 0.7, time: fall * 1.6, vol: air, grain });
return t.done(0.6);
}
// A swish of air: noise whose middle runs up and down again.
function whoosh(time, low, high, { seed = 5, q = 1.6, peak = 0.7, end = low * 1.2, body = 0, late = 0.45 } = {}) {
const t = new Track(time + 0.05, { seed });
t.noise({ hz: [[0, low], [time * late, high], [time, end]], q, attack: time * late, fall: time * (1 - late) * 1.25, vol: 0.8, pink: true });
if (body) t.tone({ hz: 170, to: 80, time, attack: time * 0.3, vol: body });
return t.done(peak);
}
const bells = (t, notes, { at = 0, gap = 0.09, fall = 0.8, vol = 0.5, body = "bell", pan = 0 } = {}) => (notes.forEach((note, i) => t.strike({ at: at + i * gap, hz: note, fall, vol, body, pan })), t);
const chord = (t, notes, o) => (notes.forEach((note, i) => t.tone(Object.assign({}, o, { hz: note, at: (o.at ?? 0) + i * (o.gap ?? 0) }))), t);
const RECIPES = {
// ------------------------------------------------------------------------------------------------ buttons and windows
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
// ------------------------------------------------------------------------------------------------ rewards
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
// ------------------------------------------------------------------------------------------------ moving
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
// ------------------------------------------------------------------------------------------------ fighting and magic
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
// ------------------------------------------------------------------------------------------------ work and nature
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
// ------------------------------------------------------------------------------------------------ things that go on (loops)
fire: () => { const t = new Track(4, { seed: 340, loop: true }); t.noise({ bed: true, hz: 260, q: 0.6, kind: "low", vol: 0.8, pink: true, swell: (x) => 0.75 + 0.25 * Math.sin(2 * Math.PI * 3 * x) }).noise({ bed: true, hz: 1200, q: 0.6, vol: 0.12, pink: true }); for (let i = 0; i < 46; i++) t.noise({ at: 4 * t.next(), hz: 1800 + 3800 * t.next(), q: 1.6, time: 0.006 + 0.012 * t.next(), vol: 0.7 * t.next() ** 2 }); return t.done(0.5); },
lava: () => { const t = new Track(5, { seed: 341, loop: true }); return t.noise({ bed: true, hz: 170, q: 0.7, kind: "low", vol: 0.9, pink: true, swell: (x) => 0.7 + 0.3 * Math.sin(2 * Math.PI * 2 * x) }).drops({ from: 0, until: 5, count: 26, low: 110, high: 330, vol: 0.5, fall: 0.17, up: 1.9 }).noise({ bed: true, hz: 620, q: 0.6, vol: 0.4, pink: true, swell: (x) => 0.5 + 0.5 * Math.sin(2 * Math.PI * 3 * x) }).done(0.5); },
portal: () => { const t = new Track(6, { seed: 342, loop: true }); for (const [n, vol, beats] of [[882, 0.24, 2], [888, 0.24, 2], [1764, 0.18, 3], [2646, 0.12, 4], [3528, 0.07, 5]]) t.tone({ hz: n / 6, bed: true, vol, wave: "triangle", wobble: [beats / 6, 0.5] }); return t.noise({ bed: true, hz: 1300, q: 2, vol: 0.16, pink: true, swell: (x) => 0.5 + 0.5 * Math.sin(2 * Math.PI * 2 * x) }).done(0.42); },
hum: () => { const t = new Track(3, { seed: 343, loop: true }); for (const [n, vol] of [[180, 0.3], [360, 0.3], [720, 0.2], [1083, 0.14], [1440, 0.06]]) t.tone({ hz: n / 3, bed: true, vol, wobble: [2 / 3, 0.25] }); return t.noise({ bed: true, hz: 420, q: 0.8, vol: 0.12, pink: true }).done(0.38); },
engine: () => { const t = new Track(1.5, { seed: 344, loop: true }); for (let i = 0; i < 42; i++) t.tone({ at: i / 28, hz: 84 + (i % 3) * 5, to: 52, time: 0.05, vol: 0.8 }).noise({ at: i / 28, hz: 900 + (i % 2) * 260, q: 0.7, time: 0.026, vol: 0.9, pink: true }); return t.drive(1.8).dull(2800).done(0.5); },
boost: () => { const t = new Track(2, { seed: 345, loop: true }); return t.noise({ bed: true, hz: 700, q: 0.5, vol: 0.8, pink: true }).noise({ bed: true, hz: 130, q: 0.8, kind: "low", vol: 0.7, pink: true }).noise({ bed: true, hz: 3200, q: 0.6, vol: 0.12 }).done(0.5); },
rain: () => { const t = new Track(8, { seed: 346, stereo: true, loop: true }); for (const pan of [-0.6, 0.6]) t.noise({ bed: true, hz: 5200, q: 0.5, vol: 0.22, pan }).noise({ bed: true, hz: 1500, q: 0.5, vol: 0.25, pink: true, pan }); return t.drops({ from: 0, until: 8, count: 220, low: 900, high: 3200, vol: 0.07, fall: 0.018, up: 1.2, wide: 0.9 }).done(0.4); },
wind: () => { const t = new Track(12, { seed: 347, stereo: true, loop: true }); [[-0.7, 420, 1, 0], [0.7, 520, 2, 1], [0, 240, 1, 2.2]].forEach(([pan, hz, turns, late]) => t.noise({ bed: true, hz, q: 1.3, vol: 0.5, pink: true, pan, swell: (x) => 0.35 + 0.65 * (0.5 + 0.5 * Math.sin(2 * Math.PI * turns * x + late)) ** 2 })); return t.done(0.42); },
};
// ---------------------------------------------------------------------------------------------------- places: six loops of 24 seconds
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
// ---------------------------------------------------------------------------------------------------- two calm pieces of music, 16 bars each
// A phrase answers the one before: the first two bars come back, with another end. Chance only chooses inside of the chord.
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
// Day: 88 beats a minute, C major, a marimba over plucked chords.
"music-day": () => song({ seed: 501, beat: 60 / 88, busy: 0.62, scale: ["G4", "A4", "C5", "D5", "E5", "G5", "A5"],
chords: [["C3", "G3", "E4"], ["A2", "E3", "C4"], ["F3", "C4", "A4"], ["G3", "D4", "B4"], ["C3", "G3", "E4"], ["E3", "B3", "G4"], ["F3", "C4", "A4"], ["G3", "D4", "G4"], ["A2", "E3", "C4"], ["F3", "C4", "A4"], ["C3", "G3", "E4"], ["G3", "D4", "B4"], ["F3", "C4", "A4"], ["G3", "D4", "B4"], ["C3", "G3", "E4"], ["C3", "G3", "C4"]],
lead: (t, at, hz, vol, pan) => t.strike({ at, hz, body: "marimba", fall: 0.7, vol: 0.62 * vol, pan }),
pad: (t, at, note, bar, pan) => { [0, bar * 0.375, bar * 0.75].forEach((late, i) => t.pluck({ at: at + late + 0.012 * (pan + 1), hz: note, fall: 1.4, vol: 0.2 - i * 0.03, soft: 0.6, pan })); t.tone({ at, hz: pitch(note) * 2, attack: bar * 0.3, hold: bar * 0.4, fall: bar * 0.6, vol: 0.022, pan: -pan }); },
bass: (t, at, note, beat) => [0, 2.5].forEach((b) => t.tone({ at: at + b * beat, hz: pitch(note) / 2, attack: 0.01, hold: beat * 0.8, fall: 0.35, vol: 0.34, wave: "triangle" })) }).room({ size: 1.4, wet: 0.24 }).done(0.6),
// Evening: 70 beats a minute, A minor, soft electric piano with long echoes.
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
M["recipes"] = { RECIPES, render };
})();
const { View, draw } = M.draw, { cameras, prepare, drawCalls } = M.scene, { ready, momentsOf } = M.list;
let DATA, kept = new Map();
const body = (thing) => ({ id: "body", radius: 3, time: 1, layers: [], colors: {}, stage: { player: false, thing: [thing], at: [0, 0, 0] } });
function sceneOf(o) {
const key = JSON.stringify([o.tab, o.id, o.change]);
if (!kept.has(key)) {
if (kept.size > 90) kept.clear();
let one, eyes;
if (o.tab === "effects") { one = ready(DATA.effects.find((e) => e.id === o.id), o.change); }
else {
const idle = DATA.motions.find((m) => m.id === "idle"), motion = DATA.motions.find((m) => m.id === (o.tab === "pets" ? o.change.motion ?? "breathe" : o.id)), tools = ["swing", "chop", "dig", "cast", "reel", "hold"];
const thing = o.tab === "pets" ? { kind: "body", figure: DATA.figures.find((f) => f.id === o.id), motion } : { kind: "body", motion, under: motion.joints.legL ? undefined : idle, tool: tools.includes(o.id), crate: o.id === "carry" };
one = body(thing); eyes = o.tab === "pets" ? [{ eye: [2.8, 2.5, -6], look: [0, 1.25, 0], fov: 34 }, { eye: [6.4, 1.9, 0.6], look: [0, 1.25, 0], fov: 34 }] : [{ eye: [6.2, 4.4, -7.6], look: [0, 2.9, 0], fov: 40 }, { eye: [10, 3.6, 0.4], look: [0, 2.9, 0], fov: 38 }];
}
kept.set(key, { scene: prepare(one), eyes, one, views: new Map() });
}
return kept.get(key);
}
onmessage = ({ data: o }) => {
if (o.data) { DATA = o.data; return; }
if (o.sound) { const s = M.recipes.render(o.sound, o.variant ?? 0); postMessage({ job: o.job, sound: s }, [s.left.buffer].concat(s.right ? [s.right.buffer] : [])); return; }
const made = sceneOf(o), name = [o.view, o.wide, o.high].join();
if (!made.views.has(name)) made.views.set(name, new View(Object.assign({}, (made.eyes ?? cameras(made.one.stage, o.wide, o.high))[o.view], { wide: o.wide, high: o.high })));
const t = o.t === "best" ? (o.tab === "effects" ? momentsOf(made.one)[2] : 0.4) : o.t, shot = draw(made.scene, made.views.get(name), t, { day: o.day }), n = o.wide * o.high, full = new Uint8ClampedArray(n * 4);
for (let i = 0; i < n; i++) { full[i * 4] = shot.bytes[i * 3]; full[i * 4 + 1] = shot.bytes[i * 3 + 1]; full[i * 4 + 2] = shot.bytes[i * 3 + 2]; full[i * 4 + 3] = 255; }
postMessage({ job: o.job, wide: o.wide, high: o.high, pixels: full, alive: shot.alive }, [full.buffer]);
};