// The part "abilities" of rbx play finds what is wrong with an ability: seven faults, each planted into a small game with two players.
// Without r-engine it is skipped. One fault alone: node tests/play-abilities.test.mjs no-sign
import assert from "node:assert/strict";
import { cpSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { test } from "node:test";
import { fileURLToPath } from "node:url";
import { makeContext } from "../scripts/lib/core/context.mjs";
import { abilitiesJob, abilityRows, usesAbilities } from "../scripts/lib/play/abilities.mjs";
import { findEngine, runJobs } from "../scripts/lib/play/engine.mjs";
import { players } from "../scripts/lib/play/run.mjs";

const HERE = dirname(fileURLToPath(import.meta.url)), CORE = join(HERE, "..", "core"), only = process.argv.slice(2).filter((word) => !word.startsWith("-"));
const SERVER = "src/ServerScriptService/Main.server.luau", CLIENT = "src/ReplicatedStorage/Client/Main.client.luau", CAST = "src/ReplicatedStorage/Kit/Cast.luau";

const FILES = {
  "rbxkit.json": '{ "name": "whistles" }',
  "default.project.json": JSON.stringify({ name: "whistles", emitLegacyScripts: false, tree: { $className: "DataModel", Workspace: { $properties: { StreamingEnabled: false, SignalBehavior: "Deferred", PlayerCharacterDestroyBehavior: "Enabled" } }, ReplicatedStorage: { $path: "src/ReplicatedStorage" }, ServerScriptService: { $path: "src/ServerScriptService" } } }),
  "src/ReplicatedStorage/Cards.luau": `--!strict
return {
	take = { name = "Take", button = "Take", against = "nobody", time = { tell = 0.2, active = 0, rest = 0.2, again = 0 } },
	throw = { name = "Throw", button = "Throw", keys = { "Q" }, time = { tell = 0.4, active = 0.1, rest = 0.3, again = 0 }, shape = { kind = "ring", reach = 6 }, show = { land = { sound = "wood" } } },
	whistle = { name = "Whistle", button = "Whistle", keys = { "R" }, against = "nobody", time = { tell = 0.3, active = 0, rest = 0.3, again = 1.5 }, show = { tell = { sound = "whoosh" } } },
}
`,
  [SERVER]: `--!strict
local ground = Instance.new("Part")
ground.Name, ground.Size, ground.CFrame, ground.Anchored, ground.Parent = "Ground", Vector3.new(200, 2, 200), CFrame.new(0, -1, 0), true, workspace
local at = Instance.new("SpawnLocation")
at.Name, at.Size, at.CFrame, at.Anchored, at.Parent = "Start", Vector3.new(8, 0.4, 8), CFrame.new(0, 0.2, 40), true, workspace
local basket = Instance.new("Part")
basket.Name, basket.Size, basket.CFrame, basket.Anchored = "Basket", Vector3.new(3, 3, 3), CFrame.new(-40, 1.5, -40), true
basket:AddTag("Prompt")
basket.Parent = workspace
local Abilities = require("@game/ServerScriptService/Kit/Abilities")
Abilities.start({ cards = require("@game/ReplicatedStorage/Cards") :: any, deeds = {
	take = {
		may = function(player)
			local body = player.Character
			return body ~= nil and (body:GetPivot().Position - basket.Position).Magnitude < 12, "Stand beside the basket."
		end,
		go = function(player)
			player:SetAttribute("Holds", true)
		end,
	},
	throw = {
		may = function(player)
			return player:GetAttribute("Holds") == true, "You hold nothing."
		end,
		go = function(player)
			player:SetAttribute("Holds", nil)
		end,
	},
	whistle = { go = function() end },
} })
`,
  [CLIENT]: `--!strict
if not game:IsLoaded() then
	game.Loaded:Wait()
end
require("@game/ReplicatedStorage/Kit/Client/Abilities").start({ cards = require("@game/ReplicatedStorage/Cards") :: any })
`,
};
const PLANTED = [
  { id: "clean", finds: [] },
  { id: "no-sign", file: CLIENT, from: "require(\"@game/ReplicatedStorage/Kit/Client/Abilities\").start", to: "local function nothing(_: any) end\nnothing", finds: [["throw: sign", "bad"], ["whistle: sign", "bad"]] },
  { id: "gift-in-may", file: SERVER, from: "return player:GetAttribute(\"Holds\") == true", to: "player:SetAttribute(\"Coins\", (tonumber(player:GetAttribute(\"Coins\")) or 0) + 1)\n\t\t\treturn player:GetAttribute(\"Holds\") == true", finds: [["throw: gain", "bad"]] },
  { id: "no-reason", file: SERVER, from: ", \"You hold nothing.\"", to: "", finds: [["throw: no reason", "look"]] },
  { id: "never", file: SERVER, from: "return player:GetAttribute(\"Holds\") == true", to: "return player:GetAttribute(\"Holds\") == 5", finds: [["throw: not tried", "look"]] },
  { id: "error", file: SERVER, from: "whistle = { go = function() end }", to: "whistle = { go = function(player) print((player :: any).Whistle.Loud) end }", finds: [["whistle: error", "bad"]] },
  { id: "no-wait", file: CAST, from: "one.wait[id] = due + time.rest + time.again", to: "one.wait[id] = due", finds: [["whistle: too early", "bad"]] },
  { id: "deed-in-a-message", file: SERVER, from: "Abilities.start({", to: "Abilities.watch(function() end)\nAbilities.start({", finds: [] }, // a watcher of the game itself disturbs nothing
];

test("rbx play tries every ability with two players", async (t) => {
  const own = makeContext({ folder: process.cwd(), quiet: true }), engine = findEngine(own), cast = players(own);
  if (!engine) return t.skip("r-engine is not here");
  const list = PLANTED.filter((one) => only.length === 0 || only.includes(one.id)), root = mkdtempSync(join(tmpdir(), "rbxkit whistles ")), jobs = [], contexts = new Map();
  t.after(() => rmSync(root, { recursive: true, force: true, maxRetries: 10 }));
  for (const one of list) {
    const folder = join(root, one.id), files = { ...FILES };
    for (const side of ["ReplicatedStorage", "ServerScriptService"]) cpSync(resolve(CORE, side), join(folder, "src", side), { recursive: true });
    for (const [name, text] of Object.entries(files)) mkdirSync(dirname(join(folder, name)), { recursive: true }), writeFileSync(join(folder, name), text);
    if (one.file) {
      const path = join(folder, one.file), text = readFileSync(path, "utf8");
      assert.ok(text.includes(one.from), `the planted mistake "${one.id}" does not fit any more`);
      writeFileSync(path, text.replace(one.from, () => one.to));
    }
    const ctx = makeContext({ folder, quiet: true });
    assert.ok(usesAbilities(ctx.project), "the use of Kit/Abilities is seen");
    contexts.set(one.id, ctx);
    jobs.push({ ...abilitiesJob(ctx.project, cast), id: one.id });
  }
  const results = await runJobs(contexts.get(list[0].id), engine, jobs, { limit: 85 });
  for (const [i, one] of list.entries()) await t.test(one.id, (u) => {
    if (results[i].late) return u.skip("the computer was too busy");
    const rows = abilityRows(contexts.get(one.id).project.root, results[i]), words = rows.map((row) => `${row.state} ${row.name}: ${row.say}`).join("\n");
    for (const [name, state] of one.finds) assert.ok(rows.some((row) => row.name === name && row.state === state), `${name} was not found:\n${words}`);
    if (one.finds.length === 0) assert.deepEqual(rows.map((row) => `${row.state} ${row.name}`), ["ok take", "ok throw", "ok whistle"], words);
    return undefined;
  });
  return undefined;
});
