// Writes PNG and JPEG and reads PNG, with nothing but Node.
//
//   savePng("a.png", { w, h, rgb })            rgb: 3 bytes a pixel
//   saveJpeg("a.jpg", { w, h, rgb }, 82)       quality 1 to 100; returns the size in bytes
//   const { w, h, rgb } = readPng("a.png")     8 bit colour, with or without alpha (alpha is dropped)
import { readFileSync, writeFileSync } from "node:fs";
import { deflateSync, inflateSync } from "node:zlib";

const CRC = Int32Array.from({ length: 256 }, (_, n) => { for (let k = 0; k < 8; k++) n = n & 1 ? 0xedb88320 ^ (n >>> 1) : n >>> 1; return n; });
const crc = (bytes) => { let c = -1; for (let i = 0; i < bytes.length; i++) c = CRC[(c ^ bytes[i]) & 255] ^ (c >>> 8); return (c ^ -1) >>> 0; };
const chunk = (kind, data) => { const out = Buffer.alloc(data.length + 12); out.writeUInt32BE(data.length, 0); out.write(kind, 4, "latin1"); data.copy(out, 8); out.writeUInt32BE(crc(out.subarray(4, data.length + 8)), data.length + 8); return out; };

export function png({ w, h, rgb }) {
  const line = w * 3, all = Buffer.alloc((line + 1) * h), up = new Uint8Array(line), row = Buffer.alloc(line);
  // each row is written as the difference to its neighbours; the kind with the smallest differences wins
  for (let y = 0; y < h; y++) {
    const now = rgb.subarray(y * line, (y + 1) * line);
    let best = Infinity, kind = 0;
    for (const f of [1, 2, 4]) {
      let sum = 0;
      for (let i = 0; i < line; i += 7) { const a = i > 2 ? now[i - 3] : 0, b = up[i], c = i > 2 ? up[i - 3] : 0, v = (now[i] - predict(f, a, b, c)) & 255; sum += v < 128 ? v : 256 - v; }
      if (sum < best) { best = sum; kind = f; }
    }
    for (let i = 0; i < line; i++) { const a = i > 2 ? now[i - 3] : 0, b = up[i], c = i > 2 ? up[i - 3] : 0; row[i] = now[i] - predict(kind, a, b, c); }
    all[y * (line + 1)] = kind; row.copy(all, y * (line + 1) + 1); up.set(now);
  }
  const head = Buffer.alloc(13); head.writeUInt32BE(w, 0); head.writeUInt32BE(h, 4); head[8] = 8; head[9] = 2;
  return Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), chunk("IHDR", head), chunk("IDAT", deflateSync(all, { level: 5 })), chunk("IEND", Buffer.alloc(0))]);
}
function predict(kind, a, b, c) {
  if (kind === 0) return 0;
  if (kind === 1) return a;
  if (kind === 2) return b;
  if (kind === 3) return (a + b) >> 1;
  const p = a + b - c, pa = Math.abs(p - a), pb = Math.abs(p - b), pc = Math.abs(p - c);
  return pa <= pb && pa <= pc ? a : pb <= pc ? b : c;
}
export function savePng(file, image) { const data = png(image); writeFileSync(file, data); return data.length; }

// The same with alpha: { w, h, data } RGBA, as the painters of signs and meshes want it.
export function readPicture(bytes) { const { w, h, rgb, alpha } = readPng(bytes), data = new Uint8ClampedArray(w * h * 4); for (let i = 0; i < w * h; i++) { data[i * 4] = rgb[i * 3]; data[i * 4 + 1] = rgb[i * 3 + 1]; data[i * 4 + 2] = rgb[i * 3 + 2]; data[i * 4 + 3] = alpha ? alpha[i] : 255; } return { w, h, data }; }

export function readPng(file) {
  const data = Buffer.isBuffer(file) ? file : readFileSync(file);
  if (data.length < 33 || data.readUInt32BE(0) !== 0x89504e47) throw new Error("not a PNG file");
  let at = 8, w = 0, h = 0, kind = 2, palette = null, clear = null;
  const parts = [];
  while (at + 8 <= data.length) {
    const size = data.readUInt32BE(at), name = data.toString("latin1", at + 4, at + 8), body = data.subarray(at + 8, at + 8 + size);
    if (name === "IHDR") { w = body.readUInt32BE(0); h = body.readUInt32BE(4); kind = body[9]; if (body[8] !== 8 || body[12] || ![0, 2, 3, 4, 6].includes(kind)) throw new Error("this kind of PNG is not read here"); } else if (name === "IDAT") parts.push(body); else if (name === "PLTE") palette = body; else if (name === "tRNS") clear = body;
    at += size + 12;
  }
  const n = { 0: 1, 2: 3, 3: 1, 4: 2, 6: 4 }[kind], all = inflateSync(Buffer.concat(parts)), line = w * n, now = new Uint8Array(line), up = new Uint8Array(line), rgb = new Uint8Array(w * h * 3), alpha = kind > 3 || (kind === 3 && clear) ? new Uint8Array(w * h) : null;
  for (let y = 0; y < h; y++) {
    const f = all[y * (line + 1)];
    for (let i = 0, o = y * (line + 1) + 1; i < line; i++, o++) now[i] = all[o] + predict(f, i >= n ? now[i - n] : 0, up[i], i >= n ? up[i - n] : 0);
    for (let x = 0; x < w; x++) { const i = y * w + x; for (let c = 0; c < 3; c++) rgb[i * 3 + c] = kind === 3 ? palette?.[now[x] * 3 + c] ?? 0 : now[x * n + (n > 2 ? c : 0)]; if (alpha) alpha[i] = kind === 3 ? clear[now[x]] ?? 255 : now[x * n + n - 1]; }
    up.set(now);
  }
  return { w, h, rgb, alpha };
}

// ---------------------------------------------------------------------------------------------- JPEG, the plain kind (baseline, 4:2:0)
const ZIG = [0, 1, 8, 16, 9, 2, 3, 10, 17, 24, 32, 25, 18, 11, 4, 5, 12, 19, 26, 33, 40, 48, 41, 34, 27, 20, 13, 6, 7, 14, 21, 28, 35, 42, 49, 56, 57, 50, 43, 36, 29, 22, 15, 23, 30, 37, 44, 51, 58, 59, 52, 45, 38, 31, 39, 46, 53, 60, 61, 54, 47, 55, 62, 63];
const LUMA = [16, 11, 10, 16, 24, 40, 51, 61, 12, 12, 14, 19, 26, 58, 60, 55, 14, 13, 16, 24, 40, 57, 69, 56, 14, 17, 22, 29, 51, 87, 80, 62, 18, 22, 37, 56, 68, 109, 103, 77, 24, 35, 55, 64, 81, 104, 113, 92, 49, 64, 78, 87, 103, 121, 120, 101, 72, 92, 95, 98, 112, 100, 103, 99];
const CHROMA = [17, 18, 24, 47, 99, 99, 99, 99, 18, 21, 26, 66, 99, 99, 99, 99, 24, 26, 56, 99, 99, 99, 99, 99, 47, 66, 99, 99, 99, 99, 99, 99].concat(Array(32).fill(99));
// Code tables of the standard (ITU T.81, annex K): how many codes of each length, then the values.
const DC0 = [[0, 1, 5, 1, 1, 1, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0], [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11]], DC1 = [[0, 3, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 0, 0, 0, 0], [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11]];
const hex = (t) => t.match(/../g).map((v) => parseInt(v, 16));
const AC0 = [[0, 2, 1, 3, 3, 2, 4, 3, 5, 5, 4, 4, 0, 0, 1, 125], hex("01020300041105122131410613516107227114328191a1082342b1c11552d1f02433627282090a161718191a25262728292a3435363738393a434445464748494a535455565758595a636465666768696a737475767778797a838485868788898a92939495969798999aa2a3a4a5a6a7a8a9aab2b3b4b5b6b7b8b9bac2c3c4c5c6c7c8c9cad2d3d4d5d6d7d8d9dae1e2e3e4e5e6e7e8e9eaf1f2f3f4f5f6f7f8f9fa")];
const AC1 = [[0, 2, 1, 2, 4, 4, 3, 4, 7, 5, 4, 4, 0, 1, 2, 119], hex("0001020311040521310612415107617113223281081442" + "91a1b1c109233352f0156272d10a162434e125f11718191a262728292a35363738393a434445464748494a535455565758595a636465666768696a737475767778797a82838485868788898a92939495969798999aa2a3a4a5a6a7a8a9aab2b3b4b5b6b7b8b9bac2c3c4c5c6c7c8c9cad2d3d4d5d6d7d8d9dae2e3e4e5e6e7e8e9eaf2f3f4f5f6f7f8f9fa")];
const codes = ([counts, values]) => { const out = []; let code = 0, k = 0; counts.forEach((n, l) => { for (let i = 0; i < n; i++) out[values[k++]] = [code++, l + 1]; code <<= 1; }); return out; };
const COS = Float64Array.from({ length: 64 }, (_, i) => { const u = i >> 3, x = i & 7; return (u ? 0.5 : Math.SQRT1_2 / 2) * Math.cos(((2 * x + 1) * u * Math.PI) / 16); });

export function jpeg({ w, h, rgb }, quality = 82) {
  const scale = quality < 50 ? 5000 / quality : 200 - quality * 2, table = (t) => t.map((v) => Math.max(1, Math.min(255, Math.floor((v * scale + 50) / 100)))), q0 = table(LUMA), q1 = table(CHROMA);
  let out = Buffer.alloc(Math.max(65536, w * h)), size = 0, hold = 0, bits = 0;
  const byte = (v) => { if (size + 4 > out.length) out = Buffer.concat([out, Buffer.alloc(out.length)]); out[size++] = v; }, word = (v) => { byte(v >> 8); byte(v & 255); };
  const put = ([code, length]) => { hold = (hold << length) | code; bits += length; while (bits >= 8) { const v = (hold >> (bits - 8)) & 255; byte(v); if (v === 255) byte(0); bits -= 8; } hold &= (1 << bits) - 1; };
  word(0xffd8); word(0xffe0); word(16); for (const v of [0x4a, 0x46, 0x49, 0x46, 0, 1, 1, 0, 0, 1, 0, 1, 0, 0]) byte(v);
  for (const [i, q] of [[0, q0], [1, q1]]) { word(0xffdb); word(67); byte(i); for (const z of ZIG) byte(q[z]); }
  word(0xffc0); word(17); byte(8); word(h); word(w); byte(3); for (const v of [1, 0x22, 0, 2, 0x11, 1, 3, 0x11, 1]) byte(v);
  for (const [i, t] of [[0, DC0], [0x10, AC0], [1, DC1], [0x11, AC1]]) { word(0xffc4); word(19 + t[1].length); byte(i); t[0].forEach(byte); t[1].forEach(byte); }
  word(0xffda); word(12); byte(3); for (const v of [1, 0, 2, 0x11, 3, 0x11, 0, 63, 0]) byte(v);
  const dc0 = codes(DC0), ac0 = codes(AC0), dc1 = codes(DC1), ac1 = codes(AC1), last = [0, 0, 0], cell = new Float64Array(64), tmp = new Float64Array(64), flat = new Int32Array(64);
  const value = (v) => { const a = Math.abs(v), n = a ? 32 - Math.clz32(a) : 0; return [n, v < 0 ? v + (1 << n) - 1 : v]; };
  const block = (k) => {
    const q = k ? q1 : q0, dc = k ? dc1 : dc0, ac = k ? ac1 : ac0;
    for (let y = 0; y < 8; y++) for (let u = 0; u < 8; u++) { let s = 0; for (let x = 0; x < 8; x++) s += cell[y * 8 + x] * COS[u * 8 + x]; tmp[y * 8 + u] = s; }
    for (let u = 0; u < 8; u++) for (let v = 0; v < 8; v++) { let s = 0; for (let y = 0; y < 8; y++) s += tmp[y * 8 + u] * COS[v * 8 + y]; flat[v * 8 + u] = Math.round(s / q[v * 8 + u]); }
    const [n, v] = value(flat[0] - last[k]); last[k] = flat[0]; put(dc[n]); if (n) put([v, n]);
    let zero = 0, end = 63;
    while (end > 0 && flat[ZIG[end]] === 0) end--;
    for (let i = 1; i <= end; i++) { const c = flat[ZIG[i]]; if (!c) { zero++; continue; } while (zero > 15) { put(ac[0xf0]); zero -= 16; } const [m, x] = value(c); put(ac[zero * 16 + m]); put([x, m]); zero = 0; }
    if (end < 63) put(ac[0]);
  };
  for (let my = 0; my < h; my += 16) for (let mx = 0; mx < w; mx += 16) {
    for (let b = 0; b < 4; b++) { for (let y = 0; y < 8; y++) for (let x = 0; x < 8; x++) { const p = (Math.min(h - 1, my + (b >> 1) * 8 + y) * w + Math.min(w - 1, mx + (b & 1) * 8 + x)) * 3; cell[y * 8 + x] = 0.299 * rgb[p] + 0.587 * rgb[p + 1] + 0.114 * rgb[p + 2] - 128; } block(0); }
    for (const k of [1, 2]) {
      for (let y = 0; y < 8; y++) for (let x = 0; x < 8; x++) {
        let s = 0;
        for (let d = 0; d < 4; d++) { const p = (Math.min(h - 1, my + y * 2 + (d >> 1)) * w + Math.min(w - 1, mx + x * 2 + (d & 1))) * 3; s += k === 1 ? -0.168736 * rgb[p] - 0.331264 * rgb[p + 1] + 0.5 * rgb[p + 2] : 0.5 * rgb[p] - 0.418688 * rgb[p + 1] - 0.081312 * rgb[p + 2]; }
        cell[y * 8 + x] = s / 4;
      }
      block(k);
    }
  }
  if (bits) put([(1 << (8 - bits)) - 1, 8 - bits]);
  word(0xffd9);
  return out.subarray(0, size);
}
export function saveJpeg(file, image, quality = 82) { const data = jpeg(image, quality); writeFileSync(file, data); return data.length; }
