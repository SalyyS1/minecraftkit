// Counts the signs by which players recognise a cheap or machine-made game: untouched light, grey plastic, everything
// straight, default windows, silence. The lines are drawn in data/cheap-signs.json from finished official templates.
// A place that passes is not beautiful by that: somebody has to look at the pictures of rbx look.
import { bare, dotted } from "./luau/know.mjs";
import { namesLikeAGenerator } from "./names.mjs";
import { Heap } from "./place/rules.mjs";
import { finding } from "./rules.mjs";

const near = (a, b, slack = 3) => a && a.reduce((sum, v, i) => sum + Math.abs(Math.round(v * 255) - b[i]), 0) <= slack;
const close = (a, b) => typeof a === "number" && Math.abs(a - b) < 0.02;
const percent = (a, b) => (b > 0 ? (100 * a) / b : 0);
const visible = (part) => part.t < 0.95;
const surface = ({ s }) => 2 * (s[0] * s[1] + s[1] * s[2] + s[0] * s[2]);

function light(scene, signs, out) {
  const L = scene.lighting, air = L.atmosphere, limit = signs["default-light"];
  if (L.time === undefined) return;
  const same = [near(L.ambient, [70, 70, 70]), near(L.outdoor, [70, 70, 70]), close(L.brightness, 3), near(L.shiftTop, [0, 0, 0]), close(L.softness, 0.2), close(L.diffuse, 1), air && close(air.density, 0.3), air && near(air.color, [199, 199, 199]), air && close(air.haze, 0), /6444884337/.test(L.sky?.bk ?? "")].filter(Boolean).length;
  if (same >= limit.look) out.push(finding("default-light", { say: `${same} of 10 values of the light are those of a new empty place.`, ...(same >= limit.bad ? { state: "bad" } : {}) }));
  if (air && near(air.color, signs["brown-air"].color) && near(air.decay, signs["brown-air"].decay)) out.push(finding("brown-air", { say: "The Atmosphere has the brown colours the engine gives when nobody chooses any." }));
  else if (!air && L.fog.far > signs["no-air"].look && scene.parts.length > 60) out.push(finding("no-air", { say: "There is neither an Atmosphere nor fog: far things are as strong as near ones." }));
}

function hueOf([r, g, b]) {
  const most = Math.max(r, g, b), least = Math.min(r, g, b), strong = most > 0 ? (most - least) / most : 0;
  if (strong <= 0.18 || most <= 0.12) return { strong: 0, hue: null };
  const h = most === r ? ((g - b) / (most - least) + 6) % 6 : most === g ? (b - r) / (most - least) + 2 : (r - g) / (most - least) + 4;
  return { strong: strong > 0.8 && most > 0.6 ? 1 : 0, hue: Math.round(h * 2) % 12 };
}

function world(scene, signs, heap, out) {
  const parts = scene.parts.filter(visible), ground = parts.find((part) => part.n === "Baseplate" && Math.max(part.s[0], part.s[2]) >= 400);
  if (ground && ground.c[1] > -100 && signs.baseplate.colors.some((color) => near(ground.rgb, color, 6))) out.push(finding("baseplate", { path: ground.thing.path(), say: `The grey plate of a new place is still there, ${Math.round(ground.s[0])} x ${Math.round(ground.s[2])} studs.` }));
  const own = parts.filter((part) => part !== ground);
  if (own.length < 12) return;
  let area = 0, neon = 0, strong = 0, turned = 0, small = 0;
  const hues = new Map(), grey = [], copies = new Map();
  for (const part of own) {
    const size = surface(part), color = hueOf(part.rgb);
    area += size;
    if (part.m === "Neon" && part.t < 0.5) neon += size;
    if (color.hue !== null) hues.set(color.hue, (hues.get(color.hue) ?? 0) + size);
    strong += color.strong * size;
    // a mesh with an own picture keeps the grey under it
    const painted = part.k === "mesh" && ((part.thing.get("TextureID") ?? "") !== "" || part.thing.kids.some((kid) => kid.cls === "SurfaceAppearance" || kid.cls === "SpecialMesh"));
    const dressed = part.thing.kids.some((kid) => ["Texture", "Decal", "SurfaceGui"].includes(kid.cls)) || part.thing.get("MaterialVariant");
    if (["Plastic", "SmoothPlastic"].includes(part.m) && !painted && !dressed && [[163, 162, 165], [248, 248, 248], [242, 243, 243]].some((plain) => near(part.rgb, plain))) grey.push(part);
    const { c, s } = part;
    if (s[1] < 30 && s[0] < 40 && s[2] < 40 && Math.abs(c[8]) < 0.05) {
      small++;
      const yaw = (((Math.atan2(c[5], c[11]) * 180) / Math.PI) % 90 + 90) % 90;
      if (yaw > 1 && yaw < 89) turned++;
    }
    if (part.cls === "MeshPart") {
      const key = [part.thing.get("MeshId") ?? "", ...s.map((v) => v.toFixed(1)), ...part.rgb.map((v) => Math.round(v * 255)), Math.round((Math.atan2(c[5], c[11]) * 180) / Math.PI / 5)].join("|");
      copies.set(key, [...(copies.get(key) ?? []), part]);
    }
  }
  const glow = percent(neon, area), left = percent(grey.length, own.length), families = [...hues.values()].filter((size) => size / area > 0.03).length;
  if (glow > signs.glow.look) out.push(finding("too-much-glow", { say: `${glow.toFixed(1)} % of the visible surface glows (finished games: up to ${signs.glow.look}).` }));
  if (left > signs["grey-left"].look && grey.length >= signs["grey-left"].least) out.push(finding("grey-left", { path: grey[0].thing.path(), count: grey.length, more: grey.slice(1, 40).map((part) => ({ path: part.thing.path() })), say: `${Math.round(left)} % of the parts (${grey.length}) still have the grey or white of a new part, first ${grey[0].path}.`, ...(left > signs["grey-left"].bad ? { state: "bad" } : {}) }));
  if (families >= signs["too-many-colours"].look) out.push(finding("too-many-colours", { say: `${families} families of colours share the picture; finished games use 2 to 5.` }));
  else if (percent(strong, area) > signs["too-many-colours"].strong) out.push(finding("too-many-colours", { say: `Very strong colours cover ${Math.round(percent(strong, area))} % of the surface.` }));
  if (small >= signs["all-straight"].least && percent(turned, small) < signs["all-straight"].look) out.push(finding("all-straight", { say: `Of ${small} small parts ${turned ? `only ${turned} are` : "not one is"} turned: everything stands in rows.` }));
  const most = [...copies.values()].sort((a, b) => b.length - a.length)[0] ?? [];
  if (most.length > signs["same-copies"].look) out.push(finding("same-copies", { path: most[0].thing.path(), say: `${most.length} copies of ${most[0].n} have the same size, colour and turning.` }));

  const { look: plain, odd, least } = signs["invented-names"];
  for (const { kind, ...one } of namesLikeAGenerator(scene, { plain, odd, least })) out.push(finding("invented-names", one));

  const byId = new Map(scene.parts.map((part) => [part.id, part]));
  const dark = scene.lights.filter((one) => {
    const part = byId.get(one.part);
    if (!part) return false;
    if (part.m === "Neon") return false;
    const beside = part.thing.parent?.kids ?? [];
    if (beside.length <= 60 && beside.some((kid) => kid.get?.("Material") === 288 || kid.cls === "Fire")) return false;
    return ![...part.thing.all()].some((kid) => kid.cls === "ParticleEmitter" || kid.cls === "Fire" || kid.cls === "Beam");
  });
  const lamps = signs["lamp-without-lamp"];
  if (dark.length >= lamps.least && percent(dark.length, scene.lights.length) > lamps.look && dark.length === scene.lights.length) out.push(finding("lamp-without-lamp", { path: dark[0].thing.path(), say: `None of the ${dark.length} lights has a glowing thing beside it, first ${dark[0].path}.` }));
  for (const one of scene.emit) {
    if (one.k !== "ParticleEmitter" || !one.on || !(one.rate > 0)) continue;
    const fade = one.thing.get("Transparency"), plain = !fade || (fade.length === 2 && fade[0][1] === fade[1][1]);
    if ((!one.tex || /sparkles_main/.test(one.tex)) && plain) heap.add("default-sparkles", "", one.thing.path(), (n, first) => ({ say: `${n === 1 ? "1 stream" : `${n} streams`} of particles ${n === 1 ? "shows" : "show"} the untouched white stars (first ${first}).` }));
  }
}

// What the world kit found while it made the world (gen/world-check.json): each kind once, with the number.
// It knows pieces by name, so its sentences go before ours about the same thing: "covers" names the rules to leave out.
const SAME = { flicker: ["same-plane"], "straight lines": ["all-straight"], copies: ["same-copies"], colours: ["too-much-glow", "too-many-colours"], spawn: ["no-spawn", "blocked-spawn"] };
export function worldCheck(report) {
  const kinds = new Map(), findings = [];
  for (const row of report?.rows ?? []) if (["bad", "look"].includes(row.state) && row.say) kinds.set(row.name, [...(kinds.get(row.name) ?? []), row]);
  for (const list of kinds.values()) {
    const [first, ...rest] = list.sort((a, b) => (a.state === b.state ? 0 : a.state === "bad" ? -1 : 1));
    findings.push(finding("world-check", { file: "world/make.luau", kind: first.name, state: first.state, say: `${first.say}${rest.length ? ` ${rest.length} more of this kind stand in gen/world-check.json.` : ""}`, do: first.do ? String(first.do).replace(/([^.!?])$/, "$1.") : undefined, place: first.place, count: list.length, more: rest.map((row) => ({ say: row.say, place: row.place })) }));
  }
  return { findings, covers: new Set([...kinds.keys()].flatMap((name) => SAME[name] ?? [])) };
}

const EMOJI = /[\u{1F300}-\u{1FAFF}\u{2600}-\u{27BF}]/u;
function screens(place, texts, signs, out) {
  const guis = place.things.filter((thing) => ["TextLabel", "TextButton", "ImageButton", "Frame", "TextBox"].includes(thing.cls));
  const labels = guis.filter((thing) => ["TextLabel", "TextButton"].includes(thing.cls) && String(thing.get("Text") ?? "").trim());
  const plain = labels.filter((thing) => /LegacyArial|SourceSansPro|\/Arial/i.test(thing.get("FontFace")?.family ?? "") || (!thing.has("FontFace") && [undefined, 0, 1, 2, 3].includes(thing.get("Font"))));
  const border = guis.filter((thing) => thing.cls !== "TextLabel" && (thing.get("BorderSizePixel") ?? 1) > 0 && (thing.get("BackgroundTransparency") ?? 0) < 1 && !(thing.get("BorderMode") === 2));
  const limit = signs["default-interface"], share = percent(plain.length, labels.length);
  if ((labels.length >= limit.least && share > limit.look) || border.length > limit.border) out.push(finding("default-interface", { path: (plain[0] ?? border[0]).path(), say: `The windows look untouched: ${[share > limit.look && labels.length >= limit.least ? `${plain.length} of ${labels.length} texts in the default font` : "", border.length > limit.border ? `${border.length} boxes with the old border` : ""].filter(Boolean).join(", ")}.` }));
  const violet = place.things.filter((thing) => thing.cls === "UIGradient" && (thing.get("Color") ?? []).some(([, r, g, b]) => b > 0.55 && r > 0.3 && r > g * 1.2 && b > g * 1.35));
  const faces = texts.filter((one) => EMOJI.test(one.text));
  if (violet.length >= signs["violet-and-emoji"].look) out.push(finding("violet-and-emoji", { path: violet[0].path(), say: `${violet.length} gradients run from violet to blue, the colours of every generated page.` }));
  if (faces.length >= signs["violet-and-emoji"].look) out.push(finding("violet-and-emoji", { file: faces[0].file, line: faces[0].line, path: faces[0].path, say: `${faces.length} texts use emoji in place of icons.` }));
  const tiny = labels.filter((thing) => thing.get("TextScaled") !== true && (thing.get("TextSize") ?? 14) < signs["small-text"].pixels);
  if (tiny.length >= signs["small-text"].least && percent(tiny.length, labels.length) > signs["small-text"].look) out.push(finding("small-text", { path: tiny[0].path(), say: `${tiny.length} of ${labels.length} texts are smaller than ${signs["small-text"].pixels} pixels.` }));
  const thumbs = guis.filter((thing) => {
    if (!/Button$/.test(thing.cls)) return false;
    const [sx, ox, sy, oy] = thing.get("Size") ?? [1, 0, 1, 0], onScreen = (() => { for (let at = thing.parent; at; at = at.parent) { if (at.cls === "ScreenGui") return true; if (at.cls === "SurfaceGui" || at.cls === "BillboardGui") return false; } return false; })();
    return onScreen && sx === 0 && sy === 0 && ox > 0 && Math.min(ox, oy) < signs["small-button"].pixels;
  });
  if (thumbs.length >= signs["small-button"].look) out.push(finding("small-button", { path: thumbs[0].path(), say: `${thumbs.length === 1 ? "1 button is" : `${thumbs.length} buttons are`} smaller than ${signs["small-button"].pixels} pixels, first ${thumbs[0].path()}.` }));
}

function inCode(units, place, signs, title, out) {
  const own = units.filter((unit) => !unit.kit && !unit.foreign && !unit.tool && unit.code), limit = signs["linear-motion"];
  let all = 0;
  const flat = [];
  for (const unit of own) for (const call of unit.code.all("Call")) {
    if (dotted(call.fn) !== "TweenInfo.new") continue;
    all++;
    const curve = call.args[1] ? unit.code.source(bare(call.args[1])) : "";
    if (!curve || /Linear/.test(curve)) flat.push({ file: unit.file, line: call.line });
  }
  if (all >= limit.least && percent(flat.length, all) > limit.look) out.push(finding("linear-motion", { ...flat[0], count: flat.length, more: flat.slice(1, 30), say: `${flat.length} of ${all} movements have no curve of their own.` }));
  const sounds = place.things.filter((thing) => thing.cls === "Sound" || thing.cls === "AudioPlayer").length;
  const played = own.some((unit) => /\bSounds\.|AudioPlayer|SoundId|"Sound"|:PlayLocalSound/.test(unit.text));
  if (!sounds && !played && own.some((unit) => unit.side === "client")) out.push(finding("silence", { say: "The game makes no sound at all, apart from the steps." }));
  if (title && new RegExp(signs["common-title"].pattern, "i").test(title)) out.push(finding("common-title", { file: "rbxkit.json", say: `"${title}" is built like a thousand other titles.` }));
}

export function looks({ place, scene, units, texts, signs, config }) {
  const out = [], heap = new Heap(), limits = signs.looks;
  light(scene, limits, out);
  world(scene, limits, heap, out);
  screens(place, texts, limits, out);
  inCode(units, place, limits, String(config?.title ?? ""), out);
  return [...out, ...heap.list()];
}
