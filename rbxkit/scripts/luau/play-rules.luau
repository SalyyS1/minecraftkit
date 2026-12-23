--!nonstrict
-- rbx play without the test engine: the server scripts of a project run in Lune with stand-ins for Roblox (tests/luau/lab), with the
-- parts, tags and prompts of the made place. The same forger and the same returner play here as in the engine.
--	lune run play-rules -- PROJECT PLACE start,forger,returner       prints one line of JSON per run: { id, summary }
-- What it cannot show: walking, physics, screens, how anything looks. The report says so.
local fs, luau, process, roblox, serde = require("@lune/fs"), require("@lune/luau"), require("@lune/process"), require("@lune/roblox"), require("@lune/serde")
local Lab = require("../../tests/luau/lab")
local Things = require("../../tests/luau/lab/things")
local state = Things.state

local project, place, parts = process.args[1], process.args[2], string.split(process.args[3] or "start,forger,returner", ",")
local HERE = string.gsub(string.match((string.gsub(debug.info(1, "s"), "\\", "/")), "^(.*)/[^/]*$") or ".", '^%[string "', "")
local STAGE = HERE .. "/../lib/play/stage"
local SERVICES = { "ReplicatedFirst", "ReplicatedStorage", "ServerScriptService", "ServerStorage" }

-- Files are read here, before the game runs: reading a file hands a thread to Lune, and the clock of the lab would never see it again.
local compiled: { [string]: string } = {}
local function read(path: string)
	if not compiled[path] then
		local ok, code = pcall(luau.compile, fs.readFile(path), { optimizationLevel = 1, debugLevel = 1 })
		compiled[path] = if ok then code else "" -- a file that cannot be read is named by rbx make and rbx check
	end
end

-- Files become objects of the tree, as Rojo does it, so script.Parent and require(module) work as in the game.
local function mount(server, books, folder: string, parent)
	for _, name in fs.readDir(folder) do
		local path = `{folder}/{name}`
		if fs.isDir(path) then
			local inner = if fs.isFile(path .. "/init.luau") then path .. "/init.luau" else nil
			local thing = Things.new(server, if inner then "ModuleScript" else "Folder")
			thing.Name, thing.Parent = name, parent
			if inner then
				books.path[thing], books.thing[inner] = inner, thing
				read(inner)
			end
			mount(server, books, path, thing)
		elseif string.sub(name, -5) == ".luau" and name ~= "init.luau" and not string.find(name, "%.test%.luau$") then
			local plain, kind = string.match(name, "^(.-)%.(%a+)%.luau$")
			local script = kind == "server" or kind == "client"
			local thing = Things.new(server, if script then "Script" else "ModuleScript")
			thing.Name, thing.Parent = if script then plain else string.sub(name, 1, -6), parent
			books.path[thing], books.thing[path] = path, thing
			read(path)
			if kind == "server" then
				table.insert(books.main, thing)
			end
		end
	end
end

-- Copies the world of the place: parts with place and size, prompts, tags, attributes.
local COPY = {
	BasePart = { "CFrame", "Size", "Anchored", "CanCollide", "CanTouch", "Transparency" }, ProximityPrompt = { "ActionText", "ObjectText", "MaxActivationDistance", "HoldDuration", "Enabled" },
	ValueBase = { "Value" }, SpawnLocation = { "Neutral" },
}
local function furnish(server, from, to)
	for _, item in from:GetChildren() do
		if item.ClassName ~= "Terrain" and item.ClassName ~= "Camera" then
			local ok, thing = pcall(Things.new, server, item.ClassName)
			if ok then
				state[thing].props.Name = item.Name
				for class, names in COPY do
					if item:IsA(class) then
						for _, name in names do
							local there, value = pcall(function() return item[name] end)
							if there and value ~= nil then
								state[thing].props[name] = value
							end
						end
					end
				end
				for name, value in item:GetAttributes() do
					state[thing].attributes[name] = value
				end
				for _, tag in item:GetTags() do
					state[thing].tags[tag] = true
				end
				thing.Parent = to
				furnish(server, item, thing)
			end
		end
	end
end

-- A loader that knows the tree: strings ("@game/…", "./x", "../x") and module objects both work, and errors name the real file.
local function loader(books, side)
	local base, loaded = side.require("@game/play-globals"), {}
	local see, unsee = side.see or function(v) return v end, side.unsee or function(v) return v end
	local load
	local function wanted(from: string, what: string): string
		local path = if string.sub(what, 1, 6) == "@game/" then `{project}/src/{string.sub(what, 7)}` else nil
		if not path then
			local words = {}
			for word in string.gmatch(string.match(from, "^(.*)/") .. "/" .. what, "[^/]+") do
				if word == ".." then table.remove(words) elseif word == "@self" then table.insert(words, (string.match(from, "([^/]+)%.luau$"))) elseif word ~= "." then table.insert(words, word) end
			end
			path = (if string.sub(from, 1, 1) == "/" then "/" else "") .. table.concat(words, "/")
		end
		for _, ending in { ".luau", "/init.luau" } do
			if books.thing[path .. ending] then
				return path .. ending
			end
		end
		error(`could not resolve "{what}"`, 0)
	end
	function load(path: string): any
		if loaded[path] == "loading" then
			error(`{path} loads itself in a circle`, 0)
		elseif loaded[path] == nil then
			loaded[path] = "loading"
			local env, thing = table.clone(base), books.thing[path]
			env.script = if thing then see(thing) else nil
			env.require = function(what)
				if type(what) == "string" then
					return load(wanted(path, what))
				end
				return load(books.path[unsee(what)] or error("this is no module", 0))
			end
			local ok, value = pcall(luau.load(compiled[path], { debugName = if thing then thing:GetFullName() else path, environment = env }))
			if not ok then
				loaded[path] = nil
				error(value, 0)
			end
			loaded[path] = { value = value }
		end
		return loaded[path].value
	end
	return load
end

-- what the lab leaves out and the stage asks for
Things.methods.CollectionService.GetAllTags = Things.methods.CollectionService.GetAllTags or function(self)
	local list = {}
	for tag, members in state[self].server.tagged do
		if #members > 0 then
			table.insert(list, tag)
		end
	end
	table.sort(list)
	return list
end

-- Runs a job that waits and lets the world go on until it is done. A mistake in it ends the wait at once.
local function finish(at, owner, most: number, what: string, job: () -> ())
	local done, problem = false, nil
	owner.task.spawn(function()
		local ok, why = pcall(job)
		done, problem = true, if ok then nil else tostring(why)
	end)
	local stop = at.world.clock.now + most
	while not done and at.world.clock.now < stop do
		at.world:run(1)
	end
	if not done or problem then
		error(problem or `{what} was not ready after {math.floor(most / 60)} minutes of game time`, 0)
	end
end

local world_place = if place and fs.isFile(place) then roblox.deserializePlace(fs.readFile(place)) else nil

-- One server with the game in it. Gives the facts of the run in the form of the test engine.
local function run(id: string, cloud: any?, job: (any) -> ())
	local world = Lab.world({ frame = 1 / 30 })
	world.clock.patience = 90
	world.cloud = cloud or {}
	local server = world:server({ roots = { HERE, project .. "/src" } })
	state[server.game].props.JobId = "server-" .. id -- another run is another server: a save that is still open elsewhere stays locked
	function server:hear(player, name, ...) -- a remote of the game's own may lie anywhere, not only where Net puts them
		for _, item in self:service("ReplicatedStorage"):GetDescendants() do
			if item.Name == name and item:IsA("RemoteFunction") then
				return item.OnServerInvoke(player, ...)
			elseif item.Name == name and item:IsA("UnreliableRemoteEvent") then
				return item.OnServerEvent:Fire(player, ...)
			elseif item.Name == name and item:IsA("RemoteEvent") then
				return item.OnServerEvent:keep(player, ...)
			end
		end
		return nil
	end
	local books = { path = {}, thing = {}, main = {} }
	for _, name in SERVICES do
		if fs.isDir(`{project}/src/{name}`) then
			mount(server, books, `{project}/src/{name}`, server:service(name))
		end
	end
	local folder = Things.new(server, "Folder")
	folder.Name, folder.Parent = "RbxPlay", server:service("ServerStorage")
	mount(server, books, STAGE, folder)
	if world_place then
		furnish(server, world_place:GetService("Workspace"), server:service("Workspace"))
	end
	local facts, output = {}, {}
	local function say(kind: string, row: any?)
		local plain = books.load(books.path[folder:FindFirstChild("Say")]).plain(row or {}, 0)
		plain.kind = kind
		table.insert(facts, { time = world.clock.now, side = "server", kind = "print", message = "@rbx " .. serde.encode("json", plain) })
	end
	local hears: { (string) -> () } = {}
	server.problem = function(text)
		-- as Roblox writes it: ServerScriptService.Services.Shop:12: what is wrong
		text = string.gsub(string.gsub(text, '%[string "([^"]+)"%]', "%1"), "runtime error: ", "")
		server.say("error", text)
		for _, hear in hears do
			hear(text)
		end
	end
	books.load = loader(books, server)
	-- what the engine gives to a stage, made from the lab
	local context: any = { Phase = id }
	function context.OnError(hear) table.insert(hears, hear) end
	function context.OnRequest(ask)
		world.fault = function(r)
			local answer = ask({ Service = "DataStoreService", Name = r.store, Key = r.key, Method = if r.what == "get" then "GetAsync" else "UpdateAsync" })
			return if answer then "fails" else nil
		end
	end
	function context.FireEvent(thing, name, ...)
		if name == "OnServerEvent" then
			if thing.ClassName == "UnreliableRemoteEvent" then thing.OnServerEvent:Fire(...) else thing.OnServerEvent:keep(...) end
		else
			Things.fire(thing, name, ...)
		end
	end
	function context.Touch(thing, player)
		local foot = player.Character and player.Character:FindFirstChild("HumanoidRootPart")
		for _, part in if foot then { thing, table.unpack(thing:GetDescendants()) } else {} do
			if part:IsA("BasePart") then
				Things.fire(part, "Touched", foot)
			end
		end
	end
	local home = server:service("Workspace"):FindFirstChildWhichIsA("SpawnLocation", true)
	local spot = if home then home.Position + roblox.Vector3.new(0, 4, 0) else roblox.Vector3.new(0, 5, 0)
	function context.Join(profile) return server:join(profile.identity.userId, profile.identity.name, { place = spot }) end
	function context.Leave(player) server:leave(player) end
	server.task.spawn(function()
		for _, main in books.main do
			books.load(books.path[main])
		end
	end)
	world:run(1.5)
	-- a part that is waited for by Touched looks like one in Roblox
	for _, item in server:service("Workspace"):GetDescendants() do
		local touched = item:IsA("BasePart") and state[item].signals.Touched
		if touched and #touched.order > 0 then
			Things.new(server, "TouchTransmitter").Parent = item
		end
	end
	local ok, problem = pcall(job, { world = world, server = server, context = context, say = say, books = books, folder = folder, spot = spot })
	for _, line in server.output do
		if line.kind ~= "print" then
			local message, trace = string.match(line.text, "^([^\n]*)\n(.*)$")
			table.insert(output, { time = line.at, side = "server", kind = line.kind, message = message or line.text, trace = trace })
		end
	end
	for _, fact in facts do
		table.insert(output, fact)
	end
	print(serde.encode("json", { id = id, summary = { status = if ok then "completed" else "failed", failure = if ok then nil else tostring(problem), output = output, duration = world.clock.now, frames = 0 } }))
	return facts
end

local wants = {}
for _, part in parts do
	wants[part] = true
end

if wants.start then
	run("start", nil, function(at)
		local player = at.server:join(4001, "Player", { place = at.spot })
		at.world:run(10)
		at.say("born", { at = at.spot })
		at.server:leave(player)
		at.world:run(2)
	end)
end

if wants.forger then
	run("forger", nil, function(at)
		local stage = function(name) return at.books.load(at.books.path[at.folder:FindFirstChild(name)]) end
		at.context.Slow = 1
		stage("Desk").open(at.context, at.say)
		stage("ForgeDesk")(at.context, at.say)
		local player = at.server:join(4001, "Player", { place = at.spot })
		local device = at.server:device(player)
		local load = loader(at.books, device)
		finish(at, device, 900, "the forger", function()
			for path in at.books.thing do -- a real player's scripts would have loaded the lists of messages by now
				if string.find(path, "/ReplicatedStorage/.*Messages%.luau$") then
					load(path)
				end
			end
			local desk = device.see(at.server:service("ReplicatedStorage")):WaitForChild("RbxPlayDesk")
			load(at.books.path[at.folder:FindFirstChild("Forge")])(at.context, at.say, function(...)
				return desk:InvokeServer(...)
			end)
		end)
	end)
end

if wants.returner then
	local clouds = {}
	local function visit(phase: string, cloud: any)
		run(phase, if cloud then serde.decode("json", serde.encode("json", cloud)) else nil, function(at)
			local say = at.say
			at.context.Phase = phase
			local function told(kind, row)
				if kind == "stores" and (row.phase == "open" or row.phase == "closed") then
					clouds[row.phase] = serde.decode("json", serde.encode("json", at.world.cloud))
				end
				say(kind, row)
			end
			finish(at, at.server, 500, "the visit", function()
				at.books.load(at.books.path[at.folder:FindFirstChild("Again")])(at.context, told)
			end)
		end)
	end
	visit("first", nil)
	if clouds.closed and next(clouds.closed) then
		visit("other", clouds.closed)
		visit("broken", clouds.closed)
		visit("unsaved", clouds.closed)
	end
	if clouds.open and next(clouds.open) then
		visit("locked", clouds.open)
	end
end
