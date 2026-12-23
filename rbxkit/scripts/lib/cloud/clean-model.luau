-- lune run clean-model.luau IN.rbxm OUT.rbxm [keep]      prints one line of JSON
-- Makes a foreign model harmless before it comes into a game: takes out every script and whatever only scripts use, lets go of what
-- moves by itself, and tells what was inside. With "keep" the scripts stay and are only listed; then a person has to read them.
-- It does not judge how the model looks and does not find a mesh or a picture that belongs to somebody else.
local fs = require("@lune/fs")
local process = require("@lune/process")
local roblox = require("@lune/roblox")
local serde = require("@lune/serde")

local source, target, keep = process.args[1], process.args[2], process.args[3] == "keep"
local OUT = { "LuaSourceContainer", "RemoteEvent", "UnreliableRemoteEvent", "RemoteFunction", "BindableEvent", "BindableFunction", "PackageLink", "ObjectValue" }
local WORDS = { "require%s*%(%s*%d", "loadstring", "getfenv", "setfenv", "HttpService", "LoadAsset", "TeleportService", "MarketplaceService", "InsertService", "string%.reverse", "\\%d%d%d?\\%d%d%d?\\%d%d%d?" }

local function nameOf(one: any): string
	local names, at = { one.Name }, one.Parent
	while at do
		table.insert(names, 1, at.Name)
		at = at.Parent
	end
	return table.concat(names, ".")
end

local roots = roblox.deserializeModel(fs.readFile(source))
local scripts, taken, assets, classes, parts = {}, 0, {}, {}, 0
local kept = {}
for _, root in roots do
	local all = root:GetDescendants()
	table.insert(all, 1, root)
	for _, one in all do
		classes[one.ClassName] = (classes[one.ClassName] or 0) + 1
		if one:IsA("LuaSourceContainer") then
			local text, bad, longest = one.Source, {}, 0
			for _, word in WORDS do
				local found = string.match(text, word)
				if found then
					table.insert(bad, found)
				end
			end
			for line in string.gmatch(text, "[^\n]+") do
				longest = math.max(longest, #line)
			end
			if longest > 2000 then
				table.insert(bad, `a line of {longest} letters`)
			end
			table.insert(scripts, { name = nameOf(one), class = one.ClassName, letters = #text, bad = bad })
		elseif one:IsA("BasePart") then
			parts += 1
			if not keep then
				one.Anchored = true
				one.CanTouch = false
				one.CanQuery = one.CanCollide
			end
		end
		for _, property in { "MeshId", "TextureID", "TextureId", "Texture", "SoundId", "Image", "AnimationId", "ColorMap", "NormalMap" } do
			local ok, value = pcall(function()
				return (one :: any)[property]
			end)
			local id = ok and type(value) == "string" and string.match(value, "%d%d%d%d%d+")
			if id then
				assets[id] = one.ClassName .. "." .. property
			end
		end
	end
	-- whatever has to go, from the inside to the outside; a root that is a script goes as a whole
	if not keep then
		local function bad(one: any): boolean
			for _, class in OUT do
				if one:IsA(class) then
					return true
				end
			end
			return false
		end
		for _, one in root:GetDescendants() do
			if one.Parent and bad(one) then
				taken += 1
				one:Destroy()
			end
		end
		if bad(root) then
			taken += 1
		else
			table.insert(kept, root)
		end
	else
		table.insert(kept, root)
	end
end
if #kept > 0 then
	fs.writeFile(target, roblox.serializeModel(kept))
end
local list = {}
for id, use in assets do
	table.insert(list, { id = id, use = use })
end
print(serde.encode("json", { roots = #kept, parts = parts, scripts = scripts, taken = taken, assets = list, classes = classes }))
