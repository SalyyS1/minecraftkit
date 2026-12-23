// Makes what site/make.mjs only copies: the live worlds, the walk of a newcomer, the list of pieces. Needs the tools of the kit (Lune, Rojo).
//   node site/prepare.mjs WORK pieces          the list of all pieces with their sizes
//   node site/prepare.mjs WORK island          the island of the start page
//   node site/prepare.mjs WORK visit FACTS.json REPORT.json N     visit number N of "rbx play --only newcomer" on this island
//   node site/prepare.mjs WORK things          every piece alone on a plate, for the page of the world
//   node site/prepare.mjs WORK camera          the page with which site/work/pictures.py takes the photographs
// WORK is a folder for the projects; it may be thrown away afterwards. The results lie in site/ready and belong to the repository.
import { existsSync, mkdirSync, readdirSync, readFileSync, writeFileSync } from "node:fs";
import { join, resolve } from "node:path";
import { makeContext } from "../scripts/lib/core/context.mjs";
import { getScene } from "../scripts/lib/look/scene.mjs";
import { joinModules } from "../scripts/lib/look/page.mjs";
import { KIT, SITE } from "./lists.mjs";
import { packWorld } from "./worlds/pack.mjs";
import { ownProject, rbx } from "./worlds/project.mjs";

const [work, what, ...rest] = process.argv.slice(2), READY = join(SITE, "ready"), keep = (file, data) => { mkdirSync(join(READY, file, ".."), { recursive: true }); writeFileSync(join(READY, file), data); };
const read = async (folder) => { const ctx = makeContext({ folder, quiet: true }); await getScene(ctx, ctx.project.place, join(folder, "out", "look", "scene"), { fresh: true }); };
export const ISLAND = {
  groups: {
    lighthouse: "World/Buildings/Lighthouse/", noodles: "World/Buildings/SayNoodles/", lanterns: /\/SayLanterns\//, windmill: /\/TryWindmill\//, cabin: /\/TryCabin\//, tree: /\/TryOldTree\//, gumball: /\/TryGumball\//, shuttle: /\/TryShuttle\//, knight: /\/TryKnight\//,
    boat: { each: "World/Props/Boat/" }, ship: { each: "World/Buildings/Sailboat/" }, buoy: { each: "World/Props/Buoy/" }, duck: { each: "World/Props/Duck/" },
  },
  keep: (p) => !p.path.startsWith("World/Ground/Far islands/Tower"),
};
const project = (id) => join(resolve(work), id);

if (what === "pieces") { const all = JSON.parse(rbx(work, "parts", "--world", "--json")); keep("pieces.json", JSON.stringify({ pieces: all.pieces, plans: all.plans }, null, 1) + "\n"); console.log(all.pieces.length, "pieces", all.plans.length, "plans"); }
if (what === "island") {
  const { said } = ownProject({ folder: project("island"), title: "Mango Dock", style: "island", make: readFileSync(join(SITE, "worlds", "island.luau"), "utf8") }); console.log(said); await read(project("island"));
  const packed = packWorld(project("island"), ISLAND); keep("worlds/island.world", packed.file); keep("worlds/island.land", packed.land); keep("worlds/island.json", JSON.stringify({ parts: packed.facts.parts, coins: packed.facts.coins, groups: packed.facts.groups }, null, 1) + "\n"); console.log(packed.facts);
}
if (what === "visit") {
  const [factsFile, reportFile, number] = rest, facts = JSON.parse(readFileSync(factsFile, "utf8"))[`newcomer-${number}`].facts, seen = JSON.parse(readFileSync(reportFile, "utf8")).visits[number - 1], round = (v) => Math.round(v * 10) / 10;
  const born = facts.find((f) => f.kind === "born"), steps = [{ time: round(born.time), took: 0, at: born.at }]; // the middle of a body is 3 studs above its feet
  for (const f of facts.filter((q) => q.kind === "step" && !/somewhere else/.test(q.did ?? ""))) { const last = steps[steps.length - 1], far = Math.hypot(f.at[0] - last.at[0], f.at[2] - last.at[2]); if (far < 1.5) continue; if (far / Math.max(0.5, f.time - last.time) > 30) continue; steps.push({ time: round(f.time), took: round(f.took ?? 1), at: f.at }); }
  const rows = [{ time: round(born.time), kind: "start" }, ...seen.events.filter((e) => e.what === "got").map((e, i) => ({ time: e.at, kind: "coin", n: i + 1 })), ...seen.gaps.filter((g) => g.for > 60).map((g) => ({ time: g.from, kind: "gap", from: g.from, to: g.to, seconds: g.for })), { time: seen.until, kind: "end" }].sort((a, b) => a.time - b.time);
  keep("visit.json", JSON.stringify({ number: Number(number), visits: 6, until: round(seen.until), steps: steps.map((s) => ({ ...s, at: s.at.map((v, k) => round(k === 1 ? v - 3 : v)) })), rows }, null, 1) + "\n"); console.log(steps.length, "steps", rows.length, "rows");
}

if (what === "things") {
  // The look in which a piece is shown: by the file it is made in, single ones by name.
  const STYLE = { city: "neon",  station: "orbit",  obby: "sunny",  show: "neon",  fronts: "neon",  timber: "hearth",  stronghold: "hearth",  castle: "hearth",  market: "hearth",  shells: "orbit",  water: "island",  houses: "island",  lamps: "hearth",  far: "island",  props: "hearth",  plants: "island",  people: "island" };
  const ONE = { "toy-house": "sunny", "toy-tree": "sunny", "toy-tree-tall": "sunny", "toy-bush": "sunny", "toy-flowers": "sunny", "toy-rock": "sunny", "toy-hills": "sunny", "lantern-tree": "lantern", "dead-tree": "lantern", "glass-tree": "orbit", "grow-box": "orbit", "street-tree": "neon", "planter": "neon", "timber-house": "hearth", "low-tree": "hearth", "low-bush": "hearth", "tent": "lantern", "campfire": "lantern", "mist": "lantern", "fireflies": "lantern", "candles": "lantern", "ground-lantern": "lantern", "iron-lantern": "lantern", "mushrooms": "lantern", "stump": "lantern", "light-bar": "orbit", "ceiling-lamp": "orbit", "ball-lamp": "sunny", "street-lamp": "neon", "coin": "sunny", "giant-gumball": "sunny", "light-ring": "orbit", "planet": "orbit", "far-skyline": "neon", "birds": "island", "sky-lanterns": "island" };
  const GROUND = { island: ["grass", "grass2"], hearth: ["grass", "grass2"], sunny: ["grass", "grass2"], lantern: ["grass", "grass2"], neon: ["path", "path"], orbit: ["path", "path"] }, NOT = new Set(["fireflies", "mist", "ceiling-lamp"]); // only seen moving, or from below
  const all = JSON.parse(readFileSync(join(READY, "pieces.json"), "utf8")).pieces, where = {}, groups = {}, out = {}, GAP = 1100, round = (l) => l.map((v) => Math.round(v * 10) / 10);
  for (const file of readdirSync(join(KIT, "world", "pieces"))) for (const m of readFileSync(join(KIT, "world", "pieces", file), "utf8").matchAll(/^[A-Z]\w+(?:\.(\w+)|\["([\w-]+)"\]) = /gm)) where[m[1] ?? m[2]] ??= file.replace(".luau", "");
  for (const p of all) (groups[ONE[p.id] ?? STYLE[where[p.id]] ?? "island"] ??= []).push(p);
  for (const [style, list] of Object.entries(groups)) {
    const things = list.filter((p) => Math.max(...p.size) <= 130 && p.size[0] > 0).map((p) => ({ id: p.id, plate: Math.max(10, Math.round(Math.max(p.size[0], p.size[2]) * 1.35 + 4)), ...(["bunting", "pennants", "string-lights", "cables"].includes(p.id) ? { span: p.size[0], high: p.id === "cables" ? 14 : 12 } : {}) })), folder = project(`things-${style}`), [ground, ground2] = GROUND[style];
    ownProject({ folder, title: "Things", style, seed: 3, make: readFileSync(join(SITE, "worlds", "things.luau"), "utf8"), before: (f) => writeFileSync(join(f, "world", "things.json"), JSON.stringify({ ground, ground2, gap: GAP, things })) }); await read(folder);
    const { failed } = JSON.parse(readFileSync(join(folder, "gen", "things.json"), "utf8")); if (failed.length) console.log(style, "could not make:", failed.join("; "));
    const scene = JSON.parse(readFileSync(join(folder, "out", "look", "scene", "scene.json"), "utf8")); mkdirSync(join(resolve(work), "camera", "things"), { recursive: true }); writeFileSync(join(resolve(work), "camera", "things", `${style}.world`), packWorld(folder, {}).file);
    for (const t of things) {
      const own = scene.parts.filter((q) => q.path.includes(`/Thing-${t.id}/`) || q.path.endsWith(`/Thing-${t.id}`)), lo = [1e9, 1e9, 1e9], hi = [-1e9, -1e9, -1e9]; if (!own.length || NOT.has(t.id)) continue;
      for (const q of own.filter((x) => x.t < 0.8)) for (let k = 0; k < 3; k++) { const r = (Math.abs(q.c[3 + k * 3]) * q.s[0] + Math.abs(q.c[4 + k * 3]) * q.s[1] + Math.abs(q.c[5 + k * 3]) * q.s[2]) / 2; lo[k] = Math.min(lo[k], q.c[k] - r); hi[k] = Math.max(hi[k], q.c[k] + r); }
      keep(`worlds/things/${t.id}.world`, packWorld(folder, { coins: false, keep: (q) => [`/Thing-${t.id}`, `/Plate-${t.id}`].some((n) => q.path.includes(`${n}/`) || q.path.endsWith(n)) }).file); out[t.id] = { style, parts: own.length, lo: round([lo[0], Math.min(lo[1], 0), lo[2]]), hi: round(hi) };
    }
    console.log(style, things.length);
  }
  keep("things.json", `{\n${Object.entries(out).sort((a, b) => (a[0] < b[0] ? -1 : 1)).map(([k, v]) => ` ${JSON.stringify(k)}: ${JSON.stringify(v)}`).join(",\n")}\n}\n`); console.log(Object.keys(out).length, "pieces kept");
}
if (what === "camera") {
  const code = await joinModules(join(SITE, "live", "shoot.mjs")), to = join(resolve(work), "camera"); mkdirSync(to, { recursive: true });
  writeFileSync(join(to, "index.html"), `<!doctype html><meta charset="utf-8"><canvas id="world" width="640" height="480"></canvas><script type="module">${code.replace(/<\/script/g, "<\\/script")}</script>`); writeFileSync(join(to, "moods.json"), JSON.stringify(JSON.parse(readFileSync(join(KIT, "data", "moods.json"), "utf8")).moods));
  for (const name of ["island.world", "island.land"]) if (existsSync(join(READY, "worlds", name))) writeFileSync(join(to, name), readFileSync(join(READY, "worlds", name))); console.log(to);
}
