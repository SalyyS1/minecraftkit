// Plans the pictures of the store page from the world of the game: where the camera stands, who is in the picture and what they do.
// The plan is written into release/shots.json, where the assistant changes it; the renderer of "rbx look" makes the pictures.
//   planShots(scene, land, { colors })   -> { shots: [{ id, promise, eye, look, fov, blur, people: [...] }, ...] }
// A shot: eye and look are places in the world, fov is the opening in degrees, blur 0 to 1 softens what lies far behind the people.
// People: at (feet), turn (0 looks along -z), pose, look (clothes), face, hold { tag | name, size, hand }. Names stand in figure.mjs.
import { Plan } from "../look/views.mjs";
import { lightOf } from "../look/light.mjs";
import { LOOKS } from "./figure.mjs";

const RAD = Math.PI / 180;
const round = (v) => Math.round(v * 100) / 100;
const flat = (a, b) => Math.hypot(a[0] - b[0], a[2] - b[2]);
const angleTo = (from, to) => Math.atan2(-(to[0] - from[0]), -(to[2] - from[2])) / RAD; // the turn with which somebody at "from" looks at "to"
const ahead = (turn, far) => [-Math.sin(turn * RAD) * far, 0, -Math.cos(turn * RAD) * far];
const plus = (a, b, y = 0) => [a[0] + b[0], a[1] + (b[1] ?? 0) + y, a[2] + b[2]];
const gap = (a, b) => Math.abs(((a - b + 540) % 360) - 180);

export class Planner {
  constructor(scene, land) {
    this.scene = scene; this.plan = new Plan(scene, land); this.land = land; this.eyes = this.plan.eyes; this.water = scene.terrain?.water;
    const { sunDir = [0.4, 0.8, 0.4] } = lightOf(scene.lighting);
    this.sun = Math.atan2(-sunDir[0], -sunDir[2]) / RAD; // who looks this way has the sun in the face
    this.start = this.plan.start(); this.mark = this.plan.landmark();
  }
  ground(x, z, near) { const at = this.eyes.floor(x, (near ?? this.start.p[1]) + 14, z, 1, 60); return at?.y ?? null; }
  free(a, b, except = null) { const hit = this.eyes.ray(a, b); return !hit || hit.t > 0.985 || (except && hit.part >= 0 && except.has(hit.part)); }
  inWater(x, z, y) { const level = this.land?.waterAt(x, z) ?? null; return level !== null && level > y + 0.2; }

  // A spot on which people can stand: level enough, dry, nothing over the heads, not in a bush.
  stands(x, z, room = 1.6, near) {
    const y = this.ground(x, z, near);
    if (y === null || this.inWater(x, z, y)) return null;
    for (const [dx, dz] of [[room, 0], [-room, 0], [0, room], [0, -room]]) { const other = this.ground(x + dx, z + dz, y); if (other === null || Math.abs(other - y) > 0.9) return null; }
    const from = [x, y + 0.8, z];
    for (let k = 0; k < 8; k++) { const a = (k * Math.PI) / 4; if (!this.free([x, y + 2.4, z], [x + Math.sin(a) * room, y + 2.4, z + Math.cos(a) * room])) return null; }
    return this.free(from, [x, y + 7, z]) ? [round(x), round(y), round(z)] : null;
  }
  // How good a camera is: sees every wanted point, stands free, has something to look at behind the subject.
  camera(eye, wanted, except) {
    const y = this.ground(eye[0], eye[2], eye[1]);
    if (y !== null && eye[1] < y + 1) return -1;
    for (let k = 0; k < 6; k++) { const a = (k * Math.PI) / 3; if (!this.free(eye, [eye[0] + Math.sin(a) * 1.4, eye[1], eye[2] + Math.cos(a) * 1.4])) return -1; }
    let seen = 0;
    for (const p of wanted) if (this.free(eye, p, except)) seen++;
    return seen / wanted.length;
  }

  // Where a place lies in the picture: 0 to 1 from the left and from the top, null behind the camera.
  seenAt(eye, look, fov, p) {
    const f = [0, 1, 2].map((k) => look[k] - eye[k]), l = Math.hypot(...f), F = f.map((v) => v / l), n = Math.hypot(F[0], F[2]) || 1, R = [-F[2] / n, 0, F[0] / n], U = [R[1] * F[2] - R[2] * F[1], R[2] * F[0] - R[0] * F[2], R[0] * F[1] - R[1] * F[0]], d = [0, 1, 2].map((k) => p[k] - eye[k]), dot = (a) => a[0] * d[0] + a[1] * d[1] + a[2] * d[2], z = dot(F), h = Math.tan((fov * Math.PI) / 360);
    return z < 0.5 ? null : [0.5 + dot(R) / z / h / (32 / 9), 0.5 - dot(U) / z / h / 2];
  }
  // Is a person who stands there well inside the picture? The feet may be cut off, the head not.
  within(eye, look, fov, feet, whole = false) { const a = this.seenAt(eye, look, fov, [feet[0], feet[1] + (whole ? 0 : 2.4), feet[2]]), b = this.seenAt(eye, look, fov, [feet[0], feet[1] + 5.2, feet[2]]); return Boolean(a && b && b[0] > 0.1 && b[0] < 0.9 && a[1] < 0.99 && b[1] > 0.06 && b[1] < 0.8); }

  // How much of the picture is taken by something right in front of the camera (a tree, a wall). 0 is a free view.
  crowded(eye, look, fov, near = 11) {
    const f = [0, 1, 2].map((k) => look[k] - eye[k]), l = Math.hypot(...f), F = f.map((v) => v / l), r = [-F[2], 0, F[0]], n = Math.hypot(...r) || 1, R = r.map((v) => v / n), U = [R[1] * F[2] - R[2] * F[1], R[2] * F[0] - R[0] * F[2], R[0] * F[1] - R[1] * F[0]], h = Math.tan((fov * Math.PI) / 360), w = (h * 16) / 9;
    let hits = 0, all = 0;
    for (let a = -3; a <= 3; a++) for (let b = -1; b <= 2; b++) { const d = [0, 1, 2].map((k) => F[k] + (R[k] * w * a) / 3.4 + (U[k] * h * b) / 2.2), hit = this.eyes.ray(eye, [0, 1, 2].map((k) => eye[k] + d[k] * near)); all++; if (hit) hits++; }
    return hits / all;
  }
  // Does a coin or another small thing hang exactly in front of a person?
  covered(eye, p) {
    this.small ??= ["Coin", "Lamp", "Checkpoint"].flatMap((tag) => this.plan.things(tag)).map((one) => one.p);
    const to = [0, 1, 2].map((k) => p[k] - eye[k]), far = Math.hypot(...to);
    return this.small.some((q) => { const d = [0, 1, 2].map((k) => q[k] - eye[k]), l = Math.hypot(...d); return l < far + 1 && (d[0] * to[0] + d[1] * to[1] + d[2] * to[2]) / (l * far) > Math.cos((far < 20 ? 9 : 5) * RAD); });
  }

  // "Here I want to be": the landmark, and the way to it, with one small figure from behind.
  place() {
    const { mark, start } = this, to = mark ? [(mark.lo[0] + mark.hi[0]) / 2, 0, (mark.lo[2] + mark.hi[2]) / 2] : plus(start.p, start.dir.map((v) => v * 60)), foot = mark ? mark.lo[1] : start.p[1], tall = mark ? Math.max(14, mark.hi[1] - mark.lo[1]) : 20, wide = mark ? Math.max(mark.hi[0] - mark.lo[0], mark.hi[2] - mark.lo[2]) : 20;
    const middle = [to[0], foot + tall * 0.42, to[2]], home = angleTo(to, start.p), far = Math.min(150, Math.max(34, Math.max(tall * 1.75, wide * 1.15) + wide / 2));
    let best = null;
    for (const turn of [0, -14, 14, -28, 28, -45, 45, -65, 65, -90, 90, -130, 130, 180]) for (const k of [1, 0.8, 1.25]) for (const high of [7, 11, 17]) {
      const side = ahead(home + turn, far * k), base = this.ground(to[0] + side[0], to[2] + side[2], foot + 6) ?? foot, eye = [to[0] + side[0], Math.max(base, foot - 4) + high, to[2] + side[2]];
      const points = [[to[0], foot + tall * 0.9, to[2]], middle, [to[0] + wide * 0.35, foot + tall * 0.5, to[2]], [to[0] - wide * 0.35, foot + tall * 0.5, to[2]]], seen = this.camera(eye, points, mark?.parts);
      if (seen <= 0) continue;
      const view = angleTo(eye, to); // the camera looks this way; the sun behind the camera lights what it sees
      const score = seen * 4 - this.crowded(eye, [to[0], foot + tall * 0.34, to[2]], 56, 14) * 4 - gap(home + turn, home) / 90 - gap(view, this.sun + 180) / 120 - (high === 17 ? 0.35 : high === 7 ? 0.1 : 0) - (k === 1 ? 0 : 0.2);
      if (!best || score > best.score) best = { score, eye, view };
    }
    best ??= { eye: plus(start.p, start.dir.map((v) => v * -16), 8), view: angleTo(start.p, to) };
    // the figure stands on the way, a third from the side: best as a whole person, else without feet, else the camera looks lower
    let person = null, look = null;
    for (const [low, whole] of [[0.34, true], [0.34, false], [0, true], [0, false]]) {
      look = [round(to[0]), round(foot + (low ? tall * low : Math.min(tall * 0.34, 16))), round(to[2])];
      for (const near of [15, 18, 13, 22, 27, 34, 42, 50]) for (const side of [5, -5, 7.5, -7.5, 3, -3]) {
        if (person) break;
        const p = plus(plus(best.eye, ahead(best.view, near)), ahead(best.view + 90, side * (near / 15))), spot = this.stands(p[0], p[2], 1, best.eye[1] - 6);
        if (!spot || !this.within(best.eye, look, 56, spot, whole)) continue;
        const body = [4.6, 3, 1.6].map((up) => [spot[0], spot[1] + up, spot[2]]);
        if (body.every((one) => this.free(best.eye, one) && !this.covered(best.eye, one))) person = spot;
      }
      if (person) break;
    }
    look = person ? look : [round(to[0]), round(foot + tall * 0.34), round(to[2])];
    const people = person ? [{ at: person, turn: round(angleTo(person, to)), pose: "walk", look: "sun", face: "smile" }] : [];
    return { id: "place", eye: best.eye.map(round), look, fov: 56, blur: 0, people };
  }

  // The thing the game is about: what one collects, reaches or uses. { p, word, parts }
  aim() {
    for (const [tag, word] of [["Coin", "reach"], ["Goal", "reach"], ["Checkpoint", "jump"], ["Bounce", "jump"], ["Shop", "point"], ["Npc", "point"], ["Door", "run"], ["Lamp", "reach"]]) {
      const list = this.plan.things(tag).filter((one) => one.seen !== false);
      if (list.length) return { tag, word, list };
    }
    return null;
  }

  // "This is what I will do": near, a little from below, the figure large and beside the middle, on its way to the thing.
  action() {
    const aim = this.aim(), back = this.mark ? [(this.mark.lo[0] + this.mark.hi[0]) / 2, 0, (this.mark.lo[2] + this.mark.hi[2]) / 2] : this.start.p, spots = aim ? aim.list.slice(0, 14) : [{ p: plus(this.start.p, this.start.dir.map((v) => v * 14)) }];
    let best = null;
    for (const thing of spots) for (let turn = 0; turn < 360; turn += 30) {
      const y = this.ground(thing.p[0], thing.p[2], thing.p[1]) ?? thing.p[1] - 3, over = thing.p[1] - y;
      if (over > 9) continue;
      const step = plus([thing.p[0], y, thing.p[2]], ahead(turn, -3.5)), feet = this.stands(step[0], step[2], 1, y);
      if (!feet) continue;
      // the camera stands on the far side of the thing, so that the face looks towards us
      for (const off of [34, -34, 52, -52]) {
        const eye = plus(plus(feet, ahead(turn + off, 9.5)), [0, 0, 0], 2.3), head = [feet[0], feet[1] + 4.8, feet[2]], seen = this.camera(eye, [head, [feet[0], feet[1] + 2.5, feet[2]], thing.p]);
        if (seen < 0.6) continue;
        const view = angleTo(eye, feet), behind = angleTo(eye, back), score = seen * 3 - this.crowded(eye, head, 58, 7) * 5 - gap(turn, this.sun) / 110 - gap(view, behind) / 70 - Math.min(flat(eye, back), 120) / 160;
        if (!best || score > best.score) best = { score, thing, turn, feet, eye, off };
      }
    }
    if (!best) return null;
    const { feet, turn, eye, thing } = best, word = aim?.word ?? "run", view = angleTo(eye, feet), beside = ahead(view + (best.off > 0 ? 90 : -90), 1.4);
    return { id: "action", eye: eye.map(round), look: [round(feet[0] + beside[0]), round(feet[1] + 3.7), round(feet[2] + beside[2])], fov: 58, blur: 0.55, people: [{ at: feet, turn: round(turn), pose: word, look: "sea", face: word === "point" ? "smile" : "laugh", ...(best.off > 0 ? { mirror: true } : {}) }], of: aim ? `${aim.tag} ${round(thing.p[0])}, ${round(thing.p[2])}` : "a run" };
  }

  // "My friends and I will laugh here": three people close together, the best of the place behind them.
  friends() {
    const { mark, start } = this, back = mark ? [(mark.lo[0] + mark.hi[0]) / 2, (mark.lo[1] + mark.hi[1]) / 2, (mark.lo[2] + mark.hi[2]) / 2] : plus(start.p, start.dir.map((v) => v * 50)), spots = [];
    for (const far of [16, 24, 34, 46, 60]) for (let turn = 0; turn < 360; turn += 20) { const p = plus(back, ahead(turn, far + (mark ? Math.max(mark.hi[0] - mark.lo[0], mark.hi[2] - mark.lo[2]) / 2 : 0))); spots.push([p[0], p[2], far]); }
    let best = null;
    for (const [x, z, far] of spots) {
      const spot = this.stands(x, z, 3.4, start.p[1]);
      if (!spot) continue;
      const view = angleTo(spot, back);
      for (const off of [0, 24, -24, 44, -44]) {
        const eye = plus(spot, ahead(view + off, -11.5), 4.3), heads = [-2.6, 0, 2.6].map((side) => { const p = plus(spot, ahead(view + off + 90, side)); return [p[0], spot[1] + 4.8, p[2]]; }), seen = this.camera(eye, [...heads, back], mark?.parts);
        if (seen < 0.7) continue;
        const score = seen * 3 - this.crowded(eye, [spot[0], spot[1] + 3.6, spot[2]], 52, 9) * 5 - (heads.some((head) => this.covered(eye, head)) ? 1 : 0) - gap(view + off + 180, this.sun) / 90 - far / 90 - Math.abs(off) / 90;
        if (!best || score > best.score) best = { score, spot, view: view + off, eye };
      }
    }
    if (!best) return null;
    const { spot, view, eye } = best, face = view + 180, row = [["laugh", "berry", "laugh", -3, 26], ["cheer", "sun", "laugh", 0, 0], ["wave", "leaf", "smile", 3.1, -20]];
    return { id: "friends", eye: eye.map(round), look: [spot[0], round(spot[1] + 3.6), spot[2]].map(round), fov: 52, blur: 0.5, people: row.map(([pose, look, mood, side, turned], i) => { const p = plus(plus(spot, ahead(view + 90, side)), ahead(view, i === 1 ? 1.1 : 0)), y = this.ground(p[0], p[2], spot[1]) ?? spot[1]; return { at: [round(p[0]), round(y), round(p[2])], turn: round(face + turned), pose, look, face: mood, ...(pose === "wave" ? { mirror: true } : {}) }; }) };
  }

  // "This is what I want to reach": the goal, the shop or the landmark, seen from low, with somebody who looks up at it.
  reward() {
    const goal = this.plan.things("Goal")[0] ?? this.plan.things("Shop")[0] ?? null, box = goal ? this.plan.box(goal.parts) : null, own = box && box.hi[1] - box.lo[1] > 3 ? { lo: box.lo, hi: box.hi, parts: goal.parts } : this.mark;
    if (!own) return null;
    const to = [0, 1, 2].map((k) => (own.lo[k] + own.hi[k]) / 2), tall = Math.min(60, own.hi[1] - own.lo[1]), wide = Math.max(own.hi[0] - own.lo[0], own.hi[2] - own.lo[2]), far = Math.min(70, Math.max(13, tall * 0.95 + wide * 0.62));
    // as high as possible, but never so steep that the person falls out of the picture below
    const up = (eye) => Math.max(eye[1] + 1, Math.min(own.lo[1] + tall * 0.55, eye[1] + Math.hypot(to[0] - eye[0], to[2] - eye[2]) * 0.34));
    let best = null;
    for (let turn = 0; turn < 360; turn += 18) for (const k of [1, 1.3, 0.8]) {
      const spot = plus(to, ahead(turn, far * k)), y = this.ground(spot[0], spot[2], own.lo[1] + 3);
      if (y === null || Math.abs(y - own.lo[1]) > Math.max(6, tall * 0.4)) continue; // not from a tree or a roof
      const eye = [spot[0], y + 2.6, spot[2]], view = turn + 180, across = ahead(view + 90, wide * 0.32), seen = this.camera(eye, [[to[0], own.lo[1] + tall * 0.9, to[2]], [to[0], own.lo[1] + tall * 0.55, to[2]], [to[0], own.lo[1] + tall * 0.25, to[2]], ...[1, -1].map((s) => [to[0] + across[0] * s, own.lo[1] + tall * 0.45, to[2] + across[2] * s])], own.parts);
      if (seen < 0.6) continue;
      for (const side of [4.2, -4.2]) { const p = plus(plus(eye, ahead(view, 9.6)), ahead(view + 90, side)), feet = this.stands(p[0], p[2], 1, y); if (!feet || !this.within(eye, [to[0], up(eye), to[2]], 62, feet) || !this.free(eye, [feet[0], feet[1] + 4, feet[2]])) continue; const score = seen * 3 - this.crowded(eye, [to[0], own.lo[1] + tall * 0.55, to[2]], 62, 13) * 5 - (this.covered(eye, [feet[0], feet[1] + 4, feet[2]]) ? 0.6 : 0) - gap(view, this.sun + 180) / 80 - (k === 1 ? 0 : 0.3); if (!best || score > best.score) best = { score, eye, view, feet, side }; }
    }
    if (!best) return null;
    const { eye, view, feet, side } = best;
    return { id: "reward", eye: eye.map(round), look: [round(to[0]), round(up(eye)), round(to[2])], fov: 62, blur: 0, people: [{ at: feet, turn: round(angleTo(feet, to) + (side > 0 ? 38 : -38)), pose: "wonder", look: "plum", face: "wow" }], of: goal && own.parts === goal.parts ? goal.name : this.mark?.name, view: round(view) };
  }

  // One face, large, with the thing of the game beside it. It stands on its own small stage and gets a quiet ground behind it,
  // in the colour of the style that differs most from the thing; the clothes differ from both.
  icon({ main = "#2C9FB0", second = "#D9573A", veil = "#10242A" } = {}) {
    const coin = this.plan.things("Coin")[0] ?? null, thing = coin ? hueOf([...coin.parts].map((i) => this.scene.parts[i].rgb).sort((a, b) => strongOf(b) - strongOf(a))[0]) : 45;
    const back = [main, second].sort((a, b) => gap(hueOf(rgbOf(b)), thing) - gap(hueOf(rgbOf(a)), thing))[0], night = (this.scene.lighting?.time ?? 14) < 6 || (this.scene.lighting?.time ?? 14) > 18.2;
    const ground = rich(back);
    const look = Object.entries(LOOKS).filter(([id, one]) => id !== "night" && one.cut !== "cap").map(([id, one]) => [id, Math.min(gap(hueOf(rgbOf(one.shirt)), thing), gap(hueOf(rgbOf(one.shirt)), hueOf(rgbOf(back))))]).sort((a, b) => b[1] - a[1])[0][0];
    return { id: "icon", stage: true, fov: 30, turn: 18, back: night ? blend(ground, veil, 0.35) : ground, glow: blend(ground, "#FFFFFF", night ? 0.42 : 0.66), line: "#FFFFFF", people: [{ pose: coin ? "show" : "cheer", look, face: "laugh", ...(coin ? { hold: { tag: "Coin", size: 1.7, hand: 0 } } : {}) }] };
  }
}

const rgbOf = (text) => [1, 3, 5].map((i) => parseInt(text.slice(i, i + 2), 16) / 255);
const strongOf = ([r, g, b]) => (Math.max(r, g, b) ? (Math.max(r, g, b) - Math.min(r, g, b)) / Math.max(r, g, b) : 0);
const hueOf = ([r, g, b]) => { const m = Math.max(r, g, b), d = m - Math.min(r, g, b); return d < 0.02 ? 0 : 60 * (m === r ? ((g - b) / d + 6) % 6 : m === g ? (b - r) / d + 2 : (r - g) / d + 4); };
// A ground for an icon is a full colour: neither washed out nor so light that a white line is lost on it.
const rich = (text) => { const c = rgbOf(text), m = Math.max(...c), n = Math.min(...c), h = m - n || 1, light = Math.min(0.72, Math.max(0.42, m)); return "#" + c.map((v) => Math.round(light * (1 - Math.max(0.62, h / (m || 1)) * ((m - v) / h)) * 255).toString(16).padStart(2, "0")).join("").toUpperCase(); };
const blend = (a, b, k) => "#" + rgbOf(a).map((v, i) => Math.round((v + (rgbOf(b)[i] - v) * k) * 255).toString(16).padStart(2, "0")).join("").toUpperCase();

export function planShots(scene, land, { promises = {}, colors = {} } = {}) {
  const planner = new Planner(scene, land), shots = [];
  for (const id of ["place", "action", "friends", "reward"]) { const shot = planner[id](); if (shot) shots.push({ id, promise: promises[id] ?? "", ...shot }); }
  shots.push(planner.icon(colors));
  return { about: "Cameras and people for the pictures of the store page. Change anything, then: rbx ship pictures. Places are the ones of the world; turn 0 looks along -z. rbx ship pictures --fresh plans them anew.", shots };
}
