--!strict
-- Makes everything one can see. rbx make runs it; by hand: lune run world/make
-- plan.luau says which ready arrangement this world stands on and where the coins lie. Own pieces are added below, before
-- the coins, so that no coin ends up inside of a wall (rbx parts --world lists all pieces):
--	w:put("house", { x = 60, z = 10, face = { 0, 0 } })     w:path({ { 40, 10 }, { 8, 4 } }, { width = 9 })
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
