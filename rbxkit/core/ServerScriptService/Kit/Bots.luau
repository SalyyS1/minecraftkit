--!strict
-- @part bots | little robots fill a small round, so nobody waits alone; everybody sees that they are bots | needs walker
--
--	Bots.start({ names = { "Ada", "Milo", "Pip" } })                       -- make = function(name) return model end for another body
--	Rounds.start({ fill = function(round) return Bots.fill(round, 4) end, ... })     -- people and robots together are four
--	Bots.play(round, function(bot)                                         -- in `begin`: what each one does until the round ends
--		while bot.walker:goAsync(somewhere()) do task.wait(math.random()) end
--	end)
--
-- A bot is a table: name ("Bot Ada"), model, walker, bot = true. Rounds counts it among round.players, so ask before you pay:
-- `if typeof(player) == "Instance"`. Never let a bot pass for a person, win a ranking, or write in the chat: players feel
-- cheated when they find out, and Roblox forbids to pretend a full game.
local Walker = require("./Walker")

export type Bot = { name: string, model: Model, walker: Walker.Walker, bot: boolean, data: { [string]: any } }

local Bots = {}
local names = { "Ada", "Milo", "Pip", "Nova", "Rusty", "Bea", "Otto", "Luma" }
local COLORS = { "E8743B", "3B9FE8", "F2C230", "7BC950", "C45BD6", "E85B7A" }
local make: (name: string) -> Model

local function part(model: Model, name: string, size: Vector3, at: CFrame, color: string, shape: Enum.PartType?, material: Enum.Material?): Part
	local made = Instance.new("Part")
	made.Name, made.Size, made.CFrame = name, size, at
	made.Color, made.Material = Color3.fromHex(color), material or Enum.Material.SmoothPlastic
	made.Shape = shape or Enum.PartType.Block
	made.CanCollide, made.Massless = false, true
	made.Parent = model
	return made
end

-- A robot on one wheel: it needs no walking animation and nobody takes it for a player. It looks to -Z.
function Bots.robot(name: string): Model
	local color = COLORS[(string.byte(name, #name) + #name) % #COLORS + 1]
	local model = Instance.new("Model")
	model.Name = name
	local root = part(model, "HumanoidRootPart", Vector3.new(2, 2, 1), CFrame.new(), color)
	root.Transparency, root.CanCollide, root.Massless = 1, true, false
	local across = CFrame.Angles(0, 0, math.pi / 2)
	part(model, "Body", Vector3.new(2, 2, 1.7), CFrame.new(0, -0.3, 0), color)
	part(model, "Belly", Vector3.new(1.4, 1, 0.1), CFrame.new(0, -0.3, -0.88), "F4F1E8")
	part(model, "Belt", Vector3.new(2.1, 0.3, 1.8), CFrame.new(0, -1.3, 0), "3A3F47")
	part(model, "Wheel", Vector3.new(0.7, 1.7, 1.7), CFrame.new(0, -2.15, 0), "2B2F36", Enum.PartType.Cylinder)
	part(model, "Hub", Vector3.new(0.8, 0.8, 0.8), CFrame.new(0, -2.15, 0), "C9CED6", Enum.PartType.Cylinder, Enum.Material.Metal)
	part(model, "Neck", Vector3.new(0.3, 0.6, 0.6), CFrame.new(0, 0.85, 0) * across, "3A3F47", Enum.PartType.Cylinder)
	part(model, "Head", Vector3.new(2.3, 1.5, 1.6), CFrame.new(0, 1.75, 0), "F4F1E8")
	part(model, "Face", Vector3.new(1.9, 1, 0.1), CFrame.new(0, 1.75, -0.8), "20242B", nil, Enum.Material.Glass)
	part(model, "Mast", Vector3.new(0.7, 0.15, 0.15), CFrame.new(0, 2.8, 0) * across, "3A3F47", Enum.PartType.Cylinder)
	part(model, "Light", Vector3.new(0.45, 0.45, 0.45), CFrame.new(0, 3.25, 0), color, Enum.PartType.Ball, Enum.Material.Neon)
	for _, side in { -1, 1 } do
		part(model, "Eye", Vector3.new(0.3, 0.5, 0.1), CFrame.new(side * 0.42, 1.78, -0.84), "8CF2E0", nil, Enum.Material.Neon)
		part(model, "Arm", Vector3.new(0.5, 1.6, 0.6), CFrame.new(side * 1.3, -0.4, 0), "3A3F47")
	end
	for _, other in model:GetChildren() do
		if other ~= root then
			local weld = Instance.new("WeldConstraint")
			weld.Part0, weld.Part1 = root, other :: BasePart
			weld.Parent = other
		end
	end
	model.PrimaryPart = root
	local humanoid = Instance.new("Humanoid")
	humanoid.RequiresNeck = false
	humanoid.RigType = Enum.HumanoidRigType.R15
	humanoid.HipHeight = 2 -- the root floats that high above the ground, the wheel touches it
	humanoid.Parent = model
	return model
end

function Bots.add(place: CFrame): Bot
	local name = "Bot " .. names[math.random(1, #names)]
	local model = make(name)
	local humanoid = model:FindFirstChildOfClass("Humanoid")
	if humanoid then
		humanoid.DisplayName = name
	end
	model.Name = name
	model:SetAttribute("Bot", true)
	model:PivotTo(place)
	model.Parent = workspace
	return { name = name, model = model, walker = Walker.new(model), bot = true, data = {} }
end

-- As many bots as are missing to `many`. They vanish with the round. For Rounds.start({ fill = … }).
function Bots.fill(round: any, many: number): { Bot }
	local list, used = {}, {}
	for index = #round.players + 1, many do
		local bot = Bots.add(CFrame.new(index * 4, 50, 0)) -- Rounds puts them on the map in the same moment
		while used[bot.name] and #list < #names do -- no two of the same name
			bot.name = "Bot " .. names[math.random(1, #names)]
		end
		used[bot.name], bot.model.Name = true, bot.name
		round.trove:Add(bot.model)
		table.insert(list, bot)
	end
	return list
end

-- Starts what every bot of a round does. It ends with the round, or when the bot falls.
function Bots.play(round: any, how: (bot: Bot) -> ())
	for _, bot in round.players do
		if type(bot) == "table" then
			local thread = task.spawn(how, bot)
			round.trove:Add(function()
				bot.walker:stop()
				pcall(task.cancel, thread)
			end)
		end
	end
end

function Bots.start(options: { names: { string }?, make: ((name: string) -> Model)? }?)
	names = (options and options.names) or names
	make = (options and options.make) or Bots.robot
end

return Bots
