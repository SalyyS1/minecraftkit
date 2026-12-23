// A very small whole game for the tests of rbx play, written into a folder: a beach with shells, a stall, a shop window and a save.
//   const root = await smallGame(folder, { change(files) { files["src/…"] = …; } })       change plants a mistake
// It uses the core of the kit as every project does (Net, PlayerData), so these tests also show that the parts fit together.
import { cpSync, mkdirSync, mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const KIT = resolve(dirname(fileURLToPath(import.meta.url)), "..");

const part = (name, size, at, color, more = {}) => {
  const { tags, attributes, children, className = "Part", turn = 0, ...properties } = more;
  const c = Math.cos((turn * Math.PI) / 180), s = Math.sin((turn * Math.PI) / 180);
  const item = { name, className, properties: { Anchored: true, Size: size, CFrame: [...at, c, 0, s, 0, 1, 0, -s, 0, c], Color: color, TopSurface: "Smooth", BottomSurface: "Smooth", ...properties } };
  if (tags) item.properties.Tags = tags;
  if (attributes) item.attributes = attributes;
  if (children) item.children = children;
  return item;
};
const model = (name, children) => ({ name, className: "Model", children });
const folder = (name, children = []) => ({ name, className: "Folder", children });

const SAND = [0.87, 0.76, 0.54], GRASS = [0.42, 0.62, 0.3], WOOD = [0.55, 0.36, 0.22], RED = [0.78, 0.25, 0.2], GOLD = [1, 0.8, 0.2], WHITE = [0.95, 0.93, 0.88];

export function world() {
  const shells = [[6, 34], [-6, 18], [10, 4], [24, -8], [-24, 8], [-34, -14], [18, -30], [2, -40]].map(([x, z], i) =>
    part("Shell", [2, 2, 0.6], [x, 3.4, z], GOLD, { Material: "Neon", CanCollide: false, tags: ["Coin"], attributes: { Value: i < 4 ? 5 : 10 } }));
  const house = (x, z, turn) => model("House", [part("Walls", [16, 10, 14], [x, 5, z], WHITE, { turn }), part("Roof", [19, 5, 17], [x, 12.5, z], RED, { turn }), part("Door", [4, 7, 0.6], [x, 3.5, z + 7.2], WOOD, { turn })]);
  const keeper = part("Keeper", [2, 5, 1.4], [-16, 2.5, 10], [0.35, 0.5, 0.75], {
    children: [{ name: "ShopPrompt", className: "ProximityPrompt", properties: { ActionText: "Open shop", ObjectText: "Mai", MaxActivationDistance: 12, RequiresLineOfSight: false } }],
  });
  const stall = model("Stall", [part("Counter", [9, 3, 2], [-16, 1.5, 13], WOOD), part("Cloth", [11, 0.6, 8], [-16, 9, 10], RED), part("Post", [0.6, 9, 0.6], [-20, 4.5, 13], WOOD), part("Post", [0.6, 9, 0.6], [-12, 4.5, 13], WOOD), keeper]);
  const tree = (x, z) => model("Tree", [part("Trunk", [1.4, 9, 1.4], [x, 4.5, z], WOOD), part("Leaves", [8, 7, 8], [x, 11, z], GRASS, { Shape: "Ball" })]);
  return {
    className: "Folder",
    children: [
      folder("Ground", [part("Meadow", [150, 4, 120], [0, -2, -20], GRASS, { Material: "Grass" }), part("Beach", [150, 4, 40], [0, -2, 60], SAND, { Material: "Sand" })]),
      folder("Paths"),
      folder("Fences", [[0, 79, 150, 1], [0, -79, 150, 1], [74.5, 0, 1, 160], [-74.5, 0, 1, 160]].map(([x, z, w, d]) => part("Fence", [w, 9, d], [x, 4.5, z], WOOD, { Material: "Wood" }))),
      folder("Buildings", [stall, house(34, 14, 0), house(-40, -36, 90)]),
      folder("Plants", [tree(20, 26), tree(-28, 30), tree(44, -24), tree(-12, -30)]),
      folder("Props"), folder("Lights"),
      folder("Marks", [...shells, { name: "Spawn", className: "SpawnLocation", properties: { Anchored: true, Size: [8, 1, 8], CFrame: [0, 0.5, 62, 1, 0, 0, 0, 1, 0, 0, 0, 1], Color: SAND, Neutral: true, TopSurface: "Smooth", BottomSurface: "Smooth" } }]),
    ],
  };
}

const PROJECT = {
  name: "Shell Beach", emitLegacyScripts: false,
  tree: {
    $className: "DataModel",
    Workspace: { $properties: { StreamingEnabled: true, StreamingMinRadius: 128, StreamingTargetRadius: 1024, StreamOutBehavior: "Opportunistic", SignalBehavior: "Deferred", FallenPartsDestroyHeight: -80, PlayerCharacterDestroyBehavior: "Enabled" }, World: { $path: "gen/World.model.json" } },
    Lighting: { $properties: { ClockTime: 14.5, Brightness: 2.6, GlobalShadows: true, EnvironmentDiffuseScale: 1, EnvironmentSpecularScale: 1 } },
    Players: { $properties: { RespawnTime: 2, MaxPlayers: 12 } },
    StarterPlayer: { $properties: { CameraMaxZoomDistance: 60, CharacterUseJumpPower: false, CharacterJumpHeight: 7.2 } },
    ReplicatedStorage: { $path: "src/ReplicatedStorage" },
    ServerScriptService: { $path: "src/ServerScriptService" },
  },
};

export const FILES = {
  "rbxkit.json": JSON.stringify({ name: "shell-beach", title: "Shell Beach", kind: "collector", style: "sunny", seed: 1, kit: "1.0.0", languages: ["en"] }, null, 2) + "\n",
  ".luaurc": '{ "languageMode": "strict", "aliases": { "game": "./src" } }\n',
  "src/ReplicatedStorage/Shared/Messages.luau": `--!strict
local Net = require("@game/ReplicatedStorage/Kit/Net")
return Net.define({
	buy = { from = "client", rate = 5, args = { Net.id(24) } },
	notice = { from = "server", args = { Net.text(80) } },
	shellTaken = { from = "server", args = { Net.object("BasePart"), Net.whole(1, 1000) } },
})
`,
  "src/ReplicatedStorage/Shared/Config/Shells.luau": `--!strict
-- Numbers of the shells.
return table.freeze({ returnAfter = 25, reach = 14 })
`,
  "src/ReplicatedStorage/Shared/Content/Items.luau": `--!strict
-- What the stall sells.
return {
	{ id = "boots", name = "Sea Boots", about = "Walk faster.", price = 20, speed = 24 },
	{ id = "net", name = "Wide Net", about = "Reach farther.", price = 45 },
	{ id = "kite", name = "Red Kite", about = "Looks good in the wind.", price = 90 },
}
`,
  "src/ReplicatedStorage/Client/Main.client.luau": `--!strict
local folder = script.Parent :: any
for _, module in { folder.Screens.Beach } do
	local ok, problem = pcall((require(module) :: any).start)
	if not ok then
		warn(\`{module.Name} did not start: {problem}\`)
	end
end
`,
  "src/ReplicatedStorage/Client/Screens/Beach.luau": `--!strict
-- The purse in the corner, the shop window, one line for news.
local Players = game:GetService("Players")
local ProximityPromptService = game:GetService("ProximityPromptService")
local Items = require("@game/ReplicatedStorage/Shared/Content/Items")
local Messages = require("@game/ReplicatedStorage/Shared/Messages")
local MyData = require("@game/ReplicatedStorage/Kit/Client/MyData")

local Beach = {}

local function make(class: string, props: { [string]: any }, parent: Instance): any
	local item = Instance.new(class :: any) :: any
	for key, value in props do
		item[key] = value
	end
	item.Parent = parent
	return item
end

function Beach.start()
	local gui = make("ScreenGui", { Name = "Beach", ResetOnSpawn = false }, Players.LocalPlayer:WaitForChild("PlayerGui"))
	local purse = make("TextLabel", { Name = "Purse", Text = "0 shells", TextSize = 26, Size = UDim2.fromOffset(170, 44), Position = UDim2.fromOffset(16, 16), BackgroundColor3 = Color3.fromRGB(40, 60, 70), TextColor3 = Color3.new(1, 1, 1) }, gui)
	local news = make("TextLabel", { Name = "News", Text = "", TextSize = 22, Size = UDim2.fromOffset(420, 40), Position = UDim2.new(0.5, -210, 0, 16), BackgroundTransparency = 1, TextColor3 = Color3.new(1, 1, 1) }, gui)
	local window = make("Frame", { Name = "Shop", Visible = false, Size = UDim2.fromScale(0.5, 0.62), Position = UDim2.fromScale(0.25, 0.19), BackgroundColor3 = Color3.fromRGB(245, 236, 215) }, gui)
	make("TextLabel", { Name = "Title", Text = "Mai's Stall", TextSize = 32, Size = UDim2.new(1, -60, 0, 48), BackgroundTransparency = 1 }, window)
	local close = make("TextButton", { Name = "Close", Text = "X", TextSize = 28, Size = UDim2.fromOffset(48, 48), Position = UDim2.new(1, -52, 0, 4), BackgroundColor3 = Color3.fromRGB(200, 70, 60) }, window)
	close.Activated:Connect(function()
		window.Visible = false
	end)
	for i, item in Items do
		local card = make("Frame", { Name = item.id, Size = UDim2.new(0.3, 0, 1, -76), Position = UDim2.new(0.025 + (i - 1) * 0.325, 0, 0, 60), BackgroundColor3 = Color3.fromRGB(225, 208, 170) }, window)
		make("TextLabel", { Name = "Title", Text = item.name, TextSize = 24, Size = UDim2.new(1, 0, 0, 40), BackgroundTransparency = 1 }, card)
		make("TextLabel", { Name = "About", Text = item.about, TextSize = 18, TextWrapped = true, Size = UDim2.new(1, 0, 0, 44), Position = UDim2.fromOffset(0, 44), BackgroundTransparency = 1 }, card)
		local buy = make("TextButton", { Name = "Buy", Text = tostring(item.price), TextSize = 26, Size = UDim2.new(0.8, 0, 0, 52), Position = UDim2.new(0.1, 0, 1, -62), BackgroundColor3 = Color3.fromRGB(90, 160, 90) }, card)
		buy.Activated:Connect(function()
			Messages.buy:send(item.id)
		end)
		MyData.watch("items", function(owned)
			if owned and owned[item.id] then
				buy.Text = "Owned"
			end
		end)
	end
	ProximityPromptService.PromptTriggered:Connect(function(prompt)
		if prompt.Name == "ShopPrompt" then
			window.Visible = true
		end
	end)
	Messages.notice:listen(function(text: string)
		news.Text = text
	end)
	Messages.shellTaken:listen(function(shell: BasePart?)
		if shell then
			shell.Transparency = 1
			task.delay(25, function()
				shell.Transparency = 0
			end)
		end
	end)
	MyData.watch("shells", function(count)
		purse.Text = \`{count or 0} shells\`
	end)
end

return Beach
`,
  "src/ServerScriptService/Main.server.luau": `--!strict
local folder = script.Parent :: any
for _, name in { "Save", "Shells", "Shop" } do
	local ok, problem = pcall((require(folder.Services[name]) :: any).start)
	if not ok then
		error(\`The service {name} did not start: {problem}\`)
	end
end
`,
  "src/ServerScriptService/Services/Save.luau": `--!strict
local PlayerData = require("@game/ServerScriptService/Kit/PlayerData")
local Save = {}
function Save.start()
	PlayerData.start({ store = "Players", template = { shells = 0, items = {} } })
end
return Save
`,
  "src/ServerScriptService/Services/Shells.luau": `--!strict
-- Shells on the beach: each player has his own.
local CollectionService = game:GetService("CollectionService")
local Players = game:GetService("Players")
local PlayerData = require("@game/ServerScriptService/Kit/PlayerData")
local Config = require("@game/ReplicatedStorage/Shared/Config/Shells")
local Messages = require("@game/ReplicatedStorage/Shared/Messages")

local Shells = {}
local taken: { [Player]: { [Instance]: number } } = {}

local function touch(shell: BasePart, hit: BasePart)
	local player = Players:GetPlayerFromCharacter(hit.Parent :: any)
	local character = player and player.Character
	local root = character and character:FindFirstChild("HumanoidRootPart") :: BasePart?
	local human = character and character:FindFirstChildOfClass("Humanoid")
	if not player or not root or not human or human.Health <= 0 or (root.Position - shell.Position).Magnitude > Config.reach then
		return
	end
	local mine = taken[player] or {}
	taken[player] = mine
	if mine[shell] and os.clock() - mine[shell] < Config.returnAfter then
		return
	end
	local value = shell:GetAttribute("Value") :: number
	local ok = PlayerData.update(player, function(save)
		save.shells += value
	end)
	if ok then
		mine[shell] = os.clock()
		Messages.shellTaken:send(player, shell, value)
	end
end

function Shells.start()
	for _, shell in CollectionService:GetTagged("Coin") do
		(shell :: BasePart).Touched:Connect(function(hit)
			touch(shell :: BasePart, hit)
		end)
	end
	Players.PlayerRemoving:Connect(function(player)
		taken[player] = nil
	end)
end

return Shells
`,
  "src/ServerScriptService/Services/Shop.luau": `--!strict
-- Mai's stall. The player sends an id, nothing else is believed.
local PlayerData = require("@game/ServerScriptService/Kit/PlayerData")
local Items = require("@game/ReplicatedStorage/Shared/Content/Items")
local Messages = require("@game/ReplicatedStorage/Shared/Messages")

local Shop = {}

function Shop.start()
	Messages.buy:listen(function(player: Player, id: string)
		for _, item in Items do
			if item.id == id then
				local ok, say = PlayerData.update(player, function(save)
					if save.items[id] then
						return false, "You have it already."
					elseif save.shells < item.price then
						return false, \`You need {item.price - save.shells} more shells.\`
					end
					save.shells -= item.price
					save.items[id] = true
				end)
				Messages.notice:send(player, if ok then \`The {item.name} is yours.\` else say or "Please wait.")
			end
		end
	end)
end

return Shop
`,
};

export function smallGame(root, { change = () => {}, place = (tree) => tree } = {}) {
  const files = { ...FILES };
  const tree = JSON.parse(JSON.stringify(PROJECT)), ground = world();
  change(files, { world: ground, project: tree });
  files["default.project.json"] ??= JSON.stringify(place(tree), null, "\t") + "\n";
  files["gen/World.model.json"] = JSON.stringify(ground);
  for (const [name, text] of Object.entries(files)) {
    if (text === null) continue;
    mkdirSync(dirname(join(root, name)), { recursive: true });
    writeFileSync(join(root, name), text);
  }
  cpSync(join(KIT, "core/ReplicatedStorage/Kit"), join(root, "src/ReplicatedStorage/Kit"), { recursive: true });
  cpSync(join(KIT, "core/ServerScriptService/Kit"), join(root, "src/ServerScriptService/Kit"), { recursive: true });
  return root;
}

// A folder that vanishes with the test.
export function makeFolder(t) {
  const folder = mkdtempSync(join(tmpdir(), "rbxkit-play-"));
  t.after(() => rmSync(folder, { recursive: true, force: true, maxRetries: 10 }));
  return folder;
}

if (process.argv[1] === fileURLToPath(import.meta.url) && process.argv[2]) console.log(smallGame(resolve(process.argv[2])));
