--!strict
-- Every piece of the kit alone on a small plate of its own, far from the others: for the catalogue of the site.
-- world/things.json: { "ground": "grass", "gap": 260, "things": [{ "id": "house", "size": [30, 26, 28] }] }
local fs, serde = require("@lune/fs"), require("@lune/serde")
local World = require("./kit/World")

local config, list = serde.decode("json", fs.readFile("rbxkit.json")), serde.decode("json", fs.readFile("world/things.json"))
local w = World.new({ style = config.style, seed = config.seed }) :: any
local across = math.ceil(math.sqrt(#list.things))
local done, failed = {}, {}
for n, one in list.things do
	local x, z = ((n - 1) % across) * list.gap, ((n - 1) // across) * list.gap
	-- things that hang between two places get both, things over water get water-high boards
	local options: any = { x = x, z = z, turn = 0, name = `Thing-{one.id}` }
	for key, value in one.options or {} do
		options[key] = value
	end
	if one.span then
		options.x, options.z = nil, nil
		options.from, options.to = { x - one.span / 2, one.high or 12, z }, { x + one.span / 2, one.high or 12, z }
	end
	w:plate({ x = x, z = z, y = 0, size = { one.plate, one.plate }, looks = { list.ground, list.ground, list.ground2 or list.ground }, pattern = list.pattern or "slabs", tile = 14, name = `Plate-{one.id}` })
	local ok, why = pcall(function()
		w:put(one.id, options)
	end)
	table.insert(if ok then done else failed, if ok then one.id else `{one.id}: {why}`)
end
w:spawn({ x = -60, z = -60 })
w:mood(config.mood)
w:save()
fs.writeFile("gen/things.json", serde.encode("json", { done = done, failed = failed }))
