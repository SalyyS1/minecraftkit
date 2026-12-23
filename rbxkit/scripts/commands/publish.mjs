import { existsSync, readFileSync } from "node:fs";
import { commandNames } from "../lib/core/commands.mjs";
import { releaseOf } from "../lib/cards/whole.mjs";
import { readJson, stateOf, writeJson } from "../lib/core/files.mjs";
import { placeState } from "../lib/core/place.mjs";
import { readReport } from "../lib/core/report.mjs";
import { ago, listed, plural } from "../lib/core/words.mjs";
import { gameOf, KINDS, lookUp } from "../lib/cloud/games.mjs";
import { openCloud } from "../lib/cloud/http.mjs";
import { findKey, keyInProject, needKey } from "../lib/cloud/key.mjs";
import { readPlace, restart, sendPlace, versions } from "../lib/cloud/places.mjs";
import { copyOf, dropNext, filesNow, keepNext, lastRelease, placeFacts, readLog, stuckThings, whatChanges, writeRelease } from "../lib/cloud/release.mjs";
import { openRules } from "../lib/cloud/rules.mjs";
import { hasYes, WAITS, wordFor } from "../lib/cloud/yes.mjs";
import { keepingProof } from "../lib/cloud/proof.mjs";

const standing = (project) => project.path(".rbxkit", "test-yes.json");
const planFile = (project) => project.path(".rbxkit", "publish-plan.json");
const nextCopy = (project) => project.path("release", "copies", "next.rbxl");

// Runs another command of the kit. Gives { state: "ok" | "bad" | "not run", say, rows }. "not run" is never counted as passed.
async function prove(ctx, name) {
  const { project } = ctx, whole = (entry) => name !== "play" || !entry.mode || ["full", "long"].includes(entry.mode); // a short round of play is no proof for the real game
  const judge = (entry, when) => {
    const rows = (entry?.rows ?? []).filter((row) => row.state !== "ok"), bad = rows.filter((row) => row.state === "bad");
    if (entry?.ok) return { state: "ok", say: when, rows };
    if (bad.length > 0) return { state: "bad", say: bad[0].say, rows };
    const left = rows.find((row) => row.state === "skipped"); // nothing broken, but a part did not run
    return left ? { state: "part", say: `${when}, but ${plural(rows.filter((row) => row.state === "skipped").length, "part")} did not run`, do: left.do, rows } : null;
  };
  // A result that belongs to exactly these files still counts, a good one and a bad one.
  const known = readReport(project.root)[name];
  if (known?.state === stateOf(project.root) && whole(known)) { const end = judge(known, "passed for exactly these files"); if (end) return end; }
  if (!commandNames().includes(name)) return { state: "not run", say: `this kit has no command "${name}"`, rows: [] };
  let end;
  try { end = await ctx.command(name); }
  catch (error) { if (error.advice === undefined) throw error; return { state: "not run", say: error.message, do: error.advice, rows: [] }; }
  return judge(readReport(project.root)[name], "passed just now") ?? (end.code === 0 ? { state: "ok", say: "passed just now", rows: [] } : { state: "bad", say: end.said.filter(Boolean).slice(-2).join(" "), rows: [] });
}

async function freshPlace(ctx) {
  const { project } = ctx;
  if (placeState(project).fits) return;
  ctx.say("The place is older than the files. Making it first.");
  try { const { code, said } = await ctx.command("make"); if (code !== 0) ctx.fail("The place could not be made.", said.slice(-3).join("\n") || "rbx make"); }
  catch (error) { if (error.advice === undefined) throw error; ctx.fail(`The place could not be made: ${error.message}`, error.advice || "rbx make"); }
  if (!existsSync(project.place)) ctx.fail("rbx make left no place file behind.", "rbx make");
}

// Checks before the question. Gives the lines of the plan; stops when something is broken.
async function gate(ctx, live) {
  const lines = [], open = [];
  // A stand-in or a thing nobody has played goes into the test game, never to players.
  const cards = live ? releaseOf(ctx.project, ctx.kit.root) : { ok: true };
  if (!cards.ok) {
    const rows = [...cards.bad.map((row) => row.say), ...cards.open.map((row) => `${row.id}: ${row.say}`), ...cards.missing.map((row) => row.say)];
    for (const say of rows.slice(0, 8)) ctx.say(`  ${say}`);
    ctx.fail(`The cards of the game keep it back: ${plural(rows.length, "thing")} open. Nothing was published.`, "rbx cards release names all of them. For a try on your own: rbx publish --test");
  }
  for (const name of live ? ["check", "play"] : ["check"]) {
    const end = await prove(ctx, name);
    if (end.state === "bad") {
      const rows = end.rows.filter((row) => row.state === "bad");
      if (live) {
        for (const row of rows.slice(0, 8)) ctx.say(`  ${row.name}: ${row.say}${row.file ? ` (${row.file}${row.line ? `:${row.line}` : ""})` : ""}`);
        ctx.fail(`rbx ${name} found ${rows.length > 0 ? plural(rows.length, "problem") : `a problem: ${end.say}`}. Nothing was published.`, `Repair it, then again: rbx publish`);
      }
      lines.push(`rbx ${name}: ${plural(rows.length, "problem")} open. For a try on your own that is allowed.`, ...rows.slice(0, 3).map((row) => `  ${row.name}: ${row.say}${row.file ? ` (${row.file}${row.line ? `:${row.line}` : ""})` : ""}`));
    } else if (end.state === "not run") open.push(`rbx ${name} DID NOT RUN: ${end.say}${end.do ? ` (${end.do})` : ""}`);
    else {
      lines.push(`rbx ${name}: ${end.say}${end.state === "part" && end.do ? ` (${end.do})` : ""}`);
      for (const row of end.rows.filter((one) => one.state === "skipped" || one.state === "look")) open.push(`${row.name}: ${row.say}`);
    }
  }
  return { lines, open };
}

function coming(ctx) {
  const now = Date.now();
  return openRules(ctx.kit.root).dates().filter((one) => new Date(one.day).getTime() - now < 75 * 86_400_000).map((one) => `${one.passed ? "Since" : "Soon,"} ${one.day}: ${one.say}`);
}

async function send(ctx, target, kind, options, plan) {
  const { project } = ctx, cloud = openCloud(ctx, needKey(ctx, ["publish"])), data = readFileSync(plan.file), sum = plan.sum;
  const before = await versions(cloud, target.place, 1).then((rows) => rows[0]?.version ?? 0).catch(() => null);
  ctx.say(`Publishing to the game ${target.universe}.`);
  let sent;
  try { sent = await sendPlace(cloud, { ...target, data, name: `${project.config.name}.rbxl`, publish: true }); }
  catch (error) {
    if (error.advice === undefined && error.cloud) ctx.fail(`Roblox took the file but did not publish it: ${error.message}`, "Usual cause: the place is open in Studio with Team Create. Close it, then again: rbx publish");
    // After a broken line nobody knows whether it arrived. Looking is better than sending twice.
    if (error.cloud && before !== null && !error.status) { const newest = await versions(cloud, target.place, 1).then((rows) => rows[0]).catch(() => null); if (newest && newest.version > before && newest.published) sent = { version: newest.version, published: true }; }
    if (!sent) throw error;
  }
  if (sent.waiting) ctx.fail("Roblox is still working on it. It may go live in the next minutes.", "Look in some minutes: rbx cloud versions" + (kind === "live" ? " --live" : ""));
  const entry = writeRelease(project, { kind, version: sent.version, universe: target.universe, place: target.place, note: options.note ?? "", facts: plan.facts, files: plan.files, by: "key" });
  if (!sent.published) { ctx.say(`Stored as version ${sent.version}, but Roblox does not say that it is live. Look into Creator Hub.`); ctx.answer({ ok: false, version: sent.version, published: false }); return 1; }
  ctx.say(`Version ${sent.version} is published${kind === "test" ? " in your private test game" : plan.open ? " and live" : ". The game is still private: other people can play it only when the person opens it (rbx ship)"}. Copy on this computer: release/copies/${entry.file}`);
  if (kind === "test") {
    ctx.say("The person plays it: Roblox app or page of the game, signed in with the account that owns it. Nobody else can open it.");
  } else {
    const last = readLog(project).releases.filter((one) => one.kind === "live" && one.number < entry.number).at(-1);
    ctx.say(`Way back: ${last ? `rbx publish --copy ${last.number}   (the version of ${last.at.slice(0, 10)})` : "this is the first version, there is none before it"}.`);
    ctx.say(`${openRules(ctx.kit.root).say("release.old-servers")} rbx publish --restart 5 ends them after 5 minutes.`);
    ctx.say("Look in the first hour: play it once yourself, buy the cheapest thing, leave, come back, is everything there? Then: rbx numbers");
  }
  ctx.answer({ ok: true, number: entry.number, version: sent.version, published: true, copy: `release/copies/${entry.file}` });
  return 0;
}

// Without a key the person presses the button in Studio. The gate, the copy and the diary are the same.
function byHand(ctx, plan, kind, target) {
  const { project } = ctx, first = !target, note = plan.changes.slice(0, 4).join(". ").slice(0, 200);
  writeJson(project.path(".rbxkit", "by-hand.json"), { kind, facts: plan.facts, files: plan.files, at: new Date().toISOString(), target });
  const steps = [
    `Open the finished place in Studio: ${project.place}   (or: rbx studio open)`,
    first ? "File > Publish. A window with name, picture, genre and text opens; the texts are in: rbx ship page. Press Save." : `File > Publish As, choose this game (${target.universe}), choose its start place, Overwrite.`,
    `Studio asks for a version name. Take: ${note || "first version"}`,
    first ? 'A new game is private. It stays so until the person opens it under "Publish settings > Manage Audience".' : "Players get the new version with the next server they join.",
    `Tell the assistant "done". It writes it down: rbx publish --done${kind === "test" ? " --test" : ""}`,
  ];
  ctx.say("There is no key, so the person publishes in Studio. Everything before that is done:");
  for (const line of plan.lines) ctx.say(`  ${line}`);
  ctx.say();
  steps.forEach((step, i) => ctx.say(`${i + 1}. ${step}`));
  ctx.answer({ ok: false, waits: "person", steps, plan: plan.lines });
  return WAITS;
}

export default {
  name: "publish",
  summary: "a gate, not a button: checks, plays, keeps a copy, shows what changes, asks once, publishes",
  help: `rbx publish                    the real game: runs check and play, puts a copy aside, shows what will change and who will see it
rbx publish --yes WORD         does it, after the person said yes to exactly this plan (--note "what is new")
rbx publish --test             into the private test game, so that the person can play it in the Roblox app, also on the phone
      --always                 together with --yes: this yes holds for all later test versions, as long as the game is private
rbx publish --copy 3           makes an older version live again (asks first)
rbx publish --restart 5        ends old servers after 5 minutes, so that everybody gets the new version (asks first)
rbx publish --done [VERSION]   writes down that the person has published by hand in Studio
rbx publish --list             all versions that went out
It never opens a game to the public: that is a decision of the person in Creator Hub (rbx ship).`,
  run: (args, ctx) => keepingProof(ctx, async () => {
    // "--done" may stand alone or name the version.
    const list = args.map((one, i) => (one === "--done" && !/^\d+$/.test(args[i + 1] ?? "") ? "--done=0" : one));
    const options = ctx.options(list, { flags: ["test", "list", "always", "stop-always"], values: ["yes", "note", "copy", "restart", "done"] });
    if (options.rest.length > 0) ctx.fail(`rbx publish does not know what to do with "${options.rest[0]}".`, "rbx publish --help");
    const { project } = ctx, kind = options.test ? "test" : "live", target = gameOf(project, kind), rules = openRules(ctx.kit.root), again = `rbx publish${options.test ? " --test" : ""}`;
    if (options.list) {
      const rows = readLog(project).releases;
      ctx.table(rows.map((one) => [one.number, one.kind === "live" ? "real game" : "test", `version ${one.version ?? "?"}`, one.at.slice(0, 16).replace("T", " "), one.note || ""]));
      if (rows.length === 0) ctx.say("Nothing went out yet.");
      ctx.answer({ ok: true, releases: rows.map(({ files, facts, ...row }) => row) });
      return 0;
    }
    if (options["stop-always"]) { writeJson(standing(project), {}); ctx.say("From now on every test version asks again."); ctx.answer({ ok: true }); return 0; }
    if (options.done !== undefined) return done(ctx, options, kind);
    if (options.restart !== undefined) return ending(ctx, options, target, rules);

    // The yes belongs to a plan that was shown. What goes out is the copy that was put aside then, not what lies in out/ now.
    const shown = options.yes ? readJson(planFile(project), null) : null;
    if (shown && target && options.yes.trim().toUpperCase() === shown.word && shown.kind === kind && existsSync(nextCopy(project)) && wordFor("publish", kind, target, readFileSync(nextCopy(project))) === shown.word) {
      if (kind === "test" && (await lookUp(openCloud(ctx, needKey(ctx, ["publish"])), target.universe))?.open) ctx.fail("The test game is open to players now.", "rbx publish --test shows what to do.");
      if (options.always && kind === "test") writeJson(standing(project), { ...target, at: new Date().toISOString() });
      else if (options.always) ctx.say("--always counts only for the private test game. The real game asks every time.");
      return finish(ctx, target, kind, { ...options, note: options.note ?? shown.note }, { ...shown, file: nextCopy(project) });
    }

    if (!target && findKey(ctx)) ctx.fail(`This project does not know ${KINDS[kind]} on Roblox yet.`, `rbx cloud game NUMBER${kind === "live" ? " --live" : ""}   or a new private one: rbx cloud new "Name"${kind === "live" ? " --live" : ""}`);
    const found = findKey(ctx), plan = { lines: [], changes: [], open: [] };
    if (found) { const leak = keyInProject(project, found.key); if (leak.length > 0) ctx.fail(`Your key for Roblox stands in ${listed(leak)}. It would go out with the game.`, "Delete it there. Then press Regenerate in the form of the key, because the old one counts as known."); }
    if (options.copy !== undefined) {
      const old = copyOf(project, Number(options.copy));
      if (!old) ctx.fail(`There is no copy with the number ${options.copy}.`, "rbx publish --list shows them all.");
      keepNext(project, old.path);
      plan.changes = [`Goes back to version ${old.number} of ${old.at.slice(0, 10)}${old.note ? ` ("${old.note}")` : ""}. Everything made since is no longer live. The files of the project stay as they are.`, "Careful: what players saved since then stays. When a newer version saved in a new form, the older code may not understand it."];
      plan.facts = old.facts, plan.files = old.files;
      options.note ??= `Back to version ${old.number}`;
    } else {
      await freshPlace(ctx);
      const end = await gate(ctx, kind === "live"), last = lastRelease(project, kind);
      plan.open = end.open;
      keepNext(project, project.place);
      plan.facts = await placeFacts(ctx, project.place), plan.files = filesNow(project);
      plan.changes = whatChanges(last?.files, plan.files, last?.facts, plan.facts);
      plan.lines.push(...end.lines);
      const stuck = stuckThings(plan.facts);
      if (stuck.length > 0) plan.lines.push(`The upload does not renew ${listed(stuck)}. After a change of these, publish once from Studio.`);
    }
    plan.file = nextCopy(project);
    const data = readPlace(ctx, plan.file);
    if (!found) return byHand(ctx, { ...plan, lines: [...plan.lines, ...plan.changes] }, kind, target);

    const cloud = openCloud(ctx, found), seen = await lookUp(cloud, target.universe);
    if (!seen) ctx.fail(`Roblox does not find the game ${target.universe}.`, "rbx cloud game NUMBER");
    if (kind === "test" && seen.open) ctx.fail(`"${seen.name}" is open to players. It is no test game any more.`, "Remember it as the real one: rbx cloud game " + target.universe + " --live   and make a private one for tests.");
    const word = wordFor("publish", kind, target, data);
    const last = lastRelease(project, kind), always = readJson(standing(project), {});
    const lines = [
      `Game: "${seen.name}" (${target.universe}), ${seen.open ? "OPEN to players: the next server they join runs this version" : "private: only its makers and invited testers can play"}.`,
      ...plan.lines, ...plan.changes,
      ...(last ? [`Last version from here: ${last.number}, ${ago(last.at)}.`] : []),
      ...(plan.open.length > 0 ? ["Not proven:", ...plan.open.slice(0, 8).map((line) => `  ${line}`)] : []),
      ...(kind === "live" && options.copy === undefined ? coming(ctx) : []),
      ...(seen.open ? [rules.say("release.checked-always")] : []),
    ];
    const holds = kind === "test" && always.universe === target.universe && always.place === target.place;
    if (!holds) {
      writeJson(planFile(project), { word, kind, target, open: seen.open, facts: plan.facts, files: plan.files, note: options.note ?? "" });
      const ask = kind === "test" ? `"Shall I put this version into your private test game ${seen.name}? Only you can play it. (You may also say: always for test versions.)"` : `"Shall this version of ${seen.name} go live now${seen.open ? " for all players" : ""}?"`;
      hasYes(ctx, { given: options.yes, word, command: again + (options.copy !== undefined ? ` --copy ${options.copy}` : ""), ask, plan: lines, extra: { target: { ...target, name: seen.name, open: seen.open }, changes: plan.changes, open: plan.open } });
      return WAITS;
    }
    return finish(ctx, target, kind, options, { ...plan, open: seen.open });
  }),
};

async function finish(ctx, target, kind, options, plan) {
  const code = await send(ctx, target, kind, options, plan);
  if (code === 0) dropNext(ctx.project), writeJson(planFile(ctx.project), null);
  return code;
}

function done(ctx, options, kind) {
  const { project } = ctx, wait = readJson(project.path(".rbxkit", "by-hand.json"), null);
  if (!wait || !existsSync(project.path("release", "copies", "next.rbxl"))) ctx.fail("There is no version waiting for this.", "rbx publish prepares one.");
  const version = Number(options.done) || null, entry = writeRelease(project, { kind, version, universe: wait.target?.universe ?? null, place: wait.target?.place ?? null, note: options.note ?? "", facts: wait.facts, files: wait.files, by: "Studio" });
  writeJson(project.path(".rbxkit", "by-hand.json"), null);
  ctx.say(`Written down as version ${entry.number}. Copy: release/copies/${entry.file}`);
  if (!version) ctx.say("Studio shows the number of the version under Window > Version History.");
  if (!wait.target) ctx.say('Now the kit should know the game: in Creator Hub three dots, "Copy Universe ID", then rbx cloud game NUMBER.');
  ctx.answer({ ok: true, number: entry.number, copy: `release/copies/${entry.file}` });
  return 0;
}

async function ending(ctx, options, target, rules) {
  const minutes = Number(options.restart);
  if (!Number.isInteger(minutes) || minutes < 1 || minutes > 60) ctx.fail("How many minutes shall players have? 1 to 60.", "rbx publish --restart 5");
  if (!target) ctx.fail("This project does not know the real game yet.", "rbx cloud game NUMBER --live");
  const cloud = openCloud(ctx, needKey(ctx, ["page"])), word = wordFor("restart", target, minutes);
  if (!hasYes(ctx, { given: options.yes, word, command: `rbx publish --restart ${minutes}`, ask: `"Shall servers with an old version close in ${minutes} minutes? Players are moved to the new one."`, plan: [rules.say("release.old-servers"), "Only servers with an old version are closed."] })) return WAITS;
  await restart(cloud, target.universe, minutes);
  ctx.say(`Old servers close in ${minutes} minutes.`);
  ctx.answer({ ok: true, minutes });
  return 0;
}
