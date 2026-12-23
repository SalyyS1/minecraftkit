--!strict
-- @part checkpoints | the last safe place of a player: only in order, saved, and he comes back there | needs playerdata, touch
--
--	Checkpoints.start({ save = true, skip = 0 })            -- parts with the tag Checkpoint and the attribute Order: 1, 2, 3 ...
--	Checkpoints.onReached(function(player, order, last) end) -- last: true at the highest one
--	Checkpoints.set(player, 0)                                -- back to the start, or on by one for a paid skip
--
-- Only the next one counts, so nobody walks backwards or flies ahead; `skip = 1` forgives one that was jumped over.
-- A player has the attribute Checkpoint, his screen can show it. The template needs `checkpoint = 0`.
local CollectionService = game:GetService("CollectionService")
local Players = game:GetService("Players")
local PlayerData = require("./PlayerData")
local Touch = require("./Touch")

export type Options = { save: boolean?, skip: number? }

local Checkpoints = {}
local reached: { [Player]: number } = {}
local calls: { (player: Player, order: number, last: boolean) -> () } = {}
local saving = true

local function orderOf(part: Instance): number
	return tonumber(part:GetAttribute("Order")) or 0
end

local function find(order: number): BasePart?
	for _, part in CollectionService:GetTagged("Checkpoint") do
		if part:IsA("BasePart") and orderOf(part) == order then
			return part
		end
	end
	return nil
end

function Checkpoints.last(): number
	local highest = 0
	for _, part in CollectionService:GetTagged("Checkpoint") do
		highest = math.max(highest, orderOf(part))
	end
	return highest
end

function Checkpoints.of(player: Player): number
	return reached[player] or 0
end

function Checkpoints.set(player: Player, order: number)
	reached[player] = order
	player:SetAttribute("Checkpoint", order)
	if saving then
		PlayerData.update(player, function(data)
			data.checkpoint = order
		end)
	end
end

function Checkpoints.onReached(call: (player: Player, order: number, last: boolean) -> ())
	table.insert(calls, call)
end

-- Puts the figure to its checkpoint; at 0 it stays where Roblox let it arrive.
function Checkpoints.back(player: Player)
	local part = find(Checkpoints.of(player))
	local character = player.Character
	if part and character then
		local to = part.CFrame + Vector3.new(0, part.Size.Y / 2 + 3, 0)
		pcall(function()
			player:RequestStreamAroundAsync(to.Position, 3)
		end)
		if player.Character == character then
			character:PivotTo(to)
		end
	end
end

function Checkpoints.start(options: Options?)
	local skip = (options and options.skip) or 0
	saving = not options or options.save ~= false
	if saving then
		PlayerData.need("checkpoint", 0, "Checkpoints")
	end
	Touch.on("Checkpoint", { again = 0.5 }, function(player, part)
		local order, now = orderOf(part), Checkpoints.of(player)
		if order > now and order <= now + 1 + skip then
			Checkpoints.set(player, order)
			local last = order >= Checkpoints.last()
			for _, call in calls do
				task.spawn(call, player, order, last)
			end
		end
	end)
	local function join(player: Player)
		player:SetAttribute("Checkpoint", Checkpoints.of(player))
		player.CharacterAdded:Connect(function()
			task.wait() -- Roblox puts the new figure to its spawn in this moment
			Checkpoints.back(player)
		end)
	end
	Players.PlayerAdded:Connect(join)
	Players.PlayerRemoving:Connect(function(player)
		reached[player] = nil
	end)
	for _, player in Players:GetPlayers() do
		join(player)
	end
	PlayerData.onLoaded(function(player, data)
		if saving and data.checkpoint > 0 then
			reached[player] = math.min(data.checkpoint, Checkpoints.last()) -- the course may have become shorter
			player:SetAttribute("Checkpoint", reached[player])
			Checkpoints.back(player)
		end
	end)
end

return Checkpoints
