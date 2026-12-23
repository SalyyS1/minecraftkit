--!strict
-- @part marks | the mark on the ground before a blow: cone, line or ring at its true edge, filling up until it lands | needs clock, shapes
--
--	local mark = Marks.show(card.shape, function() return enemy:GetPivot() end, 1.2)      -- full after 1.2 s, then it goes
--	mark.stop()                                                                            -- the blow was broken off
--
-- For a ring the effect "danger-zone" is prettier; Client/Abilities takes it by itself. The corners come from Shapes, the same rule
-- with which the server decides who is hit. The colour is red when missing; choose another one where red already means something.
local Workspace = game:GetService("Workspace")
local Clock = require("./Clock")
local Shapes = require("../Shapes")

export type Mark = { stop: () -> () }

local Marks = {}
local HIGH, THICK, OVER = 0.1, 0.4, 0.12 -- studs of the strips, and how high above the ground
local free: { Part } = {}
local folder: Folder?

local function strip(): Part
	local old = table.remove(free)
	if old then
		return old
	end
	if not folder then
		local made = Instance.new("Folder")
		made.Name = "Marks"
		made.Parent = Workspace
		folder = made
	end
	local part = Instance.new("Part")
	part.Name, part.Anchored, part.CanCollide, part.CanTouch, part.CanQuery, part.CastShadow = "Mark", true, false, false, false, false
	part.Material = Enum.Material.SmoothPlastic
	part.Parent = folder
	return part
end

local function draw(parts: { Part }, frame: CFrame, corners: { Vector3 }, thick: number)
	for index, from in corners do
		local to = corners[index % #corners + 1]
		local a, b = frame * from, frame * to
		local long = (b - a).Magnitude
		local part = parts[index]
		part.Size = Vector3.new(thick, HIGH, math.max(0.05, long + thick * 0.6))
		if long > 0.01 then
			part.CFrame = CFrame.lookAt((a + b) / 2, b)
		end
	end
end

-- `where` gives place and look of the one who strikes; the mark lies `low` studs below it (3 for a body, 0 for a foot).
function Marks.show(shape: Shapes.Shape, where: () -> CFrame?, seconds: number, options: { colour: Color3?, low: number? }?): Mark
	local o: { colour: Color3?, low: number? } = options or {}
	local colour, low = o.colour or Color3.fromHex("FF4A34"), o.low or 0
	local corners = Shapes.outline(shape)
	local edge, inner = {}, {}
	for index in corners do
		edge[index], inner[index] = strip(), strip()
		edge[index].Color, inner[index].Color = colour, colour
		edge[index].Transparency, inner[index].Transparency = 0.05, 0.45
	end
	local began, over = Clock.now, false
	local leave: () -> ()
	local function stop()
		if over then
			return
		end
		over = true
		leave()
		for _, list in { edge, inner } do
			for _, part in list do
				part.Transparency = 1
				if #free < 120 then
					table.insert(free, part)
				else
					part:Destroy()
				end
			end
		end
	end
	local function step(_dt: number, now: number)
		local at = where()
		local share = (now - began) / math.max(seconds, 0.01)
		if not at or share >= 1 then
			stop()
			return
		end
		local frame = Shapes.level(at) * CFrame.new(0, OVER - low, 0)
		draw(edge, frame, corners, THICK)
		draw(inner, frame, Shapes.outline(shape, math.max(0.04, share)), THICK * 0.7)
	end
	leave = Clock.each(step, 20)
	step(0, began)
	return { stop = stop }
end

return Marks
