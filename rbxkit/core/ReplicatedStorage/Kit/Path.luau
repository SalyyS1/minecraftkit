--!strict
-- @part path | a way through the world: which place lies so many studs along it; server and devices compute the same | needs
-- For enemies of a tower defence, trains, parades, fish. No Roblox service is used.
--
--	local path = Path.new({ Vector3.new(0, 0, 0), Vector3.new(80, 0, 0), Vector3.new(80, 0, 60) }, 8)     -- corners rounded by 8 studs
--	local place, direction = path:at(35)                   -- 35 studs from the beginning
--	local along, beside = path:near(Vector3.new(40, 0, 5))  -- 40 studs along the way, 5 beside it: is a tower too near?
--	path.length
--
-- An enemy needs only three numbers: where on the way it was, when, and how fast. The rest is a multiplication, so a thousand
-- of them cost no traffic, and nobody stutters.
export type Path = {
	points: { Vector3 },
	length: number,
	at: (self: Path, distance: number) -> (Vector3, Vector3),
	near: (self: Path, place: Vector3) -> (number, number),
}

local Path = {}

local PIECES = 5 -- straight pieces a rounded corner is made of

-- Replaces every corner by a bow that begins `round` studs before it.
local function rounded(corners: { Vector3 }, round: number): { Vector3 }
	local points = { corners[1] }
	for index = 2, #corners - 1 do
		local before, corner, after = corners[index - 1], corners[index], corners[index + 1]
		local cut = math.min(round, (corner - before).Magnitude / 2, (after - corner).Magnitude / 2)
		local from, to = corner + (before - corner).Unit * cut, corner + (after - corner).Unit * cut
		for piece = 0, PIECES do
			local share = piece / PIECES
			table.insert(points, from:Lerp(corner, share):Lerp(corner:Lerp(to, share), share))
		end
	end
	table.insert(points, corners[#corners])
	return points
end

function Path.new(corners: { Vector3 }, round: number?): Path
	local list: { Vector3 } = {}
	for _, point in corners do
		if #list == 0 or (point - list[#list]).Magnitude > 0.05 then -- the same point twice has no direction
			table.insert(list, point)
		end
	end
	if #list < 2 then
		error("a way needs at least two different points", 2)
	end
	local points = if round and round > 0 then rounded(list, round) else list
	local sums = { 0 }
	for index = 2, #points do
		sums[index] = sums[index - 1] + (points[index] - points[index - 1]).Magnitude
	end
	local self = { points = points, length = sums[#sums] } :: Path

	-- Before the beginning and behind the end it stays at the end, so nobody flies on when a message is late.
	function self:at(distance)
		local at = math.clamp(distance, 0, self.length)
		local low, high = 1, #points
		while high - low > 1 do
			local middle = (low + high) // 2
			if sums[middle] <= at then
				low = middle
			else
				high = middle
			end
		end
		local way = points[high] - points[low]
		local long = math.max(1e-6, sums[high] - sums[low])
		return points[low] + way * ((at - sums[low]) / long), way / long
	end

	-- The nearest place of the way: how far along it lies and how far beside, seen from above.
	function self:near(place)
		local along, beside = 0, math.huge
		for index = 2, #points do
			local from, way = points[index - 1], points[index] - points[index - 1]
			local flat, to = way * Vector3.new(1, 0, 1), (place - from) * Vector3.new(1, 0, 1)
			local share = math.clamp(to:Dot(flat) / math.max(1e-6, flat:Dot(flat)), 0, 1)
			local far = (to - flat * share).Magnitude
			if far < beside then
				along, beside = sums[index - 1] + way.Magnitude * share, far
			end
		end
		return along, beside
	end
	return self
end

-- Reads the marks of a way out of a folder: parts with the attribute Order (1, 2, 3 ...). Only their places are used.
function Path.marks(marks: { Instance }): { Vector3 }
	local list: { { order: number, place: Vector3 } } = {}
	for _, mark in marks do
		if mark:IsA("BasePart") then
			table.insert(list, { order = tonumber(mark:GetAttribute("Order")) or 0, place = mark.CFrame.Position })
		end
	end
	table.sort(list, function(a: any, b: any)
		return a.order < b.order
	end)
	local places = {}
	for _, entry in list do
		table.insert(places, entry.place)
	end
	return places
end

return Path
