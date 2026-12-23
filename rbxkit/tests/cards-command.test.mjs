// rbx cards as an assistant uses it, from the empty heart to the release, and what rbx make, status, check and publish do with cards.
import assert from "node:assert/strict";
import { existsSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { describe, test } from "node:test";
import { harbour } from "./cards-lib.mjs";
import { check, put } from "./check-lib.mjs";
import { missing, rbx, smallProject } from "./tools-lib.mjs";

const skip = missing("lune", "rojo"), CONFIG = (more) => JSON.stringify({ name: "nha-nho", title: "Nhà Nhỏ", style: "none", seed: 7, kit: "1.0.0", ...more });
const read = (root, file) => JSON.parse(readFileSync(join(root, file), "utf8"));
const said = async (root, ...args) => { const end = await rbx(root, args, { text: true }); assert.ok(!/\.mjs:\d/.test(end.err), end.err); return { code: end.code, out: end.out + end.err }; };
// The world of the clean game: a part for each card that has to stand somewhere.
const WORLD = (names) => `--!strict
local fs, roblox = require("@lune/fs"), require("@lune/roblox")
local world, list = roblox.Instance.new("Folder"), 0
world.Name = "World"
for i, name in { ${names.map((name) => JSON.stringify(name)).join(", ")} } do
	local part = roblox.Instance.new("Part")
	part.Name, part.Anchored, part.CFrame = name, true, roblox.CFrame.new(i * 9, 5, 0)
	part.Parent = world
	list += 1
end
fs.writeFile("gen/World.rbxm", roblox.serializeModel({ world }))
print("world: " .. list .. " parts")
`;
const THINGS = ["Lantern", "Rope", "Smoked Fish", "Harbour Steps", "Old Pell"];
function game(t, change, options = {}) {
  const { files, config } = harbour(change, options);
  return smallProject(t, { "rbxkit.json": CONFIG(config), "world/make.luau": WORLD(options.things ?? THINGS), ...files });
}

describe("cards", { concurrency: 4 }, () => {
  test("a game without cards is told how to begin, and nothing else changes for it", async (t) => {
    const root = smallProject(t), first = await said(root, "cards");
    assert.equal(first.code, 0);
    assert.match(first.out, /no cards yet[^]*rbx cards new heart/);
    assert.equal((await said(root, "cards", "release")).code, 0, "older games are not kept back");
    assert.match((await said(root, "status")).out, /day 0 of the plan/);
    const { result } = await check(t);
    assert.ok(!result.rows.some((row) => row.group === "cards"), "rbx check says nothing about cards");
    assert.ok(result.checks.includes("cards"));
  });

  test("the heart asks for the rule first, with the questions of this kind, and is never written over", async (t) => {
    const root = smallProject(t, { "rbxkit.json": CONFIG({ kind: "restaurant", answers: { wish: "game bán trà sữa mà khách toàn là ma" } }) }), { code, out } = await said(root, "cards", "new", "heart");
    assert.equal(code, 0, out);
    assert.ok(out.indexOf("rule.cannot") < out.indexOf("rule.friend") && out.indexOf("rule.friend") < out.indexOf("  place:"), out);
    assert.match(out, /For this kind: What does the guest lack/);
    assert.match(out, /The wish is also Horror/);
    assert.deepEqual(Object.keys(read(root, "cards/heart.json")), ["rule", "do", "place", "whose", "wrong"]);
    const open = await rbx(root, ["cards"]);
    assert.equal(open.code, 1);
    assert.deepEqual([...new Set(open.json.rows.map((row) => row.rule))], ["heart-open"]);
    assert.equal(open.json.rows.length, 3, "only the three answers of the rule are asked for; the rest waits");
    writeFileSync(join(root, "cards/heart.json"), '{ "rule": { "cannot": "mine" } }');
    assert.match((await said(root, "cards", "new", "heart")).out, /there already.*Nothing was changed/);
    assert.equal(read(root, "cards/heart.json").rule.cannot, "mine");
  });

  test("a new card has the fields of its kind, and an opponent those of his", async (t) => {
    const root = smallProject(t, { "rbxkit.json": CONFIG({ kind: "horror" }) }), make = async (...args) => { const end = await rbx(root, ["cards", "new", ...args]); assert.equal(end.code, 0, end.out); return end.json.card; };
    const hunter = await make("foe", "miss-harrow", "--set", "the first bell");
    assert.deepEqual(Object.keys(hunter), ["name", "set", "without", "see", "needs", "make", "foe"]);
    assert.deepEqual([hunter.name, hunter.set, ...Object.keys(hunter.foe)], ["Miss Harrow", "the first bell", "senses", "reach", "speed", "stops", "caught"]);
    assert.deepEqual((await make("guest", "inspector")).foe, { as: "guest", wants: [], patience: null, pays: null, angry: "" }, "another kind of opponent says so itself");
    assert.equal((await make("person", "pell")).set, "the first bell", "the only set there is");
    for (const kind of ["ability", "thing", "place", "screen", "sound"]) await make(kind, `my-${kind}`);
    assert.deepEqual(read(root, "cards/screens/my-screen.json").screen, { words: [], states: {} });
    const all = await rbx(root, ["cards"]);
    assert.equal(all.json.cards, 8);
    for (const [args, answer] of [[["new", "foe", "pell"], /There is a card "pell" already/], [["new", "monster", "x"], /no kind of card "monster"/], [["new", "thing", "My Thing"], /cannot be used as a name/], [["new", "thing", "friend"], /word the cards use themselves/], [["new", "foe", "x", "--as", "dragon"], /no opponent "dragon"/], [["new", "thing"], /needs a name/], [["shw", "x"], /Did you mean rbx cards show/], [["list", "x"], /takes nothing more/]]) {
      const end = await said(root, "cards", ...args);
      assert.equal(end.code, 1, args.join(" "));
      assert.match(end.out, answer);
    }
    assert.match((await said(smallProject(t, { "rbxkit.json": CONFIG({ kind: "tycoon" }) }), "cards", "new", "foe", "x")).out, /no usual opponent[^]*--as hunter/);
  });

  test("list tells the game, show tells one card and what goes with it", async (t) => {
    const root = game(t, (cards) => { cards.lantern.make = ["the flame"]; }), list = await said(root, "cards", "list");
    assert.match(list.out, /^You climb to a lantern[^]*The rule: A lantern burns only[^]*== the harbour/);
    assert.match(list.out, /^ {2}Lantern: without it a boat would not know/m);
    assert.match(list.out, /^x Rope: /m);
    assert.match(list.out, /Old Pell: without them you would not hear/);
    const boat = await rbx(root, ["cards", "show", "Night Boat"]);
    assert.deepEqual([boat.json.neededBy.sort(), boat.json.falls.sort()], [["edge", "fish", "pell", "whistle"], ["edge", "fish", "pell", "whistle"]]);
    assert.match((await said(root, "cards", "show", "lantrn")).out, /Did you mean lantern\?/);
  });

  test("is the rule needed: two numbers by hand, kept in the heart", async (t) => {
    const root = game(t, (cards) => { delete cards.heart.needed; }), bad = await said(root, "cards", "rule", "--keeps", "9", "--ignores", "8", "--of", "boats");
    assert.equal(bad.code, 1);
    assert.match(bad.out, /gets to 8 boats, whoever keeps it to 9: the rule is not needed/);
    const good = await rbx(root, ["cards", "rule", "--keeps", "9", "--ignores", "2", "--of", "boats"]);
    assert.deepEqual([good.code, good.json], [0, { ok: true, of: "boats", keeps: 9, ignores: 2 }]);
    assert.equal(read(root, "cards/heart.json").needed.ignores, 2);
    assert.equal((await rbx(root, ["cards"])).code, 0);
    assert.match((await said(root, "cards", "rule")).out, /Nobody has tried it yet/);
    assert.match((await said(root, "cards", "rule", "--keeps", "many", "--ignores", "2")).out, /Two numbers are needed/);
  });

  test("is the rule needed: a sum in tests/rule.luau", { skip: missing("lune") }, async (t) => {
    const root = game(t), write = (line) => put(root, { "tests/rule.luau": `--!strict\nprint("one boat after the other")\n${line}\n` });
    write('print("rule: keeps 9 boats, ignores 2.5")');
    assert.deepEqual((await rbx(root, ["cards", "rule"])).json, { ok: true, of: "boats", keeps: 9, ignores: 2.5 });
    write('print("fine")');
    assert.match((await said(root, "cards", "rule")).out, /does not say how far/);
    write('error("the tide came")');
    assert.match((await said(root, "cards", "rule")).out, /tests\/rule\.luau stops: .*the tide came/);
  });

  test("make writes the table, check compares with the place, close and release follow", { skip }, async (t) => {
    const root = game(t), CARDS = "src/ReplicatedStorage/Shared/Config/Cards.luau";
    assert.match((await said(root, "cards", "close", "the harbour")).out, /rbx make first[^]*stays open/, "nobody has looked at the place");
    const made = await rbx(root, ["make"]);
    assert.equal(made.code, 0, JSON.stringify(made.json.rows, null, 1));
    assert.ok(made.json.rows.some((row) => row.name === "cards" && row.fresh));
    assert.match(readFileSync(join(root, CARDS), "utf8"), /^--!strict\n-- Written by rbx make from the folder cards/);
    assert.ok(!(await rbx(root, ["make"])).json.rows.some((row) => row.name === "cards"), "nothing new, nothing written");
    const closed = await said(root, "cards", "close", "the harbour");
    assert.equal(closed.code, 0, closed.out);
    assert.match(closed.out, /is finished: 9 cards/);
    assert.match((await said(root, "cards", "close", "harbour")).out, /no set "harbour"/);
    // the release waits for what only a person can say
    const kept = await rbx(root, ["cards", "release"]);
    assert.deepEqual([kept.code, kept.json.missing, kept.json.open], [1, ["corner", "numbers"], []]);
    put(root, { "PROGRESS.md": '## Shown\n- picture: yes\n- action: Lan said "again"\n- corner: Lan: this is my game\n- numbers: Lan played it to the end\n' });
    assert.equal((await rbx(root, ["cards", "release"])).code, 0);
    // a stand-in, and a thing that is gone from the world
    const lantern = read(root, "cards/things/lantern.json");
    put(root, { "cards/things/lantern.json": JSON.stringify({ ...lantern, make: ["the flame"] }), "world/make.luau": WORLD(THINGS.filter((name) => name !== "Rope")) });
    assert.equal((await rbx(root, ["make"])).code, 0);
    const back = await rbx(root, ["cards", "release"]);
    assert.deepEqual([back.code, back.json.open.map((row) => `${row.id}: ${row.say}`).sort()], [1, ["lantern: still to make: the flame", "rope: nothing in the game has this name"]]);
    // the last card is gone, the table too; a card that cannot be read stops the place
    put(root, { "cards/things/lantern.json": "{ broken" });
    const broken = await rbx(root, ["make"]);
    assert.equal(broken.code, 1);
    assert.ok(broken.json.rows.some((row) => row.state === "bad" && row.file === "cards/things/lantern.json"));
    rmSync(join(root, "cards"), { recursive: true });
    assert.equal((await rbx(root, ["make"])).code, 0);
    assert.ok(!existsSync(join(root, CARDS)));
  });

  test("status goes by stations and names exactly one step at each", { skip }, async (t) => {
    const progress = (...lines) => `Day: 0\n\n## Shown\n${lines.map((line) => `- ${line}`).join("\n")}\n`, at = async (change, lines) => {
      const root = game(t, change, { progress: progress(...lines) });
      assert.equal((await rbx(root, ["make"])).code, 0);
      const { writeReport } = await import("../scripts/lib/core/report.mjs");
      for (const name of ["check", "play", "look"]) await writeReport(root, name, { ok: true, rows: [] });
      const end = await rbx(root, ["status"]);
      assert.equal(end.code, 0, end.err);
      return `${end.json.station} | ${end.json.next.who} | ${end.json.next.do}`;
    };
    assert.match(await at(undefined, []), /^picture \| person \| the person: says which picture is his/);
    assert.match(await at((c) => { delete c.heart.needed; }, ["picture: the second"]), /^action \| assistant \| let one test player keep the rule and one ignore it/);
    assert.match(await at(undefined, ["picture: the second"]), /^action \| person \| the person: plays it/);
    assert.match(await at((c) => { c.rope.needs = ["lantern"]; }, ["picture: x", "action: again"]), /^first set \| assistant \| repair cards {2}The wish speaks of friends/);
    assert.match(await at(undefined, ["picture: x", "action: again"]), /^corner \| person/);
    assert.match(await at((c) => { c.rope.make = ["the rag"]; }, ["picture: x", "action: again", "corner: yes"]), /^sets \| assistant \| finish the set "the harbour", first rope: still to make: the rag/);
    assert.match(await at(undefined, ["picture: x", "action: again", "corner: yes"]), /^numbers \| person/);
    assert.match(await at(undefined, ["picture: x", "action: again", "corner: yes", "numbers: Lan, to the end"]), /^show \| assistant and person \| rbx cards release, then rbx ship/);
    assert.match(await at(undefined, ["picture: x", "action: again", "corner: yes", "numbers: Lan", "show: out"]), /^show \| assistant \| one new set/);
  });

  test("the real game is not published while the cards keep it back; ship says the same", { skip }, async (t) => {
    const root = game(t);
    assert.equal((await rbx(root, ["make"])).code, 0);
    const end = await said(root, "publish");
    assert.equal(end.code, 1);
    assert.match(end.out, /cards of the game keep it back: 2 things open/);
    assert.match((await said(root, "ship")).out, /on the cards open, first: Nobody has said that the corner is his game/);
    assert.ok(!existsSync(join(root, "release", "copies", "next.rbxl")));
  });
});
