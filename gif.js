// Writes animated GIF files in the browser. Frames are ImageData of the same size; the answer is a Blob.
// One palette for the whole film (median cut), and only the pixels that change are stored, so files stay small.

function palette(frames, size) {
  const seen = new Map();
  for (const { data } of frames) for (let i = 0; i < data.length; i += 4 * 7) {      // every seventh pixel is enough to know the colours
    const key = data[i] >> 3 << 10 | data[i + 1] >> 3 << 5 | data[i + 2] >> 3;
    seen.set(key, (seen.get(key) || 0) + 1);
  }
  let boxes = [[...seen].map(([k, n]) => [(k >> 10 & 31) * 8 + 4, (k >> 5 & 31) * 8 + 4, (k & 31) * 8 + 4, n])];
  const spread = box => [0, 1, 2].map(c => Math.max(...box.map(p => p[c])) - Math.min(...box.map(p => p[c])));
  while (boxes.length < size) {
    let best = -1, score = 0;
    boxes.forEach((box, i) => { const s = box.length > 1 ? Math.max(...spread(box)) * Math.sqrt(box.reduce((a, p) => a + p[3], 0)) : 0; if (s > score) { score = s; best = i; } });
    if (best < 0) break;
    const box = boxes[best], wide = spread(box), axis = wide.indexOf(Math.max(...wide));
    box.sort((a, b) => a[axis] - b[axis]);
    const half = box.reduce((a, p) => a + p[3], 0) / 2;
    let cut = 0, sum = 0;
    while (cut < box.length - 1 && (sum += box[cut][3]) < half) cut++;
    cut = Math.max(1, cut);
    boxes.splice(best, 1, box.slice(0, cut), box.slice(cut));
  }
  return boxes.map(box => { const n = box.reduce((a, p) => a + p[3], 0); return [0, 1, 2].map(c => Math.round(box.reduce((a, p) => a + p[c] * p[3], 0) / n)); });
}

function squeeze(pixels, bits) {                                                    // LZW as GIF wants it
  const out = [], clear = 1 << bits, stop = clear + 1;
  let width = bits + 1, next = stop + 1, hold = 0, held = 0, table = new Map(), code = pixels[0];
  const put = c => { hold |= c << held; held += width; while (held > 7) { out.push(hold & 255); hold >>= 8; held -= 8; } };
  put(clear);
  for (let i = 1; i < pixels.length; i++) {
    const key = code << 8 | pixels[i], known = table.get(key);
    if (known !== undefined) { code = known; continue; }
    put(code);
    if (next < 4096) { table.set(key, next); if (next++ === 1 << width) width++; }
    else { put(clear); table = new Map(); next = stop + 1; width = bits + 1; }
    code = pixels[i];
  }
  put(code);
  put(stop);
  if (held) out.push(hold & 255);
  return out;
}

export async function gif(frames, delay, progress = () => {}) {
  const { width, height } = frames[0], colours = palette(frames, 255), near = new Map(), parts = [];
  const word = n => [n & 255, n >> 8], table = new Uint8Array(768);
  colours.forEach((c, i) => table.set(c, i * 3));
  parts.push(new Uint8Array([...'GIF89a'].map(c => c.charCodeAt(0)).concat(word(width), word(height), [0xf7, 0, 0])), table);
  parts.push(new Uint8Array([0x21, 0xff, 11, ...[...'NETSCAPE2.0'].map(c => c.charCodeAt(0)), 3, 1, 0, 0, 0]));
  const index = (r, g, b) => {
    const key = r >> 2 << 12 | g >> 2 << 6 | b >> 2;
    let hit = near.get(key);
    if (hit === undefined) {
      let least = Infinity;
      colours.forEach((c, i) => { const d = (c[0] - r) ** 2 * 2 + (c[1] - g) ** 2 * 4 + (c[2] - b) ** 2 * 3; if (d < least) { least = d; hit = i; } });
      near.set(key, hit);
    }
    return hit;
  };
  let before = null;
  for (let f = 0; f < frames.length; f++) {
    const { data } = frames[f], now = new Uint8Array(width * height), shown = new Uint8Array(width * height);
    for (let i = 0; i < now.length; i++) { now[i] = index(data[i * 4], data[i * 4 + 1], data[i * 4 + 2]); shown[i] = before && before[i] === now[i] ? 255 : now[i]; }
    before = now;
    const body = squeeze(shown, 8), blocks = [];
    for (let i = 0; i < body.length; i += 255) { const piece = body.slice(i, i + 255); blocks.push(piece.length, ...piece); }
    parts.push(new Uint8Array([0x21, 0xf9, 4, 5, ...word(delay), 255, 0, 0x2c, 0, 0, 0, 0, ...word(width), ...word(height), 0, 8]), new Uint8Array(blocks), new Uint8Array([0]));
    progress((f + 1) / frames.length);
    await new Promise(done => setTimeout(done));                                    // keep the page alive
  }
  parts.push(new Uint8Array([0x3b]));
  return new Blob(parts, { type: 'image/gif' });
}
