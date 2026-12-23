// rbx play --step: the door for a mind of its own. One call is one act; the answer is what the player sees now, in words.
// Nothing stays open between two calls: the list of acts is kept, played again from the start and one act longer. The same list gives
// the same visit, so the game waits while somebody thinks. The verbs and the moment are those of the test player of MCKit.
//	rbx play --step new --player tim      rbx play --step walk 3      rbx play --step press "Buy" --expect "I get the boots"
import { existsSync, mkdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { hash, readJson } from "../core/files.mjs";
import { findEngine, job, runJobs } from "./engine.mjs";
import { errorRows, findRows } from "./judge.mjs";
import { makeReady } from "./ready.mjs";
import { players } from "./run.mjs";

const EXPECT = ["use", "hit", "press", "say"]; // the pair "expected, happened" is what shows a confusing design
const LONGEST = 900; // seconds of game time in one visit

export const HELP = `rbx play --step new                 a new visit; --player tim takes a character of data/players.json, --seed 2 other dice
rbx play --step                     what the player sees now
rbx play --step ACT                 one act, then what he sees:
  walk 3 | walk forward 10 | walk right 30 8 | walk guide | walk "the shop"     a thing by its number, steps, degrees and steps, the mark, a remembered place
  turn left 60 | turn 3 | turn up   look somewhere          use 3 | use          press what the sign offers, or touch the thing
  press "Buy"                       a button by its words   close               closes the window
  hit 3   write "words"   say "words"   key jump   wait 3   remember "the shop"   stroll 20      the last one walks about by itself
rbx play --step undo                takes the last act back     list    all acts so far     leave "why"    ends the visit and writes it down
  --expect "..."                    what you expect; needed for ${EXPECT.join(", ")}
  --picture                         also draws what he sees (needs r-object and about 20 seconds)

The player sees no coordinates, no names of files and no errors. Whoever plays should not know the code: start it in a folder and a
session of its own and give it only this help. The same acts always give the same visit.`;

const number = (word) => (word !== undefined && /^\d+(\.\d+)?$/.test(word) ? Number(word) : undefined);

// "walk right 30 8" -> { verb: "walk", args: { where: "right 30", steps: 8 } }
export function readAct([verb, ...words]) {
  const all = words.join(" "), last = number(words.at(-1));
  switch (verb) {
    case "walk": case "go":
      if (words.length === 0) return { verb: "walk", args: { where: "forward", steps: 8 } };
      if (/^(forward|ahead|back|backward|behind)$/i.test(words[0])) return { verb: "walk", args: { where: words[0].toLowerCase(), steps: number(words[1]) ?? 8 } };
      if (/^(left|right)$/i.test(words[0])) return { verb: "walk", args: { where: number(words[1]) === undefined ? words[0].toLowerCase() : `${words[0].toLowerCase()} ${words[1]}`, steps: number(words[2]) ?? 8 } };
      return { verb: "walk", args: { where: all.toLowerCase() } };
    case "turn": return { verb, args: { where: all.toLowerCase() || "right" } };
    case "use": return { verb, args: words.length ? { thing: all } : {} };
    case "hit": return { verb, args: { thing: words[0], seconds: number(words[1]) } };
    case "press": case "write": case "say": return { verb, args: { words: all } };
    case "close": return { verb: "close", args: {} };
    case "key": return { verb, args: { name: words[0] ?? "jump", seconds: number(words[1]) } };
    case "wait": case "stroll": return { verb, args: { seconds: last ?? (verb === "wait" ? 2 : 20) } };
    case "remember": return { verb, args: { name: all.toLowerCase() || "here" } };
    default: return null;
  }
}

const list = (items, words) => items.filter(Boolean).map(words);

// The moment in words, short enough for every step of a long visit.
export function momentWords(moment, { clock, will } = {}) {
  const lines = [];
  for (const one of moment.happened ?? []) if (one.what !== "sound" || (moment.happened.length === 1)) lines.push(`Since then: ${one.words}`);
  if (moment.covered) lines.push("The screen is covered, the game is still loading.");
  if (moment.self?.dead) lines.push("You are dead. Wait, then you start again.");
  if (moment.hud?.length) lines.push(`On the screen: ${moment.hud.join(" | ")}`);
  const button = (one) => `[${one.words}]${one.grey ? " (grey)" : ""}${one.about ? ` ${one.about}` : ""}`;
  if (moment.buttons?.length) lines.push(`Buttons: ${list(moment.buttons, button).join("  ")}`);
  if (moment.window) {
    lines.push(`A window is open: "${moment.window.title}"`);
    if (moment.window.reads.length) lines.push(`  It says: ${moment.window.reads.filter((text) => text !== moment.window.title).join(" | ")}`);
    lines.push(`  Buttons: ${moment.window.buttons.map(button).join("  ") || "none"}`);
  }
  if (moment.guide) lines.push(`Something shows a way: ${moment.guide.how}${moment.guide.words ? ` "${moment.guide.words}"` : ""}, ${moment.guide.side}, ${moment.guide.steps} steps. (walk guide)`);
  for (const one of moment.prompts ?? []) lines.push(`A sign beside you: ${one.key === "tap" ? "tap" : `key ${one.key}`}${one.hold > 0 ? ` for ${one.hold} s` : ""}: "${one.words}" (use)`);
  if (moment.around?.length) {
    lines.push("You see:");
    for (const one of moment.around) lines.push(`  ${String(one.n).padStart(2)}  ${one.words ? `${one.words} (${one.looks || one.what})` : one.looks || one.what}, ${one.side}, ${one.steps} step${one.steps === 1 ? "" : "s"}${one.height === "same" ? "" : `, ${one.height}`}${one.moves ? ", moves" : ""}`);
  } else if (!moment.window) lines.push("You see nothing special.");
  const signs = (moment.signs ?? []).slice(0, 6);
  if (signs.length) lines.push(`Signs you can read: ${signs.map((text) => `"${text}"`).join("  ")}`);
  if (moment.way) lines.push(`Free way: ${["ahead", "right", "behind", "left"].map((side) => `${side} ${moment.way[side] >= 30 ? "far" : moment.way[side]}`).join(", ")} (steps)`);
  lines.push(`You: ${moment.self.hearts} of ${moment.self.of} hearts${moment.self.hand !== "nothing" ? `, in the hand: ${moment.self.hand}` : ""}. You feel ${moment.feeling}.${clock === undefined ? "" : ` ${Math.round(clock)} seconds have passed.`}`);
  if (will !== undefined && will <= 0) lines.push('You have had enough of this game. Say why: rbx play --step leave "..."');
  return lines;
}

function open(ctx) {
  const file = ctx.project.path("out", "play", "step", "visit.json");
  return { file, visit: existsSync(file) ? readJson(file, null) : null };
}
const save = (ctx, visit) => { mkdirSync(ctx.project.path("out", "play", "step"), { recursive: true }); writeFileSync(ctx.project.path("out", "play", "step", "visit.json"), JSON.stringify(visit, null, 1) + "\n"); };

const jobOf = (ctx, visit, ground, seconds, phone = visit.character.device === "phone") =>
  job(ctx.project, { id: "steps", what: "steps", seconds, ground, phone, timeLimit: 75, context: { Character: { ...visit.character, seed: visit.seed }, Acts: visit.acts.map(({ verb, args, expect }) => ({ verb, args, expect })) } });

// Plays all acts again. The answers must be the ones of the last time; when they are not, the visit says so instead of pretending.
export async function replay(ctx, engine, visit, ground) {
  const most = Math.min(LONGEST, 60 + visit.acts.reduce((sum, one) => sum + Math.max(10, one.seconds ?? 30) + 8, 0));
  const [result] = await runJobs(ctx, engine, [jobOf(ctx, visit, ground, most)], { limit: 85, side: 1 });
  const acts = result.facts.filter((row) => row.kind === "act"), last = result.facts.find((row) => row.kind === "moment");
  if (!last) return { broken: result.broken ?? (result.failure || result.errors[0]?.text || "the visit did not get to its end"), result };
  let changed = null;
  acts.forEach((row, i) => { const old = visit.acts[i]; if (old.did !== undefined && old.did !== row.did) changed ??= i + 1; Object.assign(old, { did: row.did, changed: row.changed, stopped_by: row.stopped_by, seconds: row.seconds, clock: row.clock, will: row.will, own: row.own, ...(row.failed ? { failed: true } : {}) }); });
  visit.acts.length = Math.max(acts.length, 0);
  return { result, moment: last.moment, will: last.will, over: last.over, clock: last.clock, time: last.time, changed };
}

async function picture(ctx, engine, visit, ground, played) {
  if (!ctx.tools.find("r-object")) return { broken: "r-object is not installed (rbx doctor --fix --with r-object)" };
  const { drawMoment, recordVisit } = await import("./pictures.mjs");
  const film = await recordVisit(ctx, engine, jobOf(ctx, visit, ground, 1).args, Math.ceil(played.time + 0.2));
  if (film.broken) return film;
  const drawn = await drawMoment(ctx, film.folder, { time: Math.floor(played.time * 60) / 60, name: `step/act-${visit.acts.length}`, size: visit.character.device === "phone" ? "844x390@1" : "960x540@1" });
  rmSync(film.folder, { recursive: true, force: true });
  return drawn;
}

export async function step(args, ctx) {
  if (args.includes("--help")) { ctx.say(HELP); return 0; }
  const given = ctx.options(args, { flags: ["picture"], values: ["player", "seed", "expect"] }), [word, ...words] = given.rest, cast = players(ctx);
  const { visit: old } = open(ctx);
  let visit = old;
  if (word === "list") {
    if (!visit) ctx.fail("There is no visit yet.", "rbx play --step new begins one.");
    visit.acts.forEach((one, i) => ctx.say(`${String(i + 1).padStart(3)}  ${Math.round(one.clock ?? 0)} s  ${one.verb} ${Object.values(one.args ?? {}).filter((v) => v !== undefined && v !== null).join(" ")}${one.expect ? `  (expected: ${one.expect})` : ""}  ${one.did ?? ""}`));
    ctx.answer({ ok: true, acts: visit.acts });
    return 0;
  }
  const engine = findEngine(ctx);
  if (!engine) ctx.fail("Playing act by act needs the test engine r-engine.", "rbx doctor --fix --with r-engine downloads it after you agreed.");
  if (word === "leave") return leave(ctx, visit, words.join(" "));
  const fresh = word === "new" || !visit || visit.left;
  if (fresh) {
    const everybody = [cast.newcomer, ...cast.players, ...cast.friends], wanted = given.player ?? "newcomer";
    const character = everybody.find((one) => one.id === wanted.toLowerCase() || one.name.toLowerCase() === wanted.toLowerCase());
    if (!character) ctx.fail(`There is no player "${wanted}".`, `Players: ${everybody.map((one) => one.id).join(", ")}. They stand in data/players.json.`);
    visit = { character, seed: Number(given.seed ?? 1), acts: [], pictures: [] };
  }
  const before = visit.acts.length;
  if (word === "undo") visit.acts.pop();
  else if (word && word !== "new" && word !== "look") {
    const act = readAct([word, ...words]);
    if (!act) ctx.fail(`There is no act "${word}".`, "Acts: walk, turn, use, hit, press, close, write, say, key, wait, stroll, remember. rbx play --step --help shows them all.");
    if (EXPECT.includes(act.verb) && !given.expect) ctx.fail(`Say first what you expect: --expect "..."`, `For example: rbx play --step ${[word, ...words].map((one) => (one.includes(" ") ? `"${one}"` : one)).join(" ")} --expect "I get the boots"`);
    if (visit.over) ctx.fail("This player has had enough and does nothing more.", 'rbx play --step leave "why" ends the visit; rbx play --step new begins another one.');
    visit.acts.push({ ...act, ...(given.expect ? { expect: given.expect } : {}) });
  }
  const ready = await makeReady(ctx);
  for (const note of ready.notes) ctx.say(note);
  const sum = hash(readFileSync(ctx.project.place)), other = visit.place && visit.place !== sum;
  if (visit.moment && !fresh && !other && before === visit.acts.length && !given.picture) { // nothing new to play
    for (const line of momentWords(visit.moment, visit)) ctx.say(line);
    ctx.answer({ ok: true, acts: visit.acts.length, clock: visit.clock, will: visit.will, over: visit.over, moment: visit.moment });
    return 0;
  }
  const played = await replay(ctx, engine, visit, ready.ground);
  if (played.broken) ctx.fail(`The visit could not be played: ${played.broken}.`, "rbx play --only start shows whether the game starts at all.");
  const now = visit.acts.at(-1);
  Object.assign(visit, { place: sum, moment: played.moment, will: played.will, over: played.over, clock: played.clock });
  visit.errors = errorRows(ctx.project.root, [played.result], "mind").map(({ text: _text, ...row }) => row);
  visit.finds = findRows([{ who: visit.character.name, seed: visit.seed, finds: played.result.facts.filter((row) => row.kind === "find") }], "mind");
  let drawn = null;
  if (given.picture) {
    save(ctx, visit); // so that nothing is lost when the drawing takes too long
    drawn = await picture(ctx, engine, visit, ready.ground, played);
    if (drawn.file) visit.pictures.push({ act: visit.acts.length, file: drawn.file });
  }
  save(ctx, visit);

  if (word === "new" || (fresh && !old)) {
    ctx.say(`${visit.character.who}`);
    ctx.say(`You play on ${visit.character.device === "phone" ? "a phone" : "a computer"}. You have ${visit.character.minutes ?? 3} minutes. rbx play --step --help shows what you can do.`);
  }
  if (other && !fresh) ctx.say("The game has changed since the last act, so the visit was played again in the new one.");
  if (played.changed) ctx.say(`From act ${played.changed} on it went another way than last time.`);
  if (now && word && word !== "new" && word !== "look" && word !== "undo") ctx.say(`${now.did}${now.expect ? ` (You expected: ${now.expect})` : ""}`);
  for (const line of momentWords(played.moment, played)) ctx.say(line);
  if (drawn) ctx.say(drawn.file ? `Picture: out/play/${drawn.file}` : `No picture: ${drawn.broken}.`);
  const outcome = now ? { did: now.did, changed: now.changed, stopped_by: now.stopped_by, seconds: now.seconds, expect: now.expect } : null;
  ctx.answer({ ok: true, act: outcome, acts: visit.acts.length, clock: played.clock, will: played.will, over: played.over, moment: played.moment, ...(drawn?.file ? { picture: ctx.project.path("out", "play", drawn.file) } : {}) });
  return 0;
}

// The end of a visit: one sentence of the player, the pairs of expectation and result, and what the detectors noticed beside him.
async function leave(ctx, visit, why) {
  if (!visit) ctx.fail("There is no visit yet.", "rbx play --step new begins one.");
  if (!why) ctx.fail("Say why you leave, in one sentence.", 'For example: rbx play --step leave "I did not find anything to do after the boots"');
  visit.left = why;
  save(ctx, visit);
  const pairs = visit.acts.filter((one) => one.expect).map((one, i) => ({ act: i + 1, did: one.did, expected: one.expect, changed: one.changed }));
  const rows = [...(visit.errors ?? []), ...(visit.finds ?? [])];
  const say = `${visit.character.name} (${visit.character.title}) played ${Math.round(visit.clock ?? 0)} seconds and left: ${why}`;
  writeFileSync(ctx.project.path("out", "play", "step", "report.json"), JSON.stringify({ say, character: visit.character.id, seconds: visit.clock, will: visit.will, acts: visit.acts, pairs, rows, pictures: visit.pictures }, null, 1) + "\n");
  ctx.say(say);
  const nothing = pairs.filter((one) => !one.changed);
  if (nothing.length) { ctx.say("Expected, and nothing happened:"); for (const one of nothing) ctx.say(`  expected "${one.expected}": ${one.did}`); }
  if (rows.length) { ctx.say("Noticed beside him:"); for (const row of rows) ctx.say(`  ${row.say}${row.file ? ` [${row.file}:${row.line}]` : ""}`); }
  ctx.say("The whole visit: out/play/step/report.json. One visit is one opinion; let others play too.");
  ctx.answer({ ok: true, say, pairs, rows });
  return 0;
}
