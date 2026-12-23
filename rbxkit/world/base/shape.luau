--!strict
-- @part world/shape | sums for ground and plans: soft steps, distance to a way, soft curves, rectangles | needs nothing
--
-- Pure numbers, no Roblox inside, so all of it can be tested alone.
--
--   Shape.smooth(10, 20, x)                 -- 0 below 10, 1 above 20, soft between
--   local d, along = way:distance(x, z)     -- studs to the middle of a way, and how far along it
--   Shape.curve({ {0,0}, {40,10}, {80,0} }) -- the same points with round corners

local Shape = {}

export type Point = { number }
export type Way = { points: { Point }, long: number, distance: (self: Way, x: number, z: number) -> (number, number), at: (self: Way, along: number) -> (number, number, number) }

local sqrt, min, max, floor, clamp = math.sqrt, math.min, math.max, math.floor, math.clamp

function Shape.smooth(a: number, b: number, v: number): number
	if a == b then
		return if v < a then 0 else 1
	end
	local t = clamp((v - a) / (b - a), 0, 1)
	return t * t * (3 - 2 * t)
end

function Shape.mix(a: number, b: number, t: number): number
	return a + (b - a) * t
end

-- Noise around 0 (about -0.5 to 0.5) with features `wide` studs across. `seed` moves it far away.
-- Never whole numbers: noise at whole places is always 0.
function Shape.noise(x: number, z: number, wide: number, seed: number?): number
	local s = (seed or 0) * 17.137 + 0.391
	return math.noise(x / wide + s, z / wide - s * 1.7, s * 0.613)
end

-- Three layers of noise: big, middle, small. About -0.6 to 0.6.
function Shape.rough(x: number, z: number, wide: number, seed: number?): number
	local s = seed or 0
	return Shape.noise(x, z, wide, s) + 0.45 * Shape.noise(x, z, wide * 0.43, s + 3) + 0.2 * Shape.noise(x, z, wide * 0.19, s + 7)
end

-- Round corners through the same points (Catmull-Rom), about one point every `step` studs.
function Shape.curve(points: { Point }, step: number?): { Point }
	local n, every = #points, step or 6
	if n < 3 then
		return points
	end
	local out = {}
	for i = 1, n - 1 do
		local a, b, c, d = points[max(i - 1, 1)], points[i], points[i + 1], points[min(i + 2, n)]
		local long = sqrt((c[1] - b[1]) ^ 2 + (c[2] - b[2]) ^ 2)
		local parts = max(1, floor(long / every + 0.5))
		for k = 0, parts - 1 do
			local t = k / parts
			local t2, t3 = t * t, t * t * t
			local p = {}
			for j = 1, 2 do
				p[j] = 0.5 * (2 * b[j] + (c[j] - a[j]) * t + (2 * a[j] - 5 * b[j] + 4 * c[j] - d[j]) * t2 + (3 * b[j] - a[j] - 3 * c[j] + d[j]) * t3)
			end
			table.insert(out, p)
		end
	end
	table.insert(out, { points[n][1], points[n][2] })
	return out
end

-- A way one can ask: how far am I from you, where along you, and where are you after 30 studs?
function Shape.way(points: { Point }): Way
	local starts, long = { 0 }, 0
	for i = 2, #points do
		long += sqrt((points[i][1] - points[i - 1][1]) ^ 2 + (points[i][2] - points[i - 1][2]) ^ 2)
		starts[i] = long
	end
	local way = { points = points, long = long }
	function way.distance(_self: any, x: number, z: number): (number, number)
		local best, along = math.huge, 0
		for i = 1, #points - 1 do
			local a, b = points[i], points[i + 1]
			local dx, dz = b[1] - a[1], b[2] - a[2]
			local l2 = dx * dx + dz * dz
			local t = if l2 > 0 then clamp(((x - a[1]) * dx + (z - a[2]) * dz) / l2, 0, 1) else 0
			local ex, ez = x - a[1] - dx * t, z - a[2] - dz * t
			local d = ex * ex + ez * ez
			if d < best then
				best, along = d, starts[i] + sqrt(l2) * t
			end
		end
		return sqrt(best), along
	end
	-- x, z and the direction (degrees, 0 looks to +z like every piece) after `along` studs
	function way.at(_self: any, along: number): (number, number, number)
		local s = clamp(along, 0, long)
		for i = 1, #points - 1 do
			if s <= starts[i + 1] or i == #points - 1 then
				local a, b = points[i], points[i + 1]
				local l = starts[i + 1] - starts[i]
				local t = if l > 0 then (s - starts[i]) / l else 0
				return a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t, math.deg(math.atan2(b[1] - a[1], b[2] - a[2]))
			end
		end
		return points[1][1], points[1][2], 0
	end
	return way :: any
end

-- The turn (degrees) with which a piece at x, z looks at the point tx, tz.
function Shape.facing(x: number, z: number, tx: number, tz: number): number
	return math.deg(math.atan2(tx - x, tz - z))
end

-- Studs from a point to a turned rectangle; negative inside. half sizes hw (along x) and hd (along z).
function Shape.toRect(px: number, pz: number, x: number, z: number, hw: number, hd: number, turn: number?): number
	local dx, dz = px - x, pz - z
	if turn and turn ~= 0 then
		local a = math.rad(turn)
		local c, s = math.cos(a), math.sin(a)
		dx, dz = dx * c - dz * s, dx * s + dz * c
	end
	local ex, ez = math.abs(dx) - hw, math.abs(dz) - hd
	if ex <= 0 and ez <= 0 then
		return max(ex, ez)
	end
	return sqrt(max(ex, 0) ^ 2 + max(ez, 0) ^ 2)
end

return Shape
