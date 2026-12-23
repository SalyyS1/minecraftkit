--!strict
-- @part effectswire | the list of effects, and one effect as a small message of 14 to 34 bytes | needs net
-- Used by Effects on the device and by EffectsRelay on the server. You do not need it yourself.
--
--	local message = EffectsWire.write("explosion", position, { radius = 12 })     -- 16 bytes
--	local got = EffectsWire.read(message)      -- { name = "explosion", at = CFrame, options = { radius = 12 } }, nil when it is broken
--
-- An unreliable message may be lost; that is fine for smoke and sparks. Warnings go the reliable way.
-- Effects of the game itself are added with EffectsWire.add(table), on both sides with the same table.
local List = require("./Lists/Effects")

local EffectsWire = {
	effects = table.clone(List.effects) :: { [string]: any },
	pictures = List.pictures,
}
local names: { string } = table.clone(List.names)
local numbers: { [string]: number } = {}
for i, name in names do
	numbers[name] = i
	EffectsWire.effects[name].id = name
end

-- Names get their number by the alphabet, so both sides count the same as long as they add the same table.
function EffectsWire.add(own: { [string]: any }?)
	local fresh = {}
	for name, effect in own or {} do
		if not numbers[name] then
			table.insert(fresh, name)
		end
		effect.id = name
		EffectsWire.effects[name] = effect -- an own effect with a name of the kit replaces it
	end
	table.sort(fresh)
	for _, name in fresh do
		table.insert(names, name)
		numbers[name] = #names
	end
end

----------------------------------------------------------------------------------------------- colours

local BLACK, WHITE = Color3.new(), Color3.new(1, 1, 1)
local known: { [any]: { [string]: Color3 } } = {}

-- One colour becomes the four roles of an effect: pale (hot, near), full, deep (cooling down), dark (the end).
function EffectsWire.palette(color: Color3): { [string]: Color3 }
	return {
		pale = color:Lerp(WHITE, 0.62),
		full = color,
		deep = Color3.new(color.R * 0.72, color.G * 0.62, color.B * 0.7),
		dark = color:Lerp(BLACK, 0.71),
	}
end

function EffectsWire.roles(effect: any): { [string]: Color3 }
	local roles = known[effect]
	if not roles then
		roles = { pale = WHITE, full = WHITE, deep = Color3.fromHex("#A0A0A0"), dark = Color3.fromHex("#303030") }
		for role, value in effect.colors or {} do
			roles[role] = Color3.fromHex(value)
		end
		known[effect] = roles
	end
	return roles
end

----------------------------------------------------------------------------------------------- messages

local RADIUS, COLOR, GOAL, LOOK, TIME, SILENT = 1, 2, 4, 8, 16, 32

export type Said = { radius: number?, color: Color3?, to: Vector3?, look: Vector3?, time: number?, sound: boolean? }

local function writeVector(b: buffer, at: number, v: Vector3)
	buffer.writef32(b, at, v.X)
	buffer.writef32(b, at + 4, v.Y)
	buffer.writef32(b, at + 8, v.Z)
end

local function readVector(b: buffer, at: number): Vector3
	return Vector3.new(buffer.readf32(b, at), buffer.readf32(b, at + 4), buffer.readf32(b, at + 8))
end

function EffectsWire.write(name: string, position: Vector3, options: Said?): buffer
	local number = numbers[name]
	if not number then
		error(`There is no effect "{name}"`, 2)
	end
	local o: Said = options or {}
	local flags, size = 0, 14
	for _, one in { { o.radius ~= nil, RADIUS, 2 }, { o.color ~= nil, COLOR, 3 }, { o.to ~= nil, GOAL, 12 }, { o.look ~= nil, LOOK, 1 }, { o.time ~= nil, TIME, 2 }, { o.sound == false, SILENT, 0 } } do
		if one[1] then
			flags += one[2] :: number
			size += one[3] :: number
		end
	end
	local b = buffer.create(size)
	buffer.writeu8(b, 0, number)
	buffer.writeu8(b, 1, flags)
	writeVector(b, 2, position)
	local at = 14
	if o.radius then
		buffer.writeu16(b, at, math.clamp(math.round(o.radius * 64), 0, 65535))
		at += 2
	end
	if o.color then
		buffer.writeu8(b, at, math.round(o.color.R * 255))
		buffer.writeu8(b, at + 1, math.round(o.color.G * 255))
		buffer.writeu8(b, at + 2, math.round(o.color.B * 255))
		at += 3
	end
	if o.to then
		writeVector(b, at, o.to)
		at += 12
	end
	if o.look then
		buffer.writeu8(b, at, math.round((math.atan2(-o.look.X, -o.look.Z) / (2 * math.pi) % 1) * 256) % 256)
		at += 1
	end
	if o.time then
		buffer.writeu16(b, at, math.clamp(math.round(o.time * 100), 0, 65535))
	end
	return b
end

function EffectsWire.read(b: buffer): { name: string, at: CFrame, options: Said }?
	local size = if type(b) == "buffer" then buffer.len(b) else 0
	if size < 14 then
		return nil
	end
	local name, flags = names[buffer.readu8(b, 0)], buffer.readu8(b, 1)
	local need = 14 + (if bit32.btest(flags, RADIUS) then 2 else 0) + (if bit32.btest(flags, COLOR) then 3 else 0) + (if bit32.btest(flags, GOAL) then 12 else 0)
		+ (if bit32.btest(flags, LOOK) then 1 else 0) + (if bit32.btest(flags, TIME) then 2 else 0)
	if not name or size ~= need then
		return nil
	end
	local options: Said = {}
	local turn, at = 0, 14
	if bit32.btest(flags, RADIUS) then
		options.radius = buffer.readu16(b, at) / 64
		at += 2
	end
	if bit32.btest(flags, COLOR) then
		options.color = Color3.fromRGB(buffer.readu8(b, at), buffer.readu8(b, at + 1), buffer.readu8(b, at + 2))
		at += 3
	end
	if bit32.btest(flags, GOAL) then
		options.to = readVector(b, at)
		at += 12
	end
	if bit32.btest(flags, LOOK) then
		turn = buffer.readu8(b, at) / 256 * 2 * math.pi
		at += 1
	end
	if bit32.btest(flags, TIME) then
		options.time = buffer.readu16(b, at) / 100
	end
	if bit32.btest(flags, SILENT) then
		options.sound = false
	end
	return { name = name, at = CFrame.new(readVector(b, 2)) * CFrame.Angles(0, turn, 0), options = options }
end

-- The two messages of the kit for effects. The server makes them, a device waits for them.
local made: any
function EffectsWire.lines(): any
	if not made then
		local Net = require("@game/ReplicatedStorage/Kit/Net") :: any
		made = Net.define({
			kitEffect = { from = "server", unreliable = true, args = { Net.bytes(64), Net.optional(Net.any()) } },
			kitWarning = { from = "server", args = { Net.bytes(64), Net.optional(Net.any()) } },
		}, "KitEffectMessages")
	end
	return made
end

return EffectsWire
