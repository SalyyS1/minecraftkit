// The rules about cards, one step deeper than check-planted.mjs: every way in which a rule can be broken, and the twin that is right.
// Also the reading of nouns, of the wish, of the stations, and the lists of data/kinds.json the cards live on.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { test } from "node:test";
import { judge, knownNames, openIn, passedStations } from "../scripts/lib/cards/judge.mjs";
import { groupsOf, named, wordsOf } from "../scripts/lib/cards/nouns.mjs";
import { KINDS, readCards, speaksOfFriends } from "../scripts/lib/cards/read.mjs";
import { cardsLuau } from "../scripts/lib/cards/table.mjs";
import { harbour } from "./cards-lib.mjs";
import { KIT, folder, put } from "./check-lib.mjs";

const known = knownNames(KIT), world = { names: new Set(["lantern", "rope", "smoked fish", "harbour steps", "old pell"]), meant: [], said: "" };
function read(t, change, options) {
  const { files, config } = harbour(change, options), root = folder(t);
  put(root, { "rbxkit.json": JSON.stringify({ name: "harbour", ...config }), ...files });
  return readCards(root, KIT);
}
const look = (t, change, { release = false, ...options } = {}) => judge(read(t, change, options), { known, world, release });
const short = (rows) => rows.map((row) => `${row.state} ${row.rule} ${row.say}`);

test("the clean game gives no finding, also before a release", (t) => {
  assert.deepEqual(short(look(t)), []);
  assert.deepEqual(short(look(t, undefined, { release: true })), []);
});

// rule, what is broken, what has to be said
const FAULTS = [
  ["heart-open", (c) => { delete c.heart; }, /no heart/],
  ["heart-open", (c) => { c.heart.whose = " "; }, /"whose" is empty/],
  ["card-extra", (c) => { c.heart.lore = "Long ago"; }, /heart holds "lore"/],
  ["card-extra", (c) => { c.boat.tried = { "foe.spead": "too fast" }; }, /explains foe\.spead/],
  ["card-empty", (c) => { delete c.rope.make; }, /"make" is missing/],
  ["card-empty", (c) => { c.pell.lines = {}; }, /never says anything/],
  ["card-empty", (c) => { c.pell.wants = ""; }, /"wants" is empty/],
  ["card-empty", (c) => { delete c.boat.foe; }, /"foe" is empty/],
  ["card-empty", (c) => { c.whistle.sound.play = "whistle-of-nobody"; }, /no sound "whistle-of-nobody"/],
  ["card-empty", (c, k) => { c.Fish = c.fish; k.Fish = "thing"; delete c.fish; }, /"Fish" cannot be used as a name in code/],
  ["card-needs", (c) => { c.edge.needs = []; }, /needs nothing/],
  ["card-needs", (c) => { c.edge.needs = ["boat", "rope", "lantern", "climb"]; }, /needs 4 other things/],
  ["card-needs", (c) => { c.edge.needs = ["edge"]; }, /needs itself/],
  ["card-needs", (c) => { c.lantern.needs = ["boat"]; }, /only hold each other/],
  ["card-needs", (c) => { c.lantern.needs = ["fish"]; }, /Night Boat needs .*only hold each other|Lantern needs .*only hold each other/],
  ["says-nothing", (c) => { c.lantern.without = "there would be no lantern"; }, /only says that it is gone/],
  ["says-nothing", (c) => { c.lantern.see = "a mysterious old light"; }, /cannot be seen/],
  ["foe-open", (c) => { c.boat.foe.as = "dragon"; }, /no opponent "dragon"/],
  ["foe-open", (c) => { c.boat.foe = { as: "guest", wants: ["tea"], patience: 20, pays: 1, angry: "whistles" }; }, /speaks of "tea"/],
  ["ability-open", (c) => { c.climb.ability.show.land = {}; }, /Nothing is seen or heard/],
  ["ability-open", (c) => { c.climb.ability.show.fail = ""; }, /when it does not work/],
  ["ability-open", (c) => { c.climb.ability.show.land.sound = "no-such-sound"; }, /asks for the sound "no-such-sound"/],
  ["ability-open", (c) => { Object.assign(c.climb.ability, { against: "players", shape: { kind: "ring", reach: 9 } }); }, /shown for 0\.20 seconds.* takes 1\.06/],
  ["ability-open", (c) => { Object.assign(c.climb.ability, { against: "both", shape: { kind: "line", reach: 20, width: 8 } }); c.climb.ability.time = { hold: { least: 1, tap: true }, tell: 0.5 }; }, /shown for 0\.50 seconds.* takes 1\.00/],
  ["player-text", (c) => { c.pell.lines.long = "one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen"; }, /15 words/],
  ["player-text", (c) => { c.climb.ability.button = "Climb up now"; }, /longer than 8 letters/],
  ["player-text", (c) => { c.climb.ability.first = ""; }, /no sentence "first"/],
  ["player-text", (c) => { c.climb.ability.card = "Reaches lanterns within some studs."; }, /reads "studs"/],
  ["player-text", (c) => { c.climb.ability.card = "Busy for {cost.1.seconds} seconds."; }, /speaks of \{cost\.1\.seconds\}/],
  ["no-reward", (c) => { delete c.climb; }, /no card for what one does/],
  ["rule-untried", (c) => { c.heart.needed = { of: "boats", keeps: 0, ignores: 0 }; }, /no two numbers/],
];
for (const [rule, change, says] of FAULTS) {
  test(`${rule}: ${says.source.slice(0, 50)}`, (t) => {
    const mine = look(t, change).filter((row) => row.rule === rule);
    assert.ok(mine.some((row) => says.test(row.say)), `the cards said: ${short(look(t, change)).join("; ") || "nothing"}`);
    for (const row of mine) assert.match(row.say, /^["A-Z\d].*[.?"]$/s, row.say);
  });
}

test("one of the reasons is right in each of these, so nothing is said", (t) => {
  const quiet = (change, options) => assert.deepEqual(short(look(t, change, options)), []);
  quiet((c) => { c.lantern.needs = ["friend"]; });
  quiet((c) => { delete c.whistle; });
  quiet((c) => { Object.assign(c.climb.ability, { against: "players", shape: { kind: "ring", reach: 9 } }); c.climb.ability.time.tell = 1.1; });
  quiet((c) => { delete c.climb.ability.button; delete c.climb.ability.first; delete c.climb.ability.card; });
});

test("a sound of the kit that is missing is allowed while the card says so", (t) => {
  assert.deepEqual(look(t, (c) => { c.whistle.sound.play = "whistle-of-nobody"; c.whistle.make = ["a recording"]; }).map((row) => row.rule), ["stand-in"]);
});

test("before the action was played the sentence, the friend and the second set are judged mildly or strictly as they should", (t) => {
  const early = { progress: "## Shown\n" }, state = (rule, change, options) => look(t, change, options).find((row) => row.rule === rule)?.state;
  const sentence = (c) => { c.heart.do = "You ring the chapel bell."; };
  assert.equal(state("noun-nowhere", sentence, early), "look");
  assert.equal(state("noun-nowhere", sentence), "bad");
  assert.equal(state("needs-friend", (c) => { c.rope.needs = ["lantern"]; }, early), "look");
  assert.equal(state("no-reward", (c) => { c.fish.fish = { weight: 1 }; }, early), undefined);
  assert.equal(state("rule-untried", (c) => { delete c.heart.needed; }, early), undefined, "one set, not played yet: there is time");
});

test("changed numbers make the trial of the rule old, changed words do not", (t) => {
  const rows = (change, release) => look(t, change, { keepNumbers: true, release }).filter((row) => row.rule === "rule-untried").map((row) => row.state);
  assert.deepEqual(rows((c) => { c.lantern.lantern.burns = 40; }), ["look"]);
  assert.deepEqual(rows((c) => { c.lantern.lantern.burns = 40; }, true), ["bad"]);
  assert.deepEqual(rows((c) => { c.lantern.see = "a glass box, cracked"; }), []);
});

test("sentences are read: things are named, bodies and hours are not", () => {
  const cases = {
    "You carry a tower to the road where the lamp burns, put it down in front of the potlings, and slam it when you come too late.": ["tower", "road", "lamp burns", "potlings"],
    "When the bell rings, sit on a chair, and there is one chair too few.": ["bell rings", "chair", "chair"],
    "You hold the cup for a ghost until it is empty, while the next one waits at the counter.": ["cup", "ghost", "counter"],
    "Serve tea to ghosts without looking at them.": ["tea", "ghosts"],
    "You run with your friends until morning.": [],
  };
  for (const [sentence, groups] of Object.entries(cases)) assert.deepEqual(groupsOf(sentence), groups, sentence);
  const words = wordsOf(["nail-tower", "The Last Shelf", "loaves", "Fern's Cart"]);
  for (const group of ["towers", "a shelf", "loaf", "carts", "fern"]) assert.ok(named(group, words), group);
  for (const group of ["bell", "horse"]) assert.ok(!named(group, words), group);
});

test("a wish that speaks of friends, in both languages and without accents", () => {
  for (const wish of ["horror game in a school with my friends", "a co-op game", "làm game sinh tồn chơi chung với bạn bè", "game kinh di choi chung", "mình muốn chơi với mấy đứa bạn"]) assert.ok(speaksOfFriends(wish), wish);
  for (const wish of ["a fishing game", "game bán trà sữa mà khách toàn là ma", "bán hàng ở bến tàu", "a tower defence, but you carry the towers"]) assert.ok(!speaksOfFriends(wish), wish);
});

test("the stations: what the person said is read, what can be counted is counted", (t) => {
  const passed = (change, options) => { const game = read(t, change, options); return [...passedStations(game, judge(game, { known, world }), world)]; };
  assert.deepEqual(passed(), ["picture", "action", "first set", "sets"]);
  assert.deepEqual(passed((c) => { delete c.heart.needed; }), ["picture"], "the person said again, but nobody has ignored the rule");
  assert.deepEqual(passed((c) => { c.rope.make = ["the rope"]; }), ["picture", "action", "first set"]);
  assert.deepEqual(passed(undefined, { progress: "- action: this stands not under Shown\n" }), ["sets"]);
  assert.ok(passed(undefined, { progress: "## Shown\n- numbers: Lan played it to the end\n" }).includes("numbers"));
  assert.ok(!passed((c) => { c.lantern.lantern.burns = 40; }, { progress: "## Shown\n- numbers: Lan played it to the end\n", keepNumbers: true }).includes("numbers"), "other numbers since then");
});

test("a set stays open for a stand-in, for what stands nowhere, and for what it needs from another set", (t) => {
  assert.deepEqual(openIn(read(t), "the harbour", world), []);
  const say = (change, place = world) => openIn(read(t, change), "the harbour", place).map((row) => `${row.id}: ${row.say}`);
  assert.deepEqual(say((c) => { c.rope.make = ["the rope", "the rag"]; }), ["rope: still to make: the rope", "rope: still to make: the rag"]);
  assert.deepEqual(say(undefined, { ...world, names: new Set(["lantern", "smoked fish", "harbour steps", "old pell"]) }), ["rope: nothing in the game has this name"]);
  assert.deepEqual(say(undefined, { ...world, names: new Set(["lantern", "smoked fish", "harbour steps", "old pell"]), said: 'Prices.of("rope")' }), [], "a script brings it");
  assert.match(say((c) => { c.lantern.set = "the fog"; c.lantern.make = ["glass"]; })[0], /needs Lantern from the set "the fog"/);
});

test("the table of the game holds what a script reads and nothing else", (t) => {
  const text = cardsLuau(read(t, (c) => { c.boat.foe.size = [4, 3, 9]; }));
  for (const part of ["--!strict\n-- Written by rbx make", 'name = "Night Boat"', "size = Vector3.new(4, 3, 9)", "lantern = { burns = 20 }", 'whistle = "wood"', 'button = "Climb"', 'near = "Hold it! Hold it!"', "fish = { gives = 1 }"]) assert.ok(text.includes(part), `${part}\n${text}`);
  for (const secret of ["without", "a boat would not know", "nine boats", "whoever stands on the lowest step", "Harbour Steps", "needs", "make ="]) assert.ok(!text.includes(secret), secret);
  for (const { folder: name } of Object.values(KINDS)) assert.equal(new RegExp(`\\t${name} = `).test(text), name !== "places", name);
});

test("every kind of game has its three questions, what the action needs, and an opponent that exists", () => {
  const { kinds, foes } = JSON.parse(readFileSync(join(KIT, "data", "kinds.json"), "utf8")), seen = new Set();
  for (const kind of kinds) {
    for (const name of ["cannot", "fails", "friend"]) assert.match(kind.rule[name], /^[A-Z].*\?$/, `${kind.id}: ${name}`);
    assert.ok(kind.felt.split(",").length >= 2, `${kind.id}: ${kind.felt}`);
    assert.ok(kind.foe === null || foes[kind.foe], `${kind.id}: ${kind.foe}`);
    if (kind.foe) seen.add(kind.foe);
  }
  assert.deepEqual(Object.keys(foes).filter((name) => !seen.has(name)), [], "an opponent no kind has");
  for (const { say, fields } of Object.values(foes)) { assert.ok(say); for (const { ask } of Object.values(fields)) assert.match(ask, /[?.]$/); }
  assert.deepEqual(Object.keys(foes.hunter.fields), ["senses", "reach", "speed", "stops", "caught"]);
  assert.equal(new Set(kinds.map((kind) => kind.rule.cannot)).size, kinds.length, "no two kinds ask the same");
});
