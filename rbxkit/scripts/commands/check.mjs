import { existsSync } from "node:fs";
import { basename, resolve } from "node:path";
import { about } from "../lib/check/about.mjs";
import { renew } from "../lib/check/api-make.mjs";
import { loadApi } from "../lib/check/api.mjs";
import { adviceFor, firstLine, verdict } from "../lib/check/reading.mjs";
import { GROUPS } from "../lib/check/rules.mjs";
import { runCheck, wantedChecks } from "../lib/check/run.mjs";
import { placeState } from "../lib/core/place.mjs";

const MOST = 5; // so many places of one rule are printed; out/report.json holds all of them

// Where, what, why it matters (for safety and the rules of Roblox), what to do: one line for one finding
function line(row) {
  const where = row.file ? `${row.file}${row.line ? `:${row.line}` : ""}  ` : "", more = row.more?.length && !/\d/.test(row.say) ? ` Also in ${row.more.length} other place${row.more.length === 1 ? "" : "s"}.` : "";
  const why = row.why && row.state === "bad" && ["safety", "rules"].includes(row.group) ? ` ${row.why}` : "";
  return `${where}${row.say}${more}${why}${row.do && row.state !== "ok" ? ` ${row.do}` : ""}`;
}

function print(result, ctx, { file, fast, only, mine }) {
  if (file) ctx.say(firstLine(basename(file), { mine }));
  const table = [], told = new Map(), most = file ? 40 : MOST; // for a single file no report is written, so all is told here
  let last = null;
  for (const row of result.rows) {
    const key = `${row.name}|${row.rule}`, n = (told.get(key) ?? 0) + 1;
    told.set(key, n);
    if (row.rule && n > most) continue;
    table.push([row.name === last ? "" : row.name, row.state, line(row)]);
    last = row.name;
    if (row.rule && n === most) { const rest = result.rows.filter((other) => other.name === row.name && other.rule === row.rule).length - most; if (rest > 0) table.push(["", row.state, `${rest} more of the same kind${file ? "" : ", see out/report.json"}.`]); }
  }
  ctx.table(table);
  const { bad, look, skipped } = result, part = Boolean(fast || only);
  const eyes = look ? ` ${look === 1 ? "1 thing" : `${look} things`} to look at: repair, or say in the file why it is right.` : "";
  if (result.accepted.length) ctx.say(`${result.accepted.length === 1 ? "1 thing was" : `${result.accepted.length} things were`} looked at before and found right: ${[...new Set(result.accepted.map((one) => one.rule))].join(", ")}.`);
  if (file) for (const words of verdict(result, basename(file), { mine })) ctx.say(words);
  else if (bad) ctx.say(`Not good yet: ${bad} to repair.${eyes}`);
  else if (skipped) ctx.say(`Nothing to repair was found, but the game may not be called good: ${skipped === 1 ? "one check" : `${skipped} checks`} did not run (${result.rows.filter((row) => row.state === "skipped").map((row) => row.name).join(", ")}).${eyes}`);
  else if (part) ctx.say(`Nothing to repair in this part.${eyes} Before you say done: rbx check`);
  else ctx.say(`Good: nothing to repair.${eyes}`);
}

export default {
  name: "check",
  summary: "says whether the game may be called good, and what to repair",
  help: `rbx check                  everything, in a few seconds; exit code 0 only when nothing has to be repaired and nothing was left out
rbx check --fast           only code, safety and texts, after each small change
rbx check --only code,phone    groups: ${GROUPS.join(", ")}; or one row, for example --only parts
rbx check FILE.rbxm        a model or place of somebody else, before it comes into the game
rbx check FILE.rbxl --mine     the person's own game, made in Studio without the kit: what to repair, and in which order
rbx check --about Part.Color   looks a name of the engine up: kind, default, may a script write it; also Enum.Material, Humanoid:MoveTo
rbx check --renew          fetches the newest list of the engine from Roblox (at most once a week)
rbx check --kit            looks at the modules of the kit too, for people who work on the kit
States: ok, bad (repair it), look (may be meant so: repair it or say why it is right), skipped (did not run, never counts as ok).
To say why:  -- check: degrees is fine, the wheel counts in turns     behind the line, or "accepted": { "rule": "reason" } in rbxkit.json.
references/checks.md explains every message.`,
  async run(args, ctx) {
    const { fast, only, renew: fresh, about: word, kit, mine = false, rest } = ctx.options(args, { flags: ["fast", "full", "renew", "kit", "mine"], values: ["about"], many: ["only"] });
    if (word) {
      const api = loadApi({ kitRoot: ctx.kit.root, home: ctx.tools.home }), { found, near, lines } = about(api, word);
      for (const one of lines) ctx.say(one);
      ctx.answer({ ok: found, name: word, near, engine: api.version, lines });
      return found ? 0 : 1;
    }
    if (fresh) {
      const end = await renew({ home: ctx.tools.home });
      ctx.say(end.say);
      if (!rest.length && !fast && !only) { ctx.answer({ ok: end.state !== "kept", ...end }); return end.state === "kept" ? 1 : 0; }
    }
    const { unknown } = wantedChecks({ only });
    if (unknown) ctx.fail(`There is no check "${unknown[0]}".`, `Groups: ${GROUPS.join(", ")}.`);
    const file = rest[0] ? resolve(ctx.folder, rest[0]) : null;
    if (rest.length > 1) ctx.fail("rbx check takes one file at a time.", "rbx check --help shows how it is used.");
    if (file && !existsSync(file)) ctx.fail(`There is no file ${rest[0]}.`, "Give the path of a .rbxl, .rbxm, .rbxlx or .rbxmx file.");
    if (file && !/\.rbx(l|m|lx|mx)?$/i.test(file)) ctx.fail(`${basename(file)} is no place and no model.`, "Files of the project are checked by rbx check without a name.");
    if (mine && !file) ctx.fail("--mine belongs to a file: a place that was made in Studio.", "For example: rbx check my-game.rbxl --mine. The game of this folder is checked by rbx check alone.");
    const project = file ? null : ctx.project;
    const state = project && existsSync(project.place) ? placeState({ root: project.root, place: project.place }) : null;
    const result = await runCheck({
      ...(file ? { file } : { root: project.root, config: project.config, placePath: project.place, fits: state?.made ? state.fits : null }),
      kitRoot: ctx.kit.root, home: ctx.tools.home, find: (name) => ctx.tools.find(name), run: ctx.run, fast, only, makers: kit,
    });
    if (file) (result.reading = mine ? "mine" : "foreign"), (result.rows = result.rows.map((row) => adviceFor(row, { mine })));
    print(result, ctx, { file, fast, only, mine });
    // a part of the check never replaces the proof of the whole one
    if (project && !kit) await ctx.report(result.full ? "check" : "check-part", result);
    ctx.answer(result);
    return result.bad ? 1 : result.skipped ? 2 : 0;
  },
};
