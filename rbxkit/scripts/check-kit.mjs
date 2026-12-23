#!/usr/bin/env node
// Is the kit complete, and does everything in it fit together? For the makers of the kit, before every commit and every release.
//   node scripts/check-kit.mjs                      everything, in about a second
//   node scripts/check-kit.mjs --only links,parts   some rules
//   node scripts/check-kit.mjs --tag rbxkit-v1.0.0  the release has the version of the kit
//   node scripts/check-kit.mjs --json
// Exit code 0 only when nothing has to be repaired. The rules stand in npm/check/rules.mjs.
import { dirname, resolve } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

// The kit in memory and the options of its commands. Several checks can share them.
export async function prepare(root) {
  const [{ loadKit }, { RULES }, { allCommands }, { optionsOf }] = await Promise.all(["../npm/check/kit.mjs", "../npm/check/rules.mjs", "./lib/core/commands.mjs", "./lib/mcp/tools.mjs"].map((path) => import(path)));
  const list = [];
  for (const command of (await allCommands()).values()) {
    const spec = command.broken ? {} : await optionsOf(command);
    list.push({ name: command.name, summary: command.summary, help: command.help, broken: command.broken, known: [...(spec.flags ?? []), ...(spec.values ?? []), ...(spec.many ?? []), ...[...(command.help ?? "").matchAll(/--([a-z][a-z-]*)/g)].map(([, option]) => option)] });
  }
  return { base: loadKit(root), list, RULES, loadKit };
}

export async function checkKit(root, { only, tag, change, prepared } = {}) {
  const { base, list, RULES, loadKit } = prepared ?? (await prepare(root)), kit = change ? loadKit(root, change, base) : base;
  const unknown = only?.filter((rule) => !RULES[rule]) ?? [];
  if (unknown.length > 0) throw new Error(`There is no rule "${unknown[0]}". Rules: ${Object.keys(RULES).join(", ")}.`);
  const rows = [];
  for (const [rule, run] of Object.entries(RULES)) if (!only || only.includes(rule)) for (const one of run(kit, { tag, list })) rows.push({ rule, state: one.look ? "look" : "bad", file: one.file, line: one.line, say: one.say });
  return { ok: !rows.some((row) => row.state === "bad"), files: kit.paths.length, rows };
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const args = process.argv.slice(2), value = (name) => { const at = args.indexOf(name); return at < 0 ? undefined : args[at + 1]; };
  const only = value("--only")?.split(","), { ok, files, rows } = await checkKit(resolve(dirname(fileURLToPath(import.meta.url)), ".."), { only, tag: value("--tag") });
  if (args.includes("--json")) console.log(JSON.stringify({ ok, files, rows }));
  else {
    const show = (state, title) => {
      const some = rows.filter((row) => row.state === state);
      if (some.length > 0) console.log(`${title}\n${some.map(({ rule, file, line, say }) => `  ${rule.padEnd(9)} ${file}${line ? `:${line}` : ""}: ${say}`).join("\n")}\n`);
    };
    show("look", "To look at:");
    show("bad", "To repair:");
    console.log(ok ? (only ? `Nothing to repair in: ${only.join(", ")}. The other rules did not run.` : `The kit is complete: ${files} files, everything fits together.`) : `${rows.filter((row) => row.state === "bad").length} things have to be repaired.`);
  }
  process.exitCode = ok ? 0 : 1;
}
