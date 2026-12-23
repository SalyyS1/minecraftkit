import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { hashes, readJson, walk, writeJson } from "../lib/core/files.mjs";
import { openHistory } from "../lib/core/history.mjs";
import { KIT_FOLDERS, copyKit, kitFilesPath } from "../lib/core/project.mjs";
import { listed, plural } from "../lib/core/words.mjs";
import { spoken } from "../lib/core/start.mjs";

// -1, 0 or 1 for two versions like 1.10.0 and 1.9.2
export function compare(a, b) {
  const [one, two] = [a, b].map((version) => String(version).split(/[.-]/).map((part) => Number(part) || 0));
  for (let i = 0; i < 3; i++) if ((one[i] ?? 0) !== (two[i] ?? 0)) return (one[i] ?? 0) < (two[i] ?? 0) ? -1 : 1;
  return 0;
}

// How many lines two texts have that the other one has not.
function difference(old, now) {
  const count = (text) => { const lines = new Map(); for (const line of text.split(/\r?\n/)) lines.set(line, (lines.get(line) ?? 0) + 1); return lines; };
  const a = count(old), b = count(now);
  let gone = 0, fresh = 0;
  for (const [line, n] of a) gone += Math.max(0, n - (b.get(line) ?? 0));
  for (const [line, n] of b) fresh += Math.max(0, n - (a.get(line) ?? 0));
  return { gone, fresh };
}

export default {
  name: "renew",
  summary: "brings a project to the installed version of the kit",
  help: `rbx renew          replaces the Kit folders of the project by those of the installed kit; nothing else is touched
rbx renew --dry    only says what would change
rbx renew --yes    also when files in the Kit folders were changed by hand: those versions are kept in .rbxkit/by-hand
It names what a new version asks of the rest of the game (saves, names that changed) and makes the place again. rbx undo takes it back.`,
  async run(args, ctx) {
    const { dry, yes, rest } = ctx.options(args, { flags: ["dry", "yes"] });
    if (rest.length > 0) ctx.fail(`rbx renew does not know what to do with "${rest[0]}".`, "It always goes to the installed version.");
    const { root, config } = ctx.project, version = ctx.kit.version, from = config.kit ?? "0.0.0", order = compare(from, version);
    if (order > 0) ctx.fail(`This project was made with RBXKit ${from}, which is newer than the installed ${version}. Going back could break it.`, spoken("Install the newer kit: npx rbxkit@latest"));

    // The new Kit folders are made beside the old ones, so the two can be compared.
    mkdirSync(join(root, ".rbxkit"), { recursive: true });
    const draft = mkdtempSync(join(root, ".rbxkit", "new-"));
    try {
      const next = copyKit(ctx.kit.root, draft), now = {};
      for (const { to } of KIT_FOLDERS) Object.assign(now, hashes(root, walk(root, { below: to })));
      const record = readJson(kitFilesPath(root), null), before = record?.files ?? (order === 0 ? next : null);
      const byHand = [], fresh = [], changed = [], gone = [];
      for (const [file, sum] of Object.entries(now)) {
        if (before && before[file] !== sum && next[file] !== sum) byHand.push(file); // not what the kit once wrote, and not what it writes now
        if (!(file in next)) gone.push(file); else if (next[file] !== sum) changed.push(file);
      }
      for (const file of Object.keys(next)) if (!(file in now)) fresh.push(file);
      const work = fresh.length + changed.length + gone.length;
      const notes = readJson(join(ctx.kit.root, "scripts", "lib", "core", "changes.json"), { changes: [] }).changes.filter((one) => compare(one.version, from) > 0 && compare(one.version, version) <= 0).sort((a, b) => compare(a.version, b.version));
      const answer = { from, to: version, new: fresh, changed, gone, byHand, notes, known: before !== null };

      if (work === 0 && order === 0) {
        ctx.say(`The project has RBXKit ${version}, and its Kit folders are exactly as the kit wrote them. Nothing to do.`);
        ctx.answer({ ok: true, done: false, ...answer, next: "rbx status" });
        return 0;
      }
      ctx.say(`${order === 0 ? `The project has RBXKit ${version} already, but its Kit folders differ from it` : `From RBXKit ${from} to ${version}`}: ${plural(changed.length, "file")} replaced, ${fresh.length} new, ${gone.length} gone.`);
      if (before === null) ctx.say("Nobody has written down what the Kit folders looked like at the beginning (.rbxkit/kit.json is missing), so changes by hand cannot be told apart. Look at the difference before you agree.");
      if (byHand.length > 0) {
        ctx.say(`Changed by hand in this project (${byHand.length}):`);
        ctx.table(byHand.slice(0, 20).map((file) => {
          const text = readFileSync(join(root, file), "utf8"), other = join(draft, file), { gone: less, fresh: more } = existsSync(other) ? difference(text, readFileSync(other, "utf8")) : { gone: text.split("\n").length, fresh: 0 };
          return [file, existsSync(other) ? `${plural(less, "line")} only here, ${more} only in the kit` : "the kit has no such file"];
        }));
        if (byHand.length > 20) ctx.say(`  ... and ${byHand.length - 20} more.`);
      }
      for (const note of notes) ctx.say(`${note.version}: ${note.say}${note.do ? ` To do: ${note.do}` : ""}`);
      if (dry) { ctx.say("Nothing was changed. Next: rbx renew"); ctx.answer({ ok: true, done: false, ...answer, next: "rbx renew" }); return 0; }
      if ((byHand.length > 0 || before === null) && !yes) {
        ctx.say(`Nothing was changed. Own changes belong into a file of the game, not into a Kit folder. Next: ask the person, then rbx renew --yes (${byHand.length > 0 ? "the changed files are kept in .rbxkit/by-hand" : "rbx undo brings everything back"})`);
        ctx.answer({ ok: false, done: false, ...answer, next: "rbx renew --yes" });
        return 1;
      }

      openHistory(root).keep("renew");
      const kept = byHand.length > 0 ? `.rbxkit/by-hand/${from}-${new Date().toISOString().slice(0, 19).replace(/[-:T]/g, "")}` : null;
      for (const file of byHand) { const to = join(root, kept, file); mkdirSync(dirname(to), { recursive: true }); writeFileSync(to, readFileSync(join(root, file))); }
      for (const file of gone) rmSync(join(root, file), { force: true });
      for (const file of [...fresh, ...changed]) { mkdirSync(dirname(join(root, file)), { recursive: true }); writeFileSync(join(root, file), readFileSync(join(draft, file))); }
      writeJson(kitFilesPath(root), { version, files: next });
      writeJson(join(root, "rbxkit.json"), { ...readJson(join(root, "rbxkit.json")), kit: version });
      const made = ctx.tools.find("lune") && ctx.tools.find("rojo") ? await ctx.command("make") : null;
      if (kept) ctx.say(`Your versions of ${listed(byHand.slice(0, 3))}${byHand.length > 3 ? ` and ${byHand.length - 3} more` : ""} lie in ${kept}.`);
      ctx.say(made === null ? "The Kit folders are new. The tools are missing, so the place was not made." : made.code === 0 ? "The Kit folders are new and the place is made again." : "The Kit folders are new, but the place cannot be made:");
      if (made && made.code !== 0) for (const line of made.said) ctx.say(line);
      const todo = notes.filter((note) => note.do), next2 = made?.code ? "repair the place named above, or rbx undo" : todo.length > 0 ? "do what is named above under To do, then rbx check" : "rbx check";
      ctx.say(`Next: ${next2}`);
      ctx.answer({ ok: !made?.code, done: true, ...answer, kept, made: made?.answer ?? null, next: next2 });
      return made?.code ?? 0;
    } finally {
      rmSync(draft, { recursive: true, force: true });
    }
  },
};
