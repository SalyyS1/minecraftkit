// Saves written by hand: many ways to write the same mistake, and many ways to write it rightly.
import assert from "node:assert/strict";
import { test } from "node:test";
import { check } from "./check-lib.mjs";
import { purse } from "./check-planted.mjs";

const look = async (t, text) => (await check(t, { files: { "src/ServerScriptService/Main.server.luau": `--!strict\n${text}\n` }, only: ["habits"] })).filter((row) => ["failed-load", "no-last-save"].includes(row.rule));
const KEEP = "if loaded[player] then\n\t\twrite(player)\n\tend";

const LOSES = {
  "nobody asks for ok": ["purses[player] = value or 0"],
  "a warning, and then on": ["if not ok then\n\twarn(value)\nend\npurses[player] = value or 0"],
  "0 in the branch of the failure": ["if ok then\n\tpurses[player] = value or 0\nelse\n\tpurses[player] = 0\nend"],
  "failed and new in one branch": ["if ok and value then\n\tpurses[player] = value\nelse\n\tpurses[player] = 0\nend"],
  "the value is replaced after the failure": ["if not ok then\n\tvalue = 0\nend\npurses[player] = value"],
  "a mark that nobody asks for": ["purses[player] = value or 0\nif ok then\n\tloaded[player] = true\nend"],
  "if ... then ... else": ["purses[player] = if ok and value then value else (value or 0)"],
};
const KEEPS = {
  "marked, and only marked ones are saved": ["if ok then\n\tpurses[player] = value or 0\n\tloaded[player] = true\nend", { write: KEEP }],
  "a warning, and out": ["if not ok then\n\twarn(value)\n\treturn\nend\npurses[player] = value or 0\nloaded[player] = true", { write: KEEP }],
  "0 to play with, but marked": ["purses[player] = value or 0\nif ok then\n\tloaded[player] = true\nend", { write: KEEP }],
  "the failure is marked": ["if ok then\n\tpurses[player] = value or 0\nelse\n\tpurses[player] = 0\n\tplayer:SetAttribute(\"Lost\", true)\nend", { write: "if not player:GetAttribute(\"Lost\") then\n\t\twrite(player)\n\tend" }],
  "only a purse that exists is saved": ["if ok then\n\tpurses[player] = value or 0\nend", { write: "if purses[player] then\n\t\twrite(player)\n\tend" }],
};

test("whoever goes on with 0 after a failed load is found", async (t) => {
  for (const [name, [load, more]] of Object.entries(LOSES)) await t.test(name, async (u) => {
    const rows = await look(u, purse(load, more));
    assert.deepEqual(rows.map((row) => `${row.rule} ${row.state}`), ["failed-load bad"], JSON.stringify(rows));
  });
});

test("whoever remembers what was loaded is left in peace", async (t) => {
  for (const [name, [load, more]] of Object.entries(KEEPS)) await t.test(name, async (u) => assert.deepEqual((await look(u, purse(load, more))).map((row) => `${row.line} ${row.say}`), []));
});

test("nobody remembers the failure: worth a look, because leaving writes over the save", async (t) => {
  const rows = await look(t, purse("if ok and value then\n\tpurses[player] = value\nend"));
  assert.deepEqual(rows.map((row) => `${row.rule} ${row.state}`), ["failed-load look"]);
});

test("a ranking, a store that is only read, and the saves of the kit are no such case", async (t) => {
  const ranking = purse("purses[player] = value or 0", { close: "" }).replace("GetDataStore", "GetOrderedDataStore"), reads = `local store = game:GetService("DataStoreService"):GetDataStore("News")\nlocal ok, value = pcall(function()\n\treturn store:GetAsync("today")\nend)\nprint(ok, value or 0)`;
  for (const text of [ranking, reads]) assert.deepEqual(await look(t, text), []);
});

test("with leaderstats and the store's own function in pcall, as many films show it", async (t) => {
  const text = `local store = game:GetService("DataStoreService"):GetDataStore("Coins")
game.Players.PlayerAdded:Connect(function(player)
	local coins = Instance.new("IntValue")
	coins.Name = "Coins"
	coins.Parent = player
	local success, data = pcall(store.GetAsync, store, player.UserId)
	coins.Value = data or 0
end)
game.Players.PlayerRemoving:Connect(function(player)
	pcall(store.SetAsync, store, player.UserId, (player :: any).Coins.Value)
end)`;
  assert.deepEqual((await look(t, text)).map((row) => `${row.rule} ${row.state} ${row.line}`).sort(), ["failed-load bad 8", "no-last-save bad 11"]);
});
