import { writeWhole } from "../lib/core/files.mjs";
import { listed, nearest, plural } from "../lib/core/words.mjs";
import { gameOf, KINDS } from "../lib/cloud/games.mjs";
import { openCloud } from "../lib/cloud/http.mjs";
import { findKey, needKey } from "../lib/cloud/key.mjs";
import { checkPage, differences, draftPage, pageFile, readPage, remotePage, savePage, sendPage, storeData } from "../lib/cloud/page.mjs";
import { openRules } from "../lib/cloud/rules.mjs";
import { readAgain } from "../lib/cloud/rules-again.mjs";
import { collect, found, GROUPS, nextStep, readSteps, STEPS, stepOf, writeAnswer } from "../lib/cloud/steps.mjs";
import { hasYes, WAITS, wordFor } from "../lib/cloud/yes.mjs";
import { keepingProof } from "../lib/cloud/proof.mjs";

const WORD = { done: "done", open: "OPEN", ask: "ask", look: "look", later: "later" };
const page = (row) => `${row.link} (page of ${row.page}${row.sure === "announced" ? ", staff post" : row.sure === "compare" ? ", compare in a browser" : ""})`;

// The same list as a file, for the person: every line with its page.
function writeList(ctx, rows) {
  const { project } = ctx, lines = [`# What is left before players can come: ${project.config.title ?? project.config.name}`, "", `Written by rbx ship on ${new Date().toISOString().slice(0, 10)}. Do not edit it: rbx ship STEP --done writes an answer down.`, "", "| | Step | What the kit knows | Who | Official page |", "|---|---|---|---|---|"];
  for (const [id, title] of Object.entries(GROUPS)) { lines.push(`| | **${title}** | | | |`); for (const row of rows.filter((one) => one.group === id)) lines.push(`| ${WORD[row.state]} | ${row.title} (\`${row.id}\`) | ${row.say.replaceAll("|", "/")} | ${row.who} | [${row.link.replace(/^https:\/\/(create\.roblox\.com\/docs\/)?/, "")}](${row.link}), ${row.page} |`); }
  writeWhole(project.path("release", "CHECKLIST.md"), lines.join("\n") + "\n");
}

async function overview(ctx) {
  const state = await collect(ctx), rows = readSteps(ctx, state), next = nextStep(rows), count = (word) => rows.filter((row) => row.state === word).length;
  let last = "";
  for (const row of rows) {
    if (row.group !== last) ctx.say(GROUPS[(last = row.group)]);
    ctx.table([[WORD[row.state].padEnd(5), row.id.padEnd(9), `${row.title}: ${row.say}`]]);
  }
  writeList(ctx, rows);
  if (state.roblox.trouble) ctx.say(`Roblox could not be asked about everything: ${state.roblox.trouble}`);
  else if (!state.roblox.key) ctx.say("There is no key, so the kit cannot look on Roblox by itself and asks the person instead. That is fine.");
  const open = rows.filter((row) => row.state === "open" || row.state === "ask").length;
  ctx.say(`${count("done")} of ${rows.length} done, ${open} in the way of the release, ${count("look")} better first, ${count("later")} for later. Every line with its official page: release/CHECKLIST.md`);
  const step = next && stepOf(next.id);
  if (next) ctx.say(`Next: ${next.do ?? `rbx ship ${next.id}`}${next.state === "ask" && step.ask ? `   ask the person: "${step.ask}"` : ""}`);
  await ctx.report("ship", { ok: open === 0, rows: rows.map((row) => ({ name: row.id, state: { done: "ok", open: "bad", ask: "look", look: "look", later: "look" }[row.state], say: `${row.title}: ${row.say}`, do: row.do ?? `rbx ship ${row.id}`, link: row.link })) });
  ctx.answer({ ok: true, ready: open === 0, rows, next: next ? { id: next.id, do: next.do ?? `rbx ship ${next.id}`, ask: step.ask || undefined } : null, file: "release/CHECKLIST.md" });
}

// One step: what it is, how it is done, where that stands. --done, --no and --later write the answer of the person down.
async function oneStep(ctx, id, options) {
  const step = stepOf(id), rules = openRules(ctx.kit.root), { project } = ctx;
  if (options.done !== undefined || options.no !== undefined || options.later !== undefined || options.forget) {
    if (options.forget) writeAnswer(project, id, null), ctx.say(`The answer to "${step.title}" is forgotten.`);
    else {
      const state = options.done !== undefined ? "done" : options.no !== undefined ? "no" : "later", note = String(options.done ?? options.no ?? options.later ?? "").trim(), extra = ["rating", "safety"].includes(id) ? { found: found((await collect(ctx, { roblox: false }))[id]) } : {};
      writeAnswer(project, id, { state, note, ...extra });
      ctx.say(`Written down: ${step.title}: ${state === "no" ? "not yet" : state}${note ? ` (${note})` : ""}.`);
    }
    const rows = readSteps(ctx, await collect(ctx, { roblox: false })), row = rows.find((one) => one.id === id), next = nextStep(rows);
    if (row.state !== "done" && options.done !== undefined) ctx.say(`The kit still sees: ${row.say}. What it can read itself counts more than an answer.`);
    if (next) ctx.say(`Next: ${next.do ?? `rbx ship ${next.id}`}`);
    ctx.answer({ ok: true, id, row, next: next?.id ?? null });
    return 0;
  }
  if (id === "rating" || id === "safety") return signs(ctx, id);
  const row = readSteps(ctx, await collect(ctx)).find((one) => one.id === id);
  ctx.say(`${step.title}: ${WORD[row.state]}. ${row.say}`);
  if (row.do) ctx.say(`Do: ${row.do}`);
  step.how.forEach((line, i) => ctx.say(`${i + 1}. ${line}`));
  for (const fact of step.rules) ctx.say(`- ${rules.cite(fact)}`);
  if (step.more) ctx.say(`More: ${step.more}`);
  if (row.state !== "done" && step.ask) ctx.say(`Ask the person: "${step.ask}"   Then: rbx ship ${id} --done   (or --no "why", --later)`);
  ctx.answer({ ok: true, ...row, how: step.how, ask: step.ask || undefined, facts: step.rules.map((fact) => ({ id: fact, ...rules.get(fact) })) });
  return 0;
}

// The two lists of questions, each with the places in the files that speak for a yes.
async function signs(ctx, id) {
  const state = await collect(ctx, { roblox: false }), { store, rules } = state, rating = id === "rating", list = rating ? store.questions.list : store.safety.list, map = state[id], hits = list.filter((one) => map.get(one.id).length > 0);
  const show = (one, say) => { say(`${one.id}: ${one.ask}`); for (const hit of map.get(one.id).slice(0, 4)) say(`    ${hit.file}:${hit.line}  ${hit.text}`); say(`    ${one.note ?? one.do}`); };
  if (rating) {
    ctx.say(`The first question, and for the first release the only one: "${store.questions.first.ask}"`);
    const adult = hits.filter((one) => ["blood", "language", "substances", "violence"].includes(one.id));
    ctx.say(adult.length ? `Look at these before the answer: ${listed(adult.map((one) => one.id))}. ${store.questions.first.yes}` : "No word in the files speaks for a yes. The person who knows the game answers it.");
    ctx.say(`${rules.say("release.one-question")} ${rules.say("release.first-audience")}`);
    ctx.say();
    ctx.say("The whole questionnaire comes later, for players below 16 and for all regions. Topics for which words stand in the files:");
  } else ctx.say("Ten questions before every release. Places in the files that belong to them:");
  if (hits.length === 0) ctx.say("  none");
  for (const one of hits) show(one, (line) => ctx.say(`  ${line}`));
  const rest = list.filter((one) => !hits.includes(one));
  if (rest.length) ctx.say(`No word found for: ${rest.map((one) => one.id).join(", ")}. That is no proof: pictures, sounds and names with another word are not found.`);
  if (rating) {
    const lines = [`# The questionnaire about content: ${ctx.project.config.title ?? ctx.project.config.name}`, "", "Prepared by the assistant, answered by the person. Every answer describes the strongest thing a player can meet, not the usual one.", `Page: ${store.sources.ratings}`, "", `## First question`, "", store.questions.first.ask, "", `Prepared answer: ${adultAnswer(hits)}`, "", "## All questions"];
    for (const one of list) { const places = map.get(one.id); lines.push("", `### ${one.id}`, "", one.ask, "", `${places.length ? `In the files: ${places.map((hit) => `\`${hit.file}:${hit.line}\``).join(", ")}` : "In the files: no word found."}`, "", one.note); }
    writeWhole(ctx.project.path("release", "questionnaire.md"), lines.join("\n") + "\n");
    ctx.say("All questions with the places: release/questionnaire.md");
  }
  ctx.say(rating ? "The person answers in the form of Roblox, then: rbx ship rating --done" : "Go through all ten with the person, repair, then: rbx ship safety --done");
  ctx.answer({ ok: true, id, found: hits.map((one) => ({ id: one.id, ask: one.ask, places: map.get(one.id), note: one.note ?? one.do })), without: rest.map((one) => one.id) });
  return 0;
}
const adultAnswer = (hits) => (hits.some((one) => ["blood", "language", "substances"].includes(one.id)) ? "open. Look at the places below first." : "No, if the game shows nothing the kit could not see.");

async function storePage(ctx, options) {
  const { project } = ctx, store = storeData(ctx.kit.root), rules = openRules(ctx.kit.root), live = gameOf(project, "live"), key = findKey(ctx), cloud = key && live ? openCloud(ctx, key) : null;
  let mine = readPage(project), remote = null, made = false;
  if (cloud) { try { remote = await remotePage(cloud, live); } catch (error) { if (!error.cloud) throw error; ctx.say(`The page on Roblox could not be read: ${error.message}`); } }
  if (!mine) {
    mine = draftPage(ctx, store), made = true;
    if (remote?.text) Object.assign(mine, { name: remote.name, text: remote.text, players: remote.players ?? mine.players, devices: remote.devices.length ? remote.devices : mine.devices, privateServers: remote.privateServers });
    savePage(project, mine);
    ctx.say(`A first version was written${remote?.text ? " from what stands on Roblox" : ""}: release/page.json. "(open)" marks what is missing.`);
  }
  const rows = checkPage(ctx, mine, { store, rules }), bad = rows.filter((row) => row.state === "bad");
  ctx.table(rows.map((row) => [row.state, row.name, `${row.say}${row.do ? ` ${row.do}` : ""}`]));
  const away = remote ? differences(mine, remote) : null;
  if (options.send) {
    if (bad.length) ctx.fail(`The page has ${plural(bad.length, "fault")}. Nothing was sent.`, "Repair release/page.json, then again.");
    if (!live) ctx.fail(`This project does not know ${KINDS.live} on Roblox yet.`, 'rbx cloud game NUMBER --live. Without a key the person copies the texts: Creator Hub > the game > Publish settings > Game details.');
    needKey(ctx, ["page"]);
    if (!away) ctx.fail("The page on Roblox could not be read, so nobody knows what would change.", "rbx cloud shows whether the key works.");
    if (away.length === 0) { ctx.say("The page on Roblox is the same already."); ctx.answer({ ok: true, same: true }); return 0; }
    const short = (value) => { const text = Array.isArray(value) ? value.join(", ") : value === null || value === "" ? "nothing" : String(value).replace(/\s+/g, " "); return text.length > 90 ? `${text.slice(0, 87)}...` : text; };
    const plan = away.map((one) => `${one.field}: ${short(one.there)}  ->  ${short(one.here)}`);
    if (away.some((one) => one.field === "name") && remote.open) plan.push(rules.say("page.name-steady"));
    if (away.some((one) => one.field === "privateServers") && remote.privateServers !== null) plan.push(rules.say("money.private-server-price"));
    if (!hasYes(ctx, { given: options.yes, word: wordFor("page", live, away), command: "rbx ship page --send", ask: `"Shall the page of ${remote.name || "the game"} change like this?"`, plan })) return WAITS;
    await sendPage(cloud, live, mine, away);
    const left = differences(mine, await remotePage(cloud, live)); // read back: an accepted order is not yet a changed page
    if (left.length) { ctx.say(`Roblox accepted the order, but ${listed(left.map((one) => one.field))} did not change. Look into Creator Hub.`); ctx.answer({ ok: false, left }); return 1; }
    ctx.say(`Changed: ${listed(away.map((one) => one.field))}. Genre and pictures are set elsewhere: rbx ship`);
    ctx.answer({ ok: true, changed: away.map((one) => one.field) });
    return 0;
  }
  if (away) ctx.say(away.length ? `Different on Roblox: ${listed(away.map((one) => one.field))}. rbx ship page --send changes that after a yes.` : "Roblox shows the same.");
  else ctx.say("Without a key the person copies the texts: Studio, File > Publish shows the fields, or Creator Hub > the game > Publish settings > Game details.");
  ctx.say(made ? "Now write the open lines with the person, in his own words, and run this again." : `Read it to the person: ${bad.length ? "something has to be repaired first" : "is every sentence true?"}`);
  ctx.answer({ ok: bad.length === 0, rows, page: mine, file: pageFile(project), different: away?.map((one) => one.field) ?? null });
  return bad.length ? 1 : 0;
}

function film(ctx) {
  const store = storeData(ctx.kit.root), rules = openRules(ctx.kit.root), { film: list } = store;
  const lines = [`# A film of ${list.seconds} seconds: ${ctx.project.config.title ?? ctx.project.config.name}`, "", list.about, "", ...list.shots.map((shot) => `- Second ${shot.from} to ${shot.to}: ${shot.say}`), "", "Never in the film:", "", ...list.never.map((one) => `- ${one}`), "", `Page: ${store.sources.pictures}`];
  writeWhole(ctx.project.path("release", "film.md"), lines.join("\n") + "\n");
  for (const line of lines.filter(Boolean)) ctx.say(line.replace(/^#+ /, ""));
  for (const id of ["page.video-month", "page.video-no-voice", "page.video-no-claims"]) ctx.say(rules.say(id));
  ctx.say("The list lies in release/film.md. Afterwards: rbx ship film --done");
  ctx.answer({ ok: true, shots: list.shots, never: list.never, file: "release/film.md" });
}

// The facts of the kit about one word, with page and day. Works without internet.
function facts(ctx, word) {
  const rules = openRules(ctx.kit.root), low = word.toLowerCase(), hits = Object.entries(rules.file.rules).filter(([id, rule]) => id.startsWith(low) || id.split(".").includes(low) || rule.say.toLowerCase().includes(low));
  if (!hits.length) ctx.fail(`The kit has no fact with the word "${word}".`, `Groups: ${[...new Set(Object.keys(rules.file.rules).map((id) => id.split(".")[0]))].join(", ")}.`);
  for (const [id] of hits) ctx.say(`${id}: ${rules.cite(id)}`);
  for (const line of rules.file.open) if (line.toLowerCase().includes(low)) ctx.say(`Open question: ${line}`);
  ctx.answer({ ok: true, facts: Object.fromEntries(hits) });
  return 0;
}

async function again(ctx) {
  ctx.say("Reading the official pages again, one after the other. This takes about a minute.");
  const end = await readAgain(ctx);
  for (const row of end.rows.filter((one) => one.state !== "ok")) ctx.say(`  ${row.state === "changed" ? "CHANGED" : "not read"}  ${row.id}: ${row.say} ${row.link}`);
  ctx.say(`${end.same} facts still stand on their page, ${end.changed} do not stand there any more, ${end.missing} pages did not answer, ${end.byHand} only a person may read in a browser.`);
  if (end.changed) ctx.say("Read those pages before you rely on the facts. The sentence may only have new words, or the rule is a new one.");
  ctx.answer({ ok: end.changed === 0, ...end });
  return end.changed === 0 ? 0 : 1;
}

export default {
  name: "ship",
  summary: "everything between a finished game and its players: account, page, pictures, questions, release",
  help: `rbx ship                     the list: what is done, what is in the way, the one next step (also in release/CHECKLIST.md, with the official pages)
rbx ship STEP                one step in detail: how it is done, which button, which rule. Steps: ${STEPS.map((step) => step.id).join(", ")}
rbx ship STEP --done ["note"]   the person has done it      --no ["why"]   not yet      --later      --forget
rbx ship page                name, text, genre, players, devices: writes a first version into release/page.json and checks it
rbx ship page --send         puts it on Roblox (asks first, needs a key)
rbx ship pictures            icon and four thumbnails from the game itself, with a sheet that shows them small and in grey
      --only icon,place      only these      --quick   a sketch      --from FILE.png --as place   takes a picture from Studio
rbx ship pictures --send     uploads them and sets icon and pictures (asks first, needs a key)
rbx ship rating              the questions about content, prepared from the files
rbx ship safety              ten questions that keep a game from being removed
rbx ship film                the list of shots for a film of 20 seconds
rbx ship rules vietnam       the facts of the kit about a word, each with its page, the day it was read and how sure it is
rbx ship rules               reads the official pages again and names every fact of the kit that no longer stands there
The kit never opens a game to the public and never spends Robux.`,
  run: (args, ctx) => keepingProof(ctx, async () => {
    // --done, --no and --later may stand alone or carry a note.
    const list = args.map((one, i) => (["--done", "--no", "--later"].includes(one) && (args[i + 1] === undefined || args[i + 1].startsWith("--")) ? `${one}=` : one));
    const options = ctx.options(list, { flags: ["send", "forget", "quick", "fresh"], values: ["done", "no", "later", "yes", "from", "as"], many: ["only"] }), [part, ...rest] = options.rest;
    if (part === "rules") return rest.length ? facts(ctx, rest.join(" ")) : again(ctx);
    if (rest.length) ctx.fail(`rbx ship does not know what to do with "${rest[0]}".`, "rbx ship --help");
    void ctx.project; // stops here with a clear sentence outside of a project
    if (!part) return overview(ctx);
    const id = stepOf(part) ? part : nearest(part, STEPS.map((step) => step.id));
    if (!id) ctx.fail(`rbx ship has no step "${part}".`, `Steps: ${STEPS.map((step) => step.id).join(", ")}, and rules.`);
    const answers = options.done !== undefined || options.no !== undefined || options.later !== undefined || options.forget;
    if (!answers && id === "page") return storePage(ctx, options);
    if (!answers && id === "pictures") return (await import("../lib/cloud/pictures-command.mjs")).pictures(ctx, options);
    if (!answers && id === "film") return film(ctx);
    return oneStep(ctx, id, options);
  }),
};
