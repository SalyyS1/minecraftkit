--!strict
-- The island of the start page: the small game that "rbx new" makes, with a jetty more and with what the sentences on the page bring in.
-- Things that wait for a sentence have a name that begins with "Say"; the page keeps them away until somebody says it.
-- plan.luau is the one of the look "island". site/worlds/project.mjs makes the world.
local fs, serde = require("@lune/fs"), require("@lune/serde")
local Plan = require("./plan") :: any
local World = require("./kit/World")

local config = serde.decode("json", fs.readFile("rbxkit.json"))
local w = World.new({ style = config.style, seed = config.seed }) :: any
w:compose(Plan.place, Plan.with) -- ground, houses, ways, landmark, start, cameras, horizon

-- the name of the game stands in its own world
local deck = w.start.y
local sign = table.clone(Plan.sign)
sign.text, sign.y, sign.deck = config.title, if sign.deck then deck else nil, nil
w:put("sign", sign)

-- The nearest free spot: not inside of a thing, not in deep water, not on a steep slope. Gives x, z and the height there.
local function spot(x: number, z: number): (number, number, number)
	local water = if w.ground and w.ground.water then w.ground.water + 1 else -math.huge
	for ring = 0, 9 do
		for step = 0, if ring == 0 then 0 else 11 do
			local a = math.rad(step * 30)
			local px, pz = x + math.sin(a) * ring * 2, z + math.cos(a) * ring * 2
			local h = w:height(px, pz)
			if h and h > water and w:slope(px, pz) < 0.6 and w:free(px, pz, 2.6) then
				return px, pz, h
			end
		end
	end
	w:note(`There is no free spot for the coin at {x}, {z}. Give it another place in world/plan.luau.`)
	return x, z, w:height(x, z) or 0
end

-- the jetty beside the dock, the stall that opens on it, the lanterns, a fire on the beach
w:put("dock", { from = { 9.6, 47 }, to = { 31, 49 }, wide = 15, lamps = false, high = deck - (w.ground.water or 0) - 0.06, name = "Jetty" })
w:put("food-stand", { x = 24, z = 47, y = deck - 0.06, turn = 70, text = "NOODLES", name = "SayNoodles" })
w:put("sky-lanterns", { x = 6, z = -62, n = 30, r = 74, low = 22, high = 92, name = "SayLanterns" })
w:put("campfire", { x = -48, z = 3 })

-- the meadow beside the lighthouse: one of these stands there at a time, whoever visits the page chooses it
for _, one in { { "windmill", "TryWindmill" }, { "cabin", "TryCabin" }, { "old-tree", "TryOldTree" }, { "giant-gumball", "TryGumball" }, { "shuttle", "TryShuttle" }, { "stone-knight", "TryKnight" } } do
	w:put(one[1], { x = -132, z = -16, face = { -118, 60 }, name = one[2] })
end

-- what the game needs: ten coins, and the goal around the foot of the landmark
for _, coin in Plan.coins do
	if coin.deck then
		w:mark("Coin", { x = coin[1], z = coin[2], y = deck })
	else
		local x, z, y = spot(coin[1], coin[2])
		w:mark("Coin", { x = x, z = z, y = y })
	end
end
local box = w.landmark.box
local wide = math.min(56, math.max(box[2] - box[1], box[6] - box[5]) + 12)
w:mark("Goal", { x = w.landmark.x, z = w.landmark.z, w = wide, h = 18, d = wide, see = false }).CanTouch = true

w:mood(config.mood)
w:save()
