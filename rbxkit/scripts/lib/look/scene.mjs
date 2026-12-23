// Gets the scene file of a place: runs scripts/luau/scene.luau with Lune when it is missing or older than the place, then reads it.
//
//   const scene = await getScene(ctx, "out/my-game.rbxl", "out/scene")      the JSON of scene.luau plus .voxels (bytes) and .folder
//   const scene = readScene("out/scene")                                    only reads; a second argument names folders with meshes
// Shapes of MeshParts come from gen/meshes and assets/meshes of the project (see meshes.mjs) into scene.meshes; those with a number of
// Roblox are loaded once, see shapes.mjs. scene.shapes says how that went.
import { existsSync, mkdirSync, readFileSync, statSync } from "node:fs";
import { dirname, join } from "node:path";
import { addCast } from "./cast.mjs";
import { readPicture } from "./files.mjs";
import { gatherMeshes } from "./meshes.mjs";
import { loadShapes, shapesFolder, wantedShapes } from "./shapes.mjs";

export function readScene(folder, meshFolders = []) {
  const scene = JSON.parse(readFileSync(join(folder, "scene.json"), "utf8")), voxels = join(folder, "voxels.bin");
  if (scene.format !== "rbxkit-scene") throw new Error(`${folder} holds no scene file`);
  scene.voxels = scene.terrain && existsSync(voxels) ? new Uint8Array(readFileSync(voxels)) : null;
  scene.folder = folder;
  if (scene.parts.some((p) => p.mesh)) {
    dress(scene, join(folder, "surfaces.json"));
    const read = (name) => { for (const at of meshFolders) { const file = join(at, name); if (existsSync(file)) return new Uint8Array(readFileSync(file)); } return null; };
    const { meshes, missing, triangles } = gatherMeshes(scene, read, (bytes) => { try { return readPicture(Buffer.from(bytes)); } catch { return null; } });
    scene.meshes = meshes; scene.missing = missing; scene.triangles = triangles;
  }
  return scene;
}

// Lays surfaces.json (surfaces.luau) over the parts: over = colour that multiplies the picture, cut = holes where it is see-through, both = two sides.
function dress(scene, file) {
  if (!existsSync(file)) return;
  const spot = (id, x, y, z) => `${id} ${[x, y, z].map((v) => Math.round(v * 20)).join(" ")}`, rows = new Map();
  for (const [id, x, y, z, tint, cut, both] of JSON.parse(readFileSync(file, "utf8"))) rows.set(spot(id, x, y, z), { over: tint ? [0, 2, 4].map((i) => parseInt(tint.slice(i, i + 2), 16) / 255) : null, cut: cut === 1, both: both === 1 });
  for (const p of scene.parts) if (p.mesh) { const row = rows.get(spot(p.mesh, ...p.c)); if (row) Object.assign(p, row); }
}

export async function getScene(ctx, place, folder, { fresh = false } = {}) {
  const file = join(folder, "scene.json"), script = join(ctx.kit.root, "scripts", "luau", "scene.luau");
  if (!existsSync(place)) ctx.fail(`There is no place file at ${place}.`, "rbx make writes it. Or name a file: rbx look some-place.rbxl");
  const time = (f) => statSync(f).mtimeMs;
  if (fresh || !existsSync(file) || time(file) <= time(place) || time(file) < time(script)) {
    mkdirSync(folder, { recursive: true });
    const lune = await ctx.tools.get("lune"), done = await ctx.run(lune, ["run", script, place, folder], { timeout: 60_000 });
    if (done.code !== 0) ctx.fail(`The place ${place} could not be read.`, (done.err || done.out).trim().split("\n").slice(0, 4).join("\n"));
  }
  const surfaces = join(folder, "surfaces.json"), script2 = join(ctx.kit.root, "scripts", "lib", "look", "surfaces.luau"), text = readFileSync(file, "utf8");
  if (text.includes('"mesh":')) {
    if (fresh || !existsSync(surfaces) || time(surfaces) < time(file) || time(surfaces) < time(script2)) await ctx.run(await ctx.tools.get("lune"), ["run", script2, place, folder], { timeout: 60_000 });
  }
  const roots = [ctx.hasProject ? ctx.project.root : null, dirname(place)].filter(Boolean);
  const folders = [...roots.flatMap((root) => [join(root, "gen", "meshes"), join(root, "assets", "meshes"), join(root, "meshes")]), join(ctx.kit.root, "data", "meshes"), shapesFolder()];
  const want = text.includes('"mesh":') ? wantedShapes(JSON.parse(text).parts, (name) => folders.some((at) => existsSync(join(at, name)))) : new Map(), told = want.size ? await loadShapes(want, shapesFolder()) : null;
  const scene = readScene(folder, folders), list = (name, key) => { try { return JSON.parse(readFileSync(join(ctx.kit.root, "data", `${name}.json`), "utf8"))[key]; } catch { return []; } }; scene.shapes = told;
  if (scene.parts.some((p) => p.tags?.includes("Npc"))) scene.cast = addCast(scene, { people: list("people", "people"), creatures: list("creatures", "creatures") });
  return scene;
}
