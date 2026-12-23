// Reading: Luau into a tree, a Roblox file into things. Both are our own work, so both are held against known answers.
import assert from "node:assert/strict";
import { test } from "node:test";
import { know } from "../scripts/lib/check/luau/know.mjs";
import { SyntaxFault, parse } from "../scripts/lib/check/luau/parse.mjs";
import { NeedsNewerNode, PlaceFault, readPlace } from "../scripts/lib/check/place/read.mjs";
import { planes } from "../scripts/lib/check/place/rules.mjs";
import { holds, sceneOf } from "../scripts/lib/check/place/scene.mjs";
import { api, part, placeText } from "./check-lib.mjs";

// A model written by Lune 0.11.2 (binary, packed with LZ4): three boards, a particle stream, a joint, a label, a script
const MODEL = Buffer.from(
  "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",
  "base64");

test("a binary file is read to the last value", () => {
  const { things, roots, bytes } = readPlace(MODEL), named = (name) => things.find((thing) => thing.name === name);
  assert.deepEqual([roots[0].name, roots[0].cls, things.length, bytes], ["Bến tàu", "Model", 8, MODEL.length]);
  const board = named("Board1");
  assert.equal(board.path(), "Bến tàu.Board1");
  assert.deepEqual(board.get("CFrame").map((v) => Number(v.toFixed(3)) + 0), [5, 2.5, -3, 0.866, 0, 0.5, 0, 1, 0, -0.5, 0, 0.866]);
  assert.deepEqual([board.get("Size"), board.get("Color").map((v) => Math.round(v * 255)), board.get("Material"), board.get("Anchored"), named("Board2").get("Anchored")], [[4, 1, 2], [120, 82, 60], api.enums.Material.WoodPlanks, true, false]);
  assert.deepEqual([board.tags, board.attributes], [["Coin", "Lamp"], { Open: true, Text: "Hello", Value: 5 }]);
  const stream = things.find((thing) => thing.cls === "ParticleEmitter"), joint = things.find((thing) => thing.cls === "WeldConstraint"), label = named("TextLabel");
  assert.deepEqual([stream.get("Rate"), stream.get("Transparency"), stream.get("Lifetime")], [12, [[0, 1, 0], [0.5, 0.25, 0], [1, 1, 0]], [1, 2]]);
  assert.deepEqual([joint.get("Part0") ?? joint.get("Part0Internal"), joint.get("Part1") ?? joint.get("Part1Internal")], [board, named("Board2")]);
  assert.deepEqual([label.get("Text"), label.get("Size")], ["Sail — home", [0.5, 10, 0, 44]]);
  assert.equal(named("Main").get("Source"), `print('${"ahoy ".repeat(60)}')`);
});

test("a damaged or strange file gives one plain sentence, never a crash", () => {
  assert.throws(() => readPlace(Buffer.from("hello")), PlaceFault);
  assert.throws(() => readPlace(Buffer.from("version https://git-lfs.github.com/spec/v1\n")), /Git LFS/);
  assert.throws(() => readPlace(Buffer.from('<roblox version="4"><Item class="Part"></roblox>')), PlaceFault);
  let fine = 0;
  for (let at = 40; at < MODEL.length - 20; at += 7) {
    const broken = Buffer.from(MODEL);
    broken[at] ^= 0x5a;
    try { for (const thing of readPlace(broken).things) for (const name of thing.names()) thing.get(name); fine++; } catch (error) { assert.ok(error instanceof PlaceFault || error instanceof NeedsNewerNode || error instanceof RangeError || error instanceof TypeError, `${at}: ${error.stack}`); }
  }
  assert.ok(fine > 0);
});

test("Luau of today is read, and what the compiler refuses is refused", () => {
  const good = ["local x: number? = if a then 1 else 2", "for k, v in t do continue end", "x //= 2 y ..= `a {x} b {`c {y}`}`", "local function f<T...>(...: T...): (number, ...string) return 1 end", "type A = { read name: string, [number]: B<C> } & (() -> ())", "export type B<T = string> = T | nil", "if local x = f() then print(x) end", "const a = 1", "@native function M:go() end", "local s = [==[ ]] ]==] .. 'it\\'s' .. \"\\u{1F600}\"", "f { 1, 2; a = 3, ['b c'] = 4 }.x[1]:y'z'", "return (f :: any)(-2 ^ 2)", "while local x = f() do print(x) end", "local n = 0x_ff + 0b1010 + 1_000.5e-3"];
  for (const text of good) assert.doesNotThrow(() => parse(text), text);
  const bad = [["local x = ", 1], ["if a then\nprint(1)\n", 3], ["local a = pcall(f) :: (boolean, any)\nprint(a)", 2], ["x = = 2", 1], ["print('a\nb')", 1], ["for i = 1 do end", 1], ["a.b", 1], ["local t = { 1 2 }", 1]];
  for (const [text, line] of bad) assert.throws(() => parse(text), (error) => error instanceof SyntaxFault && error.line === line, text);
});

test("classes, numbers and names are known where they are certain, and only there", () => {
  const code = know(`local Players = game:GetService("Players")
local part = Instance.new("Part")
local thing = workspace:FindFirstChild("x")
local changed = Instance.new("Part")
changed = Instance.new("Frame")
local half = math.pi / 2
Players.PlayerAdded:Connect(function(player) print(player) end)
for _, one in Players:GetPlayers() do print(one) end
if thing and thing:IsA("BasePart") then print(thing) end
print(part, changed, half)`, api);
  const read = (name, last = true) => { const list = code.all("Name").filter((node) => node.name === name); return last ? list.at(-1) : list[0]; };
  assert.deepEqual(["Players", "part", "changed", "player", "one", "thing"].map((name) => code.classOf(read(name))), ["Players", "Part", null, "Player", "Player", "BasePart"]);
  assert.equal(code.number(read("half")), Math.PI / 2);
  assert.equal(code.string(read("part")), null);
});

test("places in space: inside of turned parts, and faces that lie in one plane", () => {
  const turned = { k: "block", s: [10, 2, 2], c: [0, 0, 0, 0, 0, 1, 0, 1, 0, -1, 0, 0] };
  assert.deepEqual([holds(turned, 0, 0, 4), holds(turned, 4, 0, 0), holds({ ...turned, k: "ball", s: [2, 2, 2] }, 0.9, 0.9, 0)], [true, false, false]);
  const pairs = (...things) => planes(sceneOf(readPlace(Buffer.from(placeText({ place: { Workspace: things } }))), api)).length;
  assert.equal(pairs(part(), part({ CFrame: [2, 5, 0], Color: [200, 180, 90] })) > 0, true);
  assert.equal(pairs(part(), part({ CFrame: [2, 5, 0] })), 0, "two parts that look the same show no flicker");
  assert.equal(pairs(part(), part({ CFrame: [4.1, 5, 0], Color: [200, 180, 90] })), 0, "side by side is no overlap");
  assert.equal(pairs(part(), part({ CFrame: [2, 5, 0], Color: [200, 180, 90] }), part({ CFrame: [1, 5, 0], Size: [20, 20, 20], Material: "Slate" })), 0, "nobody sees what lies in a bigger block");
});
