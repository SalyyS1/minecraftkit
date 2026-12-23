// Every kind of fault that rbx play knows, planted once into a copy of the small game (play-game.mjs), and the row that must appear.
//	{ id, runs: "visit" | "forge" | "again" | "crowd" | "start", plant(files, { world, project }), finds: [["row name", "bad"]], lune: true }
// lune: the fault lies on the server, so the run without the test engine must find it too.
import { mkdirSync, mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { readStyle, styleToLuau } from "../scripts/lib/screens/style.mjs";
import { smallGame } from "./play-game.mjs";

const KIT = resolve(dirname(fileURLToPath(import.meta.url)), "..");

const BEACH = "src/ReplicatedStorage/Client/Screens/Beach.luau", CLIENT = "src/ReplicatedStorage/Client/Main.client.luau", MESSAGES = "src/ReplicatedStorage/Shared/Messages.luau", ITEMS = "src/ReplicatedStorage/Shared/Content/Items.luau";
const SHELLS = "src/ServerScriptService/Services/Shells.luau", SHOP = "src/ServerScriptService/Services/Shop.luau", SAVE = "src/ServerScriptService/Services/Save.luau", SERVER = "src/ServerScriptService/Main.server.luau";

const swap = (files, name, from, to) => {
  if (!files[name].includes(from)) throw new Error(`the planted mistake does not fit any more: "${from}" is not in ${name}`);
  files[name] = files[name].replace(from, () => to);
};
const shelf = (world, name) => world.children.find((one) => one.name === name);
const block = (name, size, at, more = {}) => ({ name, className: "Part", properties: { Anchored: true, Size: size, CFrame: [...at, 1, 0, 0, 0, 1, 0, 0, 0, 1], Color: [0.5, 0.5, 0.5], ...more } });
// puts code at the end of Beach.start(), where gui and window are known
const onScreen = (files, code) => swap(files, BEACH, "end\n\nreturn Beach", `${code}\nend\n\nreturn Beach`);
// a remote of the game's own, without Net and without any check
const remote = (files, name, code) => swap(files, SHOP, "function Shop.start()\n", `function Shop.start()
	local own = Instance.new("RemoteEvent")
	own.Name = "${name}"
	own.Parent = game:GetService("ReplicatedStorage")
	own.OnServerEvent:Connect(function(player: Player, a: any, b: any)
${code}
	end)
`);
const button = (name, text, at, more = "") => `	local ${name} = make("TextButton", { Name = "${name}", Text = "${text}", TextSize = 24, Size = UDim2.fromOffset(170, 56), Position = ${at}, BackgroundColor3 = Color3.fromRGB(70, 120, 200)${more} }, gui)\n`;

// The same stall with the screens of the kit: HUD, a button for the shop, the shop window.
const kitWindow = (files) => {
  swap(files, ITEMS, "return {", "local items = {");
  files[ITEMS] = `${files[ITEMS].trimEnd()}\nfor _, item in items :: { any } do\n\titem.icon = "boot"\nend\nreturn items\n`;
  files["src/ReplicatedStorage/Shared/Config/Style.luau"] = styleToLuau(readStyle(KIT, "island"));
  files[BEACH] = `--!strict
local ProximityPromptService = game:GetService("ProximityPromptService")
local Items = require("@game/ReplicatedStorage/Shared/Content/Items")
local Messages = require("@game/ReplicatedStorage/Shared/Messages")
local MyData = require("@game/ReplicatedStorage/Kit/Client/MyData")
local Style = require("@game/ReplicatedStorage/Shared/Config/Style")
local UI = require("@game/ReplicatedStorage/Kit/Client/UI")
local Window = require("@game/ReplicatedStorage/Kit/Client/Screens/Shop")

local Beach = {}

function Beach.start()
	UI.start(Style :: any)
	UI.hud({ money = { { key = "shells", icon = "coin" } }, buttons = { { name = "Shop", icon = "shop", key = "B" } }, goal = { text = "Pick up shells", icon = "coin" } })
	Window.start({
		title = "Mai's Stall", money = { key = "shells", icon = "coin" }, goods = Items :: any,
		owned = function(id: string): boolean
			return (MyData.get("items") or {})[id] == true
		end,
		buy = function(id: string)
			Messages.buy:send(id)
		end,
	})
	MyData.watch("items", function()
		Window.refresh()
	end)
	ProximityPromptService.PromptTriggered:Connect(function(prompt)
		if prompt.Name == "ShopPrompt" then
			UI.open("Shop")
		end
	end)
	Messages.notice:listen(function(text: string)
		UI.toast(text, "info")
	end)
end

return Beach
`;
};

// A save written by hand, as beginners do it: no lock, no second try, and an error counts as "new player".
const HAND = (load, store) => `--!strict
local Players = game:GetService("Players")
local DataStoreService = game:GetService("DataStoreService")
local Save = {}
function Save.start()
	local store = DataStoreService:GetDataStore("Hand")
	Players.PlayerAdded:Connect(function(player)
${load}
	end)
	Players.PlayerRemoving:Connect(function(player)
		local shells = player:GetAttribute("shells")
${store}
	end)
end
return Save
`;
const LOAD = `		local ok, value = pcall(function()
			return store:GetAsync("p" .. player.UserId)
		end)
		player:SetAttribute("shells", if ok and value then value else 0)`;
const STORE = `		for _ = 1, 8 do
			local ok = pcall(function()
				store:SetAsync("p" .. player.UserId, shells)
			end)
			if ok then
				break
			end
			task.wait(2)
		end`;
// the shells of such a game: an attribute instead of PlayerData
const byAttribute = (files, load, store) => {
  files[SAVE] = HAND(load, store);
  swap(files, SHELLS, `	local ok = PlayerData.update(player, function(save)
		save.shells += value
	end)`, `	local ok = player:GetAttribute("shells") ~= nil
	if ok then
		player:SetAttribute("shells", (player:GetAttribute("shells") :: number) + value)
	end`);
  swap(files, SHELLS, 'local PlayerData = require("@game/ServerScriptService/Kit/PlayerData")\n', "");
  files[SHOP] = "--!strict\nreturn { start = function() end }\n";
  files[BEACH] = files[BEACH].replace('local MyData = require("@game/ReplicatedStorage/Kit/Client/MyData")\n', "local MyData = { watch = function(_: string, _: any) end }\n");
};

export const PLANTED = [
  // the start
  { id: "a-service-stops", runs: "start", lune: true, plant: (files) => swap(files, SHOP, "function Shop.start()\n", "function Shop.start()\n\tlocal first = (nil :: any).price\n\tprint(first)\n"), finds: [["error", "bad"]], file: SHOP },
  { id: "a-screen-stops", runs: "start", plant: (files) => swap(files, BEACH, "function Beach.start()\n", "function Beach.start()\n\tlocal first = (nil :: any).price\n\tprint(first)\n"), finds: [["part that does not start", "bad"]] },
  { id: "waits-for-ever", runs: "start", plant: (files) => onScreen(files, '\tPlayers.LocalPlayer:WaitForChild("PlayerGui"):WaitForChild("Bech")'), finds: [["endless wait", "bad"]] },
  { id: "server-waits-for-ever", runs: "start", lune: true, plant: (files) => swap(files, SHOP, "function Shop.start()\n", 'function Shop.start()\n\ttask.spawn(function()\n\t\tworkspace:WaitForChild("Wrld")\n\tend)\n'), finds: [["endless wait", "bad"]] },
  { id: "covered-too-long", runs: "visit", plant: (files) => onScreen(files, `	local cover = make("ScreenGui", { Name = "Cover", IgnoreGuiInset = true, DisplayOrder = 50 }, Players.LocalPlayer:WaitForChild("PlayerGui"))
	make("Frame", { Name = "Sheet", Size = UDim2.fromScale(1, 1), BackgroundColor3 = Color3.fromRGB(20, 20, 30) }, cover)
	task.delay(16, function()
		cover:Destroy()
	end)`), finds: [["loading screen", "bad"]] },

  // the newcomer
  { id: "cannot-move", runs: "visit", plant: (files, { project }) => { project.tree.StarterPlayer.$properties.CharacterWalkSpeed = 0; }, finds: [["first movement", "bad"]] },
  { id: "no-reward", runs: "visit", plant: (files) => swap(files, SHELLS, 'CollectionService:GetTagged("Coin")', 'CollectionService:GetTagged("Coins")'), finds: [["first reward", "bad"]] },
  { id: "too-expensive", runs: "visit", plant: (files) => { swap(files, ITEMS, "price = 20", "price = 2000"); swap(files, ITEMS, "price = 45", "price = 4500"); swap(files, ITEMS, "price = 90", "price = 9000"); }, finds: [["first purchase", "look"]] },
  { id: "empty-place", runs: "visit", seconds: 130, plant: (files, { world }) => { for (const name of ["Buildings", "Plants", "Marks"]) shelf(world, name).children = shelf(world, name).children.filter((one) => one.name === "Spawn"); }, finds: [["first reward", "bad"], ["nothing new", "bad"], ["first confusion", "bad"], ["after 60 seconds", "ok"]] },
  { id: "window-at-the-start", runs: "visit", plant: (files) => swap(files, BEACH, 'Name = "Shop", Visible = false', 'Name = "Shop", Visible = true'), finds: [["window at the start", "look"]] },
  { id: "falls-at-the-start", runs: "visit", plant: (files, { world }) => { shelf(world, "Marks").children.find((one) => one.name === "Spawn").properties.CFrame[2] = 140; shelf(world, "Marks").children.find((one) => one.name === "Spawn").properties.CanCollide = false; }, finds: [["death at the start", "bad"]] },
  { id: "deadly-ground", runs: "visit", plant: (files, { world }) => { shelf(world, "Marks").children.push({ ...block("Lava", [150, 1, 9], [0, 0.3, 4]), properties: { ...block("Lava", [150, 1, 9], [0, 0.3, 4]).properties, CanCollide: false, Tags: ["Kill"] } }); swap(files, SHELLS, "	Players.PlayerRemoving:Connect", `	for _, lava in CollectionService:GetTagged("Kill") do
		(lava :: BasePart).Touched:Connect(function(hit)
			local human = hit.Parent and hit.Parent:FindFirstChildOfClass("Humanoid")
			if human then
				human.Health = 0
			end
		end)
	end
	Players.PlayerRemoving:Connect`); }, finds: [["deaths", "*"]] },
  { id: "dead-button", runs: "visit", plant: (files) => onScreen(files, button("Quests", "Quests", "UDim2.fromOffset(16, 80)")), finds: [["dead button", "bad"]] },
  { id: "dead-prompt", runs: "visit", plant: (files) => swap(files, BEACH, 'prompt.Name == "ShopPrompt"', 'prompt.Name == "StallPrompt"'), finds: [["dead prompt", "bad"]] },
  { id: "covered-button", runs: "visit", plant: (files) => onScreen(files, button("Gift", "Free gift", "UDim2.fromOffset(16, 80)") + `	Gift.Activated:Connect(function()
		news.Text = "Come back tomorrow."
	end)
	make("Frame", { Name = "Sheet", Active = true, BackgroundTransparency = 1, Size = UDim2.fromOffset(400, 300), Position = UDim2.fromOffset(0, 60) }, gui)`), finds: [["covered button", "bad"]] },
  // the windows of the kit: a veil behind them and a pane that catches taps are no buttons, and the HUD behind them is no covered button
  { id: "kit-window", runs: "visit", plant: kitWindow, finds: [], never: ["covered button", "dead button", "button off the screen", "error"] },
  // the same veil, forgotten: no window is open, and nobody reaches the button any more
  { id: "sheet-forgotten", runs: "visit", plant: (files) => onScreen(files, button("Gift", "Free gift", "UDim2.fromOffset(16, 80)") + `	Gift.Activated:Connect(function()
		news.Text = "Come back tomorrow."
	end)
	make("TextButton", { Name = "Overlay", Text = "", AutoButtonColor = false, BackgroundTransparency = 1, AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.new(1, 400, 1, 400) }, gui)`), finds: [["covered button", "bad"]] },
  { id: "raw-text", runs: "visit", plant: (files) => swap(files, BEACH, "purse.Text = `{count or 0} shells`", "purse.Text = `{(count :: any).amount} shells`".replace("(count :: any).amount", "tostring((nil :: any))")), finds: [["raw text", "bad"]] },
  { id: "foreign-text", runs: "visit", plant: (files) => swap(files, BEACH, 'Text = "Mai\'s Stall"', 'Text = "Quầy của Mai"'), finds: [["foreign text", "bad"]] },
  { id: "invisible-wall", runs: "visit", plant: (files, { world }) => shelf(world, "Props").children.push(block("Wall", [150, 40, 1], [0, 20, 47], { Transparency: 1 })), finds: [["invisible wall", "look"]] },
  { id: "window-stays", runs: "visit", plant: (files) => swap(files, BEACH, "		window.Visible = false\n", '		news.Text = "Good bye!"\n'), finds: [["window that does not close", "bad"]] },
  { id: "guide-into-a-box", runs: "visit", plant: (files, { world }) => {
    shelf(world, "Props").children.push(...[[0, 8], [0, -8], [8, 0], [-8, 0]].map(([x, z]) => block("Stone", x ? [1, 24, 17] : [17, 24, 1], [x, 12, 20 + z])), block("Lid", [17, 1, 17], [0, 24.5, 20]));
    onScreen(files, `	task.spawn(function()
		local character = Players.LocalPlayer.Character or Players.LocalPlayer.CharacterAdded:Wait()
		local from = make("Attachment", {}, character:WaitForChild("HumanoidRootPart"))
		local goal = make("Attachment", { WorldPosition = Vector3.new(0, 2, 20) }, workspace.Terrain)
		make("Beam", { Name = "GuideLine", Attachment0 = from, Attachment1 = goal }, character)
	end)`);
  }, finds: [["guide without a way", "bad"]] },
  { id: "button-off-the-screen", runs: "visit", plant: (files) => onScreen(files, button("Bag", "Bag", "UDim2.fromOffset(2600, 80)")), finds: [["button off the screen", "bad"]] },
  { id: "silent-gain", runs: "visit", plant: (files) => { swap(files, BEACH, "purse.Text = `{count or 0} shells`", "local _ = count"); swap(files, BEACH, "			shell.Transparency = 1\n", ""); }, finds: [["silent gain", "look"]] },
  { id: "text-out-of-its-box", runs: "visit", plant: (files) => swap(files, BEACH, "TextWrapped = true, ", ""), finds: [["text out of its box", "look"]] },
  { id: "long-text", runs: "visit", plant: (files) => swap(files, ITEMS, 'about = "Walk faster."', `about = "${"These boots were made by an old man who lived at the sea and loved long stories. ".repeat(5)}"`), finds: [["long text", "look"]] },

  // the forger
  { id: "own-remote-believes-the-price", runs: "forge", lune: true, plant: (files) => remote(files, "BuyNow", `		PlayerData.update(player, function(save: any)
			save.shells -= if type(b) == "number" then b else 0
			save.items[a] = true
		end)`), finds: [["wrong value", "bad"], ["unknown messages", "look"]] },
  { id: "negative-amount", runs: "forge", lune: true, plant: (files) => { swap(files, MESSAGES, "args = { Net.id(24) } }", "args = { Net.id(24), Net.whole(-99, 99) } }"); swap(files, BEACH, "Messages.buy:send(item.id)", "Messages.buy:send(item.id, 1)"); swap(files, SHOP, "function(player: Player, id: string)", "function(player: Player, id: string, amount: number)"); swap(files, SHOP, "save.shells -= item.price", "save.shells -= item.price * amount"); }, finds: [["less than nothing", "bad"]] },
  { id: "error-by-a-message", runs: "forge", lune: true, plant: (files) => swap(files, SHOP, "		for _, item in Items do\n", "		local known: { [string]: any } = { boots = 1, net = 2, kite = 3 }\n		print(Items[known[id] :: number].price)\n		for _, item in Items do\n"), finds: [["error by a message", "bad"]] },
  { id: "before-the-save", runs: "forge", lune: true, plant: (files) => swap(files, SHOP, "		for _, item in Items do\n", "		print((PlayerData.get(player) :: any).shells)\n		for _, item in Items do\n"), finds: [["before the save", "bad"]] },
  { id: "without-a-limit", runs: "forge", lune: true, plant: (files) => remote(files, "Dig", `		PlayerData.update(player, function(save: any)
			save.shells += 5
		end)`), finds: [["too often", "bad"]] },
  { id: "chest-from-far-away", runs: "forge", lune: true, plant: (files) => { swap(files, MESSAGES, "	notice = {", '	open = { from = "client", rate = 3, args = { Net.object("BasePart") } },\n	notice = {'); swap(files, SHOP, "function Shop.start()\n", `function Shop.start()
	Messages.open:listen(function(player: Player, chest: BasePart)
		if chest:HasTag("Coin") then
			PlayerData.update(player, function(save: any)
				save.shells += 5
			end)
		end
	end)
`); }, finds: [["from far away", "bad"], ["dead player", "bad"]] },
  { id: "touch-from-far-away", runs: "forge", lune: true, plant: (files) => swap(files, SHELLS, "(root.Position - shell.Position).Magnitude > Config.reach", "Config.reach < 0"), finds: [["touch from far away", "bad"]] },
  { id: "paid-twice", runs: "forge", lune: true, plant: (files) => swap(files, SHELLS, "mine[shell] and os.clock() - mine[shell] < Config.returnAfter", "mine[shell] and Config.returnAfter < 0"), finds: [["paid twice", "bad"]] },
  { id: "price-by-message", runs: "forge", lune: true, plant: (files) => { swap(files, MESSAGES, "args = { Net.id(24) } }", "args = { Net.id(24), Net.whole(0, 1000) } }"); swap(files, BEACH, "Messages.buy:send(item.id)", "Messages.buy:send(item.id, item.price)"); swap(files, SHOP, "function(player: Player, id: string)", "function(player: Player, id: string, price: number)"); swap(files, SHOP, "save.shells < item.price", "save.shells < price"); swap(files, SHOP, "save.shells -= item.price", "save.shells -= price"); }, finds: [["goods without a price", "bad"]] },
  { id: "takes-and-gives-nothing", runs: "forge", lune: true, plant: (files) => swap(files, SHOP, `					if save.items[id] then
						return false, "You have it already."
					elseif`, "					if"), finds: [["takes and gives nothing", "look"]] },

  // the returner
  { id: "nothing-is-saved", runs: "again", lune: true, plant: (files) => byAttribute(files, '		player:SetAttribute("shells", 0)', "		print(shells, store)"), finds: [["nothing is saved", "look"]] },
  { id: "things-are-lost", runs: "again", lune: true, plant: (files) => swap(files, SHOP, "save.items[id] = true", 'player:SetAttribute("Owns_" .. id, true)'), finds: [["leaves and comes back", "bad"], ["another server", "bad"]] },
  { id: "start-money-every-time", runs: "again", lune: true, plant: (files) => swap(files, SAVE, "items = {} } })\n", `items = {} } })
	PlayerData.onLoaded(function(player: Player)
		PlayerData.update(player, function(save: any)
			save.shells += 50
		end)
	end)
`), finds: [["leaves and comes back", "bad"], ["comes and goes", "bad"]] },
  { id: "store-fails-means-new", runs: "again", lune: true, plant: (files) => byAttribute(files, LOAD, STORE), finds: [["the store fails", "bad"]] },
  { id: "one-try-to-save", runs: "again", lune: true, plant: (files) => byAttribute(files, LOAD.replace("if ok and value then value else 0", "if ok and value then value else 0"), `		pcall(function()
			store:SetAsync("p" .. player.UserId, shells)
		end)`), finds: [["saving fails", "bad"]] },
  { id: "no-lock-between-servers", runs: "again", lune: true, plant: (files) => byAttribute(files, `${LOAD}
		task.spawn(function()
			while player.Parent do
				task.wait(5)
				pcall(function()
					store:SetAsync("p" .. player.UserId, player:GetAttribute("shells"))
				end)
			end
		end)`, STORE), finds: [["two servers", "bad"]] },

  // the crowd
  { id: "remembers-everybody", runs: "crowd", plant: (files) => swap(files, SHELLS, "		taken[player] = nil\n", "		print(player.Name)\n"), finds: [["remembers who has left", "bad"]] },
  { id: "a-loop-for-everybody", runs: "crowd", plant: (files) => swap(files, SHELLS, "	Players.PlayerRemoving:Connect", `	Players.PlayerAdded:Connect(function(player)
		while true do
			task.wait(1)
			player:SetAttribute("Seconds", ((player:GetAttribute("Seconds") :: number?) or 0) + 1)
		end
	end)
	Players.PlayerRemoving:Connect`), finds: [["remembers who has left", "bad"]] },
  { id: "connections-pile-up", runs: "crowd", plant: (files) => swap(files, SHELLS, "	local value = shell:GetAttribute", '	game:GetService("RunService").Heartbeat:Connect(function() end)\n	local value = shell:GetAttribute'), finds: [["connections pile up", "bad"]] },
  { id: "a-list-that-only-grows", runs: "crowd", seconds: 130, plant: (files) => swap(files, SHELLS, "function Shells.start()\n", `local log: { any } = {}
function Shells.start()
	game:GetService("RunService").Heartbeat:Connect(function()
		for _, player in Players:GetPlayers() do
			table.insert(log, { at = os.clock(), who = player.UserId, more = table.create(12, os.clock()) })
		end
	end)
`), finds: [["memory", "bad"]] },
  { id: "news-every-frame", runs: "crowd", plant: (files) => swap(files, SHELLS, "function Shells.start()\n", `function Shells.start()
	game:GetService("RunService").Heartbeat:Connect(function()
		for _ = 1, 5 do
			Messages.notice:sendAll("The beach is open.")
		end
	end)
`), finds: [["messages", "bad"]] },
  { id: "server-moves-the-pretty-things", runs: "crowd", plant: (files) => swap(files, SHELLS, "function Shells.start()\n", `function Shells.start()
	game:GetService("RunService").Heartbeat:Connect(function()
		for _, part in workspace:GetDescendants() do
			if part:IsA("BasePart") and part.Anchored and part.Parent and part.Parent.Name ~= "Ground" then
				part.CFrame *= CFrame.Angles(0, 0.001, 0)
			end
		end
	end)
`), finds: [["moved by the server", "look"]] },
  { id: "heavy-every-step", runs: "crowd", seconds: 12, plant: (files) => swap(files, SHELLS, "function Shells.start()\n", `function Shells.start()
	game:GetService("RunService").Heartbeat:Connect(function()
		local sum = 0
		for i = 1, 300000 do
			sum += math.noise(i / 7, sum, 3)
		end
	end)
`), finds: [["server time", "*"]] },
];

// Copies of the game with one mistake each, in a folder that vanishes afterwards. RBXKIT_TEST_ROOM names another place for them.
export function plantAll(t, list) {
  const base = process.env.RBXKIT_TEST_ROOM ?? tmpdir();
  mkdirSync(base, { recursive: true });
  const room = mkdtempSync(join(base, "rbxkit play "));
  t.after(() => rmSync(room, { recursive: true, force: true, maxRetries: 10 }));
  return new Map(list.map((one) => [one.id, smallGame(join(room, one.id), { change: one.plant })]));
}

// Which of the wanted rows are missing? "*" takes look or bad.
export function missing(rows, finds) {
  return finds.filter(([name, state]) => !rows.some((row) => row.name === name && (state === "*" ? row.state === "look" || row.state === "bad" : row.state === state)));
}
