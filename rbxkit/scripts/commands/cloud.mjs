import { readFileSync } from "node:fs";
import { basename, dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { hash, readJson, writeJson } from "../lib/core/files.mjs";
import { ago, listed, plural } from "../lib/core/words.mjs";
import { anyGame, gameOf, KINDS, lookUp, needGame, readNumbers, rememberGame } from "../lib/cloud/games.mjs";
import { openCloud } from "../lib/cloud/http.mjs";
import { allows, findKey, FORM, keyFile, keyInProject, keyLink, makeKeyFile, needKey, rightsOf, USUAL, VARIABLE, WISHES } from "../lib/cloud/key.mjs";
import { meaning, readLog, runLuau } from "../lib/cloud/luau.mjs";
import { goBack, readPlace, sendPlace, versions } from "../lib/cloud/places.mjs";
import { openPath } from "../lib/cloud/open.mjs";
import { openRules } from "../lib/cloud/rules.mjs";
import { hasYes, WAITS, wordFor } from "../lib/cloud/yes.mjs";
import { keepingProof } from "../lib/cloud/proof.mjs";

const here = dirname(fileURLToPath(import.meta.url));
const memory = (project) => project.path(".rbxkit", "cloud.json");
const remember = (project, more) => writeJson(memory(project), { ...readJson(memory(project), {}), ...more });

async function overview(ctx) {
  const rules = openRules(ctx.kit.root), found = findKey(ctx), rows = [], answer = { ok: true, key: Boolean(found) };
  const project = ctx.hasProject ? ctx.project : null, test = project && gameOf(project, "test"), live = project && gameOf(project, "live");
  if (!found) {
    rows.push(["key", "none yet", "rbx cloud key"]);
  } else {
    const cloud = openCloud(ctx, found), about = await cloud.about(), may = allows(about, (test ?? live)?.universe);
    answer.about = about.error || about.wrong ? { ok: false, reason: about.error ?? about.reason } : { ok: about.enabled && !about.expired, name: about.name, until: about.expirationTimeUtc ?? null, may };
    if (about.error) rows.push(["key", `there (${found.from}), but Roblox cannot be reached: ${about.error}`]);
    else if (about.wrong || !about.enabled || about.expired) rows.push(["key", `Roblox does not accept it (${about.expired ? "expired" : about.enabled === false ? "switched off" : about.reason})`, "rbx cloud key"]), (answer.ok = false);
    else {
      rows.push(["key", `works: "${about.name}", from ${found.from}${about.expirationTimeUtc ? `, until ${about.expirationTimeUtc.slice(0, 10)}` : ""}`]);
      for (const wish of USUAL) rows.push(["", `${may[wish] ? "may" : "may not"} ${WISHES[wish].title}`]);
    }
    if (project) { const leak = keyInProject(project, found.key); if (leak.length > 0) rows.push(["DANGER", `the key stands in ${listed(leak)}. Delete it there and press Regenerate on ${FORM}`]), (answer.ok = false); }
    for (const [kind, game] of Object.entries({ test, live })) if (game && !about.error && !about.wrong) {
      const seen = await lookUp(cloud, game.universe).catch((error) => ({ trouble: error.message }));
      rows.push([KINDS[kind], !seen ? `${game.universe} is not found on Roblox` : seen.trouble ?? `"${seen.name}" (${game.universe}), ${seen.open ? "OPEN to players" : "private"}`]);
      answer[kind] = { ...game, name: seen?.name, open: seen?.open };
    }
  }
  if (project) {
    if (!test && !live) rows.push(["game", "none remembered", "rbx cloud game NUMBER"]);
    const last = readJson(memory(project), {}).saved;
    if (last) rows.push(["last save", `version ${last.version}, ${ago(last.at)}`]), (answer.saved = last);
  }
  ctx.table(rows);
  ctx.say(rules.say("key.unused-days"));
  answer.next = !found ? "rbx cloud key" : !project ? "" : !test && !live ? 'rbx cloud game NUMBER, or rbx cloud new "Name"' : "rbx cloud save";
  if (answer.next) ctx.say(`Next: ${answer.next}`);
  ctx.answer(answer);
  return answer.ok ? 0 : 1;
}

function key(ctx, options) {
  const wishes = options.for ?? USUAL.slice(0, 2), rules = openRules(ctx.kit.root);
  for (const wish of wishes) if (!WISHES[wish]) ctx.fail(`There is no kind of key "${wish}".`, `Known: ${Object.keys(WISHES).join(", ")}.`);
  const game = ctx.hasProject ? anyGame(ctx.project, "test") ?? anyGame(ctx.project, "live") : null, link = keyLink(wishes, wishes.includes("new") ? undefined : game?.universe), file = keyFile(ctx);
  const steps = [
    options.open ? "The form for the key opens in the browser now. The person signs in; the right boxes are ticked already. Did no browser open? This is the address:" : "The person opens this address and signs in. The form comes with the right boxes ticked:",
    `  ${link}`,
    game ? `The boxes hold only for the game ${game.universe}.` : wishes.includes("new") ? "This key may make new games, so it counts for all games of the account. After the game exists, choose only this game in the same form." : 'Where the form asks for an experience: choose only this one game ("Restrict by Experience" stays on).',
    `Give it a name, for example RBXKit. Press "Save & Generate key", then the copy button. The key is shown only this once.`,
    options.open ? `The file that just opened is ${file}. Paste the key on its empty line, save, close.` : `Paste the key into the file ${file}. rbx cloud key --open makes this file and opens it.`,
    "Then: rbx cloud   It says whether Roblox accepts the key, without changing anything.",
  ];
  if (options.open) { makeKeyFile(ctx); openPath(ctx, file); openPath(ctx, link); }
  ctx.say(`What this key can do: ${listed(wishes.map((wish) => WISHES[wish].title))}. Nothing else.`);
  steps.forEach((step, i) => ctx.say(step.startsWith("  ") ? step : `${i > 1 ? i : i + 1}. ${step}`));
  ctx.say();
  ctx.say(`Never in the chat: ${rules.say("key.is-password")} ${rules.say("key.own-account-only")}`);
  ctx.say(`${rules.say("key.user-not-group")} Whoever prefers a variable puts it into ${VARIABLE}.`);
  ctx.answer({ ok: true, link, file, rights: rightsOf(wishes).map(({ scope, operations }) => `${scope}:${operations.join(",")}`), steps });
}

async function game(ctx, [word], options) {
  const { project } = ctx, kind = options.live ? "live" : "test";
  const numbers = readNumbers(word);
  if (!word) { const all = project.config.roblox ?? {}; ctx.say(Object.keys(all).length ? Object.entries(all).map(([name, one]) => `${KINDS[name] ?? name}: game ${one.universe}, place ${one.place}`).join("\n") : "No game is remembered. rbx cloud game NUMBER"); return ctx.answer({ ok: true, roblox: all }); }
  if (!numbers) ctx.fail(`"${word}" is not a number of a game.`, 'In Creator Hub point at the game, three dots, "Copy Universe ID". The address of the page of the place works, too.');
  if (!numbers.universe) ctx.fail("This address names only the place, not the game.", 'In Creator Hub point at the game, three dots, "Copy Universe ID". Then: rbx cloud game NUMBER');
  const found = needKey(ctx, ["test"]), seen = await lookUp(openCloud(ctx, found), numbers.universe);
  if (!seen) ctx.fail(`Roblox knows no game with the number ${numbers.universe}, or the key may not see it.`, 'Perhaps this is the number of the place. In Creator Hub: three dots on the game, "Copy Universe ID".');
  rememberGame(project, kind, { universe: seen.universe, place: numbers.place ?? seen.place });
  ctx.say(`Remembered as ${KINDS[kind]}: "${seen.name}" (game ${seen.universe}, place ${numbers.place ?? seen.place}), ${seen.open ? "open to players" : "private: only its makers can play it"}.`);
  if (seen.open && kind === "test") ctx.say("Careful: this game is open to players. Scripts of tests would work with the real saved data. A second, private game is better for tests.");
  ctx.say("Next: rbx cloud save");
  ctx.answer({ ok: true, kind, universe: seen.universe, place: numbers.place ?? seen.place, name: seen.name, open: seen.open });
}

async function makeNew(ctx, words, options) {
  const { project } = ctx, rules = openRules(ctx.kit.root), name = words.join(" ").trim() || project.config.title || project.config.name, kind = options.live ? "live" : "test";
  if (gameOf(project, kind)) ctx.fail(`${KINDS[kind]} exists already: ${gameOf(project, kind).universe}.`, "rbx cloud save sends the place to it. For another one take the entry out of rbxkit.json first.");
  const found = needKey(ctx, ["new"]), word = wordFor("new", name, kind);
  if (!hasYes(ctx, { given: options.yes, word, command: `rbx cloud new "${name}"${kind === "live" ? " --live" : ""}`, ask: `"Shall I make a new private game called ${name} in your Roblox account? Nobody but you can play it. It costs nothing."`, plan: [`A new game "${name}" from the official template Baseplate, private.`, `This call is marked experimental by Roblox and was never tried by the makers of the kit with a real key.`, `The sure way needs Studio: File > Save to Roblox.`] })) return WAITS;
  const cloud = openCloud(ctx, found);
  const made = await cloud.send("POST", "/universes/v1/universes/create", { json: { templatePlaceId: Number(rules.value("cloud.new-game")), isPublish: false }, right: "universe:write", what: "the template", advice: "The person makes the game by hand once: Studio on any Windows or Mac computer, Baseplate, File > Save to Roblox. Then: rbx cloud game NUMBER" });
  if (!made.universeId || !made.rootPlaceId) ctx.fail("Roblox answered without the number of the new game.", "Look into Creator Hub whether it is there: https://create.roblox.com/dashboard/creations. Then: rbx cloud game NUMBER");
  rememberGame(project, kind, { universe: made.universeId, place: made.rootPlaceId });
  let named = true;
  try { await cloud.send("PATCH", `/cloud/v2/universes/${made.universeId}/places/${made.rootPlaceId}?updateMask=displayName`, { json: { displayName: name }, right: "universe.place:write", safe: true, what: "the new place" }); } catch { named = false; }
  const seen = await lookUp(cloud, made.universeId).catch(() => null);
  if (seen?.open) ctx.say("Careful: Roblox made this game open to players. The person closes it: Creator Hub, the game, Audience.");
  ctx.say(`Made: game ${made.universeId}, place ${made.rootPlaceId}${named ? `, called "${name}"` : ". The key may not give it a name; the person writes it in Creator Hub"}.`);
  ctx.say(`The key counts for all games now. The person opens ${FORM}, chooses only this game and saves.`);
  ctx.say("Next: rbx cloud save");
  ctx.answer({ ok: true, universe: made.universeId, place: made.rootPlaceId, named });
}

async function save(ctx, options) {
  const { project } = ctx, target = needGame(ctx, options.live ? "live" : "test"), found = needKey(ctx, ["test"]);
  const data = readPlace(ctx, project.place), cloud = openCloud(ctx, found);
  ctx.say(`Sending ${basename(project.place)} (${Math.max(1, Math.round(data.length / 1024))} KB) to the game ${target.universe} as a saved version. Players do not see it.`);
  let sent;
  try { sent = await sendPlace(cloud, { ...target, data, name: basename(project.place), publish: false }); }
  catch (error) { if (error.cloud && !("advice" in error)) ctx.fail(`Roblox took the file but could not store it: ${error.message}`, "Is the place open in Studio with Team Create? Close it and try again."); throw error; }
  if (sent.waiting) ctx.fail("Roblox is still working on the upload.", "Look in some minutes: rbx cloud versions");
  remember(project, { saved: { version: sent.version, universe: target.universe, place: target.place, at: new Date().toISOString(), sum: hash(data) } });
  if (sent.published) ctx.say("Careful: Roblox says this version is live. It should not be. Tell the person.");
  ctx.say(`Saved as version ${sent.version}, not published.`);
  ctx.say("Next: rbx cloud run          loads it in the real engine and checks it");
  ctx.say("      rbx publish --test     puts it into the private game, so that the person can play it in the Roblox app (nobody can play a version that is only saved)");
  ctx.answer({ ok: true, version: sent.version, published: sent.published, universe: target.universe, place: target.place });
}

async function runScript(ctx, [file], options) {
  const { project } = ctx, target = needGame(ctx, options.live ? "live" : "test"), found = needKey(ctx, ["test"]), cloud = openCloud(ctx, found);
  let script, name = "the first test of the kit";
  if (file) { try { script = readFileSync(join(ctx.folder, file), "utf8"); name = file; } catch { ctx.fail(`There is no file ${file}.`, "rbx cloud run without a name takes the first test of the kit."); } }
  else script = readFileSync(join(here, "..", "lib", "cloud", "smoke.luau"), "utf8");
  const seen = await lookUp(cloud, target.universe);
  if (!seen) ctx.fail(`Roblox does not find the game ${target.universe}.`, "rbx cloud game NUMBER");
  if (seen.open && !options.live) ctx.fail(`"${seen.name}" is open to players. A script there works with their real saved data.`, "Use a private game for tests (rbx cloud game NUMBER). When the person really wants it here: --live");
  const saved = readJson(memory(project), {}).saved, fits = saved?.universe === target.universe && saved?.place === target.place;
  const version = options.version ? Number(options.version) : fits ? saved.version : undefined;
  const place = (() => { try { return hash(readFileSync(project.place)); } catch { return null; } })();
  if (fits && !options.version && place !== saved.sum) ctx.say(`Careful: the place on this computer is newer than version ${saved.version} on Roblox. rbx cloud save sends it.`);
  ctx.say(`Running ${name} against ${version ? `version ${version}` : "the newest version"} in the real engine.`);
  const task = await runLuau(cloud, { ...target, version, script, seconds: Number(options.seconds ?? 120) });
  remember(project, { run: { path: task.path, state: task.state, at: new Date().toISOString(), file: name } });
  for (const line of task.lines) ctx.say(`  ${line.kind === "say" ? "" : line.kind + ": "}${line.text}`);
  const ok = task.state === "COMPLETE";
  if (task.state === "LATE") ctx.say("Roblox has not finished. The answer comes later: rbx cloud log");
  else ctx.say(ok ? `Finished after ${task.seconds} s${task.results.length ? `, gave back ${JSON.stringify(task.results.length === 1 ? task.results[0] : task.results).slice(0, 400)}` : ""}.` : `Stopped: ${meaning(task.error) || task.state}`);
  ctx.say("Not tested by this: how it looks, how it feels, speed on a phone, anything that falls or needs a player.");
  await ctx.report("cloud", { ok, rows: [{ name: "script in the real engine", state: ok ? "ok" : "bad", say: ok ? `${name} ran through` : meaning(task.error) || task.state }], version: version ?? null });
  ctx.answer({ ok, state: task.state, results: task.results, error: task.error, lines: task.lines, seconds: task.seconds, path: task.path });
  return ok ? 0 : 1;
}

async function log(ctx) {
  const last = readJson(memory(ctx.project), {}).run;
  if (!last) ctx.fail("No script was run in the cloud yet.", "rbx cloud run");
  const cloud = openCloud(ctx, needKey(ctx, ["test"])), task = await cloud.get(`/cloud/v2/${last.path}`, { what: "this run. Roblox keeps results for 24 hours; the run", right: "universe.place.luau-execution-session:read" }), lines = await readLog(cloud, last.path);
  ctx.say(`${last.file}, ${ago(last.at)}: ${task.state === "COMPLETE" ? "ran through" : task.state === "FAILED" ? meaning(task.error) : "still running"}`);
  for (const line of lines) ctx.say(`  ${line.kind === "say" ? "" : line.kind + ": "}${line.text}`);
  ctx.answer({ ok: task.state === "COMPLETE", state: task.state, lines });
}

async function list(ctx, options) {
  const target = needGame(ctx, options.live ? "live" : "test"), rows = await versions(openCloud(ctx, needKey(ctx, ["test"])), target.place, 15);
  const live = rows.find((one) => one.published);
  ctx.say(`${plural(rows.length, "version")} of the place ${target.place}, newest first:`);
  ctx.table(rows.map((one) => [`version ${one.version}`, ago(one.at), one === live ? "published last" : one.published ? "was published" : "saved"]));
  ctx.answer({ ok: true, versions: rows, live: live?.version ?? null });
}

async function back(ctx, [number], options) {
  const target = needGame(ctx, options.live ? "live" : "test"), wanted = Number(number);
  if (!Number.isInteger(wanted) || wanted < 1) ctx.fail("Which version? For example: rbx cloud back 7", "rbx cloud versions lists them.");
  const word = wordFor("back", target, wanted), command = `rbx cloud back ${wanted}${options.live ? " --live" : ""}`;
  if (!hasYes(ctx, { given: options.yes, word, command, ask: `"Shall version ${wanted} become the newest version on Roblox again?"`, plan: [`Version ${wanted} of the place ${target.place} is copied to the top of the list. Nothing is deleted.`, "Players do not see it before it is published."] })) return WAITS;
  const made = await goBack(openCloud(ctx, needKey(ctx, ["test"])), target.place, wanted);
  ctx.say(`Version ${wanted} is now version ${made.version}${made.published ? ", and Roblox says it is live" : ", not published"}.`);
  ctx.answer({ ok: true, ...made, from: wanted });
}

const PARTS = { key, game, new: makeNew, save, run: runScript, log, versions: list, back };

export default {
  name: "cloud",
  summary: "without Studio: send the place to Roblox, run scripts in the real engine (needs a key)",
  help: `rbx cloud                    what is set up, and the next step
rbx cloud key                how the person makes a key: address with the right boxes ticked, file to put it into
      --for test,publish,page,pictures,numbers,shop,store,new   what the key shall be able to do (without this: test,publish)
      --open                 opens the form in the browser and the empty file for the key beside it
rbx cloud game NUMBER        remembers the private game for tests (--live: the real one). Also takes the address from Creator Hub
rbx cloud new "Name"         makes a new private game (asks first)
rbx cloud save               sends out/NAME.rbxl as a saved version. It is never published by this
rbx cloud run [FILE.luau]    runs a script against the saved version in the real engine, prints its log (--seconds 60, --version 7)
rbx cloud log                the log of the last run again (Roblox keeps it 24 hours)
rbx cloud versions           the last versions, which one was published
rbx cloud back 7             makes an old version the newest again (asks first, does not publish)
The key is read from ${VARIABLE} or from ~/.rbxkit/roblox-key.txt, never from the command line and never from the chat.`,
  run: (args, ctx) => keepingProof(ctx, async () => {
    if (args.some((one) => /^--?(api-?)?key(=|$)/i.test(one) || /^[A-Za-z0-9+/=_-]{60,}$/.test(one))) ctx.fail("A key is never typed into a command: commands are kept in histories and logs.", "Make a new key now (press Regenerate in the form) and paste it into the file: rbx cloud key --open");
    const options = ctx.options(args, { flags: ["live", "open"], values: ["yes", "seconds", "version"], many: ["for"] }), [part, ...rest] = options.rest;
    if (!part) return overview(ctx);
    if (!Object.hasOwn(PARTS, part)) ctx.fail(`rbx cloud has no part "${part}".`, `Parts: ${Object.keys(PARTS).join(", ")}.`);
    return part === "key" || part === "save" || part === "log" || part === "versions" ? PARTS[part](ctx, options) : PARTS[part](ctx, rest, options);
  }),
};
