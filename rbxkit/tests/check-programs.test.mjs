// What luau-lsp, lute and selene do for rbx check. With the programs on this computer the planted mistakes are looked up for real;
// without them only the reading of their answers is tested, and the check has to say "skipped".
import assert from "node:assert/strict";
import { join } from "node:path";
import { test } from "node:test";
import { inProject } from "../scripts/lib/check/project.mjs";
import { names, types } from "../scripts/lib/check/programs.mjs";
import { makeContext } from "../scripts/lib/core/context.mjs";
import { KIT, api, check, folder, put, short } from "./check-lib.mjs";

const { tools } = makeContext({ folder: KIT });
const has = (...programs) => programs.every((name) => tools.find(name));

// Each line that ends with a mark holds one mistake; the mark names the rule that must find it.
const BAD = `--!strict
local Players = game:GetService("Players")
local part = Instance.new("Part")
part.Colour = Color3.fromRGB(255, 0, 0) --> engine-name
local prompt = Instance.new("ProximityPromt") --> engine-name
part.Material = Enum.Material.Stone --> engine-name
part:TakeDamage(5) --> engine-name
task.wait(1)
wait(1) --> old-wait
part.Color = Color3.new(255, 0, 0) --> engine-use
local size = UDim2.new(0.5, 0.5) --> engine-use
part.Position = CFrame.new(0, 5, 0) --> type
local store = game:GetService("DataStorageService") --> engine-name
print(undefinedThing) --> type
local text: string = part.Transparency --> type
part.Destroy() --> engine-use
local body = Instance.new("BodyVelocity") --> old-mover
Players.PlayerAdded:Connect(function(player: Player)
	player.Character:PivotTo(CFrame.new()) --> type
end)
for _ = 1, 3 do
	Players.PlayerRemoving:Connect(print) --> engine-hint
end
part.CFrame *= CFrame.Angles(0, 90, 0) --> degrees
return { prompt, size, store, text, body } :: { any }
`;
const GOOD = `--!strict
local Players = game:GetService("Players")
local part = Instance.new("Part")
part.Color = Color3.fromRGB(255, 0, 0)
part.Material = Enum.Material.Slate
part.Position = Vector3.new(0, 5, 0)
local size = UDim2.fromScale(0.5, 0.5)
Players.PlayerAdded:Connect(function(player: Player)
	local character = player.Character
	if character then
		character:PivotTo(CFrame.new(0, 5, 0) * CFrame.Angles(0, math.rad(90), 0))
	end
	print(size, part)
end)
`;
const PROJECT = { name: "small-game", tree: { $className: "DataModel", ServerScriptService: { $path: "src/ServerScriptService" } }, emitLegacyScripts: false };
const inPlace = (text) => ({ files: { "src/ServerScriptService/Main.server.luau": text }, project: PROJECT });

test("every planted mistake is found once, under the right rule; correct code stays quiet", async (t) => {
  if (!has("luau-lsp", "lute", "rojo")) return t.skip("luau-lsp, lute or rojo is not installed here");
  const look = { only: ["code"], options: { find: (name) => tools.find(name) } };
  const [bad, good] = await Promise.all([check(t, { ...inPlace(BAD), ...look }), check(t, { ...inPlace(GOOD), ...look })]);
  assert.deepEqual(good.result.rows.map((row) => `${row.name} ${row.state} ${row.say}`).filter((line) => !/ ok /.test(line)), []);
  const wanted = BAD.split("\n").map((line, i) => [i + 1, / --> ([\w-]+)$/.exec(line)?.[1]]).filter(([, rule]) => rule);
  assert.deepEqual(wanted.filter(([line, rule]) => !bad.some((row) => row.line === line && row.rule === rule)), [], short(bad).join("\n"));
  const extra = bad.filter((row) => row.rule !== "late-players" && !wanted.some(([line]) => line === row.line));
  assert.deepEqual(short(extra), []);
  assert.ok(bad.every((row) => row.file === "src/ServerScriptService/Main.server.luau"), "names of files as in the project");
  for (const [line] of wanted) assert.equal(bad.filter((row) => row.line === line).length, 1, `line ${line} is told once: ${short(bad.filter((row) => row.line === line)).join(" / ")}`);
});

test("where lute has no version, selene looks up the names", async (t) => {
  if (!has("selene")) return t.skip("selene is not installed here");
  const look = { only: ["names"], options: { find: (name) => (name === "selene" ? tools.find(name) : null) } };
  const [bad, good] = await Promise.all([check(t, { ...inPlace(BAD), ...look }), check(t, { ...inPlace(GOOD), ...look })]);
  assert.equal(good.result.rows[0].state, "ok");
  for (const line of [5, 6, 10, 11, 13]) assert.ok(bad.some((row) => row.line === line), `line ${line}: ${short(bad).join("\n")}`);
});

test("the own tests of a game run, and a wrong rule is named", async (t) => {
  if (!has("lune")) return t.skip("lune is not installed here");
  const rules = (sum) => ({ "src/ReplicatedStorage/Shared/Rules/Sum.luau": `--!strict\nreturn function(a: number, b: number): number\n\treturn a ${sum} b\nend\n`, "tests/sum.test.luau": `local process = require("@lune/process")\nlocal sum = require("../src/ReplicatedStorage/Shared/Rules/Sum")\nif sum(2, 3) ~= 5 then\n\tprint("BAD  two and three make five: " .. sum(2, 3))\n\tprocess.exit(1)\nend\n` });
  const more = { only: ["tests"], options: { find: (name) => tools.find(name) } };
  const [good, bad] = await Promise.all([check(t, { files: rules("+"), ...more }), check(t, { files: rules("*"), ...more })]);
  assert.deepEqual(good.result.rows.map((row) => [row.state, row.say]), [["ok", "1 test file of the game passes."]]);
  assert.deepEqual(bad.map((row) => [row.rule, row.file, row.say]), [["own-test", "tests/sum.test.luau", "A test fails: two and three make five: 6."]]);
  const without = await check(t, { files: rules("+"), only: ["tests"] });
  assert.equal(without.result.rows[0].state, "skipped");
});

test("a missing program is skipped and never ok", async (t) => {
  const { result } = await check(t, inPlace(GOOD));
  const row = (name) => result.rows.find((one) => one.name === name);
  assert.deepEqual([row("types").state, row("names").state], ["skipped", "skipped"]);
  assert.match(row("types").say, /not installed/);
  assert.equal(row("types").do, "rbx doctor --fix");
  assert.deepEqual([result.ok, result.bad, result.skipped], [false, 0, 2]);
});

test("a program that falls over is skipped with its own words", async (t) => {
  const root = folder(t), dead = async () => ({ code: 139, out: "", err: "Segmentation fault\n", late: false });
  put(root, { "src/A.luau": "return 1" });
  const more = { root, folders: ["src"], kitRoot: KIT, home: join(root, "home"), api, map: null };
  assert.match((await types({ ...more, run: dead, program: "luau-lsp" })).skipped, /stopped: Segmentation fault/);
  assert.match((await names({ ...more, run: dead, lute: "lute" })).skipped, /stopped: Segmentation fault/);
  assert.match((await types({ ...more, run: async () => ({ code: 124, out: "", err: "", late: true }), program: "luau-lsp" })).skipped, /60 seconds/);
});

test("answers of the programs are read on Windows as well", async () => {
  const root = "C:\\Users\\Bé Ơi\\My Game";
  assert.equal(inProject(root, "C:\\Users\\Bé Ơi\\My Game\\src\\Main.server.luau"), "src/Main.server.luau");
  assert.equal(inProject(root, "c:/users/bé ơi/my game/src/Main.server.luau"), "src/Main.server.luau");
  assert.equal(inProject(root, "file:///c%3A/Users/B%C3%A9%20%C6%A0i/My%20Game/src/100%25.luau"), "src/100%.luau");
  assert.equal(inProject(root, "file:///C:/Users/B%C3%A9%20%C6%A0i/My%20Game/src/A.luau"), "src/A.luau");
  assert.equal(inProject(root, "src\\Shared\\A.luau"), "src/Shared/A.luau");
  assert.equal(inProject("/home/be/My Game", "./src/A.luau"), "src/A.luau");
  assert.equal(inProject("/home/be/My Game/", "/home/be/My Game/src/A.luau"), "src/A.luau");
  // lines with \r\n and with the place in the game behind the name, as luau-lsp writes them with a source map
  const out = "src\\Main.server.luau [game/ServerScriptService/Main]:3:1-9: (E0) TypeError: Key 'Colour' not found in external type 'Part'\r\nsrc\\Main.server.luau [game/ServerScriptService/Main]:5:1-9: (E0) TypeError: Unknown global 'x'\r\n";
  const { findings } = await types({ root, folders: ["src"], kitRoot: KIT, api, map: null, program: "luau-lsp.exe", run: async () => ({ code: 1, out, err: "", late: false }) });
  assert.deepEqual(findings.map((one) => [one.rule, one.file, one.line, one.say]), [["engine-name", "src/Main.server.luau", 3, 'Part has no "Colour"; "Color" is meant.'], ["type", "src/Main.server.luau", 5, '"x" is known nowhere in this file.']]);
});
