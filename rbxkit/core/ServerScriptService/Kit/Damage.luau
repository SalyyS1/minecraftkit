--!strict
-- @part damage | the only door through which players get hurt: teams, protection after arriving, who gets the defeat | needs arrivals
--
--	Damage.start({ protect = 3, friends = Teams.friends, message = Messages.hurt })     -- 3 seconds safe after arriving
--	    hurt = { from = "server", args = { Net.vector(), Net.number(0, 1e6), Net.vector() } }        -- from where, amount, push
--	Damage.hit(ben, 20, ana, "rifle", place, push)                        -- true when it hurt; nil instead of ana for a trap
--	Damage.onDefeat(function(victim, by, how, helpers) end)               -- once per defeat; by is nil when nobody did it
--	Damage.onHit(function(victim, amount, by, how) end)
--	Damage.open(false)                                                     -- peace: lobby, result, a talk
--
-- The amount comes from a table of the server, never from a message. Whoever attacks loses his own protection at once.
-- A player has the attribute Protected while nobody can hurt him, his device can show it. The push is done by his own device,
-- his figure belongs to it: root.AssemblyLinearVelocity += push.
local Players = game:GetService("Players")
local Arrivals = require("./Arrivals")

export type Options = {
	message: any?,
	protect: number?,
	friends: ((a: Player, b: Player) -> boolean)?,
	allowed: ((victim: Player, by: Player?) -> boolean)?, -- your own rule, for example: not in the zone "safe"
}
type Record = { by: Player, how: string, at: number, sums: { [Player]: number } }

local REMEMBERED = 10 -- seconds a hit counts for a defeat, also for one by falling afterwards

local Damage = {}
local options: Options = {}
local open = true
local safeUntil: { [Player]: number } = {}
local records: { [Player]: Record } = {}
local defeats: { (victim: Player, by: Player?, how: string, helpers: { Player }) -> () } = {}
local hits: { (victim: Player, amount: number, by: Player?, how: string) -> () } = {}

function Damage.protect(player: Player, seconds: number)
	local till = os.clock() + seconds
	safeUntil[player] = till
	player:SetAttribute("Protected", seconds > 0)
	if seconds > 0 then
		task.delay(seconds, function()
			if safeUntil[player] == till and player.Parent == Players then
				player:SetAttribute("Protected", false)
			end
		end)
	end
end

function Damage.protected(player: Player): boolean
	return os.clock() < (safeUntil[player] or 0)
end

-- May this attacker hurt this player at all right now?
function Damage.may(victim: Player, by: Player?): boolean
	if not open or Damage.protected(victim) or not Arrivals.here(victim) then
		return false
	elseif by and (by == victim or (options.friends and options.friends(victim, by))) then
		return false
	end
	return not options.allowed or options.allowed(victim, by)
end

function Damage.hit(victim: Player, amount: number, by: Player?, how: string, from: Vector3?, push: Vector3?): boolean
	local humanoid = victim.Character and victim.Character:FindFirstChildOfClass("Humanoid")
	if not (amount > 0 and amount < math.huge) or not humanoid or humanoid.Health <= 0 then
		return false
	elseif by and Damage.protected(by) then
		Damage.protect(by, 0)
	end
	if not Damage.may(victim, by) then
		return false
	end
	if by then
		local record = records[victim]
		if not record or os.clock() - record.at > REMEMBERED then
			record = { by = by, how = how, at = 0, sums = {} }
		end
		record.by, record.how, record.at = by, how, os.clock()
		record.sums[by] = (record.sums[by] or 0) + amount
		records[victim] = record -- before the hit: the defeat below asks for it
	end
	local before = humanoid.Health
	humanoid:TakeDamage(amount)
	if humanoid.Health >= before then
		return false -- a ForceField of Roblox
	end
	if options.message then
		options.message:send(victim, from or (victim.Character :: Model):GetPivot().Position, amount, push or Vector3.zero)
	end
	for _, call in hits do
		task.spawn(call, victim, amount, by, how)
	end
	return true
end

local function fell(victim: Player)
	local record = records[victim]
	records[victim] = nil
	local fresh = record ~= nil and os.clock() - record.at <= REMEMBERED
	local by = if fresh and record.by.Parent == Players then record.by else nil
	local helpers = {}
	for player in if fresh then record.sums else {} do
		if player ~= by and player.Parent == Players then
			table.insert(helpers, player)
		end
	end
	for _, call in defeats do
		task.spawn(call, victim, by, if fresh then record.how else "world", helpers)
	end
end

function Damage.onDefeat(call: (victim: Player, by: Player?, how: string, helpers: { Player }) -> ())
	table.insert(defeats, call)
end

function Damage.onHit(call: (victim: Player, amount: number, by: Player?, how: string) -> ())
	table.insert(hits, call)
end

function Damage.open(yes: boolean)
	open = yes
end

function Damage.start(given: Options?)
	options = given or {}
	Arrivals.start()
	local function arrive(player: Player, character: Model)
		records[player] = nil
		Damage.protect(player, options.protect or 3)
		local humanoid = character:FindFirstChildOfClass("Humanoid") or character:WaitForChild("Humanoid", 10) :: Humanoid?
		if humanoid and humanoid:IsA("Humanoid") then
			humanoid.Died:Once(function()
				fell(player)
			end)
		end
	end
	local function join(player: Player)
		player.CharacterAdded:Connect(function(character)
			arrive(player, character)
		end)
		if player.Character then
			task.spawn(arrive, player, player.Character)
		end
	end
	Players.PlayerAdded:Connect(join)
	Players.PlayerRemoving:Connect(function(player)
		safeUntil[player], records[player] = nil, nil
	end)
	for _, player in Players:GetPlayers() do
		join(player)
	end
end

return Damage
