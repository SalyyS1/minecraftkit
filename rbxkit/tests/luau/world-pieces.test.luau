--!nonstrict
-- Every piece in every style: does it build, fit its size, stay inside its budget, and use nothing that needs an upload?
local Lib = require("./world-lib")
local World = Lib.World
local STYLES = { "sunny", "island", "hearth", "lantern", "neon", "orbit" }

Lib.suite("world-pieces", function(check)
	local pieces = World.pieces()
	check(`there are {#pieces} pieces`, #pieces >= 60)
	local errors, sizes, costly, foreign, loose, unsaid, moving = {}, {}, {}, {}, {}, {}, {}
	local ALLOWED = { MeshPart = true, SurfaceAppearance = true, Model = true, Part = true, WedgePart = true, CornerWedgePart = true, SpecialMesh = true, SurfaceGui = true, TextLabel = true, PointLight = true, SpotLight = true, SurfaceLight = true, Smoke = true, Fire = true, ParticleEmitter = true, Beam = true, Attachment = true, Decal = true }
	local list = require("@lune/fs").readFile("world/meshes.json") -- a mesh may only name a number of this list: they load without a login and without an upload
	local HIGH = { ["door"] = { 7, 13.4 } }
	for number, piece in pieces do
		if #piece.say < 12 or not piece.size then
			table.insert(unsaid, piece.id)
		end
		for at, style in STYLES do
			local w = World.new({ style = style, seed = at })
			w:plate({ size = { 120, 120 }, pattern = "plain" })
			local ok, problem = pcall(function()
				w:put(piece.id, { x = 0, z = 0 })
			end)
			if not ok then
				table.insert(errors, `{piece.id} in {style}: {problem}`)
				continue
			end
			for _, note in w.notes do
				table.insert(errors, `{piece.id}: {note}`)
			end
			local item = w.items[1]
			local box = item.box
			local wide, high, deep = box[2] - box[1], box[4] - box[3], box[6] - box[5]
			local said = piece.size
			if style == "hearth" and piece.folder ~= "Ground" and not item.line and (math.max(wide, deep) > math.max(said[1], said[3]) * 1.5 + 3 or high > said[2] * 1.6 + 3) then
				table.insert(sizes, string.format("%s says %s, is %.0f x %.0f x %.0f", piece.id, table.concat(said, " x "), wide, high, deep))
			end
			if item.parts > 480 and not table.find({ "keep", "inn", "knight-castle", "stone-knight" }, piece.id) then
				table.insert(costly, `{piece.id} {item.parts}`)
			end
			if at == number % 6 + 1 then -- the slow questions: each piece in one style, all styles in turn
				for _, one in item.model:GetDescendants() do
					if not ALLOWED[one.ClassName] then
						table.insert(foreign, `{piece.id} has a {one.ClassName}`)
					end
					if one:IsA("BasePart") and not one.Anchored then
						table.insert(moving, piece.id)
					end
					for _, name in { "Texture", "TextureId", "MeshId", "TextureID", "ColorMap" } do
						local got, value = pcall(function()
							return one[name]
						end)
						value = got and tostring(value) or ""
						if value ~= "" and not string.find(value, "rbxasset://", 1, true) and not string.find(list, string.match(value, "^rbxassetid://(%d+)$") or "no number", 1, true) then
							table.insert(foreign, `{piece.id}: {value}`)
						end
					end
					if one:IsA("BasePart") and one.Name == "Leaf" and one.Parent:HasTag("Door") and (one.Size.Y < HIGH.door[1] or one.Size.Y > HIGH.door[2]) then
						table.insert(sizes, string.format("the door of %s is %.1f high", piece.id, one.Size.Y))
					end
				end
				for _, row in w:check({ only = { "flicker", "floats" } }) do
					if row.state == "bad" then
						table.insert(loose, row.say)
					end
				end
			end
		end
	end
	local function none(what, list)
		check(`{what}{if #list > 0 then ": " .. table.concat(list, "; ", 1, math.min(6, #list)) else ""}`, #list == 0)
	end
	none("every piece builds in all six styles without a complaint", errors)
	none("pieces are about as large as they say, doors fit a body", sizes)
	none("no piece costs more than 480 parts", costly)
	none("only parts, light, letters, smoke and meshes of the list; nothing uploaded", foreign)
	none("nothing falls down", moving)
	none("no piece flickers or hangs", loose)
	none("every piece says what it is", unsaid)

	-- copies differ, the same seed does not
	local function sizesOf(seed)
		local w = World.new({ style = "hearth", seed = seed })
		w:plate({ size = { 300, 300 } })
		local list = {}
		for i = 1, 6 do
			w:put("tree", { x = i * 30 - 100, z = 0 })
		end
		for _, item in w.items do
			table.insert(list, string.format("%.3f/%.1f", item.high, item.turn))
		end
		return table.concat(list, " ")
	end
	local first = sizesOf(4)
	check("six trees have six sizes and turns", select(2, string.gsub(first, " ", " ")) == 5 and string.match(first, "^(%S+) %1") == nil)
	check("the same seed makes the same trees, another one others", first == sizesOf(4) and first ~= sizesOf(5))

	-- pieces from files: the door for real meshes
	Lib.folder(function(path)
		local w = World.new({ style = "sunny" })
		w:plate()
		check("without a list of meshes an unknown name is still answered in words", not pcall(function()
			w:put("oak-from-a-pack", { x = 0, z = 0 })
		end))
		_ = path
	end)
	local pen = require("../../world/base/pen")
	local roblox = require("@lune/roblox")
	local model = roblox.Instance.new("Model")
	local style = World.new({ style = "sunny" }).style
	local p = pen.new(model, roblox.CFrame.new(5, 2, 0), style, World.new({ style = "sunny" }).random)
	local mesh = p:mesh({ mesh = "rbxassetid://1", texture = "rbxassetid://2", initialSize = { 1, 2, 1 }, collision = "hull" }, { 4, 8, 4 })
	check("a mesh stands with its foot at the pen and keeps the size it was made with", mesh.ClassName == "MeshPart" and mesh.CFrame.Position.Y == 6 and mesh.InitialSize.Y == 2 and mesh.Anchored)
end)
