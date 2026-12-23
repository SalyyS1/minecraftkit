// Packs a made world for the browser: only what is seen or touched, groups that move or wait, both packed with gzip.
//   const { file, land, facts } = packWorld(projectFolder, { groups: { lighthouse: "World/Buildings/Lighthouse/" }, sounds... })
import { gzipSync } from "node:zlib";
import { join } from "node:path";
import { marksOf, trim } from "../../scripts/lib/look/page.mjs";
import { readScene } from "../../scripts/lib/look/scene.mjs";
import { readTerrain } from "../../scripts/lib/look/terrain.mjs";
import { Plan } from "../../scripts/lib/look/views.mjs";

export function packWorld(folder, { groups = {}, coins = true, keep = () => true } = {}) {
  const scene = readScene(join(folder, "out", "look", "scene"), [join(folder, "gen", "meshes")]);
  const foreign = scene.parts.find((p) => /\d{5,}/.test(String(p.mesh ?? "")) || /\d{5,}/.test(String(p.tex ?? "")));
  if (foreign) throw new Error(`${foreign.path} is a mesh of somebody else (${foreign.mesh}). The worlds of this site hold only own shapes.`);
  if (scene.missing?.length) throw new Error(`Shapes are missing: ${scene.missing.join(", ")}`);
  scene.parts = scene.parts.filter(keep);
  const land = readTerrain(scene.voxels), plan = new Plan(scene, land), small = trim(scene), ids = new Map(scene.parts.map((p) => [p.id, p])), moving = {}, lights = {};
  // { boat: { each: "World/Props/Boat/" } } makes boat1, boat2 ... one for every model of this name
  const all = {}; for (const [name, want] of Object.entries(groups)) { if (!want.each) { all[name] = want; continue; } const seen = [...new Set(scene.parts.filter((p) => p.path.startsWith(want.each)).map((p) => p.g))]; seen.forEach((g, n) => { all[`${name}${n + 1}`] = { model: g }; }); } groups = all;
  const inside = (path, want) => [want].flat().some((one) => (one instanceof RegExp ? one.test(path) : path.startsWith(one)));
  for (const [name, want] of Object.entries(groups)) {
    moving[name] = scene.parts.map((p, i) => ((want.model !== undefined ? p.g === want.model : inside(p.path, want)) ? small.at.get(i) : undefined)).filter((i) => i !== undefined);
    lights[name] = want.model !== undefined ? [] : (small.scene.lights ?? []).map((l, i) => (inside(l.path ?? ids.get(l.part)?.path ?? "", want) ? i : -1)).filter((i) => i >= 0);
    if (!moving[name].length) throw new Error(`The group "${name}" is empty: nothing in the world is called ${want}`);
  }
  // Things that burn or smoke, and boards with words, know the group they belong to.
  const of = (one) => Object.keys(groups).find((name) => groups[name].model === undefined && inside(one.path ?? ids.get(one.part)?.path ?? "", groups[name])) ?? null;
  for (const list of [small.scene.emit]) for (const one of list ?? []) { const g = of(one); if (g) one.group = g; }
  const start = plan.start(), marks = marksOf(plan, small.at); if (!coins) marks.coins = [];
  const info = { start: { p: start.p, dir: start.dir }, marks, moving, lights, light: scene.lighting ?? {} };
  const pack = (data) => gzipSync(data, { level: 9 }), file = pack(JSON.stringify({ scene: small.scene, info })), ground = scene.voxels?.length ? pack(scene.voxels) : null;
  return { file, land: ground, facts: { parts: small.scene.parts.length, bytes: file.length + (ground?.length ?? 0), coins: marks.coins.length, groups: Object.fromEntries(Object.entries(moving).map(([name, list]) => [name, { parts: list.length, lights: lights[name].length }])) } };
}
