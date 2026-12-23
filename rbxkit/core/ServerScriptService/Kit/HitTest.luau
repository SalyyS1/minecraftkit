--!strict
-- @part hittest | does a line hit a box, and which one first: exact, also for turned boxes, safe against broken directions | needs
-- No Roblox service is used. Combat asks it for every blow and every shot.
--
--	local at = HitTest.box(origin, direction, 300, frame, size)        -- studs to the box, nil when it is missed
--	local hit = HitTest.first(origin, direction, 300, {
--		{ who = ben, frame = head, size = Vector3.new(1.2, 1.2, 1.2), head = true },
--		{ who = ben, frame = body, size = Vector3.new(3, 4, 2), room = 0.5 },      -- room: studs of tolerance, never for a head
--	})                                                                   -- { at = 41.2, box = the nearest of them }
--	HitTest.inside(place, frame, size)                                   -- is a point inside a box
--
-- The nearest box counts, never "the head first". And a direction without length makes every comparison false: in a well
-- known script that meant "hit at distance 0", a head shot on anybody from anywhere. Here it is refused before anything else.
export type Box = { who: any, frame: CFrame, size: Vector3, room: number?, head: boolean? }
export type Hit = { at: number, box: Box }

local HitTest = {}

function HitTest.good(direction: Vector3): boolean
	local length = direction.Magnitude
	return length == length and math.abs(length - 1) < 0.01
end

-- One pair of walls of the box: how the stretch of the line that lies between them gets shorter.
local function between(from: number, along: number, half: number, near: number, far: number): (number, number)
	if math.abs(along) < 1e-9 then
		return near, if math.abs(from) > half then -1 else far
	end
	local a, b = (-half - from) / along, (half - from) / along
	return math.max(near, math.min(a, b)), math.min(far, math.max(a, b))
end

function HitTest.box(origin: Vector3, direction: Vector3, reach: number, frame: CFrame, size: Vector3): number?
	if not HitTest.good(direction) then
		return nil
	end
	local from, along = frame:PointToObjectSpace(origin), frame:VectorToObjectSpace(direction)
	local near, far = between(from.X, along.X, size.X / 2, 0, reach)
	near, far = between(from.Y, along.Y, size.Y / 2, near, far)
	near, far = between(from.Z, along.Z, size.Z / 2, near, far)
	return if near <= far then near else nil
end

function HitTest.first(origin: Vector3, direction: Vector3, reach: number, boxes: { Box }): Hit?
	if not HitTest.good(direction) then
		return nil
	end
	local best: Hit? = nil
	for _, box in boxes do
		local to = box.frame.Position - origin
		local along = to:Dot(direction)
		local size = if box.room then box.size + Vector3.one * box.room * 2 else box.size
		local round = size.Magnitude / 2
		-- most boxes are far beside the line; this is much cheaper than the exact question
		if along > -round and along < reach + round and to.Magnitude ^ 2 - along ^ 2 <= round * round then
			-- only what lies in front of the best one so far
			local at = HitTest.box(origin, direction, if best then best.at else reach, box.frame, size)
			if at then
				best = { at = at, box = box }
			end
		end
	end
	return best
end

function HitTest.inside(place: Vector3, frame: CFrame, size: Vector3): boolean
	local at = frame:PointToObjectSpace(place)
	return math.abs(at.X) <= size.X / 2 and math.abs(at.Y) <= size.Y / 2 and math.abs(at.Z) <= size.Z / 2
end

return HitTest
