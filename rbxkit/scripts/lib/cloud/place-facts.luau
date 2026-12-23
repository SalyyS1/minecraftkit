-- lune run place-facts.luau PLACE.rbxl      prints one line of JSON: what lies in a place or model file, counted by class.
-- Used by "rbx publish" (what changes, what the upload cannot update) and by "rbx find check" (scripts inside of a free model).
local fs = require("@lune/fs")
local process = require("@lune/process")
local roblox = require("@lune/roblox")
local serde = require("@lune/serde")

local path = process.args[1]
local data = fs.readFile(path)
local isModel = string.match(path, "%.rbxmx?$") ~= nil
local all = {}
if isModel then
	for _, root in roblox.deserializeModel(data) do
		table.insert(all, root)
		for _, child in root:GetDescendants() do
			table.insert(all, child)
		end
	end
else
	all = roblox.deserializePlace(data):GetDescendants()
end

local classes, scripts = {}, {}
for _, one in all do
	classes[one.ClassName] = (classes[one.ClassName] or 0) + 1
	if one:IsA("LuaSourceContainer") then
		local names, at = { one.Name }, one.Parent
		while at and at.ClassName ~= "DataModel" do
			table.insert(names, 1, at.Name)
			at = at.Parent
		end
		table.insert(scripts, { path = table.concat(names, "."), class = one.ClassName, length = #one.Source })
	end
end
local parts = 0
for class, count in classes do
	if class == "Part" or class == "MeshPart" or class == "WedgePart" or class == "CornerWedgePart" or class == "UnionOperation" or class == "TrussPart" or class == "SpawnLocation" or class == "Seat" or class == "VehicleSeat" then
		parts += count
	end
end
print(serde.encode("json", { all = #all, parts = parts, classes = classes, scripts = scripts }))
