// Where the cameras of `rbx look` stand, and what the marks of the world mean (contract: tags and attributes).
// Shared by the picture maker (Node) and the walk page (browser): no imports from Node here.
//
//   const plan = new Plan(scene, land)          scene: scene.json, land: readTerrain(bytes) or null
//   plan.first()                                what a new player sees: { eye, look, fov, figure: { p, turn }, words }
//   plan.marks()                                the View marks of the world, in their order
//   plan.map(960, 540)                          from above, the start at the lower edge, with .labels to write on it
//   plan.around([x, y, z], 40)                  four pictures around a place
//   plan.landmark()                             { name, lo, hi, parts: Set of places in scene.parts, sure } or null
//   plan.things("Coin")                         [{ name, p, attr, parts }] everything with a tag, parts and models alike
//   plan.nameOf(i)                              what a person would call part i: { name, path, key } of its outermost model
import { Bodies } from "./bodies.mjs";

const VIEW = 70, BACK = 12.5, HEAD = 4.5, DOWN = (15 * Math.PI) / 180; // the camera of Roblox at the start: 12.5 studs behind the head, 15 degrees down
const FOLDERS = new Set(["World", "Ground", "Paths", "Buildings", "Plants", "Props", "Lights", "Marks"]);
const add = (a, b, s = 1) => [a[0] + b[0] * s, a[1] + b[1] * s, a[2] + b[2] * s];
const middle = (a, b) => [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2, (a[2] + b[2]) / 2];
const round = (v) => Math.round(v * 10) / 10;

export class Plan {
  constructor(scene, land = null) {
    this.scene = scene; this.land = land; this.groupOf = new Map((scene.groups ?? []).map((g) => [g.id, g]));
    this.outer = new Map(); this.eyes = new Bodies(scene.parts, land, (p) => p.t < 0.5 && p.k !== "truss" && !(p.tags ?? []).length);
  }
  // The outermost model around a part that is one thing (a house, a tree), not half of the world.
  nameOf(i) {
    const p = this.scene.parts[i];
    if (!p.g) return { name: p.n, path: p.path, key: `p${i}` };
    if (!this.outer.has(p.g)) {
      let g = this.groupOf.get(p.g), best = g;
      while (g?.g) { g = this.groupOf.get(g.g); if (g && g.cls === "Model" && g.parts < Math.max(60, this.scene.parts.length * 0.4)) best = g; else break; }
      this.outer.set(p.g, best);
    }
    const g = this.outer.get(p.g);
    return g ? { name: g.n, path: g.path, key: `g${g.id}` } : { name: p.n, path: p.path, key: `p${i}` };
  }
  things(tag) {
    const { parts } = this.scene, out = [];
    parts.forEach((p, i) => { if (p.tags?.includes(tag)) out.push({ name: p.n, path: p.path, p: p.c.slice(0, 3), c: p.c, size: p.s, attr: p.attr ?? {}, parts: this.together(i), seen: p.t < 0.98 }); });
    for (const g of this.groupOf.values()) if (g.tags?.includes(tag)) { const set = this.partsOf(g.id); out.push({ name: g.n, path: g.path, p: g.lo ? middle(g.lo, g.hi) : (g.c ?? [0, 0, 0]).slice(0, 3), c: g.c, lo: g.lo, hi: g.hi, attr: g.attr ?? {}, parts: set, seen: true }); }
    return out;
  }
  together(i) { const p = this.scene.parts[i], own = p.g ? this.nameOf(i) : null; return own && own.key !== `p${i}` && own.name !== "World" ? this.partsOf(Number(own.key.slice(1))) : new Set([i]); }
  partsOf(id) {
    const wanted = new Set([id]);
    for (const g of this.groupOf.values()) if (wanted.has(g.g)) wanted.add(g.id); // groups are written from the outside to the inside
    const set = new Set();
    this.scene.parts.forEach((p, i) => { if (wanted.has(p.g)) set.add(i); });
    return set;
  }
  box(set) { // corners of the visible parts of a set
    const lo = [Infinity, Infinity, Infinity], hi = [-Infinity, -Infinity, -Infinity];
    for (const i of set) { const p = this.scene.parts[i]; if (p.t >= 0.98) continue; for (let k = 0; k < 3; k++) { const r = (Math.abs(p.c[3 + k * 3]) * p.s[0] + Math.abs(p.c[4 + k * 3]) * p.s[1] + Math.abs(p.c[5 + k * 3]) * p.s[2]) / 2; lo[k] = Math.min(lo[k], p.c[k] - r); hi[k] = Math.max(hi[k], p.c[k] + r); } }
    return lo[0] <= hi[0] ? { lo, hi } : null;
  }

  landmark() {
    if (this.mark !== undefined) return this.mark;
    const tagged = this.things("Landmark").filter((t) => this.box(t.parts));
    if (tagged.length) { const t = tagged.sort((a, b) => b.parts.size - a.parts.size)[0]; return (this.mark = { name: t.attr.Name ?? t.attr.Title ?? t.name, path: t.path, parts: t.parts, ...this.box(t.parts), sure: true }); }
    // nobody named one: the tallest model that is no tree and no lamp
    let best = null;
    for (const g of this.groupOf.values()) {
      if (!g.lo || g.parts < 4 || FOLDERS.has(g.n) || /tree|palm|pine|lamp|light|post|cloud|hill|mountain|far|flag/i.test(g.n) || g.parts > this.scene.parts.length * 0.5) continue;
      const tall = g.hi[1] - g.lo[1], wide = Math.max(g.hi[0] - g.lo[0], g.hi[2] - g.lo[2]);
      if (wide > 300) continue;
      const size = tall * Math.sqrt(Math.min(wide, 60));
      if (!best || size > best.size) best = { size, g };
    }
    return (this.mark = best ? { name: best.g.n, path: best.g.path, parts: this.partsOf(best.g.id), lo: best.g.lo, hi: best.g.hi, sure: false } : null);
  }

  ground(x, z, from = 300) { return this.eyes.floor(x, from, z, 1, from + 400)?.y ?? null; }

  start() { // feet and direction of a new player
    if (this.begin) return this.begin;
    const { parts } = this.scene, pad = parts.find((p) => p.tags?.includes("Spawn")) ?? parts.find((p) => p.cls === "SpawnLocation");
    if (pad) {
      const flat = Math.hypot(pad.c[5], pad.c[11]) || 1, dir = [-pad.c[5] / flat, 0, -pad.c[11] / flat], top = pad.c[1] + (Math.abs(pad.c[7]) * pad.s[1]) / 2, under = pad.t > 0.5 ? this.eyes.floor(pad.c[0], pad.c[1], pad.c[2], 3, 12) : null;
      return (this.begin = { p: [pad.c[0], under?.y ?? top, pad.c[2]], dir, sure: true });
    }
    // no spawn: Roblox drops the player over the middle
    const y = this.ground(0, 0) ?? 0;
    return (this.begin = { p: [0, y, 0], dir: [0, 0, -1], sure: false });
  }
  // The camera of Roblox behind somebody who stands at p and looks along dir; it comes closer when something is in the way.
  behind(p, dir, back = BACK, down = DOWN) {
    const head = [p[0], p[1] + HEAD, p[2]], away = [-dir[0] * Math.cos(down) * back, Math.sin(down) * back, -dir[2] * Math.cos(down) * back], hit = this.eyes.ray(head, add(head, away, 1.06)), t = hit && hit.t > 0 ? Math.max(0.12, hit.t * 0.94) : 1;
    return { eye: add(head, away, Math.min(1, t)), look: add(head, dir, 0.01), fov: VIEW, figure: { p, turn: Math.atan2(-dir[0], -dir[2]) }, blocked: t < 0.95 };
  }
  first() { const s = this.start(); return { id: "first", words: "What a new player sees first", ...this.behind(s.p, s.dir), sure: s.sure }; }

  marks() {
    const list = this.scene.parts.filter((p) => p.tags?.includes("View")), order = (p) => Number(p.attr?.Order ?? 99);
    return list.sort((a, b) => order(a) - order(b)).map((p, i) => ({ id: `view-${p.attr?.Order ?? i + 1}`, words: String(p.attr?.Text ?? `View ${i + 1}`), eye: p.c.slice(0, 3), look: [p.c[0] - p.c[5] * 10, p.c[1] - p.c[8] * 10, p.c[2] - p.c[11] * 10], fov: Number(p.attr?.Fov ?? VIEW), ...(Array.isArray(p.attr?.Stands) && Math.hypot(p.attr.Stands[0] - p.c[0], p.attr.Stands[2] - p.c[2]) > 9 ? { figure: { p: p.attr.Stands, turn: Math.atan2(p.c[5], p.c[11]) } } : {}) }));
  }
  around(at, far = 40, high = 0.45) {
    return [0, 1, 2, 3].map((k) => { const a = 0.6 + (k * Math.PI) / 2, eye = [at[0] + Math.sin(a) * far, at[1] + far * high, at[2] + Math.cos(a) * far], hit = this.eyes.ray([at[0], at[1] + 3, at[2]], eye); void hit; return { id: `around-${k + 1}`, words: `Around ${round(at[0])}, ${round(at[1])}, ${round(at[2])} from the ${["south", "east", "north", "west"][k]}`, eye, look: at, fov: 55 }; });
  }

  // The part of the world where things stand, without the sea, far hills and the great plate below.
  extent() {
    if (this.size) return this.size;
    const { parts } = this.scene, xs = [], zs = [], ys = [], first = this.start();
    for (const p of parts) { if (p.t >= 0.98 || p.s[0] * p.s[2] > 40000 || Math.max(...p.s) > 260) continue; xs.push(p.c[0]); zs.push(p.c[2]); ys.push(p.c[1] + p.s[1] / 2); }
    for (const list of [xs, zs, ys]) list.sort((a, b) => a - b);
    const at = (list, t) => list[Math.min(list.length - 1, Math.floor(list.length * t))] ?? 0, cut = parts.length > 150 ? 0.015 : 0, mark = this.landmark();
    const lo = [at(xs, cut), Math.min(first.p[1], at(ys, 0.1)), at(zs, cut)], hi = [at(xs, 1 - cut), Math.max(first.p[1] + 5, at(ys, 1 - cut * 2)), at(zs, 1 - cut)], take = (p) => { for (const k of [0, 2]) { lo[k] = Math.min(lo[k], p[k]); hi[k] = Math.max(hi[k], p[k]); } };
    take(first.p); if (mark && Math.abs(mark.lo[0]) < 2000) { take(mark.lo); take(mark.hi); }
    for (const tag of ["Shop", "Goal", "Zone", "Npc"]) for (const t of this.things(tag)) take(t.p);
    const more = Math.max(6, Math.max(hi[0] - lo[0], hi[2] - lo[2]) * 0.05);
    for (const k of [0, 2]) { lo[k] -= more; hi[k] += more; }
    return (this.size = { lo, hi });
  }
  // From above at an angle. The start lies at the lower edge, so that the picture runs the way a player runs.
  map(w = 960, h = 540) {
    const { lo, hi } = this.extent(), d = this.start().dir, along = Math.abs(d[0]) > Math.abs(d[2]) ? [Math.sign(d[0]), 0, 0] : [0, 0, Math.sign(d[2]) || -1], lean = (56 * Math.PI) / 180, fov = 32, c = middle(lo, hi);
    const f = [along[0] * Math.cos(lean), -Math.sin(lean), along[2] * Math.cos(lean)], r = [-along[2], 0, along[0]], u = [-f[1] * along[0], Math.cos(lean), -f[1] * along[2]], k = h / 2 / Math.tan((fov * Math.PI) / 360);
    c[1] = lo[1];
    // near enough to fill the picture, far enough to show every corner
    let far = 40;
    for (let n = 0; n < 60; n++) {
      const eye = add(c, f, -far); let fits = true;
      for (const x of [lo[0], hi[0]]) for (const y of [lo[1], hi[1]]) for (const z of [lo[2], hi[2]]) { const v = [x - eye[0], y - eye[1], z - eye[2]], deep = v[0] * f[0] + v[1] * f[1] + v[2] * f[2]; if (deep < 1 || Math.abs((v[0] * r[0] + v[2] * r[2]) / deep) * k > w * 0.48 || Math.abs((v[0] * u[0] + v[1] * u[1] + v[2] * u[2]) / deep) * k > h * 0.47) fits = false; }
      if (fits) break;
      far *= 1.07;
    }
    return { id: "map", words: "From above; the start lies at the lower edge", eye: add(c, f, -far), look: c, fov, top: true, labels: this.labels() };
  }
  // Names for the map: what a player looks for. { say, p, kind }
  labels() {
    const out = [], mark = this.landmark(), start = this.start(), put = (say, p, kind) => { if (out.length < 26 && !out.some((l) => l.say === say && Math.hypot(l.p[0] - p[0], l.p[2] - p[2]) < 30)) out.push({ say: String(say).slice(0, 26), p, kind }); };
    put("START", start.p, "start");
    if (mark) put(mark.name, [(mark.lo[0] + mark.hi[0]) / 2, mark.hi[1], (mark.lo[2] + mark.hi[2]) / 2], "landmark");
    for (const [tag, kind, word] of [["Goal", "goal", "Goal"], ["Zone", "zone", "Zone"], ["Shop", "shop", "Shop"], ["Npc", "npc", "Person"]]) for (const t of this.things(tag)) put(t.attr.Name ?? t.attr.Title ?? (tag === "Goal" ? "Goal" : t.attr.Id ?? word), t.hi ? [t.p[0], t.hi[1], t.p[2]] : [t.p[0], t.p[1] + (kind === "zone" ? 0 : 3), t.p[2]], kind);
    const steps = this.things("Checkpoint");
    for (const t of steps) if (steps.length < 30) out.push({ say: String(t.attr.Order ?? ""), p: t.p, kind: "step" });
    for (const t of this.things("Coin").slice(0, 200)) out.push({ say: "", p: t.p, kind: "coin" });
    return out;
  }
}
