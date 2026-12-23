// Pictures of a place without Studio, graphics card or download: a renderer in plain JavaScript.
//
//   const maker = await PictureMaker.open(scene, { quality: "normal" })          scene from readScene() in scene.mjs
//   const picture = await maker.take({ eye: [34, 30, 128], look: [-4, 9, 8], fov: 70 }, { w: 960, h: 540 })
//   picture.rgb (3 bytes a pixel), .w .h, .main (what is in front), .thing(main[i]) says what that is, .dist (1 / depth), .ms
//   maker.setMood(lighting)      the same place in another light, see withMood() in light.mjs
//   maker.close()                ends the helper threads
//
// quality: "quick" (sketch, about a second), "normal", "fine". Results are the same for any number of threads.
import { availableParallelism } from "node:os";
import { Worker } from "node:worker_threads";
import { decalImage } from "./decals.mjs";
import { paintBoard } from "./letters.mjs";
import { lightOf } from "./light.mjs";
import { cloudTile, lin3 } from "./maths.mjs";
import { GROUND_MATERIALS, MATERIALS } from "./materials.mjs";
import { makeGrass } from "./grass.mjs";
import { Painter } from "./paint.mjs";
import { ACROSS, BLADE, DOWN, LAND, MESHED, camera, ownerOf } from "./raster.mjs";
import { patternStore, readyImage } from "./shade.mjs";
import { addFigure, makeWorld } from "./world.mjs";

const QUALITY = {
  quick: { pattern: 128, sun: [1024, 1024], sky: 12, skySize: 128, samples: 6, lampShadows: 3, lampSize: 96, mirror: 0.34, grass: 26000 },
  normal: { pattern: 256, sun: [2048, 1536, 1024], sky: 26, skySize: 256, samples: 11, lampShadows: 10, lampSize: 160, mirror: 0.5, grass: 90000 },
  fine: { pattern: 512, sun: [3072, 2048, 1536], sky: 40, skySize: 320, samples: 18, lampShadows: 16, lampSize: 224, mirror: 0.75, grass: 160000 },
};
export const WATER = 0xffffffff;

const share = (list) => { const out = new list.constructor(new SharedArrayBuffer(Math.max(8, list.byteLength))); out.set(list); return list.byteLength === out.byteLength ? out : out.subarray(0, list.length); };
const room = (Kind, n) => new Kind(new SharedArrayBuffer(n * Kind.BYTES_PER_ELEMENT));

export class PictureMaker {
  static async open(scene, options = {}) { const maker = new PictureMaker(scene, options); await maker.start(); return maker; }

  constructor(scene, options = {}) {
    this.scene = scene; this.options = options; this.quality = QUALITY[options.quality ?? "normal"] ?? QUALITY.normal; this.frames = new Map(); this.maps = new Map();
    const threads = Math.max(1, Math.min(8, options.threads ?? Number(process.env.RBXKIT_THREADS || Math.min(4, availableParallelism()))));
    this.counter = new SharedArrayBuffer(4); this.count = new Int32Array(this.counter); this.painter = new Painter(); this.painter.counter = this.count;
    this.workers = Array.from({ length: threads - 1 }, () => new Worker(new URL("./worker.mjs", import.meta.url), { workerData: { counter: this.counter } }));
    for (const w of this.workers) w.setMaxListeners(0);
  }

  async start() {
    const { scene } = this, world = makeWorld(scene, scene.voxels ?? null, { meshes: scene.meshes ?? null });
    this.land = world.land; this.unknown = world.unknown;
    this.figure = addFigure(world.parts, 0, -1e5, 0); // stands far below until a picture wants it
    const p = world.parts, parts = { count: p.count };
    for (const key of ["place", "turn", "half", "color", "over", "alpha", "shine", "shape", "material", "flags", "studs", "source", "sign", "first"]) parts[key] = share(p[key].subarray(0, p[key].length));
    const meshed = share(Int32Array.from({ length: p.count }, (_, i) => i).filter((i) => p.first[i] >= 0)), pictures = new Map(), meshes = world.meshes.map((m) => { if (m.picture && !pictures.has(m.picture)) pictures.set(m.picture, shareImage(readyImage(m.picture))); return { place: share(m.place), normal: share(m.normal), uv: m.uv && share(m.uv), tint: m.tint && share(m.tint), tri: share(m.tri), size: m.size, picture: pictures.get(m.picture) ?? null, hole: m.hole && { w: m.hole.w, h: m.hole.h, data: share(m.hole.data) } }; });
    const mesh = world.land ? world.land.mesh() : null;
    if (mesh) for (const key of ["place", "normal", "ground", "index"]) mesh[key] = share(mesh[key]);
    this.source = parts.source;
    const sea = world.water ?? {};
    this.sea = { pieces: world.land ? world.land.water() : [], color: lin3(sea.rgb ?? [0.05, 0.33, 0.36]), t: sea.t ?? 0.3, reflect: sea.reflect ?? 1, wave: sea.wave ?? 0.15, speed: sea.speed ?? 10 };
    // signs: every canvas once, smaller when there are many
    const surfaces = world.signs.filter((s) => s.entry.k === "surface").length + world.billboards.length, most = surfaces > 200 ? 128 : surfaces > 60 ? 256 : 512;
    const images = world.signs.map((s) => { const e = s.entry, picture = e.k === "surface" ? (e.items.length ? paintBoard(e, most) : null) : decalImage(e.tex); return picture ? shareImage(readyImage(picture)) : null; });
    const signs = world.signs.map((s) => ({ part: s.part, face: s.face, next: s.next, glow: s.entry.k === "surface" ? s.entry.glow * 0.9 : 0, alpha: s.entry.k === "surface" ? 1 : 1 - s.entry.t, tile: s.entry.tile ?? null }));
    this.boards = world.billboards.map((b) => ({ p: b.p, w: b.size[0], h: b.size[1], top: b.top, glow: b.glow, far: b.far, image: shareImage(readyImage(paintBoard(b.entry, most))) }));
    this.sprites = world.sparks.map((s) => ({ ...s, w: s.size, h: s.size }));
    this.ribbons = world.ribbons;
    this.lamps = world.lamps;
    this.shared = { parts, meshes, meshed, mesh, signs, lamps: world.lamps, colors: world.colors, grassNet: null };
    this.grass = world.grass > 0 && mesh ? { color: lin3(world.colors.Grass ?? [0.44, 0.49, 0.24]), length: world.grass } : null;
    this.painter.setWorld({ ...this.shared });
    for (const w of this.workers) w.postMessage({ world: this.shared });
    // patterns: only the materials this place uses
    const used = new Set(["Plastic", "SmoothPlastic"]);
    for (let i = 0; i < parts.count; i++) used.add(MATERIALS[parts.material[i]]);
    if (mesh) { const seen = new Uint8Array(64); for (let i = 0; i < mesh.ground.length; i++) seen[mesh.ground[i]] = 1; seen.forEach((v, i) => v && i > 1 && GROUND_MATERIALS[i] && used.add(GROUND_MATERIALS[i])); }
    const store = patternStore([...used], this.quality.pattern);
    await this.step({ step: "pattern", store, pieces: store.names.length });
    const look = { store, sky: { n: 256, data: share(cloudTile(256).data) }, signs: images };
    this.painter.setLook(look);
    for (const w of this.workers) w.postMessage({ look });
    this.setMood(scene.lighting);
  }
  setMood(lighting) { this.lighting = lighting; this.lightNow = lightOf(lighting); }

  // One step: all threads take pieces until none is left.
  async step(job) {
    Atomics.store(this.count, 0, 0);
    const waits = this.workers.map((w) => new Promise((done, broken) => { w.once("message", (m) => (m === "done" ? done() : broken(new Error(m.error)))); w.postMessage(job); }));
    this.painter.run(job);
    await Promise.all(waits);
  }

  frame(name, w, h, half) {
    const old = this.frames.get(name);
    if (old && old.w === w && old.h === h) return old;
    const f = { w, h, depth: room(Float32Array, w * h * 4), ids: room(Uint32Array, w * h * 4), color: room(Float32Array, w * h * 3), main: room(Uint32Array, w * h), dist: room(Float32Array, w * h) };
    if (half) { f.hw = Math.ceil(w / 2); f.hh = Math.ceil(h / 2); f.nearZ = room(Float32Array, f.hw * f.hh); for (const k of ["corner", "open", "corner2", "open2"]) f[k] = room(Uint8Array, f.hw * f.hh); f.over = room(Float32Array, w * h * 3); f.out = room(Uint8Array, w * h * 3); }
    this.frames.set(name, f);
    return f;
  }

  // view: { eye, look, fov, figure: { p: [x, y, z], turn }, top }   options: { w, h, moment }
  async take(view, { w = 960, h = 540, moment = 3 } = {}) {
    const t0 = performance.now(), marks = [], mark = (name) => marks.push([name, performance.now()]), q = this.quality, light = view.top ? { ...this.lightNow, density: this.lightNow.density * 0.12, fog: null, rays: null } : this.lightNow, frame = this.frame("main", w, h, true), cam = camera(view.eye, view.look, view.fov ?? 70, w, h), bands = Math.max(4, Math.round(h / 24)), threads = this.workers.length + 1;
    if (view.figure) this.placeFigure(view.figure);
    Object.assign(frame, { cam, figure: Boolean(view.figure), blades: null });
    let net = null;
    if (this.grass && view.grass !== false && !view.top) {
      const made = makeGrass(this.shared.mesh, this.grass.color, this.grass.length, view.eye, 75, q.grass);
      if (made.blades) { net = { place: share(made.place), tone: share(made.tone), blocks: made.blocks, blades: made.blades }; frame.blades = net; }
    }
    this.painter.world.grassNet = net;
    for (const worker of this.workers) worker.postMessage({ grass: { net } });
    mark("grass");
    await this.step({ step: "front", frame: bare(frame), pieces: Math.max(threads, 6) });
    mark("front");
    const maps = this.planMaps(frame, light, view), list = [...maps.sun, ...maps.sky, ...maps.lampList];
    if (list.length) await this.step({ step: "map", maps: list, figure: frame.figure, pieces: list.length });
    mark("maps");
    frame.tiles = this.lampTiles(cam, w, h);
    const base = { light, maps: { sun: maps.sun, sky: maps.sky, lamps: maps.lamps }, moment };
    await this.step({ ...base, step: "corners", frame: bare(frame), samples: q.samples, pieces: bands });
    await this.step({ step: "soften", frame: bare(frame), pieces: bands });
    mark("corners");
    await this.step({ ...base, step: "light", frame: bare(frame), pieces: bands });
    mark("light");
    // the lake that fills most of the picture gets a mirror picture
    const pieces = this.sea.pieces.filter((p) => view.eye[1] > p.y && inView(cam, p)), level = mainLevel(pieces, view.eye);
    let mirror = null;
    if (level !== null && this.sea.reflect > 0.02) {
      mirror = this.frame("mirror", Math.round(w * q.mirror), Math.round(h * q.mirror), false);
      mirror.cam = camera(view.eye, view.look, view.fov ?? 70, mirror.w, mirror.h, level); mirror.figure = frame.figure; mirror.tiles = this.lampTiles(mirror.cam, mirror.w, mirror.h);
      await this.step({ step: "front", frame: bare(mirror), pieces: Math.max(threads, 4) });
      await this.step({ ...base, step: "light", frame: bare(mirror), pieces: Math.max(4, Math.round(mirror.h / 20)) });
    }
    mark("mirror");
    const boards = this.boards.filter((b) => !b.far || far(b.p, view.eye) < b.far);
    await this.step({ ...base, step: "layers", frame: bare(frame), water: pieces, sea: this.sea, mirror: mirror ? { w: mirror.w, h: mirror.h, cam: mirror.cam, color: mirror.color } : null, sprites: this.sprites, boards, strips: this.strips(view.eye), pieces: Math.max(threads, 6) });
    mark("layers");
    const glow = this.glow(frame, light, cam);
    await this.step({ step: "finish", frame: bare(frame), light, glow, pieces: bands });
    mark("finish");
    const times = {};
    let last = t0;
    for (const [name, t] of marks) { times[name] = Math.round(t - last); last = t; }
    return { w, h, rgb: Uint8Array.from(frame.out), main: Uint32Array.from(frame.main), dist: Float32Array.from(frame.dist), cam, view, light, thing: (id) => this.thing(id), ground: (triangle) => this.shared.mesh.ground[this.shared.mesh.index[triangle * 3]], ms: Math.round(performance.now() - t0), times };
  }
  // What a number of picture.main stands for: { kind: "part", part (index in scene.parts), face } or { kind: "sky" | "ground" | "water" | "grass" | "figure" }.
  thing(id) {
    if (id === 0) return { kind: "sky" };
    if (id === WATER) return { kind: "water" };
    if (id >= LAND) return { kind: "ground", triangle: id - LAND };
    if (id >= BLADE) return { kind: "grass" };
    const part = this.source[id >= MESHED ? ownerOf(this.shared, id) : (id - 1) >>> 3];
    return part < 0 ? { kind: "figure" } : { kind: "part", part, face: (id - 1) & 7 };
  }

  placeFigure({ p, turn = 0, walk = 0.5 }) { // the figure is made again at the wanted place and copied over the old one
    const { parts } = this.shared, { from } = this.figure, list = { count: 0, add: (c) => { const i = from + list.count++; parts.place.set(c.slice(0, 3), i * 3); parts.turn.set(c.slice(3), i * 9); return i; } };
    addFigure(list, p[0], p[1], p[2], turn, walk);
  }

  // Where the depth maps look: only at what the picture shows, so that they are sharp there.
  planMaps(frame, light, view) {
    const { w, h, depth, ids, cam } = frame, { r, u, f, k, mx, my, eye } = cam, q = this.quality, pts = [], step = Math.max(4, Math.round(w / 120));
    for (let y = step >> 1; y < h; y += step) for (let x = step >> 1; x < w; x += step) {
      const i = (y * w + x) * 4;
      if (!ids[i]) continue;
      const z = 1 / depth[i], a = ((x + ACROSS[0] - mx) / k) * z, b = ((my - y - DOWN[0]) / k) * z;
      if (z < 6000) pts.push([eye[0] + r[0] * a + u[0] * b + f[0] * z, eye[1] + r[1] * a + u[1] * b + f[1] * z, eye[2] + r[2] * a + u[2] * b + f[2] * z, z]);
    }
    pts.sort((a, b) => a[3] - b[3]);
    const out = { sun: [], sky: [], lamps: this.lamps.map(() => null), lampList: [] };
    if (!pts.length) return out;
    const window = (axes, count, n, least, kind, extra) => {
      let x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity;
      for (let i = 0; i < count; i++) { const p = pts[i], x = p[0] * axes[0][0] + p[1] * axes[0][1] + p[2] * axes[0][2], y = p[0] * axes[1][0] + p[1] * axes[1][1] + p[2] * axes[1][2]; if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y; }
      const size = Math.max(x1 - x0, y1 - y0) * 1.04 + 5, scale = Math.min(1 / least, n / size), wide = n / scale;
      return { kind, n, axes, lo: [(x0 + x1 - wide) / 2, (y0 + y1 - wide) / 2], scale, data: this.map(`${kind}${extra}`, n * n), weight: 1 };
    };
    const at = (part) => Math.max(1, Math.min(pts.length, Math.ceil(pts.length * part)));
    if (light.shadows && light.sun[0] + light.sun[1] + light.sun[2] > 0) {
      const least = 0.045 + light.softness * 0.22, axes = frameOf(light.dir), parts = q.sun.length === 3 ? [0.42, 0.84, 1] : [0.6, 1];
      q.sun.forEach((n, i) => out.sun.push(window(axes, at(parts[i]), n, least * (i + 1), "sun", i)));
    }
    const golden = Math.PI * (3 - Math.sqrt(5));
    for (let i = 0; i < q.sky; i++) {
      const y = 0.1 + 0.9 * ((i + 0.5) / q.sky), s = Math.sqrt(1 - y * y), a = i * golden, map = window(frameOf([Math.cos(a) * s, y, Math.sin(a) * s]), at(view.top ? 1 : 0.94), q.skySize, 0.35, "sky", i);
      map.weight = 0.4 + 0.6 * y; out.sky.push(map);
    }
    const lamps = this.lamps.map((l, i) => ({ i, l, d: far(l.p, eye) })).filter(({ l, d }) => l.shadows && d < 260 + l.range).sort((a, b) => a.d / a.l.range - b.d / b.l.range).slice(0, q.lampShadows);
    for (const { i, l } of lamps) { const n = q.lampSize, m = { kind: "lamp", lamp: i, p: l.p, n, data: this.map(`lamp${i}`, n * n * 6) }; out.lamps[i] = m; out.lampList.push(m); }
    return out;
  }
  map(key, size) { const old = this.maps.get(key); if (old && old.length === size) return old; const made = room(Float32Array, size); this.maps.set(key, made); return made; }

  // For every field of 32 x 32 pixels the lamps that can reach it.
  lampTiles(cam, w, h) {
    const T = 32, nx = Math.ceil(w / T), ny = Math.ceil(h / T), lists = Array.from({ length: nx * ny }, () => []);
    this.lamps.forEach((lamp, n) => {
      const d = [0, 1, 2].map((k) => lamp.p[k] - cam.eye[k]), z = d[0] * cam.f[0] + d[1] * cam.f[1] + d[2] * cam.f[2], x = d[0] * cam.r[0] + d[1] * cam.r[1] + d[2] * cam.r[2], y = d[0] * cam.u[0] + d[1] * cam.u[1] + d[2] * cam.u[2], R = lamp.range;
      if (z + R < 0.2) return;
      let x0 = 0, x1 = nx - 1, y0 = 0, y1 = ny - 1;
      if (z - R > 0.5) {
        const near = z - R, lo = (v) => (v < 0 ? v / near : v / (z + R)), hi = (v) => (v > 0 ? v / near : v / (z + R));
        x0 = Math.floor((cam.mx + lo(x - R) * cam.k) / T); x1 = Math.floor((cam.mx + hi(x + R) * cam.k) / T); y0 = Math.floor((cam.my - hi(y + R) * cam.k) / T); y1 = Math.floor((cam.my - lo(y - R) * cam.k) / T);
      }
      for (let b = Math.max(0, y0); b <= Math.min(ny - 1, y1); b++) for (let a = Math.max(0, x0); a <= Math.min(nx - 1, x1); a++) lists[b * nx + a].push(n);
    });
    const start = new Int32Array(nx * ny + 1), flat = [];
    lists.forEach((l, i) => { for (const n of l) flat.push(n); start[i + 1] = flat.length; });
    return { lamps: Int32Array.from(flat), start };
  }

  strips(eye) { // beams as flat pieces that turn to the camera or stand along their own up
    const out = [];
    for (const b of this.ribbons) for (let i = 1; i < b.points.length; i++) {
      const p = b.points[i - 1], q = b.points[i], t = [0, 1, 2].map((k) => q.p[k] - p.p[k]), len = Math.hypot(...t) || 1e-6, dir = t.map((v) => v / len), to = [0, 1, 2].map((k) => eye[k] - (p.p[k] + q.p[k]) / 2);
      let s = b.face ? [dir[1] * to[2] - dir[2] * to[1], dir[2] * to[0] - dir[0] * to[2], dir[0] * to[1] - dir[1] * to[0]] : b.up;
      const l = Math.hypot(...s) || 1, at = (c, w) => c.p.map((v, k) => v + (s[k] * c.w * w) / 2);
      s = s.map((v) => v / l);
      out.push({ p: p.p, t: dir, len, w0: p.w, w1: q.w, a0: p.a, a1: q.a, c0: p.rgb, c1: q.rgb, glow: b.glow, a: at(p, -1), b: at(p, 1), c: at(q, 1), d: at(q, -1) });
    }
    return out;
  }

  // Light that spills over from very bright places, and rays of the sun; at a quarter of the size and softer.
  glow(frame, light, cam) {
    const { w, h, over } = frame, B = light.bloom, div = 4, gw = Math.ceil(w / div), gh = Math.ceil(h / div), src = new Float32Array(gw * gh * 3), limit = B.threshold, k = light.exposure;
    let any = false, out = null;
    for (let y = 0; y < gh; y++) for (let x = 0; x < gw; x++) {
      let r = 0, g = 0, b = 0, n = 0;
      for (let dy = 0; dy < div; dy++) for (let dx = 0; dx < div; dx++) {
        const px = x * div + dx, py = y * div + dy;
        if (px >= w || py >= h) continue;
        const p = (py * w + px) * 3, m = Math.max(over[p], over[p + 1], over[p + 2]) * k, e = m > limit ? Math.min(1, (m - limit) / m) * Math.min(1, 5 / m) * k : 0;
        if (e > 0) { const q = m / k; r += (over[p] / q) ** 0.4545 * q * e; g += (over[p + 1] / q) ** 0.4545 * q * e; b += (over[p + 2] / q) ** 0.4545 * q * e; } // the halo has the plain colour of the part, not the deep one of its core
        n++;
      }
      const o = (y * gw + x) * 3;
      if (r + g + b > 0) any = true;
      src[o] = r / n; src[o + 1] = g / n; src[o + 2] = b / n;
    }
    if (any && B.intensity > 0) {
      const size = Math.max(1, (B.size / 24) * (h / 540) * 1.9), a = blur(src, gw, gh, size), b = blur(a, gw, gh, size * 2.6), power = B.intensity * 0.55;
      out = new Float32Array(src.length);
      for (let i = 0; i < out.length; i++) out[i] = (a[i] * 0.6 + b[i] * 0.34) * power;
    }
    const { rays } = light, s = light.sunDir, z = s[0] * cam.f[0] + s[1] * cam.f[1] + s[2] * cam.f[2];
    if (rays && rays.intensity > 0.004 && light.day > 0.3 && z > 0.15) {
      const sx = ((cam.mx + ((s[0] * cam.r[0] + s[1] * cam.r[1] + s[2] * cam.r[2]) / z) * cam.k) / w) * gw, sy = ((cam.my - ((s[0] * cam.u[0] + s[1] * cam.u[1] + s[2] * cam.u[2]) / z) * cam.k) / h) * gh, open = new Float32Array(gw * gh), reach = Math.max(gw, gh) * (0.35 + rays.spread * 0.6);
      for (let y = 0; y < gh; y++) for (let x = 0; x < gw; x++) open[y * gw + x] = frame.main[Math.min(h - 1, y * div + 1) * w + Math.min(w - 1, x * div + 1)] === 0 ? 1 : 0;
      out ??= new Float32Array(src.length);
      for (let y = 0; y < gh; y++) for (let x = 0; x < gw; x++) {
        const dx = sx - x, dy = sy - y, fall = Math.max(0, 1 - Math.hypot(dx, dy) / reach);
        if (fall <= 0) continue;
        let sum = 0;
        for (let i = 0; i < 20; i++) { const t = (i + 0.5) / 20, px = Math.round(x + dx * t), py = Math.round(y + dy * t); sum += px >= 0 && py >= 0 && px < gw && py < gh ? open[py * gw + px] : 0.6; }
        const v = (sum / 20) ** 1.5 * fall * fall * rays.intensity * 0.9, o = (y * gw + x) * 3;
        out[o] += v; out[o + 1] += v * 0.94; out[o + 2] += v * 0.8;
      }
    }
    return out ? { w: gw, h: gh, data: share(out) } : null;
  }

  async close() { await Promise.all(this.workers.map((w) => w.terminate())); this.workers = []; }
}

// Only what the threads need of a frame.
const FRAME = ["w", "h", "depth", "ids", "color", "main", "dist", "over", "out", "hw", "hh", "nearZ", "corner", "open", "corner2", "open2", "cam", "figure", "blades", "tiles"];
const bare = (f) => Object.fromEntries(FRAME.map((key) => [key, f[key]]));
const far = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]);
const shareImage = (image) => ({ w: image.w, h: image.h, levels: image.levels.map((l) => ({ w: l.w, h: l.h, data: share(l.data) })) });
// Three directions at right angles, the last one is z.
function frameOf(z) {
  const l = Math.hypot(...z), Z = z.map((v) => v / l), up = Math.abs(Z[1]) > 0.99 ? [0, 0, -1] : [0, 1, 0], x = [up[1] * Z[2] - up[2] * Z[1], up[2] * Z[0] - up[0] * Z[2], up[0] * Z[1] - up[1] * Z[0]], n = Math.hypot(...x), X = x.map((v) => v / n);
  return [X, [Z[1] * X[2] - Z[2] * X[1], Z[2] * X[0] - Z[0] * X[2], Z[0] * X[1] - Z[1] * X[0]], Z];
}
// A flat piece of water: is any part of it in front of the eye and inside of the four sides?
function inView(cam, p) {
  const c = [[p.x0, p.z0], [p.x1, p.z0], [p.x1, p.z1], [p.x0, p.z1]].map(([x, z]) => { const d = [x - cam.eye[0], p.y - cam.eye[1], z - cam.eye[2]]; return [cam.r, cam.u, cam.f].map((a) => d[0] * a[0] + d[1] * a[1] + d[2] * a[2]); }), sx = cam.mx / cam.k, sy = cam.my / cam.k;
  return c.some((v) => v[2] > 0.1) && c.some((v) => v[0] < sx * v[2]) && c.some((v) => v[0] > -sx * v[2]) && c.some((v) => v[1] < sy * v[2]) && c.some((v) => v[1] > -sy * v[2]);
}
function mainLevel(pieces, eye) {
  const sum = new Map();
  for (const p of pieces) { const d = 30 + Math.hypot(Math.max(p.x0 - eye[0], 0, eye[0] - p.x1), Math.max(p.z0 - eye[2], 0, eye[2] - p.z1)); sum.set(p.y, (sum.get(p.y) ?? 0) + Math.min(40000, (p.x1 - p.x0) * (p.z1 - p.z0)) / d); }
  let best = null, most = 0;
  for (const [y, v] of sum) if (v > most) { most = v; best = y; }
  return best;
}
function blur(src, w, h, radius) { // along, then down, with a bell curve
  const n = Math.max(1, Math.min(40, Math.ceil(radius * 2.2))), k = Array.from({ length: n + 1 }, (_, i) => Math.exp(-(i * i) / (2 * radius * radius))), sum = k[0] + 2 * k.slice(1).reduce((a, b) => a + b, 0), tmp = new Float32Array(src.length), out = new Float32Array(src.length);
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) for (let c = 0; c < 3; c++) { let s = src[(y * w + x) * 3 + c] * k[0]; for (let i = 1; i <= n; i++) s += (src[(y * w + Math.max(0, x - i)) * 3 + c] + src[(y * w + Math.min(w - 1, x + i)) * 3 + c]) * k[i]; tmp[(y * w + x) * 3 + c] = s / sum; }
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) for (let c = 0; c < 3; c++) { let s = tmp[(y * w + x) * 3 + c] * k[0]; for (let i = 1; i <= n; i++) s += (tmp[(Math.max(0, y - i) * w + x) * 3 + c] + tmp[(Math.min(h - 1, y + i) * w + x) * 3 + c]) * k[i]; out[(y * w + x) * 3 + c] = s / sum; }
  return out;
}
