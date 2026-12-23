// One planted mistake for every rule of rbx check, and its clean twin: nearly the same game, about which the check must be silent.
//   rule: { bad: game, good: game, at: "line of the file where it must be found", also: [other rules this mistake breaks too], says: /words/ }
// A game is what check-lib.mjs adds to the small clean game. Keys and addresses are put together from pieces, so that nobody
// who searches this repository for leaked keys is woken up by a test.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { harbour } from "./cards-lib.mjs";
import { KIT, PART, part } from "./check-lib.mjs";

const strict = (text) => `--!strict\n${text}\n`;
const server = (text, more = {}) => ({ files: { "src/ServerScriptService/Main.server.luau": strict(text) }, ...more });
const client = (text, more = {}) => ({ files: { "src/ReplicatedStorage/Client/Main.client.luau": strict(text) }, ...more, place: { SoundService: [["AudioPlayer", { Name: "Waves" }]], ...more.place } });
const shared = (name, text, more = {}) => ({ files: { [`src/ReplicatedStorage/Shared/${name}.luau`]: strict(text) }, ...more });
const world = (...things) => ({ place: { Workspace: things } });
const screen = (...things) => ({ place: { StarterGui: [["ScreenGui", { Name: "Hud" }, things]] } });
const times = (count, make) => Array.from({ length: count }, (_, i) => make(i));

// A game with a list of messages: list = lines of Net.define, then the two sides
const talk = (list, onServer, onClient, more = {}) => client("", {
  ...more,
  files: {
    "src/ReplicatedStorage/Shared/Messages.luau": strict(`local Net = require("@game/ReplicatedStorage/Kit/Net")\nreturn Net.define({\n${list}\n})`),
    "src/ServerScriptService/Main.server.luau": strict(`local Messages = require("@game/ReplicatedStorage/Shared/Messages")\n${onServer}`),
    "src/ReplicatedStorage/Client/Main.client.luau": strict(`local Messages = require("@game/ReplicatedStorage/Shared/Messages")\n${onClient}`),
    ...more.files,
  },
});
const BUY = `	buy = { from = "client", rate = 4, args = { Net.id(24), Net.whole(1, 99) } },`;
const LISTEN = `local prices: { [string]: number } = { apple = 3 }
local purse: { [Player]: number } = {}
Messages.buy:listen(function(player: Player, item: string, count: number)
	local price = prices[item]
	if price and (purse[player] or 0) >= price * count then
		purse[player] -= price * count
	end
end)`;
const raw = (text, more) => server(`local remote = workspace:FindFirstChildOfClass("RemoteEvent") :: RemoteEvent\nlocal purse: { [Player]: number } = {}\n${text}\nprint(purse)`, more);

const TWEEN = `local TweenService = game:GetService("TweenService")\nlocal wall = Instance.new("Part")\n`;
const curve = "TweenInfo.new(1, Enum.EasingStyle.Quint)";
const SHELL = "-- ".repeat(1);
const key = ["sk", "live", "9fK2mQ7xV4tB8nR1"].join("_");
const hook = ["https://disc", "ord.com/api/web", "hooks/1234567890/abcDEF"].join("");
const cookie = ["_|WARN", "ING:-DO-NOT-SHARE-", "THIS.--"].join("");
const brown = ["Atmosphere", { Density: 0.4, Color: [199, 170, 107], Decay: [92, 60, 13] }];
const house = (i) => part({ Name: `Wall${i}`, CFrame: [i * 7 - 60, 3, -30 - (i % 5) * 6, 0.98, 0, 0.198, 0, 1, 0, -0.198, 0, 0.98], Size: [5, 6 + (i % 3), 1] });
const map = (kids) => JSON.stringify({ name: "small-game", className: "DataModel", children: kids });
const gui = (cls, props, kids) => [cls, { BorderSizePixel: 0, ...props }, kids];
const FONT = { Font: "GothamBold" };

// One sound of the kit that is silent before an upload, one that comes from the store, one that every Roblox has
function soundCase(kind) {
  const { sounds } = JSON.parse(readFileSync(join(KIT, "data", "sounds.json"), "utf8")), of = { silent: (one) => !one.store && !one.builtin, store: (one) => Boolean(one.store), builtin: (one) => !one.store && Boolean(one.builtin) };
  const play = (one) => client(`local Sounds = require("@game/ReplicatedStorage/Kit/Client/Sounds")\nSounds.play("${one.id}")`);
  const [bad, good] = [sounds.find(of[kind]), sounds.find(of.builtin)];
  return bad && good ? { bad: play(bad), good: play(good), at: kind === "silent" ? 3 : undefined } : { direct: "the kit has no such sound now", bad: {}, good: {} };
}

// A purse saved by hand. load: the lines after the save was asked for, with ok and value; write: around the saving; close: when the server ends.
export const purse = (load, { write = "write(player)", close = "game:BindToClose(function()\n\tfor _, player in Players:GetPlayers() do\n\t\twrite(player)\n\tend\nend)" } = {}) => `local Players = game:GetService("Players")
local store = game:GetService("DataStoreService"):GetDataStore("Coins")
local purses: { [Player]: number } = {}
local loaded: { [Player]: boolean } = {}
local function write(player: Player)
	local ok, why = pcall(function()
		store:SetAsync("User_" .. player.UserId, purses[player])
	end)
	if not ok then
		warn(why)
	end
end
local function join(player: Player)
	local ok, value = pcall(function()
		return store:GetAsync("User_" .. player.UserId)
	end)
${load.replace(/^/gm, "\t")}
end
Players.PlayerAdded:Connect(join)
for _, player in Players:GetPlayers() do
	task.spawn(join, player)
end
Players.PlayerRemoving:Connect(function(player)
	${write}
	loaded[player] = nil
end)
${close}`;
const KEEP = "if loaded[player] then\n\t\twrite(player)\n\tend", RIGHT = "if ok then\n\tpurses[player] = value or 0\n\tloaded[player] = true\nelse\n\tplayer:Kick(\"Please join again.\")\nend";

export const PLANTED = {
  // types
  "syntax": { bad: server("local x = 1 +"), good: server("local x = 1 + 1\nprint(x)") },
  "strict": { bad: { files: { ".luaurc": "{}", "src/ServerScriptService/Main.server.luau": "print(1)\n" } }, good: { files: { ".luaurc": "{}", "src/ServerScriptService/Main.server.luau": "--!strict\nprint(1)\n" } } },

  // habits
  "tween-name": { bad: client(`${TWEEN}TweenService:Create(wall, ${curve}, { Transparncy = 1 }):Play()`), good: client(`${TWEEN}TweenService:Create(wall, ${curve}, { Transparency = 1 }):Play()`), at: 4, says: /"Transparency" is meant/ },
  "server-tween": { bad: server(`${TWEEN}TweenService:Create(wall, ${curve}, { Transparency = 1 }):Play()`), good: client(`${TWEEN}TweenService:Create(wall, ${curve}, { Transparency = 1 }):Play()`), at: 4 },
  "property-name": {
    bad: client(`local UI = require("@game/ReplicatedStorage/Kit/Client/UI")\nUI.make("Frame", { Size = UDim2.fromScale(1, 1), BackgroundColour3 = Color3.new(1, 1, 1) })`),
    good: client(`local UI = require("@game/ReplicatedStorage/Kit/Client/UI")\nUI.make("Frame", { Size = UDim2.fromScale(1, 1), BackgroundColor3 = Color3.new(1, 1, 1) })`), at: 3,
  },
  "degrees": { bad: server("local turn = CFrame.Angles(0, 90, 0)\nprint(turn)"), good: server("local turn = CFrame.Angles(0, math.rad(90), 0) * CFrame.Angles(0, 1.57, 0)\nprint(turn)"), at: 2, says: /90/ },
  "radians": { bad: server(`local wall = Instance.new("Part")\nwall.Orientation = Vector3.new(0, math.rad(90), 0)`), good: server(`local wall = Instance.new("Part")\nwall.Orientation = Vector3.new(0, 90, 0)`), at: 3 },
  "saved-position": {
    bad: { files: { "world/make.luau": strict(`local roblox = require("@lune/roblox")\nlocal wall = roblox.Instance.new("Part")\nwall.Position = roblox.Vector3.new(0, 5, 0)`) } },
    good: { files: { "world/make.luau": strict(`local roblox = require("@lune/roblox")\nlocal wall = roblox.Instance.new("Part")\nwall.CFrame = roblox.CFrame.new(0, 5, 0)`) } }, at: 4,
  },
  "old-wait": { bad: server("wait(1)"), good: server("task.wait(1)\nlocal function wait() end\nwait()"), at: 2 },
  "place-only": { bad: server("workspace.StreamingEnabled = true"), good: server("workspace.Gravity = 120"), at: 2 },
  "old-input": { bad: client(`local actions = game:GetService("ContextActionService")\nprint(actions)`), good: client(`local input = game:GetService("UserInputService")\nprint(input)`), at: 2 },
  "touch-guess": { bad: client(`local input = game:GetService("UserInputService")\nlocal phone = input.TouchEnabled and not input.KeyboardEnabled\nprint(phone)`), good: client(`local input = game:GetService("UserInputService")\nlocal phone = input.PreferredInput == Enum.PreferredInput.Touch\nprint(phone)`), at: 3 },
  "avatar-joint": {
    bad: server(`local Players = game:GetService("Players")\nPlayers.PlayerAdded:Connect(function(player: Player)\n\tplayer.CharacterAdded:Connect(function(character: Model)\n\t\tprint(character:FindFirstChildOfClass("Motor6D"))\n\tend)\nend)`),
    good: server(`local robot = Instance.new("Model")\nprint(robot:FindFirstChildOfClass("Motor6D"))\nlocal Players = game:GetService("Players")\nPlayers.PlayerAdded:Connect(function(player: Player)\n\tplayer.CharacterAdded:Connect(function(character: Model)\n\t\tprint(character.Name)\n\tend)\nend)`), at: 5,
  },
  "old-mover": { bad: server(`print(Instance.new("BodyVelocity"))`), good: server(`print(Instance.new("LinearVelocity"))`), at: 2, says: /LinearVelocity|BodyVelocity/ },
  "old-sound": { bad: client(`print(Instance.new("Sound"))`), good: client(`print(Instance.new("AudioPlayer"))`), at: 2 },
  "wrong-place": { bad: { files: { "src/ServerScriptService/Hud.client.luau": strict("print(1)") }, place: { SoundService: [["AudioPlayer", {}]] } }, good: client("print(1)") },
  "runs-twice": { bad: { files: { "src/StarterPlayer/StarterPlayerScripts/Main.client.luau": strict("print(1)") }, place: { SoundService: [["AudioPlayer", {}]] } }, good: client("print(1)") },
  "freeze": { bad: server("while true do\n\tlocal number = math.random()\n\tprint(number)\nend"), good: server("while true do\n\tlocal number = math.random()\n\tprint(number)\n\ttask.wait(1)\nend"), at: 2 },
  "endless-wait": { bad: server(`local player = game:GetService("Players"):GetPlayers()[1]\nrepeat task.wait() until player.Character`), good: server(`local player = game:GetService("Players"):GetPlayers()[1]\nrepeat task.wait() until player.Character or not player.Parent`), at: 3 },
  "failed-load": { bad: server(purse("purses[player] = value or 0\nprint(ok)")), good: server(purse(RIGHT, { write: KEEP })), at: 18, says: /goes on with a start value here, and line 8 saves it/ },
  "no-last-save": { bad: server(purse(RIGHT, { write: KEEP, close: "" })), good: server(purse(RIGHT, { write: KEEP })), at: 8 },
  "always-same": { bad: server("local open = math.random() > 0.5 and false or true\nprint(open)"), good: server("local open = if math.random() > 0.5 then false else true\nprint(open)"), at: 2 },
  "double-key": { bad: shared("Prices", "return {\n\tapple = 3,\n\tapple = 5,\n}"), good: shared("Prices", "return {\n\tapple = 3,\n\tpear = 5,\n}"), at: 4 },
  "late-players": {
    bad: server(`local Players = game:GetService("Players")\ntask.wait(2)\nPlayers.PlayerAdded:Connect(function(player)\n\tprint(player.Name)\nend)`),
    good: server(`local Players = game:GetService("Players")\ntask.wait(2)\nlocal function greet(player: Player)\n\tprint(player.Name)\nend\nPlayers.PlayerAdded:Connect(greet)\nfor _, player in Players:GetPlayers() do\n\tgreet(player)\nend`), at: 4,
  },
  "no-pcall": {
    bad: server(`local store = game:GetService("DataStoreService"):GetDataStore("Scores")\nprint(store:GetAsync("best"))`),
    good: server(`local store = game:GetService("DataStoreService"):GetDataStore("Scores")\nprint(pcall(function()\n\treturn store:GetAsync("best")\nend))`), at: 3,
  },
  "save-by-name": {
    bad: server(`local store = game:GetService("DataStoreService"):GetDataStore("Scores")\ngame:GetService("Players").PlayerRemoving:Connect(function(player)\n\tpcall(function()\n\t\tstore:SetAsync(player.Name, 1)\n\tend)\nend)\ngame:BindToClose(function()\n\ttask.wait(3)\nend)`),
    good: server(`local store = game:GetService("DataStoreService"):GetDataStore("Scores")\ngame:GetService("Players").PlayerRemoving:Connect(function(player)\n\tpcall(function()\n\t\tstore:SetAsync("User_" .. player.UserId, 1)\n\tend)\nend)\ngame:BindToClose(function()\n\ttask.wait(3)\nend)`), at: 5,
  },
  "kit-changed": {
    get bad() { return { files: { "src/ReplicatedStorage/Kit/Format.luau": `${readFileSync(join(KIT, "core/ReplicatedStorage/Kit/Format.luau"), "utf8")}-- mine\n` } }; },
    get good() { return { files: { "src/ReplicatedStorage/Kit/Format.luau": readFileSync(join(KIT, "core/ReplicatedStorage/Kit/Format.luau"), "utf8").replace(/\n/g, "\r\n") } }; },
  },

  // wiring
  "message-unknown": { bad: talk(BUY, `${LISTEN}\nMessages.buuy:listen(function(player: Player)\n\tprint(player)\nend)`, `Messages.buy:send("apple", 3)`), good: talk(BUY, LISTEN, `Messages.buy:send("apple", 3)`), says: /"buy" is meant/ },
  "message-direction": { bad: talk(`${BUY}\n\tnotice = { from = "server", args = { Net.text(80) } },`, LISTEN, `Messages.buy:send("apple", 3)\nMessages.notice:send("Hello")`), good: talk(`${BUY}\n\tnotice = { from = "server", args = { Net.text(80) } },`, `${LISTEN}\nMessages.notice:sendAll("Hello")`, `Messages.buy:send("apple", 3)\nMessages.notice:listen(function(text: string)\n\tprint(text)\nend)`), at: 4 },
  "message-count": { bad: talk(BUY, LISTEN, `Messages.buy:send("apple", 3, true)`), good: talk(BUY, LISTEN, `Messages.buy:send("apple", 3)`), at: 3, says: /3 values/ },
  "message-deaf": { bad: talk(`${BUY}\n\topen = { from = "client" },`, LISTEN, `Messages.buy:send("apple", 3)\nMessages.open:send()`), good: talk(`${BUY}\n\topen = { from = "client" },`, `${LISTEN}\nMessages.open:listen(function(player: Player)\n\tplayer:SetAttribute("Open", true)\nend)`, `Messages.buy:send("apple", 3)\nMessages.open:send()`), at: 4 },
  "message-idle": { bad: talk(`${BUY}\n\topen = { from = "client" },`, LISTEN, `Messages.buy:send("apple", 3)`), good: talk(BUY, LISTEN, `Messages.buy:send("apple", 3)`), at: 5 },
  "name-nowhere": { bad: server(`print(workspace:WaitForChild("Buton"))`, world(part({ Name: "Button" }))), good: server(`print(workspace:WaitForChild("Button"))`, world(part({ Name: "Button" }))), at: 2, says: /waits for ever/ },
  "feel-name": { bad: client(`local Effects = require("@game/ReplicatedStorage/Kit/Client/Effects")\nEffects.play("explosoin", Vector3.zero)`), good: client(`local Effects = require("@game/ReplicatedStorage/Kit/Client/Effects")\nEffects.play("explosion", Vector3.zero)`), at: 3, says: /explosion/, still: ["silent-sound", "unheard-sound"] },
  "mark-deaf": {
    bad: server(`print("nobody listens")`, world(part({ $tags: ["Coin"] }), part({ $tags: ["Coin"], CFrame: [9, 5, 0] }))),
    good: server(`local coins = game:GetService("CollectionService"):GetTagged("Coin")\nfor _, coin in coins do\n\t(coin :: BasePart).Touched:Connect(print)\nend`, world(part({ $tags: ["Coin"] }), part({ $tags: ["Coin"], CFrame: [9, 5, 0] }))),
    says: /2 things carry the tag "Coin".*nothing happens/,
  },
  "tag-nowhere": { bad: server(`print(game:GetService("CollectionService"):GetTagged("Shelll"))`, world(part({ $tags: ["Shell"] }))), good: server(`print(game:GetService("CollectionService"):GetTagged("Shell"))`, world(part({ $tags: ["Shell"] }))), at: 2 },
  "attribute-nowhere": { bad: server(`print(workspace.Terrain:GetAttribute("Vlaue"))`, world(part({ $attributes: { Value: 5 } }))), good: server(`print(workspace.Terrain:GetAttribute("Value"))`, world(part({ $attributes: { Value: 5 } }))), at: 2 },

  // dates
  "ending": {
    bad: server(`local Players = game:GetService("Players")\nPlayers.PlayerAdded:Connect(function(player: Player)\n\tplayer.Chatted:Connect(print)\nend)`),
    good: server(`local command = Instance.new("TextChatCommand")\ncommand.Triggered:Connect(function(from: TextSource)\n\tprint(from.UserId)\nend)`), at: 4, says: /1 May 2027/,
  },
  "ended": {
    bad: { ...server(`local Players = game:GetService("Players")\nPlayers.PlayerAdded:Connect(function(player: Player)\n\tplayer.Chatted:Connect(print)\nend)`), options: { now: new Date("2027-05-02T00:00:00Z") } },
    good: { ...server(`local Players = game:GetService("Players")\nPlayers.PlayerAdded:Connect(function(player: Player)\n\tprint(player)\nend)`), options: { now: new Date("2027-05-02T00:00:00Z") } }, at: 4,
  },

  // messages: what a cheater could do
  "raw-remote": { bad: talk(BUY, `${LISTEN}\nlocal remote = Instance.new("RemoteEvent")\nremote.Parent = workspace`, `Messages.buy:send("apple", 3)`), good: talk(BUY, LISTEN, `Messages.buy:send("apple", 3)`) },
  "sender-ignored": { bad: talk(`	open = { from = "client" },`, `Messages.open:listen(function(_player: Player)\n\tworkspace.Terrain:SetAttribute("Open", true)\nend)`, `Messages.open:send()`), good: talk(`	open = { from = "client" },`, `Messages.open:listen(function(player: Player)\n\tplayer:SetAttribute("Open", true)\nend)`, `Messages.open:send()`), at: 3 },
  "player-says-price": {
    bad: talk(`	sell = { from = "client", args = { Net.whole(1, 999) } },`, `local purse: { [Player]: number } = {}\nMessages.sell:listen(function(player: Player, price: number)\n\tpurse[player] += price\nend)`, `Messages.sell:send(5)`),
    good: talk(BUY, LISTEN, `Messages.buy:send("apple", 3)`), at: 5,
  },
  "player-picks-code": {
    bad: talk(`	act = { from = "client", args = { Net.id(24) } },`, `local acts: { [string]: (Player) -> () } = { jump = print }\nMessages.act:listen(function(player: Player, name: string)\n\tacts[name](player)\nend)`, `Messages.act:send("jump")`),
    good: talk(`	act = { from = "client", args = { Net.id(24) } },`, `local acts: { [string]: (Player) -> () } = { jump = print }\nMessages.act:listen(function(player: Player, name: string)\n\tif name == "jump" then\n\t\tacts.jump(player)\n\tend\nend)`, `Messages.act:send("jump")`), at: 5,
  },
  "player-loads-code": {
    bad: talk(`	load = { from = "client", args = { Net.object("ModuleScript") } },`, `Messages.load:listen(function(player: Player, module: ModuleScript)\n\tprint(player, require(module) :: any)\nend)`, `Messages.load:send(script)`),
    good: talk(`	load = { from = "client", args = { Net.object("ModuleScript") } },`, `Messages.load:listen(function(player: Player, module: ModuleScript)\n\tprint(player, module)\nend)`, `Messages.load:send(script)`), at: 4,
  },
  "passed-on": {
    bad: talk(`	cry = { from = "client", args = { Net.text(60) } },\n	heard = { from = "server", args = { Net.text(60) } },`, `Messages.cry:listen(function(player: Player, words: string)\n\tMessages.heard:sendAll(words)\n\tprint(player)\nend)`, `Messages.cry:send("hey")\nMessages.heard:listen(print)`),
    good: talk(`	cry = { from = "client", args = { Net.id(9) } },\n	heard = { from = "server", args = { Net.text(60) } },`, `local cries: { [string]: string } = { help = "Help me" }\nMessages.cry:listen(function(player: Player, id: string)\n\tlocal words = cries[id]\n\tif words then\n\t\tMessages.heard:sendAll(words)\n\tend\n\tprint(player)\nend)`, `Messages.cry:send("help")\nMessages.heard:listen(print)`), at: 4, also: ["unfiltered-text"],
  },
  "unchecked-number": { bad: raw(`remote.OnServerEvent:Connect(function(player, amount)\n\tif purse[player] > amount then\n\t\tprint(amount)\n\tend\nend)`), good: raw(`remote.OnServerEvent:Connect(function(player, amount)\n\tif typeof(amount) == "number" and amount % 1 == 0 and purse[player] > amount then\n\t\tprint(amount)\n\tend\nend)`), also: ["raw-remote"], still: ["raw-remote"], at: 4 },
  "no-rate": { bad: talk(BUY.replace("rate = 4", "rate = 500"), LISTEN, `Messages.buy:send("apple", 3)`), good: talk(BUY, LISTEN, `Messages.buy:send("apple", 3)`), at: 4 },
  "no-args": { bad: talk(BUY.replace("Net.id(24)", "Net.any()"), LISTEN, `Messages.buy:send("apple", 3)`), good: talk(BUY, LISTEN, `Messages.buy:send("apple", 3)`), at: 4 },
  "client-invoke": { bad: server(`local ask = workspace:FindFirstChildOfClass("RemoteFunction") :: RemoteFunction\ngame:GetService("Players").PlayerAdded:Connect(function(player)\n\tprint(ask:InvokeClient(player))\nend)`), good: server(`game:GetService("Players").PlayerAdded:Connect(function(player)\n\tprint(player)\nend)`), at: 4 },
  "wide-search": {
    bad: talk(`	use = { from = "client", args = { Net.id(24) } },`, `Messages.use:listen(function(player: Player, name: string)\n\tprint(player, workspace:FindFirstChild(name))\nend)`, `Messages.use:send("Lever")`),
    good: talk(`	use = { from = "client", args = { Net.id(24) } },`, `local levers = Instance.new("Folder")\nMessages.use:listen(function(player: Player, name: string)\n\tprint(player, levers:FindFirstChild(name))\nend)`, `Messages.use:send("Lever")`), at: 4,
  },

  // secrets
  "secret": { bad: server(`local apiKey = "${key}"\nprint(apiKey)`), good: server(`local apiKey = "your-key-goes-here"\nprint(apiKey)`), at: 2 },
  "webhook": { bad: server(`local address = "${hook}"\nprint(address)`), good: server(`local address = game:GetService("HttpService"):GetSecret("reports")\nprint(address)`), at: 2 },
  "login-cookie": { bad: { files: { "GAME.md": `# Notes\n${cookie}\n` } }, good: { files: { "GAME.md": "# Notes\nNever share a login.\n" } }, at: 2 },

  // foreign code
  "load-by-number": { bad: server("local tools = require(1234567890)\nprint(tools)"), good: server(`local tools = require("@game/ServerScriptService/Tools")\nprint(tools)`), at: 2 },
  "hidden-code": { bad: server(`local name = string.char(${[..."loadstring"].map((c) => c.charCodeAt(0)).join(", ")})\nprint(name)`), good: server(`local name = string.char(76, 101)\nprint(name)`), at: 2, says: /loadstring/ },
  "code-from-text": { bad: server(`local run = loadstring("print(1)")\nprint(run)`), good: server(`local text = "loadstring is not used here"\nprint(text)`), at: 2 },
  "odd-letters": { bad: server(`local a\u200bb = 1`), good: server(`local ab = "Tiếng Việt, 日本 and Ünï"\nprint(ab)`), at: 2, also: ["syntax", "mixed-language"] },
  "far-code": { bad: server(`print(1)${" ".repeat(200)}print(2)`), good: server(`print(1)${" ".repeat(200)}-- a note far away${"\n".repeat(20)}print(2)`), at: 2 },
  "foreign-address": { bad: server(`local http = game:GetService("HttpService")\npcall(function()\n\treturn http:GetAsync("https://example.com/orders")\nend)`), good: server(`local http = game:GetService("HttpService")\nprint(http:JSONEncode({ 1 }))`), at: 4, says: /example\.com/ },
  "plugin-code": { bad: server(`local bar = plugin:CreateToolbar("Helper")\nprint(bar)`), good: server(`local plugin = 1\nprint(plugin)`), at: 2 },
  "script-in-model": {
    bad: { files: { "gen/sourcemap.json": map([]) }, ...world(["Model", { Name: "Tree" }, [["Script", { Name: "Leaves", Source: "print(1)" }]]]) },
    good: { files: { "gen/sourcemap.json": map([{ name: "ServerScriptService", className: "ServerScriptService", children: [{ name: "Main", className: "Script", filePaths: ["src/ServerScriptService/Main.server.luau"] }] }]), "src/ServerScriptService/Main.server.luau": strict("print(1)") }, place: { ServerScriptService: [["Script", { Name: "Main", RunContext: "Server", Source: "print(1)" }]] } }, also: ["script-on-part"],
  },
  "extra-admin": { bad: { place: { ServerScriptService: [["Model", { Name: "Adonis_Loader" }]] } }, good: { place: { ServerScriptService: [["Folder", { Name: "Tools" }]] } } },

  // the file
  "unknown-class": { bad: world(["Lantern", { Name: "Lamp" }]), good: world(["Folder", { Name: "Lamp" }]) },
  "unknown-property": { bad: world(part({ Transparncy: { type: "float", value: 0.5 } })), good: world(part({ Transparency: 0.5 })), says: /"Transparency" is meant/ },
  "never-read": { bad: world(part({ CFrame: null, Position: { type: "Vector3", value: [10, 20, 30] } })), good: world(part({ CFrame: [10, 20, 30] })) },
  "wrong-item": { bad: world(part({ Material: 4711 })), good: world(part({ Material: "Slate" })), also: ["grey-left"] },
  "stale-place": { bad: { options: { fits: false } }, good: { options: { fits: true } } },
  "broken-place": { bad: { text: "this is no place" }, good: {} },
  "too-large": { direct: "a place of 101 MB is not written to the disk for a test", bad: {}, good: {} },
  "setting": { bad: { set: { MaterialService: { Use2022Materials: null } } }, good: {} },
  "setting-advice": { bad: { set: { Workspace: { SignalBehavior: null } } }, good: {} },
  "loose-part": { bad: world(part({ Name: "Barrel", Anchored: false })), good: world(part({ Name: "Barrel", Anchored: false, $ref: "a" }, [["WeldConstraint", { Part0: "a", Part1: "b" }]]), part({ Name: "Cart", CFrame: [0, 9, 0], $ref: "b" })) },
  "huge-part": { bad: world(part({ Size: [3000, 4, 4] })), good: world(part({ Size: [2048, 4, 4] })) },
  "no-frame": { bad: world(part({ CFrame: null })), good: world(part()) },
  "same-place": { bad: world(part(), part()), good: world(part(), part({ CFrame: [0, 5, 9] })) },
  "same-plane": { bad: world(part(), part({ CFrame: [2, 5, 0], Color: [200, 180, 90] })), good: world(part(), part({ CFrame: [2, 5.06, 0], Size: [4, 4, 4.1], Color: [200, 180, 90] })) },
  "below-floor": { bad: world(part({ CFrame: [0, -700, 0] })), good: world(part({ CFrame: [0, -300, 0] })) },
  "no-spawn": { bad: { spawn: false }, good: {} },
  "blocked-spawn": { bad: world(part({ Name: "Rock", CFrame: [0, 4, 40] })), good: world(part({ Name: "Rock", CFrame: [0, 4, 30] })) },
  "never-runs": { bad: { place: { ReplicatedStorage: [["Script", { Name: "Boot", Source: "print(1)", RunContext: "Legacy" }]] } }, good: { place: { ServerScriptService: [["Script", { Name: "Boot", Source: "print(1)", RunContext: "Legacy" }]] } } },
  "public-server-code": {
    bad: { place: { ReplicatedStorage: [["ModuleScript", { Name: "Saves", Source: `return game:GetService("DataStoreService")` }]] } },
    good: { place: { ServerScriptService: [["ModuleScript", { Name: "Saves", Source: `return game:GetService("DataStoreService")` }]] } },
  },
  "script-on-part": { bad: world(part({}, [["Script", { Source: "print(1)", RunContext: "Legacy" }]])), good: world(part({ $tags: ["Door"] })) },
  "empty-script": { bad: { place: { ServerScriptService: [["Script", { Name: "Old", Source: "" }]] } }, good: { place: { ServerScriptService: [["Script", { Name: "Old", Source: "print(1)" }]] } } },
  "asset-uncredited": {
    bad: world(part({}, [["Decal", { Texture: "rbxassetid://4711471147" }]])),
    good: { files: { "CREDITS.md": "| 4711471147 | sign | made by me | 23 December 2026 |\n" }, ...world(part({}, [["Decal", { Texture: "rbxassetid://4711471147" }], ["Decal", { Texture: "rbxasset://textures/face.png" }]])) },
  },

  "silent-sound": { ...soundCase("silent"), also: ["unheard-sound"], still: ["unheard-sound"] },
  "unheard-sound": { ...soundCase("store") },
  "mesh-nowhere": {
    bad: world(part({ MeshId: "rbxasset://rbxkit/townhouse.mesh" }, [], "MeshPart")),
    good: world(part({ MeshId: "rbxasset://fonts/leftarm.mesh" }, [], "MeshPart")), says: /no Roblox has/,
  },
  "asset-list": {
    bad: { files: { "assets.json": JSON.stringify({ assets: [{ name: "crown", file: "assets/crown.png", id: 4711471147, owner: "user 42", author: "Lan", licence: "CC-BY-NC-4.0" }] }), "assets/crown.png": "png" } },
    good: { files: { "assets.json": JSON.stringify({ assets: [{ name: "crown", file: "assets/crown.png", id: 4711471147, owner: "user 42", licence: "own" }] }), "assets/crown.png": "png" } }, says: /may not be used/,
  },

  // looks
  "default-light": {
    bad: { set: { Lighting: { Ambient: [70, 70, 70], OutdoorAmbient: [70, 70, 70], Brightness: 3, ColorShift_Top: [0, 0, 0], ShadowSoftness: 0.2, EnvironmentDiffuseScale: 1 } } }, good: {},
  },
  "brown-air": { bad: { air: brown }, good: {} },
  "no-air": { bad: { air: null, ...world(...times(70, house)) }, good: world(...times(70, house)) },
  "world-check": {
    bad: { files: { "gen/world-check.json": JSON.stringify({ rows: [{ name: "floats", state: "bad", say: "The bench at 12, -30 hangs 0.8 studs in the air.", place: [12, 4, -30], do: "Leave y away" }, { name: "sizes", state: "ok", say: "Doors fit." }] }) } },
    good: { files: { "gen/world-check.json": JSON.stringify({ rows: [{ name: "floats", state: "ok", say: "Everything stands on something." }] }) } }, says: /bench/,
  },
  "npc-nobody": {
    bad: { place: { ServerScriptService: [["Script", { Name: "People", Source: 'local list = { { id = "bram" } }\nfor _, mark in game:GetService("CollectionService"):GetTagged("Npc") do print(mark, list) end', RunContext: "Legacy" }]], Workspace: [part({ $tags: ["Npc"], $attributes: { Id: "brom" }, Transparency: 1 })] } },
    good: { place: { ServerScriptService: [["Script", { Name: "People", Source: 'local list = { { id = "bram" } }\nfor _, mark in game:GetService("CollectionService"):GetTagged("Npc") do print(mark, list) end', RunContext: "Legacy" }]], Workspace: [part({ $tags: ["Npc"], $attributes: { Id: "bram" }, Transparency: 1 })] } }, says: /"brom"/,
  },
  "baseplate": { bad: world(part({ Name: "Baseplate", CFrame: [0, -9, 0], Size: [2048, 16, 2048], Color: [91, 91, 91], Material: "Plastic" })), good: world(part({ Name: "Baseplate", CFrame: [0, -9, 0], Size: [2048, 16, 2048], Color: [194, 178, 128], Material: "Sand" })) },
  "too-much-glow": { bad: world(...times(14, house), part({ CFrame: [0, 20, 0], Size: [60, 60, 1], Material: "Neon", Color: [120, 200, 255] })), good: world(...times(14, house), part({ CFrame: [0, 20, 0], Size: [2, 2, 1], Material: "Neon", Color: [120, 200, 255] })) },
  "grey-left": { bad: world(...times(20, (i) => { const [cls, props, kids] = house(i); return [cls, { ...props, Color: [163, 162, 165], Material: "Plastic" }, kids]; })), good: world(...times(20, house)) },
  "too-many-colours": {
    bad: world(...times(24, (i) => { const [cls, props, kids] = house(i); return [cls, { ...props, Size: [16, 30, 2], CFrame: [(i % 8) * 20 - 70, 15, -30 - i * 3, ...props.CFrame.slice(3)], Color: [[210, 60, 50], [220, 150, 40], [210, 210, 60], [70, 180, 80], [60, 180, 190], [70, 90, 210], [170, 70, 200], [210, 70, 140]][i % 8] }, kids]; })),
    good: world(...times(24, house)),
  },
  "invented-names": {
    bad: world(...times(310, (i) => { const [cls, props, kids] = house(i % 40); return [cls, { ...props, Name: `AwningEdge_${i}`, CFrame: [(i % 40) * 7 - 60, 3 + Math.floor(i / 40) * 9, -30 - (i % 5) * 6, ...props.CFrame.slice(3)] }, kids]; })),
    good: world(...times(310, (i) => { const [cls, props, kids] = house(i % 40); return [cls, { ...props, Name: i % 5 ? "Part" : "Beam", CFrame: [(i % 40) * 7 - 60, 3 + Math.floor(i / 40) * 9, -30 - (i % 5) * 6, ...props.CFrame.slice(3)] }, kids]; })), says: /AwningEdge_0/,
  },
  "all-straight": { bad: world(...times(130, (i) => part({ CFrame: [(i % 13) * 8 - 50, 3, -20 - Math.floor(i / 13) * 8], Size: [3, 5 + (i % 4), 3] }))), good: world(...times(130, house).map(([cls, props, kids], i) => [cls, { ...props, CFrame: [(i % 13) * 8 - 50, 3, -20 - Math.floor(i / 13) * 8, ...props.CFrame.slice(3)] }, kids])) },
  "same-copies": {
    bad: world(...times(80, (i) => part({ Name: "Bush", MeshId: "rbxasset://fonts/leftarm.mesh", CFrame: [(i % 10) * 6 - 30, 2, -20 - Math.floor(i / 10) * 6, 0.98, 0, 0.198, 0, 1, 0, -0.198, 0, 0.98] }, [], "MeshPart"))),
    good: world(...times(80, (i) => part({ Name: "Bush", MeshId: "rbxasset://fonts/leftarm.mesh", Size: [4 + i / 40, 4, 4], CFrame: [(i % 10) * 6 - 30, 2, -20 - Math.floor(i / 10) * 6, 0.98, 0, 0.198, 0, 1, 0, -0.198, 0, 0.98] }, [], "MeshPart"))),
  },
  "lamp-without-lamp": { bad: world(...times(14, house), ...times(6, (i) => part({ Name: `Post${i}`, CFrame: [i * 9, 4, 20] }, [["PointLight", {}]]))), good: world(...times(14, house), ...times(6, (i) => part({ Name: `Post${i}`, CFrame: [i * 9, 4, 20], Size: [1, 1, 1], Material: "Neon", Color: [255, 210, 140] }, [["PointLight", {}]]))) },
  "default-sparkles": { bad: world(...times(14, house), part({ CFrame: [0, 4, 9] }, [["ParticleEmitter", { Rate: 5 }]])), good: world(...times(14, house), part({ CFrame: [0, 4, 9] }, [["ParticleEmitter", { Rate: 5, Transparency: [[0, 1, 0], [0.2, 0.3, 0], [1, 1, 0]] }]])) },
  "linear-motion": { bad: client(`print(${times(5, (i) => `TweenInfo.new(${i + 1})`).join(", ")})`), good: client(`print(${times(5, (i) => `TweenInfo.new(${i + 1}, Enum.EasingStyle.Quint)`).join(", ")})`) },
  "silence": { bad: { files: { "src/ReplicatedStorage/Client/Main.client.luau": strict("print(1)") } }, good: client("print(1)") },
  "default-interface": { bad: screen(...times(8, (i) => gui("TextLabel", { Text: `Boat ${i + 1} is ready`, Font: "SourceSans", TextSize: 20 }))), good: screen(...times(8, (i) => gui("TextLabel", { Text: `Boat ${i + 1} is ready`, ...FONT, TextSize: 20 }))) },
  "violet-and-emoji": {
    bad: screen(...times(3, () => gui("Frame", {}, [["UIGradient", { Color: [[0, 0.55, 0.3, 0.95], [1, 0.4, 0.2, 0.9]] }]]))),
    good: screen(...times(3, () => gui("Frame", {}, [["UIGradient", { Color: [[0, 0.95, 0.7, 0.3], [1, 0.8, 0.4, 0.2]] }]]))),
  },
  "small-text": { bad: screen(...times(8, (i) => gui("TextLabel", { Text: `Boat ${i + 1} is ready`, ...FONT, TextSize: 9 }))), good: screen(...times(8, (i) => gui("TextLabel", { Text: `Boat ${i + 1} is ready`, ...FONT, TextSize: 16 }))) },
  "small-button": { bad: screen(gui("ImageButton", { Name: "Close", Size: [0, 20, 0, 20] })), good: screen(gui("ImageButton", { Name: "Close", Size: [0, 48, 0, 48] })) },
  "common-title": { bad: { config: { title: "[UPD] Lantern Simulator" } }, good: { config: { title: "Lantern Harbour" } } },

  // phone
  "budget": { bad: world(...times(30, (i) => part({ Name: `Post${i}`, CFrame: [i * 3, 4, 20], Size: [1, 1, 1], Material: "Neon", Color: [255, 210, 140] }, [["PointLight", { Shadows: true }]]))), good: world(...times(30, (i) => part({ Name: `Post${i}`, CFrame: [i * 3, 4, 20], Size: [1, 1, 1], Material: "Neon", Color: [255, 210, 140] }, [["PointLight", { Shadows: false }]]))), also: ["too-much-glow", "all-straight"], still: [] },

  // rules of the platform
  "title": { bad: { config: { title: "Bloxy Harbour" } }, good: { config: { title: "Blocky Harbour" } } },
  "brand": { bad: shared("Pets", `return { { name = "Pikachu", price = 5 } }`), good: shared("Pets", `return { { name = "Sparky", price = 5 } }`), at: 2 },
  "chance": {
    bad: server(`local Purchases = require("@game/ServerScriptService/Kit/Purchases")\nPurchases.start({ products = { dragonEgg = { id = 222 } }, give = {} })`),
    good: server(`local Purchases = require("@game/ServerScriptService/Kit/Purchases")\nPurchases.start({ products = { dragonEgg = { id = 222, chance = true }, coins500 = { id = 333 } }, give = {} })`), at: 3, says: /chance = true/,
  },
  "trade": {
    bad: server(`local Purchases = require("@game/ServerScriptService/Kit/Purchases")\nlocal Trade = require("@game/ServerScriptService/Kit/Trade")\nPurchases.start({ products = { coins500 = { id = 222 } }, give = {} })\nTrade.start({ messages = {}, paid = false })`),
    good: server(`local Purchases = require("@game/ServerScriptService/Kit/Purchases")\nlocal Trade = require("@game/ServerScriptService/Kit/Trade")\nPurchases.start({ products = { coins500 = { id = 222 } }, give = {} })\nTrade.start({ messages = {}, paid = true })`), at: 5,
  },
  "no-receipt": {
    bad: server(`local market = game:GetService("MarketplaceService")\ngame:GetService("Players").PlayerAdded:Connect(function(player)\n\tmarket:PromptProductPurchase(player, 123)\nend)`),
    good: server(`local market = game:GetService("MarketplaceService")\ngame:GetService("Players").PlayerAdded:Connect(function(player)\n\tmarket:PromptProductPurchase(player, 123)\nend)\nmarket.ProcessReceipt = function(receipt)\n\treturn Enum.ProductPurchaseDecision.NotProcessedYet\nend`), at: 4,
  },
  "two-receipts": {
    bad: { files: { "src/ServerScriptService/A.server.luau": strict(`game:GetService("MarketplaceService").ProcessReceipt = function()\n\treturn Enum.ProductPurchaseDecision.NotProcessedYet\nend`), "src/ServerScriptService/B.server.luau": strict(`local market = game:GetService("MarketplaceService")\nmarket.ProcessReceipt = function()\n\treturn Enum.ProductPurchaseDecision.NotProcessedYet\nend`) } },
    good: server(`game:GetService("MarketplaceService").ProcessReceipt = function()\n\treturn Enum.ProductPurchaseDecision.NotProcessedYet\nend`),
  },
  "price-text": { bad: shared("Texts", `return { title = "Fly for 199 Robux" }`), good: shared("Texts", `return { title = "Fly for 199 coins" }`), at: 2 },
  "likes": { bad: shared("Texts", `return { title = "5,000 likes for a new code" }`), good: shared("Texts", `return { title = "A new code every Friday" }`), at: 2 },
  "gambling": { bad: shared("Texts", `return { title = "Place your bet" }`), good: shared("Texts", `return { title = "Place your boat" }`), at: 2 },
  "own-chat": {
    bad: talk(`	whisper = { from = "client", args = { Net.object("Player"), Net.text(80) } },\n	word = { from = "server", args = { Net.text(80) } },`, `Messages.whisper:listen(function(player: Player, to: Player, words: string)\n\tprint(player)\n\tMessages.word:send(to, words)\nend)`, `Messages.whisper:send(game:GetService("Players").LocalPlayer, "hey")\nMessages.word:listen(print)`),
    good: client(`local TextChatService = game:GetService("TextChatService")\nprint(TextChatService.ChatVersion)`), also: ["passed-on"],
  },
  "unfiltered-text": {
    bad: talk(`	rename = { from = "client", args = { Net.text(20) } },`, `Messages.rename:listen(function(player: Player, name: string)\n\tplayer:SetAttribute("PetName", name)\nend)`, `Messages.rename:send("Rex")`),
    good: talk(`	rename = { from = "client", args = { Net.text(20) } },`, `local TextFilter = require("@game/ServerScriptService/Kit/TextFilter")\nMessages.rename:listen(function(player: Player, name: string)\n\tlocal shown = TextFilter.shareAsync(player, name)\n\tif shown then\n\t\tplayer:SetAttribute("PetName", shown)\n\tend\nend)`, `Messages.rename:send("Rex")`), at: 4,
  },
  "outside-link": { bad: shared("Texts", `return { title = "Join our Discord" }`), good: shared("Texts", `return { title = "Join our crew" }`), at: 2 },
  "age": { bad: shared("Texts", `return { title = "A chill place to hang out" }`), good: shared("Texts", `return { title = "A quiet place to fish" }`), at: 2 },
  "never-allowed": { bad: shared("Texts", `return { title = "Sell cigars in town" }`.replace("cigars", "cigarette")), good: shared("Texts", `return { title = "Sell candles in town" }`), at: 2 },

  // English
  "placeholder": { bad: screen(gui("TextLabel", { Text: "Label", ...FONT, TextSize: 20 })), good: screen(gui("TextLabel", { Text: "Boats", ...FONT, TextSize: 20 })) },
  "typo": { bad: shared("Texts", `return { title = "Recieve a boat" }`), good: shared("Texts", `return { title = "Receive a boat in an hour" }`), at: 2, says: /receive/i },
  "double-word": { bad: shared("Texts", `return { title = "Go to the the harbour" }`), good: shared("Texts", `return { title = "Go to the harbour" }`), at: 2 },
  "mixed-language": { bad: shared("Texts", `return { title = "Bạn cần thêm vàng" }`), good: shared("Texts", `return { title = "You need more gold" }`), at: 2 },
  "dash": { bad: shared("Texts", `return { title = "A boat — for you" }`), good: shared("Texts", `return { title = "A twenty-foot boat, for you" }`), at: 2 },
  "generic-name": { bad: shared("Items", `return { { name = "Epic Sword", price = 5 } }`), good: shared("Items", `return { { name = "Ferryman's Oar", price = 5 } }`), at: 2 },
  "long-number": { bad: client(`local label = Instance.new("TextLabel")\nlocal coins = 1250000\nlabel.Text = tostring(coins)`), good: client(`local label = Instance.new("TextLabel")\nlocal Format = require("@game/ReplicatedStorage/Kit/Format")\nlocal coins = 1250000\nlabel.Text = Format.short(coins)`), at: 4 },
  "long-text": { bad: shared("Texts", `return { title = "${"You walk to the harbour and look for the old boat, ".repeat(4)}then you row." }`), good: shared("Texts", `return { title = "Walk to the harbour" }`), at: 2 },
  "shouting": { bad: shared("Texts", `return { title = "New boats!!!" }`), good: shared("Texts", `return { title = "New boats!" }`), at: 2 },

  // the cards of the game: cards-lib.mjs holds a small whole game about lanterns, and each mistake is one card of it
  "card-unreadable": { bad: harbour((cards) => { cards.edge = "{ \"name\": \"At the edge\",, }"; }), good: harbour(), says: /comma/ },
  "heart-open": { bad: harbour((cards) => { cards.heart.rule.fails = ""; }), good: harbour(), says: /What happens when he fails\?/ },
  "noun-nowhere": { bad: harbour((cards) => { cards.heart.do = "You climb to a lantern, light it, and ring the chapel bell for the boat."; }), good: harbour((cards) => { cards.heart.do = "You climb to a lantern in the dark, light it with your own hands, and wait for the boat until morning."; }), says: /"chapel bell"/ },
  "card-empty": { bad: harbour((cards) => { delete cards.lantern.see; }), good: harbour(), says: /"see" is empty/ },
  "card-extra": { bad: harbour((cards) => { cards.pell.biography = "Born on a boat in a storm."; }), good: harbour((cards) => { cards.lantern.tried = { "lantern.burns": "with 12 seconds Lan never got to the second one" }; }), says: /"biography"/ },
  "card-needs": { bad: harbour((cards) => { cards.rope.needs = ["lantrn", "friend"]; }), good: harbour(), says: /Did you mean lantern\?/ },
  "says-nothing": { bad: harbour((cards) => { cards.edge.without = "the game would feel less atmospheric"; }), good: harbour((cards) => { cards.lantern.without = "there would be nobody to hold a rope for"; }) },
  "same-loss": { bad: harbour((cards) => { cards.rope.without = "no boat would know where the steps are at night"; }), good: harbour() },
  "foe-open": { bad: harbour((cards) => { delete cards.boat.foe.warns; }), good: harbour((cards) => { cards.boat.foe = { as: "hunter", senses: { sight: 40 }, reach: 4, speed: 9, stops: ["lantern"], caught: "sits in the boat until a friend pulls the rope" }; }), says: /How many seconds can it be seen before\?/ },
  "ability-open": { bad: harbour((cards) => { cards.climb.ability.cost = []; cards.climb.ability.card = "You climb the pole."; }), good: harbour(), says: /costs nothing/ },
  "player-text": { bad: harbour((cards) => { cards.climb.ability.card = "Both hands are busy for 2 seconds."; }), good: harbour(), says: /number is typed/ },
  "needs-friend": { bad: harbour((cards) => { cards.rope.needs = ["lantern"]; }), good: harbour((cards) => { cards.rope.needs = ["lantern"]; }, { wish: "a quiet harbour game" }) },
  "no-reward": { bad: harbour((cards) => { cards.fish.fish = { weight: 1 }; }), good: harbour() },
  "too-early": { bad: harbour((cards) => { cards.whistle.set = "the fog"; }, { progress: "## Shown\n- picture: Lan took the second one\n" }), good: harbour((cards) => { cards.whistle.set = "the fog"; }), says: /the harbour and the fog/ },
  "rule-untried": { bad: harbour((cards) => { delete cards.heart.needed; }), good: harbour() },
  "rule-not-needed": { bad: harbour((cards) => { cards.heart.needed.ignores = 8; }), good: harbour((cards) => { cards.heart.needed.ignores = 6; }), says: /gets to 8 boats/ },
  "card-nowhere": { bad: harbour(() => {}, { place: (things) => things.filter(([, { Name }]) => Name !== "Rope") }), good: harbour((cards) => { cards.rope.make = ["the rope itself"]; }, { place: (things) => things.filter(([, { Name }]) => Name !== "Rope") }), still: ["stand-in"], says: /"Rope" is called finished/ },
  "thing-no-card": { bad: harbour(() => {}, { place: (things) => [...things, part({ Name: "Balloon Stall", CFrame: [30, 5, 0], $tags: ["Npc"] })] }), good: harbour(() => {}, { place: (things) => [...things, part({ Name: "Balloon Stall", CFrame: [30, 5, 0] })] }), says: /Balloon Stall \(Npc\)/ },
  "stand-in": { bad: harbour((cards) => { cards.lantern.make = ["the flame"]; }), good: harbour(), says: /Lantern \(the flame\)/ },
};

// Rules that only the programs of others can raise; check-programs.test.mjs plants mistakes for them.
export const BY_PROGRAMS = ["window-fault", "window-question", "own-test", "type", "lint", "engine-name", "engine-use", "engine-old", "engine-hint"];
