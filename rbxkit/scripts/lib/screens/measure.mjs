// Finds what is wrong on a screen from the list of what lies where (nodes.mjs or the stage), without looking at a picture.
//   measure(shot) -> [{ check, state: "bad" | "look", path, say, do }]      shot: { nodes, view: { w, h, device, mm }, notch }
// Numbers cannot say whether a screen is beautiful. They find what nobody sees in a small picture: words that run out, buttons
// that no finger hits, letters that vanish on a bright ground, things under a thumb.
//
// Where the limits come from:
//   44 points      the least size of a touch target that Apple asks for; the parts of the kit keep it by themselves
//   9 mm           W3C, Mobile Web Best Practices; Roblox points to it in its own course on interface design
//   contrast 4.5   WCAG 2.2, 1.4.3, for normal text; 3 for letters from 24 points on
//   thumbs         the stick of Roblox takes the lower left, the jump button stands where TouchJump of the player scripts puts it
import { contrast, light } from "./style.mjs";

export const LIMITS = { button: 44, finger: 9, words: 9, contrast: 4.5, big: 3, groups: 6 };
const EMOJI = /\p{Extended_Pictographic}/u;
const PLAIN = [163 / 255, 162 / 255, 165 / 255];

const box = (n) => [n.x, n.y, n.x + n.w, n.y + n.h];
const wordsBox = (n) => [n.text.x, n.text.y, n.text.x + n.text.w, n.text.y + n.text.h];
const meet = (a, b) => [Math.max(a[0], b[0]), Math.max(a[1], b[1]), Math.min(a[2], b[2]), Math.min(a[3], b[3])];
const area = (b) => Math.max(0, b[2] - b[0]) * Math.max(0, b[3] - b[1]);
const has = (b, x, y) => x >= b[0] && x < b[2] && y >= b[1] && y < b[3];
const clipOf = (n) => (n.clip ? [n.clip[0], n.clip[1], n.clip[0] + n.clip[2], n.clip[1] + n.clip[3]] : [-1e9, -1e9, 1e9, 1e9]);
const whole = (v) => Math.round(v);
const quote = (n) => (n.text ? `"${n.text.words.length > 34 ? `${n.text.words.slice(0, 32)}…` : n.text.words}"` : n.name);

// What a gradient makes of a thing at one point of the screen: how much of it is left (0 to 1) and by what its colour is multiplied.
export function fadeAt(n, x, y) {
  const g = n.gradient;
  if (!g) return { left: 1, tint: [1, 1, 1] };
  const u = x - (n.x + n.w / 2) - (g.offset?.[0] ?? 0) * n.w, v = y - (n.y + n.h / 2) - (g.offset?.[1] ?? 0) * n.h, scale = g.scale || 1;
  let t;
  if (g.kind === "Radial") t = Math.hypot(u, v) / (Math.min(n.w, n.h) / 2) / scale;
  else if (g.kind === "Elliptical") t = Math.hypot(u / (n.w / 2), v / (n.h / 2)) / scale;
  else if (g.kind === "Conical") t = (((Math.atan2(v, u) - (g.turn * Math.PI) / 180) / (2 * Math.PI)) % 1 + 1) % 1;
  else { // from edge to edge through the middle, along its own direction
    const angle = (g.turn * Math.PI) / 180, c = Math.cos(angle), s = Math.sin(angle);
    t = 0.5 + (u * c + v * s) / (Math.min(Math.abs(c) > 1e-4 ? n.w / Math.abs(c) : Infinity, Math.abs(s) > 1e-4 ? n.h / Math.abs(s) : Infinity) * scale);
  }
  t = g.tile === "Repeat" ? ((t % 1) + 1) % 1 : Math.min(1, Math.max(0, t));
  const at = (points, width) => {
    if (!points?.length) return null;
    let k = points.findIndex((point) => point[0] >= t);
    if (k < 0) k = points.length - 1;
    const b = points[k], a = points[Math.max(0, k - 1)], part = b[0] === a[0] ? 1 : (t - a[0]) / (b[0] - a[0]);
    return Array.from({ length: width }, (_, i) => a[i + 1] + (b[i + 1] - a[i + 1]) * part);
  };
  return { left: 1 - (at(g.clear, 1)?.[0] ?? 0), tint: at(g.colors, 3) ?? [1, 1, 1] };
}
// The clearest point of a gradient says whether a thing is solid all over.
const solidFade = (n) => !n.gradient || !n.gradient.clear?.some((point) => point[1] > 0.1);

export function measure(shot) {
  const { view } = shot, out = [], W = view.w, H = view.h, touch = view.device === "touch", phone = touch && H < 600, mm = view.mm / H;
  const notch = shot.notch ?? [0, 0, 0, 0], glass = [notch[0], notch[1], W - notch[2], H - notch[3]];
  const nodes = shot.nodes.filter((n) => n.shown && n.w > 0.5 && n.h > 0.5 && n.gui !== "Backdrop"), byId = new Map(shot.nodes.map((n) => [n.id, n])); // also the hidden ones: a word belongs to its list even when the plate between them is not drawn
  const kids = new Map();
  for (const n of nodes) kids.set(n.parent, [...(kids.get(n.parent) ?? []), n]);
  const above = (n) => { const list = []; for (let at = byId.get(n.parent); at; at = byId.get(at.parent)) list.push(at); return list; };
  const inside = (n, other) => n === other || above(n).includes(other);
  const add = (check, state, n, say, todo) => out.push({ check, state, path: n.path, name: n.name, say, do: todo });
  const solid = nodes.filter((n) => n.ground && n.ground.alpha > 0.9 && Math.abs(n.turn) < 8);
  const hides = (o, x, y) => has(meet(box(o), clipOf(o)), x, y) && (solidFade(o) || fadeAt(o, x, y).left > 0.9);

  // A thing nobody presses that only catches fingers: the dark veil behind a window, the ground of a window.
  const shield = (n) => n.button && !kids.get(n.id)?.length && !n.text && (n.ground.alpha < 0.02 || (n.w >= W * 0.95 && n.h >= H * 0.95));
  const veil = nodes.filter((n) => shield(n) && n.ground.alpha > 0.1 && n.w >= W * 0.95 && n.h >= (H - 60) * 0.95).sort((a, b) => b.order - a.order)[0];
  const front = (n) => !veil || n.order > veil.order;
  const visibleBox = (n) => meet(meet(box(n), clipOf(n)), [0, 0, W, H]);
  const covered = (n, x, y) => solid.some((o) => o.order > n.order && !inside(o, n) && !inside(n, o) && hides(o, x, y));
  const turned = (n) => Math.abs(n.turn ?? 0) > 8;

  const buttons = nodes.filter((n) => n.button && !shield(n) && front(n) && !turned(n) && area(visibleBox(n)) > 0.5 * n.w * n.h);
  const words = nodes.filter((n) => n.text && n.text.alpha > 0.15 && n.text.words.trim() && !turned(n) && front(n));

  // --- out of the screen, out of the box
  for (const n of words) {
    const b = wordsBox(n), clip = clipOf(n), scrolls = above(n).find((one) => one.scroll);
    const shown = meet(b, clip);
    if (area(shown) <= 0.02 * area(b)) continue; // scrolled away
    const free = scrolls ? [scrolls.x, -1e9, scrolls.x + scrolls.w, 1e9] : glass;
    const over = [free[0] - b[0], free[1] - b[1], b[2] - free[2], b[3] - free[3]], side = over.indexOf(Math.max(...over));
    const where = ["left", "top", "right", "bottom"][side];
    if (over[side] > 1.5) add("cut-off", "bad", n, `${quote(n)} runs ${whole(over[side])} points out of the ${scrolls ? "list" : "screen"} (${where}).`, "Give it less room: a fixed width with UI.text{ width, height }, or a shorter sentence.");
    else if (!scrolls && n.clip) {
      const cut = [clip[0] - b[0], clip[1] - b[1], b[2] - clip[2], b[3] - clip[3]], worst = Math.max(...cut);
      if (worst > 2 && !above(n).some((one) => one.scroll)) add("cut-off", "bad", n, `${quote(n)} is cut off by ${whole(worst)} points (${["left", "top", "right", "bottom"][cut.indexOf(worst)]}).`, "The frame around it clips. Make the frame larger or the words shorter.");
    }
    const wide = n.text.w - n.text.room[0], high = n.text.h - n.text.room[1];
    if (wide > 2 && n.text.room[0] > 0 && over[side] <= 1.5) add("too-long", "bad", n, `${quote(n)} is ${whole(wide)} points wider than its box.`, "Let the words shrink (UI.text with width and height), wrap, or let the box grow.");
    else if (high > 3 && n.text.lines > 1 && over[side] <= 1.5) add("too-long", "bad", n, `${quote(n)} needs ${n.text.lines} lines, ${whole(high)} points more than its box is high.`, "Fewer words, a higher box, or a smaller size.");
    else if (n.text.cut) add("too-long", "look", n, `${quote(n)} is so long that a word is broken in the middle.`, "A shorter word or a wider box.");
    if (n.text.px < LIMITS.words) add("small-words", "bad", n, `${quote(n)} is written in ${Math.round(n.text.px * 10) / 10} points. Nobody reads less than ${LIMITS.words}.`, "Use the sizes of the kit (tiny is the smallest) and give the words more room.");
    if (EMOJI.test(n.text.words)) add("emoji", "look", n, `${quote(n)} holds an emoji. It looks different on every device and like a generated page.`, "Draw it: UI.icon(name, size).");
    if (/^(Button|Label|TextBox|TextLabel)$/.test(n.text.words)) add("default-look", "bad", n, `Somebody forgot to write what stands in ${n.path}: "${n.text.words}".`, "Write the words, or take the thing away.");
  }
  for (const n of buttons) {
    const b = box(n), over = [glass[0] - b[0], -b[1], b[2] - glass[2], b[3] - glass[3]], worst = Math.max(...over), scrolls = above(n).some((one) => one.scroll);
    if (worst > 2 && !scrolls) add("cut-off", "bad", n, `The button ${n.name} stands ${whole(worst)} points out of the screen (${["left", "top", "right", "bottom"][over.indexOf(worst)]}).`, "Use UI.box and a list instead of fixed places, or anchor it to the edge it belongs to.");
  }

  // --- fingers
  if (touch) for (const n of buttons) {
    const least = Math.min(n.w, n.h), most = Math.max(n.w, n.h);
    if (least < LIMITS.button - 0.6) add("small-button", "bad", n, `The button ${n.name} is ${whole(n.w)} x ${whole(n.h)} points; ${LIMITS.button} is the least on each side.`, "UI.button and UI.iconButton keep this by themselves. For an own button: Core.least() units.");
    else if (most * mm < LIMITS.finger - 0.15) add("small-button", "look", n, `The button ${n.name} is ${(most * mm).toFixed(1)} mm wide on this glass; a finger needs ${LIMITS.finger}.`, "Make it wider, or give it more room around the picture: UI.iconButton{ reach }.");
  }
  const real = buttons.filter((n) => !buttons.some((o) => o !== n && inside(o, n)));
  for (let i = 0; i < real.length; i++) for (let k = i + 1; k < real.length; k++) {
    const a = real[i], b = real[k], both = meet(visibleBox(a), visibleBox(b)), w = both[2] - both[0], h = both[3] - both[1];
    if (w > 5 && h > 5 && area(both) > 0.06 * Math.min(a.w * a.h, b.w * b.h)) add("overlap", "bad", b, `The buttons ${a.name} and ${b.name} lie ${whole(Math.min(w, h))} points over each other.`, "Put both into one frame with UI.row, then they cannot meet.");
  }
  for (const n of buttons) {
    const part = visibleBox(n), x = (part[0] + part[2]) / 2, y = (part[1] + part[3]) / 2; // in a list half of it may be scrolled away
    const top = nodes.filter((o) => o.button && has(meet(box(o), clipOf(o)), x, y)).sort((a, b) => b.order - a.order)[0];
    if (top && top !== n && !inside(top, n) && !inside(n, top)) add("covered", "bad", n, `A finger on the middle of ${n.name} hits ${top.path} instead.`, "Give it a higher ZIndex, or move one of the two.");
  }
  for (let i = 0; i < words.length; i++) for (let k = i + 1; k < words.length; k++) { // the empty rim of a tall font may touch, the letters may not
    const a = words[i], b = words[k], one = meet(wordsBox(a), clipOf(a)), two = meet(wordsBox(b), clipOf(b)), both = meet(one, two);
    if (both[2] - both[0] < 3 || both[3] - both[1] < Math.max(4, 0.24 * Math.min(a.text.px, b.text.px)) || area(both) < 0.15 * Math.min(area(one), area(two))) continue;
    const x = (both[0] + both[2]) / 2, y = (both[1] + both[3]) / 2;
    const [low, high] = a.order < b.order ? [a, b] : [b, a];
    if (solid.some((o) => o.order > low.order && o.order < high.order && hides(o, x, y))) continue; // a plate lies between them
    if (high.name === "FloatingText" || (high.gui === "Notifications") !== (low.gui === "Notifications")) continue; // messages may pass over things for a moment
    add("overlap", "bad", high, `${quote(low)} and ${quote(high)} stand over each other.`, "Give each its own place in a list, or its own line.");
  }
  for (const n of words) { // half of a sentence lies under something else
    const b = meet(wordsBox(n), clipOf(n)), size = area(b);
    if (size <= 0) continue;
    for (const o of solid) {
      if (o.order < n.order || inside(o, n) || inside(n, o) || (o.gui === "Notifications" && o.gui !== n.gui)) continue;
      const both = meet(b, meet(box(o), clipOf(o))), part = area(both) / size;
      if (part < 0.12 || !hides(o, (both[0] + both[2]) / 2, (both[1] + both[3]) / 2)) continue;
      add("covered", "bad", n, `${quote(n)} is ${part > 0.9 ? "hidden" : "half hidden"} by ${o.path.split(".").slice(-2).join(".")}.`, "There is not enough room: leave something out on small screens, or let the words shrink.");
      break;
    }
  }
  const talk = nodes.some((n) => n.name === "Dialogue"); // nobody walks while somebody speaks: the panel may lie where the thumbs rest
  if (phone && !veil && !talk) {
    const [left, , right, bottom] = notch, stick = [0, H * 0.6, left + (W - left - right) / 3, H], jump = [W - right - 95, H - bottom - 90, W - right - 25, H - bottom - 20], zones = [[stick, "the left thumb", "above it, or into the middle"], [jump, "the jump button", "left of it"]];
    for (const [zone, who, where] of zones) for (const n of nodes) {
      const shows = n.button ? !shield(n) : (n.text && n.text.alpha > 0.15) || (n.ground && n.ground.alpha > 0.4 && !n.gradient);
      if (!shows || turned(n) || n.w >= W * 0.95 || above(n).some((one) => one.button)) continue;
      const both = meet(n.text && !n.button ? wordsBox(n) : visibleBox(n), zone);
      if (both[2] - both[0] < 4 || both[3] - both[1] < 4) continue;
      if (n.button) add("thumbs", "bad", n, `The button ${n.name} lies under ${who}.`, `Move it ${where}. The parts of UI.hud stand free by themselves.`);
      else if (!above(n).some((one) => one.ground?.alpha > 0.4)) add("thumbs", "look", n, `${n.text ? quote(n) : n.name} lies under ${who}: nobody sees it while playing.`, `Move it ${where}.`);
    }
  }
  if (touch) for (const n of nodes) { // the round button and the pill of Roblox in the upper left corner
    if (!n.button && !(n.text && n.text.alpha > 0.15)) continue;
    if (shield(n) || n.w >= W * 0.95 || turned(n) || !front(n)) continue;
    const both = meet(n.text ? wordsBox(n) : box(n), [notch[0] + 16, 12, notch[0] + 164, 56]);
    if (both[2] - both[0] > 3 && both[3] - both[1] > 3) add("top-bar", "bad", n, `${n.text ? quote(n) : n.name} lies under the buttons of Roblox at the top.`, "Leave ScreenInsets of the ScreenGui as it is (CoreUISafeInsets), or start right of 172 points.");
  }

  // --- can the words be read
  for (const n of words) {
    const b = wordsBox(n), x = (b[0] + b[2]) / 2, y = (b[1] + b[3]) / 2, clip = clipOf(n);
    if (!has(clip, x, y) || covered(n, x, y)) continue;
    let ground = null; // null is the world: nobody knows its colour
    for (const o of [...nodes].sort((p, q) => p.order - q.order)) {
      if (o.order > n.order || !o.ground || o.ground.alpha < 0.05 || turned(o) || !has(meet(box(o), clipOf(o)), x, y)) continue;
      const { left, tint } = fadeAt(o, x, y), alpha = o.ground.alpha * left, color = o.ground.rgb.map((v, i) => v * tint[i]);
      if (alpha < 0.03) continue;
      if (alpha > 0.5) ground = ground && alpha < 0.98 ? color.map((v, i) => v * alpha + ground[i] * (1 - alpha)) : color;
      else if (ground) ground = color.map((v, i) => v * alpha + ground[i] * (1 - alpha));
    }
    const line = n.strokes.find((one) => one.words && one.alpha > 0.4 && one.wide >= 0.9), least = n.text.px >= 24 ? LIMITS.big : LIMITS.contrast;
    const against = ground ? contrast(ground, n.text.rgb) : 0, edge = line ? contrast(line.rgb, n.text.rgb) : 0; // a line in the colour of the letters only makes them thicker
    if (against >= least - 0.05 || edge >= 3) continue;
    if (ground) add("contrast", "bad", n, `${quote(n)} has a contrast of ${against.toFixed(1)}; ${least} is the least.`, light(ground) > 0.35 ? "Darker letters or a lighter ground: UI.text{ color, on } finds the right step." : "Lighter letters or a darker ground: UI.text{ color, on } finds the right step.");
    else if (line) add("contrast", "bad", n, `The outline of ${quote(n)} has nearly the colour of the letters.`, "Outline and letters must be light and dark.");
    else add("contrast", "bad", n, `${quote(n)} stands on the bare world without an outline: on snow or in the night it vanishes.`, 'UI.text(words, { outline = "ink" }), or a plate behind it.');
  }

  // --- what Roblox gives a new thing
  for (const n of nodes) {
    if (!n.ground || n.ground.alpha < 0.05) continue;
    if (n.border > 0) add("default-look", "bad", n, `${n.path} has the black line of a new object (BorderSizePixel).`, "Make it with UI.make, or set BorderSizePixel = 0.");
    if (PLAIN.every((v, i) => Math.abs(v - n.ground.rgb[i]) < 0.006)) add("default-look", "bad", n, `${n.path} is in the grey of a new object.`, 'Give it a colour of the style: BackgroundColor3 = "card".');
  }
  for (const n of words) if (/^(Legacy|LegacyArial|LegacyArimo)$/.test(n.text.font ?? "")) add("default-look", "bad", n, `${quote(n)} is written in the font of a new label.`, "UI.text takes the font of the style.");
  for (const n of nodes) {
    const colors = n.gradient?.colors?.map((point) => point.slice(1));
    if (!colors || colors.length < 2 || !solidFade(n)) continue;
    const base = n.ground?.rgb ?? [1, 1, 1], hue = (c) => { const [r, g, b] = c.map((v, i) => v * base[i]), max = Math.max(r, g, b), min = Math.min(r, g, b); if (max - min < 0.25) return -1; return 60 * (max === r ? ((g - b) / (max - min) + 6) % 6 : max === g ? (b - r) / (max - min) + 2 : (r - g) / (max - min) + 4); };
    const first = hue(colors[0]), last = hue(colors.at(-1));
    if (first > 225 && first < 295 && last > 225 && last < 330 && Math.abs(first - last) > 12) add("default-look", "look", n, `${n.path} fades from blue to violet: the look of every generated page.`, "Take the two colours from the world of the game.");
  }

  // --- how much is on it at once
  if (!veil && !talk) {
    const seen = nodes.filter((n) => (n.text || n.button || n.image) && n.gui !== "Notifications" && !shield(n) && n.w < W * 0.9 && area(visibleBox(n)) > 0), group = seen.map((_, i) => i), find = (i) => (group[i] === i ? i : (group[i] = find(group[i]))), near = Math.max(14, H / 40);
    for (let i = 0; i < seen.length; i++) for (let k = i + 1; k < seen.length; k++) {
      const a = box(seen[i]), b = box(seen[k]);
      if (a[0] - near < b[2] && b[0] - near < a[2] && a[1] - near < b[3] && b[1] - near < a[3]) group[find(i)] = find(k);
    }
    const count = new Set(seen.map((_, i) => find(i))).size;
    if (count > LIMITS.groups) out.push({ check: "crowded", state: "look", path: "the whole screen", name: "", say: `${count} separate groups are on the screen at once; ${LIMITS.groups} is a lot already.`, do: "Money, health, two to four buttons, one goal. The rest opens when it is wanted." });
  }
  return tidy(out);
}

// The same screen on small and on large glass: words that shrink to fit must grow with the screen. Their boxes do, but
// MaxTextSize of a UITextSizeConstraint is counted in pixels, UIScale does not touch it.
export function compare(small, large) {
  const key = (n) => `${n.path}|${n.text.words}`, before = new Map(small.nodes.filter((n) => n.shown && n.text?.scaled).map((n) => [key(n), n])), out = [];
  for (const n of large.nodes) {
    const old = n.shown && n.text?.scaled ? before.get(key(n)) : null;
    if (!old || n.text.room[1] < old.text.room[1] * 1.3 || n.text.px > old.text.px * 1.15 || n.text.px > 30) continue;
    if (n.text.w > n.text.room[0] * 0.85) continue; // it is the width that holds it back
    out.push({ check: "small-words", state: "look", path: n.path, name: n.name, say: `${quote(n)} does not grow with the screen: ${whole(old.text.px)} points on a phone, ${whole(n.text.px)} on this glass.`, do: "MaxTextSize is counted in pixels and UIScale does not touch it: UI.text with width and height takes care of that." });
  }
  return tidy(out);
}

// The same fault in twenty cards is one fault: the same name in the same window, or neighbours in one frame.
export function tidy(list) {
  const rows = new Map();
  for (const one of list) {
    const words = one.path.split("."), place = ["small-button", "covered", "cut-off", "small-words"].includes(one.check) ? words.slice(0, -1).join(".") : `${one.name}|${words.slice(0, 3).join(".")}`;
    const key = `${one.check}|${one.state}|${place}`, old = rows.get(key);
    if (old) old.more = (old.more ?? 0) + 1;
    else rows.set(key, { ...one });
  }
  return [...rows.values()].sort((a, b) => (a.state === b.state ? 0 : a.state === "bad" ? -1 : 1)).map((one) => (one.more ? { ...one, say: `${one.say} And ${one.more} more like it.` } : one));
}
