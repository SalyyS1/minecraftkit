--!strict
-- @part sums | small sums for everything that moves: curves, easing, springs, noise, ways through points, numbers as text | needs
-- Pure calculations without any Roblox service, so tests can run them anywhere.
--
--	Sums.curve({ { 0, 1 }, { 0.5, 3 }, { 1, 0 } }, 0.25)      -- 2: a value over a life, as in the lists of effects and motions
--	Sums.ease("backOut", 0.4)                                  -- arriving things: quintOut, leaving: quadIn, rewards: backOut
--	Sums.short(1250000)                                        -- "1.25M"
--	Sums.along(points, 12)                                     -- place and direction after 12 studs of a way; the server may use it too
--	Sums.spring(value, speed, goal, 380, 0.6, dt)              -- new value and speed; exact, also when a frame takes long
local Sums = {}

export type Curve = number | { { number } }

function Sums.lerp(a: number, b: number, t: number): number
	return a + (b - a) * t
end

-- [[time, value], [time, value, spread]]: straight lines between the points. spin from -1 to 1 moves inside the spread.
function Sums.curve(value: any, t: number, spin: number?): number
	if type(value) ~= "table" then
		return value or 0
	end
	local s = spin or 0
	local before = value[1]
	if t <= before[1] then
		return before[2] + (before[3] or 0) * s
	end
	for i = 2, #value do
		local point = value[i]
		if t <= point[1] then
			local k = if point[1] == before[1] then 1 else (t - before[1]) / (point[1] - before[1])
			return before[2] + (point[2] - before[2]) * k + ((before[3] or 0) + ((point[3] or 0) - (before[3] or 0)) * k) * s
		end
		before = point
	end
	return before[2] + (before[3] or 0) * s
end

-- The part of a curve between two times, stretched to 0 .. 1 again.
function Sums.cut(value: any, from: number, to: number): any
	if type(value) ~= "table" then
		return value
	end
	local list = { { 0, Sums.curve(value, from) } }
	for _, point in value do
		if point[1] > from and point[1] < to then
			table.insert(list, { (point[1] - from) / (to - from), point[2] })
		end
	end
	table.insert(list, { 1, Sums.curve(value, to) })
	return list
end

local EASE: { [string]: (t: number) -> number } = {
	linear = function(t) return t end,
	quadIn = function(t) return t * t end,
	quadOut = function(t) return 1 - (1 - t) * (1 - t) end,
	quadInOut = function(t) return if t < 0.5 then 2 * t * t else 1 - 2 * (1 - t) * (1 - t) end,
	cubicOut = function(t) return 1 - (1 - t) ^ 3 end,
	quintOut = function(t) return 1 - (1 - t) ^ 5 end,
	backOut = function(t) return 1 + 2.70158 * (t - 1) ^ 3 + 1.70158 * (t - 1) ^ 2 end,
	sineInOut = function(t) return 0.5 - 0.5 * math.cos(math.pi * t) end,
	-- 0 to 1 and back to 0: a jump of a counter, a nod
	bump = function(t) return if t < 0.5 then 1 - (1 - 2 * t) ^ 2 else (2 - 2 * t) ^ 2 * (1 + 2 * (2 * t - 1)) end,
}

function Sums.ease(name: string, t: number): number
	local how = EASE[name]
	if not how then
		error(`There is no easing "{name}"`, 2)
	end
	return how(math.clamp(t, 0, 1))
end

-- A spring in one exact step. stiffness 380 and damping 0.6 is the camera kick of a hit: over after about 0.3 s.
function Sums.spring(value: number, speed: number, goal: number, stiffness: number, damping: number, dt: number): (number, number)
	local w = math.sqrt(stiffness)
	local x = value - goal
	if damping < 0.9999 then
		local d = damping * w
		local wd = w * math.sqrt(1 - damping * damping)
		local fade, c, s = math.exp(-d * dt), math.cos(wd * dt), math.sin(wd * dt)
		local b = (speed + d * x) / wd
		return goal + fade * (x * c + b * s), fade * (speed * c - (x * wd + b * d) * s)
	end
	local fade, b = math.exp(-w * dt), speed + w * x
	return goal + fade * (x + b * dt), fade * (speed - w * b * dt)
end

-- Follows a goal: the share of the way that is done after dt seconds. speed 8 = most of it in a quarter of a second.
function Sums.follow(speed: number, dt: number): number
	return 1 - math.exp(-speed * dt)
end

-- Smooth chance between -1 and 1 that wanders with t. Another lane gives another curve.
function Sums.wander(t: number, lane: number): number
	local function point(i: number): number
		local v = math.sin(i * 127.1 + lane * 311.7) * 43758.5453
		return (v - math.floor(v)) * 2 - 1
	end
	local i = math.floor(t)
	local k = t - i
	k = k * k * (3 - 2 * k)
	return Sums.lerp(point(i), point(i + 1), k)
end

-- A soft way through all points (centripetal Catmull-Rom). points are Vector3 or numbers, t runs from 0 to 1 over the whole way.
function Sums.way(points: { any }, t: number): any
	local n = #points
	if n == 1 then
		return points[1]
	end
	local at = math.clamp(t, 0, 1) * (n - 1)
	local i = math.min(math.floor(at), n - 2)
	local k = at - i
	local b, c = points[i + 1], points[i + 2]
	local a, d = points[i] or b + (b - c), points[i + 3] or c + (c - b)
	return b + (c - a) * (0.5 * k) + (a * 2 - b * 5 + c * 4 - d) * (0.5 * k * k) + (b * 3 - a - c * 3 + d) * (0.5 * k * k * k)
end

-- Straight ways along points, for enemies, trains and guards: the whole length, and place and direction after `far` studs.
-- The server and every device calculate with these, so all see the same place without a message.
function Sums.length(points: { Vector3 }): number
	local sum = 0
	for i = 2, #points do
		sum += (points[i] - points[i - 1]).Magnitude
	end
	return sum
end

function Sums.along(points: { Vector3 }, far: number): (Vector3, Vector3)
	local rest = math.max(far, 0)
	for i = 2, #points do
		local step = points[i] - points[i - 1]
		local long = step.Magnitude
		if rest <= long or i == #points then
			return points[i - 1] + step * math.clamp(rest / math.max(long, 1e-4), 0, 1), if long > 1e-4 then step.Unit else -Vector3.zAxis
		end
		rest -= long
	end
	return points[#points], -Vector3.zAxis
end

local LETTERS = { "", "K", "M", "B", "T", "Qa", "Qi", "Sx", "Sp", "Oc", "No" }
-- 999, 1.25K, 12.5K, 125K, 1.25M ... : at most three digits that count, never rounded up to a price one cannot pay.
function Sums.short(value: number): string
	local size = math.abs(value)
	if size < 1000 then
		return tostring(math.floor(value + 1e-9))
	end
	local step = math.min(math.floor(math.log(size, 1000) + 1e-9), #LETTERS - 1)
	local part = size / 1000 ^ step
	local digits = if part >= 100 then 0 elseif part >= 10 then 1 else 2
	local text = string.format(`%.{digits}f`, math.floor(part * 10 ^ digits + 1e-9) / 10 ^ digits)
	if digits > 0 then
		text = (string.gsub(string.gsub(text, "0+$", ""), "%.$", ""))
	end
	return `{if value < 0 then "-" else ""}{text}{LETTERS[step + 1]}`
end

-- 12,345: whole numbers with marks.
function Sums.full(value: number): string
	local text = string.format("%d", math.floor(math.abs(value) + 1e-9))
	text = string.gsub(string.reverse(text), "(%d%d%d)", "%1,")
	text = string.gsub(string.reverse(text), "^,", "")
	return (if value < 0 then "-" else "") .. text
end

return table.freeze(Sums)
