// rbx play without the test engine: the server scripts of the game run in Lune with stand-ins for Roblox. The cheater and the returner
// are the same as in the engine. Nobody walks, sees or presses anything here, and the report says that.
//	const played = await playWithout(ctx, { only: null })
import { existsSync } from "node:fs";
import { join } from "node:path";
import { usesAbilities } from "./abilities.mjs";
import { read } from "./engine.mjs";
import { againRows, forgeRows, startRows } from "./judge.mjs";

const ENGINE = "rbx doctor --fix --with r-engine brings the test engine (a separate program, about 20 MB, asked before it is loaded).";

export async function playWithout(ctx, { only = null, fast = false } = {}) {
  const { project } = ctx, wants = (part) => !only || only.includes(part), rows = [], raw = {};
  const lab = join(ctx.kit.root, "tests", "luau", "lab", "init.luau"), empty = { rows, stories: [], raw, characters: [], seconds: 0, pictures: [] };
  const parts = ["start", "forger", "returner"].filter((part) => wants(part) && !(fast && part === "returner"));
  if (!existsSync(lab)) {
    rows.push({ group: "start", name: "not played", state: "skipped", say: "Nothing was played: the test engine is not installed, and this copy of the kit has no stand-ins.", do: ENGINE });
    return empty;
  }
  if (parts.length > 0) {
    const lune = await ctx.tools.get("lune");
    // each part in a process of its own, side by side
    const outs = await Promise.all(parts.map((part) => ctx.run(lune, ["run", join(ctx.kit.root, "scripts", "luau", "play-rules.luau"), project.root.replaceAll("\\", "/"), project.place.replaceAll("\\", "/"), part], { cwd: project.root, timeout: 100_000 })));
    outs.forEach((out, i) => {
      const lines = out.out.split("\n").filter((line) => line.startsWith("{"));
      for (const line of lines) { const { id, summary } = JSON.parse(line); raw[id] = { id, code: 0, wall: out.seconds, ...read(summary), ...(summary.failure ? { broken: summary.failure } : {}) }; }
      const main = parts[i] === "returner" ? "first" : parts[i];
      raw[main] ??= { id: main, code: 1, broken: out.late ? "it took more than 100 seconds" : (out.err || out.out).trim().split("\n")[0]?.slice(0, 300) || `Lune stopped with code ${out.code}`, ...read(null) };
    });
  }
  if (raw.start) rows.push(...startRows(project.root, raw.start, [], { who: "The server scripts start" }));
  if (raw.forger) rows.push(...forgeRows(project.root, raw.forger));
  if (raw.first) rows.push(...againRows(project.root, raw));
  const left = [["newcomer", "walked through the game and pressed its buttons"], ["crowd", "tried many players at once"], ["characters", "played as a child, a reader, a collector"], ...(usesAbilities(project) ? [["abilities", "used the abilities"]] : [])].filter(([part]) => wants(part));
  if (left.length > 0) rows.push({ group: "newcomer", name: "not played", state: "skipped", say: `Nobody ${left.map(([, what]) => what).join(", nobody ")}: that needs the test engine.`, do: ENGINE });
  return empty;
}
