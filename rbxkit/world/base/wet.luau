--!strict
-- @part world/wet | ground after rain: half transparent stones, and below them the shine of the street | needs world/pen, world/shape
--
--   w:wet({ x = 0, z = -30, w = 26, d = 150 })        -- a rectangle of wet ground; several may lie side by side, never over each other
--
-- Nothing mirrors here, so it looks wet on every phone: under the stones lie soft streaks in the colours of the shops and signs beside
-- them (a piece tells its shine with pen:shine). The stones let more or less of them through; that reads as puddles and dry spots.
-- No other ground may lie under a wet rectangle: it has its own dark bed.

local roblox: any = require("@lune/roblox")
local Pen = require("./pen") :: any
local Shape = require("./shape")
local Instance, CFrame = roblox.Instance :: any, roblox.CFrame :: any

local Wet = {}
local MOST = 80

function Wet.make(w: any, o: any)
	local x, z, y, wide, deep, turn = o.x or 0, o.z or 0, o.y or 0, o.w or 26, o.d or 60, o.turn or 0
	local model = Instance.new("Model")
	model.Name = o.name or "Wet ground"
	local pen = Pen.new(model, CFrame.new(x, y, z) * CFrame.Angles(0, math.rad(turn), 0), w.style, w.row:fork("wet", x, z, wide))
	local random = pen.random
	local tile = o.tile or 9
	local nx, nz = math.max(1, math.floor(wide / tile + 0.5)), math.max(1, math.floor(deep / (tile * 1.4) + 0.5))
	local tx, tz = wide / nx, deep / nz
	for i = 1, nx do
		for k = 1, nz do
			-- puddles are larger than one plate: neighbours have about the same share of water
			local px, pz = -wide / 2 + (i - 0.5) * tx, -deep / 2 + (k - 0.5) * tz
			local water = math.clamp(0.36 + Shape.noise(x + px, z + pz, 27, 3) * 0.8 + random:number(-0.06, 0.06), 0.12, 0.66)
			pen:box(tx - 0.12, 0.5, tz - 0.12, px, -0.5, pz, o.look or "wet", { Transparency = water, Reflectance = water * 0.25, CastShadow = false, name = "Wet stone" })
		end
	end
	pen:box(wide + 0.4, 1, deep + 0.4, 0, -2.2, 0, "wet--", { CastShadow = false, name = "Bed" })
	model.Parent = w.folders.Ground
	w.wets = w.wets or {}
	table.insert(w.wets, { x = x, z = z, y = y, hw = wide / 2, hd = deep / 2, turn = turn })
	table.insert(w.decks, { x = x, z = z, y = y, hw = wide / 2, hd = deep / 2, turn = turn, far = (wide / 2) ^ 2 + (deep / 2) ^ 2 + 1, model = model, wet = true })
end

-- Lays the shine of the street under the stones: for every lamp, sign and open shop that told it with pen:shine a soft streak that runs
-- from its foot over the ground, in six layers, each narrower and longer than the one before. Runs once, when everything stands.
function Wet.shine(w: any)
	if not w.wets or w.shone then
		return
	end
	w.shone = true
	local model = Instance.new("Model")
	model.Name = "Shine"
	local pen = Pen.new(model, CFrame.new(0, 0, 0), w.style, w.row:fork("shine", #w.wets, 0))
	local random = pen.random
	local count = 0
	for _, one in w.shines or {} do
		local p = one.frame.Position
		for _, wet in w.wets do
			local high = p.Y - wet.y
			if high < 0 or high > 34 or count > MOST or Shape.toRect(p.X, p.Z, wet.x, wet.z, wet.hw, wet.hd, wet.turn) > 7 then
				continue
			end
			local _, turn = one.frame:ToOrientation()
			local at = pen:at(p.X, wet.y, p.Z, math.deg(turn))
			local far = one.reach
			local look = table.clone(pen:look(one.look)) -- darker than the lamp itself: it is only its shine
			look.Color = Pen.shade(look.Color, 0.56)
			for layer = 1, 6 do
				local long = far * (0.22 + 0.13 * layer)
				local wide = one.w * (1.08 - 0.13 * layer) + 0.3
				local middle = if one.both then 0 else long / 2 - 0.4
				local sx, sz = at:at(0, 0, middle):point(0, 0, 0), select(3, at:at(0, 0, middle):point(0, 0, 0))
				-- a streak ends where the wet ground ends
				if Shape.toRect(sx, sz, wet.x, wet.z, wet.hw, wet.hd, wet.turn) < -0.5 then
					at:bar(wide, 0.05, if one.both then long * 1.6 else long, random:number(-0.2, 0.2), -0.56 - layer * 0.045 - (count % 7) * 0.006, middle, look, { pass = true, CastShadow = false, Transparency = one.clear or 0.95, name = "Shine" })
				end
			end
			count += 1
			break
		end
	end
	model.Parent = w.folders.Ground
end

return Wet
