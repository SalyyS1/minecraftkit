--!nonstrict
-- THE SCENE FILE: everything a picture, a world check or a play test has to know about a place, as plain JSON.
--
--   lune run rbxkit/scripts/luau/scene PLACE.rbxl OUT        writes OUT/scene.json and OUT/voxels.bin
--   lune run rbxkit/scripts/luau/scene MODEL.rbxm OUT        the same for one model, without light and terrain
--
-- Colours are 0 to 1 (as Color3), angles are degrees, lengths are studs. Keys that would hold the usual value are left
-- out; the usual value stands in brackets. Keys may be added later, never renamed. Lists are never null, only empty.
--
-- format, version         "rbxkit-scene", 1
-- parts[]  every BasePart of Workspace, also invisible ones
--   id                    number, counts from 1; the other lists point to it
--   n, path, cls          name, names from Workspace joined by "/" (World/Plants/Tree/Leaves), class
--   g                     id of the nearest Model around it, see groups [0]
--   k                     block wedge corner cylinder ball truss head mesh; a cylinder lies along its x axis,
--                         mesh is something uploaded or a union: only its box is known
--   s                     size { x, y, z } as it is seen, a SpecialMesh is counted in; box: the solid size when it differs
--   c                     CFrame as 12 numbers: x y z, then the rotation row by row, as CFrame:GetComponents() gives them
--   rgb, m, mv            colour, name of the material, name of the MaterialVariant [none]
--   t, r, sh              transparency 0 to 1, reflectance 0 to 1, casts a shadow (true or false)
--   anchored, collide     true or false;   touch, query  only written when false
--   surf                  { Top = "Studs" } faces of plastic that are not smooth [none]
--   mesh, tex             only for k = mesh: id of the shape and of its picture ("rbxassetid://123"); the triangles lie, when somebody put
--                         them there, in gen/meshes/123.bin and gen/meshes/123.png of the project, see scripts/lib/look/meshes.mjs [none]
--   tags, attr            list of tags [none], attributes [none]
-- groups[]  every Model, and every other thing with tags or attributes that is no part (folders, attachments)
--   id, n, path, cls, tags, attr   as above, own numbering;  c  pivot;  parts  how many parts are in it;  g  outer Model [0]
--   lo, hi                corners of the box around its visible parts, when it has any
-- lights[]                k PointLight SpotLight SurfaceLight, part, path, p place, d direction, rgb, b brightness, r range,
--                         angle, face, shadows (true or false)
-- emit[]  particles that are switched on: k ParticleEmitter Fire Smoke Sparkles, part, path, c middle of the box, s its size,
--                         face, rate, life, speed { lo, hi }, spread { x, y }, accel, drag, size and t { time, value, spread } lists,
--                         rgb { time, r, g, b } list, glow (LightEmission), tex, rot, spin { lo, hi }, squash, bright
-- beam[]                  path, p0, p1, t0, t1 (pulls of the curve), w0, w1, rgb, t, glow, tex, texLength, texSpeed, face (looks at the camera)
-- text[]  one entry per SurfaceGui or BillboardGui that is switched on
--   k                     surface or billboard;  path, part;  face  of the part;  say  all its words in one line
--   p, u, v               middle, direction to the right and up as a reader sees them (billboards turn to the camera: only p)
--   size, px              width and height in studs and in canvas pixels;  top  drawn over everything;  glow  0 lit by the world, 1 own light
--   items[]               back to front, in canvas pixels:  k box, text or image;  x y w h;  rgb, t;  round (corner radius);  turn
--                         line { rgb, t, w };  text: say, font, bold, px (letter height), ax ay (Left Center Right, Top Center Bottom), wrap;  image: tex
-- decal[]                 k Decal or Texture, part, face, tex, rgb, t, tile { u, v } in studs for a Texture
-- prompt[]                path, part, p, action, object, key, hold, far
-- lighting                time (hours), latitude, brightness, ambient, outdoor, exposure, shiftTop, shiftBottom, diffuse, specular
--                         (EnvironmentDiffuseScale, -SpecularScale), shadows, softness, style, quality, technology, fog { rgb, near, far },
--                         atmosphere { density offset color decay glare haze }, sky { bk dn ft lf rt up sun moon stars bodies },
--                         clouds { cover density rgb }, bloom { intensity size threshold }, rays { intensity spread },
--                         colors[] { brightness contrast saturation tint }, focus { far near distance radius }, blur, grading
--                         Things that are missing or switched off in the place are missing here too.
-- terrain                 only with terrain: file "voxels.bin", bytes, lo and hi (studs, whole chunks), colors { Grass = rgb ... },
--                         water { rgb t reflect wave speed }, grass (blades wanted), grassLength
-- settings                walkSpeed, jumpHeight, gravity, fallen (FallenPartsDestroyHeight), zoom
-- counts                  parts, instances, texts, lights
--
-- voxels.bin is Terrain.SmoothGrid exactly as the place holds it (description: rbx-dom pull request 444): 4 studs a voxel,
-- chunks of 32 x 32 x 32. scripts/lib/look/terrain.mjs reads it for Node: ground height, material, water.
-- What this file does not do: it changes nothing, loads nothing from the network and does not judge.
local fs, process, roblox = require("@lune/fs"), require("@lune/process"), require("@lune/roblox")

local source, out = process.args[1], process.args[2]
if not source or not out then
	error("usage: lune run scene PLACE.rbxl OUT_FOLDER", 0)
end
local blob = fs.readFile(source)
local isPlace = string.find(source, "%.rbxlx?$") ~= nil
local game: any = if isPlace then roblox.deserializePlace(blob) else nil
local roots: { any } = if game then { game:GetService("Workspace") } else roblox.deserializeModel(blob)

---------------------------------------------------------------- small helpers
local floor, format, concat, find = math.floor, string.format, table.concat, string.find
local rawtry = pcall
local function read(item: any, name: string): any
	return item[name]
end
local function get(item: any, name: string, usual: any?): any
	local ok, value = rawtry(read, item, name)
	if ok and value ~= nil then
		return value
	end
	return usual
end
local function n3(v: number): string
	if v ~= v or v == math.huge or v == -math.huge then
		return "0"
	end
	local r = floor(v * 1000 + 0.5) / 1000
	return if r == 0 then "0" else tostring(r)
end
local function n5(v: number): string
	local r = floor(v * 100000 + 0.5) / 100000
	return if r == 0 then "0" else tostring(r)
end
local ESCAPE = { ['"'] = '\\"', ["\\"] = "\\\\", ["\n"] = "\\n", ["\r"] = "\\r", ["\t"] = "\\t", ["\b"] = "\\b", ["\f"] = "\\f" }
local known: { [string]: string } = {}
local function str(text: string): string
	local done = known[text]
	if done then
		return done
	end
	local safe = text
	if utf8.len(safe) == nil then
		safe = string.gsub(safe, "[\128-\255]", "?")
	end
	safe = '"' .. string.gsub(safe, '[%c"\\]', function(c)
		return ESCAPE[c] or format("\\u%04x", string.byte(c))
	end) .. '"'
	known[text] = safe
	return safe
end
local function rgb(c: any): string
	return "[" .. n3(c.R) .. "," .. n3(c.G) .. "," .. n3(c.B) .. "]"
end
local function xyz(v: any): string
	return "[" .. n3(v.X) .. "," .. n3(v.Y) .. "," .. n3(v.Z) .. "]"
end
local function place(cf: any): string
	local x, y, z, a, b, c, d, e, f, g, h, i = cf:GetComponents()
	return "[" .. n3(x) .. "," .. n3(y) .. "," .. n3(z) .. "," .. n5(a) .. "," .. n5(b) .. "," .. n5(c) .. "," .. n5(d) .. "," .. n5(e) .. "," .. n5(f) .. "," .. n5(g) .. "," .. n5(h) .. "," .. n5(i) .. "]"
end
local function bool(v: any): string
	return if v then "true" else "false"
end
local function list(rows: { string }): string
	return "[" .. concat(rows, ",") .. "]"
end
local function object(rows: { string }): string
	return "{" .. concat(rows, ",") .. "}"
end
local function key(name: string, value: string): string
	return '"' .. name .. '":' .. value
end

-- Any attribute value as JSON. Things without a plain form become text.
local function plain(v: any): string
	local kind = typeof(v)
	if kind == "string" then
		return str(v)
	elseif kind == "number" then
		return n3(v)
	elseif kind == "boolean" then
		return bool(v)
	elseif kind == "Color3" then
		return rgb(v)
	elseif kind == "Vector3" then
		return xyz(v)
	elseif kind == "Vector2" then
		return "[" .. n3(v.X) .. "," .. n3(v.Y) .. "]"
	elseif kind == "CFrame" then
		return place(v)
	elseif kind == "NumberRange" then
		return "[" .. n3(v.Min) .. "," .. n3(v.Max) .. "]"
	elseif kind == "EnumItem" then
		return str(v.Name)
	elseif kind == "BrickColor" then
		return rgb(v.Color)
	end
	return str(tostring(v))
end
local function marks(item: any, row: { string })
	local tags = item:GetTags()
	if #tags > 0 then
		local words = {}
		for i, tag in tags do
			words[i] = str(tag)
		end
		row[#row + 1] = key("tags", list(words))
	end
	local attributes = item:GetAttributes()
	if next(attributes) ~= nil then
		local names, words = {}, {}
		for name in attributes do
			names[#names + 1] = name
		end
		table.sort(names)
		for i, name in names do
			words[i] = str(name) .. ":" .. plain(attributes[name])
		end
		row[#row + 1] = key("attr", object(words))
	end
	return #tags > 0 or next(attributes) ~= nil
end
local function numbers(sequence: any): string -- NumberSequence
	local rows = {}
	for i, k in sequence.Keypoints do
		rows[i] = "[" .. n3(k.Time) .. "," .. n3(k.Value) .. (if k.Envelope ~= 0 then "," .. n3(k.Envelope) else "") .. "]"
	end
	return list(rows)
end
local function colours(sequence: any): string -- ColorSequence
	local rows = {}
	for i, k in sequence.Keypoints do
		rows[i] = "[" .. n3(k.Time) .. "," .. n3(k.Value.R) .. "," .. n3(k.Value.G) .. "," .. n3(k.Value.B) .. "]"
	end
	return list(rows)
end
local function range(v: any): string
	return "[" .. n3(v.Min) .. "," .. n3(v.Max) .. "]"
end
local function name(v: any): string
	return if v then v.Name else ""
end
-- Pictures: an old text property or a new Content value.
local function picture(item: any, property: string): string
	local v = get(item, property)
	if type(v) == "string" and v ~= "" then
		return v
	end
	v = get(item, property .. "Content")
	local uri = v and get(v, "Uri")
	return if type(uri) == "string" then uri else ""
end

---------------------------------------------------------------- lists that are filled while walking through the place
local parts, groups, lights, emitters, beams, texts, decals, prompts = {}, {}, {}, {}, {}, {}, {}, {}
local idOf: { [any]: number } = {}
local boxes: { any } = {} -- per group: corners and count
local owners: { number } = {} -- per group: the Model around it
local later: { any } = {} -- guis, beams: need the ids of other parts
local terrain: any
local instances = 0

local CFrame, Vector3 = roblox.CFrame, roblox.Vector3
local SHAPE = { Ball = "ball", Cylinder = "cylinder", Block = "block", Wedge = "wedge", CornerWedge = "corner" }
local MESH = { Sphere = "ball", Cylinder = "cylinder", Head = "head", Brick = "block", Wedge = "wedge", Torso = "block", CornerWedge = "corner", FileMesh = "mesh" }
local PLAIN_SURFACE = { Smooth = true, SmoothNoOutlines = true }
local SIDES = { "Top", "Bottom", "Left", "Right", "Front", "Back" }
local CLASS = {
	Part = true, WedgePart = true, CornerWedgePart = true, MeshPart = true, UnionOperation = true, NegateOperation = true, IntersectOperation = true,
	TrussPart = true, SpawnLocation = true, Seat = true, VehicleSeat = true, PartOperation = true, FlagStand = true, Platform = true, SkateboardPlatform = true,
}
-- Directions of a face: out of the part, to the right and up for somebody who looks at it.
local FACE = {
	Front = { Vector3.new(0, 0, -1), Vector3.new(-1, 0, 0), Vector3.new(0, 1, 0) },
	Back = { Vector3.new(0, 0, 1), Vector3.new(1, 0, 0), Vector3.new(0, 1, 0) },
	Right = { Vector3.new(1, 0, 0), Vector3.new(0, 0, -1), Vector3.new(0, 1, 0) },
	Left = { Vector3.new(-1, 0, 0), Vector3.new(0, 0, 1), Vector3.new(0, 1, 0) },
	Top = { Vector3.new(0, 1, 0), Vector3.new(0, 0, -1), Vector3.new(-1, 0, 0) },
	Bottom = { Vector3.new(0, -1, 0), Vector3.new(0, 0, -1), Vector3.new(1, 0, 0) },
}

local function addLight(item: any, part: any, partId: number, path: string)
	if not get(item, "Enabled", true) then
		return
	end
	local kind, at, cf = item.ClassName, item.Parent, part.CFrame
	if at.ClassName == "Attachment" then
		cf = cf * get(at, "CFrame", CFrame.new())
	end
	local spot, far = cf.Position, get(item, "Range", 8)
	local row = { key("k", str(kind)), key("part", tostring(partId)), key("path", str(path)), "", key("rgb", rgb(item.Color)), key("b", n3(get(item, "Brightness", 1))), key("r", n3(far)), key("shadows", bool(get(item, "Shadows", false))) }
	if kind ~= "PointLight" then
		local face = name(get(item, "Face")) or "Front"
		local out3 = (FACE :: any)[face][1]
		local d = cf:VectorToWorldSpace(out3)
		if at.ClassName ~= "Attachment" then
			local s = part.Size
			spot = spot + d * (math.abs(out3.X * s.X + out3.Y * s.Y + out3.Z * s.Z) / 2)
			if kind == "SurfaceLight" then
				local right, up = (FACE :: any)[face][2], (FACE :: any)[face][3]
				row[#row + 1] = key("size", "[" .. n3(math.abs(right:Dot(s))) .. "," .. n3(math.abs(up:Dot(s))) .. "]")
			end
		end
		row[#row + 1] = key("d", xyz(d))
		row[#row + 1] = key("angle", n3(get(item, "Angle", 90)))
		row[#row + 1] = key("face", str(face))
	end
	row[4] = key("p", xyz(spot))
	lights[#lights + 1] = object(row)
end

local function addEmitter(item: any, part: any, partId: number, path: string)
	if not get(item, "Enabled", true) then
		return
	end
	local kind, at = item.ClassName, item.Parent
	local cf, size = part.CFrame, part.Size
	if at.ClassName == "Attachment" then
		cf, size = cf * get(at, "CFrame", CFrame.new()), Vector3.new(0, 0, 0)
	end
	local row = { key("k", str(kind)), key("part", tostring(partId)), key("path", str(path)), key("c", place(cf)), key("s", xyz(size)) }
	local function add(k: string, v: string)
		row[#row + 1] = key(k, v)
	end
	if kind == "ParticleEmitter" then
		add("face", str(name(get(item, "EmissionDirection"))))
		add("rate", n3(get(item, "Rate", 20)))
		add("life", range(item.Lifetime))
		add("speed", range(item.Speed))
		local spread = get(item, "SpreadAngle")
		add("spread", if spread then "[" .. n3(spread.X) .. "," .. n3(spread.Y) .. "]" else "[0,0]")
		add("accel", xyz(get(item, "Acceleration", Vector3.new())))
		add("drag", n3(get(item, "Drag", 0)))
		add("size", numbers(item.Size))
		add("t", numbers(item.Transparency))
		add("rgb", colours(item.Color))
		add("glow", n3(get(item, "LightEmission", 0)))
		add("lit", n3(get(item, "LightInfluence", 1)))
		add("bright", n3(get(item, "Brightness", 1)))
		add("tex", str(picture(item, "Texture")))
		add("rot", range(item.Rotation))
		add("spin", range(item.RotSpeed))
		add("z", n3(get(item, "ZOffset", 0)))
		local squash = get(item, "Squash")
		if squash then
			add("squash", numbers(squash))
		end
		add("turn", str(name(get(item, "Orientation"))))
		add("shape", str(name(get(item, "Shape"))))
	elseif kind == "Fire" then
		add("size", "[[0," .. n3(get(item, "Size", 5)) .. "]]")
		add("heat", n3(get(item, "Heat", 9)))
		add("rgb", "[[0," .. string.sub(rgb(item.Color), 2, -2) .. "],[1," .. string.sub(rgb(item.SecondaryColor), 2, -2) .. "]]")
	elseif kind == "Smoke" then
		add("size", "[[0," .. n3(get(item, "Size", 1)) .. "]]")
		add("rise", n3(get(item, "RiseVelocity", 1)))
		add("opacity", n3(get(item, "Opacity", 0.5)))
		add("rgb", "[[0," .. string.sub(rgb(item.Color), 2, -2) .. "]]")
	else
		add("rgb", "[[0," .. string.sub(rgb(get(item, "SparkleColor", roblox.Color3.new(0.6, 0.1, 1))), 2, -2) .. "]]")
	end
	emitters[#emitters + 1] = object(row)
end

local function meshOf(item: any, kids: { any }): any
	for _, child in kids do
		local c = child.ClassName
		if c == "SpecialMesh" or c == "BlockMesh" or c == "CylinderMesh" or c == "FileMesh" then
			return child
		end
	end
	return nil
end

local LIGHT = { PointLight = true, SpotLight = true, SurfaceLight = true }
local EMIT = { ParticleEmitter = true, Fire = true, Smoke = true, Sparkles = true }
-- Classes that can never lead to something visible, so nobody has to ask them for tags.
local SKIP = { Script = true, LocalScript = true, ModuleScript = true, Camera = true }

local function walk(item: any, path: string, model: number, part: any, partId: number)
	local class = item.ClassName
	instances += 1
	if class == "Terrain" then
		terrain = item
		return
	end
	local kids = item:GetChildren()
	if CLASS[class] or (part == nil and item:IsA("BasePart")) then
		local id = #parts + 1
		part, partId = item, id
		idOf[item] = id
		local cf, size = item.CFrame, item.Size
		local kind = if class == "Part" or class == "SpawnLocation" or class == "Seat" then SHAPE[name(get(item, "Shape"))] or "block"
			elseif class == "WedgePart" then "wedge"
			elseif class == "CornerWedgePart" then "corner"
			elseif class == "TrussPart" then "truss"
			elseif class == "MeshPart" or class == "UnionOperation" or class == "NegateOperation" or class == "IntersectOperation" or class == "PartOperation" then "mesh"
			else "block"
		local seen, seenPlace = size, cf
		local special = #kids > 0 and meshOf(item, kids)
		if special then
			local scale = get(special, "Scale", Vector3.new(1, 1, 1))
			kind = if special.ClassName == "BlockMesh" then "block" elseif special.ClassName == "CylinderMesh" then "upright" else MESH[name(get(special, "MeshType"))] or kind
			if kind ~= "mesh" then
				seen = Vector3.new(size.X * scale.X, size.Y * scale.Y, size.Z * scale.Z)
			end
			local offset = get(special, "Offset")
			if offset and (offset.X ~= 0 or offset.Y ~= 0 or offset.Z ~= 0) then
				seenPlace = cf * CFrame.new(offset)
			end
			if kind == "upright" then -- the old CylinderMesh stands along y: turn it so that it reads as a cylinder along x
				kind = "cylinder"
				seen = Vector3.new(seen.Y, seen.X, seen.Z)
				seenPlace = seenPlace * CFrame.Angles(0, 0, math.pi / 2)
			end
		end
		local t = item.Transparency
		local material = name(item.Material)
		local row = {
			'{"id":' .. id, key("n", str(item.Name)), key("path", str(path)), key("cls", str(class)), key("k", '"' .. kind .. '"'), key("s", xyz(seen)), key("c", place(seenPlace)),
			key("rgb", rgb(item.Color)), key("m", str(material)), key("t", n3(t)), key("r", n3(item.Reflectance)),
			key("sh", bool(item.CastShadow)), key("anchored", bool(item.Anchored)), key("collide", bool(item.CanCollide)),
		}
		if special and kind ~= "mesh" and (seen.X ~= size.X or seen.Y ~= size.Y or seen.Z ~= size.Z) then
			row[#row + 1] = key("box", xyz(size))
		end
		if model > 0 then
			row[#row + 1] = key("g", tostring(model))
		end
		if not item.CanTouch then
			row[#row + 1] = '"touch":false'
		end
		if not item.CanQuery then
			row[#row + 1] = '"query":false'
		end
		if kind == "mesh" then
			local shape = picture(if special then special else item, "MeshId")
			local paint = picture(if special then special else item, if special then "TextureId" else "TextureID")
			for _, child in kids do -- a SurfaceAppearance covers the simple picture
				if child.ClassName == "SurfaceAppearance" then
					local own = picture(child, "ColorMap")
					paint = if own ~= "" then own else paint
				end
			end
			if shape ~= "" then
				row[#row + 1] = key("mesh", str(shape))
			end
			if paint ~= "" then
				row[#row + 1] = key("tex", str(paint))
			end
		end
		local variant = get(item, "MaterialVariant", "")
		if variant ~= "" then
			row[#row + 1] = key("mv", str(variant))
		end
		local surfaces
		if t < 0.98 and (material == "Plastic" or material == "SmoothPlastic") then -- studs are only seen on plastic
			for _, side in SIDES do
				local surface = name(get(item, side .. "Surface"))
				if surface ~= "" and not PLAIN_SURFACE[surface] then
					surfaces = surfaces or {}
					surfaces[#surfaces + 1] = key(side, str(surface))
				end
			end
		end
		if surfaces then
			row[#row + 1] = key("surf", object(surfaces))
		end
		marks(item, row)
		parts[id] = concat(row, ",") .. "}"
		-- boxes of all Models around it, from the visible size
		local around = model
		while around > 0 do
			local b = boxes[around]
			b.count += 1
			if t < 0.98 then
				local x, y, z, a1, a2, a3, a4, a5, a6, a7, a8, a9 = seenPlace:GetComponents()
				local hx, hy, hz = seen.X / 2, seen.Y / 2, seen.Z / 2
				local ex = math.abs(a1) * hx + math.abs(a2) * hy + math.abs(a3) * hz
				local ey = math.abs(a4) * hx + math.abs(a5) * hy + math.abs(a6) * hz
				local ez = math.abs(a7) * hx + math.abs(a8) * hy + math.abs(a9) * hz
				b.x0, b.y0, b.z0 = math.min(b.x0, x - ex), math.min(b.y0, y - ey), math.min(b.z0, z - ez)
				b.x1, b.y1, b.z1 = math.max(b.x1, x + ex), math.max(b.y1, y + ey), math.max(b.z1, z + ez)
			end
			around = owners[around]
		end
	elseif LIGHT[class] then
		if part then
			addLight(item, part, partId, path)
		end
	elseif EMIT[class] then
		if part then
			addEmitter(item, part, partId, path)
		end
	elseif class == "SurfaceGui" or class == "BillboardGui" or class == "Beam" then
		later[#later + 1] = { item, path, part }
		if class ~= "Beam" then
			for _, inside in item:GetDescendants() do
				instances += 1
			end
			return
		end
	elseif class == "Decal" or class == "Texture" then
		if part and get(item, "Transparency", 0) < 0.98 then
			local tile = if class == "Texture" then "," .. key("tile", "[" .. n3(get(item, "StudsPerTileU", 2)) .. "," .. n3(get(item, "StudsPerTileV", 2)) .. "]") else ""
			decals[#decals + 1] = "{" .. key("k", str(class)) .. "," .. key("part", tostring(partId)) .. "," .. key("face", str(name(get(item, "Face")))) .. ","
				.. key("tex", str(picture(item, "Texture"))) .. "," .. key("rgb", rgb(get(item, "Color3", roblox.Color3.new(1, 1, 1)))) .. "," .. key("t", n3(get(item, "Transparency", 0))) .. tile .. "}"
		end
	elseif class == "ProximityPrompt" then
		if part and get(item, "Enabled", true) then
			prompts[#prompts + 1] = object({
				key("path", str(path)), key("part", tostring(partId)), key("p", xyz(part.CFrame.Position)), key("action", str(get(item, "ActionText", ""))), key("object", str(get(item, "ObjectText", ""))),
				key("key", str(name(get(item, "KeyboardKeyCode")))), key("hold", n3(get(item, "HoldDuration", 0))), key("far", n3(get(item, "MaxActivationDistance", 10))),
			})
		end
	elseif not SKIP[class] then
		local row = { "", key("n", str(item.Name)), key("path", str(path)), key("cls", str(class)) }
		local marked = marks(item, row)
		if class == "Model" or class == "Actor" or class == "WorldModel" or marked then
			local id = #groups + 1
			row[1] = '{"id":' .. id
			if model > 0 then
				row[#row + 1] = key("g", tostring(model))
			end
			boxes[id] = { x0 = math.huge, y0 = math.huge, z0 = math.huge, x1 = -math.huge, y1 = -math.huge, z1 = -math.huge, count = 0, item = item, part = part }
			owners[id] = model
			groups[id] = row
			if class ~= "Attachment" then
				model = id
			end
		end
	end
	for _, child in kids do
		walk(child, path .. "/" .. child.Name, model, part, partId)
	end
end

for _, root in roots do
	if isPlace then
		for _, child in root:GetChildren() do
			walk(child, child.Name, 0, nil, 0)
		end
	else
		walk(root, root.Name, 0, nil, 0)
	end
end

for id, row in groups do
	local b = boxes[id]
	local item = b.item
	local pivot
	if item.ClassName == "Attachment" and b.part then
		pivot = b.part.CFrame * get(item, "CFrame", CFrame.new())
	else
		local first = get(item, "PrimaryPart")
		pivot = if first then first.CFrame else get(item, "WorldPivotData") or get(item, "WorldPivot")
	end
	row[#row + 1] = key("parts", tostring(b.count))
	if b.x0 <= b.x1 then
		row[#row + 1] = key("lo", "[" .. n3(b.x0) .. "," .. n3(b.y0) .. "," .. n3(b.z0) .. "]")
		row[#row + 1] = key("hi", "[" .. n3(b.x1) .. "," .. n3(b.y1) .. "," .. n3(b.z1) .. "]")
	end
	if typeof(pivot) == "CFrame" and not (pivot.X == 0 and pivot.Y == 0 and pivot.Z == 0 and b.count > 0) then
		row[#row + 1] = key("c", place(pivot))
	elseif b.x0 <= b.x1 then
		row[#row + 1] = key("c", place(CFrame.new((b.x0 + b.x1) / 2, (b.y0 + b.y1) / 2, (b.z0 + b.z1) / 2)))
	end
	groups[id] = concat(row, ",") .. "}"
end

---------------------------------------------------------------- guis: a small layout of our own, good enough for signs
local GUI = { Frame = true, TextLabel = true, TextButton = true, TextBox = true, ImageLabel = true, ImageButton = true, ScrollingFrame = true, CanvasGroup = true, ViewportFrame = true, VideoFrame = true }
local function fontOf(item: any): (string, boolean)
	local font = get(item, "FontFace")
	if font then
		local family = string.match(tostring(get(font, "Family", "")), "([%w_%-]+)%.json$") or tostring(get(font, "Family", ""))
		local weight = name(get(font, "Weight"))
		return family, weight == "Bold" or weight == "ExtraBold" or weight == "Heavy" or weight == "SemiBold"
	end
	return name(get(item, "Font")), false
end
local function layout(gui: any, w: number, h: number): ({ string }, { string })
	local items, words = {}, {}
	local function visit(parent: any, x: number, y: number, pw: number, ph: number, fade: number, scale: number)
		local list2, grid, padding
		local kids = {}
		for i, child in parent:GetChildren() do
			local c = child.ClassName
			if c == "UIListLayout" then
				list2 = child
			elseif c == "UIGridLayout" then
				grid = child
			elseif c == "UIPadding" then
				padding = child
			elseif GUI[c] and get(child, "Visible", true) then
				kids[#kids + 1] = { child, get(child, "LayoutOrder", 0), get(child, "ZIndex", 1), i }
			end
		end
		if padding then
			local function side(p: string, whole: number): number
				local d = get(padding, p)
				return if d then d.Scale * whole + d.Offset * scale else 0
			end
			local l, r, t, b = side("PaddingLeft", pw), side("PaddingRight", pw), side("PaddingTop", ph), side("PaddingBottom", ph)
			x, y, pw, ph = x + l, y + t, pw - l - r, ph - t - b
		end
		local flow = list2 or grid
		table.sort(kids, function(a, b)
			if flow then
				return if a[2] ~= b[2] then a[2] < b[2] else a[4] < b[4]
			end
			return if a[3] ~= b[3] then a[3] < b[3] else a[4] < b[4]
		end)
		local spots = {}
		for i, kid in kids do
			local child = kid[1]
			local size, at, anchor = child.Size, child.Position, get(child, "AnchorPoint")
			local cw, ch = size.X.Scale * pw + size.X.Offset * scale, size.Y.Scale * ph + size.Y.Offset * scale
			local own = 1
			for _, limit in child:GetChildren() do
				local c = limit.ClassName
				if c == "UIAspectRatioConstraint" then
					local ratio = get(limit, "AspectRatio", 1)
					if cw / math.max(ch, 1e-6) > ratio then
						cw = ch * ratio
					else
						ch = cw / ratio
					end
				elseif c == "UISizeConstraint" then
					local lo, hi = get(limit, "MinSize"), get(limit, "MaxSize")
					if lo and hi then
						cw, ch = math.clamp(cw, lo.X, math.max(lo.X, hi.X)), math.clamp(ch, lo.Y, math.max(lo.Y, hi.Y))
					end
				elseif c == "UIScale" then
					own = get(limit, "Scale", 1)
				end
			end
			cw, ch = cw * own, ch * own
			local ax, ay = if anchor then anchor.X else 0, if anchor then anchor.Y else 0
			spots[i] = { x + at.X.Scale * pw + at.X.Offset * scale - ax * cw, y + at.Y.Scale * ph + at.Y.Offset * scale - ay * ch, cw, ch, own }
		end
		if list2 then
			local across = name(get(list2, "FillDirection")) == "Horizontal"
			local gap = get(list2, "Padding")
			local space = if gap then gap.Scale * (if across then pw else ph) + gap.Offset * scale else 0
			local total = -space
			for _, s in spots do
				total += (if across then s[3] else s[4]) + space
			end
			local hx, vy = name(get(list2, "HorizontalAlignment")), name(get(list2, "VerticalAlignment"))
			local cx = if not across or hx == "Left" then x elseif hx == "Right" then x + pw - total else x + (pw - total) / 2
			local cy = if across or vy == "Top" then y elseif vy == "Bottom" then y + ph - total else y + (ph - total) / 2
			for _, s in spots do
				if across then
					s[1], s[2] = cx, if vy == "Top" then y elseif vy == "Bottom" then y + ph - s[4] else y + (ph - s[4]) / 2
					cx += s[3] + space
				else
					s[1], s[2] = if hx == "Left" then x elseif hx == "Right" then x + pw - s[3] else x + (pw - s[3]) / 2, cy
					cy += s[4] + space
				end
			end
		elseif grid then
			local cell, gap = get(grid, "CellSize"), get(grid, "CellPadding")
			local cw, ch = cell.X.Scale * pw + cell.X.Offset * scale, cell.Y.Scale * ph + cell.Y.Offset * scale
			local gx, gy = gap.X.Scale * pw + gap.X.Offset * scale, gap.Y.Scale * ph + gap.Y.Offset * scale
			local columns = math.max(1, floor((pw + gx) / math.max(cw + gx, 1)))
			for i, s in spots do
				s[1], s[2], s[3], s[4] = x + ((i - 1) % columns) * (cw + gx), y + floor((i - 1) / columns) * (ch + gy), cw, ch
			end
		end
		for i, kid in kids do
			local child, s = kid[1], spots[i]
			local class = child.ClassName
			local round, line = 0, nil
			for _, extra in child:GetChildren() do
				local c = extra.ClassName
				if c == "UICorner" then
					local r = get(extra, "CornerRadius")
					round = if r then r.Scale * math.min(s[3], s[4]) + r.Offset * scale else 8
				elseif c == "UIStroke" and get(extra, "Enabled", true) then
					line = extra
				end
			end
			local clear = 1 - (1 - fade) * (1 - (if class == "CanvasGroup" then get(child, "GroupTransparency", 0) else 0))
			local isText = class == "TextLabel" or class == "TextButton" or class == "TextBox"
			local border = line and (not isText or name(get(line, "ApplyStrokeMode")) == "Border")
			local corner = key("x", n3(s[1])) .. "," .. key("y", n3(s[2])) .. "," .. key("w", n3(s[3])) .. "," .. key("h", n3(s[4]))
			local turn = get(child, "Rotation", 0)
			if turn ~= 0 then
				corner ..= "," .. key("turn", n3(turn))
			end
			local function stroke(): string
				return "," .. key("line", "{" .. key("rgb", rgb(get(line, "Color"))) .. "," .. key("t", n3(1 - (1 - clear) * (1 - get(line, "Transparency", 0)))) .. "," .. key("w", n3(get(line, "Thickness", 1) * scale)) .. "}")
			end
			local ground = 1 - (1 - clear) * (1 - get(child, "BackgroundTransparency", 0))
			if ground < 0.98 or border then
				items[#items + 1] = "{" .. key("k", '"box"') .. "," .. corner .. "," .. key("rgb", rgb(child.BackgroundColor3)) .. "," .. key("t", n3(ground)) .. (if round > 0 then "," .. key("round", n3(round)) else "") .. (if border then stroke() else "") .. "}"
			end
			if class == "ImageLabel" or class == "ImageButton" then
				local tex = picture(child, "Image")
				if tex ~= "" then
					items[#items + 1] = "{" .. key("k", '"image"') .. "," .. corner .. "," .. key("rgb", rgb(get(child, "ImageColor3", roblox.Color3.new(1, 1, 1)))) .. "," .. key("t", n3(1 - (1 - clear) * (1 - get(child, "ImageTransparency", 0)))) .. "," .. key("tex", str(tex)) .. "}"
				end
			elseif isText then
				local say = get(child, "Text", "")
				if class == "TextBox" and say == "" then
					say = get(child, "PlaceholderText", "")
				end
				if get(child, "RichText", false) then
					say = string.gsub(string.gsub(say, "<br%s*/?>", "\n"), "<[^<>]*>", "")
					say = string.gsub(string.gsub(string.gsub(say, "&lt;", "<"), "&gt;", ">"), "&amp;", "&")
				end
				local t = 1 - (1 - clear) * (1 - get(child, "TextTransparency", 0))
				if say ~= "" and t < 0.98 then
					words[#words + 1] = (string.gsub(say, "%s+", " "))
					local family, bold = fontOf(child)
					local scaled = get(child, "TextScaled", false)
					local tall = if scaled then 0 else get(child, "TextSize", 14) * scale
					local most = 0
					for _, limit in child:GetChildren() do
						if limit.ClassName == "UITextSizeConstraint" then
							most = get(limit, "MaxTextSize", 0) * scale
						elseif limit.ClassName == "UIPadding" and scaled then
							local function side(p: string, whole: number): number
								local d = get(limit, p)
								return if d then d.Scale * whole + d.Offset * scale else 0
							end
							local l, r, t2, b = side("PaddingLeft", s[3]), side("PaddingRight", s[3]), side("PaddingTop", s[4]), side("PaddingBottom", s[4])
							corner = key("x", n3(s[1] + l)) .. "," .. key("y", n3(s[2] + t2)) .. "," .. key("w", n3(s[3] - l - r)) .. "," .. key("h", n3(s[4] - t2 - b))
						end
					end
					items[#items + 1] = "{" .. key("k", '"text"') .. "," .. corner .. "," .. key("say", str(say)) .. "," .. key("rgb", rgb(child.TextColor3)) .. "," .. key("t", n3(t)) .. "," .. key("font", str(family)) .. "," .. key("bold", bool(bold))
						.. "," .. key("px", n3(tall)) .. (if most > 0 then "," .. key("most", n3(most)) else "") .. "," .. key("ax", str(name(get(child, "TextXAlignment")))) .. "," .. key("ay", str(name(get(child, "TextYAlignment"))))
						.. "," .. key("wrap", bool(scaled or get(child, "TextWrapped", false))) .. (if line and not border then stroke()
							elseif get(child, "TextStrokeTransparency", 1) < 0.98 then "," .. key("line", "{" .. key("rgb", rgb(child.TextStrokeColor3)) .. "," .. key("t", n3(get(child, "TextStrokeTransparency", 1))) .. "," .. key("w", "1") .. "}")
							else "") .. "}"
				end
			end
			visit(child, s[1], s[2], s[3], s[4], clear, scale * s[5])
		end
	end
	visit(gui, 0, 0, w, h, 0, 1)
	return items, words
end

local function addGui(gui: any, path: string, part: any)
	if not get(gui, "Enabled", true) then
		return
	end
	local board = get(gui, "Adornee")
	local extra = CFrame.new()
	if board and board.ClassName == "Attachment" then
		extra = get(board, "CFrame", extra)
		board = board.Parent
	elseif not board and gui.Parent and gui.Parent.ClassName == "Attachment" then
		extra = get(gui.Parent, "CFrame", extra)
	end
	if board and board.ClassName == "Model" then
		board = get(board, "PrimaryPart") or board:FindFirstChildWhichIsA("BasePart", true)
	end
	board = board or part
	if not board or not idOf[board] then
		return
	end
	local cf, size = board.CFrame, board.Size
	local row = { "", key("path", str(path)), key("part", tostring(idOf[board])) }
	local w, h, px, py
	if gui.ClassName == "SurfaceGui" then
		local face = name(get(gui, "Face"))
		local dirs = (FACE :: any)[if face == "" then "Front" else face]
		w, h = math.abs(dirs[2]:Dot(size)), math.abs(dirs[3]:Dot(size))
		local depth = math.abs(dirs[1]:Dot(size)) / 2 + get(gui, "ZOffset", 0) * 0
		if name(get(gui, "SizingMode")) == "PixelsPerStud" then
			local dense = get(gui, "PixelsPerStud", 50)
			px, py = w * dense, h * dense
		else
			local canvas = get(gui, "CanvasSize")
			px, py = if canvas then canvas.X else 800, if canvas then canvas.Y else 600
		end
		row[1] = key("k", '"surface"')
		row[#row + 1] = key("face", str(if face == "" then "Front" else face))
		row[#row + 1] = key("p", xyz((cf * CFrame.new(dirs[1] * depth)).Position))
		row[#row + 1] = key("u", xyz(cf:VectorToWorldSpace(dirs[2])))
		row[#row + 1] = key("v", xyz(cf:VectorToWorldSpace(dirs[3])))
	else
		local want = gui.Size
		local dense = 50 -- a billboard has studs (scale) and screen pixels (offset); on a picture 50 pixels stand for a stud
		w, h = want.X.Scale + want.X.Offset / dense, want.Y.Scale + want.Y.Offset / dense
		px, py = w * dense, h * dense
		local lift = get(gui, "StudsOffset", Vector3.new()) + get(gui, "StudsOffsetWorldSpace", Vector3.new()) + get(gui, "ExtentsOffset", Vector3.new()) * (size / 2) + get(gui, "ExtentsOffsetWorldSpace", Vector3.new()) * (size / 2)
		local shift = get(gui, "SizeOffset")
		local at = (cf * extra).Position + lift + Vector3.new(0, if shift then shift.Y * h else 0, 0)
		row[1] = key("k", '"billboard"')
		row[#row + 1] = key("p", xyz(at))
		local far = get(gui, "MaxDistance", 0)
		if far > 0 and far < 1e6 then
			row[#row + 1] = key("far", n3(far))
		end
	end
	if w * h <= 0 or px < 1 or py < 1 then
		return
	end
	local items, words = layout(gui, px, py)
	row[1] = "{" .. row[1]
	row[#row + 1] = key("size", "[" .. n3(w) .. "," .. n3(h) .. "]")
	row[#row + 1] = key("px", "[" .. n3(px) .. "," .. n3(py) .. "]")
	row[#row + 1] = key("top", bool(get(gui, "AlwaysOnTop", false)))
	row[#row + 1] = key("glow", n3(1 - get(gui, "LightInfluence", 1)))
	row[#row + 1] = key("say", str(concat(words, " | ")))
	row[#row + 1] = key("items", list(items))
	texts[#texts + 1] = concat(row, ",") .. "}"
end

if game then -- guis that lie in StarterGui and are shown on a part of the world
	local ok, starter = pcall(function()
		return game:GetService("StarterGui")
	end)
	for _, item in if ok and starter then starter:GetDescendants() else {} do
		if (item.ClassName == "SurfaceGui" or item.ClassName == "BillboardGui") and get(item, "Adornee") then
			later[#later + 1] = { item, "StarterGui/" .. item.Name, nil }
		end
	end
end
for _, entry in later do
	local item, path, part = entry[1], entry[2], entry[3]
	if item.ClassName ~= "Beam" then
		addGui(item, path, part)
	elseif get(item, "Enabled", true) then
		local a, b = get(item, "Attachment0"), get(item, "Attachment1")
		local pa, pb = a and a.Parent, b and b.Parent
		if pa and pb and idOf[pa] and idOf[pb] then
			local ca, cb = pa.CFrame * get(a, "CFrame", CFrame.new()), pb.CFrame * get(b, "CFrame", CFrame.new())
			beams[#beams + 1] = object({
				key("path", str(path)), key("p0", xyz(ca.Position)), key("p1", xyz(cb.Position)), key("t0", xyz(ca:VectorToWorldSpace(Vector3.new(get(item, "CurveSize0", 0), 0, 0)))),
				key("t1", xyz(cb:VectorToWorldSpace(Vector3.new(get(item, "CurveSize1", 0), 0, 0)))), key("w0", n3(get(item, "Width0", 1))), key("w1", n3(get(item, "Width1", 1))),
				key("up", xyz(ca:VectorToWorldSpace(Vector3.new(0, 1, 0)))), key("rgb", colours(item.Color)), key("t", numbers(item.Transparency)), key("glow", n3(get(item, "LightEmission", 0))), key("bright", n3(get(item, "Brightness", 1))),
				key("tex", str(picture(item, "Texture"))), key("texLength", n3(get(item, "TextureLength", 1))), key("texMode", str(name(get(item, "TextureMode")))), key("texSpeed", n3(get(item, "TextureSpeed", 1))),
				key("face", bool(get(item, "FaceCamera", false))), key("segments", n3(get(item, "Segments", 10))),
			})
		end
	end
end

---------------------------------------------------------------- light
local function hours(L: any): number
	local clock = get(L, "ClockTime")
	local text = get(L, "TimeOfDay")
	local h, m, s = string.match(if type(text) == "string" then text else "", "^(%-?%d+):(%d+):(%d+)")
	local fromText = if h then (tonumber(h) :: number) + (tonumber(m) :: number) / 60 + (tonumber(s) :: number) / 3600 else nil
	-- Rojo writes ClockTime, Studio writes TimeOfDay; the one that is missing in the file shows its usual value 14.
	if type(clock) == "number" and (fromText == nil or fromText == 14) then
		return clock
	end
	return fromText or 14
end
local lighting = "{}"
local settings = "{}"
if game then
	local L = game:GetService("Lighting")
	local row = {
		key("time", n3(hours(L))), key("latitude", n3(get(L, "GeographicLatitude", 0))), key("brightness", n3(get(L, "Brightness", 1))), key("ambient", rgb(L.Ambient)), key("outdoor", rgb(L.OutdoorAmbient)),
		key("exposure", n3(get(L, "ExposureCompensation", 0))), key("shiftTop", rgb(L.ColorShift_Top)), key("shiftBottom", rgb(L.ColorShift_Bottom)), key("diffuse", n3(get(L, "EnvironmentDiffuseScale", 0))),
		key("specular", n3(get(L, "EnvironmentSpecularScale", 0))), key("shadows", bool(get(L, "GlobalShadows", false))), key("softness", n3(get(L, "ShadowSoftness", 0.5))), key("style", str(name(get(L, "LightingStyle")))),
		key("quality", bool(get(L, "PrioritizeLightingQuality", false))), key("technology", str(name(get(L, "Technology")))),
		key("fog", "{" .. key("rgb", rgb(L.FogColor)) .. "," .. key("near", n3(get(L, "FogStart", 0))) .. "," .. key("far", n3(get(L, "FogEnd", 100000))) .. "}"),
	}
	local colorRows = {}
	local seen = {}
	for _, e in L:GetChildren() do
		local c = e.ClassName
		local on = get(e, "Enabled", true)
		if c == "ColorCorrectionEffect" then
			if on then
				colorRows[#colorRows + 1] = object({ key("brightness", n3(get(e, "Brightness", 0))), key("contrast", n3(get(e, "Contrast", 0))), key("saturation", n3(get(e, "Saturation", 0))), key("tint", rgb(e.TintColor)) })
			end
		elseif not seen[c] and on then
			seen[c] = true
			if c == "Atmosphere" then
				row[#row + 1] = key("atmosphere", object({ key("density", n3(get(e, "Density", 0.395))), key("offset", n3(get(e, "Offset", 0))), key("color", rgb(e.Color)), key("decay", rgb(e.Decay)), key("glare", n3(get(e, "Glare", 0))), key("haze", n3(get(e, "Haze", 0))) }))
			elseif c == "Sky" then
				row[#row + 1] = key("sky", object({
					key("bk", str(picture(e, "SkyboxBk"))), key("dn", str(picture(e, "SkyboxDn"))), key("ft", str(picture(e, "SkyboxFt"))), key("lf", str(picture(e, "SkyboxLf"))), key("rt", str(picture(e, "SkyboxRt"))), key("up", str(picture(e, "SkyboxUp"))),
					key("sun", n3(get(e, "SunAngularSize", 21))), key("moon", n3(get(e, "MoonAngularSize", 11))), key("stars", n3(get(e, "StarCount", 3000))), key("bodies", bool(get(e, "CelestialBodiesShown", true))),
				}))
			elseif c == "BloomEffect" then
				row[#row + 1] = key("bloom", object({ key("intensity", n3(get(e, "Intensity", 1))), key("size", n3(get(e, "Size", 24))), key("threshold", n3(get(e, "Threshold", 0.95))) }))
			elseif c == "SunRaysEffect" then
				row[#row + 1] = key("rays", object({ key("intensity", n3(get(e, "Intensity", 0.25))), key("spread", n3(get(e, "Spread", 1))) }))
			elseif c == "DepthOfFieldEffect" then
				row[#row + 1] = key("focus", object({ key("far", n3(get(e, "FarIntensity", 0.75))), key("near", n3(get(e, "NearIntensity", 0.75))), key("distance", n3(get(e, "FocusDistance", 0.05))), key("radius", n3(get(e, "InFocusRadius", 10))) }))
			elseif c == "BlurEffect" then
				row[#row + 1] = key("blur", n3(get(e, "Size", 24)))
			elseif c == "ColorGradingEffect" then
				row[#row + 1] = key("grading", str(name(get(e, "TonemapperPreset"))))
			end
		end
	end
	row[#row + 1] = key("colors", list(colorRows))
	local clouds = terrain and terrain:FindFirstChildOfClass("Clouds")
	if clouds and get(clouds, "Enabled", true) then
		row[#row + 1] = key("clouds", object({ key("cover", n3(get(clouds, "Cover", 0.5))), key("density", n3(get(clouds, "Density", 0.7))), key("rgb", rgb(clouds.Color)) }))
	end
	lighting = object(row)
	local W, P = game:GetService("Workspace"), game:GetService("StarterPlayer")
	settings = object({
		key("walkSpeed", n3(get(P, "CharacterWalkSpeed", 16))), key("jumpHeight", n3(if get(P, "CharacterUseJumpPower", false) then get(P, "CharacterJumpPower", 50) ^ 2 / 2 / get(W, "Gravity", 196.2) else get(P, "CharacterJumpHeight", 7.2))),
		key("gravity", n3(get(W, "Gravity", 196.2))), key("fallen", n3(get(W, "FallenPartsDestroyHeight", -500))), key("zoom", n3(get(P, "CameraMaxZoomDistance", 128))),
	})
end

---------------------------------------------------------------- terrain
local land = ""
fs.writeDir(out)
if terrain then
	local grid = get(terrain, "SmoothGrid")
	if type(grid) == "string" and #grid > 14 then
		-- Walk through the runs once: only the corners of the chunks are wanted here.
		local b, size = buffer.fromstring(grid), #grid
		local u8 = buffer.readu8
		local at, cx, cy, cz = 2, 0, 0, 0
		local lo, hi = { math.huge, math.huge, math.huge }, { -math.huge, -math.huge, -math.huge }
		local function axis(i: number): number
			local v = u8(b, at + i) * 16777216 + u8(b, at + i + 3) * 65536 + u8(b, at + i + 6) * 256 + u8(b, at + i + 9)
			return if v >= 2147483648 then v - 4294967296 else v
		end
		while at + 12 < size do
			cx, cy, cz = cx + axis(0), cy + axis(1), cz + axis(2)
			at += 12
			local i = 0
			while i < 32768 and at < size do
				local flag = u8(b, at)
				at += 1
				if bit32.band(flag, 64) ~= 0 then
					at += 1
				end
				if flag >= 128 then
					local c = u8(b, at)
					at += 1
					if c == 0 then
						at += 1
						i += 1
					else
						i += c + 1
					end
				else
					i += 1
				end
			end
			for k, v in { cx, cy, cz } do
				lo[k], hi[k] = math.min(lo[k], v), math.max(hi[k], v)
			end
		end
		fs.writeFile(out .. "/voxels.bin", grid)
		local colorRows = {}
		for _, m in { "Grass", "Slate", "Concrete", "Brick", "Sand", "WoodPlanks", "Rock", "Glacier", "Snow", "Sandstone", "Mud", "Basalt", "Ground", "CrackedLava", "Asphalt", "Cobblestone", "Ice", "LeafyGrass", "Salt", "Limestone", "Pavement" } do
			local ok, c = pcall(function()
				return terrain:GetMaterialColor((roblox.Enum.Material :: any)[m])
			end)
			if ok and c then
				colorRows[#colorRows + 1] = key(m, rgb(c))
			end
		end
		land = "," .. key("terrain", object({
			key("file", '"voxels.bin"'), key("bytes", tostring(size)), key("lo", "[" .. lo[1] * 128 .. "," .. lo[2] * 128 .. "," .. lo[3] * 128 .. "]"), key("hi", "[" .. (hi[1] + 1) * 128 .. "," .. (hi[2] + 1) * 128 .. "," .. (hi[3] + 1) * 128 .. "]"),
			key("colors", object(colorRows)),
			key("water", object({ key("rgb", rgb(terrain.WaterColor)), key("t", n3(get(terrain, "WaterTransparency", 0.3))), key("reflect", n3(get(terrain, "WaterReflectance", 1))), key("wave", n3(get(terrain, "WaterWaveSize", 0.15))), key("speed", n3(get(terrain, "WaterWaveSpeed", 10))) })),
			key("grass", bool(get(terrain, "Decoration", false))), key("grassLength", n3(get(terrain, "GrassLength", 0.7))),
		}))
	end
end

fs.writeFile(out .. "/scene.json", concat({
	'{"format":"rbxkit-scene","version":1,', key("place", str(string.match(source, "[^/\\]+$") or source)),
	',\n"parts":[\n', concat(parts, ",\n"), '\n],\n"groups":[\n', concat(groups :: any, ",\n"), '\n],\n"lights":[\n', concat(lights, ",\n"), '\n],\n"emit":[\n', concat(emitters, ",\n"), '\n],\n"beam":[\n', concat(beams, ",\n"),
	'\n],\n"text":[\n', concat(texts, ",\n"), '\n],\n"decal":[\n', concat(decals, ",\n"), '\n],\n"prompt":[\n', concat(prompts, ",\n"), '\n],\n"lighting":', lighting, ',\n"settings":', settings, land,
	',\n"counts":', object({ key("parts", tostring(#parts)), key("instances", tostring(instances)), key("texts", tostring(#texts)), key("lights", tostring(#lights)) }), "}\n",
}))
print(`{#parts} parts, {#groups} models, {#lights} lights, {#texts} signs, {#emitters + #beams} effects, terrain {land ~= ""}`)
