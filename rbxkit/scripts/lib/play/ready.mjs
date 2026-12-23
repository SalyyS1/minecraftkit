// Gets a project ready for a test run: a place that fits the files, and a ground for the test engine, which does not know terrain.
//	const { ground, say } = await makeReady(ctx)
import { existsSync, mkdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { hash, readJson } from "../core/files.mjs";
import { groundFrom, groundModel } from "./ground.mjs";

// Every file the project file points to. A missing one means: the world was never made.
function missing(project) {
  const list = [];
  const walk = (node) => {
    if (!node || typeof node !== "object") return;
    const path = typeof node.$path === "string" ? node.$path : null;
    if (path && !existsSync(project.path(path))) list.push(path);
    for (const [key, child] of Object.entries(node)) if (!key.startsWith("$")) walk(child);
  };
  walk(readJson(project.path("default.project.json"), {}).tree);
  return list;
}

const usesTerrain = (project) => /"Terrain"\s*:/.test(readFileSync(project.path("default.project.json"), "utf8"));

export async function makeReady(ctx, { make = true } = {}) {
  const { project } = ctx, notes = [];
  if (!existsSync(project.path("default.project.json"))) ctx.fail("This project has no default.project.json.", "Bring it back with rbx undo, or copy it from the template of the kit.");
  const { placeState } = await import("../core/place.mjs");
  const gone = missing(project), state = placeState(project), wants = usesTerrain(project);
  if (make && (gone.length > 0 || !state.exists || (state.made && !state.fits))) {
    const made = await ctx.command("make").catch(() => null);
    if (made?.code === 0) notes.push("The place was older than the files, so it was made again first.");
    else if (gone.length > 0) ctx.fail(`The world is not made yet (${gone[0]} is missing)${made ? `: ${made.said[0] ?? ""}` : "."}`, "Run rbx make and repair what it names.");
    else if (made) notes.push(`rbx make did not get through (${made.said[0] ?? "see rbx make"}), so the last good world was played.`);
  }
  let ground = null, facts = null;
  if (wants && existsSync(project.place)) {
    const folder = project.path("out", "play", "ground"), sum = hash(readFileSync(project.place)), file = join(folder, `${sum}.model.json`);
    if (existsSync(file)) ground = file;
    else {
      const lune = ctx.tools.find("lune");
      if (!lune) notes.push("Lune is not installed, so the terrain is missing in the test world.");
      else {
        rmSync(folder, { recursive: true, force: true });
        mkdirSync(folder, { recursive: true });
        const scene = join(folder, "scene");
        mkdirSync(scene, { recursive: true });
        const out = await ctx.run(lune, ["run", join(ctx.kit.root, "scripts", "luau", "scene.luau"), project.place, scene], { cwd: dirname(project.place), timeout: 60_000 });
        const voxels = join(scene, "voxels.bin");
        if (out.code === 0 && existsSync(voxels)) {
          const terrain = readJson(join(scene, "scene.json"), {}).terrain ?? {};
          const colors = Object.fromEntries(Object.entries(terrain.colors ?? {}).filter(([, value]) => Array.isArray(value)).map(([name, value]) => [name, value.map((v) => v * 255)]));
          const made = groundFrom(readFileSync(voxels));
          facts = made.facts;
          writeFileSync(file, groundModel(made.plates, colors));
          ground = file;
        } else if (out.code !== 0) notes.push(`The terrain could not be read (${(out.err || out.out).trim().split("\n")[0].slice(0, 160)}), so the test world has no ground from it.`);
      }
    }
  }
  return { ground, facts, notes };
}
