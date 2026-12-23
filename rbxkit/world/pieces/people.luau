--!strict
-- @part world/pieces/people | villagers, crews and animals: plain bodies in clothes, with faces, hair, hats, tools and poses | needs world/pen
--
-- The bodies are the plain limbs of two free characters of Roblox, named by number, so nothing is uploaded. Every limb has one
-- colour, like cut cloth. They stand still: for somebody who walks and talks keep a place with w:mark("Npc", { Id = "bram" }).
--
--   w:put("person", { x = 3, z = 8, face = { 0, 20 }, hat = "cap", pose = "wave", job = "apron", set = { Id = "mai" }, tag = "Npc" })

local roblox: any = require("@lune/roblox")
local Vector3, Enum = roblox.Vector3 :: any, roblox.Enum :: any

local People: { [string]: any } = {}

local HATS = { "none", "cap", "straw", "wool", "band" }
local HAIR = { "short", "long", "bun", "none" }
local PASS = { pass = true }

-- Studs from the middle of the hips; the figure looks to -z here, its right side is +x. Middle and joint of every limb.
local BODY: { [string]: any } = {
	soft = {
		form = "body-soft", hip = 2.1, neck = 1.87, z = 0.1, chest = { 0, 1.014, 0.056, 1.815, 1.773, 1.11 }, hips = { 1.696, 0.935, 0.952 },
		arm = { { 1, 1.633, 0.1 }, { 1.193, 1.17, 0.119, 0.57, 1.095, 0.783 }, { 1.4, 0.98, 0.1 }, { 1.31, 0.623, 0.202, 0.627, 0.948, 0.617 }, { 1.42, 0.2, 0.12 }, { 1.383, -0.072, 0.102, 0.693, 1.102, 0.744 } },
		leg = { { 0.5, -0.13, 0.1 }, { 0.424, -0.569, 0.042, 0.76, 1.478, 0.769 }, { 0.47, -1.067, 0.1 }, { 0.446, -1.385, 0.145, 0.742, 1.144, 0.821 }, { 0.453, -1.741, 0.111 }, { 0.453, -1.788, -0.039, 0.836, 0.628, 1.242 } },
	},
	softer = {
		form = "body-softer", hip = 2.315, neck = 1.657, z = 0.022, chest = { 0, 0.799, 0.024, 1.815, 1.777, 0.993 }, hips = { 1.714, 0.623, 0.96 },
		arm = { { 1, 1.42, 0.022 }, { 1.154, 0.943, 0.077, 0.493, 1.037, 0.673 }, { 1.3, 0.75, 0.06 }, { 1.235, 0.32, 0.12, 0.54, 0.925, 0.536 }, { 1.34, -0.03, 0.05 }, { 1.367, -0.314, 0.046, 0.618, 0.884, 0.638 } },
		leg = { { 0.5, -0.343, 0.022 }, { 0.418, -0.766, -0.001, 0.786, 1.445, 0.796 }, { 0.46, -1.165, 0.022 }, { 0.456, -1.628, 0.014, 0.623, 1.17, 0.674 }, { 0.47, -2.05, 0.022 }, { 0.436, -2.024, -0.115, 0.588, 0.581, 1.021 } },
	},
}
-- Degrees: upper limb { forward, turn, outward }, lower limb { bend, turn, outward }; r and l are the right and the left arm, legs go in pairs.
local POSE: { [string]: any } = {
	stand = { r = { { 4, 0, 5 }, { 10, 0, 0 } }, l = { { -2, 0, 6 }, { 14, 0, 0 } } },
	wave = { r = { { 14, 0, 142 }, { 26, 0, 10 } }, l = { { 0, 0, 5 }, { 10, 0, 0 } } },
	hips = { r = { { -14, 0, 42 }, { 30, 0, -92 } }, l = { { -14, 0, 42 }, { 30, 0, -92 } } },
	point = { r = { { 86, 0, 2 }, { 4, 0, 0 } }, l = { { -4, 0, 6 }, { 12, 0, 0 } } },
	hold = { r = { { 42, 0, 4 }, { 56, 0, 0 } }, l = { { 2, 0, 6 }, { 14, 0, 0 } } },
	talk = { r = { { 34, 0, 10 }, { 78, 0, 0 } }, l = { { 20, 0, 10 }, { 58, 0, 0 } }, head = { -4, 0, 5 } },
	sit = { r = { { 44, 0, 4 }, { 62, 0, 0 } }, l = { { 34, 0, 4 }, { 40, 0, 0 } }, legs = { { 88, 0, 6 }, { -88, 0, 0 } }, head = { 5, 0, 0 } },
	work = { r = { { 58, 0, -4 }, { 30, 0, 0 } }, l = { { 48, 0, -4 }, { 44, 0, 0 } }, head = { -14, 0, 0 }, chest = -6 },
	carry = { r = { { 40, 0, -2 }, { 62, 0, 0 } }, l = { { 40, 0, -2 }, { 62, 0, 0 } } },
	walk = { r = { { -26, 0, 5 }, { 18, 0, 0 } }, l = { { 30, 0, 5 }, { 26, 0, 0 } }, stride = 26 },
}

People.person = {
	raised = function(o: any): number
		return if o.pose == "sit" then 1 else 0
	end,
	name = "Person", say = "A person with own clothes, hair and hat, standing in a pose.", size = { 4, 6, 2 }, folder = "Props", stem = 1.4, lazy = 8,
	options = {
		pose = "stand, wave, hips, point, hold, sit, talk, work, carry or walk (stand)", hat = "none, cap, straw, wool, band or helmet (any)", hair = "short, long, bun or none (any)", beard = "true for a beard",
		job = "apron, robe, vest, suit or none", item = "staff, lantern, box, rod, broom, mug, tablet or none", face = "none: no face", body = "soft or softer (any)", shirt = "look of the shirt (shirt)", stone = "",
	},
	make = function(pen: any, o: any, _w: any)
		local random = pen.random
		local b = BODY[o.body or random:pick({ "soft", "softer" })] or BODY.soft
		local pose = POSE[o.pose or "stand"] or POSE.stand
		local job = o.job or random:pick({ "none", "vest", "none", "apron" })
		local hat, hair = o.hat or random:pick(HATS), o.hair or random:pick(HAIR)
		local stone = o.stone ~= nil and o.stone ~= ""
		local shirt, legs, skin, boots = o.shirt or "shirt", "pants", "skin", "pants--"
		local sleeve = if job == "vest" then "cloth2" else shirt
		local long = job == "suit" or job == "robe" or random:chance(0.45)
		local sit = o.pose == "sit"
		local root = pen:at(0, if sit then b.hip - 0.25 else b.hip, 0, 180)
		local function limb(at: any, n: number, size: { number }, from: number, look: string, name: string)
			at:form(b.form, size[from], size[from + 1], size[from + 2], 0, 0, 0, look, { shape = n, pass = true, name = name })
		end
		limb(root, 1, b.hips, 1, if job == "robe" then shirt else legs, "Hips")
		local chest = root:at(0, 0.2, b.z, 0, pose.chest or 0)
		local c = b.chest
		limb(chest:at(0, c[2] - 0.2, c[3] - b.z), 2, c, 4, shirt, "Torso")
		local body = chest:at(0, c[2] - 0.2, c[3] - b.z, 180) -- a pen in the middle of the chest that looks forward
		local tw, th, td = c[4], c[5], c[6]

		-- arms and legs hang on their joints
		local function chain(parent: any, base: { number }, joints: any, side: number, angles: any, n: number, looks: { string }, names: { string }): any
			local at, from = parent, base
			for i = 1, 3 do
				local j, m, a = joints[i * 2 - 1], joints[i * 2], angles[i] or { 0, 0, 0 }
				at = at:at((j[1] - from[1]) * side, j[2] - from[2], j[3] - from[3], side * a[2], a[1]):at(0, 0, 0, 0, 0, side * a[3])
				limb(at:at((m[1] - j[1]) * side, m[2] - j[2], m[3] - j[3]), n + i - 1, m, 4, looks[i], names[i])
				from = j
			end
			return at
		end
		local arms = { "Arm", "Arm", "Hand" }
		local cloth = { sleeve, if long then sleeve else skin, skin }
		local right = chain(chest, { 0, 0.2, b.z }, b.arm, 1, pose.r, 3, cloth, arms)
		chain(chest, { 0, 0.2, b.z }, b.arm, -1, pose.l, 6, cloth, arms)
		if job ~= "robe" or sit then
			local boot = { legs, if random:chance(0.4) then boots else legs, boots }
			for side = -1, 1, 2 do
				local hip = if pose.legs then pose.legs else { { (pose.stride or 0) * side, 0, 2 }, { if pose.stride then -20 else 0, 0, 0 } }
				chain(root, { 0, 0, 0 }, b.leg, side, hip, if side > 0 then 9 else 12, boot, { "Leg", "Leg", "Foot" })
			end
		else
			for i = 0, 3 do
				pen:box(2 - i * 0.16, (b.hip + 0.1) / 4 + 0.04, 1.7 - i * 0.16, 0, i * (b.hip + 0.1) / 4, 0, if i == 0 then shirt .. "-" else shirt, { ry = 0, name = "Robe" })
			end
		end
		-- what lies over the clothes
		if job == "apron" then
			local look = if stone then shirt else "cloth2"
			body:bar(tw * 0.74, th * 0.7, 0.09, 0, -0.18, td / 2 + 0.03, look, { pass = true, name = "Apron" })
			body:egg(tw * 0.8, 0.22, td * 0.98, 0, -th * 0.42, 0, look, { pass = true, name = "Apron" })
			for _, s in { -1, 1 } do
				body:beam({ s * tw * 0.3, th * 0.16, td / 2 + 0.03 }, { s * tw * 0.2, th * 0.52, td * 0.2 }, 0.1, 0.16, look, { pass = true, name = "Apron" })
			end
			if not sit then
				body:bar(tw * 0.9, 1.15, 0.1, 0, -th * 0.5 - 0.62, td / 2 + 0.02, look, { rx = -4, pass = true, name = "Apron" })
			end
		elseif job == "suit" then
			body:egg(tw * 0.94, 0.3, td * 1.08, 0, th * 0.12, 0, "accent", { pass = true, name = "Stripe" })
			body:bar(tw * 0.62, th * 0.62, 0.5, 0, 0, -td / 2 - 0.12, "metal", { pass = true, name = "Pack" })
			body:bar(0.46, 0.3, 0.08, tw * 0.22, th * 0.26, td / 2 + 0.01, "accent", { pass = true, name = "Badge" })
		end
		if job ~= "apron" and job ~= "robe" then
			body:egg(tw * 0.86, 0.32, td * 1.08, 0, -th * 0.47, 0, boots, { pass = true, name = "Belt" })
			body:bar(0.3, 0.26, 0.1, 0, -th * 0.47, td * 0.5, "gold", PASS)
		end
		if job == "vest" or random:chance(0.3) then
			body:egg(tw * 0.74, 0.32, td * 1.1, 0, th * 0.47, 0.02, "cloth", { pass = true, name = "Scarf" })
		end

		-- the head: a face that says something
		local tilt = pose.head or { 0, 0, 0 }
		local head = chest:at(0, b.neck - 0.2 + 0.5, 0, 180 + random:number(-14, 14), -tilt[1], tilt[3])
		local skull = head:bar(1.25, 1.25, 1.25, 0, 0, 0, skin, { name = "Head", pass = true })
		pen:make("SpecialMesh", { MeshType = Enum.MeshType.Head, Scale = Vector3.new(1, 1, 1) }, skull)
		local hairs = if stone then skin else "hair"
		if o.face ~= "none" then
			local ink = if stone then "stone--" else "#2C2A2E"
			for _, s in { -1, 1 } do
				head:egg(0.17, 0.27, 0.1, s * 0.235, 0.08, 0.565, ink, { ry = s * 16, pass = true, name = "Eye" })
				head:bar(0.27, 0.075, 0.1, s * 0.25, 0.3, 0.55, hairs, { rz = s * 6, ry = s * 18, pass = true, name = "Brow" })
			end
			head:dot(0.17, 0, -0.03, 0.61, skin, PASS)
			if random:chance(0.6) then
				head:egg(0.36, 0.17, 0.12, 0, -0.25, 0.58, ink, { pass = true, name = "Mouth" })
				head:egg(0.42, 0.13, 0.14, 0, -0.19, 0.585, skin, PASS)
			else
				head:bar(0.24, 0.05, 0.08, 0, -0.24, 0.58, ink, { pass = true, name = "Mouth" })
			end
		end
		local own = { pass = true, name = "Hair" }
		if o.beard or (o.beard == nil and b == BODY.soft and random:chance(0.25) and o.face ~= "none") then
			head:egg(1.06, 0.7, 0.5, 0, -0.44, 0.32, hairs, own)
		end
		if hair ~= "none" and hat ~= "helmet" then
			head:pole(0.66, 1.38, 0, 0.1, -0.13, hairs, own)
			head:egg(1.4, 0.8, 1.42, 0, 0.62, -0.1, hairs, own)
			head:egg(1.3, 1, 0.7, 0, 0.1, -0.42, hairs, own)
			if hair == "long" then
				head:egg(1.36, 1.8, 0.7, 0, -0.36, -0.42, hairs, own)
			elseif hair == "bun" then
				head:egg(0.7, 0.7, 0.7, 0, 0.66, -0.5, hairs, own)
			end
		end
		local wear = { pass = true, name = "Hat" }
		if hat == "cap" then
			head:egg(1.46, 0.56, 1.46, 0, 0.56, -0.05, "hat", wear)
			head:pole(0.24, 1.36, 0, 0.34, -0.02, "hat-", wear)
			head:egg(0.96, 0.16, 0.6, 0, 0.4, 0.64, "hat-", wear)
		elseif hat == "straw" then
			head:pole(0.12, 2.5, 0, 0.4, 0, "hay", { pass = true, name = "Hat", rx = 4 })
			head:egg(1.36, 1.1, 1.36, 0, 0.56, 0, "hay", wear)
			head:pole(0.22, 1.38, 0, 0.5, 0, "hat", wear)
		elseif hat == "wool" then
			head:egg(1.44, 1.24, 1.44, 0, 0.4, -0.05, "hat", wear)
			head:pole(0.32, 1.46, 0, 0.2, -0.03, "hat+", wear)
		elseif hat == "band" then
			head:pole(0.2, 1.42, 0, 0.26, -0.04, "cloth", wear)
		elseif hat == "helmet" then
			head:egg(1.6, 1.3, 1.62, 0, 0.3, -0.04, "accent", wear)
			head:pole(0.14, 1.74, 0, 0.22, 0.02, "accent-", wear)
		end

		-- what the right hand holds; the pen stands in the palm and looks upright again
		local item = o.item or "none"
		if item ~= "none" then
			local palm = pen:upright(right:at((b.arm[6][1] - b.arm[5][1]), b.arm[6][2] - b.arm[5][2] - 0.2, 0))
			if item == "staff" then
				palm:box(0.26, 6.4, 0.26, 0, -b.hip - 0.6, 0, "wood", { pass = true, name = "Staff" })
			elseif item == "lantern" then
				palm:box(0.7, 0.15, 0.7, 0, -0.5, 0.1, "dark", PASS)
				palm:box(0.5, 0.7, 0.5, 0, -1.2, 0.1, "glow", { pass = true, name = "Lamp" })
				palm:box(0.7, 0.15, 0.7, 0, -1.34, 0.1, "dark", PASS)
			elseif item == "box" then
				body:bar(1.9, 1.4, 1.5, 0, -0.25, td / 2 + 0.95, "plank", { pass = true, name = "Box" })
				body:bar(1.96, 0.24, 1.56, 0, 0.1, td / 2 + 0.95, "wood", { pass = true, name = "Box" })
			elseif item == "rod" then
				palm:tube({ 0, -0.8, -0.5 }, { 0, 5.2, 4.6 }, 0.14, "wood", { pass = true, name = "Rod" })
			elseif item == "broom" then
				palm:box(0.2, 5, 0.2, 0, -b.hip + 0.2, 0, "wood", { pass = true, name = "Broom" })
				palm:box(1.1, 1, 0.5, 0, -b.hip - 0.5, 0, "hay", { pass = true, name = "Broom" })
			elseif item == "mug" then
				palm:pole(0.6, 0.5, 0, -0.2, 0.2, "wood+", { pass = true, name = "Mug" })
				palm:pole(0.12, 0.46, 0, 0.38, 0.2, "white", PASS)
			elseif item == "tablet" then
				palm:bar(1.1, 0.75, 0.1, -0.35, 0.1, 0.34, "dark", { rx = -40, pass = true, name = "Tablet" })
				palm:bar(0.95, 0.6, 0.1, -0.35, 0.115, 0.32, "glow2", { rx = -40, pass = true, name = "Tablet" })
			end
		end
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
	say = "A round woolly sheep with a dark head.", size = { 2.6, 3.7, 4.6 }, folder = "Props", vary = 0.12, free = true, stem = 1.6, options = { wool = "look of the wool (white)", graze = "true or false: the head in the grass (every second one)" },
	make = function(pen: any, o: any)
		local wool = o.wool or "white"
		local soft = { pass = true, name = "Wool" }
		pen:egg(2.5, 2.3, 3.3, 0, 2.1, 0, wool, { name = "Wool" })
		for _, x in { -0.6, 0.6 } do
			for _, z in { -0.9, 0.9 } do
				pen:tube({ x, 1.3, z }, { x, -0.1, z + 0.1 }, 0.42, "dark", { pass = true, name = "Leg" })
			end
		end
		local graze = if o.graze == nil then pen.random:chance(0.5) else o.graze
		local h = if graze then pen:at(0, 1.35, 1.72, 0, 50) else pen:at(0, 2.9, 1.7, pen.random:number(-24, 24), 14)
		h:egg(0.95, 1.05, 1.35, 0, 0, 0.2, "dark", { pass = true, name = "Head" })
		h:egg(1.05, 0.7, 0.9, 0, 0.46, -0.12, wool, soft)
		for _, x in { -1, 1 } do
			h:bar(0.6, 0.16, 0.3, x * 0.68, 0.16, -0.05, "dark", { rz = x * -20, pass = true, name = "Ear" })
			h:dot(0.16, x * 0.3, 0.18, 0.72, "white", { pass = true, name = "Eye" })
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
	say = "A cat that sits and waits for crumbs.", size = { 2, 3, 2.4 }, folder = "Props", vary = 0.1, free = true, pass = true, stem = 0.8, options = { fur = "look of the fur (a ginger tone)", look = "turn of the head" },
	make = function(pen: any, o: any)
		local fur = o.fur or "#D08B45"
		local body = { pass = true, name = "Body" }
		pen:egg(1.25, 1.3, 1.5, 0, 0.62, -0.2, fur, body)
		pen:egg(0.98, 1.6, 0.98, 0, 1.05, 0.22, fur, { rx = -14, pass = true, name = "Body" })
		pen:egg(0.6, 1, 0.4, 0, 1.05, 0.62, "white", { rx = -12, pass = true })
		for _, x in { -1, 1 } do
			pen:tube({ x * 0.24, 0.9, 0.55 }, { x * 0.24, 0.12, 0.72 }, 0.3, fur, { pass = true, name = "Leg" })
			pen:egg(0.32, 0.22, 0.46, x * 0.24, 0.11, 0.82, "white", { pass = true, name = "Paw" })
			pen:egg(0.5, 0.5, 0.9, x * 0.52, 0.28, 0.1, fur, body)
		end
		local h = pen:at(0, 2.1, 0.4, o.look or pen.random:number(-28, 28), -8)
		h:egg(1.2, 1, 1.04, 0, 0, 0, fur, { pass = true, name = "Head" })
		h:egg(0.56, 0.36, 0.4, 0, -0.2, 0.42, "white", { pass = true })
		h:dot(0.13, 0, -0.08, 0.62, "#C98372", { pass = true, name = "Nose" })
		for _, x in { -1, 1 } do
			h:pyramid(0.42, 0.52, 0.26, x * 0.36, 0.34, 0, fur, { rz = -x * 14, pass = true, name = "Ear" })
			h:egg(0.19, 0.24, 0.1, x * 0.26, 0.06, 0.48, "dark", { ry = x * 24, pass = true, name = "Eye" })
		end
		local last = { 0.3, 0.2, -0.8 }
		for _, p in { { 1, 0.22, -0.62 }, { 1.3, 0.22, -0.1 }, { 1.05, 0.22, 0.35 } } do
			pen:beam(last, p, 0.3, 0.3, fur, { more = 0.12, pass = true, name = "Tail" })
			last = p
		end
	end,
}

return People
