--!strict
-- @part combat | blows and shots decided by the server: a wish comes in, the server looks who is really there, and everybody near sees a blow before it lands | needs aim, damage, firecontrol, history, hittest, playerstates, signs, values, walls
-- Copy into Shared/Messages.luau. No message of a player names a victim, a place or a damage. The last three are optional.
--
--	strike = { from = "client", rate = 6 },                                                   -- a blow with what he holds
--	shoot = { from = "client", rate = 20, args = { Net.whole(1, 1e9), Net.direction(), Net.number(0, 1e11) } },   -- see Aim
--	reload = { from = "client", rate = 2 },
--	ammo = { from = "server", args = { Net.whole(0, 1e6), Net.whole(0, 1e6), Net.number(0, 1e11) } },     -- left, most, full at
--	hit = { from = "server", args = { Net.vector(), Net.number(0, 1e6), Net.flag(), Net.flag() } },       -- place, amount, head, defeated
--	shot = { from = "server", unreliable = true, args = { Net.object("Player"), Net.id(24), Net.direction() } },   -- others shoot
--
--	Combat.start({ messages = Messages, weapons = Weapons, enemies = { Crowd }, allowed = Rounds.isIn })
--	Combat.hold(player, "rifle")                      -- after the server has seen that he owns it; nil: empty hands
--
-- A blow with a `delay` is shown to all others near at the click: Client/Abilities.start({}) on the device draws the raised arm.
-- Between players take 0.5 s at least, else nobody can step back. Whoever sits (PlayerStates) or falls meanwhile strikes nothing.
--
-- Shared/Config/Weapons.luau:  sword = { every = 0.6, damage = 25, box = Vector3.new(6, 6, 8), delay = 0.5, push = 40 },
--	rifle = { every = 0.12, damage = 12, far = 6, range = 300, head = 1.5, spread = 1, magazine = 24, reload = 1.8 }
local Players = game:GetService("Players")
local Aim = require("@game/ReplicatedStorage/Kit/Aim")
local Values = require("@game/ReplicatedStorage/Kit/Values")
local Damage = require("./Damage")
local FireControl = require("./FireControl")
local History = require("./History")
local HitTest = require("./HitTest")
local PlayerStates = require("./PlayerStates")
local Signs = require("./Signs")
local Walls = require("./Walls")

export type Weapon = FireControl.Weapon & {
	damage: number,
	far: number?, -- damage at the end of the range
	range: number?, -- shots only
	head: number?, -- factor for the head
	spread: number?, -- degrees
	pellets: number?,
	box: Vector3?, -- blows only: width, height, depth in front of the figure
	delay: number?, -- seconds from the click until the blow lands: time to step back
	push: number?,
}
export type Settings = {
	messages: any,
	weapons: any, -- { [string]: Weapon }
	enemies: { any }?, -- Crowd, Waves
	allowed: ((player: Player) -> boolean)?, -- the right moment of the round, not in the lobby ...
}

local Combat = {}
local settings: Settings
local control: FireControl.Control
local lastShot: { [Player]: number } = {}

local function tell(player: Player, name: string, ...: any)
	local line = rawget(settings.messages, name)
	if line then
		line:send(player, ...)
	end
end

local function able(player: Player): boolean
	local humanoid = player.Character and player.Character:FindFirstChildOfClass("Humanoid")
	return humanoid ~= nil and humanoid.Health > 0 and not PlayerStates.is(player, "sits") and (not settings.allowed or settings.allowed(player))
end

local blocked = Walls.between

local function boxes(moment: number, except: Player): { HitTest.Box }
	local list = History.boxes(moment, except)
	for _, source in settings.enemies or {} do
		for _, box in source.boxes(moment) do
			table.insert(list, box)
		end
	end
	return list
end

-- Who gets hurt is a player or an enemy of Crowd or Waves; both are asked for a true "it hurt".
local function hurt(player: Player, who: any, amount: number, how: string, place: Vector3, head: boolean, push: Vector3)
	local done, over = false, false
	if typeof(who) == "Instance" then
		done = Damage.hit(who, amount, player, how, History.eyes(player), push)
		local humanoid = who.Character and who.Character:FindFirstChildOfClass("Humanoid")
		over = done and (not humanoid or humanoid.Health <= 0)
	else
		done, over = who.owner.hurt(who.id, amount, player, how, push)
	end
	if done then
		tell(player, "hit", place, amount, head, over)
	end
end

local function strike(player: Player)
	local id = if able(player) then control:shoot(player, workspace:GetServerTimeNow()) else nil
	local weapon: Weapon? = if id then settings.weapons[id] else nil
	local size = weapon and weapon.box
	if not id or not weapon or not size then
		return
	elseif weapon.delay then
		local at = History.eyes(player)
		if at then
			Signs.near(at, { what = "swing", who = player, id = id, at = workspace:GetServerTimeNow() + weapon.delay }, player)
		end
		task.wait(weapon.delay)
	end
	local now = workspace:GetServerTimeNow()
	local root, eyes = History.at(player, now), History.eyes(player)
	if not root or not eyes or not able(player) then
		return -- fell or left while swinging
	end
	local front = root * CFrame.new(0, 0, -size.Z / 2)
	local seen: { [any]: boolean } = {}
	for _, box in boxes(History.moment(player, now - player:GetNetworkPing() / 2), player) do
		local place = box.frame.Position
		if not seen[box.who] and HitTest.inside(place, front, size + Vector3.one * 1.5) and not blocked(eyes, place) then
			seen[box.who] = true
			local away = (place - root.Position) * Vector3.new(1, 0, 1)
			local push = if away.Magnitude > 0.1 then away.Unit * (weapon.push or 0) else Vector3.zero
			hurt(player, box.who, weapon.damage, id, place, false, push)
		end
	end
end

local function shoot(player: Player, number: number, direction: Vector3, clicked: number)
	local origin = History.eyes(player)
	if not origin or not able(player) or number <= (lastShot[player] or 0) then
		return -- the same shot twice
	end
	lastShot[player] = number
	local now = workspace:GetServerTimeNow()
	local id, why = control:shoot(player, now)
	local weapon: Weapon? = if id then settings.weapons[id] else nil
	local range = weapon and weapon.range
	if not id or not weapon or not range then
		if why ~= "too fast" then
			Combat.count(player) -- his device counts differently: put it right
		end
		return
	end
	local targets = boxes(History.moment(player, clicked), player)
	local sums: { [any]: { amount: number, head: boolean, place: Vector3 } } = {}
	for _, way in Aim.spread(direction, weapon.spread, weapon.pellets, number) do
		local hit = HitTest.first(origin, way, range, targets)
		if hit and not blocked(origin, origin + way * hit.at) then
			local amount = weapon.damage + ((weapon.far or weapon.damage) - weapon.damage) * hit.at / range
			local sum = sums[hit.box.who] or { amount = 0, head = false, place = origin + way * hit.at }
			sums[hit.box.who] = sum
			sum.amount += amount * (if hit.box.head then weapon.head or 1 else 1)
			sum.head = sum.head or hit.box.head == true
		end
	end
	for who, sum in sums do
		hurt(player, who, sum.amount, id, sum.place, sum.head, direction * (weapon.push or 0))
	end
	local line = rawget(settings.messages, "shot")
	for _, other in if line then Players:GetPlayers() else {} do
		local eyes = History.eyes(other)
		if other ~= player and eyes and (eyes - origin).Magnitude < 300 then
			line:send(other, player, id, direction)
		end
	end
end

-- Tells the device what is in the weapon: after taking it, after reloading, after a refused shot.
function Combat.count(player: Player, fullAt: number?)
	local left, most = control:left(player, workspace:GetServerTimeNow())
	if most ~= math.huge then
		tell(player, "ammo", left, most, fullAt or 0)
	end
end

function Combat.hold(player: Player, id: string?)
	control:hold(player, id, workspace:GetServerTimeNow())
	player:SetAttribute("Weapon", id) -- every device may see what somebody holds
	Combat.count(player)
end

function Combat.holds(player: Player): string?
	return control:holds(player)
end

function Combat.start(given: Settings)
	Values.expect(given.weapons, { every = 0.5, damage = 10 }, "Combat")
	settings = given
	control = FireControl.new(given.weapons)
	History.start()
	Signs.start()
	local messages = given.messages
	if rawget(messages, "strike") then
		messages.strike:listen(strike)
	end
	if rawget(messages, "shoot") then
		messages.shoot:listen(shoot)
		messages.reload:listen(function(player)
			local now = workspace:GetServerTimeNow()
			local full = if able(player) then control:reload(player, now) else nil
			if full then
				Combat.count(player, full)
				task.wait(full - now)
				Combat.count(player)
			end
		end)
	end
	Players.PlayerRemoving:Connect(function(player)
		control:forget(player)
		lastShot[player] = nil
	end)
end

return Combat
