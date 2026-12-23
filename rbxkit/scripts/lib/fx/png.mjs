// Writes PNG pictures and small letters, without any package.
import * as zlib from "node:zlib"; // crc32 is missing before Node 20.15, and a missing name would stop the whole file

// pixels: r, g, b bytes, row by row
export function png(wide, high, pixels, { level = 6 } = {}) {
  const raw = Buffer.alloc((wide * 3 + 1) * high);
  for (let y = 0; y < high; y++) {
    const to = y * (wide * 3 + 1), from = y * wide * 3;
    raw[to] = 1; // each byte minus its left neighbour: smaller files for soft pictures
    for (let i = 0; i < wide * 3; i++) raw[to + 1 + i] = (pixels[from + i] - (i >= 3 ? pixels[from + i - 3] : 0)) & 255;
  }
  const head = Buffer.alloc(13);
  head.writeUInt32BE(wide, 0); head.writeUInt32BE(high, 4); head[8] = 8; head[9] = 2;
  return Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), part("IHDR", head), part("IDAT", zlib.deflateSync(raw, { level })), part("IEND", Buffer.alloc(0))]);
}
function part(name, data) {
  const body = Buffer.concat([Buffer.from(name, "latin1"), data]), out = Buffer.alloc(body.length + 8);
  out.writeUInt32BE(data.length, 0); body.copy(out, 4); out.writeUInt32BE(crc(body), body.length + 4);
  return out;
}
const TABLE = Array.from({ length: 256 }, (_, n) => { for (let k = 0; k < 8; k++) n = n & 1 ? 0xedb88320 ^ (n >>> 1) : n >>> 1; return n >>> 0; });
function crc(bytes) {
  if (zlib.crc32) return zlib.crc32(bytes) >>> 0;
  let c = 0xffffffff;
  for (const byte of bytes) c = TABLE[(c ^ byte) & 255] ^ (c >>> 8);
  return (c ^ 0xffffffff) >>> 0;
}

// A canvas of bytes for sheets.
export function canvas(wide, high, colour = [18, 18, 20]) {
  const pixels = new Uint8Array(wide * high * 3);
  for (let i = 0; i < pixels.length; i++) pixels[i] = colour[i % 3];
  const put = (x, y, c) => { if (x >= 0 && y >= 0 && x < wide && y < high) pixels.set(c, (y * wide + x) * 3); };
  return {
    wide, high, pixels, put,
    paste(other, x, y) { for (let j = 0; j < other.high; j++) if (y + j >= 0 && y + j < high) pixels.set(other.pixels.subarray(j * other.wide * 3, (j * other.wide + Math.min(other.wide, wide - x)) * 3), ((y + j) * wide + x) * 3); },
    box(x, y, w, h, c) { for (let j = 0; j < h; j++) for (let i = 0; i < w; i++) put(x + i, y + j, c); },
    text(x, y, words, c = [235, 235, 235], big = 1) {
      for (const letter of String(words).toUpperCase()) {
        const rows = LETTERS[letter] ?? LETTERS["?"];
        rows.forEach((row, j) => { for (let i = 0; i < 5; i++) if (row & (16 >> i)) this.box(x + i * big, y + j * big, big, big, c); });
        x += 6 * big;
      }
      return x;
    },
    save: () => png(wide, high, pixels),
  };
}

// 5 x 7 letters: one number per row, five bits.
const FONT = "A0e11111f111111 B1e11111e11111e C0e11101010110e D1e11111111111e E1f10101e10101f F1f10101e101010 G0e11101711110f H1111111f111111 I0e04040404040e J0702020202120c K11121418141211 L1010101010101f M111b1515111111 N11111915131111 O0e11111111110e P1e11111e101010 Q0e11111115120d R1e11111e141211 S0f10100e01011e T1f040404040404 U1111111111110e V11111111110a04 W1111111515150a X11110a040a1111 Y1111110a040404 Z1f01020408101f 00e11131519110e 1040c040404040e 20e11010204081f 31f02040201110e 402060a121f0202 51f101e0101110e 60608101e11110e 71f010204080808 80e11110e11110e 90e11110f01020c .00000000000c0c ,000000000c0408 :000c0c000c0c00 -0000001f000000 +0004041f040400 /00010204081000 %18190204081303 (02040808080402 )08040202020408 >08040201020408 <02040810080402 =00001f001f0000 ?0e110102040004 !04040404040004 '0c040800000000 _0000000000001f".split(" ");
const LETTERS = { " ": [0, 0, 0, 0, 0, 0, 0] };
for (const entry of FONT) LETTERS[entry[0]] = entry.slice(1).match(/../g).map((pair) => parseInt(pair, 16));
