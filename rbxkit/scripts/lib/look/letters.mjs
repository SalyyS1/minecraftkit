// Our own small font, made of pen strokes, and a painter for signs (SurfaceGui, BillboardGui), captions and labels.
// Shared by the picture maker (Node) and the walk page (browser): no imports from Node here.
//
//   const image = blank(400, 120)                                  { w, h, data }  RGBA, 0 to 255
//   write(image, "Island Shop", { x: 10, y: 10, w: 380, h: 100, color: [255, 233, 191], scaled: true })
//   const board = paintBoard(scene.text[0], 512)                   the whole canvas of a sign as an image, longest side at most 512
//
// It knows Latin letters with all accents (so also Vietnamese), figures and the usual signs. Weight and width follow the name
// of the Roblox font; the shapes are our own and do not copy any font.
import { clamp } from "./maths.mjs";

// Letters on a grid: baseline 0, capitals 10 high, small letters 7. M and L as in SVG, C a cubic curve,
// O cx cy rx ry from to: an arc in degrees that starts a new line, o: the same but joined to the line before.
const P = {
  A: [8, "M0 0L4 10L8 0M1.4 3.4L6.6 3.4"], B: [6.4, "M0 0L0 10L3.2 10o3.2 7.6 2.7 2.4 90 -90L0 5.2M3.2 5.2L3.6 5.2o3.6 2.6 2.8 2.6 90 -90L0 0"], C: [7.8, "O4.5 5 4.5 5 46 314"],
  D: [7.6, "M0 0L0 10L2.8 10o2.8 5 4.8 5 90 -90L0 0"], E: [5.8, "M5.6 10L0 10L0 0L5.8 0M0 5.2L5 5.2"], F: [5.4, "M5.4 10L0 10L0 0M0 5L4.8 5"], G: [8.6, "O4.5 5 4.5 5 46 322L8.5 4.7L5 4.7"],
  H: [7, "M0 0L0 10M7 0L7 10M0 5.2L7 5.2"], I: [0, "M0 0L0 10"], J: [4.6, "M4.6 10L4.6 3o2.3 2.9 2.3 2.9 0 -165"], K: [6.6, "M0 0L0 10M6.2 10L.2 4.2M2.4 6.3L6.6 0"], L: [5.4, "M0 10L0 0L5.4 0"],
  M: [8.6, "M0 0L0 10L4.3 3.6L8.6 10L8.6 0"], N: [7.2, "M0 0L0 10L7.2 0L7.2 10"], O: [9, "O4.5 5 4.5 5 0 360"], P: [6.1, "M0 0L0 10L3.2 10o3.2 7.1 2.9 2.9 90 -90L0 4.2"], Q: [9, "O4.5 5 4.5 5 0 360M5.8 2.6L8.8 -.6"],
  R: [6.6, "M0 0L0 10L3.2 10o3.2 7.2 2.8 2.8 90 -90L0 4.4M3.2 4.4L6.6 0"], S: [6.2, "M5.8 8.3C5.2 9.6 4.2 10 3.1 10C1.4 10 .3 9 .3 7.6C.3 5.9 1.7 5.5 3.1 5.1C4.7 4.7 6.1 4.2 6.1 2.6C6.1 1 4.8 0 3.1 0C1.6 0 .5 .6 0 2"],
  T: [7, "M0 10L7 10M3.5 10L3.5 0"], U: [7, "M0 10L0 3.4o3.5 3.4 3.5 3.4 180 360L7 10"], V: [7.6, "M0 10L3.8 0L7.6 10"], W: [11, "M0 10L2.6 0L5.5 8.6L8.4 0L11 10"], X: [7, "M0 0L7 10M0 10L7 0"], Y: [7, "M0 10L3.5 4.8L7 10M3.5 4.8L3.5 0"], Z: [6.6, "M0 10L6.6 10L0 0L6.6 0"],
  a: [5.8, "O2.9 3.5 2.9 3.5 0 360M5.8 7L5.8 0"], b: [5.8, "O2.9 3.5 2.9 3.5 0 360M0 10.4L0 0"], c: [5.2, "O2.9 3.5 2.9 3.5 46 314"], d: [5.8, "O2.9 3.5 2.9 3.5 0 360M5.8 10.4L5.8 0"], e: [5.9, "M.1 3.6L5.9 3.6o2.95 3.5 2.95 3.5 4 318"],
  f: [3.4, "M3.9 10C2.2 10.8 1.3 9.8 1.3 8.2L1.3 0M0 6.6L3.4 6.6"], g: [5.8, "O2.9 3.5 2.9 3.5 0 360M5.8 7L5.8 -.6o2.9 -.6 2.9 2.6 0 -150"], h: [5.4, "M0 10.4L0 0M0 4.2o2.7 4.3 2.7 2.7 180 0L5.4 0"], i: [0, "M0 7L0 0M0 9.9L0 10"],
  j: [1.6, "M1.6 7L1.6 -1.2C1.6 -2.6 .8 -3.2 -.4 -3M1.6 9.9L1.6 10"], k: [5, "M0 10.4L0 0M4.6 7L.1 2.8M1.8 4.3L5 0"], l: [1.2, "M0 10.4L0 1.5C0 .4 .5 0 1.3 0"], m: [8.8, "M0 7L0 0M0 4.6o2.2 4.7 2.2 2.3 180 0L4.4 0M4.4 4.6o6.6 4.7 2.2 2.3 180 0L8.8 0"],
  n: [5.4, "M0 7L0 0M0 4.2o2.7 4.3 2.7 2.7 180 0L5.4 0"], o: [6, "O3 3.5 3 3.5 0 360"], p: [5.8, "O2.9 3.5 2.9 3.5 0 360M0 7L0 -3"], q: [5.8, "O2.9 3.5 2.9 3.5 0 360M5.8 7L5.8 -3"], r: [3.6, "M0 7L0 0M0 4.2C.4 6.2 1.8 7.2 3.7 6.9"],
  s: [4.6, "M4.3 5.9C3.9 6.7 3.1 7 2.3 7C1.1 7 .3 6.3 .3 5.3C.3 4.2 1.2 3.9 2.3 3.6C3.5 3.3 4.5 2.9 4.5 1.8C4.5 .7 3.5 0 2.3 0C1.2 0 .4 .4 0 1.3"], t: [3.5, "M1.3 9L1.3 1.9C1.3 .4 2.2 -.2 3.6 .2M0 6.6L3.4 6.6"], u: [5.4, "M0 7L0 2.7o2.7 2.7 2.7 2.7 180 360M5.4 7L5.4 0"],
  v: [5.6, "M0 7L2.8 0L5.6 7"], w: [8.4, "M0 7L2.1 0L4.2 6L6.3 0L8.4 7"], x: [5.2, "M0 0L5.2 7M0 7L5.2 0"], y: [5.6, "M0 7L2.8 .2M5.6 7L2.2 -1.6C1.8 -2.7 1 -3.1 0 -2.9"], z: [5, "M0 7L5 7L0 0L5 0"],
  0: [6.4, "O3.2 5 3.2 5 0 360"], 1: [3, "M0 7.8L3 10L3 0"], 2: [6.2, "M.2 7.6C.4 9.2 1.6 10 3 10C4.7 10 5.9 8.9 5.9 7.3C5.9 5.4 4.4 4.3 0 0L6.2 0"], 3: [5.9, "M.2 8.4C.8 9.5 1.8 10 2.9 10C4.5 10 5.5 9 5.5 7.6C5.5 6.2 4.4 5.4 2.4 5.4C4.6 5.4 5.9 4.3 5.9 2.7C5.9 1.1 4.6 0 2.9 0C1.5 0 .5 .6 0 1.9"],
  4: [6.8, "M5 0L5 10L0 3L6.8 3"], 5: [5.9, "M5.4 10L1 10L.5 5.6C1.2 6.1 2 6.4 2.9 6.4C4.7 6.4 5.9 5.1 5.9 3.2C5.9 1.3 4.6 0 2.8 0C1.5 0 .5 .6 0 1.7"], 6: [6.2, "O3.1 3.1 3.1 3.1 0 360M0 3.3C0 7.2 1.8 9.6 5 10"], 7: [6, "M0 10L6 10L2.2 0"], 8: [6, "O3 7.6 2.5 2.4 0 360O3 2.6 3 2.6 0 360"], 9: [6.2, "O3.1 6.9 3.1 3.1 0 360M6.2 6.7C6.2 2.8 4.4 .4 1.2 0"],
  ".": [0, "M0 0L0 .1"], ",": [0.6, "M.5 .2L-.2 -1.8"], "!": [0, "M0 10L0 3.2M0 0L0 .1"], "?": [5.3, "M0 8C.4 9.3 1.4 10 2.7 10C4.3 10 5.3 9 5.3 7.6C5.3 5.6 2.6 5.4 2.6 3M2.6 0L2.6 .1"], ":": [0, "M0 5.8L0 5.9M0 0L0 .1"], ";": [0.6, "M.4 5.8L.4 5.9M.5 .2L-.2 -1.8"],
  "'": [0, "M0 10L0 7.6"], '"': [2, "M0 10L0 7.6M2 10L2 7.6"], "-": [3.8, "M0 4L3.8 4"], _: [6, "M0 -1.4L6 -1.4"], "+": [6, "M0 4.2L6 4.2M3 1.2L3 7.2"], "=": [6, "M0 5.6L6 5.6M0 2.8L6 2.8"], "/": [4.4, "M0 -1L4.4 10.6"], "\\": [4.4, "M0 10.6L4.4 -1"],
  "(": [2, "M2.2 11C-.6 7.6 -.6 2 2.2 -1.4"], ")": [2, "M0 11C2.8 7.6 2.8 2 0 -1.4"], "[": [2, "M2.2 11L0 11L0 -1.4L2.2 -1.4"], "]": [2, "M0 11L2.2 11L2.2 -1.4L0 -1.4"], "{": [2.6, "M2.6 11C.6 11 1.8 5.4 0 4.8C1.8 4.2 .6 -1.4 2.6 -1.4"], "}": [2.6, "M0 11C2 11 .8 5.4 2.6 4.8C.8 4.2 2 -1.4 0 -1.4"],
  "<": [5, "M5 7.6L0 4.2L5 .8"], ">": [5, "M0 7.6L5 4.2L0 .8"], "*": [4.2, "M2.1 10L2.1 5.6M.1 8.9L4.1 6.7M4.1 8.9L.1 6.7"], "&": [7.6, "M7.6 0L1.7 6.6C.6 8 1.1 10 3 10C4.8 10 5.4 8 4.2 6.7C3.4 5.8 0 5 0 2.6C0 1 1.2 0 3 0C5.4 0 6.8 1.8 7.2 4.4"],
  "%": [8.2, "O1.7 7.9 1.7 2.1 0 360O6.5 2.1 1.7 2.1 0 360M6.6 10L1.6 0"], $: [6.2, "M5.8 8C5.2 9 4.2 9.3 3.1 9.3C1.4 9.3 .3 8.6 .3 7.3C.3 5.8 1.7 5.4 3.1 5.1C4.7 4.7 6.1 4.2 6.1 2.8C6.1 1.4 4.8 .7 3.1 .7C1.6 .7 .5 1.1 0 2.3M3.1 11L3.1 -1"],
  "#": [7.6, "M1.6 0L2.8 10M5 0L6.2 10M0 6.8L7.6 6.8M0 3.2L7.2 3.2"], "@": [10, "O5 4.4 4.9 5.4 -40 -320O5 4.4 2 2.2 0 360M7 6.6L7 3.6C7 2 9.4 1.9 9.9 4.4"], "^": [5, "M0 7L2.5 10L5 7"], "~": [6.4, "M0 4C1.2 5.6 2.4 5.2 3.2 4.4C4 3.6 5.2 3.2 6.4 4.8"], "|": [0, "M0 -2L0 11"], "`": [1.4, "M0 10.4L1.4 8.8"],
  "•": [1, "M.5 4.4L.5 4.5"], "×": [5, "M0 1.6L5 6.6M0 6.6L5 1.6"], "–": [5.6, "M0 4L5.6 4"], "—": [8, "M0 4L8 4"], "…": [6, "M0 0L0 .1M3 0L3 .1M6 0L6 .1"], "✓": [7.4, "M0 4L2.6 .8L7.4 8"], "✔": [7.4, "M0 4L2.6 .8L7.4 8"], "✕": [6, "M0 1L6 8M0 8L6 1"], "→": [8, "M0 4.4L8 4.4M4.8 7.6L8 4.4L4.8 1.2"], "←": [8, "M8 4.4L0 4.4M3.2 7.6L0 4.4L3.2 1.2"],
  "↑": [6, "M3 0L3 9M0 6L3 9L6 6"], "↓": [6, "M3 9L3 0M0 3L3 0L6 3"], "▶": [6, "M0 1L6 4.6L0 8.2L0 1M1.4 3L1.4 6.2L4 4.6"], "∞": [10, "O2.4 4.4 2.4 2.4 0 360O7.6 4.4 2.4 2.4 0 360"], "★": [9, "M4.5 9.4L5.8 6.1L9.2 5.9L6.5 3.7L7.4 .4L4.5 2.3L1.6 .4L2.5 3.7L-.2 5.9L3.2 6.1L4.5 9.4M4.5 8L4.5 3.4M4 7L4 3M5 7L5 3M2 5L7 5M2 4.6L7 4.6M3 3.6L6 3.6M2.6 2L4.4 3.4L6.4 2"], "☆": [9, "M4.5 9.4L5.8 6.1L9.2 5.9L6.5 3.7L7.4 .4L4.5 2.3L1.6 .4L2.5 3.7L-.2 5.9L3.2 6.1L4.5 9.4"],
  "♥": [8, "M4 1L.6 4.8C-1 7.4 2.4 9.8 4 7.2C5.6 9.8 9 7.4 7.4 4.8L4 1M4 2.4L4 6.4M3 3.4L3 7M5 3.4L5 7M2 4.4L6 4.4M1.6 5.6L6.4 5.6M1.6 7L2.6 7M5.4 7L6.4 7"], "°": [2.4, "O1.2 8.8 1.2 1.2 0 360"], "€": [6.8, "O4.6 5 4 5 46 314M-.4 6L4.6 6M-.4 4L4.2 4"], "£": [6, "M5.6 8.6C4.8 10.4 1.8 10.4 1.8 7.4L1.8 3C1.8 1.4 1.2 .4 0 0L6 0M0 5L4.4 5"],
  đ: [6.4, "O2.9 3.5 2.9 3.5 0 360M5.8 10.4L5.8 0M3.6 8.8L7.4 8.8"], Đ: [8, "M.6 0L.6 10L3.4 10o3.4 5 4.8 5 90 -90L.6 0M-.8 5.2L3.6 5.2"], ß: [5.6, "M0 0L0 7.6C0 11 5 11 5 8C5 6.4 3.4 6 3.4 5.4C3.4 4.6 5.8 4 5.8 2C5.8 .4 4 -.4 2.4 .4"], ø: [6, "O3 3.5 3 3.5 0 360M.6 -.4L5.4 7.4"], Ø: [9, "O4.5 5 4.5 5 0 360M1 -.6L8 10.6"], ı: [0, "M0 7L0 0"], æ: [9.4, "O2.6 3.5 2.6 3.5 0 360M5.2 7L5.2 0M5.2 3.6L9.6 3.6o7.4 3.5 2.2 3.5 4 318"],
};
// Accents, drawn around x = 0 with their foot at y = 0.
const MARK = {
  "\u0300": "M-1.4 1.9L.6 .3", "\u0301": "M1.4 1.9L-.6 .3", "\u0302": "M-1.8 .3L0 1.9L1.8 .3", "\u0303": "M-2 .6C-1 2.2 0 1.4 0 1.1C0 .8 1 0 2 1.6", "\u0306": "M-1.8 1.8C-1.2 0 1.2 0 1.8 1.8", "\u0307": "M0 1L0 1.1",
  "\u0308": "M-1.4 1L-1.4 1.1M1.4 1L1.4 1.1", "\u0309": "M-1 1.8C.4 2.8 1.6 1.4 0 .4", "\u030a": "O0 1.2 1 1 0 360", "\u030c": "M-1.8 1.9L0 .3L1.8 1.9", "\u0304": "M-1.8 1L1.8 1",
};
const shapes = new Map();
function lines(path) { // path text -> list of short straight pieces
  if (shapes.has(path)) return shapes.get(path);
  const out = [];
  let x = 0, y = 0;
  const line = (a, b) => { out.push([x, y, a, b]); x = a; y = b; };
  for (const [, kind, rest] of path.matchAll(/([MLCOo])([^MLCOo]*)/g)) {
    const n = (rest.match(/-?(?:\d+\.?\d*|\.\d+)/g) ?? []).map(Number);
    if (kind === "M") [x, y] = n; else if (kind === "L") line(n[0], n[1]);
    else if (kind === "C") { const sx = x, sy = y; for (let i = 1; i <= 8; i++) { const t = i / 8, u = 1 - t; line(u ** 3 * sx + 3 * u * u * t * n[0] + 3 * u * t * t * n[2] + t ** 3 * n[4], u ** 3 * sy + 3 * u * u * t * n[1] + 3 * u * t * t * n[3] + t ** 3 * n[5]); } }
    else {
      const [cx, cy, rx, ry, a, b] = n, steps = Math.max(4, Math.ceil(Math.abs(b - a) / 18));
      for (let i = 0; i <= steps; i++) { const t = ((a + ((b - a) * i) / steps) * Math.PI) / 180, px = cx + rx * Math.cos(t), py = cy + ry * Math.sin(t); if (i === 0 && kind === "O") { x = px; y = py; } else line(px, py); }
    }
  }
  shapes.set(path, out);
  return out;
}
const glyphs = new Map();
function glyph(char) { // one letter with its accents: width and pieces
  if (glyphs.has(char)) return glyphs.get(char);
  let done = null;
  if (P[char]) done = { w: P[char][0], lines: lines(P[char][1]) };
  else {
    const [base, ...marks] = char.normalize("NFD");
    if (P[base] && marks.length) {
      const tall = base >= "A" && base <= "Z", w = P[base][0], list = (base === "i" || base === "j" ? lines(P.ı[1]).map((l) => l.map((v, i) => (i % 2 ? v : v + (base === "j" ? 1.6 : 0)))) : lines(P[base][1])).slice();
      let foot = tall ? 11.2 : "bdfhklt".includes(base) ? 11.4 : 8.2;
      for (const mark of marks) {
        if (mark === "\u0323") list.push([w / 2, -2.2, w / 2, -2.1]);
        else if (mark === "\u031b") list.push([w - 0.3, tall ? 8.8 : 6, w + 1, tall ? 9.8 : 7], [w + 1, tall ? 9.8 : 7, w + 1.1, tall ? 11 : 8.2]);
        else if (mark === "\u0327") list.push([w / 2, 0, w / 2 - 0.2, -1.2], [w / 2 - 0.2, -1.2, w / 2 + 0.7, -2]);
        else if (MARK[mark]) { for (const [a, b, c, d] of lines(MARK[mark])) list.push([a + w / 2, b + foot, c + w / 2, d + foot]); foot += 2.3; }
      }
      done = { w, lines: list };
    }
  }
  if (!done) done = char.trim() === "" ? { w: 1.4, lines: [], space: true } : { w: 6, lines: lines("M0 1L6 1L6 8L0 8L0 1") }; // a picture sign we do not know: an empty box
  glyphs.set(char, done);
  return done;
}

// Pen thickness (radius, capital = 10), width and slant of a Roblox font by its name.
export function fontLook(name = "", bold = false) {
  const n = name.toLowerCase().replace(/[^a-z0-9]/g, "");
  let pen = 0.55, wide = 1, slant = 0;
  if (/fredoka|luckiest|baloo|grandstander|patrick/.test(n)) { pen = 0.98; wide = 0.95; } else if (/bangers|titan|bungee|creepster|denk|knewave|permanent/.test(n)) { pen = 1; slant = /bangers/.test(n) ? 0.12 : 0; }
  else if (/black|heavy/.test(n)) pen = 1.05; else if (/gotham|builder|montserrat|nunito|rubik|poppins|ubuntu/.test(n)) pen = 0.66; else if (/light|thin/.test(n)) pen = 0.36;
  if (/oswald|condensed|extended|arial|sourcesans/.test(n)) wide = /oswald|condensed/.test(n) ? 0.8 : 0.94;
  if (bold) pen = Math.max(pen, 0.92);
  return { pen, wide, slant };
}
const GAP = 2.1; // room between letters, on the grid
function widthOf(text, look) { let w = 0; for (const c of text.normalize("NFC")) w += glyph(c).w * look.wide + GAP + look.pen * 0.6; return Math.max(0, w - GAP - look.pen * 0.6) + look.pen * 2; }
// Width in pixels of one line at a text size (Roblox: height of the line; capitals are 0.7 of it).
export const textWidth = (text, size, look = fontLook()) => (widthOf(text, look) * size * 0.7) / 10;

export const blank = (w, h, color = [0, 0, 0, 0]) => {
  w = Math.max(1, Math.round(w)); h = Math.max(1, Math.round(h));
  const data = new Uint8ClampedArray(w * h * 4);
  if (color[3] || color[0]) for (let i = 0; i < data.length; i += 4) { data[i] = color[0]; data[i + 1] = color[1]; data[i + 2] = color[2]; data[i + 3] = color[3] ?? 255; }
  return { w, h, data };
};
function put(image, i, color, a) { // colour over what is there
  const d = image.data, under = d[i + 3] / 255, all = a + under * (1 - a);
  if (all <= 0) return;
  for (let c = 0; c < 3; c++) d[i + c] = (color[c] * a + d[i + c] * under * (1 - a)) / all;
  d[i + 3] = all * 255;
}
function breakLines(text, size, width, look, wrap) {
  const out = [];
  for (const line of text.split(/\r?\n/)) {
    if (!wrap) { out.push(line); continue; }
    let now = "";
    for (const word of line.split(/ +/)) { const next = now ? now + " " + word : word; if (now && textWidth(next, size, look) > width) { out.push(now); now = word; } else now = next; }
    out.push(now);
  }
  return out;
}

// Writes text into a box. options: x y w h, color, alpha, size (pixels) or scaled, font, bold, ax, ay, wrap, most, line { color, alpha, w }
export function write(image, text, options) {
  const { x = 0, y = 0, w = image.w, h = image.h, color = [255, 255, 255], alpha = 1, ax = "Center", ay = "Center", wrap = false, line = null } = options;
  const look = options.look ?? fontLook(options.font, options.bold);
  let size = options.size ?? 24, rows;
  const spare = line ? line.w * 2 : 0;
  if (options.scaled) {
    let lo = 1, hi = Math.min(options.most || 1e4, h * 1.12);
    const fits = (s) => { const r = breakLines(text, s, w - spare, look, wrap); return r.length * s <= h * (r.length > 1 ? 1 : 1.12) && r.every((l) => textWidth(l, s, look) <= w - spare); };
    for (let i = 0; i < 14; i++) { const m = (lo + hi) / 2; if (fits(m)) lo = m; else hi = m; }
    size = lo;
  }
  rows = breakLines(text, size, w - spare, look, wrap);
  const unit = (size * 0.7) / 10, tall = rows.length * size, top = ay === "Top" ? y : ay === "Bottom" ? y + h - tall : y + (h - tall) / 2;
  const cover = new Float32Array(image.w * image.h), edge = line ? new Float32Array(image.w * image.h) : null;
  let x0 = image.w, x1 = 0, y0 = image.h, y1 = 0;
  const stroke = (list, r, ax1, ay1, bx, by) => { // a line with a round pen: distance of every pixel to it
    const lx = Math.max(0, Math.floor(Math.min(ax1, bx) - r - 1)), rx = Math.min(image.w - 1, Math.ceil(Math.max(ax1, bx) + r + 1)), ty = Math.max(0, Math.floor(Math.min(ay1, by) - r - 1)), ly = Math.min(image.h - 1, Math.ceil(Math.max(ay1, by) + r + 1));
    if (lx < x0) x0 = lx; if (rx > x1) x1 = rx; if (ty < y0) y0 = ty; if (ly > y1) y1 = ly;
    const dx = bx - ax1, dy = by - ay1, l = dx * dx + dy * dy || 1e-9;
    for (let py = ty; py <= ly; py++) for (let px = lx, i = py * image.w + lx; px <= rx; px++, i++) {
      const ux = px + 0.5 - ax1, uy = py + 0.5 - ay1, t = clamp((ux * dx + uy * dy) / l), ex = ux - t * dx, ey = uy - t * dy, c = r + 0.5 - Math.sqrt(ex * ex + ey * ey);
      if (c > 0) { const v = c > 1 ? 1 : c; if (v > list[i]) list[i] = v; }
    }
  };
  rows.forEach((row, k) => {
    const wide = textWidth(row, size, look), left = ax === "Left" ? x : ax === "Right" ? x + w - wide : x + (w - wide) / 2, base = top + k * size + size * 0.82;
    let at = left + look.pen * unit;
    for (const c of row.normalize("NFC")) {
      const g = glyph(c);
      for (const [a, b, e, f] of g.lines) {
        const p = [at + (a * look.wide + b * look.slant) * unit, base - b * unit, at + (e * look.wide + f * look.slant) * unit, base - f * unit];
        stroke(cover, Math.max(0.35, look.pen * unit), ...p);
        if (edge) stroke(edge, Math.max(0.35, look.pen * unit) + line.w, ...p);
      }
      at += (g.w * look.wide + GAP + look.pen * 0.6) * unit;
    }
  });
  for (let py = y0; py <= y1; py++) for (let px = x0, i = py * image.w + x0; px <= x1; px++, i++) {
    if (edge && edge[i] > 0) put(image, i * 4, line.color, edge[i] * (line.alpha ?? 1));
    if (cover[i] > 0) put(image, i * 4, color, cover[i] * alpha);
  }
  return { size, rows, width: Math.max(...rows.map((r) => textWidth(r, size, look))) };
}

// A box with round corners and a border. options: x y w h, color, alpha, round, line { color, alpha, w }, turn (degrees)
export function box(image, { x, y, w, h, color, alpha = 1, round = 0, line = null, turn = 0 }) {
  const cx = x + w / 2, cy = y + h / 2, out = line ? line.w : 0, r = Math.min(round, w / 2, h / 2), c = Math.cos((-turn * Math.PI) / 180), s = Math.sin((-turn * Math.PI) / 180);
  const reach = turn ? Math.hypot(w, h) / 2 + out + 1 : 0, x0 = Math.max(0, Math.floor(turn ? cx - reach : x - out - 1)), x1 = Math.min(image.w - 1, Math.ceil(turn ? cx + reach : x + w + out + 1)), y0 = Math.max(0, Math.floor(turn ? cy - reach : y - out - 1)), y1 = Math.min(image.h - 1, Math.ceil(turn ? cy + reach : y + h + out + 1));
  for (let py = y0; py <= y1; py++) for (let px = x0, i = (py * image.w + x0) * 4; px <= x1; px++, i += 4) {
    const ux = px + 0.5 - cx, uy = py + 0.5 - cy, dx = Math.abs(ux * c - uy * s) - w / 2 + r, dy = Math.abs(ux * s + uy * c) - h / 2 + r;
    const d = Math.hypot(Math.max(dx, 0), Math.max(dy, 0)) + Math.min(Math.max(dx, dy), 0) - r;
    if (line && d < out + 0.5) { const a = clamp(out + 0.5 - d) * clamp(d + 0.5) * (line.alpha ?? 1); if (a > 0) put(image, i, line.color, a); }
    const a = clamp(0.5 - d) * alpha;
    if (a > 0) put(image, i, color, a);
  }
}

// The canvas of a SurfaceGui or BillboardGui of the scene file as an image.
export function paintBoard(entry, most = 512) {
  const [pw, ph] = entry.px, scale = Math.min(1.5, most / Math.max(pw, ph)), w = Math.max(2, Math.round(pw * scale)), h = Math.max(2, Math.round(ph * scale)), image = blank(w, h), bytes = (c) => c.map((v) => v * 255);
  for (const item of entry.items ?? []) {
    const place = { x: item.x * scale, y: item.y * scale, w: item.w * scale, h: item.h * scale };
    const line = item.line && item.line.t < 0.98 ? { color: bytes(item.line.rgb), alpha: 1 - item.line.t, w: item.line.w * scale } : null;
    if (item.k === "box") box(image, { ...place, color: bytes(item.rgb), alpha: 1 - item.t, round: (item.round ?? 0) * scale, turn: item.turn ?? 0, line });
    else if (item.k === "text") write(image, item.say, { ...place, color: bytes(item.rgb), alpha: 1 - item.t, size: item.px * scale, scaled: !item.px, most: (item.most ?? 0) * scale, font: item.font, bold: item.bold, ax: item.ax, ay: item.ay, wrap: item.wrap, line });
    else if (item.k === "image") box(image, { ...place, color: bytes(item.rgb.map((v) => v * 0.8 + 0.1)), alpha: (1 - item.t) * 0.35, round: Math.min(place.w, place.h) * 0.12 }); // a picture from the internet: only its place
  }
  return image;
}
