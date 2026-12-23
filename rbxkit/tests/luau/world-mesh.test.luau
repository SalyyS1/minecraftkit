--!nonstrict
-- The one road for meshes: the list, what can stand in a place today, what a file must say about a mesh, and worlds without any.
local fs, serde = require("@lune/fs"), require("@lune/serde")
local Lib = require("./world-lib")
local World = Lib.World
local Mesh = require("../../world/mesh")

Lib.suite("world-mesh", function(check, plant)
	local all, near = serde.decode("json", fs.readFile("data/meshes.json")), serde.decode("json", fs.readFile("world/meshes.json"))
	local many, wrong, unnamed = 0, {}, {}
	for id, e in all.meshes do
		local can = not e.needs and e.open ~= false and not e.whole
		if can ~= (near.meshes[id] ~= nil) then
			table.insert(wrong, id)
		end
		if e.needs and (string.sub(id, 1, 4) == "cc0-") ~= (string.sub(all.packs[e.from].licence, 1, 3) == "CC0") then
			table.insert(unnamed, id)
		end
		if not all.packs[e.from] or #all.packs[e.from].licence < 3 or #all.packs[e.from].address < 8 then
			table.insert(wrong, id .. " has no pack with licence and address")
		end
		many += if can then 1 else 0
	end
	check(`{many} meshes can stand in a place, and exactly these travel into a project: {table.concat(wrong, ", ", 1, math.min(5, #wrong))}`, many > 300 and #wrong == 0)
	check(`what waits for an upload is called cc0- when it is CC0, and only then: {table.concat(unnamed, ", ")}`, #unnamed == 0)
	local text = fs.readFile("world/meshes.json")
	check("the guide says how many there are", string.find(fs.readFile("references/world-building.md"), `{many} pieces that Roblox gives away`, 1, true) ~= nil)
	check("no address of a file that lies in no installation of Roblox", not string.find(text, "rbxasset://", 1, true) and not string.find(fs.readFile("data/meshes.json"), "rbxasset://", 1, true))

	-- what the file of a place must say about a mesh
	local w = World.new({ style = "hearth", seed = 2 })
	w:plate({ size = { 200, 200 }, pattern = "plain" })
	local tree = w:put("tree-round", { x = 10, z = 0, tint = "#DFFFB4" }):FindFirstChildWhichIsA("MeshPart")
	check("a mesh knows the size of its file and collides as a box", tree and tree.InitialSize.X > 1 and string.find(tree.PhysicalConfigData, "BLOCK", 1, true) ~= nil)
	check("a tint lies over the picture", tree:FindFirstChildWhichIsA("SurfaceAppearance") ~= nil)
	check("the pieces of a style take the meshes of its finish", w:put("crate", { x = -20, z = 0 }):FindFirstChildWhichIsA("MeshPart") ~= nil)
	-- a mesh without a number falls back to the piece of parts
	w.style.finish.crate = { "cc0-crate", "cc0-cardboard-box" }
	local crate = w:put("crate", { x = -40, z = 0 })
	check("a mesh that waits for an upload gives way to the piece of parts", crate:FindFirstChildWhichIsA("MeshPart") == nil and #crate:GetChildren() > 0)
	plant("a mesh that waits for an upload is put by its name", not pcall(function()
		w:put("cc0-townhouse", { x = 40, z = 0 })
	end))
	plant("a form that is in no list", not pcall(Mesh.form, "no such form", w.row))

	local names = {}
	for _, id in { "sunny", "island", "hearth", "lantern", "neon", "orbit" } do
		for piece, list in serde.decode("json", fs.readFile(`styles/{id}/world.json`)).finish or {} do
			for _, one in if #list > 0 then list else { list } do
				if not all.meshes[if type(one) == "table" then one.is else one] then
					table.insert(names, `{id}: {piece}`)
				end
			end
		end
	end
	check(`every finish names meshes that exist: {table.concat(names, ", ")}`, #names == 0)

	-- without meshes: the same words make the same place of parts
	local bare = World.new({ style = "hearth", seed = 2, finish = false })
	bare:compose("village")
	local meshes = 0
	for _, part in bare.root:GetDescendants() do
		meshes += if part.ClassName == "MeshPart" then 1 else 0
	end
	check("finish = false makes a whole village without one mesh", meshes == 0 and #bare.items > 60)
	check("the packs that were used can be named", #Mesh.credits() >= 2)
end)
