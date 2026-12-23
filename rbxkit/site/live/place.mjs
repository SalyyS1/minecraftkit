// A place of the kit in a page: drawn by the kit's own walk renderer. It moves, changes its light, lets things appear and lets somebody walk.
//   const place = await Place.load(canvas, { file, land }, { detail, moods });  await place.paint((share) => {});  place.start();
import { Bodies } from "../../scripts/lib/look/bodies.mjs";
import { decalImage } from "../../scripts/lib/look/decals.mjs";
import { lightOf, withMood } from "../../scripts/lib/look/light.mjs";
import { wideMesh } from "../../scripts/lib/look/meshes.mjs";
import { lens, Stage } from "../../scripts/lib/look/walk/stage.mjs";
import { Follow, Player } from "../../scripts/lib/look/walk/player.mjs";
import { addFigure, makeWorld } from "../../scripts/lib/look/world.mjs";
import { Bursts } from "./effects.mjs";

export const clamp = (v, a, b) => Math.max(a, Math.min(b, v)), ease = (t) => (t < 0.5 ? 4 * t * t * t : 1 - (2 - 2 * t) ** 3 / 2);
const AWAY = -1e5, wait = () => new Promise((done) => setTimeout(done, 0));
const between = (a, b, t) => { if (typeof a === "number" && typeof b === "number") return a + (b - a) * t; if (Array.isArray(a) && Array.isArray(b) && a.length === b.length) return a.map((v, i) => between(v, b[i], t)); if (a && b && typeof a === "object" && typeof b === "object" && !Array.isArray(a)) return Object.fromEntries(Object.keys(b).map((k) => [k, k in a ? between(a[k], b[k], t) : b[k]])); return t < 0.5 ? a : b; };
const grow = (t) => { const c = 1.35, q = t - 1; return t <= 0 ? 0 : t >= 1 ? 1 : 1 + (c + 1) * q * q * q + c * q * q; }; // comes up a little too far and settles

export async function fetchPacked(address) {
  const answer = await fetch(address); if (!answer.ok) throw new Error(`${address}: ${answer.status}`);
  const bytes = new Uint8Array(await answer.arrayBuffer()); if (bytes[0] !== 0x1f) return bytes; // the server has unpacked it already
  return new Uint8Array(await new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream("gzip"))).arrayBuffer());
}
export function cardName() { try { const gl = document.createElement("canvas").getContext("webgl2"); if (!gl) return null; const e = gl.getExtension("WEBGL_debug_renderer_info"), name = String(gl.getParameter(e ? e.UNMASKED_RENDERER_WEBGL : gl.RENDERER)); gl.getExtension("WEBGL_lose_context")?.loseContext(); return name; } catch { return null; } }

// The stage of the kit with a layer for effects, and with lamps and boards that can wait.
class Scene extends Stage {
  makeSigns() { const plain = this.buffer; this.buffer = (data, ...more) => { const made = plain.call(this, data, ...more); if (!this.words) this.words = { data, made }; return made; }; super.makeSigns(); delete this.buffer; }
  // Boards inside of these boxes lie flat and small until their things are here.
  boardsAway(boxes) { const { gl, words } = this; if (!words || !this.signs) return; const now = words.data.slice(); for (let i = 0; i < now.length; i += 12) if (boxes.some(({ lo, hi }) => [0, 1, 2].every((k) => now[i + k] > lo[k] - 1 && now[i + k] < hi[k] + 1))) { now[i] = 0; now[i + 1] = -1e5; now[i + 2] = 0; } gl.bindBuffer(gl.ARRAY_BUFFER, words.made); gl.bufferSubData(gl.ARRAY_BUFFER, 0, now); }
  floating(cam, view, common, depth, seconds) { super.floating(cam, view, common, depth, seconds); this.bursts ??= new Bursts(this.gl); this.bursts.draw(cam, view); this.now = null; }
}

export class Place {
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
  // soft: the sun stands at the edge of the first picture; without its glare the words beside it can be read.
  lightFor(id) { const light = lightOf(id && this.moods[id] ? withMood(this.base, this.moods[id]) : this.base); return this.soft ? { ...light, rays: null, glare: light.glare * 0.2, disc: { ...light.disc, sun: light.disc.sun * 0.35 } } : light; }

  // Paints walls and measures the sky, a little at a time. Afterwards the things that wait get their places back.
  async paint(say = () => {}, turn = 14) {
    const { stage } = this, all = Math.max(1, stage.left.length);
    while (stage.left.length) { const t = performance.now(); do stage.paint(); while (stage.left.length && performance.now() - t < turn); say(1 - stage.left.length / all); await wait(); }
    this.painted = true; stage.sunMaps = null; this.fresh();
  }
  // Which lamps, smokes and boards belong to things that are here.
  fresh() {
    const { stage, groups, info } = this; stage.ready = this.allReady.filter((r) => !r.e.group || (groups[r.e.group]?.want ?? 1) > 0);
    stage.boardsAway(Object.values(groups).filter((g) => g.waits && !g.want));
    const { gl } = stage, off = new Set(Object.entries(info.lights ?? {}).filter(([name]) => groups[name] && !groups[name].want).flatMap(([, list]) => list));
    stage.lamps.forEach((l, i) => { gl.bindTexture(gl.TEXTURE_2D, stage.lampTable); gl.texSubImage2D(gl.TEXTURE_2D, 0, 1, i, 1, 1, gl.RGBA, gl.FLOAT, new Float32Array([...(off.has(i) ? [0, 0, 0] : l.color), l.kind])); });
    for (const [name, list] of Object.entries(this.clear)) { const here = groups[name]?.want ?? 1; for (const q of list) this.world.parts.place.set(here ? q.place : [0, AWAY, 0], q.i * 3); } stage.clearSorted = "";
    stage.sunMaps = null;
  }
  // Turns the see-through parts of a group around an upright line: the light of a lighthouse.
  sweep(name, a, [x, , z], which = () => true) { const c = Math.cos(a), s = Math.sin(a), { parts } = this.world; if (!this.groups[name]?.want) return; (this.clear[name] ?? []).forEach((q, n) => { if (!which(q, n)) return; const dx = q.place[0] - x, dz = q.place[2] - z; parts.place.set([x + c * dx + s * dz, q.place[1], z - s * dx + c * dz], q.i * 3); for (let k = 0; k < 3; k++) { parts.turn[q.i * 9 + k] = c * q.turn[k] + s * q.turn[6 + k]; parts.turn[q.i * 9 + 6 + k] = -s * q.turn[k] + c * q.turn[6 + k]; } }); this.stage.clearSorted = ""; }
  show(name, yes, { quick = false } = {}) { const g = this.groups[name]; if (!g || g.want === (yes ? 1 : 0)) return false; g.want = yes ? 1 : 0; if (quick || this.still) g.here = g.want; this.put(g); this.fresh(); return true; }
  put(g, { by = [0, 0, 0], tilt = 0, roll = 0, turn = 0, at = null } = {}) {
    const k = g.waits || g.falls ? Math.max(0.0001, grow(g.here)) : 1, foot = at ?? g.foot, c = Math.cos(turn), s = Math.sin(turn), m = this.stage.moving[g.name]; if (!m) return; m.shown = g.here > 0.001;
    this.stage.move(g.name, (parts) => { const list = Object.values(this.order(g.name)); list.forEach((i, n) => { const p = g.home.place[n], t = g.home.turn[n], h = g.home.half[n], x = (p[0] - foot[0]) * k, y = (p[1] - foot[1]) * k, z = (p[2] - foot[2]) * k; for (let q = 0; q < 3; q++) parts.half[i * 3 + q] = Math.max(0.0005, h[q] * k);
      const w = (a, b, d) => { let X = c * a + s * d, Z = -s * a + c * d, Y = b; [Y, Z] = [Y * Math.cos(tilt) - Z * Math.sin(tilt), Y * Math.sin(tilt) + Z * Math.cos(tilt)]; [X, Y] = [X * Math.cos(roll) - Y * Math.sin(roll), X * Math.sin(roll) + Y * Math.cos(roll)]; return [X, Y, Z]; }, [X, Y, Z] = w(x, y, z);
      parts.place.set([foot[0] + X + by[0], foot[1] + Y + by[1], foot[2] + Z + by[2]], i * 3); for (let q = 0; q < 3; q++) { const [a, b, d] = w(t[q], t[3 + q], t[6 + q]); parts.turn[i * 9 + q] = a; parts.turn[i * 9 + 3 + q] = b; parts.turn[i * 9 + 6 + q] = d; } }); });
  }
  // The numbers of the parts of a group in the order of its home.
  order(name) { this.orders ??= {}; if (!this.orders[name]) { const g = this.groups[name], list = this.info.moving?.[name], { parts } = this.world, of = new Set(list ?? g.coin.parts); this.orders[name] = []; for (const s of list ?? g.coin.parts) for (let i = 0; i < parts.count; i++) if (parts.source[i] === s && !(parts.flags[i] & 2)) this.orders[name].push(i); void of; } return this.orders[name]; }

  mood(id, seconds = 0.9) { const to = this.lightFor(id); this.now = id; if (this.still || !this.cam) { this.light = to; this.stage.setLight(to); this.shift = null; return; } this.shift = { from: this.light, to, t: 0, seconds }; }
  // view: { eye, look, fov, aside: [x, y] } aside moves the picture: 0.4 to the right, so that words have room on the left.
  go(view, seconds = 1.6) { this.view = view; if (this.still || !this.cam || seconds <= 0) { this.flight = null; this.cam = null; return; } this.flight = { from: this.cam, t: 0, seconds }; }
  shape(v) {
    const ratio = this.canvas.width / Math.max(1, this.canvas.height), fov = v.fov ?? 55, k = lens(v.eye, v.look, fov, ratio), [ax, ay] = v.aside ?? [0, 0], f = [0, 1, 2].map((i) => k.f[i] - k.r[i] * k.wide * ax - k.u[i] * k.tall * ay), s = this.still ? 0 : (v.drift ?? 1), t = this.clock * 0.13, l = Math.hypot(...v.look.map((q, i) => q - v.eye[i])), sway = Math.min(3.4, l * 0.018) * s, eye = v.eye.map((q, i) => q + k.r[i] * Math.sin(t) * sway + k.u[i] * Math.sin(t * 0.7 + 1) * sway * 0.4);
    const at = v.eye.map((q, i) => q + f[i] * l); return { eye, look: at, fov, focus: v.focus ?? v.look };
  }

  // ---- somebody walks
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
  // How fast it goes decides how fine it is: fewer points first, then no mirror and little grass, at last only a few pictures a second.
  tune(ms) { const { stage } = this; this.speed += (ms - this.speed) * 0.06; if (++this.frames < 45) return; if (this.speed > 23 && stage.scale > 0.5) { stage.scale = Math.max(0.5, stage.scale * 0.84); this.frames = 0; } else if (this.speed > 27 && !this.plain) { this.plain = true; stage.set = { ...stage.set, mirror: 0, corners: false, grass: [38, 10, stage.set.grass[2]] }; this.frames = 0; } else if (this.speed > 110) this.crawls = true; else if (this.speed < 17.4 && stage.scale < stage.set.scale) { stage.scale = Math.min(stage.set.scale, stage.scale * 1.07); this.frames = 8; } }
  fit(most = 1.75) { const box = this.canvas.getBoundingClientRect(), k = Math.min(devicePixelRatio || 1, most), w = Math.max(2, Math.round(box.width * k)), h = Math.max(2, Math.round(box.height * k)); if (this.canvas.width !== w || this.canvas.height !== h) { this.canvas.width = w; this.canvas.height = h; return true; } return false; }
  start(want = () => ({})) {
    if (this.running) return; this.running = true; let last = performance.now(), due = 0;
    const turn = (now) => { if (!this.running) return; requestAnimationFrame(turn); const real = now - last; if (this.crawls && !this.walking && real < 700) return; last = now; const dt = Math.min(0.1, real / 1000 || 0.016); this.step(dt, want()); this.draw(); if (document.visibilityState === "visible" && real < 900) this.tune(real); void due; };
    requestAnimationFrame(turn);
  }
  stop() { this.running = false; }
}
