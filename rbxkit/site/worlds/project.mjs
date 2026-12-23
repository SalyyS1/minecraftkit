// Makes a project of the kit whose world holds only shapes of our own: no numbers of meshes from Roblox, so that a browser may draw it.
//   const project = ownProject({ folder, name, title, style, seed, make, plan })      needs Lune and Rojo (RBXKIT_TOOLS or rbx doctor --fix)
import { spawnSync } from "node:child_process";
import { existsSync, mkdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { packMesh } from "../../scripts/lib/look/meshes.mjs";
import { ownForms } from "./shapes.mjs";

export const KIT = resolve(dirname(fileURLToPath(import.meta.url)), "..", "..");
const json = (file) => JSON.parse(readFileSync(file, "utf8"));

export function rbx(folder, ...args) {
  const done = spawnSync(process.execPath, [join(KIT, "scripts", "rbx.mjs"), ...args], { cwd: folder, encoding: "utf8", maxBuffer: 1 << 26 });
  if (done.status !== 0) throw new Error(`rbx ${args.join(" ")}\n${done.stdout}\n${done.stderr}`);
  return done.stdout;
}

export function ownProject({ folder, name, title = name, style, seed = 7, mood, make, plan, before }) {
  rmSync(folder, { recursive: true, force: true }); mkdirSync(dirname(folder), { recursive: true });
  rbx(dirname(folder), "new", title, "--style", style, "--seed", String(seed), "--folder", folder, ...(mood ? ["--mood", mood] : []));
  const list = join(folder, "world", "kit", "meshes.json"), kit = json(list), { forms, files } = ownForms(kit.forms, packMesh);
  const own = { name: "Shapes of this site", author: "SalyVn / Salyyy", licence: "own work", address: "https://github.com/SalyyS1/minecraftkit" };
  writeFileSync(list, JSON.stringify({ about: "Own shapes only", packs: { own }, materials: kit.materials ?? {}, forms, meshes: {} }));
  const look = join(folder, "world", "style.json"), had = json(look); delete had.finish; writeFileSync(look, JSON.stringify(had, null, "\t"));
  const shapes = join(folder, "gen", "meshes"); mkdirSync(shapes, { recursive: true }); for (const [id, bytes] of files) writeFileSync(join(shapes, `${id}.bin`), bytes);
  if (make) writeFileSync(join(folder, "world", "make.luau"), make);
  if (plan) writeFileSync(join(folder, "world", "plan.luau"), plan);
  before?.(folder);
  const said = rbx(folder, "make"); if (!existsSync(join(folder, "gen", "World.rbxm"))) throw new Error(said);
  return { folder, said };
}
