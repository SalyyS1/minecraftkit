--!nonstrict
-- What the tests of the world kit share: a list of checks, planted mistakes, small worlds, a folder that disappears again.
local fs, process = require("@lune/fs"), require("@lune/process")
local World = require("../../world/World")

local Lib = {}

-- body(check, plant): check("what must be true", value); plant("a mistake", was it found?)
function Lib.suite(title, body)
	local passed, failed, found, planted, begun = 0, {}, 0, 0, os.clock()
	local ok, problem = xpcall(body, function(text)
		return tostring(text) .. "\n" .. debug.traceback()
	end, function(what, good)
		if good then
			passed += 1
		else
			table.insert(failed, "FAILED " .. what)
		end
	end, function(what, seen)
		planted += 1
		if seen then
			found += 1
			passed += 1
		else
			table.insert(failed, "NOT FOUND: " .. what)
		end
	end)
	if not ok then
		table.insert(failed, "FAILED the test broke: " .. problem)
	end
	for _, line in failed do
		print("  " .. line)
	end
	print(string.format("%s: %d passed, %d failed%s, %.1f s", title, passed, #failed, if planted > 0 then `, {found} of {planted} planted mistakes found` else "", os.clock() - begun))
	if #failed > 0 then
		process.exit(1)
	end
end

-- A flat small world of a style with nothing wrong in it: ground, way, landmark, start, camera, something that moves.
function Lib.good(style, seed, change)
	local w = World.new({ style = style or "sunny", seed = seed or 1 })
	w:plate({ size = { 160, 160 }, pattern = "checks", under = "cliff" })
	w:put("landmark", { x = 0, z = -40, landmark = true })
	w:put("house", { x = -40, z = -10, face = { 0, 0 }, inside = false })
	w:put("house", { x = 42, z = -14, face = { 0, 0 }, inside = false })
	w:path({ { 0, 74 }, { 2, 40 }, { 0, -16 } }, { width = 12 })
	for i = 1, 3 do
		w:put("coin", { x = 14, z = 40 - i * 12 })
	end
	w:put("mist", { x = 0, z = 0 })
	w:spawn({ x = 0, z = 66, face = { 0, -40 } })
	w:view(1, "What a new player sees first", { 0, 9, 78 }, { 0, 20, -40 })
	if change then
		change(w)
	end
	return w
end

-- Is there a row of this check that is not "ok" and says these words?
function Lib.told(rows, name, words, state)
	for _, row in rows do
		if row.name == name and row.state ~= "ok" and (state == nil or row.state == state) and (words == nil or string.find(row.say, words, 1, true)) then
			return row
		end
	end
	return nil
end

-- run(path) gets a new folder and it is taken away afterwards.
function Lib.folder(run)
	local root = string.gsub(process.env.TMPDIR or process.env.TEMP or "/tmp", "[/\\]$", "")
	local path = `{root}/rbxkit-world-{os.time()}-{math.random(1, 1e6)}`
	fs.writeDir(path)
	local ok, problem = pcall(run, path)
	fs.removeDir(path)
	if not ok then
		error(problem, 0)
	end
end

Lib.World = World
return Lib
