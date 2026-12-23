--!nonstrict
-- Reads the tables of a project (Shared/Config and Shared/Content, and its own plan in tests/balance.luau) as JSON, for rbx balance.
--	lune run play-tables PROJECT      prints { modules = { { path, name, value } }, failed = { { path, why } }, plan }
-- These files are plain tables by contract. One that asks for the running game cannot be read here and is named.
local fs, luau, process, roblox, serde = require("@lune/fs"), require("@lune/luau"), require("@lune/process"), require("@lune/roblox"), require("@lune/serde")
local project = process.args[1]
local loaded: { [string]: any } = {}

local function place(from: string, what: string): string
	local path = if string.sub(what, 1, 6) == "@game/" then `{project}/src/{string.sub(what, 7)}` else nil
	if not path then
		local words = {}
		for word in string.gmatch(string.match(from, "^(.*)/") .. "/" .. what, "[^/]+") do
			if word == ".." then table.remove(words) elseif word ~= "." then table.insert(words, word) end
		end
		path = (if string.sub(from, 1, 1) == "/" then "/" else "") .. table.concat(words, "/")
	end
	return if fs.isFile(path .. ".luau") then path .. ".luau" else path .. "/init.luau"
end

local function load(path: string): any
	if loaded[path] == nil then
		loaded[path] = { value = nil }
		local env: any = { require = function(what) return load(place(path, what)) end }
		for _, name in { "Color3", "Vector3", "Vector2", "UDim2", "UDim", "CFrame", "Enum", "NumberRange", "ColorSequence", "NumberSequence", "BrickColor", "Font", "Instance" } do
			env[name] = roblox[name]
		end
		loaded[path].value = luau.load(luau.compile(fs.readFile(path), { optimizationLevel = 1, debugLevel = 1 }), { debugName = path, environment = env })()
	end
	return loaded[path].value
end

local function plain(value: any, depth: number): any
	local kind = type(value)
	if kind == "number" then
		return if value ~= value or math.abs(value) == math.huge then tostring(value) else value
	elseif kind == "string" or kind == "boolean" then
		return value
	elseif kind ~= "table" or depth > 8 then
		return if kind == "function" then nil else tostring(value)
	end
	local copy, list = {}, #value > 0
	for key, member in value do
		local out = plain(member, depth + 1)
		if out ~= nil then
			copy[if list and type(key) == "number" then key else tostring(key)] = out
		end
	end
	return copy
end

local out = { modules = {}, failed = {} }
local function visit(folder: string)
	for _, name in if fs.isDir(folder) then fs.readDir(folder) else {} do
		local path = `{folder}/{name}`
		if fs.isDir(path) then
			visit(path)
		elseif string.sub(name, -5) == ".luau" and name ~= "Style.luau" then
			local short = string.sub(path, #project + 2)
			local ok, value = pcall(load, path)
			if not ok then
				table.insert(out.failed, { path = short, why = string.sub(tostring(value), 1, 200) })
			elseif type(value) == "table" then
				table.insert(out.modules, { path = short, name = string.sub(name, 1, -6), value = plain(value, 0) })
			end
		end
	end
end
visit(project .. "/src/ReplicatedStorage/Shared/Config")
visit(project .. "/src/ReplicatedStorage/Shared/Content")
local own = project .. "/tests/balance.luau"
if fs.isFile(own) then
	local ok, value = pcall(load, own)
	if ok then
		out.plan = plain(value, 0)
	else
		table.insert(out.failed, { path = "tests/balance.luau", why = string.sub(tostring(value), 1, 200) })
	end
end
table.sort(out.modules, function(a, b) return a.path < b.path end)
print(serde.encode("json", out))
