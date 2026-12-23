--!strict
-- @part placerules | may a heavy thing stand here, and if not, why: ground, water, slope, road, neighbours, closed places | needs path
-- Free places in the open world. For squares on the land of a player take PlotRules. Server and device ask the same rules:
-- the device draws the ground with them, the server decides.
--
--	local rules = {
--		ground = PlaceRules.look(workspace, function() return { ... } end),     -- what the look down does not see: figures, carried things
--		ways = { road }, beside = 6,                                             -- Path; studs from its middle that stay free
--		closed = { { x = 20, z = 12, reach = 14, say = "Not in front of the shelf" }, { x = -58, z = 44, wide = 22, deep = 26 } },
--		land = { x = 0, z = 0, wide = 200, deep = 200 }, water = 0,              -- edge of the world, height of the water
--		others = function() return { { who = tower, place = at, foot = 3 } } end,
--	}
--	local ok, why, at = PlaceRules.fits(rules, place, 3)          -- 3: half as wide as its foot; at: the same place on the ground
--	local ok, why, at = PlaceRules.near(rules, place, 3, 8)       -- the nearest good place within 8 studs
--	PlaceRules.say(rules, why)                                    -- "It would stand on the road."
--
-- why: ground, water, steep, edge, road, closed, full. A closed place may bring its own words, then they are the answer.
local Path = require("./Path")

export type Closed = { x: number, z: number, reach: number?, wide: number?, deep: number?, turn: number?, say: string? }
export type Other = { who: any, place: Vector3, foot: number }
export type Rules = {
	ground: (place: Vector3) -> (number?, string?), -- height of the ground under a place, and "water" when that is what lies there
	ways: { Path.Path }?,
	beside: number?,
	closed: { Closed }?,
	land: { x: number, z: number, wide: number, deep: number }?,
	water: number?,
	others: (() -> { Other })?,
	steep: number?, -- studs of height between two sides of the foot, per stud of its width; 0.5 when missing
	words: { [string]: string }?,
}

local PlaceRules = {}

local WORDS = {
	ground = "There is no ground here.", water = "It would sink.", steep = "It would slide down.", edge = "This is too far out.",
	road = "It would stand on the road.", closed = "Not here.", full = "Something stands here already.",
}

function PlaceRules.say(rules: Rules, why: string?): string
	local key = why or "closed"
	return (rules.words and rules.words[key]) or WORDS[key] or key
end

-- Looks down at the world from a little above a place. `except` names what does not count as ground.
function PlaceRules.look(world: any, except: () -> { Instance }): (place: Vector3) -> (number?, string?)
	local params = RaycastParams.new()
	params.FilterType = Enum.RaycastFilterType.Exclude
	return function(place)
		params.FilterDescendantsInstances = except()
		local hit = world:Raycast(place + Vector3.new(0, 6, 0), Vector3.new(0, -60, 0), params)
		if not hit then
			return nil, nil
		end
		return hit.Position.Y, if hit.Material == Enum.Material.Water then "water" else nil
	end
end

local function shut(spot: Closed, place: Vector3, foot: number): boolean
	local x, z = place.X - spot.x, place.Z - spot.z
	if spot.reach then
		return x * x + z * z < (spot.reach + foot) ^ 2
	end
	local a = math.rad(spot.turn or 0)
	local along, across = x * math.cos(a) - z * math.sin(a), x * math.sin(a) + z * math.cos(a)
	return math.abs(along) < (spot.wide or 0) / 2 + foot and math.abs(across) < (spot.deep or 0) / 2 + foot
end

-- The cheap questions first, the looks at the ground last. `except`: the thing that is being carried.
function PlaceRules.fits(rules: Rules, place: Vector3, foot: number, except: any?): (boolean, string?, Vector3?)
	if place ~= place or place.Magnitude > 1e5 then
		return false, "edge", nil
	end
	local land = rules.land
	if land and (math.abs(place.X - land.x) > land.wide / 2 - foot or math.abs(place.Z - land.z) > land.deep / 2 - foot) then
		return false, "edge", nil
	end
	for _, spot in rules.closed or {} do
		if shut(spot, place, foot) then
			return false, spot.say or "closed", nil
		end
	end
	for _, way in rules.ways or {} do
		local _, beside = way:near(place)
		if beside < (rules.beside or 6) + foot then
			return false, "road", nil
		end
	end
	for _, other in if rules.others then rules.others() else {} do
		if other.who ~= except and ((other.place - place) * Vector3.new(1, 0, 1)).Magnitude < other.foot + foot then
			return false, "full", nil
		end
	end
	local height, kind = rules.ground(place)
	if height == nil then
		return false, "ground", nil
	elseif kind == "water" or (rules.water and height < rules.water) then
		return false, "water", nil
	end
	local low: number, high: number = height, height
	for _, side in { Vector3.xAxis, -Vector3.xAxis, Vector3.zAxis, -Vector3.zAxis } do
		local at, what = rules.ground(Vector3.new(place.X, height, place.Z) + side * foot)
		if at == nil then
			return false, "ground", nil
		elseif what == "water" or (rules.water and at < rules.water) then
			return false, "water", nil
		end
		low, high = math.min(low, at), math.max(high, at)
	end
	if (high :: number) - (low :: number) > foot * 2 * (rules.steep or 0.5) then
		return false, "steep", nil
	end
	return true, nil, Vector3.new(place.X, height, place.Z)
end

-- First the place itself, then rings around it. `why` tells what is wrong with the place he wanted.
function PlaceRules.near(rules: Rules, place: Vector3, foot: number, within: number, except: any?): (boolean, string?, Vector3?)
	local ok, why, at = PlaceRules.fits(rules, place, foot, except)
	if ok then
		return true, nil, at
	end
	for far = 1, math.floor(within) do
		local steps = math.max(6, far * 3)
		for step = 0, steps - 1 do
			local a = step / steps * 2 * math.pi
			local good, _, there = PlaceRules.fits(rules, place + Vector3.new(math.sin(a) * far, 0, math.cos(a) * far), foot, except)
			if good then
				return true, why, there
			end
		end
	end
	return false, why, nil
end

return PlaceRules
