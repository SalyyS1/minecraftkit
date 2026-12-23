--!nonstrict
-- What scene.luau does not say about meshes: the tint and the cut out edges of a SurfaceAppearance, and meshes seen from both sides.
--
--   lune run rbxkit/scripts/lib/look/surfaces PLACE.rbxl OUT        writes OUT/surfaces.json
--
-- A list of { id of the mesh, x, y, z, tint "rrggbb" or "", cut, both }. scene.mjs lays it over the parts of the scene:
-- the same mesh at the same place is the same part.
local fs, process, roblox = require("@lune/fs"), require("@lune/process"), require("@lune/roblox")

local source, out = process.args[1], process.args[2]
local whole = string.find(source, "%.rbxlx?$") ~= nil
local roots = if whole then { roblox.deserializePlace(fs.readFile(source)):GetService("Workspace") } else roblox.deserializeModel(fs.readFile(source))

local function get(item: any, key: string): any
	local ok, value = pcall(function()
		return item[key]
	end)
	return if ok then value else nil
end

local rows = {}
local function look(item: any)
	if item.ClassName == "MeshPart" then
		local tint, cut = "", 0
		for _, child in item:GetChildren() do
			if child.ClassName == "SurfaceAppearance" then
				local color, alpha = get(child, "Color"), get(child, "AlphaMode")
				tint = if color then color:ToHex() else ""
				cut = if alpha and alpha.Name == "Transparency" then 1 else 0
			end
		end
		local both = if get(item, "DoubleSided") == true then 1 else 0
		if cut == 1 or both == 1 or (tint ~= "" and string.lower(tint) ~= "ffffff") then
			local p = item.CFrame.Position
			table.insert(rows, string.format('["%s",%.2f,%.2f,%.2f,"%s",%d,%d]', string.gsub(tostring(item.MeshId), '[^%w:/%.%?=_%-]', ""), p.X, p.Y, p.Z, tint, cut, both))
		end
	end
	for _, child in item:GetChildren() do
		look(child)
	end
end
for _, root in roots do
	look(root)
end
fs.writeFile(out .. "/surfaces.json", "[" .. table.concat(rows, ",\n") .. "]\n")
