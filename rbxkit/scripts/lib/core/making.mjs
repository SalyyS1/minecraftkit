// The work behind rbx make: style and light into the project, the world, a look at every script, the place, the source map.
// Each step runs only when something it depends on has changed, and nothing that was good is thrown away when a step fails.
// What was made from what stands in gen/made.json. The order is written here once:
//   history -> style -> world and scripts (side by side) -> paths -> light -> place and source map (side by side) -> report
import { copyFileSync, existsSync, mkdirSync, readFileSync, renameSync, rmSync, statSync } from "node:fs";
import { basename, dirname, join, posix } from "node:path";
import { fileURLToPath } from "node:url";
import { hasCards, readCards } from "../cards/read.mjs";
import { cardsLuau } from "../cards/table.mjs";
import { assetsLuau, readAssets } from "./assets.mjs";
import { explain } from "./explain.mjs";
import { WRITTEN, hash, hashes, patient, readJson, stamp, walk, writeJson, writeWhole } from "./files.mjs";
import { openHistory } from "./history.mjs";
import { PLAIN, lightingModel } from "./light.mjs";
import { withLock } from "./lock.mjs";
import { toLuau } from "./luau.mjs";
import { placeState, sumOf } from "./place.mjs";
import { nearest, plural } from "./words.mjs";

const COMPILE = join(dirname(fileURLToPath(import.meta.url)), "luau", "compile");
const [STYLE, ASSETS, CARDS] = WRITTEN, LIGHT = "gen/Lighting.model.json";
const ORDER = ["style", "assets", "cards", "world", "scripts", "light", "place", "source map", "studio"];
const row = (name, state, say, more = {}) => ({ name, state, say, ...more });

// Every "$path" of a Rojo project file, with the entry it belongs to.
export function pathsOf(node, name = "tree", list = []) {
  if (!node || typeof node !== "object") return list;
  const path = node.$path;
  if (typeof path === "string") list.push({ name, path }); else if (path?.optional) list.push({ name, path: path.optional, optional: true });
  for (const [key, value] of Object.entries(node)) if (!key.startsWith("$")) pathsOf(value, key, list);
  return list;
}

export async function makeAll(ctx, { all = false } = {}) {
  const { project, tools } = ctx, { root, config } = project, started = Date.now();
  const lune = await tools.get("lune"), rojo = await tools.get("rojo");
  const work = () => steps(ctx, { root, config, all, lune, rojo, started, place: project.place });
  const end = await withLock(join(root, ".rbxkit", "lock-make"), work, { wait: 90_000, waiting: () => ctx.say("Another rbx make is running in this project. Waiting for it.") });
  if (end.busy) ctx.fail("Another rbx make has been running in this project for a minute and a half.", "Close the other window, then run rbx make again.");
  return end.value;
}

async function steps(ctx, { root, config, all, lune, rojo, started, place }) {
  const at = (...parts) => join(root, ...parts), rows = [], madePath = at("gen", "made.json");
  for (const folder of ["gen", "out"]) mkdirSync(at(folder), { recursive: true });
  const kept = openHistory(root).keep("make");
  const made = all ? {} : readJson(madePath, {});
  const good = () => rows.every((one) => one.state !== "bad"), save = () => writeJson(madePath, made);
  const done = async (more = {}) => {
    save();
    rows.sort((a, b) => ORDER.indexOf(a.name) - ORDER.indexOf(b.name));
    const ok = good(), before = readJson(at("out", "report.json"), {}).make;
    const result = { ok, seconds: Math.round((Date.now() - started) / 10) / 100, rows, place: `out/${basename(place)}`, sum: made.place?.sum ?? null, placeAt: made.place?.at ?? before?.placeAt ?? null, history: kept?.id ?? null, ...more };
    return ctx.report("make", result);
  };

  // 1. The style of the screens becomes a Luau table that the game can read.
  const own = at("world", "ui.json"), ofKit = join(ctx.kit.root, "styles", String(config.style ?? ""), "ui.json"), ui = [own, ofKit].find((path) => existsSync(path));
  if (ui) {
    try {
      const text = `--!strict\n-- Written by rbx make from ${ui === own ? "world/ui.json" : `the style "${config.style}" of the kit`}. Change it there, not here.\nreturn ${toLuau(readJson(ui))}\n`;
      if (writeWhole(at(STYLE), text)) rows.push(row("style", "ok", `the screens use the style "${config.style}"`, { fresh: true }));
    } catch (error) {
      if (error.code !== "BADJSON") throw error;
      rows.push(row("style", "bad", "This file is not valid JSON.", { file: ui === own ? "world/ui.json" : ui, line: error.line || undefined, do: "Look for a comma or a bracket too many or too few." }));
    }
  }

  // Own pictures and sounds: code asks for their names, the numbers stand in assets.json.
  const assets = readAssets(root);
  rows.push(...assets.rows);
  if (assets.there && !assets.rows.some((one) => one.state === "bad")) {
    if (writeWhole(at(ASSETS), assetsLuau(assets.entries))) rows.push(row("assets", "ok", `${plural(assets.entries.filter((one) => one.id !== null).length, "asset")} of ${assets.entries.length} with an id`, { fresh: true }));
  }

  // The cards of the game: what a script reads of them becomes a table. A card that cannot be read stops here, an open one is for rbx check.
  if (hasCards(root)) {
    const game = readCards(root, ctx.kit.root), text = cardsLuau(game);
    rows.push(...game.broken.map(({ say, file, line }) => row("cards", "bad", say, { file, line, do: "Look for a comma or a bracket too many or too few." })));
    if (!game.broken.length && text && writeWhole(at(CARDS), text)) rows.push(row("cards", "ok", `${plural(game.cards.length, "card")}, the game reads Config/Cards.luau`, { fresh: true }));
    if (!game.broken.length && !text) rmSync(at(CARDS), { force: true }); // the last card is gone
  } else rmSync(at(CARDS), { force: true });

  // 2. World and scripts do not need each other.
  const worldFiles = hashes(root, walk(root, { below: "world" }).filter((file) => file !== "world/ui.json"));
  // A world that reads numbers of the game (require "@game/...") is made again when those change.
  const readsGame = Object.keys(worldFiles).some((file) => /\.luau?$/.test(file) && !file.startsWith("world/kit/") && /@game\/|\.\.\/src\//.test(readFileSync(at(file), "utf8")));
  const worldKey = stamp({ ...worldFiles, ...(readsGame ? hashes(root, walk(root, { below: "src/ReplicatedStorage/Shared" }).filter((file) => !WRITTEN.has(file) || file === CARDS)) : {}), config: hash(JSON.stringify(config)), lune: versionOf(ctx, "lune") });
  const world = async () => {
    if (!existsSync(at("world", "make.luau"))) return; // a project whose world is made in Studio
    if (made.world?.key === worldKey && existsSync(at("gen", "World.rbxm"))) return void rows.push(row("world", "ok", made.world.say));
    const end = await ctx.run(lune, ["run", "world/make"], { cwd: root, timeout: 120_000 });
    if (end.late) return void rows.push(row("world", "bad", "The world was not finished after two minutes. Probably a loop never ends.", { file: "world/make.luau", do: "Look for a while or repeat without an end." }));
    if (end.code !== 0) return void rows.push(row("world", "bad", ...unpack(explain(`${end.err}\n${end.out}`.trim(), root))));
    if (!existsSync(at("gen", "World.rbxm"))) return void rows.push(row("world", "bad", "The world was calculated, but not saved.", { file: "world/make.luau", do: "The last line has to be: w:save()" }));
    // The world kit writes one line that begins with "world:" and, below it, what it has found.
    const lines = end.out.split(/\r?\n/), say = (lines.find((line) => /^world:/i.test(line)) ?? lines.filter((line) => line.trim()).at(-1) ?? "made").replace(/^world:\s*/i, "").trim();
    made.world = { key: worldKey, say };
    rows.push(row("world", "ok", say, { fresh: true, seconds: Math.round(end.seconds * 100) / 100 }));
    const found = readJson(at("gen", "world-check.json"), {}).rows?.filter((one) => one.state === "bad" || one.state === "look") ?? [];
    found.sort((a, b) => (a.state === "bad" ? 0 : 1) - (b.state === "bad" ? 0 : 1));
    for (const line of lines) { const note = /^\s+note: (.+)$/.exec(line); if (note) rows.push(row("world", "look", note[1])); }
    // The place is made all the same: a flickering wall is no reason to have none. rbx check counts these again.
    for (const one of found) rows.push(row("world", "look", one.say, { ...(one.do ? { do: one.do } : {}), finding: one.state }));
  };
  const scripts = async () => {
    const files = walk(root).filter((file) => /\.luau?$/.test(file) && (file.startsWith("src/") || file.startsWith("tests/"))), sums = hashes(root, files);
    const known = made.scripts ?? {}, fresh = files.filter((file) => known[file] !== sums[file]);
    const bad = new Set();
    if (fresh.length > 0) {
      const end = await ctx.run(lune, ["run", COMPILE], { cwd: root, input: fresh.join("\n"), timeout: 60_000 });
      for (const line of end.out.split("\n").filter((one) => one.startsWith("SYNTAX "))) { const found = explain(line, root); bad.add(found.file); rows.push(row("scripts", "bad", ...unpack(found))); }
      if (end.code !== 0 && bad.size === 0) rows.push(row("scripts", "bad", ...unpack(explain(`${end.err}\n${end.out}`, root))));
    }
    made.scripts = Object.fromEntries(files.filter((file) => !bad.has(file)).map((file) => [file, sums[file]]));
    if (bad.size === 0 && good()) rows.push(row("scripts", "ok", `${plural(files.length, "file")} can be read${fresh.length > 0 && fresh.length < files.length ? `, ${fresh.length} of them new or changed` : ""}`, fresh.length > 0 ? { fresh: true } : {}));
  };
  await Promise.all([world(), scripts()]);
  if (!good()) return done();

  // 3. Rojo leaves out a folder with a misspelt path without a word, so the paths are looked at here.
  let plan;
  try { plan = readJson(at("default.project.json")); } catch (error) {
    rows.push(error.code === "BADJSON" ? row("place", "bad", "This file is not valid JSON.", { file: "default.project.json", line: error.line || undefined, do: "Look for a comma or a bracket too many or too few." }) : row("place", "bad", "The project has no default.project.json.", { do: "Bring it back with rbx undo, or copy it from the template of the kit." }));
    return done();
  }
  const paths = pathsOf(plan.tree);

  // 4. The light the world has chosen.
  if (paths.some((one) => one.path.replace(/^\.\//, "") === LIGHT)) {
    let light = PLAIN;
    if (existsSync(at("gen", "light.json"))) try { light = readJson(at("gen", "light.json")); } catch { rows.push(row("light", "bad", "This file is not valid JSON.", { file: "gen/light.json", do: "rbx make --all writes it again." })); }
    if (writeWhole(at(LIGHT), JSON.stringify(lightingModel(light), null, 1) + "\n")) rows.push(row("light", "ok", light.mood ? `mood "${light.mood}"` : "set", { fresh: true }));
  }
  const there = () => { // every file and every folder of the project
    const list = new Set();
    for (const file of walk(root, { skip: new Set([".rbxkit", ".git", "out"]) })) for (let path = file; path !== "."; path = posix.dirname(path)) list.add(path);
    return [...list];
  };
  for (const one of paths) {
    if (one.optional || existsSync(at(one.path))) continue;
    const near = nearest(one.path, there());
    rows.push(row("place", "bad", `"${one.name}" points to ${one.path}, which does not exist.${near ? ` Did you mean ${near}?` : ""}`, { file: "default.project.json", line: lineOf(at("default.project.json"), one.path), do: "Rojo would leave this part out without a word. Write the right path." }));
  }
  if (!good()) return done();

  // 5. Place and source map.
  const parts = [...new Set(paths.flatMap(({ path }) => (existsSync(at(path)) && statSync(at(path)).isDirectory() ? walk(root, { below: path }) : [path.replace(/^\.\//, "")])))].sort();
  const placeKey = stamp({ ...hashes(root, ["default.project.json", ...parts]), rojo: versionOf(ctx, "rojo") });
  const state = placeState({ root, place });
  if (made.place?.key === placeKey && state.exists && !state.savedInStudio && existsSync(at("gen", "sourcemap.json"))) {
    rows.push(row("place", "ok", `out/${basename(place)} is up to date`));
    return done();
  }
  let aside;
  if (state.savedInStudio) {
    const day = new Date(statSync(place).mtimeMs), two = (n) => String(n).padStart(2, "0");
    aside = `out/saved-in-studio/${basename(place, ".rbxl")}-${day.getFullYear()}-${two(day.getMonth() + 1)}-${two(day.getDate())}-${two(day.getHours())}${two(day.getMinutes())}${two(day.getSeconds())}.rbxl`;
    mkdirSync(dirname(at(aside)), { recursive: true });
    copyFileSync(place, at(aside));
  }
  const draft = at("out", `.new-${basename(place)}`);
  const [end, map] = await Promise.all([
    ctx.run(rojo, ["build", "default.project.json", "-o", draft], { cwd: root, timeout: 60_000 }),
    ctx.run(rojo, ["sourcemap", "default.project.json", "--include-non-scripts", "-o", at("gen", "sourcemap.json")], { cwd: root, timeout: 60_000 }),
  ]);
  if (end.code !== 0 || !existsSync(draft)) {
    rmSync(draft, { force: true });
    rows.push(row("place", "bad", ...unpack(explain(`${end.err}\n${end.out}`, root))));
    return done();
  }
  if (map.code !== 0) rows.push(row("source map", "bad", ...unpack(explain(`${map.err}\n${map.out}`, root))));
  try { patient(() => renameSync(draft, place)); } catch (error) {
    rmSync(draft, { force: true });
    rows.push(row("place", "bad", `out/${basename(place)} cannot be written (${error.code}).`, { do: "Close the place in Studio, then run rbx make again." }));
    return done();
  }
  made.place = { key: placeKey, sum: sumOf(place), at: new Date().toISOString() };
  const size = statSync(place).size;
  rows.push(row("place", "ok", `out/${basename(place)}, ${size > 1e6 ? `${(size / 1e6).toFixed(1)} MB` : `${Math.max(1, Math.round(size / 1000))} KB`}`, { fresh: true }));
  if (aside) rows.push(row("place", "look", `Somebody had saved into the place, probably from Studio. That version is kept: ${aside}`, { do: "What was built in Studio is not in the files of the project. Ask the person what of it shall stay, and build it into world/make.luau." }));
  if (state.open) rows.push(row("studio", "look", "The place is open in Studio and still shows the version from before.", { do: "Close it there without saving and open it again." }));
  return done();
}

const unpack = ({ say, ...more }) => [say, more];
const versionOf = (ctx, name) => ctx.tools.list()[name]?.version ?? "";
const lineOf = (path, text) => { const at = readFileSync(path, "utf8").split("\n").findIndex((line) => line.includes(text)); return at < 0 ? undefined : at + 1; };
