--!strict
-- @part world/random | chance that gives the same answer for the same seed | needs nothing
--
-- A world made twice from one seed is the same world, and moving one house must not change all the trees.
-- So there is not one long row of numbers but a tree of them: fork("house", 27, -12) always starts the same row.
--
--   local random = Random.new(7)
--   random:number(2, 5)      random:whole(1, 6)      random:pick({ "a", "b" })      random:chance(0.3)
--   local own = random:fork("house", 27, -12)
--
-- Not for secrets, not for prizes: whoever knows the seed knows every number.

local Random = {}
Random.__index = Random

export type Random = typeof(setmetatable({} :: { a: number, b: number }, Random))

local function mix(h: number, v: number): number
	h = bit32.bxor(h, v)
	-- two rounds of a multiply and shift, done in halves because a product of two 32 bit numbers does not fit
	local lo: number, hi: number = bit32.band(h, 0xffff), bit32.rshift(h, 16)
	h = bit32.band(lo * 0x2ca5 + bit32.lshift(bit32.band(hi * 0x2ca5 + lo * 0x9e37, 0xffff), 16), 0xffffffff)
	h = bit32.bxor(h, bit32.rshift(h, 13))
	lo, hi = bit32.band(h, 0xffff), bit32.rshift(h, 16)
	h = bit32.band(lo * 0x6b43 + bit32.lshift(bit32.band(hi * 0x6b43 + lo * 0x1d3f, 0xffff), 16), 0xffffffff)
	return bit32.bxor(h, bit32.rshift(h, 16))
end

local function digest(h: number, value: any): number
	if type(value) == "number" then
		return mix(mix(h, math.floor(value * 8 + 0.5) % 4294967296), 77)
	end
	for i = 1, #value do
		h = mix(h, string.byte(value, i))
	end
	return h
end

function Random.new(seed: number): Random
	local h = digest(0x5bd1e995, seed)
	return setmetatable({ a = h, b = mix(h, 0x1b873593) }, Random)
end

-- 0 <= number < 1, or between lo and hi
function Random.number(self: Random, lo: number?, hi: number?): number
	-- xoroshiro64, 32 bit words
	local a, b = self.a, self.b
	local sum = bit32.band(a + b * 5, 0xffffffff)
	b = bit32.bxor(a, b)
	self.a = bit32.bxor(bit32.lrotate(a, 26), b, bit32.lshift(b, 9))
	self.b = bit32.lrotate(b, 13)
	local v = bit32.band(mix(sum, 9), 0xffffffff) / 4294967296
	return if lo and hi then lo + (hi - lo) * v elseif lo then lo * v else v
end

function Random.whole(self: Random, lo: number, hi: number): number
	return lo + math.floor(self:number() * (hi - lo + 1))
end

function Random.pick<T>(self: Random, list: { T }): T
	return list[1 + math.floor(self:number() * #list)]
end

function Random.chance(self: Random, part: number): boolean
	return self:number() < part
end

-- 1 +- share: 0.1 gives something between 0.9 and 1.1
function Random.about(self: Random, share: number): number
	return 1 + (self:number() * 2 - 1) * share
end

function Random.shuffle<T>(self: Random, list: { T }): { T }
	local copy = table.clone(list)
	for i = #copy, 2, -1 do
		local k = 1 + math.floor(self:number() * i)
		copy[i], copy[k] = copy[k], copy[i]
	end
	return copy
end

-- An own row of numbers for one thing, found by its name and place. It depends on the numbers already taken from
-- this row, so keep one row from which only forks are taken (World does).
function Random.fork(self: Random, ...: any): Random
	local h = mix(self.a, 0x51ed270b)
	for _, value in { ... } do
		h = digest(h, value)
	end
	return setmetatable({ a = h, b = mix(h, 0x2545f491) }, Random)
end

return Random
