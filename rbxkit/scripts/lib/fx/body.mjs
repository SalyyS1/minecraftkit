// Bodies for the preview: a person with elbows and knees, and the pets of data/figures.json, both moved by data/motions.json.
// The sums are the same as in Kit/Client/Motion.luau, so what the sheet shows is what the game does. Runs in Node and in the browser.
import { add, clamp } from "./numbers.mjs";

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
export function poseAt(motion, t, { speed, scale = 1 } = {}) {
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
export const mixPoses = (below, above) => Object.assign({}, below, above); // wave over walk: named joints win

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
export function person(put, pose, { foot = [0, 0, 0], turned = 0, shirt = [60, 112, 184], tool, crate } = {}) {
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
export function creature(put, figure, pose, { foot = [0, 0, 0], turned = 0, size = 1 } = {}) {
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
