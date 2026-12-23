// Reads the cards against one another and against the finished place. It counts and compares; whether a reason is a good one, eyes must say.
//   const findings = judge(game, { known, world })        game from read.mjs, known from knownNames(kitRoot), world from worldOf(place, units) or null
//   const open = openIn(game, "first road", world)        what keeps this set from being called finished: [{ id, say }]
//   const passed = passedStations(game, findings, world)  the stations of data/day-plan.json that are behind us
// Each rule stands in check/rules.mjs with its reason and its repair; references/checks.md explains them.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { finding } from "../check/rules.mjs";
import { listed, nearest, plural } from "../core/words.mjs";
import { groupsOf, named, wordsOf } from "./nouns.mjs";
import { ALWAYS, FIELDS, HEART, KINDS, QUESTIONS, RULE, at, empty, list, numbersOf, setsOf, speaksOfFriends, tablesOf } from "./read.mjs";

const MOST = { needs: 3, line: 14, card: 24, first: 8, button: 8 }, ALIKE = 0.72, WELL = 2 / 3; // whoever ignores the rule may come two thirds of the way
const RUN = 16, SEE = 0.4, NET = 0.1; // studs a second; seconds to recognise a sign; delay on the way
const HOLLOW = /\b(atmospher\w*|immers\w*|decorat\w*|ambien\w*|lore|filler|mysterious|mystical|ancient evil|(looks?|feels?) (nice|good|cool|better|boring|empty|dead|alive)|boring|(less|more) (fun|interesting|exciting|alive))\b/i;
const PLAIN = new Set("there would be is are was were not no nothing nobody none any without it its the a an this that game games player players world would could can cannot have has had more less make makes made just only one ones thing things missing lost gone exist exists for whom you your they them his her he she him we our to of in on at with and or but if when who what which any all every be been do does did use used see seen there here too very few".split(" "));
const count = (text) => String(text ?? "").replace(/\{[^}]+\}/g, "3").trim().split(/\s+/).filter(Boolean).length;
const weighty = (text) => String(text ?? "").toLowerCase().replace(/[^a-z ]/g, " ").split(/\s+/).filter((word) => word.length > 2 && !PLAIN.has(word));
const alike = (a, b) => { const x = new Set(weighty(a)), y = new Set(weighty(b)); return x.size > 1 && y.size > 1 ? [...x].filter((word) => y.has(word)).length / Math.min(x.size, y.size) : 0; };
const key = (name) => String(name).replace(/([a-z])([A-Z])/g, "$1 $2").toLowerCase().replace(/[^a-z0-9]+/g, " ").replace(/ \d+$/, "").trim();

// Effects, sounds and moments of the kit, by name.
export function knownNames(kitRoot) {
  const ids = (file, part) => { try { return new Set(JSON.parse(readFileSync(join(kitRoot, "data", file), "utf8"))[part].map((one) => one.id)); } catch { return null; } };
  return { effect: ids("effects.json", "effects"), sound: ids("sounds.json", "sounds"), moment: ids("feel.json", "moments") };
}

// What stands in the place and what the scripts of the game speak of.
const MEANT = ["Npc", "Shop", "Landmark", "Goal", "Door", "Prompt"];
export function worldOf(place, units = []) {
  if (!place) return null;
  const names = new Set(), meant = [], workspace = place.service("Workspace");
  for (const thing of place.things) { names.add(key(thing.name)); for (const tag of thing.tags) names.add(key(tag)); }
  for (const thing of workspace?.all() ?? []) {
    const prompt = thing.cls === "ProximityPrompt", tag = prompt ? "a prompt" : thing.tags.find((one) => MEANT.includes(one));
    if (!tag) continue;
    const own = prompt ? thing.parent : thing, calls = [];
    for (let up = own, i = 0; up && up !== workspace && up.name !== "World" && i < 4; up = up.parent, i++) calls.push(up.name, ...Object.values(up.attributes ?? {}).filter((value) => typeof value === "string"));
    meant.push({ name: own.name, tag, calls, path: own.path() });
  }
  const said = units.filter((unit) => !unit.kit && !unit.foreign && !unit.tool && !/\/Config\/Cards\.luau$/.test(unit.file)).map((unit) => unit.text).join("\n");
  return { names, meant, said };
}
const stands = (card, world) => [card.id, card.name].some((name) => world.names.has(key(name)) || ["\"", "'", "`"].some((mark) => world.said.includes(`${mark}${name}${mark}`)));
// People, things and places stand in the world; foes, abilities, screens and sounds come out of the table of the cards.
const inWorld = (card) => ["person", "thing", "place"].includes(card.kind);
const nowhere = (card, world) => Boolean(world) && inWorld(card) && empty(card.make) && !stands(card, world);

const wayOut = (shape) => (shape.kind === "line" ? shape.width ?? 0 : shape.kind === "target" ? 0 : shape.reach ?? 0); // studs to be out of it, as Shapes.way of the kit

function heartOf({ heart, cards }, words, begun, out) {
  if (!heart) return out("heart-open", { file: "cards/heart.json", say: "The cards have no heart, so nothing says what this game is about.", do: "rbx cards new heart, then answer its questions." });
  const file = "cards/heart.json", rule = Object.keys(RULE).filter((name) => empty(heart.rule?.[name]));
  for (const name of rule) out("heart-open", { file, say: `The rule has no answer yet. ${RULE[name]}`, do: "rbx games KIND asks three questions that help. Everything else waits for the rule." });
  if (rule.length) return;
  for (const name of Object.keys(HEART)) if (empty(heart[name])) out("heart-open", { file, say: `"${name}" is empty. ${HEART[name]}`, do: "Choose the answer so that one can see the rule in it." });
  const more = Object.keys(heart).filter((name) => !["rule", "needed", ...Object.keys(HEART)].includes(name));
  if (more.length) out("card-extra", { file, say: `The heart holds ${listed(more.map((one) => `"${one}"`))}, which nobody reads.` });
  const gone = cards.length && !empty(heart.do) ? [...new Set(groupsOf(heart.do).filter((group) => !named(group, words)))] : [];
  for (const group of gone) out("noun-nowhere", { file, state: begun ? "bad" : "look", say: `The sentence of the game speaks of "${group}", and no card and no thing has this name.` });
}

function fieldsOf(card, by, out) {
  const { file, id, kind } = card, { table, also } = KINDS[kind], miss = (say, todo) => out("card-empty", { file, say, do: todo });
  if (!/^[a-z][a-z0-9]*(-[a-z0-9]+)*$/.test(id)) miss(`"${id}" cannot be used as a name in code.`, "Small letters, digits and \"-\" for the file, for example nail-tower.json.");
  // A card that was just made has everything open: that is one finding, not eight.
  const gone = [...["name", "set", "without", "see"].filter((name) => typeof card[name] !== "string" || !card[name].trim()), ...(kind === "person" && empty(card.wants) ? ["wants"] : []), ...(table && empty(card[table]) ? [table] : [])];
  if (gone.length) miss(`${listed(gone.map((name) => `"${name}"`))} ${gone.length === 1 ? "is" : "are"} empty.${gone.length === 1 && QUESTIONS[gone[0]] ? ` ${QUESTIONS[gone[0]]}` : ""}`);
  if (!Array.isArray(card.make)) miss("\"make\" is missing.", "Write what is still a stand-in, or [] when nothing is.");
  if (kind === "person" && empty(card.lines) && !gone.includes("wants")) miss("This person never says anything.", "One line, or make a thing of it: whoever does not speak is one.");
  if (kind === "sound" && !empty(card.sound) && empty(card.sound.play)) miss("The table \"sound\" has no \"play\".", "The name of a sound of the kit: rbx sounds.");
  const known = [...FIELDS, ...also, "tried", "id", "kind", "file", ...(table ? [table] : [])], more = Object.keys(card).filter((name) => !known.includes(name) && (table || kind !== "thing" || typeof card[name] !== "object"));
  if (more.length) out("card-extra", { file, say: `The card holds ${listed(more.map((one) => `"${one}"`))}, which nobody reads.` });
  for (const path of Object.keys(card.tried ?? {})) if (at(card, path) === undefined) out("card-extra", { file, say: `"tried" explains ${path}, and the card has no such number.`, do: "Correct the path, or take the line out." });

  const needs = list(card.needs), wrong = (say, todo) => out("card-needs", { file, say, do: todo });
  if (needs.length === 0 && !gone.includes("without")) wrong("It needs nothing, so nobody knows why it is there.", "One to three names of cards. What follows from the rule itself needs \"rule\".");
  if (needs.length > MOST.needs) wrong(`It needs ${needs.length} other things.`, "Keep the three without which it makes no sense.");
  for (const one of needs) if (one === id) wrong("It needs itself.", "Name what has to be there first."); else if (!by.has(one) && !ALWAYS.has(one)) { const near = nearest(one, [...by.keys(), ...ALWAYS]); wrong(`It needs "${one}", which has no card.${near ? ` Did you mean ${near}?` : ""}`); }
}

function foeOf(card, { kind, foes }, by, out) {
  const table = card.foe ?? {}, type = table.as ?? kind?.foe, open = (say, todo) => out("foe-open", { file: card.file, say, do: todo });
  if (empty(table)) return;
  if (!foes[type]) return open(type ? `There is no opponent "${type}".` : `${kind ? `A game of the kind "${kind.id}" has no usual opponent` : "The kind of the game is not known"}, and the card does not say what this one is.`, `Write "as" into the table "foe": ${Object.entries(foes).map(([name, one]) => `${name} (${one.say})`).join(", ")}.`);
  const gone = Object.entries(foes[type].fields).filter(([name]) => empty(table[name]));
  if (gone.length) open(`A ${type} without ${listed(gone.map(([name]) => name))}.${gone.length < 3 ? ` ${gone.map(([, field]) => field.ask).join(" ")}` : ""}`);
  for (const [name, field] of Object.entries(foes[type].fields)) {
    if (empty(table[name])) continue;
    if (field.cards) for (const one of list(table[name])) if (!by.has(one) && !ALWAYS.has(one)) open(`"${name}" speaks of "${one}", which has no card.`, "Name a card, or make one: rbx cards new.");
  }
}

function abilityOf(card, known, out) {
  const one = card.ability, open = (say, todo) => out("ability-open", { file: card.file, say, do: todo });
  if (empty(one)) return;
  if (["time", "does", "cost"].every((name) => empty(one[name]))) return open("The table \"ability\" is not filled: time, does, cost, show.");
  if (empty(one.time)) open("It has no \"time\": hold, tell, active, rest, again, in seconds.");
  if (empty(one.does)) open("\"does\" is empty: to whom does what happen?");
  if (empty(one.cost)) open("It costs nothing.", "Best is a price one can see in the world: the thing in his hand is busy, crooked, dark. A waiting time is the last choice.");
  if (!["effect", "sound", "moment"].some((part) => one.show?.land?.[part])) open("Nothing is seen or heard at the moment it works.", "show.land needs an effect, a sound or a moment of the kit.");
  if (empty(one.show?.fail)) open("Nobody knows what one sees when it does not work.", "Fill show.fail.");
  if (["players", "both"].includes(one.against) && one.kind !== "guard") { // the same sum as AbilityCard.fair in the kit
    const least = SEE + NET + (one.blocked || !one.shape ? 0 : wayOut(one.shape) / RUN), hold = one.time?.hold, sign = (one.time?.tell ?? 0) + (hold && !hold.tap ? hold.least ?? 0 : 0);
    if (sign < least - 0.02) open(`It is shown for ${sign.toFixed(2)} seconds, but to see it and to walk out takes ${least.toFixed(2)}.`, "A longer sign, or a smaller shape.");
  }
  for (const [step, parts] of Object.entries(one.show ?? {})) for (const part of ["effect", "sound", "moment"]) {
    const name = parts?.[part];
    if (name && known[part] && !known[part].has(name) && empty(card.make)) open(`The step "${step}" of "show" asks for the ${part} "${name}", which the kit does not have.`, "Take one of rbx effects or rbx sounds, or write into \"make\" that it is missing.");
  }
}

function textsOf(card, out) {
  const { file } = card, say = (words, state, todo) => out("player-text", { file, state, say: words, do: todo });
  for (const line of Object.values(card.lines ?? {}).flat()) if (count(line) > MOST.line) say(`"${line}" has ${count(line)} words, a line at most ${MOST.line}.`, "look");
  const one = card.ability;
  if (!one || empty(one.does)) return;
  if ((one.button ?? "").length > MOST.button) say(`The button "${one.button}" is longer than ${MOST.button} letters.`, "look");
  for (const name of ["card", "first"]) {
    const text = one[name];
    if (empty(text)) { if (one.button) say(`The player finds no sentence "${name}" about it.`, "bad", `At most ${MOST[name]} words.`); continue; }
    if (count(text) > MOST[name]) say(`The sentence "${name}" has ${count(text)} words, at most ${MOST[name]}.`, "look");
    if (/\b(studs?|percent|cooldown)\b|%/i.test(text)) say(`The player reads "${/\b(studs?|percent|cooldown)\b|%/i.exec(text)[0]}".`, "bad", "Say it in things and seconds.");
    for (const [, path] of text.matchAll(/\{([^}]+)\}/g)) if (at(one, path) === undefined) say(`The sentence "${name}" speaks of {${path}}, which the table does not have.`, "bad", "Correct the path.");
    if (/\d/.test(text.replace(/\{[^}]+\}/g, ""))) say(`A number is typed into the sentence "${name}".`, "bad", "Take it from the table, for example {cost.0.seconds}, so that both always say the same.");
  }
}

// Does one card need the next one until the first is reached again? Then all of them stand on nothing.
function circles(cards, by, out) {
  const state = new Map(), told = new Set();
  const go = (card, way) => {
    if (state.get(card.id) === "done") return;
    const at = way.indexOf(card.id);
    if (at >= 0) { const ring = way.slice(at), mark = [...ring].sort().join(); if (!told.has(mark)) told.add(mark), out("card-needs", { file: card.file, say: `${ring.map((id) => by.get(id).name || id).join(" needs ")} needs ${card.name || card.id}: they only hold each other.`, do: "Needs go one way, down to the rule. Take out the one that would be there anyway." }); return; }
    for (const one of list(card.needs)) if (by.has(one) && one !== card.id) go(by.get(one), [...way, card.id]);
    state.set(card.id, "done");
  };
  for (const card of cards) go(card, []);
}

export function judge(game, { known = {}, world = null, release = false } = {}) {
  const { heart, cards, broken, shown } = game, found = [], out = (rule, more) => found.push(finding(rule, more)), begun = shown.has("action");
  for (const one of broken) out("card-unreadable", one);
  const by = new Map(), sets = setsOf(cards);
  for (const card of cards) { if (by.has(card.id)) out("card-needs", { file: card.file, say: `Two cards are called "${card.id}".`, do: "Give one of them another name." }); else by.set(card.id, card); }
  const words = wordsOf([...cards.flatMap((card) => [card.id, card.name ?? "", ...Object.entries(tablesOf(card)).flatMap(([name, table]) => (card.kind === "thing" ? [name, ...Object.keys(table)] : []))]), ...(world?.names ?? [])]);
  if (heart || !broken.some((one) => one.file === "cards/heart.json")) heartOf(game, words, begun || release, out);

  for (const card of cards) {
    fieldsOf(card, by, out);
    if (card.kind === "foe") foeOf(card, game, by, out);
    if (card.kind === "ability") abilityOf(card, known, out);
    if (card.kind === "sound" && known.sound && card.sound?.play && !known.sound.has(card.sound.play) && empty(card.make)) out("card-empty", { file: card.file, say: `The kit has no sound "${card.sound.play}".`, do: "Take one of rbx sounds, or write into \"make\" that it is missing." });
    textsOf(card, out);
    if (!empty(card.without)) {
      const own = wordsOf([card.id, card.name ?? ""]), left = weighty(card.without).filter((word) => !own.has([...wordsOf([word])][0]));
      if (HOLLOW.test(card.without)) out("says-nothing", { file: card.file, say: `Without it "${card.without}": that fits every thing in every game.` });
      else if (left.length === 0) out("says-nothing", { file: card.file, say: `Without it "${card.without}": that only says that it is gone.` });
    }
    if (HOLLOW.test(card.see ?? "")) out("says-nothing", { file: card.file, say: `"${card.see}" cannot be seen.`, do: "Say what stands there: form, posture, what is worn or broken." });
    if (nowhere(card, world)) out("card-nowhere", { file: card.file, say: `"${card.name || card.id}" is called finished, but nothing in the game has this name.` });
  }
  circles(cards, by, out);
  for (let i = 0; i < cards.length; i++) for (let j = i + 1; j < cards.length; j++) if (cards[i].kind === cards[j].kind && alike(cards[i].without, cards[j].without) >= ALIKE) out("same-loss", { file: cards[j].file, say: `Without "${cards[i].name}" and without "${cards[j].name}" the game loses the same.` });

  if (cards.length) {
    const late = begun || release ? "bad" : "look";
    if (speaksOfFriends(game.wish) && !cards.some((card) => list(card.needs).includes("friend"))) out("needs-friend", { file: "cards", state: late, say: "The wish speaks of friends, and nothing in the game needs two people." });
    if (begun || release) {
      const tables = cards.flatMap((card) => Object.values(tablesOf(card)));
      if (!cards.some((card) => card.kind === "ability")) out("no-reward", { file: "cards/abilities", say: "The first set has no card for what one does every ten seconds.", do: "rbx cards new ability ID" });
      if (!tables.some((table) => !empty(table.pays) || !empty(table.gives))) out("no-reward", { file: "cards", say: "Nothing in the first set gives the player anything." });
    }
    if (sets.length > 1 && !begun) out("too-early", { file: "cards", say: `There are ${sets.length} sets (${listed(sets)}), and nobody has said "again" to the action yet.` });
  }
  const { needed } = heart ?? {}, wanted = begun || release || sets.length > 1;
  if (heart && !needed && wanted) out("rule-untried", { file: "cards/heart.json", say: "Nobody has tried whether one also gets through without the rule." });
  if (needed) {
    const { keeps, ignores, of = "steps" } = needed;
    if (!(keeps > 0) || !(ignores >= 0)) out("rule-untried", { file: "cards/heart.json", say: "\"needed\" holds no two numbers." });
    else if (ignores > keeps * WELL) out("rule-not-needed", { file: "cards/heart.json", say: `Whoever ignores the rule gets to ${ignores} ${of}, whoever keeps it to ${keeps}: the rule is not needed.` });
    else if (needed.numbers !== numbersOf(cards)) out("rule-untried", { file: "cards/heart.json", state: release ? "bad" : "look", say: "Numbers of the cards have changed since the rule was tried." });
  }

  const open = cards.filter((card) => !empty(card.make));
  if (open.length) out("stand-in", { file: open[0].file, state: release ? "bad" : "look", count: open.length, more: open.slice(1).map((card) => ({ file: card.file })), say: `${plural(open.length, "card")} of ${cards.length} still ${open.length === 1 ? "has" : "have"} a stand-in: ${open.slice(0, 3).map((card) => `${card.name || card.id} (${list(card.make)[0]})`).join(", ")}${open.length > 3 ? " and others" : ""}.` });
  if (world && cards.length) {
    const calls = [...by.values()].map((card) => [...new Set([card.id, card.name ?? ""].map(key))].filter(Boolean)), ours = (name) => { const mine = wordsOf([name]); return calls.some((names) => names.some((one) => { const its = [...wordsOf([one])]; return its.length > 0 && (its.every((word) => mine.has(word)) || (mine.size > 0 && [...mine].every((word) => its.includes(word)))); })); };
    const strange = world.meant.filter((thing) => !thing.calls.some(ours));
    if (strange.length) out("thing-no-card", { path: strange[0].path, state: release ? "bad" : "look", count: strange.length, more: strange.slice(1, 40).map((thing) => ({ path: thing.path })), say: `${plural(strange.length, "thing")} in the place ${strange.length === 1 ? "does" : "do"} something and ${strange.length === 1 ? "has" : "have"} no card: ${[...new Set(strange.map((thing) => `${thing.name} (${thing.tag})`))].slice(0, 4).join(", ")}.` });
  }
  return found;
}

// What keeps a set from being called finished.
export function openIn({ cards }, set, world) {
  const by = new Map(cards.map((card) => [card.id, card])), rows = [];
  for (const card of cards.filter((one) => one.set === set)) {
    for (const what of list(card.make)) rows.push({ id: card.id, say: `still to make: ${what}` });
    if (nowhere(card, world)) rows.push({ id: card.id, say: "nothing in the game has this name" });
    for (const one of list(card.needs)) if (by.has(one) && by.get(one).set !== set && !empty(by.get(one).make)) rows.push({ id: card.id, say: `needs ${by.get(one).name || one} from the set "${by.get(one).set}", which is not finished` });
  }
  return rows;
}

// Which stations are behind us. What the person has to say stands in PROGRESS.md; what can be counted is counted here.
export function passedStations(game, findings, world) {
  const { cards, shown, heart } = game, bad = findings.some((one) => one.state === "bad"), sets = setsOf(cards), passed = new Set();
  const tried = Boolean(heart?.needed) && !findings.some((one) => ["rule-untried", "rule-not-needed"].includes(one.rule));
  if (shown.has("picture")) passed.add("picture");
  if (shown.has("action") && heart?.needed && !findings.some((one) => one.rule === "rule-not-needed")) passed.add("action");
  if (passed.has("action") && cards.length > 0 && !bad) passed.add("first set");
  if (shown.has("corner")) passed.add("corner");
  if (sets.length > 0 && !bad && sets.every((set) => openIn(game, set, world).length === 0)) passed.add("sets");
  if (shown.has("numbers") && tried) passed.add("numbers");
  if (shown.has("show")) passed.add("show");
  return passed;
}
