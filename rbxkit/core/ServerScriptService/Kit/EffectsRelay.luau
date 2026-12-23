--!strict
-- @part effectsrelay | shows an effect to the players near by, with one small message | needs effectswire, net
-- The device that acts draws at once, without waiting. After the server has accepted the action it tells the others:
--
--	EffectsRelay.start()                                                          -- once, in Main.server
--	EffectsRelay.play("explosion", position, { radius = 12, except = player })    -- player has already drawn it himself
--	EffectsRelay.play("burn", enemyModel, { time = 4 })                           -- lasting effects need their time here
--	EffectsRelay.play("danger-zone", spot, { radius = 9, time = 1.2 })            -- warnings go to all, the reliable way
--
-- There is no message from a device that says "show this to everybody": a cheater would fill all screens with it.
-- The server never makes ParticleEmitters itself; that would cost every player, also those far away.
local Players = game:GetService("Players")
local EffectsWire = require("@game/ReplicatedStorage/Kit/Client/EffectsWire")

export type Options = {
	radius: number?,
	color: Color3?,
	to: (Vector3 | Instance)?,
	look: Vector3?,
	time: number?,
	sound: boolean?,
	except: Player?, -- this one has drawn it already
	only: Player?, -- nobody else sees it
	near: number?, -- studs, 120 and three times the radius when missing
}

local EffectsRelay = {}
local MOST = 30 -- effects a second to one player; more is a mistake in the game or somebody who hits very fast
local sent: { [Player]: { at: number, count: number } } = {}

local function room(player: Player): boolean
	local now = os.clock()
	local mine = sent[player]
	if not mine or now - mine.at >= 1 then
		mine = { at = now, count = 0 }
		sent[player] = mine
	end
	mine.count += 1
	return mine.count <= MOST
end

local function spot(where: any): Vector3
	if typeof(where) == "Vector3" then
		return where
	elseif typeof(where) == "CFrame" then
		return where.Position
	elseif where:IsA("Attachment") then
		return where.WorldPosition
	end
	return where:GetPivot().Position
end

function EffectsRelay.play(name: string, where: Vector3 | CFrame | Instance, options: Options?)
	local o: Options = options or {}
	local effect = EffectsWire.effects[name]
	if not effect then
		error(`There is no effect "{name}". The names stand in Kit/Client/Lists/Effects.`, 2)
	elseif effect.holds and not o.time then
		error(`"{name}" lasts until it is stopped. Say how long: EffectsRelay.play("{name}", where, \{ time = 4 \})`, 2)
	end
	local at = spot(where)
	local thing = if typeof(where) == "Instance" and where:IsA("PVInstance") then where else nil
	local look = o.look or (if typeof(where) == "CFrame" then where.LookVector else nil)
	local message = EffectsWire.write(name, at, {
		radius = o.radius, color = o.color, to = if o.to then spot(o.to) else nil,
		look = if o.to or thing then nil else look, time = o.time, sound = o.sound,
	})
	local warning = effect.kind == "warn"
	local line = if warning then EffectsWire.lines().kitWarning else EffectsWire.lines().kitEffect
	local near = o.near or (if warning then 250 else 120) + 3 * (o.radius or effect.radius)
	for _, player in if o.only then { o.only } else Players:GetPlayers() do
		local character = player.Character
		if player ~= o.except and character and (character:GetPivot().Position - at).Magnitude <= near and (warning or room(player)) then
			line:send(player, message, thing)
		end
	end
end

-- own = effects of the game itself, the same table as in Effects.start on the device.
function EffectsRelay.start(own: { [string]: any }?)
	EffectsWire.add(own)
	EffectsWire.lines()
	Players.PlayerRemoving:Connect(function(player)
		sent[player] = nil
	end)
end

return EffectsRelay
