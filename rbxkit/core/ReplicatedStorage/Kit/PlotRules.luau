--!strict
-- @part plotrules | may this thing stand here: a grid on the land of a player, the same rules on both sides | needs
-- The device uses it for the green or red shadow, the server decides with it. No Roblox service is used.
--
--	THINGS = { wall = { cells = { 1, 1 } }, bed = { cells = { 2, 3 }, most = 1 } }       -- Shared/Content: size in squares
--	land = { ["a7"] = { id = "wall", x = 3, z = 2, turn = 0 } }                            -- part of the save
--	local ok, say = PlotRules.fits(THINGS, land, { 20, 20 }, { id = "bed", x = 5, z = 5, turn = 1 }, 200)
--	PlotRules.frame(floor.CFrame, floor.Size, 4, spot, cells)      -- where the thing stands, on top of the floor
--	local x, z = PlotRules.square(floor.CFrame, floor.Size, 4, mouse.Position, cells, turn)
--
-- Places are counted in squares from a corner of the land, never as places of the world: next time the player gets another
-- plot, perhaps a turned one, and everything stands as he left it. `turn` counts quarter turns, 0 to 3.
export type Thing = { cells: { number }, most: number?, [string]: any }
export type Spot = { id: string, x: number, z: number, turn: number }
export type Land = { [string]: Spot }

local PlotRules = {}

-- Squares a thing covers, turned or not.
function PlotRules.cells(thing: any, turn: number): (number, number)
	local wide, deep = thing.cells[1], thing.cells[2]
	if turn % 2 == 1 then
		return deep, wide
	end
	return wide, deep
end

-- `size`: squares of the land. `except`: the key of the thing that is just being moved.
function PlotRules.fits(things: any, land: Land, size: { number }, spot: Spot, most: number, except: string?): (boolean, string?)
	local thing: Thing? = things[spot.id]
	if not thing then
		return false, "This does not exist."
	elseif spot.x % 1 ~= 0 or spot.z % 1 ~= 0 or spot.turn % 1 ~= 0 or spot.turn < 0 or spot.turn > 3 then
		return false, "That is no place."
	end
	local wide, deep = PlotRules.cells(thing, spot.turn)
	if spot.x < 1 or spot.z < 1 or spot.x + wide - 1 > size[1] or spot.z + deep - 1 > size[2] then
		return false, "This is outside your land."
	end
	local all, same = 0, 0
	for key, other in land do
		if key ~= except then
			all += 1
			same += if other.id == spot.id then 1 else 0
			local kind = things[other.id]
			if kind then -- a thing of another version of the game takes no place, but it is kept
				local w, d = PlotRules.cells(kind, other.turn)
				if spot.x < other.x + w and other.x < spot.x + wide and spot.z < other.z + d and other.z < spot.z + deep then
					return false, "Something stands here already."
				end
			end
		end
	end
	if all >= most then
		return false, `Your land is full: {most} things.`
	elseif thing.most and same >= thing.most then
		return false, `You can have {thing.most} of these.`
	end
	return true, nil
end

function PlotRules.frame(floor: CFrame, size: Vector3, grid: number, spot: Spot, thing: any): CFrame
	local wide, deep = PlotRules.cells(thing, spot.turn)
	local x = -size.X / 2 + (spot.x - 1 + wide / 2) * grid
	local z = -size.Z / 2 + (spot.z - 1 + deep / 2) * grid
	return floor * CFrame.new(x, size.Y / 2, z) * CFrame.Angles(0, -spot.turn * math.pi / 2, 0)
end

-- The square for a point of the world, so that the middle of the thing lies under it.
function PlotRules.square(floor: CFrame, size: Vector3, grid: number, place: Vector3, thing: any, turn: number): (number, number)
	local at = floor:PointToObjectSpace(place)
	local wide, deep = PlotRules.cells(thing, turn)
	return math.floor((at.X + size.X / 2) / grid - wide / 2 + 0.5) + 1, math.floor((at.Z + size.Z / 2) / grid - deep / 2 + 0.5) + 1
end

return PlotRules
