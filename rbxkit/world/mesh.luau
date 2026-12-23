--!strict
-- @part world/mesh | places real meshes that Roblox gives away: trees, castle walls, shops, cars, furniture, food signs | needs nothing
--
-- Run by Lune. Nothing is uploaded and no file is copied: a place only names the numbers, Roblox loads the rest.
--
--   local Mesh = require("./mesh")
--   Mesh.make("tree-round", { x = 10, z = -4, turn = 40, parent = folder })               -- gives the Model; y is the ground
--   Mesh.make("castle-wall-door", { x = 0, z = 0, tint = "#d8c8a8" })                      -- the picture stays, its colour changes
--   Mesh.make("rock-tower", { x = 30, z = 0, color = "#8fa0b8", material = "Slate" })      -- the picture goes, a material comes
--   Mesh.make("office-glass", { x = 0, z = -300, colors = { Glass = "#7fc4e8" } })         -- one colour per material, pieces without picture
--   Mesh.make("street-lamp-globes", { x = 6, z = 2, light = true })                        -- with a warm light in its head
--   Mesh.list({ fits = "hearth", family = "low poly", word = "wall" })                     -- what there is
--   Mesh.materials(folder)      -- the own materials that the placed pieces need; the folder belongs into MaterialService
--   Mesh.credits()              -- lines for CREDITS.md, one per pack that was used
--   Mesh.piece("tree-round")    -- the same thing in the form the world kit wants: { say, size, folder, make }
--   Mesh.usable("cc0-mill")     -- can it stand in a place today? Pieces that wait for an upload, or answer only to an account, cannot
--   Mesh.form("clump", random)  -- one single shape for a piece of the kit, in plain colour: crowns, kerbs, rocks, hills (pen:form)
--
-- What this file takes care of (each was a trap):
--   initialSize   the size of the mesh file. The engine scales by size / initialSize. Copied from the pack, never guessed.
--   collision     CollisionFidelity is not stored in a file (the engine never saves it), so setting it from Lune does nothing.
--                 A mesh is told to be a box through PhysicalConfigData. Doorways, caves and stairs get invisible parts.
--   texture       a picture on a mesh hides its Color. Another colour needs a SurfaceAppearance (tint) or no picture at all.
--   front         the packs look to -z, the kit looks to +z. Every piece here looks to +z when turn is 0.

local fs, serde = require("@lune/fs"), require("@lune/serde")
local roblox: any = require("@lune/roblox")
local Instance, CFrame, Vector3, Color3, Enum = roblox.Instance :: any, roblox.CFrame :: any, roblox.Vector3 :: any, roblox.Color3 :: any, roblox.Enum :: any

local Mesh = {}

export type Options = {
	x: number?, y: number?, z: number?, turn: number?, scale: number?, name: string?, parent: any?,
	tint: string?, color: string?, colors: { [string]: string }?, material: string?, variant: string?,
	light: any?, collide: boolean?, shadow: boolean?,
}

local rad, max, min = math.rad, math.max, math.min
local HERE = string.gsub(string.gsub(debug.info(1, "s"), '^%[string "(.-)"%]$', "%1"), "[/\\][^/\\]*$", "")
local BOX = "CSGPHS\0\0\0\0BLOCK" -- the words the engine itself writes for a mesh that collides as its box
local ALPHA = { Overlay = true, Transparency = true, TintMask = true, Opaque = true }

local data: any
local used: { [string]: boolean } = {}
local usable: { [string]: boolean } = {}
local wanted: { [string]: boolean } = {}

local function read(place: string): any
	local ok, value = pcall(serde.decode, "json", fs.readFile(place))
	if not ok then
		error(`{place} is not valid JSON: {value}`, 0)
	end
	return value
end

-- The list. A path is only needed when it lies somewhere else (data/meshes.json also holds the pieces that wait for an upload).
-- A project adds its own meshes in world/meshes.json: { "oak": { "mesh": "rbxassetid://...", "texture", "size", "initialSize",
-- "licence", "author", "address" } }.
function Mesh.load(path: string?): any
	if path or not data then
		local place = path or HERE .. "/meshes.json"
		if not fs.isFile(place) then
			error(`{place} was not found. It is the list of all meshes and belongs to the world kit.`, 0)
		end
		data = read(place)
		if not path and fs.isFile(HERE .. "/../meshes.json") then
			local own = read(HERE .. "/../meshes.json")
			for id, e in own.meshes or own do
				if type(e) == "table" then
					e.say, e.size, e.fits, e.folder = e.say or `{id}, a mesh of this game`, e.size or { 4, 4, 4 }, e.fits or {}, e.folder or "Props"
					e.family, e.collision, e.from = e.family or "own", if e.collision == "none" then "none" else "box", `own {id}`
					for _, one in e.parts or { e } do
						one.size = one.size or e.size
						one.initialSize = one.initialSize or one.size
					end
					data.packs[e.from] = { name = id, author = e.author or "the makers of this game", licence = e.licence or "own work", address = e.address or "", read = e.read or "" }
					data.meshes[id] = e
				end
			end
		end
	end
	return data
end

local function entry(id: string): any
	local all = Mesh.load().meshes
	local e = all[id]
	if not e then
		local near = {}
		for name in all do
			if string.find(name, id, 1, true) or string.find(id, name, 1, true) or string.sub(name, 1, 4) == string.sub(id, 1, 4) then
				table.insert(near, name)
			end
		end
		table.sort(near)
		error(`There is no mesh "{id}".` .. (if #near > 0 then ` Did you mean: {table.concat(near, ", ", 1, min(#near, 12))}?` else " Mesh.list() gives all of them."), 0)
	end
	return e
end

-- Only a mesh with a number of Roblox that everybody may load can stand in a place. The others wait for an upload ("needs": "upload")
-- or answer only to an account ("open": false): the kit takes its own piece of parts instead.
function Mesh.usable(id: string): boolean
	local known = usable[id]
	if known == nil then
		local e = Mesh.load().meshes[id]
		known = e ~= nil and e.needs == nil and e.open ~= false and not e.whole
		for _, one in if known then e.parts or { e } else {} do
			known = known and (one.mesh == nil or string.match(one.mesh, "^rbxassetid://%d+$") ~= nil)
		end
		usable[id] = known
	end
	return known
end

-- One shape of a form ("clump", "stone", "mountain" ...): its number and the size of its file. which = the first, the second ..., else any.
local forms: { [string]: any } = {}
local function formOf(kind: string): any
	local form = forms[kind]
	if form == nil then
		form = Mesh.load().forms[kind]
		if not form then
			error(`There is no form "{kind}" in meshes.json.`, 0)
		end
		forms[kind] = form
	end
	return form
end
function Mesh.form(kind: string, random: any, which: number?): (string?, any)
	local form = formOf(kind)
	used[form.from] = true
	local one = form.shapes[which or random:whole(1, #form.shapes)]
	return `rbxassetid://{one[1]}`, one[2]
end

-- The corners of every shape of a form, seen from above: { x, z, x, z ... }, 0 is the middle and 0.5 the edge. Only paving stones have them.
function Mesh.outlines(kind: string): { { number } }
	return formOf(kind).outlines
end

-- A MeshPart with what a file must say about it: the size of the mesh file and "collides as a box". CollisionFidelity is never saved.
function Mesh.part(mesh: string, initial: { number }): any
	local part = Instance.new("MeshPart")
	part.MeshId = mesh
	part.InitialSize = Vector3.new(max(initial[1], 0.001), max(initial[2], 0.001), max(initial[3], 0.001))
	part.PhysicalConfigData = BOX
	part.RenderFidelity = Enum.RenderFidelity.Automatic
	return part
end

-- Every piece that fits: { fits = "hearth", family = "low poly", folder = "Plants", open = true, word = "door" }
function Mesh.list(want: any?): { any }
	local w: any, list = want or {}, {}
	for id, e in Mesh.load().meshes do
		if (not w.fits or table.find(e.fits, w.fits)) and (not w.family or e.family == w.family) and (not w.folder or e.folder == w.folder)
			and (w.open == nil or (e.open ~= false) == w.open)
			and (not w.word or string.find(string.lower(id .. " " .. e.say), string.lower(w.word), 1, true)) then
			table.insert(list, { id = id, say = e.say, size = e.size, folder = e.folder, family = e.family, triangles = e.triangles, from = e.from, open = e.open ~= false, usable = Mesh.usable(id) })
		end
	end
	table.sort(list, function(a: any, b: any) return a.id < b.id end)
	return list
end

local function hex(text: string): any
	local ok, color = pcall(Color3.fromHex, text)
	if not ok then
		error(`"{text}" is no colour. Write it like #d8c8a8.`, 0)
	end
	return color
end

local function material(name: string): any
	local ok, item = pcall(function() return Enum.Material[name] end)
	if not ok then
		error(`There is no material "{name}".`, 0)
	end
	return item
end

-- the look of one part: the picture of the pack, a tint over it, or a colour and material of our own
local function dress(part: any, one: any, o: any)
	local surface, texture = one.surface, one.texture
	local own = o.colors and o.colors[one.material or "Plastic"]
	part.Material = material(o.material or one.material or (if one.mesh then "Plastic" else "SmoothPlastic"))
	part.Color = hex(o.color or own or one.color or "#ffffff")
	local variant = o.variant or (not o.material and one.variant) or nil
	if variant then
		local known = Mesh.load().materials[variant]
		if known then
			part.Material = material(known.base) -- a variant shows only on the material it was made from
			part.MaterialVariant = variant
			wanted[variant] = true
		elseif o.variant then
			error(`There is no own material "{variant}" in meshes.json.`, 0)
		end
	end
	local leaves = surface and surface.alpha == "Transparency" -- cut out leaves are nothing without their picture
	local bare = (o.color or o.material or o.variant) and not leaves
	if part.ClassName ~= "MeshPart" or bare then
		return
	end
	local tint = o.tint or (leaves and o.color) or (surface and surface.tint) or nil
	if surface or o.tint then
		if not surface and not texture then
			part.Color = hex(o.tint) -- nothing is painted on it: the colour itself changes
			return
		end
		local look = Instance.new("SurfaceAppearance")
		local maps = surface or { color = texture, alpha = "Overlay" }
		if maps.color then look.ColorMap = maps.color end
		if maps.normal then look.NormalMap = maps.normal end
		if maps.rough then look.RoughnessMap = maps.rough end
		if maps.metal then look.MetalnessMap = maps.metal end
		look.AlphaMode = Enum.AlphaMode[if ALPHA[maps.alpha] then maps.alpha else "Overlay"]
		if tint then
			look.Color = hex(tint)
		end
		look.Parent = part
	elseif texture then
		part.TextureID = texture
	end
end

local function frameOf(cf: { number }, k: number): any
	return CFrame.new(cf[1] * k, cf[2] * k, cf[3] * k, cf[4], cf[5], cf[6], cf[7], cf[8], cf[9], cf[10], cf[11], cf[12])
end

local function invisible(class: string, w: number, h: number, d: number, cf: any, model: any, like: any)
	local part = Instance.new(class)
	part.Name = "Collision"
	part.Size = Vector3.new(max(w, 0.05), max(h, 0.05), max(d, 0.05))
	part.CFrame = cf
	part.Anchored = true
	part.CanTouch = false
	part.Transparency = 1
	part.CastShadow = false
	part.Material = like -- a step on it sounds like the thing it stands for
	part.Parent = model
end

-- Draws the piece into a model. frame is the place of its foot, k its scale.
local function draw(e: any, model: any, frame: any, k: number, o: any): number
	if e.whole then
		error(`This piece has {e.count} parts and is not listed part by part. Insert the pack {e.from} in Studio.`, 0)
	end
	if e.needs then
		error("This piece has no number of Roblox yet: it waits for an upload and would be invisible in a place.", 0)
	end
	local count, solid = 0, o.collide ~= false
	frame = frame * CFrame.Angles(0, rad(e.turn or 0), 0)
	local first: any
	for _, one in e.parts or { e } do
		local size = one.partSize or one.size
		local part = if one.mesh then Mesh.part(one.mesh, one.initialSize) else Instance.new(if one.shape == "Wedge" then "WedgePart" elseif one.shape == "CornerWedge" then "CornerWedgePart" else "Part")
		if one.mesh then
			part.DoubleSided = one.double == true
		elseif one.shape == "Cylinder" or one.shape == "Ball" then
			part.Shape = Enum.PartType[one.shape]
		end
		part.Name = one.name or (if one.mesh then "MeshPart" else part.ClassName)
		dress(part, one, o)
		part.Size = Vector3.new(size[1] * k, size[2] * k, size[3] * k)
		part.CFrame = frame * (if one.cf then frameOf(one.cf, k) else CFrame.new((if e.at then e.at[1] else 0) * k, size[2] / 2 * k, (if e.at then e.at[3] else 0) * k))
		part.Anchored = true
		part.CanTouch = false
		local hit = solid and e.collision == "box"
		part.CanCollide = hit
		part.CanQuery = hit
		if one.transparency then
			part.Transparency = one.transparency
		end
		part.CastShadow = o.shadow ~= false and max(size[1], size[2], size[3]) * k > 1.3 and (one.transparency or 0) < 0.5
		part.Parent = model
		first = first or part
		count += 1
	end
	if solid then
		local like = first.Material
		for _, b in e.boxes or {} do
			invisible("Part", b[4] * k, b[5] * k, b[6] * k, frame * CFrame.new(b[1] * k, b[2] * k, b[3] * k), model, like)
			count += 1
		end
		if e.ramp then
			local s = e.size
			local side = e.ramp % 180 ~= 0
			invisible("WedgePart", (if side then s[3] else s[1]) * k, s[2] * k, (if side then s[1] else s[3]) * k, frame * CFrame.new(0, s[2] / 2 * k, 0) * CFrame.Angles(0, rad(e.ramp), 0), model, like)
			count += 1
		end
	end
	if o.light then
		local spec: any = if type(o.light) == "table" then o.light else {}
		local spot = Instance.new("Attachment")
		spot.Name = "Light"
		spot.CFrame = first.CFrame:Inverse() * (frame * CFrame.new(0, e.size[2] * (spec.at or 0.82) * k, 0))
		spot.Parent = first
		local lamp = Instance.new("PointLight")
		lamp.Color = hex(spec.color or "#ffc27a")
		lamp.Range = spec.range or 22
		lamp.Brightness = spec.brightness or 1.6
		lamp.Shadows = spec.shadows == true
		lamp.Parent = spot
	end
	return count
end

-- One piece as a Model. x, y, z is the middle of its foot; for things that hang (hang = true in the list) it is the hook.
function Mesh.make(id: string, options: Options?): any
	local e, o: any = entry(id), options or {}
	local k = o.scale or 1
	local model = Instance.new("Model")
	model.Name = o.name or string.gsub(string.gsub(id, "%-", " "), "^%l", string.upper)
	local frame = CFrame.new(o.x or 0, (o.y or 0) + (e.y or 0) * k, o.z or 0) * CFrame.Angles(0, rad(o.turn or 0), 0)
	draw(e, model, frame, k, o)
	used[e.from] = true
	if o.parent then
		model.Parent = o.parent
	end
	return model
end

-- The form the world kit wants. In World.luau: local function meshPiece(id) return Mesh.piece(id) end
local pieces: { [string]: any } = {}
function Mesh.piece(id: string): any
	local e = Mesh.load().meshes[id]
	if not e or not Mesh.usable(id) then
		return nil
	end
	pieces[id] = pieces[id] or {
		say = e.say, size = e.size, folder = e.folder, sink = e.sink, stem = e.stem, free = e.free, vary = e.vary, lazy = e.lazy, flat = e.flat,
		pass = e.collision == "none" and not e.boxes and not e.ramp, mesh = true, air = e.hang,
		options = { tint = "a colour over its picture", color = "own colour, no picture", material = "own material", variant = "own material by name", light = "true gives a warm light" },
		make = function(pen: any, given: any)
			local o = given or {}
			local frame = if e.y then pen.frame * CFrame.new(0, e.y * pen.k, 0) else pen.frame
			pen.tally.parts += draw(e, pen.model, frame, pen.k, { tint = o.tint, color = o.color, colors = o.colors, material = o.material, variant = o.variant, light = o.light, collide = o.collide })
			used[e.from] = true
		end,
	}
	return pieces[id]
end

-- Writes own materials (MaterialVariant) into a folder: the ones the pieces so far need, or the ones that are named.
function Mesh.materials(parent: any, names: { string }?): { any }
	local list = names or {}
	if not names then
		for name in wanted do table.insert(list, name) end
		table.sort(list)
	end
	local made = {}
	for _, name in list do
		local m = Mesh.load().materials[name]
		if not m then
			error(`There is no own material "{name}" in meshes.json.`, 0)
		end
		local v = Instance.new("MaterialVariant")
		v.Name = name
		v.BaseMaterial = material(m.base)
		v.StudsPerTile = m.studs
		v.MaterialPattern = Enum.MaterialPattern[m.pattern]
		if m.color then v.ColorMap = m.color end
		if m.normal then v.NormalMap = m.normal end
		if m.rough then v.RoughnessMap = m.rough end
		if m.metal then v.MetalnessMap = m.metal end
		v.Parent = parent
		table.insert(made, v)
	end
	return made
end

-- One line per pack that was used, for CREDITS.md.
function Mesh.credits(): { string }
	local lines = {}
	for key in used do
		local p = Mesh.load().packs[key]
		table.insert(lines, `- {p.name}, by {p.author}. {p.licence} {p.address} (read {p.read})`)
	end
	table.sort(lines)
	return lines
end

return Mesh
