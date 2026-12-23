// Finds faults of craft on a screen: letters that are too small, too many sizes and families, gaps and edges that are nearly equal, words that
// are not in the middle of their button, two loud buttons, colours nobody explains, a HUD that hides the world.
//   craft(shot, tools) -> [{ check, state: "bad" | "look", path, name, say, do }]       shot as in measure.mjs; tools: craftTools(kitRoot)
// measure.mjs asks whether a screen can be used, this file whether it was made with care. Both only read the list of what lies where, so they
// work with and without a picture. What no number sees: whether the picture is good, the idea fits the world, a word is understood.
//
// Lengths are points of a phone 390 high; on larger glass everything grows, so they are divided by `unit`.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { contrast, rgb as toRgb } from "./style.mjs";

export const CRAFT = {
  least: 11, sentence: 13.4, // smallest letters by the em, smallest letters of a sentence. Apple's least on this glass is 11
  sizes: 4, families: 2, // title, name and button, sentence, note; two more sizes only for the one number of a result
  gap: 1.1, equal: [0.012, 0.1], almost: [0.9, 5], // difference of equal gaps; cards that differ by this share are meant to be equal; edges that are meant to be one
  centre: 2.6, margin: 6, // what stands in a button against its middle; left against right margin
  hues: 4, world: 0.24, middle: 0.42, // on plates, buttons and words; share of the glass under signs while playing, largest free field around the middle
  small: 6, // contrast of notes on dark ground
};
const RARITY = /\b(common|uncommon|rare|epic|legendary|mythic|secret|limited)\b/i;

const area = (b) => Math.max(0, b[2] - b[0]) * Math.max(0, b[3] - b[1]);
const meet = (a, b) => [Math.max(a[0], b[0]), Math.max(a[1], b[1]), Math.min(a[2], b[2]), Math.min(a[3], b[3])];
const join2 = (a, b) => (a ? [Math.min(a[0], b[0]), Math.min(a[1], b[1]), Math.max(a[2], b[2]), Math.max(a[3], b[3])] : b);
const within = (a, b, s = 1) => a[0] >= b[0] - s && a[1] >= b[1] - s && a[2] <= b[2] + s && a[3] <= b[3] + s;
const median = (list) => { const s = [...list].sort((a, b) => a - b); return s[Math.floor((s.length - 1) / 2)]; };
const one = (v) => Math.round(v * 10) / 10;
const cluster = (list, near) => { const out = []; for (const v of [...list].sort((a, b) => a - b)) if (!out.length || !near(out.at(-1), v)) out.push(v); return out; };
const curve = (v) => (v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4);

// Lightness, strength and hue as the eye sees them (OKLCH). Hue in degrees: 25 red, 85 gold, 145 green, 240 blue, 320 violet-pink.
export function eye([R, G, B]) {
  const r = curve(R), g = curve(G), b = curve(B);
  const l = Math.cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b), m = Math.cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b), s = Math.cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b);
  const x = 1.9779984951 * l - 2.428592205 * m + 0.4505937099 * s, y = 0.0259040371 * l + 0.7827717662 * m - 0.808675766 * s;
  return [0.2104542553 * l + 0.793617785 * m - 0.0040720468 * s, Math.hypot(x, y), ((Math.atan2(y, x) * 180) / Math.PI + 360) % 360];
}
export const hueGap = (a, b) => Math.abs(((a - b + 540) % 360) - 180);
const isGo = ([L, C, h]) => C > 0.075 && L > 0.3 && h > 130 && h < 170;

let letters = null;
// The height of a line of each font for letters of size 1: TextSize of Roblox is the height of the line, not of the letter.
export function craftTools(kitRoot) {
  if (letters?.root === kitRoot) return letters;
  const data = JSON.parse(readFileSync(join(kitRoot, "data", "letters.json"), "utf8")), lines = {};
  for (const [name, family] of Object.entries(data.families)) {
    const face = family.faces.find((f) => f[2] && f[1] === "normal" && f[0] === 400) ?? family.faces.find((f) => f[2]);
    if (face) lines[name] = data.faces[face[2]].line;
  }
  return (letters = { root: kitRoot, lines });
}

export function craft(shot, tools) {
  const { view } = shot, W = view.w, H = view.h, unit = H < 600 ? Math.min(1, H / 390) : H / 1080 * 1.726, out = [];
  const u = H < 600 ? unit : Math.max(1, (0.56 + H / 1000) / 0.95);
  const all = shot.nodes.filter((n) => n.shown && n.w > 0.5 && n.h > 0.5 && n.gui !== "Backdrop"), byId = new Map(all.map((n) => [n.id, n]));
  const add = (check, state, n, say, todo) => out.push({ check, state, path: n?.path ?? "the whole screen", name: n?.name ?? "", say, do: todo });
  const quote = (n) => (n.text ? `"${n.text.words.length > 34 ? `${n.text.words.slice(0, 32)}…` : n.text.words}"` : n.name);
  for (const n of all) {
    n.up = []; for (let at = byId.get(n.parent); at; at = byId.get(at.parent)) n.up.push(at);
    n.box = [n.x, n.y, n.x + n.w, n.y + n.h]; n.clipBox = n.clip ? [n.clip[0], n.clip[1], n.clip[0] + n.clip[2], n.clip[1] + n.clip[3]] : [-1e9, -1e9, 1e9, 1e9];
    n.seen = meet(meet(n.box, n.clipBox), [0, 0, W, H]);
  }
  const glass = (n) => n.w >= W * 0.94 && n.h >= H * 0.6;
  // behind the veil of an open window nothing counts; a talk has no veil, but nobody plays while it is open
  const veil = all.filter((n) => n.button && !n.text && !n.image && n.ground?.alpha > 0.1 && n.w >= W * 0.95 && n.h >= H * 0.8).sort((a, b) => b.order - a.order)[0];
  const talk = all.find((n) => n.name === "Dialogue");
  const front = all.filter((n) => (!veil || n.order > veil.order) && (!talk || n === talk || n.up.includes(talk)) && n.gui !== "Notifications" && area(n.seen) > 0 && n.name !== "Blocker" && n.name !== "Overlay");
  const kids = new Map(); for (const n of front) kids.set(n.parent, [...(kids.get(n.parent) ?? []), n]);
  const has = (outer, n) => outer === n || n.up.includes(outer);
  // Drawn signs are made of many small frames: what lies in one of them is a part of a picture, not a plate.
  const picture = (n) => n.image || n.class === "ViewportFrame" || n.up.some((o) => /^(Picture|Icon|Sign|Avatar|Knob|Track|Nails|Studs|Stripes|Ruler|Timber|Bay|Portrait|Bar|Usual)$/.test(o.name)) || iconPart(n);
  const iconPart = (n) => { const p = byId.get(n.parent); return Boolean(p) && !n.text && (kids.get(p.id)?.length ?? 0) > 1 && p.ground?.alpha < 0.02 && Math.abs(p.w - p.h) < 1 && p.w < 180 * u && !p.button && !(kids.get(p.id) ?? []).some((k) => k.text || k.button); };
  const wordsBox = (n) => [n.text.x, n.text.y, n.text.x + n.text.w, n.text.y + n.text.h];
  const words = front.filter((n) => n.text && n.text.alpha > 0.15 && n.text.words.trim() && Math.abs(n.turn ?? 0) < 8 && area(meet(wordsBox(n), n.clipBox)) > 0.5 * area(wordsBox(n)));
  const isPlate = (n) => n.ground && n.ground.alpha > 0.5 && n.w > 14 && n.h > 12 && !glass(n) && !n.text && !(n.gradient?.clear?.some((c) => c[1] > 0.5) && !n.gradient.colors?.some((c, i, l) => i && c[1] !== l[0][1])) && !picture(n);
  const tint = (n) => { const c = n.gradient?.colors; if (!c?.length) return n.ground.rgb; const mid = c[Math.floor(c.length / 2)]; return n.ground.rgb.map((v, i) => v * mid[i + 1]); };
  for (const n of words) { const line = tools.lines[n.text.font] ?? 1.26; n.em = n.text.px / line / u; }

  // --- letters
  for (const n of words) {
    if (n.em < CRAFT.least - 0.15) add("letters", "bad", n, `The letters of ${quote(n)} are ${one(n.em)} points high; ${CRAFT.least} is the least that somebody reads at arm's length.`, 'Use the sizes of the kit: "small" for a note, "text" for a sentence. Fewer words need no smaller letters. TextSize counts the line, not the letter.');
    else if (n.em < CRAFT.sentence && n.text.words.split(/\s+/).length > 6) add("letters", "look", n, `The sentence ${quote(n)} is written like a note (${one(n.em)} points).`, 'Shorter, or size = "text".');
    if (n.text.dots && !/^(ItemName|Note|PlayerName|Speaker)$/.test(n.name)) add("letters", "look", n, `${quote(n)} ends in dots.`, "A shorter word, or the whole of it at the side.");
  }
  const sizes = cluster(words.filter((n) => n.em < 40).map((n) => n.em), (a, b) => b / a < 1.12), families = [...new Set(words.map((n) => n.text.font).filter(Boolean))];
  if (sizes.length > CRAFT.sizes + 1) add("letters", "bad", null, `${sizes.length} sizes of letters on one screen: ${sizes.map(one).join(", ")}.`, "Four are enough: title, name and button, sentence, note. Emphasis is weight, not a fifth size.");
  if (families.length > CRAFT.families) add("letters", "bad", null, `${families.length} families of letters on one screen: ${families.join(", ")}.`, "Two: one with character for the title, one quiet for everything else (fonts in ui.json).");

  // --- rows of equal things
  const rows = [];
  for (const [, list0] of kids) {
    const kinds = new Map();
    for (const c of list0) if ((!c.text || c.button) && !glass(c) && c.w > 24 && c.h > 16 && Math.abs(c.turn ?? 0) < 1 && !picture(c) && (c.button || isPlate(c)) && area(c.seen) > 0.9 * area(c.box)) { const kind = `${c.class}|${c.button}`; kinds.set(kind, [...(kinds.get(kind) ?? []), c]); }
    for (const some of kinds.values()) {
      const mw = median(some.map((c) => c.w)), mh = median(some.map((c) => c.h)), list = some.filter((c) => Math.abs(c.w - mw) < mw * 0.16 && Math.abs(c.h - mh) < mh * 0.16);
      if (list.length < 3) continue;
      rows.push(list);
      for (const axis of [0, 1]) {
        const lines = new Map();
        for (const c of list) { const at = (c.box[1 - axis] + c.box[3 - axis]) / 2, key = [...lines.keys()].find((k) => Math.abs(k - at) < Math.min(c.w, c.h) * 0.3) ?? at; lines.set(key, [...(lines.get(key) ?? []), c]); }
        for (const line of lines.values()) {
          if (line.length < 3) continue;
          line.sort((a, b) => a.box[axis] - b.box[axis]);
          const gaps = line.slice(1).map((c, i) => (c.box[axis] - line[i].box[axis + 2]) / u), m = median(gaps), long = line.map((c) => c.box[axis + 2] - c.box[axis]), high = line.map((c) => c.box[3 - axis] - c.box[1 - axis]), mid = line.map((c) => (c.box[1 - axis] + c.box[3 - axis]) / 2);
          if (gaps.some((g) => g < -6)) continue;
          const names = line.map((c) => c.name).slice(0, 4).join(", ");
          if (gaps.some((g) => Math.abs(g - m) > CRAFT.gap && Math.abs(g - m) < 30)) add("uneven", "bad", line[0], `The gaps between ${names} are ${gaps.map(one).join(", ")} points.`, "Equal things have equal gaps: one UI.row or UI.grid with one gap.");
          for (const [v, what] of [[long, axis ? "high" : "wide"], [high, axis ? "wide" : "high"]]) { const lo = Math.min(...v), hi = Math.max(...v); if ((hi - lo) / hi > CRAFT.equal[0] && hi - lo > CRAFT.gap * u && (hi - lo) / hi < CRAFT.equal[1]) add("uneven", "bad", line[0], `${names} are nearly but not equally ${what} (${v.map((x) => one(x / u)).join(", ")}).`, "Make them equal, or one clearly larger."); }
          const spread = (Math.max(...mid) - Math.min(...mid)) / u;
          if (spread > CRAFT.almost[0] && spread < 9) add("uneven", "bad", line[0], `${names} do not stand on one line (${one(spread)} points).`, "One line for a row.");
        }
      }
    }
  }
  for (const list of rows) { // the same piece stands at the same place in every card
    const pieces = new Map();
    for (const c of list) for (const k of kids.get(c.id) ?? []) if (!/^(Badge|New|Selected|Chosen|KeyHint)$/.test(k.name)) (pieces.get(k.name) ?? pieces.set(k.name, []).get(k.name)).push([c, k]);
    for (const [name, pairs] of pieces) {
      if (pairs.length !== list.length || new Set(pairs.map(([c]) => c)).size !== list.length) continue;
      const at = pairs.map(([c, k]) => [((k.box[0] + k.box[2]) / 2 - (c.box[0] + c.box[2]) / 2) / u, ((k.box[1] + k.box[3]) / 2 - c.box[1]) / u]), m = [median(at.map((p) => p[0])), median(at.map((p) => p[1]))];
      const off = pairs.filter((_, i) => [0, 1].some((a) => Math.abs(at[i][a] - m[a]) > 1.2 && Math.abs(at[i][a] - m[a]) < 9));
      if (off.length && off.length <= pairs.length / 2) add("uneven", "bad", off[0][1], `${name} stands elsewhere in ${off.map(([c]) => c.name).slice(0, 3).join(", ")} than in the other cards.`, "The same piece at the same place in every card.");
    }
  }

  // --- middle and margins
  for (const n of front) {
    if (!n.button || glass(n) || n.w > W * 0.5 || Math.abs(n.turn ?? 0) > 1) continue;
    const inside = front.filter((o) => o !== n && has(n, o) && !o.button && !o.up.concat(o).some((p) => /^(Badge|KeyHint)$/.test(p.name))), texts = inside.filter((o) => words.includes(o));
    if (texts.length < 1 || texts.length > 2 || n.h > 80 * u) continue;
    const plate = inside.filter((o) => o.ground?.alpha > 0.5 && o.w > n.w * 0.8 && o.h > n.h * 0.6).sort((a, b) => a.order - b.order).at(-1) ?? (n.ground?.alpha > 0.3 ? n : null);
    if (!plate) continue;
    const signs = inside.filter((o) => (o.image || o.class === "Frame") && o.w > 9 && o.w < 40 * u && Math.abs(o.w - o.h) < 2 && !iconPart(o) && o.up.some((p) => p.name === "Content" || p.name === "Row" || p.name === "Price")), b = [...texts.map(wordsBox), ...signs.map((o) => o.box)].reduce(join2, null);
    const left = b[0] - plate.box[0], right = plate.box[2] - b[2];
    if (texts.some((t) => t.text.dots || t.ground?.alpha > 0.5)) continue; // it ends in dots, or hangs on a tag of its own
    if (Math.min(left, right) < 1 && n.w > 30) { add("too-long", "bad", n, `What stands in the button ${n.name} is wider than the button by ${one(Math.max(-left, -right, 0) / u)} points.`, "Shorter words, or a wider button: UI.button{ width }."); continue; }
    if (texts.every((t) => t.align !== "Left") && left > 0 && right > 0 && Math.abs(left - right) / 2 > CRAFT.centre * u && Math.abs(left - right) < 24 * u && Math.max(left, right) < n.w * 0.45) add("middle", "look", n, `What stands in the button ${n.name} is ${one(Math.abs(left - right) / 2 / u)} points off its middle.`, "Centre the word and its sign together.");
  }

  // --- colours
  const loud = [];
  for (const n of front) {
    if (!n.button || glass(n)) continue;
    const plate = [n, ...front.filter((o) => has(n, o) && o !== n)].filter((o) => o.ground?.alpha > 0.5 && (o === n || !o.text) && o.w * o.h > n.w * n.h * 0.45).sort((a, b) => b.order - a.order)[0];
    if (plate && isGo(eye(tint(plate)))) loud.push(n);
  }
  const outer = loud.filter((n) => !loud.some((o) => o !== n && has(o, n)));
  if (outer.length > 1) add("two-main", "bad", outer[1], `${outer.map((n) => n.name).slice(0, 4).join(" and ")} are both green: green says "this can be done now", and only one thing is the main one.`, 'One button of kind "good" on a screen, all others "plain".');
  const hues = [];
  for (const n of front) {
    const paint = isPlate(n) ? [tint(n), area(n.seen)] : words.includes(n) ? [n.text.rgb, area(wordsBox(n)) * 0.3] : null;
    if (!paint) continue;
    const [L, C, h] = eye(paint[0]);
    if (C < 0.07 || L < 0.22 || paint[1] < 60 * u * u) continue;
    const old = hues.find((k) => hueGap(k.h, h) < 26);
    if (old) old.a += paint[1]; else hues.push({ h, a: paint[1], rgb: paint[0], n });
  }
  const hex = (c) => `#${c.map((v) => Math.round(Math.min(1, Math.max(0, v)) * 255).toString(16).padStart(2, "0")).join("").toUpperCase()}`;
  if (hues.length > CRAFT.hues) add("many-colours", hues.length > CRAFT.hues + 1 ? "bad" : "look", null, `${hues.length} colours on plates, buttons and words: ${hues.map((k) => hex(k.rgb)).join(", ")}.`, "Ground, ink, one accent, and only the meanings that are needed right now. Pictures of things may be colourful.");
  for (const list of rows) { // a colour that changes from card to card, and no word says why
    const slots = new Map();
    for (const c of list) for (const n of [c, ...front.filter((k) => k.up.includes(c))]) if (n.ground?.alpha > 0.5 && !n.text && !iconPart(n) && n.w > 8) { const key = n === c ? "" : `${n.name}|${Math.round((n.y - c.y) / 6)}|${Math.round((n.x - c.x) / 6)}`; (slots.get(key) ?? slots.set(key, []).get(key)).push([c, n]); }
    for (const pairs of slots.values()) {
      if (pairs.length < 3) continue;
      const kinds = [];
      for (const [, n] of pairs) { const e = eye(tint(n)); if (e[1] > 0.06 && !kinds.some((k) => hueGap(k[2], e[2]) < 20)) kinds.push(e); }
      if (kinds.length < 3) continue;
      const said = pairs.filter(([c]) => words.some((t) => t.up.includes(c) && RARITY.test(t.text.words))).length;
      if (said < pairs.length * 0.6) { add("unexplained", "bad", pairs[0][1], `${kinds.length} colours on ${pairs.length} equal pieces (${pairs[0][1].name}), and no word says why.`, "A colour that differs says something: write the word on the card (Rare, Epic), or take one colour."); break; }
    }
  }
  for (const n of words) if (n.em < 13 && !n.strokes.some((s) => s.words && s.alpha > 0.4)) { // notes on dark ground need more
    const ground = front.filter((o) => o.order < n.order && o.ground?.alpha > 0.9 && !o.text && !o.gradient && within(wordsBox(n), o.box, 1)).sort((a, b) => b.order - a.order)[0];
    if (!ground) continue;
    const c = contrast(ground.ground.rgb, n.text.rgb);
    if (eye(ground.ground.rgb)[0] < 0.35 && c < CRAFT.small && c >= 4.5) add("contrast", "look", n, `The note ${quote(n)} has a contrast of ${one(c)} on dark; small letters need ${CRAFT.small}.`, "A lighter step for notes on dark ground.");
  }

  // --- while playing the world stays
  if (!veil && !talk && !front.some((n) => (n.button && n.name === "Close") || (glass(n) && n.ground?.alpha > 0.95 && !n.gradient))) {
    const cell = 6 * u, X = Math.ceil(W / cell), Y = Math.ceil(H / cell), taken = new Uint8Array(X * Y);
    for (const n of front) if (!glass(n) && ((n.text && n.text.alpha > 0.15) || n.image || n.ground?.alpha > 0.3)) for (let y = Math.max(0, Math.floor(n.seen[1] / cell)); y < Math.min(Y, n.seen[3] / cell); y++) for (let x = Math.max(0, Math.floor(n.seen[0] / cell)); x < Math.min(X, n.seen[2] / cell); x++) taken[y * X + x] = 1;
    const share = taken.reduce((a, b) => a + b, 0) / (X * Y), cx = X >> 1, cy = Y >> 1;
    let best = 0;
    for (let t = 0; t <= cy; t++) for (let b = cy + 1; b <= Y; b++) {
      const full = (x) => { for (let y = t; y < b; y++) if (taken[y * X + x]) return true; return false; };
      if (full(cx)) continue;
      let l = cx, r = cx; while (l > 0 && !full(l - 1)) l--; while (r < X - 1 && !full(r + 1)) r++;
      best = Math.max(best, (b - t) * (r - l + 1));
    }
    best /= X * Y;
    if (share > 0 && share < 0.9 && (share > CRAFT.world || best < CRAFT.middle)) add("hides-world", share > CRAFT.world + 0.06 || best < CRAFT.middle - 0.1 ? "bad" : "look", null, `Signs cover ${Math.round(share * 100)} % of the glass and leave ${Math.round(best * 100)} % free around the middle while somebody plays; published games: 8 to 27 % and 48 to 76 %.`, "What is needed once an hour stands behind one button.");
  }

  for (const n of all) { delete n.up; delete n.box; delete n.clipBox; delete n.seen; }
  return out;
}

// The meanings of the colours are the same in every style, so a player who knows one game knows the next. Faults of a style as sentences.
const MEANS = [["good", 130, 168, "what can be done now"], ["bad", 18, 38, "something is lost"], ["gold", 68, 92, "the money of the game"], ["robux", 295, 335, "real money"]];
export function meanings(style) {
  const bad = [], c = style.colors ?? {}, look = (name) => (/^#[0-9A-F]{6}$/i.test(c[name] ?? "") ? eye(toRgb(c[name])) : null);
  for (const [name, from, to, what] of MEANS) { const e = look(name); if (e && (e[1] < 0.06 || e[2] < from || e[2] > to)) bad.push(`colors.${name} means "${what}" in every game of the kit, and ${c[name]} does not look like it (hue ${Math.round(e[2])}, wanted ${from} to ${to}).`); }
  const main = look("main");
  if (main && main[1] > 0.075) for (const [name, , , what] of MEANS.slice(0, 2)) { const e = look(name); if (e && hueGap(main[2], e[2]) < 22 && Math.abs(main[0] - e[0]) < 0.25) bad.push(`colors.main (${c.main}) is nearly colors.${name} (${c[name]}), which means "${what}". Move the accent away from it.`); }
  const off = look("off");
  if (off && off[1] > 0.065) bad.push(`colors.off is a colour of its own (${c.off}); what cannot be done now is the ground colour, only a little darker.`);
  const families = new Set(["title", "button", "number", "text"].map((voice) => style.fonts?.[voice]?.family).filter(Boolean));
  if (families.size > 2) bad.push(`${families.size} families of letters (${[...families].join(", ")}); two are enough, one with character and one quiet.`);
  return bad;
}
