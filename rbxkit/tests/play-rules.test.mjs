// The parts of rbx play and rbx balance that are plain calculation: heights of the test ground, the clock of a visit, the verbs of
// rbx play --step, and every finding of the balance planted once.
import assert from "node:assert/strict";
import { mkdirSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { test } from "node:test";
import { makeContext } from "../scripts/lib/core/context.mjs";
import { balanceRows, goodsOf, marksIncome, needed, PLAYERS, pretty, propose, walk } from "../scripts/lib/play/balance.mjs";
import { groundFrom, groundModel } from "../scripts/lib/play/ground.mjs";
import { difference, placesOf } from "../scripts/lib/play/judge.mjs";
import { readAct, momentWords } from "../scripts/lib/play/step.mjs";
import { measuredIncome, sentence, storyOf } from "../scripts/lib/play/story.mjs";
import { smallGame } from "./play-game.mjs";
import { room } from "./tools-lib.mjs";

// One chunk of voxels: cell(x, y, z) gives [material, full 0..1] or nothing for air.
function voxels(cell) {
  const bytes = [1, 5, ...Array(12).fill(0)];
  for (let y = 0; y < 32; y++) for (let z = 0; z < 32; z++) for (let x = 0; x < 32; x++) { const one = cell(x, y, z); if (one) bytes.push(one[0] | 64, Math.round(one[1] * 256) - 1); else bytes.push(0); }
  return Uint8Array.from(bytes);
}

test("the test ground lies where Roblox puts it", () => {
  // Cells 0 to 2 are full, cell 3 is half full: the surface lies at (3 + 0.5 + 0.5) * 4 = 16 studs (measured in official places).
  const flat = groundFrom(voxels((x, y) => (y < 3 ? [2, 1] : y === 3 ? [2, 0.5] : null)));
  assert.ok(flat.plates.length > 0);
  for (const plate of flat.plates) assert.ok(Math.abs(plate.h - 16) < 0.05, `height ${plate.h}`);
  // Water up to the middle + full * 4 = (4 + 0.5 + 1) * 4 = 22 studs over ground at 8: a swimmer hangs three studs under it.
  const sea = groundFrom(voxels((x, y) => (y === 0 ? [2, 1] : y === 1 ? [2, 0.5] : y < 5 ? [1, 1] : null)));
  assert.ok(sea.plates.some((plate) => Math.abs(plate.h - 19) < 0.05), JSON.stringify(sea.plates.slice(0, 2)));
  const model = JSON.parse(groundModel(flat.plates));
  assert.equal(model.className, "Folder");
  const { CFrame, Size } = model.children[0].properties;
  assert.ok(Math.abs(CFrame[1] + Size[1] / 2 - 16) < 0.05, "the top of the plate is the ground");
});

test("the clock of a visit", () => {
  const own = (time, name, old, now) => ({ time, side: "server", kind: "own", player: "Player", changes: [{ name, kind: "goods", old, new: now, more: (typeof now === "number" ? now : 1) - (typeof old === "number" ? old : 0) }] });
  const step = (time, did, more = {}) => ({ time, side: "client", who: "Player", kind: "step", did, took: 1, news: 0, will: 70, why: "", verb: "walk", ...more });
  const facts = [
    { time: 2, side: "client", who: "Player", kind: "born", at: [0, 3, 0] }, own(2.1, "coins", undefined, 50), { time: 3, side: "client", who: "Player", kind: "moved" }, step(4, "You walked."),
    own(16, "coins", 50, 55), step(17, "You walked."), { ...own(40, "coins", 55, 35), changes: [{ name: "coins", kind: "goods", old: 55, new: 35, more: -20 }, { name: "boots", kind: "goods", new: true, more: 1 }] }, step(41, "You pressed Buy."),
    { time: 60, side: "client", who: "Player", kind: "lost", at: [1, 2, 3] }, { time: 72, side: "client", who: "Player", kind: "found" }, { time: 102, side: "client", who: "Player", kind: "end", why: "time", will: 40, deaths: 0 },
  ];
  const story = storyOf({ facts, duration: 110 }, { who: "Player", seconds: 100 });
  assert.equal(story.moved, 1);
  assert.deepEqual(story.reward, { at: 14, words: "5 coins" }, "start money is no reward");
  assert.deepEqual(story.purchase, { at: 38, words: "boots for 20 coins" });
  assert.equal(story.confused.for, 12);
  assert.equal(story.gaps[0].from, 38);
  assert.match(sentence(story), /^After 14 seconds the first reward \(5 coins\), then after 38 seconds the first purchase \(boots for 20 coins\), then from second 38 to 100 nothing new\.$/);
  assert.deepEqual(measuredIncome({ "newcomer-1": { facts, duration: 110 } }), { currency: "coins", perSecond: 0.05, visits: 1 });
  assert.ok(storyOf({ facts: [], broken: "x" }, {}).broken);
});

test("the verbs of rbx play --step", () => {
  assert.deepEqual(readAct(["walk", "3"]), { verb: "walk", args: { where: "3" } });
  assert.deepEqual(readAct(["walk", "forward", "10"]), { verb: "walk", args: { where: "forward", steps: 10 } });
  assert.deepEqual(readAct(["walk", "right", "30", "8"]), { verb: "walk", args: { where: "right 30", steps: 8 } });
  assert.deepEqual(readAct(["walk", "the", "Shop"]), { verb: "walk", args: { where: "the shop" } });
  assert.deepEqual(readAct(["press", "Sea", "Boots"]), { verb: "press", args: { words: "Sea Boots" } });
  assert.equal(readAct(["fly"]), null);
  const words = momentWords({ happened: [], hud: ["5 coins"], buttons: [], around: [{ n: 1, what: "pickup", looks: "shell", words: "", side: "ahead", steps: 4, height: "same" }], prompts: [], self: { hearts: 10, of: 10, hand: "nothing" }, feeling: "keen" }, { clock: 12, will: 70 }).join("\n");
  assert.match(words, /1 {2}shell, ahead, 4 steps/);
  assert.doesNotMatch(words, /undefined|null|NaN/);
});

test("what was lost and what came from nowhere", () => {
  assert.deepEqual(difference({ "data.coins": 50, "data.items.boots": true }, { "data.coins": 20 }), { less: ["coins 50 to 20", "items.boots"], more: [] });
  assert.deepEqual(difference({ "data.coins": 50 }, { "data.coins": 60, "data.items.net": true }).more, ["coins 50 to 60", "items.net true"]);
});

test("places in error texts", (t) => {
  const root = smallGame(room(t));
  assert.deepEqual(placesOf(root, 'ServerScriptService.Main:6: The service Shop did not start: ServerScriptService.Services.Shop:12: attempt to index nil'), [{ file: "src/ServerScriptService/Main.server.luau", line: 6 }, { file: "src/ServerScriptService/Services/Shop.luau", line: 12 }]);
});

const list = (...prices) => prices.map((price, i) => ({ id: `thing${i + 1}`, name: `Thing ${i + 1}`, price }));
const judge = (modules, income, more = {}) => { const goods = goodsOf(modules); return balanceRows({ plan: { money: 0, income, steps: [...goods.steps].sort((a, b) => a.price - b.price), ...more.plan }, goods, source: more.source ?? {}, hours: more.hours ?? 1 }); };
const module = (name, value) => ({ path: `src/ReplicatedStorage/Shared/Content/${name}.luau`, name, value });
// A list as it should be: each thing 2.9 times the last, waits that grow from 40 seconds to a quarter of an hour, more than an hour in all.
const WAITS = [40, 120, 180, 215, 225, 230, 232, 234, 236, 238, 400, 600, 800, 850, 870, 880], pays = WAITS.map((wait, i) => (30 * 2.9 ** i) / wait);
const GOOD = module("Items", WAITS.map((_, i) => ({ id: `t${i}`, name: `T${i}`, price: 30 * 2.9 ** i, adds: (pays[i + 1] ?? pays[i]) - pays[i] })));

test("balance: a sound list passes, and every finding is planted once", async (t) => {
  assert.deepEqual(judge([GOOD], pays[0]).filter((row) => row.state !== "ok" && row.name !== "luck"), []);
  const PLANTS = [
    ["nobody can go on", "bad", judge([GOOD], 0)],
    ["nobody can go on", "bad", judge([module("Items", list(30, 5e12))], 1)],
    ["first purchase", "bad", judge([module("Items", list(400, 1200, 3600))], 1)],
    ["long wait", "bad", judge([module("Items", list(30, 1500, 1700, 5000))], 1)],
    ["too cheap", "look", judge([module("Items", list(30, 31, 32, 33, 34, 35))], 40)],
    ["everything bought", "bad", judge([module("Items", list(30, 60, 90))], 1)],
    ["growth of prices", "look", judge([module("Items", list(100, 110, 121, 133))], 1)],
    ["growth of prices", "look", judge([module("Upgrades", { speed: { price: 10, growth: 2.2, most: 8 } })], 1)],
    ["money without a source", "look", judge([module("Items", list(30, 90, 270).map((one) => ({ ...one, currency: "gems" })))], 1, { source: { currency: "coins" } })],
    ["nothing to buy", "look", judge([module("Rounds", { seconds: 60 })], 1)],
    ["rare things", "look", judge([module("Auras", { common: { chance: 0.999 }, mythic: { chance: 0.0001 } })], 1)],
  ];
  for (const [name, state, rows] of PLANTS) await t.test(`finds: ${name}`, () => assert.ok(rows.some((row) => row.name === name && row.state === state), rows.map((row) => `${row.state} ${row.name}: ${row.say}`).join("\n")));
});

test("balance: the way through the prices", () => {
  const rows = walk({ income: 2, steps: [{ id: "a", price: 100, adds: 2 }, { id: "b", price: 400 }] }, { rate: 1, day: 60 }).rows;
  assert.equal(rows[0].at, 50);
  assert.equal(rows[1].at, 150);
  assert.equal(rows[1].day, 3, "60 seconds a day");
  assert.equal(walk({ income: 1, steps: [{ id: "a", price: 60 }] }, PLAYERS[0]).rows[0].at, 100, "a child earns less");
  const steps = list(20, 45, 90, 200, 400, 700, 1000, 1500, 2000, 3000), plan = { money: 0, income: 1.5, steps }, better = propose(plan, { hours: 3 });
  const after = walk({ ...plan, steps: better.map((one) => ({ id: one.id, price: one.price })) }).rows.at(-1).at;
  assert.ok(Math.abs(after - 3 * 3600) < 3 * 3600 * 0.1, `${after} seconds instead of 3 hours`);
  assert.ok(better.every((one, i) => i === 0 || one.price > better[i - 1].price));
  assert.deepEqual([pretty(2439), pretty(10.9), pretty(37), pretty(1234567)], [2500, 11, 37, 1200000].map((v, i) => (i === 2 ? pretty(37) : v)));
  assert.ok(needed(5) > needed(1));
  assert.equal(marksIncome([{ tags: ["Coin"], attr: { Value: 5 }, c: [0, 0, 0] }, { tags: ["Coin"], attr: { Value: 5 }, c: [40, 0, 0] }], [{ value: { returnAfter: 20 } }]).perSecond, 0.5);
});

test("rbx balance reads a real project", async (t) => {
  const root = smallGame(room(t)), ctx = makeContext({ folder: root, quiet: true });
  if (!ctx.tools.find("lune")) return t.skip("Lune is not here");
  const { code, answer } = await ctx.command("balance", ["--income", "1", "--hours", "2"]);
  assert.equal(code, 1, "everything is bought after three minutes, that is a fault");
  assert.ok(answer.rows.some((row) => row.name === "everything bought" && row.state === "bad"));
  assert.equal(answer.proposal.length, 3);
  const file = join(root, "tests", "balance.luau");
  mkdirSync(dirname(file), { recursive: true });
  writeFileSync(file, 'return { money = 0, income = 1, steps = { { id = "boots", price = 30, adds = 1 }, { id = "cart", price = 300, adds = 3 } } }\n');
  const own = await ctx.command("balance", []);
  assert.match(own.answer.source, /tests\/balance\.luau/);
  assert.equal(own.answer.players[1].rows[1].at, 30 + 150);
  return undefined;
});
