// Joins pictures into one sheet that an assistant can look at in one go. Small enough to be read, large enough to see faults.
import { readPng, saveJpeg } from "../look/files.mjs";
import { writeOn } from "../look/sheet.mjs";

function shrink(image, w) {
  const h = Math.max(1, Math.round((image.h * w) / image.w)), rgb = new Uint8Array(w * h * 3), sx = image.w / w, sy = image.h / h;
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    const x0 = Math.floor(x * sx), x1 = Math.max(x0 + 1, Math.min(image.w, Math.ceil((x + 1) * sx))), y0 = Math.floor(y * sy), y1 = Math.max(y0 + 1, Math.min(image.h, Math.ceil((y + 1) * sy)));
    let r = 0, g = 0, b = 0, n = 0;
    for (let v = y0; v < y1; v++) for (let u = x0; u < x1; u++) { const i = (v * image.w + u) * 3; r += image.rgb[i]; g += image.rgb[i + 1]; b += image.rgb[i + 2]; n++; }
    const o = (y * w + x) * 3;
    rgb[o] = r / n; rgb[o + 1] = g / n; rgb[o + 2] = b / n;
  }
  return { w, h, rgb };
}

// files: paths of PNG files, names: what is written into the corner of each. Returns the size in bytes.
export function sheet(out, files, { columns = 2, width = 1500, gap = 6, names = [] } = {}) {
  const cell = Math.floor((width - gap * (columns + 1)) / columns), images = files.map((file) => shrink(readPng(file), cell)), rows = [];
  for (let i = 0; i < images.length; i += columns) rows.push(images.slice(i, i + columns));
  const height = gap + rows.reduce((sum, row) => sum + Math.max(...row.map((image) => image.h)) + gap, 0), rgb = new Uint8Array(width * height * 3).fill(38);
  let y = gap;
  for (const row of rows) {
    row.forEach((image, i) => {
      const left = gap + i * (cell + gap);
      image.top = y;
      for (let v = 0; v < image.h; v++) rgb.set(image.rgb.subarray(v * image.w * 3, (v + 1) * image.w * 3), ((y + v) * width + left) * 3);
    });
    y += Math.max(...row.map((image) => image.h)) + gap;
  }
  const whole = { w: width, h: height, rgb };
  rows.flat().forEach((image, i) => { if (names[i]) writeOn(whole, names[i], { x: gap + (i % columns) * (cell + gap) + cell - 8 - names[i].length * 4, y: image.top + 26, size: 12 }); });
  let bytes = 0;
  for (const quality of [86, 76, 66, 56]) { bytes = saveJpeg(out, whole, quality); if (bytes < 240_000) break; }
  return bytes;
}
