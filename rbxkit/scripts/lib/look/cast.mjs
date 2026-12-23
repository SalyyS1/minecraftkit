// Who stands at the Npc marks: in the game Kit/People and Kit/Creatures fill them when it starts, so a place file holds only unseen marks.
// This puts dressed figures there for the pictures and the walk page. People are a likeness: body, skin, hair, hat and the main colours of
// their clothes, the thing in the hand; the creatures are the solids of data/creatures.json, as the game builds them before any upload.
//
//   const who = addCast(scene, { people, creatures })       adds parts to scene.parts; gives { stands: 5, unknown: ["mai"] }
import { inside } from "./world.mjs";

// main colours of the clothes in data/people.json: shirt, apron or vest over it; trousers
const SHIRTS = { "shirt-fishmonger": ["#e9e2d0", "#2f6f73"], "shirt-baker": ["#f1e6d2", "#fbf7ee"], "shirt-grocer": ["#7f9a4a", "#5a4632"], "shirt-harbour": ["#27384f", null], "shirt-keeper": ["#c9a23e", null], "shirt-smith": ["#8b8478", "#54402f"], "shirt-tailor": ["#7a4a66", "#efe6d6"], "shirt-curator": ["#4a5d73", null], "shirt-explorer": ["#b99a68", null], "shirt-deckhand": ["#e8e4da", "#b04a3a"] };
const TROUSERS = { "pants-boots": "#46505a", "pants-baker": "#6d5a48", "pants-jeans": "#46618a", "pants-smart": "#2d3340", "pants-work": "#4f4338", "pants-skirt": "#5b3f52", "pants-short": "#7a6a4c", "pants-sailor": "#2f4a6a" };
const rgbOf = (hex) => [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255), darker = (c, k) => c.map((v) => v * k);
const STILL = [0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1];
export function times(a, b) { // CFrame times CFrame, both as 12 numbers
  const out = [0, 1, 2].map((k) => a[k] + a[3 + k * 3] * b[0] + a[4 + k * 3] * b[1] + a[5 + k * 3] * b[2]);
  for (let i = 0; i < 3; i++) for (let j = 0; j < 3; j++) out.push(a[3 + i * 3] * b[3 + j] + a[4 + i * 3] * b[6 + j] + a[5 + i * 3] * b[9 + j]);
  return out;
}
const turned = (at = [0, 0, 0], rot = [0, 0, 0]) => { const r = rot.map((v) => (v * Math.PI) / 180); return inside(inside(inside([...at, ...STILL.slice(3)], 0, 0, 0, r[0], "x"), 0, 0, 0, r[1], "y"), 0, 0, 0, r[2], "z"); };
function along(a, b) { // looks from a to b, its -z on the way
  const z = a.map((v, i) => v - b[i] - (i ? 1e-4 : 0)), l = Math.hypot(...z) || 1, Z = z.map((v) => v / l), x0 = Math.abs(Z[1]) > 0.999 ? [1, 0, 0] : [Z[2], 0, -Z[0]], m = Math.hypot(...x0), X = x0.map((v) => v / m), Y = [Z[1] * X[2] - Z[2] * X[1], Z[2] * X[0] - Z[0] * X[2], Z[0] * X[1] - Z[1] * X[0]];
  return [...a.map((v, i) => (v + b[i]) / 2), X[0], Y[0], Z[0], X[1], Y[1], Z[1], X[2], Y[2], Z[2]];
}

// The solids of a creature or of a thing somebody holds, feet or grip at the frame `at`.
function solids(add, one, at, size = 1) {
  for (const piece of one.pieces) for (const s of piece.plain ?? []) {
    let moved = STILL; for (const way of s.moved ?? []) moved = times(turned(way.at, way.rot), moved);
    const put = (kind, dims, c) => { const w = times(moved, c); add(kind, dims.map((v) => v * size), times(at, [w[0] * size, w[1] * size, w[2] * size, ...w.slice(3)]), rgbOf(s.colour)); };
    if (s.kind === "egg") put("egg", s.size, turned(s.at, s.rot));
    else if (s.kind === "can") { const w = s.r1 ? s.r1 + s.r2 : s.size[0]; put("cylinder", [s.size[1], w, w], inside(turned(s.at, s.rot), 0, 0, 0, Math.PI / 2, "z")); }
    else if (s.kind === "pill") {
      const thick = Math.max(s.r1, s.r2), long = Math.hypot(...s.b.map((v, i) => v - s.a[i])), middle = along(s.a, s.b);
      if (long < thick * 1.6 || Math.abs(s.r1 - s.r2) > thick * 0.45) put("egg", [thick * 2, thick * 2, long + s.r1 + s.r2], middle);
      else { put("cylinder", [long, s.r1 + s.r2, s.r1 + s.r2], inside(middle, 0, 0, 0, Math.PI / 2, "y")); put("egg", [s.r1 * 2, s.r1 * 2, s.r1 * 2], [...s.a, ...STILL.slice(3)]); put("egg", [s.r2 * 2, s.r2 * 2, s.r2 * 2], [...s.b, ...STILL.slice(3)]); }
    } else put("block", s.size, turned(s.at, s.rot));
  }
}

function person(add, who, at, things) {
  const skin = rgbOf(who.skin ?? "#e2ab84"), [shirt, over] = (SHIRTS[who.shirt] ?? ["#7c8794", null]).map((c) => c && rgbOf(c)), legs = rgbOf(TROUSERS[who.pants] ?? "#3f4652"), tints = Object.values(who.tint ?? {}), hair = rgbOf(who.slots?.Hair && tints[0] ? tints[0] : "#4a3023"), wide = who.scale?.width ?? 1, high = who.scale?.height ?? 1, block = who.body === "block";
  const c = at.slice(), box = (frame, x, y, z, s, colour, kind = block ? "block" : "head") => add(kind, [s[0] * wide, s[1] * high, s[2] * wide], inside(frame, x * wide, y * high, z * wide), colour), can = (frame, y, d, long, colour) => (block ? box(frame, 0, y, 0, [d, long, d], colour, "block") : add("cylinder", [long * high, d * wide, d * wide], inside(frame, 0, y * high, 0, Math.PI / 2, "z"), colour));
  const held = who.hold?.[0];
  for (const side of [-1, 1]) {
    const leg = inside(c, side * 0.44 * wide, 1.95 * high, 0, side * 0.05, "z"); can(leg, -0.78, 0.8, 1.7, legs); box(leg, 0, -1.72, -0.12, [0.84, 0.46, 1.12], darker(legs, 0.45), block ? "block" : "egg");
    // the hand that holds something is bent forward; the figure looks along -z, its right hand is on +x
    const busy = held && (held.hand === "Both" || (held.hand === "Right") === (side > 0)), arm = inside(inside(c, side * 1.02 * wide, 3.45 * high, 0, busy ? 0.55 : -0.08, "x"), 0, 0, 0, side * (held?.hand === "Both" ? -0.12 : 0.16), "z");
    can(arm, -0.42, 0.66, 1.0, shirt); const low = inside(arm, 0, -0.9 * high, 0, busy ? 1.0 : 0.15, "x"); can(low, -0.3, 0.52, 0.7, skin); box(low, 0, -0.72, 0, [0.58, 0.58, 0.58], skin, block ? "block" : "egg");
    if (busy && things[held.prop] && (held.hand !== "Both" || side > 0)) { const grip = held.hand === "Both" ? inside(c, 0, 2.75 * high, -1.35) : inside(low, 0, -0.78 * high, 0, -1.45, "x"); solids(add, things[held.prop], grip, held.size ?? 1); }
  }
  box(c, 0, 2.72, 0, [1.72, 1.9, 1.2], shirt); if (over) { box(c, 0, 2.55, -0.12, [1.5, 1.7, 1.12], over); } box(c, 0, 1.98, 0, [1.66, 0.46, 1.22], darker(legs, 0.7));
  const head = inside(c, 0, 4.26 * high, 0, 0.12, "y"); box(head, 0, 0, 0, [1.42, 1.4, 1.38], skin, block ? "head" : "egg");
  for (const side of [-1, 1]) box(head, side * 0.26, 0.04, -0.66, [0.16, 0.26, 0.1], [0.08, 0.07, 0.09], "egg");
  if (who.slots?.Face) box(head, 0, -0.42, -0.42, [1.0, 0.62, 0.62], tints[0] ? rgbOf(tints[0]) : hair, "egg");
  box(head, 0, 0.2, 0.14, [1.54, 1.36, 1.42], hair, "egg");
  if (who.slots?.Hat) { const cap = darker(over ?? shirt, 0.72); add("cylinder", [0.16, 2.1 * wide, 2.1 * wide], inside(head, 0, 0.42 * high, 0, Math.PI / 2, "z"), cap); box(head, 0, 0.72, 0, [1.44, 0.86, 1.44], cap, "head"); }
}

export function addCast(scene, { people = [], creatures = [] } = {}) {
  const folk = new Map(people.map((p) => [p.id, p])), beasts = new Map(creatures.map((c) => [c.id, c])), things = Object.fromEntries(beasts), unknown = new Set(); let stands = 0, next = scene.parts.reduce((most, p) => Math.max(most, p.id), 0) + 1;
  for (const mark of scene.parts.slice()) {
    if (!mark.tags?.includes("Npc") || !mark.attr?.Id || mark.t < 0.98) continue;
    const id = String(mark.attr.Id), who = folk.get(id), beast = beasts.get(id); if (!who && !beast) { unknown.add(id); continue; }
    const feet = inside(mark.c, 0, -mark.s[1] / 2, 0), n = who?.name ?? beast.title ?? id;
    const add = (kind, s, c, rgb) => scene.parts.push({ id: next++, n, path: `${mark.path}/${n}`, cls: "Part", k: kind === "egg" ? "ball" : kind, ...(kind === "egg" ? { box: s } : {}), s, c, rgb, m: "SmoothPlastic", t: 0, r: 0, sh: true, anchored: true, collide: false, touch: false, ...(mark.g ? { g: mark.g } : {}) });
    if (who) person(add, who, feet, things); else solids(add, beast, feet, Number(mark.attr.Size) || 1);
    stands++;
  }
  return { stands, unknown: [...unknown] };
}
