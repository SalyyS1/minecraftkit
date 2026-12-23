import { existsSync } from "node:fs";
import { join } from "node:path";
import { openIn } from "../lib/cards/judge.mjs";
import { ALWAYS, FIELDS, HEART, KINDS, QUESTIONS, RULE, empty, list, numbersOf, readCards, setsOf, tablesOf } from "../lib/cards/read.mjs";
import { releaseOf, wholeOf } from "../lib/cards/whole.mjs";
import { rowText } from "../lib/core/explain.mjs";
import { writeJson } from "../lib/core/files.mjs";
import { readKinds, understand } from "../lib/core/understand.mjs";
import { nearest, plural } from "../lib/core/words.mjs";

const PARTS = ["list", "show", "new", "close", "release", "rule"];
const IN_OPEN = ["stand-in", "card-nowhere"]; // said card by card already
const EYES = "It counts and compares. Whether a reason is good, eyes must say.";
// What an ability of the game is made of; references/factory.md shows a filled one.
const ABILITY = { button: "", time: {}, shape: {}, does: [], cost: [], show: { tell: {}, land: {}, fail: "" }, card: "", first: "" };
const ASK = {
  ability: { time: "How long: hold, tell (the sign before), active, rest, again? In seconds.", shape: "Whom does it reach? { \"kind\": \"ring\", \"reach\": 9 }, or cone, line, target.", does: "To whom does what happen? [{ \"to\": \"foes in the ring\", \"what\": \"stun\", \"seconds\": 1.2 }]", cost: "What is worse afterwards, so that everybody sees it?", show: "Sound and effect of the kit for tell and land; fail: what does one see when it does not work, a sentence or { \"sound\": \"deny\" }.", button: "At most 8 letters; leave it empty when no player presses it.", card: "At most 24 words. Numbers as {cost.0.seconds}.", first: "At most 8 words, the first time." },
  screen: { words: "Which words stand on it?", states: "What does it show when there is nothing, too little, too much?" },
  sound: { play: "Which sound of the kit? rbx sounds WORD" },
};

const line = (card, mark = " ") => `${mark} ${card.name || card.id}: without ${card.kind === "person" ? "them" : "it"} ${String(card.without ?? "").trim() || "(open)"}`;

function print(ctx, findings) {
  for (const state of ["bad", "look"]) for (const row of findings.filter((one) => one.state === state)) ctx.table([[state, rowText(row)]]);
}

function overview(ctx) {
  const { game, findings, world } = wholeOf(ctx.project, ctx.kit.root), sets = setsOf(game.cards), bad = findings.filter((row) => row.state === "bad").length;
  if (!game.there) { ctx.say("This game has no cards yet."); ctx.say("Begin with the rule: rbx cards new heart"); ctx.answer({ ok: true, cards: 0, rows: [] }); return 0; }
  print(ctx, findings);
  for (const set of sets) { const open = openIn(game, set, world), many = game.cards.filter((card) => card.set === set).length, left = new Set(open.map((row) => row.id)).size; ctx.say(`Set "${set}": ${plural(many, "card")}, ${left ? `${left} not finished` : "finished"}.`); }
  if (!world && game.cards.length) ctx.say("The place was not looked at: it is not made, or older than the files. rbx make first.");
  ctx.say(`${plural(game.cards.length, "card")}: ${bad} to repair, ${findings.length - bad} to look at. ${EYES}`);
  ctx.answer({ ok: bad === 0, cards: game.cards.length, sets, rows: findings, place: Boolean(world) });
  return bad ? 1 : 0;
}

function tell(ctx) { // the game as the person hears it
  const { heart, cards } = readCards(ctx.project.root, ctx.kit.root), sets = setsOf(cards);
  if (!heart && !cards.length) ctx.fail("This game has no cards yet.", "Begin with the rule: rbx cards new heart");
  if (heart?.do) ctx.say(heart.do);
  if (heart?.rule?.cannot) ctx.say(`The rule: ${heart.rule.cannot}`);
  for (const set of [...sets, ...(cards.some((card) => empty(card.set)) ? [undefined] : [])]) { ctx.say(`== ${set ?? "no set"}`); for (const card of cards.filter((one) => (empty(one.set) ? undefined : one.set) === set)) ctx.say(line(card, empty(card.make) ? "x" : " ")); }
  if (cards.length) ctx.say("x = finished. Ask the person: which one do you love, which one goes?");
  ctx.answer({ ok: true, do: heart?.do ?? null, rule: heart?.rule ?? null, sets: sets.map((set) => ({ set, cards: cards.filter((card) => card.set === set).map(({ id, kind, name, without, make }) => ({ id, kind, name, without, finished: empty(make) })) })) });
  return 0;
}

function find(ctx, cards, id) {
  const wanted = String(id ?? "").toLowerCase(), card = cards.find((one) => one.id === wanted || String(one.name).toLowerCase() === wanted);
  if (card) return card;
  const near = nearest(wanted, cards.map((one) => one.id));
  return ctx.fail(id ? `There is no card "${id}".` : "Which card?", `${near ? `Did you mean ${near}? ` : ""}rbx cards list shows all.`);
}

function show(ctx, id) {
  const { heart, cards } = readCards(ctx.project.root, ctx.kit.root);
  if (id === "heart") { ctx.say(JSON.stringify(heart, null, 1)); ctx.answer({ ok: Boolean(heart), heart }); return 0; }
  const card = find(ctx, cards, id), users = cards.filter((one) => list(one.needs).includes(card.id)), falls = users.filter((one) => list(one.needs).every((need) => need === card.id));
  ctx.say(`${card.name} (${card.kind}, set "${card.set}")   ${card.file}`);
  ctx.say(line(card));
  ctx.say(`One sees: ${card.see}`);
  if (card.wants) ctx.say(`Wants: ${card.wants}`);
  for (const [when, words] of Object.entries(card.lines ?? {})) ctx.say(`  ${when}: "${[words].flat().join('" / "')}"`);
  ctx.say(`Needs: ${list(card.needs).join(", ")}. Needed by: ${users.map((one) => one.id).join(", ") || "nothing"}.${falls.length ? ` Goes with it: ${falls.map((one) => one.id).join(", ")}.` : ""}`);
  for (const [name, table] of Object.entries(tablesOf(card))) ctx.say(`${name}: ${JSON.stringify(table)}`);
  for (const [path, why] of Object.entries(card.tried ?? {})) ctx.say(`Tried: ${path}: ${why}`);
  ctx.say(empty(card.make) ? "Finished." : `Still to make: ${list(card.make).join("; ")}.`);
  ctx.answer({ ok: true, card, neededBy: users.map((one) => one.id), falls: falls.map((one) => one.id) });
  return 0;
}

function fresh(ctx, [kind, id, ...more], { set, as }) {
  const { root } = ctx.project, game = readCards(root, ctx.kit.root);
  if (kind === "heart") {
    const path = join(root, "cards", "heart.json");
    if (existsSync(path)) ctx.fail("The heart is there already: cards/heart.json. Nothing was changed.", "Change it there. After the action was played, only the person changes it.");
    writeJson(path, { rule: Object.fromEntries(Object.keys(RULE).map((name) => [name, ""])), ...Object.fromEntries(Object.keys(HEART).map((name) => [name, ""])) });
    ctx.say("cards/heart.json is there. The rule first, everything else so that one can see it:");
    for (const [name, ask] of Object.entries(RULE)) ctx.say(`  rule.${name}: ${ask}${game.kind ? ` For this kind: ${game.kind.rule[name]}` : ""}`);
    for (const [name, ask] of Object.entries(HEART)) ctx.say(`  ${name}: ${ask}`);
    // A wish of two kinds ("milk tea" and "ghosts") has its best rules where the two meet.
    const data = readKinds(ctx.kit.root), heard = game.wish ? understand(game.wish, data, { asNew: true }) : {}, other = data.kinds.find((one) => [heard.kind, heard.also].includes(one.id) && one.id !== game.kind?.id);
    if (other) ctx.say(`The wish is also ${other.title}, and the best rules lie where both meet: ${other.rule.cannot}`);
    if (game.kind) ctx.say(`To feel the action on a grey page it needs: ${game.kind.felt}.`);
    ctx.say("Strike the first three answers that come to mind: everybody has those.");
    ctx.answer({ ok: true, file: "cards/heart.json", rule: game.kind?.rule ?? RULE, felt: game.kind?.felt ?? null });
    return 0;
  }
  const kinds = Object.keys(KINDS);
  if (game.foes[kind]) return fresh(ctx, ["foe", id, ...more], { set, as: kind }); // "new guest ghost" is a foe that comes, wants something and leaves
  if (!KINDS[kind]) { const near = nearest(kind ?? "", kinds); ctx.fail(kind ? `There is no kind of card "${kind}".` : "Which kind of card?", `${near ? `Did you mean ${near}? ` : ""}Kinds: heart, ${kinds.join(", ")}.`); }
  if (!id || more.length || !/^[a-z][a-z0-9]*(-[a-z0-9]+)*$/.test(id)) ctx.fail(id ? `"${[id, ...more].join(" ")}" cannot be used as a name in code.` : "The card needs a name.", `Small letters, digits and "-", for example: rbx cards new ${kind} ${kind === "person" ? "bram" : "nail-tower"}`);
  if (ALWAYS.has(id) || id === "heart") ctx.fail(`"${id}" is a word the cards use themselves.`, "Take another name.");
  const other = game.cards.find((card) => card.id === id);
  if (other) ctx.fail(`There is a card "${id}" already: ${other.file}. Nothing was changed.`, "Every name once.");
  const type = as ?? game.kind?.foe, opponent = game.foes[type];
  if (kind === "foe" && !opponent) ctx.fail(as ? `There is no opponent "${as}".` : `A game of this kind has no usual opponent.`, `Say what it is: rbx cards new foe ${id} --as ${Object.keys(game.foes).join(", --as ")}.`);
  const sets = setsOf(game.cards), name = id.split("-").map((word) => word[0].toUpperCase() + word.slice(1)).join(" "), { folder, table } = KINDS[kind];
  const card = { name, set: set ?? (sets.length === 1 ? sets[0] : sets.length ? "" : "first set"), without: "", see: "", needs: [], make: ["everything"] }, asks = {};
  if (kind === "person") Object.assign(card, { wants: "", lines: {} });
  if (kind === "foe") card.foe = { ...(type === game.kind?.foe ? {} : { as: type }), ...Object.fromEntries(Object.entries(opponent.fields).map(([field, one]) => [field, one.cards ? [] : one.words ? "" : null])) }, Object.assign(asks, Object.fromEntries(Object.entries(opponent.fields).map(([field, one]) => [field, one.ask])));
  if (kind === "ability") card.ability = structuredClone(ABILITY);
  if (kind === "screen") card.screen = { words: [], states: {} };
  if (kind === "sound") card.sound = { play: "" };
  Object.assign(asks, ASK[kind]);
  const file = `cards/${folder}/${id}.json`;
  writeJson(join(root, file), card);
  ctx.say(`${file} is there. What cannot be answered is not made:`);
  for (const field of [...FIELDS.slice(card.set ? 2 : 1), ...(kind === "person" ? ["wants", "lines"] : [])]) ctx.say(`  ${field}: ${QUESTIONS[field]}`);
  if (table) { ctx.say(`The table "${table}" goes into the game${opponent && kind === "foe" ? `. This one ${opponent.say}` : ""}:`); for (const [field, ask] of Object.entries(asks)) ctx.say(`  ${field}: ${ask}`); }
  if (kind === "thing") ctx.say("When the game needs numbers of it, they stand in a table with a name of its own: \"tower\": { \"reach\": 22 }.");
  ctx.answer({ ok: true, file, card, asks: { ...QUESTIONS, ...asks } });
  return 0;
}

function close(ctx, name) {
  const { game, findings, world } = wholeOf(ctx.project, ctx.kit.root), sets = setsOf(game.cards), set = sets.find((one) => one.toLowerCase() === String(name ?? "").toLowerCase());
  if (!set) { const near = nearest(name ?? "", sets); ctx.fail(name ? `There is no set "${name}".` : "Which set?", sets.length ? `${near ? `Did you mean "${near}"? ` : ""}There are: ${sets.join(", ")}.` : "There are no cards yet."); }
  const files = new Set(game.cards.filter((card) => card.set === set).map((card) => card.file)), bad = findings.filter((row) => row.state === "bad" && (files.has(row.file) || !/^cards\/\w+\/./.test(row.file ?? ""))), open = openIn(game, set, world);
  print(ctx, bad.filter((row) => !IN_OPEN.includes(row.rule)));
  ctx.table(open.map((row) => [row.id, row.say]));
  const ok = !bad.length && !open.length && Boolean(world);
  if (!world) ctx.say("The place is not made, or older than the files, so nobody knows whether everything stands in it: rbx make first.");
  ctx.say(ok ? `The set "${set}" is finished: ${plural(files.size, "card")}, no stand-in, everything is in the game. Show one picture and ask: what is the ugliest thing?` : `The set "${set}" stays open.`);
  ctx.answer({ ok, set, open, rows: bad, place: Boolean(world) });
  return ok ? 0 : 1;
}

function release(ctx) {
  const { ok, there, bad, open, missing, world } = releaseOf(ctx.project, ctx.kit.root);
  if (!there) { ctx.say("This game has no cards, so they keep nothing back."); ctx.answer({ ok, cards: 0, rows: [] }); return 0; }
  print(ctx, bad);
  ctx.table(open.map((row) => [row.set, row.id, row.say]));
  for (const { say } of missing) ctx.say(say);
  if (!world) ctx.say("The place is not made, or older than the files: rbx make first.");
  ctx.say(ok ? "The cards keep nothing back. The release itself: rbx ship" : "Not yet: a release waits for what is named above.");
  ctx.answer({ ok, rows: bad, open, missing: missing.map((one) => one.station), place: world });
  return ok ? 0 : 1;
}

// Is the rule needed? Two numbers: how far does somebody come who keeps it, how far somebody who ignores it.
async function rule(ctx, { keeps, ignores, of }) {
  const { root } = ctx.project, game = readCards(root, ctx.kit.root), file = join(root, "tests", "rule.luau");
  if (empty(game.heart?.rule?.cannot)) ctx.fail("There is no rule yet that one could ignore.", "Fill \"rule\" in cards/heart.json: rbx cards new heart");
  let tried = { of: of ?? "steps", keeps: Number(keeps), ignores: Number(ignores) };
  if (keeps === undefined && ignores === undefined) {
    if (!existsSync(file)) ctx.fail("Nobody has tried it yet.", "Let one test player keep the rule and one ignore it, on the grey page or with a sum in tests/rule.luau, then: rbx cards rule --keeps 8 --ignores 3 --of lamps");
    const end = await ctx.run(await ctx.tools.get("lune"), ["run", "tests/rule"], { cwd: root, timeout: 60_000 }), last = /keeps ([\d.]+)(?: (\w+))?, ignores ([\d.]+)/.exec(end.out.trim().split(/\r?\n/).at(-1) ?? "");
    if (end.code !== 0 || !last) ctx.fail(end.code !== 0 ? `tests/rule.luau stops: ${(end.err || end.out).trim().split("\n")[0]}` : "tests/rule.luau does not say how far the two came.", "Its last line has to be: rule: keeps 8 lamps, ignores 3");
    tried = { of: last[2] ?? "steps", keeps: Number(last[1]), ignores: Number(last[3]) };
  }
  if (!(tried.keeps > 0) || !(tried.ignores >= 0)) ctx.fail("Two numbers are needed: how far one comes who keeps the rule, and how far one who ignores it.", "For example: rbx cards rule --keeps 8 --ignores 3 --of lamps");
  writeJson(join(root, "cards", "heart.json"), { ...game.heart, needed: { ...tried, numbers: numbersOf(game.cards) } });
  const row = wholeOf(ctx.project, ctx.kit.root).findings.find((one) => one.rule === "rule-not-needed");
  ctx.say(row ? rowText(row) : `The rule is needed: whoever keeps it gets to ${tried.keeps} ${tried.of}, whoever ignores it to ${tried.ignores}. Try it again when numbers have changed.`);
  ctx.answer({ ok: !row, ...tried });
  return row ? 1 : 0;
}

export default {
  name: "cards",
  summary: "the heart of the game and one short card for each thing: what for, what is missing, what is finished",
  help: `rbx cards                      reads all cards against one another and against the place: what to repair, which sets are finished
rbx cards list                 the game in one line for each card, as the person hears it
rbx cards show ID              one card in words: what needs it, what goes with it when it is dropped
rbx cards new heart            the heart: the rule first, with the questions for this kind of game
rbx cards new KIND ID          an empty card with its questions. Kinds: ${Object.keys(KINDS).join(", ")}
      --set "second road"      the set it belongs to      --as hunter      which kind of opponent a foe is; rbx cards new guest ID says both at once
rbx cards rule                 is the rule needed? runs tests/rule.luau, whose last line says: rule: keeps 8 lamps, ignores 3
      --keeps 8 --ignores 3 --of lamps      or two numbers that were played
rbx cards close SET            may this set be called finished?
rbx cards release              as before a release: no stand-in, nothing without a card, played by somebody beside you
The cards lie in cards/, one file each. rbx make writes what the game reads into Shared/Config/Cards.luau.`,
  async run(args, ctx) {
    const options = ctx.options(args, { values: ["set", "as", "keeps", "ignores", "of"] }), [part, ...rest] = options.rest;
    void ctx.project; // stops here with a clear sentence outside of a project
    if (part && !PARTS.includes(part)) { const near = nearest(part, PARTS); ctx.fail(`rbx cards does not know "${part}".`, `${near ? `Did you mean rbx cards ${near}? ` : ""}Parts: ${PARTS.join(", ")}.`); }
    if (part === "new") return fresh(ctx, rest, options);
    if (part === "show") return show(ctx, rest.join(" "));
    if (part === "close") return close(ctx, rest.join(" "));
    if (rest.length) ctx.fail(`rbx cards ${part} takes nothing more ("${rest[0]}").`, "rbx cards --help shows how it is used.");
    return part === "list" ? tell(ctx) : part === "release" ? release(ctx) : part === "rule" ? rule(ctx, options) : overview(ctx);
  },
};
