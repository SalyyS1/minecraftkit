--!nonstrict
-- The guide promises that its examples work as they stand. So they are taken out of the text and run.
local fs, luau = require("@lune/fs"), require("@lune/luau")
local Lib = require("./world-lib")
local World = Lib.World

Lib.suite("world-guide", function(check)
	local text = fs.readFile("references/world-building.md")
	local count = 0
	for code in string.gmatch(text, "```lua\n(%-%- %./world/make%.luau\n.-)```") do
		count += 1
		local made
		local spy = setmetatable({
			new = function(spec)
				made = World.new(spec)
				local save = made.save
				made.save = function(self)
					Lib.folder(function(path)
						made.result = save(self, { to = path, quiet = true })
					end)
				end
				return made
			end,
		}, { __index = World })
		local run = luau.load(code, { debugName = "example " .. count, environment = {
			require = function()
				return spy
			end,
		} })
		local ok, problem = pcall(run)
		check(`example {count} runs {if ok then "" else tostring(problem)}`, ok)
		if ok then
			local bad = {}
			for _, row in made.result.rows do
				if row.state == "bad" then
					table.insert(bad, row.say)
				end
			end
			check(`example {count} leaves nothing to repair {table.concat(bad, " ")}`, #bad == 0)
			check(`example {count} makes a real place ({made.result.parts} parts, notes: {table.concat(made.result.notes, " ")})`, made.result.parts > 700 and #made.result.notes == 0)
			local lines = select(2, string.gsub(code, "\n", "\n"))
			check(`example {count} is short ({lines} lines)`, lines <= 34)
		end
	end
	check("both examples were found", count == 2)

	-- every plan and mood the guides name exists, and none is forgotten
	local light = fs.readFile("references/light.md")
	local plans, moods = {}, {}
	for _, plan in World.plans() do
		if not string.find(text, "| `" .. plan.id .. "` |", 1, true) then
			table.insert(plans, plan.id)
		end
	end
	for _, mood in World.moods() do
		if not string.find(light, "`" .. mood.id .. "`", 1, true) then
			table.insert(moods, mood.id)
		end
	end
	check(`the guide names every plan {table.concat(plans, ", ")}`, #plans == 0)
	check(`the guide of light names every mood {table.concat(moods, ", ")}`, #moods == 0)
	local known, missing = {}, {}
	for _, piece in World.pieces() do
		known[piece.id] = true
	end
	for _, id in { "gate", "bridge", "tower", "ruin", "arch", "well", "stall", "sign", "signpost", "notice-board", "campfire", "tent", "cart", "dock", "sailboat", "person", "string-lights", "mist", "fireflies", "birds", "castle-wall", "hedge", "fence" } do
		if not known[id] then
			table.insert(missing, id)
		end
	end
	check(`the pieces the guide names exist {table.concat(missing, ", ")}`, #missing == 0)
end)
