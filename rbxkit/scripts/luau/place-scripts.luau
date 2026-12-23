--!nonstrict
-- The scripts of a finished place or model, out as files and back in. rbx scripts starts it, see scripts/commands/scripts.mjs.
--
--   lune run scripts/luau/place-scripts take PLACE.rbxl FOLDER            FOLDER/files/... and FOLDER/list.json
--   lune run scripts/luau/place-scripts put PLACE.rbxl FOLDER NEW.rbxl    writes NEW.rbxl and reads it again; PLACE is only read
--
-- A script is found again by its number among all things of the file, so the place has to be the very one it was taken from; the command
-- compares the checksum. Nothing but the text of scripts is touched. One line of JSON on standard output says what was done.
local fs = require("@lune/fs")
local process = require("@lune/process")
local roblox = require("@lune/roblox")
local serde = require("@lune/serde")

local what, from, folder, to = process.args[1], process.args[2], process.args[3], process.args[4]
local model = string.find(from, "%.rbxmx?$") ~= nil

-- Everything in the file, always in the same order
local function read(path: string): (any, { any })
	local data = fs.readFile(path)
	local place = if model then roblox.deserializeModel(data) else roblox.deserializePlace(data)
	if not model then
		return place, place:GetDescendants()
	end
	local all = {}
	for _, root in place do
		table.insert(all, root)
		for _, one in root:GetDescendants() do
			table.insert(all, one)
		end
	end
	return place, all
end

local function isScript(one: any): boolean
	return one:IsA("LuaSourceContainer")
end

local function pathOf(one: any): { string }
	local path = {}
	while one and one.ClassName ~= "DataModel" do
		table.insert(path, 1, one.Name)
		one = one.Parent
	end
	return path
end

if what == "take" then
	local _, all = read(from)
	local list = {}
	for number, one in all do
		if isScript(one) then
			local ok, context = pcall(function()
				return one.RunContext.Name
			end)
			table.insert(list, { number = number, path = pathOf(one), class = one.ClassName, context = if ok then context else nil, source = one.Source })
		end
	end
	print(serde.encode("json", { things = #all, scripts = list }))
else
	local place, all = read(from)
	local list = serde.decode("json", fs.readFile(`{folder}/changes.json`))
	for _, change in list do
		local one = all[change.number]
		if not one or not isScript(one) or table.concat(pathOf(one), "\0") ~= table.concat(change.path, "\0") then
			print(serde.encode("json", { wrong = table.concat(change.path, "/") }))
			process.exit(1)
		end
		one.Source = change.source
	end
	local xml = string.find(to, "x$") ~= nil
	fs.writeFile(to, if model then roblox.serializeModel(place, xml) else roblox.serializePlace(place, xml))
	-- read what was written: as many things as before, every changed text is in, every other one as it was
	local _, before = read(from)
	local _, after = read(to)
	local changed, lost = {}, #before ~= #after
	for _, change in list do
		changed[change.number] = change.source
	end
	for number, one in before do
		local other = after[number]
		if lost or other.ClassName ~= one.ClassName or other.Name ~= one.Name or (isScript(one) and other.Source ~= (changed[number] or one.Source)) then
			lost = true
			break
		end
	end
	print(serde.encode("json", { things = #after, lost = lost }))
end
