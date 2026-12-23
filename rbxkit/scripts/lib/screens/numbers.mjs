// Calculates screens with Lune alone: the real Luau of the screens on the stage of stage/init.luau, without a picture.
//   const { names, faults } = await namesOf(ctx, subject, folder)
//   const shots = await calculate(ctx, subject, folder, [{ screen: "shop", size: "phone" }])
// Nothing moves here (calm): what counts is where things come to rest.
// subject says whose screens they are: kitSubject(ctx, style, folder) or projectSubject(ctx, folder).
import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { SIZES } from "./draw.mjs";
import { readStyle, styleToLuau } from "./style.mjs";

const HERE = dirname(fileURLToPath(import.meta.url)), SHARED = ["ReplicatedStorage/ScreensShared", join(HERE, "shared.luau")];
// Lune writes an empty list as {}.
export const listOf = (value) => (Array.isArray(value) ? value : Object.values(value ?? {}));

export function kitSubject(ctx, style, folder) {
  const file = join(folder, `Style-${style.id ?? style}.luau`);
  mkdirSync(folder, { recursive: true });
  writeFileSync(file, styleToLuau(typeof style === "string" ? readStyle(ctx.kit.root, style) : style));
  return { kind: "kit", story: join(HERE, "stories.luau"), mounts: [["ReplicatedStorage/Kit", join(ctx.kit.root, "core", "ReplicatedStorage", "Kit")], ["ReplicatedStorage/Shared/Config/Style", file], ["ReplicatedStorage/ScreensStates", join(HERE, "states.luau")], SHARED] };
}

export function projectSubject(ctx) {
  const at = (...parts) => ctx.project.path(...parts), mounts = [["ReplicatedStorage", at("src", "ReplicatedStorage")], SHARED];
  if (existsSync(at("src", "ServerScriptService", "Data"))) mounts.push(["ServerScriptService/Data", at("src", "ServerScriptService", "Data")]);
  if (existsSync(at("tests", "screens.luau"))) mounts.push(["ReplicatedStorage/ScreensSample", at("tests", "screens.luau")]);
  return { kind: "project", story: join(HERE, "own.luau"), mounts };
}

async function ask(ctx, subject, folder, job) {
  mkdirSync(folder, { recursive: true });
  const slash = (path) => path.replaceAll("\\", "/"), from = join(folder, "job.json"), to = join(folder, "answer.json");
  writeFileSync(from, JSON.stringify({ kit: slash(ctx.kit.root), story: slash(subject.story), roots: Object.fromEntries(subject.mounts.map(([at, path]) => [at, slash(path)])), ...job }));
  const lune = await ctx.tools.get("lune"), end = await ctx.run(lune, ["run", join(HERE, "numbers.luau"), slash(from), slash(to)], { cwd: HERE, timeout: 90_000 });
  if (end.code !== 0) throw new Error(`${end.err}\n${end.out}`.trim().split("\n").slice(0, 6).join("\n"));
  return JSON.parse(readFileSync(to, "utf8"));
}

export async function namesOf(ctx, subject, folder) {
  const answer = await ask(ctx, subject, folder, { names: true, shots: [] });
  return { names: listOf(answer.names), faults: listOf(answer.faults).map((line) => line.replace(/^@fault /, "")) };
}

export async function calculate(ctx, subject, folder, wanted) {
  const shots = wanted.map(({ screen, size, long, notch, calm }) => { const view = SIZES[size]; return { screen, size: [view.w, view.h], input: view.input, sharp: view.sharp, notch, calm: calm ?? true, time: long ? 0.7 : 0.45, controls: { long: long ? 1.4 : 1 } }; });
  const answer = await ask(ctx, subject, folder, { shots });
  return listOf(answer.shots).map((shot, i) => {
    const { screen, size, long, notch } = wanted[i];
    const nodes = listOf(shot.nodes).map((node) => ({ ...node, strokes: listOf(node.strokes) }));
    return { screen, size, long: Boolean(long), notch, view: SIZES[size], picture: null, nodes, said: listOf(shot.said), notes: listOf(shot.notes), fault: shot.fault };
  });
}
