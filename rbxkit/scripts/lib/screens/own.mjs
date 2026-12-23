// Measures the windows of a game for rbx check: every window of Client/Screens and what tests/screens.luau shows, on a small phone and on a
// monitor, without a picture. One to three seconds.
//   const { findings, count, skipped } = await ownFaults({ root, kitRoot, find, run })
//   findings: [{ screen, sizes, check, state, path, say, do }]      a screen that does not start is a finding, too
// The same questions as rbx screens; there one also sees the pictures, with a tablet and longer words.
import { existsSync, mkdirSync, readdirSync, rmSync } from "node:fs";
import { join } from "node:path";
import { craft, craftTools } from "./craft.mjs";
import { compare, measure, tidy } from "./measure.mjs";
import { calculate, namesOf, projectSubject } from "./numbers.mjs";

const SIZES = ["phone", "desktop"];

export async function ownFaults({ root, kitRoot, find, run }) {
  const at = (...parts) => join(root, ...parts), windows = at("src", "ReplicatedStorage", "Client", "Screens");
  if (!existsSync(at("src", "ReplicatedStorage", "Kit", "Client", "UI.luau")) || !existsSync(at("src", "ReplicatedStorage", "Shared", "Config", "Style.luau")) || !existsSync(windows) || !readdirSync(windows).length) return { findings: [], count: 0 };
  const lune = find("lune");
  if (!lune) return { findings: [], count: 0, skipped: "Lune is not installed" };
  const work = at("out", "check", "screens"), ctx = { kit: { root: kitRoot }, tools: { get: async () => lune }, project: { path: at }, run };
  mkdirSync(work, { recursive: true });
  try {
    const subject = projectSubject(ctx), known = await namesOf(ctx, subject, work), tools = craftTools(kitRoot), findings = known.faults.map((fault) => ({ screen: "screens", sizes: SIZES, check: "stops", state: "bad", path: "", say: fault.split("\n")[0], do: "Repair the line that is named." }));
    const shots = await calculate(ctx, subject, work, SIZES.flatMap((size) => known.names.map((screen) => ({ screen, size })))), rows = new Map();
    for (const shot of shots) {
      const small = shots.find((one) => one.screen === shot.screen && one.size === "phone"), list = shot.fault
        ? [{ check: "stops", state: "bad", path: "", say: `This screen stops with an error: ${shot.fault.split("\n")[0]}`, do: "Repair the line that is named." }]
        : tidy([...measure(shot), ...craft(shot, tools), ...(shot !== small && !small.fault ? compare(small, shot) : [])]);
      for (const one of list) {
        const key = `${shot.screen}|${one.check}|${one.state}|${one.path}`, old = rows.get(key);
        if (old) old.sizes.push(shot.size);
        else rows.set(key, { screen: shot.screen, sizes: [shot.size], ...one });
      }
    }
    return { findings: [...findings, ...rows.values()], count: known.names.length };
  } catch (error) {
    return { findings: [], count: 0, skipped: `the windows cannot be calculated: ${String(error.message).split("\n")[0]}` };
  } finally {
    rmSync(work, { recursive: true, force: true });
  }
}
