// Checks effects without Roblox: first the values, then small pictures of the whole run by day and by night.
//   checkEffect(effect, limits, { draw: true }) -> { id, bad: ["..."], cost: { calls, particles, ... } }
// It finds faults (nothing to see, wrong radius, too heavy, flicker). It cannot say whether an effect is beautiful: look at the sheet.
import { View, draw } from "./draw.mjs";
import { births, timesOf } from "./fly.mjs";
import { curve, range } from "./numbers.mjs";
import { isHex, ready } from "./list.mjs";
import { PICTURES } from "./pictures.mjs";
import { CLASSES, cameras, drawCalls, endless, pictureCount, prepare } from "./scene.mjs";

const KINDS = ["hit", "small", "big", "move", "status", "warn", "loop"];
const NEEDS = { ParticleEmitter: ["picture", "Lifetime", "Radius"], Ring: ["Radius", "Width"], Disc: ["Radius"], Ball: ["Radius"], Box: ["Size"], Beam: ["From", "To", "Width0"], Arc: ["Radius", "Width", "Angle"], Bolt: ["From", "To", "Width"], Pieces: ["Count", "Piece", "Out", "Up", "Lifetime"], Cracks: ["Arms", "Radius"], Crystals: ["Crystals"], PointLight: ["Range", "Brightness"], Highlight: [] };
const CURVES = ["Radius", "Width", "Width0", "Width1", "Transparency", "Squash", "Color", "Brightness", "Fade", "Turn", "Scale"];
export const WORDS = new Set("name class picture extra Flat Way Lean Rides Place At Late Emit Rate Duration Lifetime Repeat Arrive Offset Dir SpreadAngle Shape Speed Drag Acceleration Radius Width Width0 Width1 Transparency Fade Color LightEmission LightInfluence Brightness Rotation RotSpeed Squash Orientation ZOffset LockedToPart WindAffectsDrag Range Size Scale Material From To Segments TextureLength TextureSpeed Angle Turn Tilt Sway Branches Count Piece Form Out Up Start Gravity Sign Arms Grow Stagger Crystals".split(" "));
const most = (value) => (typeof value === "number" ? value : Math.max(...value.map((p) => (Array.isArray(p) ? p[1] + (p[2] ?? 0) : p))));

// Faults one can see in the numbers.
export function readValues(effect) {
  const bad = [], say = (layer, text) => bad.push(`${layer.name ?? layer.class}: ${text}`);
  for (const key of ["id", "name", "use", "see", "kind", "radius", "time", "layers"]) if (effect[key] === undefined) bad.push(`"${key}" is missing`);
  if (!/^[a-z][a-z0-9-]*$/.test(effect.id ?? "")) bad.push("id: small letters, digits and - only");
  if (effect.kind && !KINDS.includes(effect.kind)) bad.push(`kind "${effect.kind}" is unknown: ${KINDS.join(", ")}`);
  if (!effect.layers?.length) return bad.concat("no layers");
  for (const [role, value] of Object.entries(effect.colors ?? {})) if (!isHex(value)) bad.push(`colour ${role}: "${value}" is not #RRGGBB`);
  for (const x of effect.layers) {
    if (!CLASSES.includes(x.class)) { say(x, `class "${x.class}" is unknown: ${CLASSES.join(", ")}`); continue; }
    for (const key of Object.keys(x)) if (!WORDS.has(key)) say(x, `the word "${key}" is unknown`);
    for (const key of NEEDS[x.class]) if (x[key] === undefined) say(x, `${key} is missing`);
    for (const key of CURVES) {
      const v = x[key];
      if (!Array.isArray(v) || !Array.isArray(v[0])) continue;
      const t = v.map((p) => p[0]);
      if (t[0] !== 0 || t.at(-1) !== 1 || t.some((one, i) => i && one < t[i - 1])) say(x, `${key} must run from 0 to 1, Roblox refuses it otherwise`);
      if (v.length > 20) say(x, `${key} has more than 20 points, Roblox refuses it`);
    }
    if (x.class !== "ParticleEmitter") continue;
    if (x.picture && !(x.picture in PICTURES)) { say(x, `there is no picture "${x.picture}": ${Object.keys(PICTURES).join(", ")}`); continue; }
    if (x.Emit === undefined && x.Rate === undefined) say(x, "neither Emit nor Rate: nothing is born");
    const life = range(x.Lifetime, [5, 10]), speed = range(x.Speed ?? (x.Flat ? 0.01 : [5, 5])), turned = x.Flat || (x.Orientation ?? "").startsWith("Velocity");
    if (turned && Math.max(...speed.map(Math.abs)) === 0) say(x, "it lies along its way, and at speed 0 Roblox draws nothing: use 0.01");
    if (x.Orientation === "VelocityParallel") {
      const drag = x.Drag ?? 0, end = Math.min(...speed) * 0.5 ** (drag * life[1]);
      if (!x.Acceleration && end < 0.5) say(x, "it comes to rest before it ends and vanishes suddenly: less Drag or a shorter life");
      if (curve(x.Squash, 0.5) > 0) say(x, "a Squash above 0 makes a streak short and wide: use a negative one");
    }
    if (life[1] > 20) say(x, "no particle lives longer than 20 s");
    if (life[1] > 0.12 && 1 - curve(x.Transparency, 1, 0, 0) > 0.05 && curve(x.Radius, 1, 0, 1) > 0.15 && !(x.Rate !== undefined && x.LockedToPart)) say(x, "ends with a cut: let Transparency reach 1 or Radius reach 0");
    if (most(x.LightEmission ?? 0) > 1) say(x, "LightEmission goes from 0 to 1");
    if (x.Shape && x.Shape.type !== "Box" && x.Shape.type !== "Sphere" && x.Shape.type !== "Cylinder" && x.Shape.type !== "Disc") say(x, `shape "${x.Shape.type}" is unknown`);
  }
  if (bad.length) return bad;
  // Faults of the whole: these need the kind of the effect.
  const one = ready(effect), dots = one.layers.filter((x) => x.class === "ParticleEmitter"), solid = one.layers.filter((x) => x.class !== "ParticleEmitter" && x.class !== "PointLight" && x.class !== "Highlight");
  const lasting = effect.kind === "loop" || effect.kind === "status";
  if (lasting && !effect.holds) bad.push('a lasting effect needs "holds": the seconds it is shown in the preview');
  const still = one.layers.find((x) => endless(x) && !(x.Rides && effect.travel));
  if (!lasting && !effect.holds && still) bad.push(`${still.name}: never ends, but the effect is no loop: give Duration or Lifetime`);
  if (dots.length >= 3 && !lasting) {
    if (dots.filter((x) => (x.LightEmission ?? 0) >= 0.9).length > dots.length / 2 && !solid.length) bad.push("more than half of the layers are pure light: no body, nothing to see by day");
    if (new Set(dots.map((x) => String(range(x.Lifetime)))).size < 2) bad.push("all layers live equally long: make the flash short, the body middle, the rest long");
  }
  if (effect.kind === "hit") {
    const last = Math.max(...one.layers.filter((x) => x.class !== "PointLight").map((x) => Math.max(...timesOf(x)) + (x.Duration ?? 0) + range(x.Lifetime, [0, 0])[1]));
    if (last < 1) bad.push("nothing stays: a strike needs a mark, pieces or smoke for more than a second");
    const reach = one.layers.filter((x) => (x.class === "Ring" || (x.class === "ParticleEmitter" && x.Orientation === "VelocityPerpendicular" && x.picture === "ring")) && !x.Rides).map((x) => curve(x.Radius, 1));
    if (reach.length && Math.max(...reach) && Math.abs(Math.max(...reach) - effect.radius) > 0.12 * effect.radius) bad.push(`the ring ends at ${Math.max(...reach).toFixed(1)} studs, but the strike reaches ${effect.radius}`);
  }
  if (effect.kind === "warn") {
    for (const x of effect.layers) if (x.extra && (x.class === "Ring" || x.class === "Disc")) say(x, 'a warning must stay on weak phones too: take "extra" away');
    const edge = one.layers.filter((x) => x.class === "Ring").map((x) => most(x.Radius));
    if (edge.length && Math.abs(Math.max(...edge) - effect.radius) > 0.05 * effect.radius && !effect.strike) bad.push(`the line shows ${Math.max(...edge).toFixed(1)} studs, the danger reaches ${effect.radius}`);
  }
  return bad;
}

// What it costs, and what it does to the screen, measured on small pictures over the whole run.
export function measure(effect, { day = true, wide = 160, high = 100, step = 1 / 20 } = {}) {
  const one = ready(effect), scene = prepare(one), view = new View(cameras(one.stage, wide, high)[0]), n = wide * high;
  let particles = 0, fill = 0, white = 0, changed = 0, flashes = 0, lit = false, gone = 0;
  for (let t = 1 / 60; t < one.time + 0.3; t += t < 0.4 ? 1 / 30 : step) {
    const full = draw(scene, view, t, { day }), bare = draw(scene, view, t, { day, effect: false });
    let more = 0, burnt = 0, bright = 0;
    for (let i = 0; i < n * 3; i += 3) {
      const a = full.bytes, b = bare.bytes, d = Math.max(Math.abs(a[i] - b[i]), Math.abs(a[i + 1] - b[i + 1]), Math.abs(a[i + 2] - b[i + 2]));
      if (d > 15) more++;
      if (Math.min(a[i], a[i + 1], a[i + 2]) > 243 && Math.min(b[i], b[i + 1], b[i + 2]) <= 243) burnt++;
      if ((a[i] + a[i + 1] + a[i + 2] - b[i] - b[i + 1] - b[i + 2]) / 3 > 25) bright++;
    }
    particles = Math.max(particles, full.alive); fill = Math.max(fill, full.over); white = Math.max(white, burnt / n); changed = Math.max(changed, more / n);
    if (more / n > 0.0006) gone = t;
    const now = bright / n > 0.2; // a fifth of the screen gets a tenth brighter
    if (now && !lit) flashes++;
    lit = now;
  }
  return { particles, fill: Math.round(fill * 100) / 100, white: Math.round(white * 1000) / 10, changed: Math.round(changed * 1000) / 10, flashes, gone: Math.round(gone * 100) / 100 };
}

export function checkEffect(effect, limits, { pictures = true } = {}) {
  let bad = readValues(effect);
  const cost = { calls: effect.layers ? drawCalls(effect) : 0, light: effect.layers ? drawCalls(effect, true) : 0, pictures: effect.layers ? pictureCount(effect) : 0 };
  if (bad.length === 0) {
    for (const x of ready(effect).layers) if (x.class === "ParticleEmitter" && x.Rate > limits.rate) bad.push(`${x.name}: Rate ${x.Rate}, but a phone makes at most ${limits.rate} per second and emitter`);
    cost.born = effect.layers.reduce((sum, x) => sum + (x.class === "ParticleEmitter" ? births(ready({ ...effect, layers: [x] }).layers[0], effect.time).length : 0), 0);
    if (pictures) for (const day of [true, false]) {
      const m = measure(effect, { day });
      for (const [key, value] of Object.entries(m)) cost[key] = day ? value : Math.max(cost[key], value);
    }
    const SAY = { calls: "draw calls", pictures: "different pictures", particles: "things alive at once", fill: "screens painted over", white: "% of the screen burnt white", changed: "% of the screen changed at once", flashes: "bright flashes" };
    for (const [key, text] of Object.entries(SAY)) if (cost[key] > limits[key]) bad.push(`${cost[key]} ${text}, the limit is ${limits[key]}`);
    if (pictures && cost.changed < 0.05) bad.push("hardly anything can be seen from the camera of the player");
  }
  return { id: effect.id, bad: [...new Set(bad)], cost };
}
