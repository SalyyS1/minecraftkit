// Draws a place with the graphics card (WebGL2) for the walk page. World, light and patterns come from the same files as the pictures of rbx look.
//
//   const stage = new Stage(canvas, world, { detail: 2 })     world from makeWorld(); detail 0 (phone) to 3
//   while (stage.paint()) await nextFrame();                    patterns, open sky and lamp shadows, a little at a time
//   stage.setLight(light)                                       light from lightOf()
//   stage.draw({ eye, look, fov }, seconds, { feet })           one picture on the canvas
//   stage.photo({ eye, look, fov }, 320, 180)                   the same as RGBA bytes, for the map and the buttons
//   stage.move(name, frames)                                    new places of a moving group, see movers in the constructor
import { lampCells } from "./cells.mjs";
import { cloudTile, lin3, toShown } from "../maths.mjs";
import { FORCE, GROUND_MATERIALS, MATERIALS, materialFacts, paintMaterial } from "../materials.mjs";
import { SHADERS, LAMP_TILE } from "./shaders.mjs";
import { solid } from "../solids.mjs";
import { CASTS, CLEAR, FACE_AXES, FACES, GLOWS, STUDS, readySparks, sparksAt } from "../world.mjs";
import { paintBoard } from "../letters.mjs";

const BROKEN = new Set(["Rock", "Slate", "Basalt", "Limestone", "Sandstone", "Glacier"]), STRIDE = 48, CELL = 96, SIDES = [0, 0, 0, 20, 20, 20], FAR = 7000, NEAR = 0.3;
export const DETAIL = [
  { name: "low", scale: 0.75, samples: 0, sun: [1024, 1024], mirror: 0, corners: false, grass: [42, 11, 0.4], pattern: 128, atlas: 1024, dirs: 12 },
  { name: "middle", scale: 1, samples: 2, sun: [1536, 1536, 1024], mirror: 0, corners: false, grass: [58, 14, 0.7], pattern: 256, atlas: 2048, dirs: 18 },
  { name: "high", scale: 1, samples: 4, sun: [2048, 2048, 1536], mirror: 0.5, corners: true, grass: [76, 17, 1], pattern: 256, atlas: 2048, dirs: 24 },
];

// ---------------------------------------------------------------------------------------------- small helpers for matrices (columns first)
export const times = (a, b) => { const o = new Float32Array(16); for (let c = 0; c < 4; c++) for (let r = 0; r < 4; r++) o[c * 4 + r] = a[r] * b[c * 4] + a[4 + r] * b[c * 4 + 1] + a[8 + r] * b[c * 4 + 2] + a[12 + r] * b[c * 4 + 3]; return o; };
export function lens(eye, look, fov, ratio, near = NEAR, far = FAR) {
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
export function turnOf(t, o = 0) { // three rows of a turn as four numbers
  const a = t[o], b = t[o + 1], c = t[o + 2], d = t[o + 3], e = t[o + 4], f = t[o + 5], g = t[o + 6], h = t[o + 7], i = t[o + 8], s = a + e + i; let x, y, z, w;
  if (s > 0) { const k = Math.sqrt(s + 1) * 2; w = k / 4; x = (h - f) / k; y = (c - g) / k; z = (d - b) / k; } else if (a > e && a > i) { const k = Math.sqrt(1 + a - e - i) * 2; w = (h - f) / k; x = k / 4; y = (b + d) / k; z = (c + g) / k; } else if (e > i) { const k = Math.sqrt(1 + e - a - i) * 2; w = (c - g) / k; x = (b + d) / k; y = k / 4; z = (f + h) / k; } else { const k = Math.sqrt(1 + i - a - e) * 2; w = (d - b) / k; x = (c + g) / k; y = (f + h) / k; z = k / 4; }
  return [x, y, z, w];
}

export class Stage {
  // moving: { name: [numbers in world.parts] } groups that get new places while the page runs (the player, coins, platforms)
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

  // -------------------------------------------------------------------------------------------- plumbing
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
  // list: [place, count, offset, 0 numbers | 1 bytes as 0 to 1 | 2 whole bytes]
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

  // -------------------------------------------------------------------------------------------- what is drawn
  makeParts(moving) {
    const { gl, world, world: { parts } } = this, group = new Int32Array(parts.count).fill(-1), names = Object.keys(moving);
    names.forEach((name, g) => { for (const i of moving[name]) group[i] = g; });
    this.bodies = SIDES.map((sides, shape) => { const s = solid(shape, sides), out = new Float32Array(s.tri.length * 4); for (let t = 0; t < s.tri.length; t++) { const v = s.tri[t] * 3; out.set([s.place[v], s.place[v + 1], s.place[v + 2], s.face[(t / 3) | 0]], t * 4); } return { buffer: this.buffer(out), count: s.tri.length }; });
    for (const { place, tri, tone } of world.meshes) { // shapes from files: the last number says 8, or 16 and the colour of the triangle
      const out = new Float32Array(tri.length * 4); for (let t = 0; t < tri.length; t++) { const v = tri[t] * 3, k = t - (t % 3); out.set([place[v], place[v + 1], place[v + 2], tone ? 16 + tone[k] * 4096 + tone[k + 1] * 64 + tone[k + 2] : 8], t * 4); }
      this.bodies.push({ buffer: this.buffer(out), count: tri.length });
    }
    const write = (list) => { const data = new ArrayBuffer(Math.max(1, list.length) * STRIDE), f = new Float32Array(data), b = new Uint8Array(data); list.forEach((i, n) => this.writePart(f, b, n, i)); return data; };
    // things that stand still, sorted into fields of 96 studs, those with a shadow first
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
  // Grass in fields of 16 studs; a field is filled when the player comes near.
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

  // Signs, pictures on parts and floating words share one large picture.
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
    // the lamps whose shadows count most get a place on the shared map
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

  // Patterns are painted one by one; until then a surface shows its mean colour.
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

  // How much of the sky every place sees: a net of points over the world, filled by looking at it from many sides.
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
    // for the shader the net runs x, z, y: layers lie on top of each other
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
  // Which points of the net lie inside of a part or in the ground: they are left out of the mean.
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

  // Only depth: everything that throws a shadow. box: leave out what lies outside of it.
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

  // -------------------------------------------------------------------------------------------- light
  setLight(light) {
    const L = light, fog = L.fog; this.light = L; this.sunMaps = null; this.sunAt = null;
    this.lightInfo = {
      uSunDir: L.sunDir, uDir: L.dir, uSun: L.sun, uBack: L.back, uAmbient: L.ambient, uOutdoor: L.outdoor, uEnv: L.env, uMean: L.mean, uColor: L.color, uDecay: L.decay, uAir: L.dust, uFog: fog ? fog.color : L.air, uCloudColor: L.clouds?.color ?? [1, 1, 1],
      uDay: [L.day, L.night, L.dusk, L.band], uHaze: [L.density, L.hazy, L.glare, fog ? 1 : 0], uDisc: [L.disc.sun, L.disc.moon, L.disc.shown ? 1 : 0, L.exposure], uCloud: [L.clouds ? 1 : 0, L.clouds?.cover ?? 0, L.clouds?.density ?? 0, L.envSpecular], uShadows: L.shadows ? 1 : 0,
    };
    this.fogRange = [fog?.near ?? 0, fog?.far ?? 1e5, L.disc.stars, 0];
  }
  // Three maps around the player: sharp near, wide far. They stay as long as nobody moves far and nothing in them moves.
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

  // -------------------------------------------------------------------------------------------- one picture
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
    // what the water mirrors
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
    // light that spills over from bright places
    const steps = []; let from = copy; gl.disable(gl.DEPTH_TEST);
    for (let i = 0; i < 3; i++) { const w = Math.max(2, W >> (i + 2)), h = Math.max(2, H >> (i + 2)), a = this.target(`${name}-glow${i}a`, w, h), b = this.target(`${name}-glow${i}b`, w, h); this.into(a); if (i === 0) this.screen("bright", { uFrom: from.color, uGlow: [L.bloom.threshold, L.exposure, 0, 0], uStep: [1 / W * 2, 1 / H * 2] }); else this.screen("blur", { uFrom: from.color, uStep: [0, 0], uKeep: 1 }); const wide = Math.max(0.8, L.bloom.size / 24); this.into(b); this.screen("blur", { uFrom: a.color, uStep: [wide / w, 0], uKeep: 1 }); this.into(a); this.screen("blur", { uFrom: b.color, uStep: [0, wide / h], uKeep: 1 }); steps.push(a); from = a; }
    const s = L.sunDir, z = s[0] * cam.f[0] + s[1] * cam.f[1] + s[2] * cam.f[2], rays = L.rays && z > 0.15 && L.day > 0.3 && this.detail ? [L.rays.intensity, 0.35 + L.rays.spread * 0.6, W / H, 0] : [0, 1, 1, 0], tones = L.colors.slice(0, 3), tone = new Float32Array(12), tint = new Float32Array(12); tones.forEach((c, i) => { tone.set([c.brightness, c.contrast, c.saturation, 0], i * 4); tint.set([...c.tint, 1], i * 4); });
    this.into(into); if (!into) gl.viewport(0, 0, this.canvas.width, this.canvas.height);
    this.screen("finish", { uFrom: copy.color, uDepth: copy.depth, uBloomA: steps[0].color, uBloomB: steps[1].color, uBloomC: steps[2].color, uLook: [L.exposure, L.bloom.intensity * 0.55, L.retro ? 1 : 0, fade], uTone: tone, uTint: tint, uTones: tones.length, uRays: rays, uSunAt: z > 0 ? [((s[0] * cam.r[0] + s[1] * cam.r[1] + s[2] * cam.r[2]) / z / cam.wide) * 0.5 + 0.5, ((s[0] * cam.u[0] + s[1] * cam.u[1] + s[2] * cam.u[2]) / z / cam.tall) * 0.5 + 0.5] : [0, 0] }); gl.enable(gl.DEPTH_TEST);
    this.lightInfo = keep;
  }
  // A picture for a button or the map: RGBA from the top row down.
  photo(view, w, h, options = {}) {
    const { gl } = this, into = this.target("shot", w, h, { bytes: true }), data = new Uint8Array(w * h * 4), out = new Uint8ClampedArray(w * h * 4), old = this.patient; this.patient = true; this.sunMaps = null; this.render(view, options.seconds ?? 3, w, h, into, options); this.patient = old; this.sunMaps = null;
    gl.bindFramebuffer(gl.FRAMEBUFFER, into.frame); gl.readPixels(0, 0, w, h, gl.RGBA, gl.UNSIGNED_BYTE, data); for (let y = 0; y < h; y++) out.set(data.subarray((h - 1 - y) * w * 4, (h - y) * w * 4), y * w * 4); for (let i = 3; i < out.length; i += 4) out[i] = 255; return out;
  }
}
const PART = [[1, 3, 0, 0], [2, 4, 12, 0], [3, 3, 28, 0], [4, 4, 40, 1], [5, 4, 44, 2]];
