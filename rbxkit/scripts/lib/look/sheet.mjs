// Puts pictures together: words on a picture, names on the map, a contact sheet that an assistant can read, before and after.
//
//   writeOn(picture, "START", { x: 480, y: 500, kind: "start" })       a small plate with words, its point at x, y
//   nameMap(picture, labels)                                            the names of views.mjs map() on the finished picture
//   const sheet = contactSheet([{ picture, title, words }], 1400)       one picture of all, longest side 1400
//   saveSheet("sheet.jpg", sheet, 200_000)                              JPEG, never larger than that; gives the bytes
//   beforeAfter(old, now)                                               { w, h, rgb, changed (share of the points), mean }
import { writeFileSync } from "node:fs";
import { blank, box, fontLook, textWidth, write } from "./letters.mjs";
import { jpeg } from "./files.mjs";

const INK = [24, 27, 33], PAPER = [246, 244, 239], SOFT = [150, 153, 160];
const KINDS = { start: [46, 160, 103], landmark: [226, 120, 40], goal: [214, 64, 84], shop: [58, 124, 206], npc: [148, 92, 196], zone: [40, 44, 54], step: [40, 44, 54], coin: [247, 196, 52] };

export function lay(picture, image, left, top) { // an RGBA image over a picture
  const { w, h, rgb } = picture;
  for (let y = Math.max(0, -top); y < image.h && y + top < h; y++) for (let x = Math.max(0, -left); x < image.w && x + left < w; x++) {
    const a = (y * image.w + x) * 4, k = image.data[a + 3] / 255;
    if (k <= 0) continue;
    const p = ((y + top) * w + x + left) * 3;
    for (let c = 0; c < 3; c++) rgb[p + c] = rgb[p + c] * (1 - k) + image.data[a + c] * k;
  }
}
const look = fontLook("BuilderSans", true);
function plate(say, color, size) {
  const wide = Math.ceil(textWidth(say, size, look)), image = blank(Math.round(wide + size * 1.1 + 6), Math.round(size * 1.62) + 6);
  box(image, { x: 3, y: 4, w: image.w - 6, h: image.h - 6, color: [0, 0, 0], alpha: 0.28, round: size * 0.5 });
  box(image, { x: 2, y: 2, w: image.w - 5, h: image.h - 6, color, round: size * 0.5, line: { color: [255, 255, 255], alpha: 0.95, w: 1.4 } });
  write(image, say, { x: 0, y: 0, w: image.w - 1, h: image.h - 3, color: [255, 255, 255], size, bold: true });
  return image;
}
export function writeOn(picture, say, { x, y, kind = "zone", size = 15 }) {
  const image = plate(say, KINDS[kind] ?? KINDS.zone, size), left = Math.round(Math.max(2, Math.min(picture.w - image.w - 2, x - image.w / 2))), top = Math.round(Math.max(2, Math.min(picture.h - image.h - 2, y - image.h)));
  lay(picture, image, left, top);
  return { x0: left, y0: top, x1: left + image.w, y1: top + image.h };
}
function dot(picture, x, y, color, r) { r = Math.round(r * 2) / 2; const image = blank(r * 2 + 6, r * 2 + 6); box(image, { x: 3, y: 3, w: r * 2, h: r * 2, color, round: r, line: { color: [255, 255, 255], alpha: 0.95, w: 1.5 } }); lay(picture, image, Math.round(x - r - 3), Math.round(y - r - 3)); }

export function nameMap(picture, labels) {
  const { cam, w, h } = picture, taken = [], size = Math.max(12, Math.round(w / 64)), ORDER = ["coin", "step", "zone", "npc", "shop", "goal", "landmark", "start"], spots = [];
  for (const l of labels) {
    const v = l.p.map((q, k) => q - cam.eye[k]), z = v[0] * cam.f[0] + v[1] * cam.f[1] + v[2] * cam.f[2];
    if (z < 1) continue;
    const x = cam.mx + ((v[0] * cam.r[0] + v[1] * cam.r[1] + v[2] * cam.r[2]) / z) * cam.k, y = cam.my - ((v[0] * cam.u[0] + v[1] * cam.u[1] + v[2] * cam.u[2]) / z) * cam.k;
    if (x > 0 && y > 0 && x < w && y < h) spots.push({ ...l, x, y });
  }
  spots.sort((a, b) => ORDER.indexOf(a.kind) - ORDER.indexOf(b.kind));
  for (const s of spots) dot(picture, s.x, s.y, KINDS[s.kind], s.kind === "coin" ? Math.max(2, w / 420) : Math.max(3, w / 240));
  // the important names first, the others make room or are left out
  for (const s of spots.slice().reverse()) {
    if (!s.say) continue;
    const small = s.kind === "step" ? size * 0.8 : size, wide = textWidth(s.say, small, look) + small * 1.1 + 6, tall = small * 1.62 + 6;
    const ways = [[0, -8], [0, tall + 10], [wide / 2 + 12, tall / 2], [-wide / 2 - 12, tall / 2], [0, -tall - 14], [0, tall * 2 + 14]], free = ways.map(([dx, dy]) => ({ x: s.x + dx, y: s.y + dy })).find((q) => q.x - wide / 2 > 0 && q.x + wide / 2 < w && q.y - tall > 0 && q.y < h && taken.every((t) => q.x + wide / 2 < t.x0 || q.x - wide / 2 > t.x1 || q.y < t.y0 || q.y - tall > t.y1));
    if (!free) continue;
    taken.push(writeOn(picture, s.say, { ...free, kind: s.kind, size: small }));
  }
  return picture;
}

// Smaller by whole areas, so that thin things stay visible.
export function shrink({ w, h, rgb }, nw, nh) {
  if (nw === w && nh === h) return { w, h, rgb };
  const out = new Uint8Array(nw * nh * 3), sx = w / nw, sy = h / nh;
  for (let y = 0; y < nh; y++) { const y0 = y * sy, y1 = Math.min(h, (y + 1) * sy); for (let x = 0; x < nw; x++) {
    const x0 = x * sx, x1 = Math.min(w, (x + 1) * sx); let r = 0, g = 0, b = 0, all = 0;
    for (let j = Math.floor(y0); j < y1; j++) { const ky = Math.min(j + 1, y1) - Math.max(j, y0); for (let i = Math.floor(x0); i < x1; i++) { const k = ky * (Math.min(i + 1, x1) - Math.max(i, x0)), p = (Math.min(h - 1, j) * w + Math.min(w - 1, i)) * 3; r += rgb[p] * k; g += rgb[p + 1] * k; b += rgb[p + 2] * k; all += k; } }
    const o = (y * nw + x) * 3; out[o] = r / all + 0.5; out[o + 1] = g / all + 0.5; out[o + 2] = b / all + 0.5;
  } }
  return { w: nw, h: nh, rgb: out };
}

export function contactSheet(entries, most = 1400) {
  const count = entries.length, first = entries[0].picture, ratio = first.w / first.h, gap = 10, bar = 30;
  // as many columns as give the largest pictures inside the longest side
  let best = null;
  for (let columns = 1; columns <= Math.min(4, count); columns++) {
    const rows = Math.ceil(count / columns), byWidth = (most - gap * (columns + 1)) / columns, byHeight = ((most - gap * (rows + 1)) / rows - bar) * ratio, cell = Math.floor(Math.min(byWidth, byHeight, first.w));
    if (!best || cell > best.cell) best = { columns, rows, cell };
  }
  const { columns, rows, cell } = best, tall = Math.round(cell / ratio), W = columns * cell + gap * (columns + 1), H = rows * (tall + bar) + gap * (rows + 1), sheet = { w: W, h: H, rgb: new Uint8Array(W * H * 3) };
  for (let i = 0; i < W * H; i++) for (let c = 0; c < 3; c++) sheet.rgb[i * 3 + c] = PAPER[c];
  entries.forEach(({ picture, title, words }, i) => {
    const left = gap + (i % columns) * (cell + gap), top = gap + Math.floor(i / columns) * (tall + bar + gap), small = shrink(picture, cell, tall);
    for (let y = 0; y < tall; y++) sheet.rgb.set(small.rgb.subarray(y * cell * 3, (y + 1) * cell * 3), ((top + y) * W + left) * 3);
    const strip = blank(cell, bar), size = cell < 420 ? 14 : 17, wide = textWidth(title, size, look);
    write(strip, title, { x: 1, y: 2, w: cell, h: bar - 4, color: INK, size, bold: true, ax: "Left" });
    if (words) { let text = words; while (text.length > 4 && textWidth(text, size) > cell - wide - 18) text = `${text.slice(0, -5).trimEnd()}...`; write(strip, text, { x: wide + 14, y: 2, w: cell - wide - 14, h: bar - 4, color: SOFT.map((v) => v * 0.72), size, ax: "Left" }); }
    lay(sheet, strip, left, top + tall);
  });
  return sheet;
}
export function saveSheet(file, sheet, most = 200_000) {
  let data = null;
  for (const quality of [88, 82, 76, 70, 62, 54, 46, 38, 30]) { data = jpeg(sheet, quality); if (data.length <= most) break; }
  writeFileSync(file, data);
  return data.length;
}

export function beforeAfter(old, now) {
  const w = Math.min(old.w, now.w), h = Math.round((w * now.h) / now.w), a = shrink(old, w, h), b = shrink(now, w, h), gap = 6, W = w * 2 + gap, rgb = new Uint8Array(W * h * 3).fill(255);
  let changed = 0, sum = 0;
  for (let i = 0; i < w * h * 3; i += 3) { const d = (Math.abs(a.rgb[i] - b.rgb[i]) + Math.abs(a.rgb[i + 1] - b.rgb[i + 1]) + Math.abs(a.rgb[i + 2] - b.rgb[i + 2])) / 3; sum += d; if (d > 12) changed++; }
  for (let y = 0; y < h; y++) { rgb.set(a.rgb.subarray(y * w * 3, (y + 1) * w * 3), y * W * 3); rgb.set(b.rgb.subarray(y * w * 3, (y + 1) * w * 3), (y * W + w + gap) * 3); }
  return { w: W, h, rgb, changed: changed / (w * h), mean: sum / (w * h) };
}
