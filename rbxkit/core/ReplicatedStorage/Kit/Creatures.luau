--!strict
-- @part creatures | makes the finished creatures of the kit (cat in a parcel, gull with a sock, crab in a teapot ...) and things to hold | needs
--
--	local cat = Creatures.make("postcat")                       -- a Model: pivot at the feet, looking to -Z, size as it was drawn
--	local small = Creatures.make("potling", { size = 0.8 })
--	Creatures.names()                                           -- all; Creatures.names(true) only the things to hold (fish, lantern ...)
--	Creatures.use("postcat", { texture = "rbxassetid://1", meshes = { Head = "rbxassetid://2", ... } })     -- once they are uploaded
--
-- In a game nobody calls this directly: People.placeAsync puts one into the world, Figures.make draws one on the device,
-- Motion.on(model) moves it. Without uploads a creature stands there in eggs, cans and boxes: the same animal at once.
-- One invisible part `Root` stands still or is moved; everything else hangs on joints. It makes no sound and decides nothing.
local LIST = require("./Client/Lists/Creatures")

export type Options = { size: number?, name: string? }
type Finish = { texture: string?, meshes: { [string]: string } }

local Creatures = {}
local finish: { [string]: Finish } = {}

local function vec(list: { number }?): Vector3
	return if list then Vector3.new(list[1], list[2], list[3]) else Vector3.zero
end

local function turn(rot: { number }?): CFrame
	return if rot then CFrame.Angles(math.rad(rot[1]), math.rad(rot[2]), math.rad(rot[3])) else CFrame.identity
end

local function part(name: string, size: Vector3, at: CFrame, colour: string?, material: string?, transparency: number?): Part
	local made = Instance.new("Part")
	made.Name, made.Size, made.CFrame = name, Vector3.new(math.max(size.X, 0.05), math.max(size.Y, 0.05), math.max(size.Z, 0.05)), at
	made.CanCollide, made.CanTouch, made.CanQuery, made.Massless = false, false, false, true
	made.TopSurface, made.BottomSurface = Enum.SurfaceType.Smooth, Enum.SurfaceType.Smooth
	made.Material, made.Transparency = (Enum.Material :: any)[material or "SmoothPlastic"], transparency or 0
	if colour then
		made.Color = Color3.fromHex(colour)
	end
	return made
end

local function shaped(made: Part, kind: Enum.MeshType): Part
	local mesh = Instance.new("SpecialMesh")
	mesh.MeshType, mesh.Parent = kind, made
	return made
end

-- One simple solid of the version without uploads: an egg, a box, a can, or a pill (a can with two eggs at its ends).
local function solid(shape: any, scale: number, material: string?, transparency: number?): { Part }
	local moved = CFrame.identity
	for _, way in shape.moved or {} do -- a group of solids that was moved as a whole, the inner one first
		moved = CFrame.new(vec(way.at)) * turn(way.rot) * moved
	end
	local function add(size: Vector3, at: CFrame): Part
		local place = moved * at
		return part("Part", size * scale, CFrame.new(place.Position * scale) * place.Rotation, shape.colour, material, transparency)
	end
	local size, at = vec(shape.size), CFrame.new(vec(shape.at)) * turn(shape.rot)
	if shape.kind == "egg" then
		return { shaped(add(size, at), Enum.MeshType.Sphere) }
	elseif shape.kind == "can" then
		local wide = if shape.r1 then shape.r1 + shape.r2 else size.X
		return { shaped(add(Vector3.new(size.Y, wide, wide), at * CFrame.Angles(0, 0, math.pi / 2)), Enum.MeshType.Cylinder) }
	elseif shape.kind == "pill" then
		local a, b, r1, r2 = vec(shape.a), vec(shape.b), shape.r1, shape.r2
		local way, thick = b - a, math.max(r1, r2)
		local long = way.Magnitude
		local middle = CFrame.lookAt(a + way / 2, b + Vector3.new(0, 1e-4, 1e-4))
		if long < thick * 1.6 or math.abs(r1 - r2) > thick * 0.45 then
			return { shaped(add(Vector3.new(thick * 2, thick * 2, long + r1 + r2), middle), Enum.MeshType.Sphere) }
		end
		return {
			shaped(add(Vector3.new(long, r1 + r2, r1 + r2), middle * CFrame.Angles(0, math.pi / 2, 0)), Enum.MeshType.Cylinder),
			shaped(add(Vector3.one * r1 * 2, CFrame.new(a)), Enum.MeshType.Sphere),
			shaped(add(Vector3.one * r2 * 2, CFrame.new(b)), Enum.MeshType.Sphere),
		}
	end
	return { add(size, at) }
end

local function hang(class: "Motor6D" | "Weld", name: string, up: BasePart, down: BasePart, at: CFrame)
	local joint = Instance.new(class) :: any
	joint.Name, joint.Part0, joint.Part1 = name, up, down
	joint.C0, joint.C1 = up.CFrame:Inverse() * at, down.CFrame:Inverse() * at
	joint.Parent = down
end

function Creatures.has(id: string): boolean
	return LIST[id] ~= nil
end

-- What the list knows about it: title, says, height, motion, poses.
function Creatures.about(id: string): any
	return LIST[id]
end

function Creatures.names(things: boolean?): { string }
	local names = {}
	for id, one in LIST do
		if (one.thing == true) == (things == true) then
			table.insert(names, id)
		end
	end
	table.sort(names)
	return names
end

-- The numbers of the uploaded meshes and of the painted picture. Every creature made after this call is the smooth one.
function Creatures.use(id: string, new: Finish)
	finish[id] = new
end

function Creatures.make(id: string, options: Options?): Model
	local rig = LIST[id]
	if not rig then
		error(`There is no creature "{id}". There are: {table.concat(Creatures.names(), ", ")}`, 2)
	end
	local o: Options = options or {}
	local scale = o.size or 1
	local own: Finish? = finish[id] or rig.ids
	local model = Instance.new("Model")
	model.Name = o.name or rig.title or id
	local root = part("Root", Vector3.one * scale, CFrame.new(0, scale / 2, 0), nil, nil, 1)
	root.Anchored, root.CastShadow, root.PivotOffset, root.Parent = true, false, CFrame.new(0, -scale / 2, 0), model
	model.PrimaryPart = root
	local pieces: { [string]: BasePart } = {}
	for _, piece in rig.pieces do
		local up = pieces[piece.parent or ""] or root
		local main: BasePart? = nil
		local mesh = own and own.meshes[piece.name]
		if mesh then
			local smooth = part(piece.name, vec(piece.size) * scale, CFrame.new(vec(piece.centre) * scale), nil, piece.material, piece.transparency)
			local form = shaped(smooth, Enum.MeshType.FileMesh):FindFirstChildOfClass("SpecialMesh") :: SpecialMesh -- can be set while the game runs, a MeshPart cannot
			form.MeshId, form.TextureId, form.Scale = mesh, (own :: Finish).texture or "", Vector3.one * scale
			smooth.Parent = model
			main = smooth
		else
			for _, shape in piece.plain or {} do
				for _, one in solid(shape, scale, piece.material, piece.transparency) do
					local first = main
					if first then
						one.Parent = first
						hang("Weld", "Weld", first, one, one.CFrame)
					else
						one.Name, one.Parent = piece.name, model
						main = one
					end
				end
			end
		end
		if main then
			pieces[piece.name] = main
			hang("Motor6D", piece.name, up, main, CFrame.new(vec(piece.pivot) * scale))
			if piece.hidden then
				main.Transparency = 1
			end
		else
			pieces[piece.name] = up -- nothing to see of it in the simple version
		end
	end
	for _, eye in rig.eyes or {} do
		local at = CFrame.new(vec(eye.at) * scale) * turn(eye.rot)
		local ball = shaped(part(eye.name, vec(eye.size) * scale, at, eye.colour, if eye.glow then "Neon" else nil), Enum.MeshType.Sphere)
		ball.CastShadow, ball.Parent = false, pieces[eye.on]
		hang("Weld", "Weld", pieces[eye.on], ball, at)
	end
	for _, light in rig.lights or {} do
		local at, lamp = Instance.new("Attachment"), Instance.new("PointLight")
		at.CFrame = pieces[light.on].CFrame:Inverse() * CFrame.new(vec(light.at) * scale)
		lamp.Color, lamp.Range, lamp.Brightness = Color3.fromHex(light.colour), light.range * scale, light.brightness
		lamp.Parent, at.Parent = at, pieces[light.on]
	end
	model:SetAttribute("Creature", id)
	model:SetAttribute("Height", rig.height * scale)
	return model
end

return Creatures
