--!strict
-- Prints every piece and every ready arrangement of the world kit as one line of JSON:  lune run pieces
local serde, stdio = require("@lune/serde"), require("@lune/stdio")
local World = require("../../../../world/World") :: any

local function rows(from: { any }): { any }
	local list = {}
	for _, one in from do
		local options = {}
		for name, say in one.options or {} do
			options[name] = if type(say) == "string" then say else true
		end
		table.insert(list, { id = one.id, say = one.say, options = options, size = if type(one.size) == "table" then one.size else nil })
	end
	return list
end

stdio.write(serde.encode("json", { pieces = rows(World.pieces()), plans = rows(World.plans()) }))
