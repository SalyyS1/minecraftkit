--!strict
-- @part crowdwire | many enemies in one small message, 11 bytes each; Crowd writes it, Bodies reads it | needs net
-- Nobody needs this file directly. Every message says everything about the enemies in it (kind, place, direction, life, what
-- they do), so a lost message does no harm and a player who comes later needs nothing special.
--
--	local wire = CrowdWire.new(KINDS)                     -- the same table on both sides; kinds get their number by the alphabet
--	local message = wire.write({ one, two }, 1, 2)        -- buffer with the members 1 to 2 of the list
--	for _, seen in wire.read(message) do print(seen.id, seen.kind, seen.place, seen.look, seen.life, seen.state) end
--
-- Places lie within 4,096 studs of the centre and between -1,000 and 3,000 studs high, exact to an eighth of a stud.
local Net = require("./Net")

export type Seen = { id: number, kind: string, place: Vector3, look: number, life: number, state: string }

local CrowdWire = {}
CrowdWire.MOST = 80 -- enemies in one message: an unreliable one carries 1,000 bytes and not one more
CrowdWire.STATES = { "rest", "walk", "notice", "chase", "swing", "strike", "home", "down" }

local SIZE = 11

-- How many studs along its way an enemy of Waves is: `speed` until `till`, then `after`. Nobody walks out at the beginning.
-- Server and device count with this one sum, so an enemy that was pushed or stands for a while is at the same place for all.
function CrowdWire.along(one: any, time: number): number
	local first = math.min(time, one.till) - one.at
	local at = math.max(0, one.from + one.speed * first)
	return if time > one.till then math.max(0, at + one.after * (time - one.till)) else at
end

local lines: any = nil
function CrowdWire.lines(): any
	lines = lines or Net.define({
		kitCrowd = { from = "server", unreliable = true, args = { Net.bytes(880) } }, -- enemies as numbers, see Crowd
		kitWaves = { from = "server", args = { Net.any(), Net.flag() } }, -- enemies on a fixed way: born, another pace, hurt, a note to show, gone
		kitWavesWanted = { from = "client", rate = 1, burst = 3 }, -- "I draw them now, send me all that are there"
	}, "KitCrowd")
	return lines
end

function CrowdWire.new(kinds: any)
	local names: { string }, numbers: { [string]: number } = {}, {}
	for name in kinds do
		table.insert(names, name)
	end
	table.sort(names)
	for number, name in names do
		numbers[name] = number
	end

	local function write(list: { any }, first: number, last: number): buffer
		local out = buffer.create((last - first + 1) * SIZE)
		local at = 0
		for index = first, last do
			local one = list[index]
			local place: Vector3 = one.place
			buffer.writeu16(out, at, one.id)
			buffer.writeu8(out, at + 2, numbers[one.kind])
			buffer.writeu16(out, at + 3, math.clamp((place.X + 4096) * 8 + 0.5, 0, 65535) // 1)
			buffer.writeu16(out, at + 5, math.clamp((place.Y + 1024) * 16 + 0.5, 0, 65535) // 1)
			buffer.writeu16(out, at + 7, math.clamp((place.Z + 4096) * 8 + 0.5, 0, 65535) // 1)
			buffer.writeu8(out, at + 9, (one.look / (2 * math.pi) % 1 * 256) // 1)
			local life = math.clamp(math.ceil(one.life / one.most * 31), 0, 31) -- 0 only for somebody who is really down
			buffer.writeu8(out, at + 10, life * 8 + (table.find(CrowdWire.STATES, one.state) or 1) - 1)
			at += SIZE
		end
		return out
	end
	local function read(message: buffer): { Seen }
		local list: { Seen } = {}
		for at = 0, buffer.len(message) - SIZE, SIZE do
			local last = buffer.readu8(message, at + 10)
			table.insert(list, {
				id = buffer.readu16(message, at),
				kind = names[buffer.readu8(message, at + 2)] or names[1],
				place = Vector3.new(buffer.readu16(message, at + 3) / 8 - 4096, buffer.readu16(message, at + 5) / 16 - 1024, buffer.readu16(message, at + 7) / 8 - 4096),
				look = buffer.readu8(message, at + 9) / 256 * 2 * math.pi,
				life = last // 8 / 31,
				state = CrowdWire.STATES[last % 8 + 1],
			})
		end
		return list
	end
	return { write = write, read = read }
end

return CrowdWire
