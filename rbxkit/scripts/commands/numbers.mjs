import { readFileSync } from "node:fs";
import { basename, resolve } from "node:path";
import { readJson, writeJson, writeWhole } from "../lib/core/files.mjs";
import { ago, plural } from "../lib/core/words.mjs";
import { gameOf, KINDS } from "../lib/cloud/games.mjs";
import { openCloud } from "../lib/cloud/http.mjs";
import { findKey } from "../lib/cloud/key.mjs";
import { bandOf, between, fromRoblox, fromTable, ORDER, pc, shown, VALUES, weakest } from "../lib/cloud/numbers.mjs";
import { lastRelease } from "../lib/cloud/release.mjs";
import { openRules } from "../lib/cloud/rules.mjs";
import { keepingProof } from "../lib/cloud/proof.mjs";

const book = (project) => project.path(".rbxkit", "numbers.json");
const readBook = (project) => readJson(book(project), { days: [] });

// release/NUMBERS.md: the same for people, newest first.
function writeDiary(project, all) {
  const lines = [`# Numbers of ${project.config.title ?? project.config.name}`, "", "Written by rbx numbers. One change at a time, otherwise nobody knows what helped.", ""];
  for (const one of [...all.days].reverse()) {
    lines.push(`## ${one.at.slice(0, 10)}`, "");
    if (one.change) lines.push(`Changed: ${one.change}`, "");
    if (one.values) lines.push(`${one.from} to ${one.to}, ${one.newcomers ?? "?"} new players, from ${one.source}.`, "", ...ORDER.concat("click").filter((id) => one.values[id] !== undefined).map((id) => `- ${VALUES[id].title}: ${shown(id, one.values[id])}`), "", one.verdict, "");
  }
  writeWhole(project.path("release", "NUMBERS.md"), lines.join("\n"));
}

function byHand(ctx, rules) {
  ctx.say("There is no key for the numbers, so the person looks and saves a table:");
  ["Creator Hub > the game > Analytics. " + rules.say("numbers.dashboard-from"), "On a chart press the button for export: it saves a .csv file. The most useful ones: day 1 retention, average session time, new users.", "Then: rbx numbers --file FILE.csv   (--people 180 says how many new players there were in this time)", "With a key it goes by itself: rbx cloud key --for test,publish,page,pictures,numbers,shop"].forEach((line, i) => ctx.say(`${i + 1}. ${line}`));
  ctx.answer({ ok: false, waits: "person" });
  return 2;
}

export default {
  name: "numbers",
  summary: "after the release: reads the numbers, says when it is too early, names one weak step and one change",
  help: `rbx numbers                      the last 14 days, compared with similar games; one weak step, one change (needs a key)
rbx numbers --days 28            another span
rbx numbers --file FILE.csv      a table that the person saved in Creator Hub with the export button of a chart
      --as next-day              what the table shows, when the kit does not recognize it: ${Object.keys(VALUES).join(", ")}
      --people 180               how many new players there were in this time
rbx numbers --change "..."       writes down what was changed, so that the next reading can be compared
rbx numbers --diary              all readings and changes (also in release/NUMBERS.md)
Below 100 new players it says "too early" and nothing else. That is no mistake.`,
  run: (args, ctx) => keepingProof(ctx, async () => {
    const options = ctx.options(args, { flags: ["diary"], values: ["file", "as", "people", "days", "change"] }), { project } = ctx, rules = openRules(ctx.kit.root), all = readBook(project);
    if (options.rest.length) ctx.fail(`rbx numbers does not know what to do with "${options.rest[0]}".`, "rbx numbers --help");
    if (options.diary) {
      if (!all.days.length) ctx.say("Nothing was read or changed yet.");
      ctx.table(all.days.map((one) => [one.at.slice(0, 10), one.change ? "changed" : `${one.newcomers ?? "?"} new`, one.change ?? one.verdict]));
      ctx.answer({ ok: true, days: all.days });
      return 0;
    }
    if (options.change) {
      all.days.push({ at: new Date().toISOString(), change: options.change });
      writeJson(book(project), all), writeDiary(project, all);
      ctx.say("Written down. Wait at least a week and 200 new players before the next reading: rbx numbers");
      ctx.answer({ ok: true });
      return 0;
    }
    if (options.as && !VALUES[options.as]) ctx.fail(`There is no number "${options.as}".`, `Known: ${Object.keys(VALUES).join(", ")}.`);
    const people = options.people === undefined ? null : Number(options.people), days = Number(options.days ?? 14);
    if (people !== null && !(people >= 0)) ctx.fail("--people needs a number.", "For example: --people 180");
    if (!(days >= 1 && days <= 90)) ctx.fail("--days needs a number from 1 to 90.", "For example: --days 28");
    let read;
    if (options.file) {
      let text; try { text = readFileSync(resolve(ctx.folder, options.file), "utf8"); } catch { ctx.fail(`There is no file ${options.file}.`, "In Creator Hub press the export button of a chart; the file lies in the folder for downloads."); }
      read = fromTable(text, { as: options.as ?? null, newcomers: people });
      if (typeof read.trouble === "string") ctx.fail(`${basename(options.file)}: ${read.trouble}`, "Take the .csv file that Creator Hub saves, unchanged.");
      if (!Object.keys(read.values).length && !read.players) ctx.fail(`${basename(options.file)}: ${read.trouble[0] ?? "there are no numbers in it."}`, `Say what it shows, for example: --as next-day   (known: ${Object.keys(VALUES).join(", ")})`);
    } else {
      const live = gameOf(project, "live");
      if (!findKey(ctx)) return byHand(ctx, rules);
      if (!live) ctx.fail(`This project does not know ${KINDS.live} on Roblox yet.`, "rbx cloud game NUMBER --live");
      read = await fromRoblox(openCloud(ctx, findKey(ctx)), live.universe, { days });
      if (people !== null) read.newcomers = people;
    }

    const verdict = weakest(read, rules), n = read.newcomers, before = [...all.days].reverse().find((one) => one.values), change = [...all.days].reverse().find((one) => one.change);
    ctx.say(`${read.from} to ${read.to}, from ${read.source}: ${n === null || n === undefined ? "number of new players not known (--people says it)" : plural(n, "new player")}${read.players ? `, ${read.players} visits of a day in all` : ""}.`);
    const rows = [];
    for (const id of [...ORDER, "click"]) {
      const value = read.values[id];
      if (value === undefined) continue;
      const one = VALUES[id], band = bandOf(id, read, rules), few = n !== null && n !== undefined && n < one.from, range = one.kind === "share" && n ? between(value, n) : null;
      rows.push([one.title, shown(id, value), few ? `too early, needs ${one.from} new players` : [range ? `truth between ${pc(range[0])} and ${pc(range[1])}` : "", band ? `middle ${shown(id, band.middle)}, best tenth ${shown(id, band.best)} (${band.of})` : ""].filter(Boolean).join("; ")]);
    }
    if (rows.length) ctx.table(rows);
    ctx.say(verdict.say);
    if (verdict.change) ctx.say(`One change: ${verdict.change}`);
    if (verdict.state === "early") ctx.say("Meanwhile: watch single people play. One hour of watching says more than ten numbers. No money for adverts yet.");
    if (before && change && change.at > before.at) for (const id of ORDER) if (before.values[id] !== undefined && read.values[id] !== undefined && Math.abs(before.values[id] - read.values[id]) > 1e-9) ctx.say(`Since "${change.change}" (${ago(change.at)}): ${VALUES[id].title} ${shown(id, before.values[id])} -> ${shown(id, read.values[id])}${VALUES[id].kind === "share" && n && between(read.values[id], n)[0] < before.values[id] && between(read.values[id], n)[1] > before.values[id] ? ". That can be chance." : ""}`);
    if (Object.keys(read.bands).length === 0 && rows.some((row) => /most played/.test(row[2]))) ctx.say("The comparison comes from an open report about the most played games. Nobody expects a new game to be there. Creator Hub shows the band of similar games beside each chart.");
    for (const line of (read.trouble ?? []).slice(0, 3)) ctx.say(`Not read: ${line}`);
    const last = lastRelease(project, "live");
    all.days.push({ at: new Date().toISOString(), from: read.from, to: read.to, source: read.source, newcomers: n ?? null, values: read.values, verdict: verdict.say, weak: verdict.id ?? null, release: last?.number ?? null });
    writeJson(book(project), all), writeDiary(project, all);
    ctx.say(verdict.state === "weak" ? 'Make this one change, then: rbx numbers --change "what you changed"' : "The reading stands in release/NUMBERS.md.");
    ctx.answer({ ok: true, state: verdict.state, weak: verdict.id ?? null, say: verdict.say, change: verdict.change ?? null, newcomers: n ?? null, values: read.values, bands: read.bands });
    return 0;
  }),
};
