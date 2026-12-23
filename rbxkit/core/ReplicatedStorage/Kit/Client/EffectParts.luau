--!strict
-- @part effectparts | the building stones of effects: one maker per class of layer (emitter, ring, beam, pieces ...) | needs sums
-- Only Effects uses this file. A maker gets a layer of the list and gives an object with these functions:
--
--	set(scale, roles)      sizes and colours; called when the rig is made and when radius or colour change
--	show(run)              the layer begins (emitters burst or start to stream)
--	step(run, f, age)      each picture while it lives: f = share of its life from 0 to 1
--	hide()                 gone
--
-- Everything is made of pictures and shapes that ship with Roblox, so no upload is needed. Particles are born by Emit();
-- emitters stay switched off, because an idle switched-on emitter costs time (devforum 4993053).
local Workspace = game:GetService("Workspace")
local Sums = require("./Sums")

export type Roles = { [string]: Color3 }
export type Maker = {
	set: (scale: number, roles: Roles) -> (),
	show: (run: any) -> (),
	step: ((run: any, f: number, age: number) -> ())?,
	hide: () -> (),
}

local EffectParts = {}
local chance = Random.new()
local curve = Sums.curve

----------------------------------------------------------------------------------------------- values of the list

local function color(value: any, roles: Roles): Color3
	return roles[value] or Color3.fromHex(value)
end

-- "full", "#FFAA00" or [[time, colour] ...]
function EffectParts.colorAt(value: any, t: number, roles: Roles): Color3
	if type(value) ~= "table" then
		return color(value or "full", roles)
	end
	local before = value[1]
	for i = 2, #value do
		local point = value[i]
		if t <= point[1] then
			local k = if point[1] == before[1] then 1 else math.clamp((t - before[1]) / (point[1] - before[1]), 0, 1)
			return color(before[2], roles):Lerp(color(point[2], roles), k)
		end
		before = point
	end
	return color(before[2], roles)
end

local function colors(value: any, roles: Roles, from: number?, to: number?): ColorSequence
	if type(value) ~= "table" then
		return ColorSequence.new(color(value or "full", roles))
	end
	local a, b = from or 0, to or 1
	local points = { ColorSequenceKeypoint.new(0, EffectParts.colorAt(value, a, roles)) }
	for _, point in value do
		if point[1] > a and point[1] < b then
			table.insert(points, ColorSequenceKeypoint.new((point[1] - a) / (b - a), color(point[2], roles)))
		end
	end
	table.insert(points, ColorSequenceKeypoint.new(1, EffectParts.colorAt(value, b, roles)))
	return ColorSequence.new(points)
end

local function numbers(value: any, factor: number): NumberSequence
	if type(value) ~= "table" then
		return NumberSequence.new((value :: number) * factor)
	end
	local points = {}
	for _, point in value do
		table.insert(points, NumberSequenceKeypoint.new(point[1], point[2] * factor, (point[3] or 0) * factor))
	end
	return NumberSequence.new(points)
end

local function range(value: any, factor: number): NumberRange
	return if type(value) == "table" then NumberRange.new(value[1] * factor, value[2] * factor) else NumberRange.new(value * factor)
end

local function vector(value: any, factor: number): Vector3
	return if value then Vector3.new(value[1], value[2], value[3]) * factor else Vector3.zero
end

-- Axes of an Attachment: its upper side looks along `way`. A flat circle of particles then lies in the plane of X and Y.
local function standing(way: Vector3): CFrame
	local d = way.Unit
	local up = (if math.abs(d.X) < 0.9 then Vector3.xAxis else Vector3.zAxis):Cross(d).Unit
	return CFrame.fromMatrix(Vector3.zero, d:Cross(up).Unit, d)
end

----------------------------------------------------------------------------------------------- parts of the world

local STILL: { [string]: any } = { Anchored = true, CanCollide = false, CanQuery = false, CanTouch = false, CastShadow = false }

function EffectParts.part(shape: string?, material: string?): Part
	local part = Instance.new("Part")
	for key, value in STILL do
		(part :: any)[key] = value
	end
	part.Material = (Enum.Material :: any)[material or "SmoothPlastic"]
	part.Shape = (Enum.PartType :: any)[shape or "Block"]
	part.TopSurface, part.BottomSurface = Enum.SurfaceType.Smooth, Enum.SurfaceType.Smooth
	return part
end

-- An invisible place that carries attachments.
function EffectParts.anchor(name: string): Part
	local part = EffectParts.part()
	part.Name, part.Size, part.Transparency = name, Vector3.one * 0.2, 1
	return part
end

----------------------------------------------------------------------------------------------- one maker per class

local make: { [string]: (x: any, host: Part, pictures: any) -> Maker } = {}

local PLAIN = { "LightEmission", "LightInfluence", "Brightness", "Drag", "ZOffset", "LockedToPart", "WindAffectsDrag" }

function make.ParticleEmitter(x, host, pictures)
	local picture = pictures[x.picture]
	if not picture then
		error(`There is no picture "{x.picture}"`)
	end
	local emitter = Instance.new("ParticleEmitter")
	emitter.Name, emitter.Enabled, emitter.Texture = x.name or "Emitter", false, picture.Texture
	emitter.Rate, emitter.LightInfluence = x.Rate or 0, 0
	for _, key in PLAIN do
		if x[key] ~= nil then
			(emitter :: any)[key] = x[key]
		end
	end
	local way, spread = vector(x.Dir or { 0, 1, 0 }, 1), x.SpreadAngle or { 0, 0 }
	if x.Way == "out" then
		way, spread = Vector3.xAxis, { 180, x.Lean or 6 }
	elseif x.Way == "all" then
		spread = { 180, 180 }
	elseif x.Way == "down" then
		way = -Vector3.yAxis
	end
	emitter.SpreadAngle = Vector2.new(spread[1], spread[2])
	emitter.Lifetime = range(x.Lifetime, 1)
	emitter.Rotation, emitter.RotSpeed = range(x.Rotation or 0, 1), range(x.RotSpeed or 0, 1)
	emitter.Transparency = numbers(x.Transparency or 0, 1)
	emitter.Squash = numbers(x.Squash or 0, 1)
	emitter.Orientation = if x.Flat then Enum.ParticleOrientation.VelocityPerpendicular else (Enum.ParticleOrientation :: any)[x.Orientation or "FacingCamera"]
	local holder: Instance
	if x.Shape then
		local part = EffectParts.anchor("Shape")
		emitter.Shape = (Enum.ParticleEmitterShape :: any)[x.Shape.type]
		emitter.ShapeStyle = if x.Shape.style == "Surface" and x.Shape.type ~= "Disc" then Enum.ParticleEmitterShapeStyle.Surface else Enum.ParticleEmitterShapeStyle.Volume
		emitter.ShapeInOut = if x.Shape.inout == "Inward" then Enum.ParticleEmitterShapeInOut.Inward else Enum.ParticleEmitterShapeInOut.Outward
		emitter.ShapePartial = if x.Shape.type == "Disc" then (if x.Shape.style == "Surface" then 0.94 else 0) else 1
		part.Parent = host
		holder = part
	else
		holder = Instance.new("Attachment")
		holder.Parent = host
	end
	emitter.Parent = holder
	local endless = x.Rate ~= nil and x.Duration == nil
	local born = 0
	local self = {} :: Maker & { emitter: ParticleEmitter, place: Part?, offset: CFrame }
	self.emitter = emitter
	self.offset = CFrame.identity
	function self.set(scale: number, roles: Roles)
		emitter.Size = numbers(x.Radius, scale / picture.fill)
		emitter.Color = colors(x.Color, roles)
		emitter.Speed = if x.Flat then NumberRange.new(0.01) else range(x.Speed or 5, scale)
		emitter.Acceleration = vector(x.Acceleration, scale)
		local offset = CFrame.new(vector(x.Offset, scale))
		if holder:IsA("Attachment") then
			holder.CFrame = offset * standing(way)
		else
			-- The part of a shape is turned so that its upper side looks along the way of the particles.
			local turned = if way == Vector3.yAxis then CFrame.identity else standing(way)
			local size = vector(x.Shape.size, scale)
			local part = holder :: Part
			part.Size = (turned:VectorToObjectSpace(size) :: any):Abs():Max(Vector3.one * 0.05)
			self.place, self.offset = part, offset * turned
		end
	end
	function self.show(run: any)
		emitter.TimeScale = 1
		born = 0
		if endless then
			emitter.Rate = if run.light then x.Rate / 2 else x.Rate
			emitter.Enabled = true
		elseif x.Emit then
			emitter:Emit(if run.light then math.ceil(x.Emit / 2) else x.Emit)
		end
	end
	if x.Duration then -- a short stream, counted out by our own clock
		self.step = function(run: any, _f: number, age: number)
			local due = math.floor(math.min(age, x.Duration) * x.Rate * (if run.light then 0.5 else 1)) + 1
			if due > born then
				emitter:Emit(due - born)
				born = due
			end
		end
	end
	function self.hide()
		emitter.Enabled = false
	end
	return self
end

local function handle(x: any, host: Part, inner: boolean): Maker
	local ring = Instance.new("CylinderHandleAdornment")
	ring.Name, ring.Adornee, ring.Height, ring.Visible, ring.AlwaysOnTop = x.name or x.class, host, 0.05, false, false
	ring.Angle = x.Angle or 360
	ring.Parent = host
	local size, mine = 1, {} :: Roles
	local self = {} :: Maker
	function self.set(scale: number, roles: Roles)
		size, mine = scale, roles
		-- An adornment of this class stands along its Z axis; the middle of a cut-out (Angle) looks forward.
		ring.CFrame = CFrame.new(vector(x.Offset, scale)) * (if x.Dir then standing(vector(x.Dir, 1)) else CFrame.identity)
			* CFrame.Angles(0, math.rad((x.Angle or 360) / 2), 0) * CFrame.Angles(-math.pi / 2, 0, 0)
	end
	function self.show()
		ring.Visible = true
	end
	function self.step(run: any, f: number)
		local radius = curve(x.Radius, f) * size
		ring.Radius = math.max(radius, 0.05)
		ring.InnerRadius = if inner then math.clamp(radius - curve(x.Width or 0.5, f) * size, 0, math.max(radius - 0.02, 0)) else 0
		ring.Transparency = 1 - (1 - curve(x.Transparency, f)) * run.fade
		ring.Color3 = EffectParts.colorAt(x.Color, f, mine)
	end
	function self.hide()
		ring.Visible = false
	end
	return self
end

function make.Ring(x, host)
	return handle(x, host, true)
end

function make.Disc(x, host)
	return handle(x, host, false)
end

local function solid(x: any, host: Part, part: Part, sizeAt: (f: number) -> Vector3): Maker
	part.Name, part.Transparency = x.name or x.class, 1
	part.Parent = host
	local size, mine, offset = 1, {} :: Roles, Vector3.zero
	local self = {} :: Maker
	function self.set(scale: number, roles: Roles)
		size, mine, offset = scale, roles, vector(x.Offset, scale)
		part.Color = EffectParts.colorAt(x.Color, 0, mine)
	end
	function self.show() end
	function self.step(run: any, f: number)
		part.Size = sizeAt(f) * size
		part.CFrame = host.CFrame * CFrame.new(offset)
		part.Transparency = 1 - (1 - curve(x.Transparency, f)) * run.fade
	end
	function self.hide()
		part.Transparency = 1
	end
	return self
end

function make.Ball(x, host)
	return solid(x, host, EffectParts.part("Ball", x.Material), function(f)
		return Vector3.one * math.max(curve(x.Radius, f) * 2, 0.05)
	end)
end

function make.Box(x, host)
	local size = vector(x.Size, 1)
	return solid(x, host, EffectParts.part("Block", x.Material), function(f)
		return size * math.max(curve(x.Scale or 1, f), 0.02)
	end)
end

local function band(x: any, host: Instance, pictures: any): Beam
	local beam = Instance.new("Beam")
	beam.Name, beam.Enabled, beam.FaceCamera, beam.Segments = x.name or x.class, false, true, x.Segments or 10
	beam.LightEmission, beam.LightInfluence, beam.Brightness, beam.ZOffset = x.LightEmission or 0, x.LightInfluence or 0, x.Brightness or 1, x.ZOffset or 0
	beam.CurveSize0, beam.CurveSize1 = 0, 0
	if x.picture then
		beam.Texture, beam.TextureMode = pictures[x.picture].Texture, Enum.TextureMode.Wrap
		beam.TextureLength, beam.TextureSpeed = x.TextureLength or 4, x.TextureSpeed or 0
	end
	local a, b = Instance.new("Attachment"), Instance.new("Attachment")
	a.Parent, b.Parent = host, host
	beam.Attachment0, beam.Attachment1 = a, b
	beam.Parent = host
	return beam
end

-- Fade runs along the band, Transparency over its life; a Beam knows only one of them, so both are multiplied.
local function faded(fade: any, shown: number): NumberSequence
	if type(fade) ~= "table" then
		return NumberSequence.new(1 - shown * (1 - ((fade or 0) :: number)))
	end
	local points = {}
	for _, point in fade do
		table.insert(points, NumberSequenceKeypoint.new(point[1], math.clamp(1 - shown * (1 - point[2]), 0, 1)))
	end
	return NumberSequence.new(points)
end

function make.Beam(x, host, pictures)
	local beam = band(x, host, pictures)
	local a, b = beam.Attachment0 :: Attachment, beam.Attachment1 :: Attachment
	local size, shown = 1, -1
	local function put(at: Attachment, value: any, run: any)
		if type(value) == "table" and value[1] ~= "to" then
			at.CFrame = CFrame.new(vector(value, size))
		else
			local over = if type(value) == "table" then Vector3.new(value[2], value[3], value[4]) * size else Vector3.zero
			local spot: Vector3 = host.CFrame:PointToObjectSpace((run.goal :: Vector3) + over)
			at.CFrame = CFrame.new(spot)
		end
	end
	local self = {} :: Maker
	function self.set(scale: number, roles: Roles)
		size = scale
		beam.Color = colors(x.Color, roles)
	end
	function self.show(run: any)
		shown = -1
		put(a, x.From, run)
		put(b, x.To, run)
		beam.Enabled = true
	end
	function self.step(run: any, f: number)
		if run.follows then
			put(a, x.From, run)
			put(b, x.To, run)
		end
		beam.Width0, beam.Width1 = curve(x.Width0, f) * size, curve(x.Width1 or x.Width0, f) * size
		local now = (1 - curve(x.Transparency, f)) * run.fade
		if math.abs(now - shown) > 0.004 then
			shown = now
			beam.Transparency = faded(x.Fade, now)
		end
	end
	function self.hide()
		beam.Enabled = false
	end
	return self
end

-- A crescent: two flat curved bands, thin at both ends. The width of a Beam runs along the Y axis of its attachments.
function make.Arc(x, host, pictures)
	local first, second = band(x, host, pictures), band(x, host, pictures)
	first.FaceCamera, second.FaceCamera, first.Segments, second.Segments = false, false, 14, 14
	local tilt = CFrame.Angles(0, 0, math.rad(-(x.Tilt or 0)))
	local half = math.rad(x.Angle) / 2
	local size = 1
	local fades = { Sums.cut(x.Fade, 0, 0.5), Sums.cut(x.Fade, 0.5, 1) }
	local self = {} :: Maker
	function self.set(scale: number, roles: Roles)
		size = scale
		first.Color, second.Color = colors(x.Color, roles, 0, 0.5), colors(x.Color, roles, 0.5, 1)
	end
	function self.show()
		first.Enabled, second.Enabled = true, true
	end
	function self.step(run: any, f: number)
		local wide = curve(x.Width, f) * size
		local r = curve(x.Radius, f) * size - wide / 2
		local bow = r * 4 / 3 * math.tan(half / 4)
		local offset = CFrame.new(vector(x.Offset, size)) * tilt
		local function on(w: number): CFrame
			local out = Vector3.new(math.sin(w), 0, -math.cos(w))
			return offset * CFrame.fromMatrix(out * r, Vector3.new(math.cos(w), 0, math.sin(w)), out)
		end
		local turn, shown = math.rad(curve(x.Turn, f)), (1 - curve(x.Transparency, f)) * run.fade
		for i, beam in { first, second } do
			local a, b = beam.Attachment0 :: Attachment, beam.Attachment1 :: Attachment
			a.CFrame, b.CFrame = on(turn + (i - 2) * half), on(turn + (i - 1) * half)
			beam.CurveSize0, beam.CurveSize1 = bow, bow
			beam.Width0, beam.Width1 = if i == 1 then 0 else wide, if i == 1 then wide else 0
			beam.Transparency = faded(fades[i], shown)
		end
	end
	function self.hide()
		first.Enabled, second.Enabled = false, false
	end
	return self
end

-- Many small parts of one kind, kept for the next time.
local function crowd(x: any, host: Part, count: number, shape: string?): { Part }
	local parts = {}
	for i = 1, count do
		local part = EffectParts.part(shape, x.Material)
		part.Name, part.Transparency = x.name or x.class, 1
		part.Size, part.CFrame = Vector3.one * 0.1, host.CFrame
		part.Parent = host
		parts[i] = part
	end
	return parts
end

local function clear(parts: { Part })
	for _, part in parts do
		part.Transparency = 1
	end
end

-- A lightning: a zigzag of glowing bars with short branches, another one each time.
function make.Bolt(x, host)
	local n, branches = x.Segments or 6, x.Branches or 2
	local parts = crowd(x, host, n + branches)
	local size, lengths = 1, {} :: { number }
	local self = {} :: Maker
	function self.set(scale: number, roles: Roles)
		size = scale
		for _, part in parts do
			part.Color = EffectParts.colorAt(x.Color, 0, roles)
		end
	end
	function self.show(run: any)
		local function spot(value: any): Vector3
			return if value == "to" then run.goal else host.CFrame * vector(value, size)
		end
		local from, to = spot(x.From), spot(x.To)
		local frame = CFrame.lookAt(from, to)
		local reach, sway = (to - from).Magnitude, (x.Sway or 1.6) * size
		local points = { from }
		for i = 1, n - 1 do
			points[i + 1] = frame * Vector3.new(chance:NextNumber(-sway, sway), chance:NextNumber(-sway, sway), -reach * (i / n + chance:NextNumber(-0.05, 0.05)))
		end
		points[n + 1] = to
		for i, part in parts do
			local a, b
			if i <= n then
				a, b = points[i], points[i + 1]
			else
				a = points[1 + math.floor((i - n - 0.5) / branches * (n - 1)) + 1]
				b = a + frame:VectorToWorldSpace(Vector3.new(if i % 2 == 0 then sway else -sway, chance:NextNumber(-0.6, 0.6) * sway, -0.7 * reach / n))
			end
			lengths[i] = (b - a).Magnitude
			part.CFrame = CFrame.lookAt(a:Lerp(b, 0.5), b)
		end
	end
	function self.step(run: any, f: number)
		local wide = curve(x.Width, f) * size
		for i, part in parts do
			local w = math.max(if i <= n then wide else wide * 0.5, 0.05)
			part.Size = Vector3.new(w, w, lengths[i] + w * 0.5)
			part.Transparency = 1 - (1 - curve(x.Transparency, f)) * run.fade
		end
	end
	function self.hide()
		clear(parts)
	end
	return self
end

-- Uneven dark lines on the ground.
function make.Cracks(x, host)
	local parts = crowd(x, host, x.Arms * 3)
	local size, lines = 1, {} :: { any }
	local self = {} :: Maker
	function self.set(scale: number, roles: Roles)
		size = scale
		for _, part in parts do
			part.Color = EffectParts.colorAt(x.Color, 0, roles)
		end
	end
	function self.show()
		local base = host.CFrame * CFrame.new(vector(x.Offset, size))
		for arm = 0, x.Arms - 1 do
			local w = (arm + chance:NextNumber(-0.28, 0.28)) / x.Arms * 2 * math.pi
			local p, wide, reach = Vector3.new(0, 0.03, 0), (x.Width or 0.5) * size, x.Radius * size * chance:NextNumber(0.62, 1)
			for k = 1, 3 do
				w += chance:NextNumber(-0.45, 0.45)
				local long = reach / 3 * chance:NextNumber(0.85, 1.15)
				local q = p + Vector3.new(math.cos(w), 0, math.sin(w)) * long
				local part = parts[arm * 3 + k]
				part.CFrame = base * CFrame.lookAt(p:Lerp(q, 0.5), q)
				lines[arm * 3 + k] = { wide = wide, long = long + wide * 0.4, late = (k - 1) / 3 }
				p, wide = q, wide * 0.62
			end
		end
	end
	function self.step(run: any, f: number, age: number)
		local rest = (1 - math.clamp((f - 0.8) / 0.2, 0, 1)) * run.fade
		for i, part in parts do
			local one = lines[i]
			local there = age / 0.07 > one.late and rest > 0.02
			part.Transparency = if there then 0 else 1
			if there then
				part.Size = Vector3.new(one.wide * rest, 0.08, one.long)
			end
		end
	end
	function self.hide()
		clear(parts)
	end
	return self
end

-- Crystals: a square block with a pyramid of four corner wedges on top, two shapes for all of them.
function make.Crystals(x, host)
	local n = #x.Crystals
	local bodies, tips = crowd(x, host, n), crowd(x, host, n * 4, "CornerWedge")
	local size = 1
	local self = {} :: Maker
	function self.set(scale: number, roles: Roles)
		size = scale
		for i = 1, n do
			bodies[i].Color = EffectParts.colorAt(x.Color, 0.35, roles)
			for k = 1, 4 do
				tips[(i - 1) * 4 + k].Color = EffectParts.colorAt(x.Color, 0.85, roles)
			end
		end
	end
	function self.show() end
	function self.step(run: any, _f: number, age: number)
		local base = host.CFrame * CFrame.new(vector(x.Offset, size))
		for i, one in x.Crystals do
			local k = math.clamp((age - (i - 1) * (x.Stagger or 0)) / (x.Grow or 0.12), 0, 1)
			local grown = (1 - (1 - k) ^ 3) * (1 + 0.14 * math.sin(k * math.pi))
			local w, wide, high = math.rad(one[1]), one[4] * size * 1.41, one[3] * size * grown
			local foot = base * CFrame.new(math.cos(w) * one[2] * size, -0.2, math.sin(w) * one[2] * size)
				* CFrame.fromAxisAngle(Vector3.new(math.sin(w), 0, -math.cos(w)), -math.rad(one[5])) * CFrame.Angles(0, w * 3, 0)
			local see = if k > 0.02 then 1 - 0.92 * run.fade else 1
			local body, low, tip = bodies[i], math.max(high * 0.7, 0.05), math.max(high * 0.3, 0.05)
			body.Transparency = see
			body.Size, body.CFrame = Vector3.new(wide, low, wide), foot * CFrame.new(0, low / 2, 0)
			for q = 1, 4 do
				local part = tips[(i - 1) * 4 + q]
				part.Transparency = see
				part.Size = Vector3.new(wide / 2, tip, wide / 2)
				part.CFrame = foot * CFrame.Angles(0, q * math.pi / 2, 0) * CFrame.new(-wide / 4, low + tip / 2, wide / 4)
			end
		end
	end
	function self.hide()
		clear(bodies)
		clear(tips)
	end
	return self
end

-- Chips that fly by a formula and lie on the ground until they shrink away. No physics, so they cost the server nothing.
function make.Pieces(x, host)
	local bars = if x.Sign == "plus" then 2 else 1
	local parts = crowd(x, host, x.Count * bars)
	local form = vector(x.Form or { 1, 1, 1 }, 1)
	local size, flying = 1, {} :: { any }
	local self = {} :: Maker
	function self.set(scale: number, roles: Roles)
		size = scale
		for i, part in parts do
			local pick = x.Color
			if type(pick) == "table" then
				pick = pick[(math.ceil(i / bars) - 1) % #pick + 1]
			end
			part.Color = color(pick or "full", roles)
		end
	end
	function self.show(run: any)
		local base = host.CFrame * CFrame.new(vector(x.Offset, size))
		local g = x.Gravity or 196.2
		local floor = if g > 0 then run.floor(host.Position) else 0
		for i = 1, x.Count do
			local w = (i + chance:NextNumber(-0.35, 0.35)) / x.Count * 2 * math.pi
			local out = base:VectorToWorldSpace(Vector3.new(math.cos(w), 0, math.sin(w)))
			local up, wide = chance:NextNumber(x.Up[1], x.Up[2]) * size, chance:NextNumber(x.Piece[1], x.Piece[2]) * size
			local from = base.Position + out * ((x.Start or 0.5) * size)
			local low = floor + wide / 2
			flying[i] = {
				from = from, out = out * (chance:NextNumber(x.Out[1], x.Out[2]) * size), up = up, size = wide, low = low,
				lands = if g > 0 then (up + math.sqrt(math.max(up * up + 2 * g * (from.Y - low), 0))) / g else math.huge,
				life = chance:NextNumber(x.Lifetime[1], x.Lifetime[2]), axis = chance:NextUnitVector(), turn = chance:NextNumber(0, 6.28), spin = chance:NextNumber(4, 12),
			}
			for k = 1, bars do
				local part = parts[(i - 1) * bars + k]
				part.Transparency = if run.light and i % 2 == 0 then 1 else (x.Transparency or 0)
				part.Size = (if bars == 1 then form elseif k == 1 then Vector3.new(1, 0.32, 0.32) else Vector3.new(0.32, 1, 0.32)) * wide
			end
		end
	end
	function self.step(run: any, _f: number, age: number)
		local g = x.Gravity or 196.2
		for i, one in flying do
			local rest = one.life - age
			if rest <= 0 then
				for k = 1, bars do
					parts[(i - 1) * bars + k].Transparency = 1
				end
				continue
			end
			local t = math.min(age, one.lands)
			local at = one.from + one.out * t + Vector3.new(0, one.up * t - 0.5 * g * t * t, 0)
			if g > 0 and at.Y < one.low then
				at = Vector3.new(at.X, one.low, at.Z)
			end
			local frame = CFrame.new(at) * (if bars == 1 then CFrame.fromAxisAngle(one.axis, one.turn + one.spin * t) else CFrame.Angles(0, one.turn + 0.5 * age, 0))
			local small = math.min(rest / 0.22, if g > 0 then 1 else age / 0.12, 1)
			for k = 1, bars do
				local part = parts[(i - 1) * bars + k]
				if small < 1 then
					part.Size = (if bars == 1 then form elseif k == 1 then Vector3.new(1, 0.32, 0.32) else Vector3.new(0.32, 1, 0.32)) * (one.size * math.max(small, 0.02))
				end
				run.move(part, frame)
			end
		end
	end
	function self.hide()
		clear(parts)
	end
	return self
end

function make.PointLight(x, host)
	local at, light = Instance.new("Attachment"), Instance.new("PointLight")
	light.Enabled, light.Shadows = false, false
	light.Parent = at
	at.Parent = host
	local self = {} :: Maker
	function self.set(scale: number, roles: Roles)
		at.CFrame = CFrame.new(vector(x.Offset, scale))
		light.Range, light.Color = math.min(x.Range * scale, 60), color(x.Color or "full", roles)
	end
	function self.show()
		light.Enabled = true
	end
	function self.step(run: any, f: number)
		light.Brightness = curve(x.Brightness, f) * run.fade
	end
	function self.hide()
		light.Enabled = false
	end
	return self
end

function make.Highlight(x)
	local glow = Instance.new("Highlight")
	glow.Name, glow.Enabled, glow.OutlineTransparency, glow.DepthMode = "Glow", false, 1, Enum.HighlightDepthMode.Occluded
	local mine = {} :: Roles
	local self = {} :: Maker
	function self.set(_scale: number, roles: Roles)
		mine = roles
	end
	function self.show(run: any)
		if run.body then
			glow.Adornee, glow.Parent, glow.Enabled = run.body, run.folder, true
		end
	end
	function self.step(run: any, f: number)
		glow.FillTransparency = 1 - (1 - curve(x.Transparency, f)) * run.fade
		glow.FillColor = EffectParts.colorAt(x.Color, f, mine)
	end
	function self.hide()
		glow.Enabled, glow.Adornee, glow.Parent = false, nil, nil
	end
	return self
end

-- Draw calls per class, the same numbers the checker counts with.
EffectParts.calls = { ParticleEmitter = 1, Beam = 1, Arc = 2, Ring = 1, Disc = 1, Ball = 1, Box = 1, Bolt = 1, Pieces = 1, Cracks = 1, Crystals = 2, Highlight = 1, PointLight = 0 } :: { [string]: number }

function EffectParts.make(x: any, host: Part, pictures: any): Maker
	local maker = make[x.class]
	if not maker then
		error(`An effect has a layer of the unknown class "{x.class}"`)
	end
	return maker(x, host, pictures)
end

-- Height of the ground under a place, for pieces that fall.
function EffectParts.floor(at: Vector3, ignore: { Instance }): number
	local filter = RaycastParams.new()
	filter.FilterType, filter.FilterDescendantsInstances = Enum.RaycastFilterType.Exclude, ignore
	local hit = Workspace:Raycast(at + Vector3.new(0, 1.5, 0), Vector3.new(0, -40, 0), filter)
	return if hit then hit.Position.Y else at.Y
end

return EffectParts
