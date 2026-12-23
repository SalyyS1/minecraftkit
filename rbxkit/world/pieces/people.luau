--!strict
-- @part world/pieces/people | simple figures with clothes, hair, hats and poses, and a few animals | needs world/pen
--
-- They are made of parts, so they need no upload. The face is the one every Roblox has. For a figure that walks,
-- the game makes a real character later; these stand, wave and sell. The body is about 5 studs high.
--
--   w:put("person", { x = 3, z = 8, face = { 0, 20 }, hat = "cap", pose = "wave", set = { Id = "mai" }, tag = "Npc" })

local roblox: any = require("@lune/roblox")
local Vector3, Enum = roblox.Vector3 :: any, roblox.Enum :: any

local People: { [string]: any } = {}

local HATS = { "none", "cap", "straw", "wool", "band", "helmet" }
local HAIR = { "short", "long", "bun", "spikes", "none" }

People.person = {
	name = "Person", say = "A person with own clothes, hair and hat, standing in a pose.", size = { 4, 6, 2 }, folder = "Props", stem = 1.4, lazy = 8,
	options = {
		pose = "stand, wave, hips, point, hold, sit or talk (stand)", hat = "none, cap, straw, wool, band or helmet (any)", hair = "short, long, bun, spikes or none (any)",
		job = "apron, robe, vest, suit or none", item = "staff, lantern, box, rod, broom or none", face = "none: no face", stone = "",
	},
	make = function(pen: any, o: any, _w: any)
		local random = pen.random
		local pose = o.pose or "stand"
		local job = o.job or (if random:chance(0.4) then "vest" else "none")
		local hat = o.hat or random:pick(HATS)
		local hair = o.hair or random:pick(HAIR)
		local sit = pose == "sit"
		local up = if sit then -0.1 else 0
		-- legs with shoes
		for _, x in { -1, 1 } do
			if sit then
				pen:bar(0.95, 0.95, 2, x * 0.5, 1.95, 0.75, "pants")
				pen:bar(0.93, 1.6, 0.93, x * 0.5, 1.1, 1.5, "pants")
				pen:bar(1, 0.4, 1.25, x * 0.5, 0.2, 1.6, "dark", { pass = true })
			elseif job ~= "robe" then
				pen:box(0.95, 1.65, 0.95, x * 0.5, 0.35, 0, "pants", { ry = x * 4 })
				pen:box(1, 0.4, 1.25, x * 0.52, 0, 0.12, "dark", { ry = x * 6 })
			end
		end
		if job == "robe" then
			pen:box(2.3, 1.3, 1.5, 0, 0.9, 0, "shirt")
			pen:box(2.6, 1, 1.8, 0, 0, 0, "shirt-")
		end
		local body = pen:at(0, 2 + up, 0)
		local torso = body:box(2, 2, 1, 0, 0, 0, "shirt", { name = "Torso" })
		body:box(2.08, 0.36, 1.08, 0, -0.05, 0, "dark", { pass = true, name = "Belt" })
		if job == "apron" then
			body:box(1.6, 2.3, 0.12, 0, -0.7, 0.55, "cloth2", { pass = true, name = "Apron" })
			body:box(1.1, 0.8, 0.14, 0, 0.05, 0.6, "cloth2-", { pass = true, name = "Pocket" })
		elseif job == "vest" then
			for _, x in { -1, 1 } do
				body:box(0.62, 1.78, 1.12, x * 0.73, 0.26, 0, "accent2", { pass = true, name = "Vest" })
			end
			body:box(2.02, 1.76, 0.1, 0, 0.26, -0.55, "accent2", { pass = true, name = "Vest" })
		elseif job == "suit" then
			body:box(2.1, 0.5, 1.1, 0, 1.3, 0, "accent", { pass = true, name = "Stripe" })
			body:box(1.4, 1.5, 0.6, 0, 0.3, -0.75, "metal", { pass = true, name = "Pack" })
		end
		-- arms: the shoulder is the joint
		local function arm(side: number, rx: number, rz: number, bend: number): any
			local s = body:at(side * 1.45, 1.8, 0, 0, rx, side * rz)
			s:box(0.9, 1.15, 0.9, 0, -1.05, 0, "shirt", { name = "Arm" })
			local e = s:at(0, -0.95, 0, 0, bend)
			e:box(0.84, 0.75, 0.84, 0, -0.7, 0, if o.stone then "shirt" else "skin", { name = "Arm" })
			e:box(0.8, 0.4, 0.8, 0, -1.08, 0, "skin", { name = "Hand" })
			return e:at(0, -0.95, 0)
		end
		local right: any, left: any
		if pose == "wave" then
			right, left = arm(-1, 0, 6, 0), arm(1, -8, 152, -14)
		elseif pose == "hips" then
			right, left = arm(-1, 10, 38, -70), arm(1, 10, 38, -70)
		elseif pose == "point" then
			right, left = arm(-1, 0, 6, 0), arm(1, -86, 8, 0)
		elseif pose == "hold" then
			right, left = arm(-1, -6, 8, -8), arm(1, -34, 10, -46)
		elseif pose == "talk" then
			right, left = arm(-1, -20, 14, -62), arm(1, -12, 16, -78)
		else
			right, left = arm(-1, 3, 5, -8), arm(1, -4, 6, -10)
		end
		local item = o.item or "none"
		if item == "staff" then
			left:at(0, 0, 0, 0, 80):box(0.3, 6, 0.3, 0, -3.2, 0, "wood", { pass = true, name = "Staff" })
		elseif item == "lantern" then
			local l = left:at(0, -0.9, 0.1)
			l:box(0.5, 0.7, 0.5, 0, -0.5, 0, "glow", { pass = true, name = "Lamp" })
			l:box(0.7, 0.15, 0.7, 0, 0.2, 0, "dark", { pass = true })
			l:box(0.7, 0.15, 0.7, 0, -0.62, 0, "dark", { pass = true })
		elseif item == "box" then
			body:box(2.2, 1.5, 1.6, 0, 0.1, 1.5, "plank", { pass = true, name = "Box" })
		elseif item == "rod" then
			left:at(0, 0, 0, 0, 40):tube({ 0, -0.8, 0 }, { 0, 7, 0 }, 0.16, "wood", { pass = true, name = "Rod" })
		elseif item == "broom" then
			local l = right:at(0, 0, 0.3, 0, 8)
			l:box(0.22, 5, 0.22, 0, -2, 0, "wood", { pass = true, name = "Broom" })
			l:box(1.1, 1, 0.5, 0, -2.6, 0, "hay", { pass = true, name = "Broom" })
		end
		-- head
		local head = body:at(0, 2, 0, random:number(-12, 12), 0, if pose == "talk" then 5 else 0)
		local skull = head:bar(1.25, 1.25, 1.25, 0, 0.62, 0, "skin", { name = "Head" })
		pen:make("SpecialMesh", { MeshType = Enum.MeshType.Head, Scale = Vector3.new(1.05, 1.05, 1.05) }, skull)
		if o.face ~= "none" then
			pen:make("Decal", { Name = "Face", Texture = "rbxasset://textures/face.png", Face = Enum.NormalId.Back }, skull)
		end
		if hair ~= "none" and hat ~= "helmet" then
			local soft = { pass = true, name = "Hair" }
			head:bar(1.36, 0.5, 1.36, 0, 1.12, -0.06, "hair", soft)
			head:bar(1.36, 0.9, 0.4, 0, 0.78, -0.52, "hair", soft)
			for _, x in { -1, 1 } do
				head:bar(0.22, 0.62, 0.8, x * 0.62, 0.84, -0.24, "hair", soft)
			end
			if hair == "long" then
				head:bar(1.3, 1.5, 0.34, 0, 0.1, -0.58, "hair", soft)
				head:bar(0.3, 1.2, 0.5, -0.64, 0.3, -0.3, "hair", soft)
				head:bar(0.3, 1.2, 0.5, 0.64, 0.3, -0.3, "hair", soft)
			elseif hair == "bun" then
				head:ball(0.75, 0, 1.4, -0.42, "hair", soft)
			elseif hair == "spikes" then
				for i = -1, 1 do
					head:bar(0.36, 0.6, 0.42, i * 0.4, 1.42, 0.05, "hair", { rz = i * -20, rx = 14, pass = true, name = "Hair" })
				end
			end
		end
		local soft = { pass = true, name = "Hat" }
		if hat == "cap" then
			head:bar(1.42, 0.55, 1.42, 0, 1.24, 0, "hat", soft)
			head:bar(1.3, 0.14, 0.8, 0, 1.04, 0.9, "hat-", { rx = 8, pass = true, name = "Hat" })
		elseif hat == "straw" then
			head:pole(0.16, 3, 0, 1.08, 0, "hay", { rx = 5, pass = true, name = "Hat" })
			head:pole(0.72, 1.56, 0, 1.18, 0, "hay+", { rx = 5, pass = true, name = "Hat" })
			head:pole(0.2, 1.62, 0, 1.2, 0, "cloth", { rx = 5, pass = true, name = "Hat" })
		elseif hat == "wool" then
			head:pole(0.75, 1.5, 0, 1.02, 0, "hat", soft)
			head:pole(0.3, 1.62, 0, 0.98, 0, "hat+", soft)
			head:ball(0.5, 0, 1.92, 0, "white", soft)
		elseif hat == "band" then
			head:bar(1.42, 0.26, 1.42, 0, 1, 0, "hat", soft)
		elseif hat == "helmet" then
			head:egg(1.9, 1.8, 1.9, 0, 0.72, 0, "glass", { pass = true, name = "Helmet" })
			head:pole(0.35, 1.7, 0, -0.18, 0, "white", soft)
		end
		pen.model.PrimaryPart = torso
	end,
}

-- A small stand for a person who sells or talks: the figure with a crate or a stool beside it.
People.duck = {
	say = "A duck. On water give y = the level of the water.", size = { 2, 2, 2.6 }, folder = "Props", vary = 0.15, free = true, pass = true, stem = 0.7, options = { young = "true: small and yellow" },
	make = function(pen: any, o: any)
		local p = if o.young then pen:sized(0.55) else pen
		local body = if o.young then "gold" else "white"
		p:egg(1.5, 1.1, 2.1, 0, 0.5, 0, body, { pass = true, name = "Body" })
		p:wedge(0.8, 0.5, 0.7, 0, 0.6, -1.1, body, { ry = 180, rx = -14, pass = true, name = "Tail" })
		p:box(0.5, 0.8, 0.5, 0, 0.8, 0.7, body, { pass = true, name = "Neck" })
		p:ball(0.85, 0, 1.75, 0.8, if o.young then body else "leaf", { pass = true, name = "Head" })
		p:bar(0.45, 0.16, 0.6, 0, 1.65, 1.35, "accent", { pass = true, name = "Bill" })
		for _, x in { -1, 1 } do
			p:ball(0.14, x * 0.34, 1.9, 1.02, "dark", { pass = true, name = "Eye" })
			p:egg(0.3, 0.7, 1.3, x * 0.72, 0.62, -0.1, body .. "-", { pass = true, name = "Wing" })
		end
	end,
}

People.sheep = {
	say = "A woolly sheep.", size = { 3, 3.4, 4.6 }, folder = "Props", vary = 0.12, free = true, stem = 1.6, options = { wool = "look of the wool (white)" },
	make = function(pen: any, o: any)
		local wool = o.wool or "white"
		for _, x in { -0.7, 0.7 } do
			for _, z in { -1, 1 } do
				pen:box(0.45, 1.4, 0.45, x, 0, z, "dark", { pass = true, name = "Leg" })
			end
		end
		pen:egg(2.6, 2.2, 3.7, 0, 2, 0, wool, { name = "Body" })
		for i, p in { { -0.7, 2.6, 0.8 }, { 0.7, 2.7, 0 }, { -0.4, 2.8, -0.9 }, { 0.5, 2.4, 1.2 } } do
			pen:ball(1.2 + i * 0.05, p[1], p[2], p[3], wool .. (if i % 2 == 0 then "-" else ""), { pass = true, name = "Wool" })
		end
		pen:bar(0.95, 1.1, 1.3, 0, 2.6, 2.1, "dark", { rx = 14, pass = true, name = "Head" })
		pen:ball(1, 0, 3.2, 1.75, wool, { pass = true, name = "Wool" })
		for _, x in { -1, 1 } do
			pen:bar(0.7, 0.2, 0.4, x * 0.72, 2.95, 1.95, "dark", { rz = x * -20, pass = true, name = "Ear" })
			pen:ball(0.2, x * 0.36, 2.8, 2.72, "white", { pass = true, name = "Eye" })
		end
	end,
}

People.chicken = {
	say = "A chicken that pecks.", size = { 1.6, 2, 2 }, folder = "Props", vary = 0.15, free = true, pass = true, stem = 0.6, options = {},
	make = function(pen: any)
		local peck = pen.random:chance(0.5)
		pen:egg(1.2, 1.2, 1.6, 0, 1.1, 0, "white", { pass = true, name = "Body" })
		pen:bar(0.7, 0.9, 0.3, 0, 1.6, -0.8, "white-", { rx = -24, pass = true, name = "Tail" })
		local h = if peck then pen:at(0, 1.1, 0.8, 0, 70) else pen:at(0, 1.5, 0.6)
		h:bar(0.6, 0.8, 0.6, 0, 0.4, 0, "white", { pass = true, name = "Head" })
		h:bar(0.2, 0.4, 0.5, 0, 0.95, 0, "cloth", { pass = true, name = "Comb" })
		h:bar(0.24, 0.2, 0.4, 0, 0.42, 0.45, "gold", { pass = true, name = "Beak" })
		for _, x in { -0.3, 0.3 } do
			pen:box(0.12, 0.6, 0.12, x, 0, 0.1, "gold", { pass = true, name = "Leg" })
		end
	end,
}

People.cat = {
	say = "A sitting cat that looks around.", size = { 1.6, 2.6, 2 }, folder = "Props", vary = 0.1, free = true, pass = true, stem = 0.6, options = { fur = "look of the fur (hair)" },
	make = function(pen: any, o: any)
		local fur = o.fur or "hair"
		pen:bar(1.1, 1.5, 1.3, 0, 0.75, -0.1, fur, { rx = -16, pass = true, name = "Body" })
		local h = pen:at(0, 1.7, 0.3, pen.random:number(-30, 30))
		h:bar(1, 0.85, 0.9, 0, 0.2, 0, fur, { pass = true, name = "Head" })
		for _, x in { -1, 1 } do
			h:bar(0.3, 0.45, 0.16, x * 0.32, 0.72, 0, fur, { rz = x * -8, pass = true, name = "Ear" })
			h:ball(0.18, x * 0.24, 0.28, 0.42, "gold", { pass = true, name = "Eye" })
			pen:box(0.3, 1, 0.3, x * 0.28, 0, 0.55, fur, { pass = true, name = "Leg" })
		end
		pen:beam({ 0, 0.25, -0.7 }, { 1, 0.25, -0.4 }, 0.26, 0.26, fur, { pass = true, name = "Tail" })
		pen:beam({ 1, 0.25, -0.4 }, { 1.1, 0.25, 0.4 }, 0.26, 0.26, fur, { pass = true, name = "Tail" })
	end,
}

return People
