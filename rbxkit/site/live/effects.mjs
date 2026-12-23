// Draws effects of data/effects.json inside of a live place: the same frames as rbx effects, as triangles for the graphics card.
import { frameAt, prepare } from "../../scripts/lib/fx/scene.mjs";
import { ready } from "../../scripts/lib/fx/list.mjs";
import { drawPicture, PICTURES } from "../../scripts/lib/fx/pictures.mjs";

const TILE = 64, NAMES = Object.keys(PICTURES), ACROSS = 4, DOWN = Math.ceil((NAMES.length + 1) / ACROSS);
const VERTEX = `#version 300 es
layout(location=0) in vec3 aPlace; layout(location=1) in vec2 aAt; layout(location=2) in vec4 aColor; uniform mat4 uView; out vec2 vAt; out vec4 vColor;
void main() { vAt = aAt; vColor = aColor; gl_Position = uView * vec4(aPlace, 1.0); }`;
const FRAGMENT = `#version 300 es
precision highp float; in vec2 vAt; in vec4 vColor; uniform sampler2D uPictures; out vec4 color;
void main() { vec4 p = texture(uPictures, vAt); vec3 light = pow(max(p.rgb, 0.0), vec3(2.2)) * vColor.rgb * p.a; color = vec4(light, p.a * vColor.a); }`;
const linear = (v) => Math.max(0, v) ** 2.2;

export class Bursts {
  constructor(gl) {
    this.gl = gl; this.list = []; this.lines = []; this.data = new Float32Array(9 * 30000); this.kept = new Map();
    const made = gl.createProgram(); [VERTEX, FRAGMENT].forEach((text, i) => { const s = gl.createShader(i ? gl.FRAGMENT_SHADER : gl.VERTEX_SHADER); gl.shaderSource(s, text); gl.compileShader(s); if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s)); gl.attachShader(made, s); }); gl.linkProgram(made); this.program = made; this.view = gl.getUniformLocation(made, "uView"); this.pictures = gl.getUniformLocation(made, "uPictures");
    this.buffer = gl.createBuffer(); this.array = gl.createVertexArray(); gl.bindVertexArray(this.array); gl.bindBuffer(gl.ARRAY_BUFFER, this.buffer); gl.bufferData(gl.ARRAY_BUFFER, this.data.byteLength, gl.DYNAMIC_DRAW);
    [[0, 3, 0], [1, 2, 12], [2, 4, 20]].forEach(([at, n, from]) => { gl.enableVertexAttribArray(at); gl.vertexAttribPointer(at, n, gl.FLOAT, false, 36, from); }); gl.bindVertexArray(null);
    // all pictures on one sheet; the last tile is plain white for things without a picture
    const w = TILE * ACROSS, h = TILE * DOWN, sheet = new Uint8Array(w * h * 4);
    [...NAMES, null].forEach((name, n) => { const one = name ? drawPicture(name, TILE).data : null, x0 = (n % ACROSS) * TILE, y0 = Math.floor(n / ACROSS) * TILE; for (let y = 0; y < TILE; y++) for (let x = 0; x < TILE; x++) for (let k = 0; k < 4; k++) sheet[((y0 + y) * w + x0 + x) * 4 + k] = one ? Math.round(Math.min(1, one[(y * TILE + x) * 4 + k]) * 255) : 255; });
    this.sheet = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, this.sheet); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, w, h, 0, gl.RGBA, gl.UNSIGNED_BYTE, sheet); for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_2D, k, v);
  }
  // effect: an entry of data/effects.json; at: the place on the ground; again: starts over when it is through
  play(effect, at, { radius, color, again = false, scale = 1 } = {}) {
    const one = ready(effect, { radius, color }), scene = prepare(one, { seed: 1 + Math.floor(Math.random() * 90) }); const mine = { scene, at, age: 0, time: one.time, again, scale }; this.list.push(mine); return mine;
  }
  stop(one) { this.list = this.list.filter((q) => q !== one); }
  step(dt) { for (const one of this.list) { one.age += dt; if (one.again && one.age > one.time) one.age %= one.time; } this.list = this.list.filter((one) => one.again || one.age <= one.time + 0.4); }
  // A flat line on the ground through places, share 0 to 1 of it: { points: [[x, y, z]], share, wide, rgb }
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
