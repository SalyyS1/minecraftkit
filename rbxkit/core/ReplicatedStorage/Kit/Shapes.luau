--!strict
-- @part shapes | ring, cone, line and nearest one: who stands inside; the same numbers draw the mark on the ground | needs
-- No Roblox service is used. A shape is the block "shape" of an ability card.
--
--	{ kind = "ring", reach = 9 }                     { kind = "cone", reach = 14, angle = 120 }        -- angle: the whole opening
--	{ kind = "line", reach = 45, width = 6 }         { kind = "target", reach = 8 }                    -- the nearest one only
--
--	Shapes.inside(shape, frame, place, 0.5)          -- frame: where he stands and looks (-Z); 0.5 studs forgiven at the edge
--	Shapes.choose(shape, frame, list, placeOf, 0.5)  -- those of a list who are inside, the nearest first
--	Shapes.outline(shape)                            -- corners around the shape, x to the right, z to the back
--
-- Seen from above: a step up or down does not matter, a floor does. `high` is how far above and below it reaches, 8 when missing.
export type Shape = { kind: string, reach: number, angle: number?, width: number?, high: number?, [string]: any }

local Shapes = {}
local HIGH = 8

function Shapes.known(shape: Shape): boolean
	local kind = shape.kind
	return shape.reach > 0 and (kind == "ring" or (kind == "cone" and (shape.angle or 0) > 0) or (kind == "line" and (shape.width or 0) > 0) or kind == "target")
end

-- Only the direction counts, not whether he leans or looks at the sky.
function Shapes.level(frame: CFrame): CFrame
	local look = frame.LookVector * Vector3.new(1, 0, 1)
	if look.Magnitude < 1e-4 then
		look = Vector3.new(0, 0, -1)
	end
	return CFrame.lookAlong(frame.Position, look.Unit)
end

function Shapes.inside(shape: Shape, frame: CFrame, place: Vector3, room: number?): boolean
	local at = Shapes.level(frame):PointToObjectSpace(place)
	local free = room or 0
	local far = math.sqrt(at.X * at.X + at.Z * at.Z)
	if not (math.abs(at.Y) <= (shape.high or HIGH) and far <= shape.reach + free) then -- a place that is no number is never inside
		return false
	elseif shape.kind == "line" then
		return -at.Z >= -free and -at.Z <= shape.reach + free and math.abs(at.X) <= (shape.width or 0) / 2 + free
	elseif shape.angle and shape.angle < 360 then
		if far <= free + 0.5 then
			return true -- he stands on his feet
		end
		-- the tolerance is a way beside the edge, so it is a wide angle close by and a narrow one far away
		local turned, more = math.atan2(math.abs(at.X), -at.Z), math.asin(math.min(1, free / far))
		return turned <= math.rad(shape.angle / 2) + more
	end
	return true
end

function Shapes.choose(shape: Shape, frame: CFrame, list: { any }, placeOf: (any) -> Vector3, room: number?): { any }
	local found = {}
	for _, one in list do
		local place = placeOf(one)
		if Shapes.inside(shape, frame, place, room) then
			table.insert(found, { one = one, far = (place - frame.Position).Magnitude })
		end
	end
	table.sort(found, function(a: any, b: any)
		return a.far < b.far
	end)
	local chosen = {}
	for index = 1, if shape.kind == "target" then math.min(1, #found) else #found do
		chosen[index] = found[index].one
	end
	return chosen
end

-- How far somebody in the middle of it has to walk until he is out: the sum for a fair sign needs it.
function Shapes.way(shape: Shape): number
	return if shape.kind == "line" then shape.width or 0 elseif shape.kind == "target" then 0 else shape.reach
end

-- `share` 0.5 gives the half of it, for a mark that fills up until the blow lands.
function Shapes.outline(shape: Shape, share: number?): { Vector3 }
	local part = share or 1
	local far, corners = shape.reach * part, {}
	if shape.kind == "line" then
		local half = (shape.width or 0) / 2
		return { Vector3.new(-half, 0, 0), Vector3.new(-half, 0, -far), Vector3.new(half, 0, -far), Vector3.new(half, 0, 0) }
	end
	local open = math.min(360, shape.angle or 360)
	local steps = math.max(3, math.ceil(open / 15))
	if open < 360 then
		table.insert(corners, Vector3.zero)
	end
	for step = 0, if open < 360 then steps else steps - 1 do
		local a = math.rad(-open / 2 + open * step / steps)
		table.insert(corners, Vector3.new(math.sin(a) * far, 0, -math.cos(a) * far))
	end
	return corners
end

return Shapes
