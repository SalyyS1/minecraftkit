--!strict
-- @part world/pen | draws parts into a model: boxes, poles, beams, shapes, walls with holes, roofs, text, lamps | needs world/random, world/mesh
--
-- A piece of the world gets a pen that already stands at the right place and knows the style, so it only says
-- how things sit relative to each other. All sizes in studs, all angles in degrees.
--
--   pen:box(4, 1, 2,  0, 0, 0,  "wood")              -- wide, high, deep,  x, y of the UNDERSIDE, z,  look
--   pen:bar(4, 0.4, 0.4,  0, 6, 0,  "wood-", { rz = 20 })          -- the same with y of the MIDDLE, for tilted things
--   pen:pole(8, 1,  0, 0, 0,  "wood")                -- height, thickness, x, y of the underside, z
--   pen:beam({ 0, 0, 0 }, { 4, 6, 0 }, 0.5, 0.5, "wood")           -- from one point to another
--   pen:form("clump", 8, 5, 8,  0, 9, 0,  "leaf~", { pass = true })    -- a worn shape in plain colour, y of the MIDDLE; see Pen.form
--   local roof = pen:at(0, 10, 0, 90)                -- a second pen, moved and turned
--
-- Looks are names from the style file ("wall", "trim", "roof" ...), never colours in the code. A name keeps one shade
-- inside one piece. "wood~" takes another shade each time, "wood-" is darker, "wood+" lighter, "wood:Slate" has
-- another material, "#ffcc00" or "#ffcc00:Neon" is a colour by hand (only for things that have a colour of their own).
--
-- What the pen decides alone: everything is anchored and cannot be touched, small parts throw no shadow.

local roblox: any = require("@lune/roblox")
local Mesh = require("../mesh") :: any
local Instance, CFrame, Vector3, Color3, Enum = roblox.Instance :: any, roblox.CFrame :: any, roblox.Vector3 :: any, roblox.Color3 :: any, roblox.Enum :: any

local Pen = {}
Pen.__index = Pen

export type Look = string | { [string]: any }
export type Extra = { [string]: any }
export type Pen = any

local rad, abs, sqrt, max, min = math.rad, math.abs, math.sqrt, math.max, math.min
local SMOOTH = Enum.SurfaceType.Smooth
local MATERIAL: { [string]: any } = {}

local function material(name: string): any
	local known = MATERIAL[name]
	if not known then
		local ok, item = pcall(function()
			return Enum.Material[name]
		end)
		if not ok then
			error(`There is no material "{name}".`, 0)
		end
		known = item
		MATERIAL[name] = item
	end
	return known
end

local function shade(color: any, by: number): any
	local r, g, b = color.R, color.G, color.B
	if by > 1 then -- lighter: towards white, so that strong colours do not burn
		local t = by - 1
		r, g, b = r + (1 - r) * t, g + (1 - g) * t, b + (1 - b) * t
	else
		r, g, b = r * by, g * by, b * by
	end
	return Color3.new(min(r, 1), min(g, 1), min(b, 1))
end
Pen.shade = shade

function Pen.new(model: any, frame: any, style: any, random: any): Pen
	return setmetatable({ model = model, frame = frame, style = style, random = random, k = 1, looks = {}, worn = {}, tally = { parts = 0 } }, Pen)
end

-- The same pen at another place: x, y, z, then turned (ry), tilted forward (rx), leaned (rz).
function Pen.at(self: Pen, x: number, y: number, z: number, ry: number?, rx: number?, rz: number?): Pen
	local k = self.k
	local frame = self.frame * CFrame.new(x * k, y * k, z * k)
	if ry and ry ~= 0 then
		frame = frame * CFrame.Angles(0, rad(ry), 0)
	end
	if rx and rx ~= 0 then
		frame = frame * CFrame.Angles(rad(rx), 0, 0)
	end
	if rz and rz ~= 0 then
		frame = frame * CFrame.Angles(0, 0, rad(rz))
	end
	return setmetatable({ model = self.model, frame = frame, style = self.style, random = self.random, k = k, looks = self.looks, worn = self.worn, tally = self.tally }, Pen)
end

-- The same place as another pen, but level and turned like this one: for a lantern in a bent hand.
function Pen.upright(self: Pen, other: Pen): Pen
	local pen = self:at(0, 0, 0)
	pen.frame = self.frame - self.frame.Position + other.frame.Position
	return pen
end

-- A pen that writes into its own model inside this one (a door, a wheel: things a script wants to find or move).
function Pen.group(self: Pen, name: string, x: number?, y: number?, z: number?, ry: number?, rx: number?, rz: number?): Pen
	local pen = self:at(x or 0, y or 0, z or 0, ry, rx, rz)
	local model = Instance.new("Model")
	model.Name = name
	model.Parent = self.model
	pen.model = model
	return pen
end

-- The same pen with everything larger or smaller.
function Pen.sized(self: Pen, by: number): Pen
	local pen = self:at(0, 0, 0)
	pen.k = self.k * by
	return pen
end

-- The same pen with some looks exchanged: pen:dressed({ wall = "brick" })
function Pen.dressed(self: Pen, swap: { [string]: Look }): Pen
	local pen = self:at(0, 0, 0)
	pen.looks, pen.worn = table.clone(self.looks), table.clone(self.worn)
	for role, look in swap do
		pen.looks[role] = self:look(look)
		pen.worn[role] = true -- "roof~" is another shade of this look too, not of the one in the style
		for name in pen.looks do
			if name ~= role and string.match(name, "^(#?[%w_]+)[~%+%-:]") == role then
				pen.looks[name] = nil
			end
		end
	end
	return pen
end

function Pen.look(self: Pen, spec: Look): { [string]: any }
	if type(spec) == "table" then
		return spec
	end
	local looks = self.looks
	local known = looks[spec]
	if known then
		return known
	end
	local base: any, marks: any, other: any = string.match(spec, "^(#?[%w_]+)([~%+%-]*):?(%w*)$")
	if not base then
		error(`"{spec}" is no look. Examples: wall, wood~, roof-, #ffcc00:Neon`, 0)
	end
	local fresh = string.find(marks, "~", 1, true) ~= nil
	local random = self.random
	local look
	if string.byte(base, 1) == 35 then
		look = { Color = Color3.fromHex(base), Material = material(if other ~= "" then other else self.style.plain or "SmoothPlastic") }
	else
		local role = self.style.looks[base]
		if not role then
			local names = {}
			for name in self.style.looks do
				table.insert(names, name)
			end
			table.sort(names)
			error(`The style "{self.style.id}" has no look "{base}". It has: {table.concat(names, ", ")}`, 0)
		end
		local kept = looks[base]
		if fresh and kept and self.worn[base] then
			look = table.clone(kept)
			look.Color = shade(kept.Color, 1 + (random:number() * 2 - 1) * (role.vary or 0.05))
		elseif fresh or not kept then
			local colors = role.colors
			local color = Color3.fromHex(colors[if #colors > 1 then random:whole(1, #colors) else 1])
			color = shade(color, 1 + (random:number() * 2 - 1) * (role.vary or 0.05))
			look = { Color = color, Material = material(role.material) }
			if role.transparency then
				look.Transparency = role.transparency
			end
			if role.reflectance then
				look.Reflectance = role.reflectance
			end
			if role.shadow == false then
				look.CastShadow = false
			end
			if not fresh then
				looks[base] = look
			end
		else
			look = kept
		end
		if other ~= "" then
			look = table.clone(look)
			look.Material = material(other)
		end
	end
	if marks ~= "" then
		local by = 1
		for i = 1, #marks do
			local mark = string.sub(marks, i, i)
			by *= if mark == "+" then 1.14 elseif mark == "-" then 0.84 else 1
		end
		if by ~= 1 then
			look = table.clone(look)
			look.Color = shade(look.Color, by)
		end
	end
	if not fresh then
		looks[spec] = look
	end
	return look
end

-- A board, beam or stone nobody looks for keeps the name Studio gives it. `name` in the extras is for what a player or a
-- script would ask for: Door, Handle, Light, Sign. The name of a look ("trim", "accent2") is never the name of a part.
local PLAIN: { [string]: string } = { WedgePart = "Wedge", CornerWedgePart = "CornerWedge", TrussPart = "Truss" }

-- Every part goes through here. cf is the place of its middle.
local function finish(self: Pen, part: any, look: Look, w: number, h: number, d: number, cf: any, name: string?, extra: Extra?): any
	local props = self:look(look)
	part.Size = Vector3.new(max(w, 0.05), max(h, 0.05), max(d, 0.05))
	part.Anchored = true
	part.CanTouch = false
	part.TopSurface = SMOOTH
	part.BottomSurface = SMOOTH
	part.Name = name or PLAIN[part.ClassName] or part.ClassName
	if max(w, h, d) < 1.3 then
		part.CastShadow = false
	end
	for key, value in props do
		part[key] = value
	end
	if props.Material == MATERIAL.Neon then
		part.CastShadow = false
	end
	if extra then
		local wob = extra.wob
		if wob then
			local random = self.random
			cf = cf * CFrame.Angles(rad(random:number(-wob, wob)), rad(random:number(-wob, wob)), rad(random:number(-wob, wob)))
		end
		if extra.pass then
			part.CanCollide = false
			part.CanQuery = false
		end
		for key, value in extra do
			local first = string.byte(key, 1)
			if first >= 65 and first <= 90 then -- Transparency, CastShadow ...: properties are written with a capital
				part[key] = value
			end
		end
	end
	part.CFrame = cf
	part.Parent = self.model
	self.tally.parts += 1
	return part
end

local function turned(cf: any, extra: Extra?): any
	if extra then
		local ry, rx, rz = extra.ry, extra.rx, extra.rz
		if ry then
			cf = cf * CFrame.Angles(0, rad(ry), 0)
		end
		if rx then
			cf = cf * CFrame.Angles(rad(rx), 0, 0)
		end
		if rz then
			cf = cf * CFrame.Angles(0, 0, rad(rz))
		end
	end
	return cf
end

-- A part of any class with its middle at a frame of the world, size already in studs of the world: for shapes that are reckoned
-- from points (base/solid.luau).
function Pen.place(self: Pen, class: string, w: number, h: number, d: number, cf: any, look: Look, extra: Extra?): any
	return finish(self, Instance.new(class), look, w, h, d, cf, extra and extra.name, extra)
end

-- y is the MIDDLE of the box
function Pen.bar(self: Pen, w: number, h: number, d: number, x: number, y: number, z: number, look: Look, extra: Extra?): any
	local k = self.k
	return finish(self, Instance.new("Part"), look, w * k, h * k, d * k, turned(self.frame * CFrame.new(x * k, y * k, z * k), extra), extra and extra.name, extra)
end

-- A mesh with its foot at the pen: { mesh, texture, initialSize, look or color and material, collision }, size in studs.
-- collision: box or none. A place file must know the size the mesh was made with (initialSize). See mesh.luau for whole pieces.
function Pen.mesh(self: Pen, one: any, size: { number }): any
	local k = self.k
	local part = Mesh.part(one.mesh, one.initialSize or size)
	if one.texture then
		part.TextureID = one.texture
	end
	local look = if one.look then self:look(one.look) else { Color = Color3.fromHex(one.color or "FFFFFF"), Material = material(one.material or "SmoothPlastic") }
	return finish(self, part, look, size[1] * k, size[2] * k, size[3] * k, self.frame * CFrame.new(0, size[2] / 2 * k, 0), one.name, { pass = one.collision == "none" })
end

-- A worn shape in the plain colour of a look: clump (leaves), skirt (fir), trunk, root, log (along z), stone, plank, cloud (along x),
-- beam (along z), rock, cliff, mountain, mound, slab, tuft, hewn (a block, upright), flag (a paving stone), fir, far-fir, leaf-tree,
-- dry-wall (along x), reed, tub, jar, round-table, stool, swell. y is the MIDDLE. These are meshes that Roblox gives away, named by their
-- number (data/meshes.json, forms). In a world made with finish = false plain parts of the same size stand there.
function Pen.form(self: Pen, kind: string, w: number, h: number, d: number, x: number, y: number, z: number, look: Look, extra: Extra?): any
	if self.style.forms == false then
		if kind == "skirt" or kind == "mountain" or kind == "fir" or kind == "far-fir" then
			return self:pyramid(w, h, d, x, y - h / 2, z, look, extra)
		elseif kind == "trunk" or kind == "root" or kind == "tub" or kind == "stool" then
			return self:pole(h, (w + d) / 2, x, y - h / 2, z, look, extra)
		elseif kind == "round-table" then
			self:box(w, h * 0.14, d, x, y + h * 0.36, z, look, extra)
			return self:pole(h * 0.86, w * 0.2, x, y - h / 2, z, look, extra)
		elseif kind == "mound" or kind == "cloud" or kind == "swell" or kind == "leaf-tree" or kind == "jar" then
			return self:egg(w, h, d, x, y, z, look, extra)
		end
		return self:bar(w, h, d, x, y, z, look, extra)
	end
	local k = self.k
	local mesh, first = Mesh.form(kind, self.random, extra and extra.shape)
	return finish(self, Mesh.part(mesh, first), look, w * k, h * k, d * k, turned(self.frame * CFrame.new(x * k, y * k, z * k), extra), extra and extra.name, extra)
end

-- y is the UNDERSIDE of the box
function Pen.box(self: Pen, w: number, h: number, d: number, x: number, y: number, z: number, look: Look, extra: Extra?): any
	return self:bar(w, h, d, x, y + h / 2, z, look, extra)
end

-- Full height at +z, nothing at -z. y is the underside.
function Pen.wedge(self: Pen, w: number, h: number, d: number, x: number, y: number, z: number, look: Look, extra: Extra?): any
	local k = self.k
	return finish(self, Instance.new("WedgePart"), look, w * k, h * k, d * k, turned(self.frame * CFrame.new(x * k, (y + h / 2) * k, z * k), extra), extra and extra.name, extra)
end

-- A quarter of a pyramid: full height over the corner +x -z. y is the underside.
function Pen.corner(self: Pen, w: number, h: number, d: number, x: number, y: number, z: number, look: Look, extra: Extra?): any
	local k = self.k
	return finish(self, Instance.new("CornerWedgePart"), look, w * k, h * k, d * k, turned(self.frame * CFrame.new(x * k, (y + h / 2) * k, z * k), extra), extra and extra.name, extra)
end

-- A four sided roof or tree top from four corners. y is the underside.
function Pen.pyramid(self: Pen, w: number, h: number, d: number, x: number, y: number, z: number, look: Look, extra: Extra?)
	local own = self:at(x, y, z, extra and extra.ry, extra and extra.rx, extra and extra.rz)
	local rest: any = if extra then table.clone(extra) else {}
	rest.ry, rest.rx, rest.rz = nil, nil, nil
	for i = 0, 3 do
		local a, b = if i % 2 == 0 then w / 2 else d / 2, if i % 2 == 0 then d / 2 else w / 2
		local quarter = own:at(0, 0, 0, i * 90)
		quarter:corner(a, h, b, -a / 2, 0, b / 2, look, rest)
	end
end

-- An upright round pole or plate. y is the underside.
function Pen.pole(self: Pen, h: number, thick: number, x: number, y: number, z: number, look: Look, extra: Extra?): any
	local k = self.k
	local part = Instance.new("Part")
	part.Shape = Enum.PartType.Cylinder -- the axis of a cylinder is x
	return finish(self, part, look, h * k, thick * k, thick * k, turned(self.frame * CFrame.new(x * k, (y + h / 2) * k, z * k), extra) * CFrame.Angles(0, 0, rad(90)), extra and extra.name, extra)
end

-- A round bar that lies along x. y is the middle.
function Pen.roll(self: Pen, long: number, thick: number, x: number, y: number, z: number, look: Look, extra: Extra?): any
	local k = self.k
	local part = Instance.new("Part")
	part.Shape = Enum.PartType.Cylinder
	return finish(self, part, look, long * k, thick * k, thick * k, turned(self.frame * CFrame.new(x * k, y * k, z * k), extra), extra and extra.name, extra)
end

-- y is the middle
function Pen.ball(self: Pen, thick: number, x: number, y: number, z: number, look: Look, extra: Extra?): any
	local k = self.k
	local part = Instance.new("Part")
	part.Shape = Enum.PartType.Ball
	return finish(self, part, look, thick * k, thick * k, thick * k, turned(self.frame * CFrame.new(x * k, y * k, z * k), extra), extra and extra.name, extra)
end

-- A ball pressed flat or pulled long. y is the middle. It collides like a box, so use `pass` for leaves.
function Pen.egg(self: Pen, w: number, h: number, d: number, x: number, y: number, z: number, look: Look, extra: Extra?): any
	local part = self:bar(w, h, d, x, y, z, look, extra)
	local mesh = Instance.new("SpecialMesh")
	mesh.MeshType = Enum.MeshType.Sphere
	mesh.Parent = part
	return part
end

local function between(self: Pen, a: { number }, b: { number }): (any, number)
	local k = self.k
	local dx, dy, dz = (b[1] - a[1]) * k, (b[2] - a[2]) * k, (b[3] - a[3]) * k
	local long = sqrt(dx * dx + dy * dy + dz * dz)
	local flat = sqrt(dx * dx + dz * dz)
	local cf = self.frame * CFrame.new((a[1] + b[1]) / 2 * k, (a[2] + b[2]) / 2 * k, (a[3] + b[3]) / 2 * k)
	-- x looks from a to b
	cf = cf * CFrame.Angles(0, math.atan2(-dz, dx), 0) * CFrame.Angles(0, 0, math.atan2(dy, flat))
	return cf, long
end

-- A tiny round thing (a crumb, a nail, a glint) as a cube on its corner: a real ball costs thirty times as much. y is the middle.
function Pen.dot(self: Pen, thick: number, x: number, y: number, z: number, look: Look, extra: Extra?): any
	local own: any = if extra then table.clone(extra) else {}
	own.rx, own.rz = 45, 35
	return self:bar(thick * 0.84, thick * 0.84, thick * 0.84, x, y, z, look, own)
end

-- A square bar from point a to point b, `high` and `deep` thick.
function Pen.beam(self: Pen, a: { number }, b: { number }, high: number, deep: number, look: Look, extra: Extra?): any
	local cf, long = between(self, a, b)
	local more = extra and extra.more or 0 -- a little longer, so that joints close
	return finish(self, Instance.new("Part"), look, long + more * self.k, high * self.k, deep * self.k, turned(cf, extra), extra and extra.name, extra)
end

-- A round bar from point a to point b.
function Pen.tube(self: Pen, a: { number }, b: { number }, thick: number, look: Look, extra: Extra?): any
	local cf, long = between(self, a, b)
	local part = Instance.new("Part")
	part.Shape = Enum.PartType.Cylinder
	local more = extra and extra.more or 0
	return finish(self, part, look, long + more * self.k, thick * self.k, thick * self.k, turned(cf, extra), extra and extra.name, extra)
end

-- A rope or cable that hangs between two points: `sag` studs deep, in `n` pieces. Gives the points.
function Pen.rope(self: Pen, a: { number }, b: { number }, sag: number, n: number, thick: number, look: Look, extra: Extra?): { { number } }
	local points = {}
	for i = 0, n do
		local t = i / n
		points[i + 1] = { a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t - 4 * sag * t * (1 - t), a[3] + (b[3] - a[3]) * t }
	end
	local how: any = if extra then table.clone(extra) else {}
	how.pass = true
	how.more = how.more or thick * 0.6
	how.CastShadow = false
	for i = 1, n do
		self:beam(points[i], points[i + 1], thick, thick, look, how)
	end
	return points
end

-- A wall along x with holes { x0, x1, y0, y1 }, measured from the middle of its foot. Holes stand side by side.
function Pen.wall(self: Pen, long: number, high: number, thick: number, look: Look, holes: { { number } }?, extra: Extra?)
	local list = table.clone(holes or {})
	table.sort(list, function(a: any, b: any)
		return a[1] < b[1]
	end)
	local x = -long / 2
	local function piece(x0: number, x1: number, y0: number, y1: number)
		if x1 - x0 > 0.02 and y1 - y0 > 0.02 then
			self:box(x1 - x0, y1 - y0, thick, (x0 + x1) / 2, y0, 0, look, extra)
		end
	end
	for _, hole in list do
		piece(x, hole[1], 0, high)
		piece(hole[1], hole[2], 0, hole[3])
		piece(hole[1], hole[2], hole[4], high)
		x = hole[2]
	end
	piece(x, long / 2, 0, high)
end

-- The triangle under a roof: base `w` along x, `h` high, `thick` along z. y is the foot.
function Pen.gable(self: Pen, w: number, h: number, thick: number, x: number, y: number, z: number, look: Look, extra: Extra?)
	-- a wedge falls towards -z, so each half is turned until its low side looks outwards
	self:wedge(thick, h, w / 2, x - w / 4, y, z, look, { ry = 90, pass = extra and extra.pass })
	self:wedge(thick, h, w / 2, x + w / 4, y, z, look, { ry = -90, pass = extra and extra.pass })
end

local FONT_CACHE: { [string]: any } = {}

-- Real letters on a side of a part. face: Front (-z), Back (+z), Left (-x), Right (+x), Top, Bottom of the part.
function Pen.text(self: Pen, part: any, face: string, words: string, how: { [string]: any }?): any
	local o: any = how or {}
	local gui = Instance.new("SurfaceGui")
	gui.Face = Enum.NormalId[face]
	gui.SizingMode = Enum.SurfaceGuiSizingMode.PixelsPerStud
	gui.PixelsPerStud = o.pixels or 40
	gui.LightInfluence = if o.glow then 0 else 1
	gui.Brightness = o.glow or 1
	gui.MaxDistance = o.far or 400
	gui.ClipsDescendants = true
	local label = Instance.new("TextLabel")
	label.BackgroundTransparency = 1
	label.Size = roblox.UDim2.fromScale(o.wide or 0.9, o.high or 0.8)
	label.Position = roblox.UDim2.fromScale((1 - (o.wide or 0.9)) / 2, (1 - (o.high or 0.8)) / 2)
	label.Text = words
	label.TextScaled = true
	label.TextWrapped = true
	label.TextColor3 = if o.color then Color3.fromHex(o.color) else self:look("letters").Color
	local family = o.font or self.style.font or "FredokaOne"
	local font = FONT_CACHE[family]
	if not font then
		font = (roblox :: any).Font.new(`rbxasset://fonts/families/{family}.json`)
		FONT_CACHE[family] = font
	end
	label.FontFace = font
	if o.turn then
		label.Rotation = o.turn
	end
	label.Parent = gui
	gui.Parent = part
	return gui
end

-- A light inside a part. kind: Point, Spot, Surface. Values: color, brightness, range, angle, face, shadows.
function Pen.light(self: Pen, part: any, kind: string, o: { [string]: any }): any
	local light = Instance.new(kind .. "Light")
	light.Color = if type(o.color) == "string" then Color3.fromHex(o.color) else o.color or part.Color
	light.Brightness = o.brightness or 1
	light.Range = min((o.range or 12) * self.k, 60)
	if kind ~= "Point" then
		light.Angle = o.angle or 90
		light.Face = Enum.NormalId[o.face or "Bottom"]
	end
	light.Shadows = o.shadows == true
	light.Parent = part
	return light
end

-- What wet ground shows of this place (base/wet.luau): a streak w studs wide that runs `reach` studs to +z of the pen.
-- extra: both = true (to both sides, for things that hang over the street), clear (transparency of one layer, 0.8)
function Pen.shine(self: Pen, w: number, reach: number, look: Look, extra: Extra?)
	local list = self.tally.shine or {}
	self.tally.shine = list
	table.insert(list, { frame = self.frame, w = w * self.k, reach = reach * self.k, look = look, both = extra and extra.both, clear = extra and extra.clear })
end

-- Any other object: pen:make("Smoke", { Opacity = 0.1 }, chimney)
function Pen.make(self: Pen, class: string, props: { [string]: any }, parent: any?): any
	local item = Instance.new(class)
	for key, value in props do
		item[key] = value
	end
	item.Parent = parent or self.model
	return item
end

-- Behaviour comes from tags and attributes: pen:tag(part, "Door", { Open = false })
function Pen.tag(self: Pen, item: any, tag: string, values: { [string]: any }?): any
	item:AddTag(tag)
	for key, value in values or {} do
		item:SetAttribute(key, value)
	end
	if item:IsA("BasePart") then
		item.CanTouch = true
	end
	return item
end

-- A point of the pen in the world, as three numbers.
function Pen.point(self: Pen, x: number, y: number, z: number): (number, number, number)
	local k = self.k
	local p = (self.frame * CFrame.new(x * k, y * k, z * k)).Position
	return p.X, p.Y, p.Z
end

Pen.abs = abs
return Pen
