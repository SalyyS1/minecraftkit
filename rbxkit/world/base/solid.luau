--!strict
-- @part world/solid | shapes reckoned from points: a triangle, a slanted face, round towers and cones, a bent beam, a tiled roof that sags | needs world/pen
--
-- A part is a box or a wedge. Two wedges make any triangle, and from those come sagging roofs, cones and hills without a mesh.
-- Every function takes a pen that stands in the right place.
--
--   Solid.tri(pen, { 0, 0, 0 }, { 4, 0, 0 }, { 2, 3, 0 }, "cloth", 0.2)
--   Solid.drum(pen, 6, 24, 0, 0, 0, "stone", 8)                                   -- radius, height, x, y of the underside, z, look, corners
--   Solid.lathe(pen, { { 9, 0 }, { 4.6, 6 }, { 0, 16 } }, 8, { "roof-", "roof" })  -- rings { radius, y }
--   Solid.tiles(pen, 24, 28, { rise = 15, sag = 1.3 })                             -- on top of walls of 24 x 28; far = true is the cheap one

local roblox: any = require("@lune/roblox")
local CFrame, Vector3 = roblox.CFrame :: any, roblox.Vector3 :: any

local Solid = {}

local rad, sin, cos, pi, abs, min, max, floor = math.rad, math.sin, math.cos, math.pi, math.abs, math.min, math.max, math.floor

local function with(extra: any?, more: any): any
	local all = if extra then table.clone(extra) else {}
	for key, value in more do
		all[key] = value
	end
	return all
end

-- One triangle from three points { x, y, z } of the pen, as two wedges. Seen from the side where a, b, c turn right the points lie on
-- its middle. extra.grow makes it a hair larger, so that no line of light shows between two.
function Solid.tri(pen: any, p: { number }, q: { number }, s: { number }, look: any, thick: number?, extra: any?)
	local f, k = pen.frame, pen.k
	local a, b, c = f * Vector3.new(p[1] * k, p[2] * k, p[3] * k), f * Vector3.new(q[1] * k, q[2] * k, q[3] * k), f * Vector3.new(s[1] * k, s[2] * k, s[3] * k)
	local ab, ac, bc = b - a, c - a, c - b
	local abd, acd, bcd = ab:Dot(ab), ac:Dot(ac), bc:Dot(bc)
	if abd > acd and abd > bcd then
		c, a = a, c
	elseif acd > bcd and acd > abd then
		a, b = b, a
	end
	ab, ac, bc = b - a, c - a, c - b
	local right = ac:Cross(ab)
	if right.Magnitude < 1e-3 then
		return
	end
	local grow = if extra and extra.grow then extra.grow * k else 0
	right = right.Unit
	local up, back = bc:Cross(right).Unit, bc.Unit
	local high = abs(ab:Dot(up))
	local t = (thick or 0.15) * k
	local w0, w1 = abs(ab:Dot(back)), abs(ac:Dot(back))
	if w0 > 0.03 then
		pen:place("WedgePart", t, high + grow, w0 + grow, CFrame.fromMatrix((a + b) / 2, right, up, back), look, extra)
	end
	if w1 > 0.03 then
		pen:place("WedgePart", t, high + grow, w1 + grow, CFrame.fromMatrix((a + c) / 2, -right, up, -back), look, extra)
	end
end

-- A slanted face with a level lower and a level upper edge, seen from outside: a board between two wedges.
local function panel(pen: any, l0: any, r0: any, r1: any, l1: any, look: any, thick: number, extra: any?)
	local f, k = pen.frame, pen.k
	local a, b, c, d = f * (l0 * k), f * (r0 * k), f * (r1 * k), f * (l1 * k)
	local low, high = (b - a).Magnitude, (c - d).Magnitude
	local right = (b - a).Unit
	local up = (c + d) / 2 - (a + b) / 2
	local long = up.Magnitude
	up = up.Unit
	local out = right:Cross(up).Unit
	local t = thick * k
	local mid = (a + b + c + d) / 4 - out * t / 2
	local wide = min(low, high)
	if wide > 0.05 then
		pen:place("Part", wide + 0.02, long, t, CFrame.fromMatrix(mid, right, up, out), look, extra)
	end
	local w = abs(low - high) / 2
	if w > 0.05 then
		for _, s in { 1, -1 } do -- a wedge is full at its +z, empty at -z; its sloping face looks up and to -z
			local u = if low > high then up else -up
			pen:place("WedgePart", t, long, w, CFrame.fromMatrix(mid + right * s * (wide / 2 + w / 2), u:Cross(-right * s), u, -right * s), look, extra)
		end
	end
end

-- A round body with straight sides: n corners out of n / 2 boxes. y is the underside.
function Solid.drum(pen: any, r: number, h: number, x: number, y: number, z: number, look: any, corners: number?, extra: any?)
	local n = corners or 8
	for i = 0, n / 2 - 1 do
		-- a hair of difference in height: the lids of the boxes lie over each other
		local more = i * 0.012
		pen:box(2 * r * cos(pi / n), h + more, 2 * r * sin(pi / n) + 0.02, x, y - more / 2, z, look, with(extra, { ry = i * 360 / n }))
	end
end

-- A turned body from rings { radius, y }: cones, bells, tapering towers. looks: one look or one for each ring; flat: how deep for its width
function Solid.lathe(pen: any, rings: { { number } }, corners: number?, looks: any, thick: number?, flat: number?, extra: any?)
	local n, deep = corners or 8, flat or 1
	for k = 1, #rings - 1 do
		local a, b = rings[k], rings[k + 1]
		local look = if type(looks) == "table" and #looks > 0 then looks[(k - 1) % #looks + 1] else looks
		for i = 0, n - 1 do
			local t0, t1 = (i - 0.5) * 2 * pi / n, (i + 0.5) * 2 * pi / n
			local function p(ring: { number }, t: number): any
				return Vector3.new(ring[1] * sin(t), ring[2], ring[1] * cos(t) * deep)
			end
			panel(pen, p(a, t0), p(a, t1), p(b, t1), p(b, t0), look, thick or 0.4, extra)
		end
	end
end

-- A beam with a bend: n pieces from a to b, pushed out by `bow` studs in the direction { x, y, z }.
function Solid.bent(pen: any, a: { number }, b: { number }, bow: number, dir: { number }, high: number, deep: number, look: any, pieces: number?)
	local n = pieces or 3
	local last = a
	for i = 1, n do
		local t = i / n
		local o = 4 * t * (1 - t) * bow
		local p = { a[1] + (b[1] - a[1]) * t + dir[1] * o, a[2] + (b[2] - a[2]) * t + dir[2] * o, a[3] + (b[3] - a[3]) * t + dir[3] * o }
		pen:beam(last, p, high - i * 0.02, deep - i * 0.02, look, { more = high * 0.45, pass = true })
		last = p
	end
end

-- A steep roof that swings out at the eaves and sags in the ridge, laid tile by tile. The ridge runs along x, the pen stands on top of
-- the walls (w x d). Gives the height of the ridge over the pen.
-- o: rise (or pitch), over (eaves), side (verge), sag, swing, rows, tile (width), look, edge, ends (look of the gables, false = open),
--    frame = false (no timber in the gables), rafters = false, one = 1 or -1 (only this end has a gable), collar, frames (look of the timber)
--    far = true: long boards instead of tiles, a quarter of the parts, for houses nobody walks up to
function Solid.tiles(pen: any, w: number, d: number, o: any): number
	local random = pen.random
	local far = o.far == true
	local over, side, swing = o.over or 2.6, o.side or 1.8, o.swing or 0.36
	local sag = if far then (o.sag or 1.2) * 0.6 else o.sag or 1.2
	local rows = if far then 3 else o.rows or 8
	local look, timber = o.look or "roof", o.frames or "frame"
	local rise = o.rise or math.tan(rad(o.pitch or pen.style.shapes.pitch or 54)) * d / 2
	local half, long = d / 2 + over, w + side * 2
	local vw = (d / 2) / half
	-- v runs from the ridge (0) to the eaves (1)
	local function raw(v: number): number
		return (1 - swing) * (1 - v) + swing * (1 - v) ^ 2
	end
	local tall = rise / (raw(0) - raw(vw))
	local function P(s: number, x: number, v: number): any
		local lift = sag * (2 * x / long) ^ 2 * (1 - 0.55 * v)
		return Vector3.new(x, tall * (raw(v) - raw(vw)) + lift, s * half * v)
	end
	local k = pen.k
	local function frameAt(s: number, x: number, v: number, up: number): any
		local along = (P(s, x + 0.2, v) - P(s, x - 0.2, v)).Unit * s
		local down = (P(s, x, min(v + 0.02, 1.05)) - P(s, x, v - 0.02)).Unit
		local n = down:Cross(along).Unit
		return pen.frame * CFrame.fromMatrix((P(s, x, v) + n * up) * k, along, n, along:Cross(n))
	end
	local slope = 0
	for i = 1, 10 do
		slope += (P(1, 0, i / 10) - P(1, 0, (i - 1) / 10)).Magnitude
	end
	local row = slope / rows
	local tile = if far then long / 2 else o.tile or 4.6
	local named = { name = "Roof" }
	for _, s in { 1, -1 } do
		for r = 1, rows do
			local v = (r - 0.5) / rows
			local x = -long / 2
			while x < long / 2 - 0.05 do
				local wide = if far then tile else random:number(tile * 0.66, tile * 1.3)
				if long / 2 - x - wide < tile * 0.5 then
					wide = long / 2 - x
				end
				local hang = if r == rows then random:number(-0.1, 0.45) else random:number(-0.12, 0.24)
				local cf = frameAt(s, x + wide / 2, v, 0.3 + random:number(0, if swing < 0.2 then 0.05 else 0.12)) * CFrame.new(0, 0, hang / 2 * k) * CFrame.Angles(rad(if swing < 0.2 then -6.5 else -4.5), rad(random:number(-1.2, 1.2)), 0)
				pen:place("Part", (wide - 0.05) * k, 0.45 * k, (row * 1.28 + hang) * k, cf, look .. "~", named)
				x += wide
			end
		end
		for _, e in { -1, 1 } do -- edge boards follow the curve
			local n = if far then 2 else o.boards or 4
			for i = 1, n do
				local p, q = P(s, e * (long / 2 + 0.1), (i - 1) / n), P(s, e * (long / 2 + 0.1), i / n * 1.015)
				pen:beam({ p.X, p.Y + 0.1, p.Z }, { q.X, q.Y + 0.1, q.Z }, 1.35 - i * 0.015, 0.95 - i * 0.02, o.edge or timber, { more = 0.35 })
			end
		end
		if o.rafters ~= false and not far then -- their ends look out under the eaves
			local n = max(1, floor(w / 5))
			for i = 0, n do
				local x = -w / 2 + 0.66 + i * (w - 1.32) / n
				local p, q = P(s, x, vw * 0.94), P(s, x, 0.965)
				pen:beam({ x, p.Y - 0.45, p.Z }, { x, q.Y - 0.35, q.Z }, 0.75, 0.62, timber .. "-", { pass = true, rx = 4 }) -- never quite parallel to the posts below
			end
		end
	end
	local caps = if far then 2 else o.caps or 5
	for i = 1, caps do
		local x0, x1 = -long / 2 - 0.2 + (i - 1) * (long + 0.4) / caps, -long / 2 - 0.2 + i * (long + 0.4) / caps
		pen:beam({ x0, P(1, x0, 0).Y + 0.55, 0 }, { x1, P(1, x1, 0).Y + 0.55, 0 }, 0.9 + (i % 2) * 0.05, 1.7 + (i % 2) * 0.06, look .. "-", { more = 0.25, name = "Roof" })
	end
	if o.ends == false then
		return P(1, 0, 0).Y
	end
	for _, e in { -1, 1 } do
		if o.one and e ~= o.one then -- the other end stands inside of a house
			continue
		end
		local points, n = {}, if far then 2 else o.slices or 6
		local dx = e * (w / 2 - 0.48)
		for i = 0, n do
			local t = -1 + 2 * i / n
			local p = P(if t < 0 then -1 else 1, dx, abs(t) * vw)
			points[i + 1] = { dx, p.Y + 0.15, p.Z }
		end
		for i = 1, n do
			Solid.tri(pen, { dx, -0.05, 0 }, points[i], points[i + 1], o.ends or "wall", 0.9)
		end
		if o.frame ~= false then
			local g = pen:at(e * w / 2, 0, 0, e * 90)
			local top = P(1, dx, 0).Y
			local function halfAt(y: number): number -- half the width of the gable at a height
				for i = 0, 40 do
					local p = P(1, dx, vw * i / 40)
					if p.Y <= y then
						return p.Z
					end
				end
				return d / 2
			end
			g:box(d + 0.4, 1, 0.8, 0, -0.5, 0.15, timber)
			local c = top * (o.collar or 0.52)
			g:box(halfAt(c) * 2 - 0.2, 0.85, 0.7, 0, c, 0.12, timber)
			g:box(0.85, top - c - 0.8, 0.62, 0, c + 0.6, 0.1, timber)
			if not far then
				for _, m in { -1, 1 } do
					g:beam({ m * halfAt(c) * 0.62, c + 0.2, 0.08 }, { m * d * 0.36, 0.4, 0.08 }, 0.8, 0.5, timber)
				end
			end
		end
	end
	return P(1, 0, 0).Y
end

return Solid
