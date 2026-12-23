// "rbx check" and "rbx play" count only for the files they were made with. The folder release/ (texts, pictures, copies) and the numbers of
// the game on Roblox in rbxkit.json are no part of the game: a new icon must not make a tested game untested.
//   await carryProof(project)      at the beginning and at the end of every command that writes there
// It remembers what the game itself looked like. When that is unchanged and only the rest differs, the old proofs get the new name of the
// state. As soon as one file of the game is different, nothing is carried over.
import { join } from "node:path";
import { gameFiles, hash, hashes, readJson, stamp, writeJson } from "../core/files.mjs";
import { withLock } from "../core/lock.mjs";
import { readReport, reportPath } from "../core/report.mjs";
import { readFileSync } from "node:fs";

const memory = (root) => join(root, ".rbxkit", "proof.json");

function now(root) {
  const all = hashes(root, gameFiles(root)), own = Object.fromEntries(Object.entries(all).filter(([file]) => !file.startsWith("release/")));
  try { const { roblox, ...rest } = JSON.parse(readFileSync(join(root, "rbxkit.json"), "utf8").replace(/^\uFEFF/, "")); void roblox; own["rbxkit.json"] = hash(JSON.stringify(rest)); } catch { /* a broken file counts as it is */ }
  return { state: stamp(all), own: stamp(own) };
}

export async function carryProof({ root }) {
  const before = readJson(memory(root), null), after = now(root);
  if (before && before.own === after.own && before.state !== after.state) {
    await withLock(join(root, ".rbxkit", "lock-report"), () => {
      const report = readReport(root);
      let changed = false;
      for (const entry of Object.values(report)) if (entry?.state === before.state) entry.state = after.state, (changed = true);
      if (changed) writeJson(reportPath(root), report);
    }, { wait: 5000 });
  }
  if (before?.own !== after.own || before?.state !== after.state) writeJson(memory(root), after);
}

// Runs a command between two looks, so that its own writing does not count as a change of the game.
export async function keepingProof(ctx, work) {
  if (!ctx.hasProject) return work();
  await carryProof(ctx.project);
  try { return await work(); } finally { await carryProof(ctx.project); }
}
