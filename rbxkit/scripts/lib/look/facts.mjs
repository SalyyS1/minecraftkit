// What a picture of a place tells in numbers and sentences. The numbers replace no eyes: they say where to look.
//
//   const f = facts(scene, picture, { plan, id: "first" })     picture from PictureMaker.take(), plan from views.mjs
//   f.numbers    dark, burnt, low, median, high, strength, hues, sky, water, ground, near, far, glow, edge, landmark, path, goals, best
//   f.say        a few sentences for a person or an assistant
//   f.rows       [{ name, state: "ok" | "look" | "bad", say, do }]     the checks a picture can answer
//
// Brightness is 0.2126 r + 0.7152 g + 0.0722 b on the shown values, 0 to 1. The lines were measured on official places and
// their own pictures (research of the kit: 5 percent darkest, median, 5 percent brightest).
import { GROUND_MATERIALS } from "./materials.mjs";
import { toLinear } from "./maths.mjs";

const WAYS = new Set(["Ground", "Pavement", "Cobblestone", "Concrete", "Asphalt", "WoodPlanks", "Brick", "Limestone", "Salt"]);
const HUE = ["red", "orange", "yellow", "lime", "green", "sea green", "turquoise", "sky blue", "blue", "violet", "pink", "rose"];
const LINEAR = Float32Array.from({ length: 256 }, (_, i) => toLinear(i / 255));
const percent = (v) => (v > 0 && v < 0.01 ? "under 1 %" : `${Math.round(v * 100)} %`);
const list = (words) => (words.length < 2 ? words.join("") : `${words.slice(0, -1).join(", ")} and ${words.at(-1)}`);
// Lightness and two colour axes in which equal steps look equal (OKLab, Björn Ottosson, public domain). 0.02 is just visible, 0.1 is clear.
function lab(r, g, b) {
  r = LINEAR[r]; g = LINEAR[g]; b = LINEAR[b];
  const l = Math.cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b), m = Math.cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b), s = Math.cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b);
  return [0.2104542553 * l + 0.793617785 * m - 0.0040720468 * s, 1.9779984951 * l - 2.428592205 * m + 0.4505937099 * s, 0.0259040371 * l + 0.7827717662 * m - 0.808675766 * s];
}
// How much of the colour of the air lies over a thing that far away, 0 to 1.
const hazeAt = (light, d) => (light?.density > 0 ? 1 - Math.exp(-light.density * d) : light?.fog ? Math.min(1, Math.max(0, (d - light.fog.near) / (light.fog.far - light.fog.near))) : 0);
const apart = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]);

export function facts(scene, picture, { plan, id = picture.view?.id ?? "picture" } = {}) {
  const { w, h, rgb, main, dist, cam, thing } = picture, n = w * h, parts = scene.parts, light = new Float32Array(n), histogram = new Uint32Array(256), hue = new Float64Array(12), kinds = { sky: 0, water: 0, ground: 0, grass: 0, part: 0, figure: 0 };
  const known = new Map(), what = (v) => { let t = known.get(v); if (!t) { t = thing(v); if (t.kind === "part") { const p = parts[t.part]; t.name = plan ? plan.nameOf(t.part) : { name: p.n, path: p.path, key: `p${t.part}` }; t.way = /(^|\/)Paths\//.test(p.path) || /^(path|road|dock|pier|bridge|jetty|street|steps|stairs)\b/i.test(p.n) || /(^|\/)(Dock|Pier|Bridge|Jetty|Street|Stairs|Road|Path)(\/|$)/.test(p.path); t.floor = t.way || /(^|\/)Ground\//.test(p.path) || p.s[0] * p.s[2] > 6000; t.glow = p.m === "Neon"; } known.set(v, t); } return t; };
  let dark = 0, burnt = 0, strong = 0, glow = 0;
  const things = new Map(), floors = new Map(), ways = new Uint8Array(n), far = [];
  for (let i = 0, p = 0; i < n; i++, p += 3) {
    const r = rgb[p], g = rgb[p + 1], b = rgb[p + 2], l = (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255, hi = Math.max(r, g, b), lo = Math.min(r, g, b), s = hi ? (hi - lo) / hi : 0, t = what(main[i]);
    light[i] = l; histogram[Math.min(255, Math.round(l * 255))]++; strong += s;
    if (l < 0.02) dark++; else if (l > 0.98) burnt++;
    if (s > 0.18 && hi > 30) { const d = hi - lo, a = hi === r ? ((g - b) / d + 6) % 6 : hi === g ? (b - r) / d + 2 : (r - g) / d + 4; hue[Math.round(a * 2) % 12]++; }
    kinds[t.kind]++;
    if (t.kind === "part") {
      let one = things.get(t.name.key);
      if (!one) things.set(t.name.key, (one = { name: t.name.name, path: t.name.path, count: 0, sum: [0, 0, 0], x: 0, y: 0, x0: w, x1: 0, y0: h, y1: 0, floor: t.floor, glow: 0 }));
      const x = i % w, y = (i - x) / w;
      one.count++; one.sum[0] += r; one.sum[1] += g; one.sum[2] += b; one.x += x; one.y += y; if (x < one.x0) one.x0 = x; if (x > one.x1) one.x1 = x; if (y < one.y0) one.y0 = y; if (y > one.y1) one.y1 = y;
      if (t.glow) { glow++; one.glow++; }
      if (t.way) ways[i] = 1;
    } else if (t.kind === "ground" && picture.ground) { const m = picture.ground(t.triangle); floors.set(m, (floors.get(m) ?? 0) + 1); if (WAYS.has(GROUND_MATERIALS[m])) ways[i] = 2; }
    if (dist[i] > 0 && i % 7 === 0) far.push([1 / dist[i], l]);
  }
  // terrain that is everywhere is no way, even when it is called Ground
  const most = [...floors].sort((a, b) => b[1] - a[1])[0], common = most && most[1] > (kinds.ground || 1) * 0.55 && WAYS.has(GROUND_MATERIALS[most[0]]);
  if (common) for (let i = 0; i < n; i++) if (ways[i] === 2) ways[i] = 0;
  const at = (share) => { let sum = 0; for (let i = 0; i < 256; i++) { sum += histogram[i]; if (sum >= n * share) return i / 255; } return 1; }, colourful = hue.reduce((a, b) => a + b, 0) || 1;
  const families = [...hue].map((v, i) => ({ name: HUE[i], share: v / n })).filter((f) => f.share > 0.03).sort((a, b) => b.share - a.share);
  far.sort((a, b) => a[0] - b[0]);
  const spread = (rows) => { if (rows.length < 40) return 0; const mean = rows.reduce((s, r) => s + r[1], 0) / rows.length; return Math.sqrt(rows.reduce((s, r) => s + (r[1] - mean) ** 2, 0) / rows.length); }, quarter = Math.floor(far.length / 4), deepest = far.length ? far[far.length - 1 - Math.floor(far.length * 0.02)][0] : 0;
  const numbers = {
    dark: dark / n, burnt: burnt / n, low: at(0.05), median: at(0.5), high: at(0.95), strength: strong / n, hues: families.length, colours: families.slice(0, 6), sky: kinds.sky / n, water: kinds.water / n, ground: (kinds.ground + kinds.grass) / n, parts: kinds.part / n,
    near: spread(far.slice(0, quarter)), far: spread(far.slice(-quarter)), farthest: deepest, haze: hazeAt(picture.light, deepest), glow: glow / n, colourful: colourful / n,
  };

  // What stands out most: size in the picture times how much it differs from what is around it.
  const around = (one) => {
    const px = Math.max(6, Math.round((one.x1 - one.x0) * 0.25)), py = Math.max(6, Math.round((one.y1 - one.y0) * 0.25)), step = Math.max(1, Math.round(Math.sqrt(((one.x1 - one.x0 + 2 * px) * (one.y1 - one.y0 + 2 * py)) / 4000))), sum = [0, 0, 0]; let count = 0;
    for (let y = Math.max(0, one.y0 - py); y < Math.min(h, one.y1 + py); y += step) for (let x = Math.max(0, one.x0 - px); x < Math.min(w, one.x1 + px); x += step) { const i = y * w + x, t = what(main[i]); if (t.kind === "part" && one.keys.has(t.name.key)) continue; sum[0] += rgb[i * 3]; sum[1] += rgb[i * 3 + 1]; sum[2] += rgb[i * 3 + 2]; count++; }
    return count ? sum.map((v) => Math.round(v / count)) : null;
  };
  const judge = (one) => { const own = one.sum.map((v) => Math.round(v / one.count)), other = around(one), share = one.count / n; one.share = share; one.differs = other ? apart(lab(...own), lab(...other)) : 0; one.weight = Math.sqrt(share) * (0.04 + one.differs) * (1 + 2 * (one.glow / one.count)); one.middle = [one.x / one.count / w, one.y / one.count / h]; return one; };
  const ranked = [...things].filter(([, o]) => o.count > n * 0.0008 && !o.floor).map(([key, o]) => judge({ ...o, keys: new Set([key]) })).sort((a, b) => b.weight - a.weight);
  numbers.best = ranked.slice(0, 5).map((o) => ({ name: o.name, path: o.path, share: o.share, differs: o.differs, place: o.middle }));

  const mark = plan?.landmark();
  if (mark) {
    const own = { name: mark.name, count: 0, sum: [0, 0, 0], x: 0, y: 0, x0: w, x1: 0, y0: h, y1: 0, glow: 0, keys: new Set([...mark.parts].map((i) => plan.nameOf(i).key)) };
    for (const [key, o] of things) if (own.keys.has(key)) { own.count += o.count; own.glow += o.glow; own.x += o.x; own.y += o.y; for (let c = 0; c < 3; c++) own.sum[c] += o.sum[c]; own.x0 = Math.min(own.x0, o.x0); own.x1 = Math.max(own.x1, o.x1); own.y0 = Math.min(own.y0, o.y0); own.y1 = Math.max(own.y1, o.y1); }
    const place = plan.start().p, tall = mark.hi[1] - Math.max(mark.lo[1], place[1]), beside = [...plan.groupOf.values()].filter((g) => g.lo && g.parts > 2 && !own.keys.has(`g${g.id}`) && Math.hypot((g.lo[0] + g.hi[0]) / 2 - (mark.lo[0] + mark.hi[0]) / 2, (g.lo[2] + g.hi[2]) / 2 - (mark.lo[2] + mark.hi[2]) / 2) < 90 && g.hi[0] - g.lo[0] < 120).map((g) => g.hi[1] - Math.max(g.lo[1], place[1])).filter((v) => v > 1).sort((a, b) => a - b), usual = beside[Math.floor(beside.length / 2)] ?? 0;
    const from = cam.eye, hit = [(mark.lo[0] + mark.hi[0]) / 2, (mark.lo[1] + mark.hi[1]) / 2, (mark.lo[2] + mark.hi[2]) / 2], away = Math.hypot(hit[0] - from[0], hit[1] - from[1], hit[2] - from[2]);
    if (own.count) judge(own);
    const rank = own.count ? ranked.filter((o) => !own.keys.has([...o.keys][0]) && o.weight > own.weight).length + 1 : 0;
    numbers.landmark = { name: mark.name, path: mark.path, sure: mark.sure, share: own.count / n, differs: own.differs ?? 0, place: own.middle ?? null, away, tall, times: usual > 0 ? tall / usual : null, rank, box: own.count ? [own.x0 / w, own.y0 / h, own.x1 / w, own.y1 / h] : null };
  }

  // A way: rows from the lower edge upwards that hold a piece of it, and where it ends.
  let rows = 0, seen = 0, top = h, end = null, total = 0;
  const horizon = Math.round(cam.my + (cam.f[1] / Math.max(0.05, Math.hypot(cam.f[0], cam.f[2]))) * cam.k), first = Math.max(0, Math.min(h - 1, horizon));
  for (let y = h - 1; y > first; y--) { let sum = 0, count = 0; for (let x = 0; x < w; x += 2) if (ways[y * w + x]) { sum += x; count++; } rows++; total += count * 2; if (count > 1) { seen++; if (y < top) { top = y; end = [sum / count / w, y / h]; } } }
  numbers.path = { share: total / n, rows: rows ? seen / rows : 0, end };
  // Things to play with that are really visible.
  const goals = [];
  if (plan) for (const tag of ["Goal", "Shop", "Npc", "Checkpoint", "Coin", "Door", "Prompt", "Bounce"]) { let count = 0, name = ""; for (const t of plan.things(tag)) { let pixels = 0; for (const [key, o] of things) for (const i of t.parts) if (plan.nameOf(i).key === key) { pixels += o.count; break; } if (pixels > n * 0.00004) { count++; name ||= String(t.attr.Name ?? t.attr.Id ?? t.name); } } if (count) goals.push({ tag, count, name }); }
  numbers.goals = goals;
  // The open edge of the world: sky directly under the line of the eyes. Water and haze are fine, a hole is not.
  let holes = 0, columns = 0;
  const line = Math.round(horizon + h * 0.025);
  if (line > 0 && line < h - 1) for (let x = 2; x < w; x += 4) { columns++; if (main[line * w + x] === 0) holes++; }
  numbers.edge = columns ? holes / columns : 0;
  return { id, numbers, ...judgeAll(id, numbers, scene) };
}

function judgeAll(id, f, scene) {
  const rows = [], add = (name, state, say, todo) => rows.push({ name, state, say, ...(todo && state !== "ok" ? { do: todo } : {}) }), time = scene.lighting?.time ?? 12, night = time < 6 || time > 18.1, inside = f.sky < 0.02, dim = night || inside, first = id === "first" || id === "view-1", map = id === "map";
  // light
  if (f.dark > (night ? 0.3 : 0.05)) add("black-holes", f.dark > 0.45 ? "bad" : "look", `${percent(f.dark)} of the picture is black (more than ${night ? 30 : 5} %).`, "Raise Ambient or ExposureCompensation, or put a lamp there. Not Brightness: that lights only what the sun reaches.");
  else if (f.burnt > 0.03) add("burnt-white", f.burnt > 0.12 ? "bad" : "look", `${percent(f.burnt)} of the picture is plain white (more than 3 %).`, "Lower Brightness, or give white parts a colour like 235, 230, 220.");
  else { const [lo, hi] = dim ? [0.04, 0.5] : [0.25, 0.74]; if (f.median < lo || f.median > hi) add("wrong-brightness", "look", `The middle brightness is ${f.median.toFixed(2)}; ${night ? "a night" : inside ? "a room" : "a day outside"} mostly lies between ${lo} and ${hi}.`, f.median < lo ? "Raise Ambient and OutdoorAmbient or ExposureCompensation a little." : "Lower ExposureCompensation or Brightness, or make the largest surfaces darker."); else add("light", "ok", `Darkest 5 % ${f.low.toFixed(2)}, middle ${f.median.toFixed(2)}, brightest 5 % ${f.high.toFixed(2)}.`); }
  if (f.high - f.low < 0.24 && !map) add("flat-light", "look", `Bright and dark lie close together (${f.low.toFixed(2)} to ${f.high.toFixed(2)}): the picture looks flat.`, "Turn the sun to the side (GeographicLatitude, ClockTime), raise Brightness by 0.5 and lower OutdoorAmbient.");
  if (!map && !inside && f.farthest > 220 && f.haze < 0.1) add("no-depth", "look", `Things ${Math.round(f.farthest)} studs away are as strong as near ones: the air covers only ${percent(f.haze)} of them.`, "Atmosphere: Density 0.3 to 0.4 and a colour near the average of the picture.");
  // colour
  if (f.hues > 6) add("too-many-colours", "look", `${f.hues} families of colours share the picture (${list(f.colours.slice(0, 6).map((c) => c.name))}).`, "One main colour for 60 %, a second for 30 %, one strong colour only for what is played with.");
  if (f.strength < 0.1 && !dim) add("grey", "look", `The picture has almost no colour (strength ${f.strength.toFixed(2)}).`, "Give the large surfaces a colour of the style, or raise Saturation a little.");
  if (f.glow > (night ? 0.09 : 0.05)) add("too-much-glow", "look", `${percent(f.glow)} of the picture glows.`, "Neon only for lamps, danger and goals.");
  if (!map && f.edge > 0.04) add("open-edge", f.edge > 0.3 ? "bad" : "look", `The world ends in view: behind ${percent(f.edge)} of the horizon there is nothing.`, "Hills, water, trees or a wall at the edge, and enough Atmosphere to hide the end.");
  // the first look of a new player
  const m = f.landmark;
  if (first) {
    if (!m) add("no-landmark", "look", "There is no landmark: nothing has the tag Landmark and nothing large stands there.", "One thing three times as high as its surroundings, at the end of the first view: w:put(\"landmark\", { landmark = true }).");
    else if (m.share < 0.0015) add("landmark-hidden", "bad", `The landmark (${m.name}) cannot be seen from the start.`, "Turn the spawn towards it, or clear the line of sight: w:sight(spawn, landmark, 30).");
    else if (m.share < 0.006 || m.differs < 0.045) add("landmark-weak", "look", m.share < 0.006 ? `The landmark (${m.name}) covers only ${(m.share * 100).toFixed(1)} % of the first view.` : `The landmark (${m.name}) has nearly the colours of what is around it.`, m.share < 0.006 ? "Make it larger or bring it nearer." : "Light on it, or a stronger colour for its top.");
    else add("landmark", "ok", `The landmark (${m.name}) covers ${(m.share * 100).toFixed(1)} % and ${m.rank === 1 ? "stands out most" : `is number ${m.rank} of what stands out`}.`);
    if (f.path.rows < 0.18) add("no-path", "look", "The first view shows no way that leads on.", "A path 10 to 16 studs wide from the feet of the player to the landmark: w:path(...).");
    else add("path", "ok", `A way runs through ${percent(f.path.rows)} of the ground in front of the player${m?.place && f.path.end && Math.abs(f.path.end[0] - m.place[0]) < 0.16 ? " and leads to the landmark" : ""}.`);
    if (!f.goals.length) add("no-goal", "look", "Nothing to play with can be seen from the start.", "A coin, a shop, a person or a gate in the first view tells what the game is about.");
  }
  // sentences
  const say = [`Brightness: darkest 5 % ${f.low.toFixed(2)}, middle ${f.median.toFixed(2)}, brightest 5 % ${f.high.toFixed(2)}. Colour strength ${f.strength.toFixed(2)}, ${f.hues} famil${f.hues === 1 ? "y" : "ies"} of colours${f.colours.length ? ` (${list(f.colours.slice(0, 4).map((c) => c.name))})` : ""}. Sky ${percent(f.sky)}${f.water > 0.01 ? `, water ${percent(f.water)}` : ""}.`];
  if (m && !map) say.push(m.share < 0.0015 ? `Landmark ${m.name}: not in this picture.` : `Landmark ${m.name}${m.sure ? "" : " (a guess, nothing has the tag Landmark)"}: ${(m.share * 100).toFixed(1)} % of the picture, ${Math.round(m.away)} studs away, ${Math.round(m.tall)} high${m.times ? `, ${m.times.toFixed(1)} times its surroundings` : ""}, ${m.rank === 1 ? "stands out most" : `number ${m.rank} of what stands out`}.`);
  if (f.best.length && !map) say.push(`The eye goes to: ${list(f.best.slice(0, 3).map((o) => `${o.name} (${(o.share * 100).toFixed(1)} %)`))}.`);
  if (first) say.push(f.goals.length ? `To play with in view: ${list(f.goals.map((g) => (g.count === 1 ? `${g.tag} ${g.name === g.tag ? "" : g.name}`.trim() : `${g.count} x ${g.tag}`)))}.` : "Nothing to play with in view.");
  return { say, rows };
}
