// What lies on the shelves of the kit: styles, moods, starter games, ready features, and the modules with an "@part" line.
// Nothing here is a list kept by hand: a new folder or a new head line shows up by itself.
import { existsSync, readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";
import { readJson, walk } from "./files.mjs";

const folders = (path) => { try { return readdirSync(path, { withFileTypes: true }).filter((one) => one.isDirectory()).map((one) => one.name).sort(); } catch { return []; } };
const SIX = ["sunny", "island", "hearth", "lantern", "neon", "orbit"];
const place = (id) => SIX.indexOf(id) + 1 || 99;

// [{ id, name, say, moods: [the first is the usual one], world, ui }]      world and ui: is the file there
export function styles(kitRoot) {
  return folders(join(kitRoot, "styles")).map((id) => {
    const at = join(kitRoot, "styles", id), world = readJson(join(at, "world.json"), null), ui = readJson(join(at, "ui.json"), null);
    return { id, name: world?.name ?? ui?.title ?? id, say: world?.say ?? ui?.say ?? "", moods: world?.moods ?? [], world: Boolean(world), ui: Boolean(ui) };
  }).filter((one) => one.world || one.ui).sort((a, b) => place(a.id) - place(b.id));
}

// { id: { say, use, styles } }
export const moods = (kitRoot) => readJson(join(kitRoot, "data", "moods.json"), { moods: {} }).moods ?? {};

// The light a new world gets: what the template (or the starter) wants for its place in this style, else the first one of the style.
export function usualMood(kitRoot, starter, style) {
  const own = starter && starter !== "template" ? readJson(join(kitRoot, "games", starter, "game.json"), {}) : readJson(join(kitRoot, "template", "template.json"), {});
  const wanted = own.moods?.[style] ?? (own.style === style ? own.mood : undefined), known = moods(kitRoot), list = styles(kitRoot).find((one) => one.id === style)?.moods ?? [];
  return [wanted, ...list].find((id) => id && known[id]) ?? "golden";
}

// games/ID/game.json: { "title", "kind", "say", "style", "mood", "players", "minutes", "also": [other kinds it is a good start for] }
export const games = (kitRoot) => folders(join(kitRoot, "games")).filter((id) => existsSync(join(kitRoot, "games", id, "game.json"))).map((id) => ({ id, ...readJson(join(kitRoot, "games", id, "game.json"), {}) }));

// features/ID/feature.json, see features/README.md
export const features = (kitRoot) => folders(join(kitRoot, "features")).filter((id) => existsSync(join(kitRoot, "features", id, "feature.json"))).map((id) => ({ id, ...readJson(join(kitRoot, "features", id, "feature.json")) }));

// "-- @part net | every message in one list | needs checks"
export function partOf(text) {
  const line = text.slice(0, 1500).split(/\r?\n/).find((one) => /^\s*--+\s*@part\s/.test(one));
  if (!line) return null;
  const [id, say = "", needs = ""] = line.replace(/^\s*--+\s*@part\s+/, "").split("|").map((one) => one.trim());
  return { id, say, needs: needs.replace(/^needs?:?\s*/i, "").split(/[,\s]+/).filter((one) => one && !/^(nothing|none|-)$/i.test(one)) };
}

export function parts(root, below) {
  const list = [];
  for (const folder of below) {
    for (const file of walk(join(root, folder), { skip: new Set() })) {
      if (!file.endsWith(".luau")) continue;
      const part = partOf(readFileSync(join(root, folder, file), "utf8"));
      if (part) list.push({ ...part, file: `${folder}/${file}` });
    }
  }
  return list;
}
export const KIT_PLACES = ["core/ReplicatedStorage/Kit", "core/ServerScriptService/Kit", "world"];
export const PROJECT_PLACES = ["src/ReplicatedStorage/Kit", "src/ServerScriptService/Kit", "world/kit"];
