// What stands in the preview pictures: two figures of 5 studs, and small things of blocks (chest, egg, plant, ore ...).
// Only for looking at effects; nothing of this goes into a game. Runs in Node and in the browser page.
import { add, clamp, cross, curve, dot, sub, times, turn, unit } from "./numbers.mjs";
import { creature, mixPoses, person, poseAt } from "./body.mjs";

const SUN = unit([0.45, 0.8, 0.5]);

// One flat side: corners, the way it looks, colour 0 to 1. who = 1 player, 2 the other one, 9 thing.
function side(list, corners, middle, colour, who, glow) {
  let normal = unit(cross(sub(corners[1], corners[0]), sub(corners[2], corners[0])));
  if (dot(normal, sub(corners[0], middle)) < 0) normal = times(normal, -1);
  const shade = glow ? 1 : 0.62 + 0.38 * clamp(dot(normal, SUN));
  list.push({ corners, normal, colour: colour.map((c) => (c / 255) * shade), who, glow });
}
// A block with the middle c, full size s, turned by { axis, degrees, around }.
export function block(list, c, s, colour, { who = 9, glow = 0, turns = [] } = {}) {
  const corner = (x, y, z) => { let p = add(c, [(x * s[0]) / 2, (y * s[1]) / 2, (z * s[2]) / 2]); for (const { axis, degrees, around = c } of turns) p = add(around, turn(sub(p, around), axis, degrees)); return p; };
  let middle = c;
  for (const { axis, degrees, around = c } of turns) middle = add(around, turn(sub(middle, around), axis, degrees));
  for (const [a, b, k] of [[0, 1, 2], [1, 2, 0], [2, 0, 1]]) for (const way of [1, -1]) {
    const at = [[1, 1], [1, -1], [-1, -1], [-1, 1]].map(([u, v]) => { const p = [0, 0, 0]; p[a] = u; p[b] = v; p[k] = way; return corner(...p); });
    side(list, at, middle, colour, who, glow);
  }
}
// A round thing from rings: [[height, radius] ...] around an upright line.
export function round(list, foot, rings, colour, { sides = 10, who = 9, glow = 0, turns = [], colours } = {}) {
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
export const THING_NAMES = Object.keys(THINGS);

// Where the effect plays in the preview: on the other figure 9 studs away, or on the player himself.
export const placeOf = (stage = {}) => stage.at ?? (stage.on === "self" ? [0, 0, 0] : [0, 0, -9]);

// All sides that stand in the picture at time t.
export function still(stage = {}, t = 0) {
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
export function cameras(stage = {}, wide, high) {
  const o = placeOf(stage), yaw = ((stage.yaw ?? 24) * Math.PI) / 180, far = stage.distance ?? 12.5, pitch = (17 * Math.PI) / 180;
  const eye = [Math.sin(yaw) * Math.cos(pitch) * far, 4.5 + Math.sin(pitch) * far, Math.cos(yaw) * Math.cos(pitch) * far];
  const near = stage.close ?? 13;
  return [
    { eye, look: [Math.sin(yaw) * -2, 3.4, -Math.cos(yaw) * 4], wide, high, fov: 70 },
    { eye: add(o, [near * 0.92, stage.eye ?? 3.6, near * 0.38]), look: add(o, [0, stage.look ?? 2.4, 0]), wide, high, fov: 55 },
  ];
}
