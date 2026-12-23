--!strict
-- @part world/pieces/show | a stage with roof, lights and screen, and rows of seats around an arena | needs world/pen
--
-- The stage looks to +z, where the audience sits; its floor lies 4 studs high with steps on both sides.

local Show: { [string]: any } = {}

Show["show-stage"] = {
	say = "A stage 46 wide with a roof of beams, coloured lights, a screen, curtains and loudspeakers.", size = { 56, 34, 28 }, folder = "Buildings", flat = 10,
	options = { text = "words on the screen (TONIGHT)", look = "first light colour (glow)", look2 = "second light colour (glow2)" },
	make = function(pen: any, o: any)
		local W, D, H = 46, 22, 26
		local a, b = o.look or "glow", o.look2 or "glow2"
		-- the floor: boards with a dark front, a line of light at the edge
		pen:box(W, 3.6, D, 0, 0, 0, "board", { name = "Body" })
		for i = 0, 7 do
			pen:box(W / 8 - 0.1, 0.4, D + 0.6, -W / 2 + (i + 0.5) * W / 8, 3.6, 0, "plank~", { name = "Plank" })
		end
		pen:box(W - 2, 0.3, 0.3, 0, 2.7, D / 2 + 0.1, a, { name = "Light", pass = true })
		for i = -3, 3 do
			pen:box(0.5, 2.4, 0.4, i * 6.6, 0.2, D / 2 + 0.05, "frame")
		end
		for _, s in { -1, 1 } do
			for i = 0, 4 do
				pen:box(6, 0.79 * (5 - i), 1.5, s * (W / 2 - 5), 0, D / 2 + 0.8 + i * 1.5, if i % 2 == 0 then "stone" else "stone+", { name = "Step" })
			end
			-- towers of beams: four legs with crossed bars
			local t = pen:at(s * (W / 2 + 1.6), 0, D / 2 - 3)
			for _, x in { -1.1, 1.1 } do
				for _, z in { -1.1, 1.1 } do
					t:box(0.4, H, 0.4, x, 0, z, "metal", { name = "Beam" })
				end
			end
			for i = 0, 5 do
				local y = 1 + i * (H - 2) / 6
				t:beam({ -1.1, y, 1.1 }, { 1.1, y + (H - 2) / 6, 1.1 }, 0.22, 0.22, "metal", { pass = true, name = "Beam" })
				t:beam({ s * 1.1, y, 1.1 }, { s * 1.1, y + (H - 2) / 6, -1.1 }, 0.22, 0.22, "metal", { pass = true, name = "Beam" })
			end
			t:box(4, 0.8, 4, 0, 0, 0, "dark")
			pen:box(1, H - 2, 1, s * (W / 2 + 1.6), 0, -D / 2 + 1, "metal", { name = "Beam" })
			-- loudspeakers and curtains
			for i = 0, 2 do
				local box = pen:at(s * (W / 2 - 3), 4, D / 2 - 2.4 - i * 0.1, -s * 8)
				box:box(4, 3.7, 3, 0, i * 3.7, 0, "dark", { name = "Speaker" })
				box:pole(0.3, 2.6, 0, i * 3.7 + 1.7, 1.45, "dark+", { rx = 90, pass = true, name = "Speaker" })
				box:pole(0.4, 0.9, 0, i * 3.7 + 1.65, 1.5, "metal", { rx = 90, pass = true, name = "Speaker" })
			end
			for i = 0, 4 do
				pen:box(1.7, H - 7, 0.8, s * (W / 2 - 1 - i * 1.6), 4, -D / 2 + 1.4 + (i % 2) * 0.5, if i % 2 == 0 then "cloth" else "cloth-", { pass = true, name = "Curtain" })
			end
		end
		-- back wall with the screen
		pen:box(W, H - 4, 1, 0, 4, -D / 2 + 0.4, "board")
		for i = -3, 3 do -- the back is a wall of boxes on wheels: posts, a beam, a ladder to climb
			pen:box(0.8, H - 1, 0.8, i * 7, 0, -D / 2 - 0.4, "metal", { name = "Beam" })
		end
		for _, y in { 5, 14, 23 } do
			pen:box(W, 0.7, 0.6, 0, y, -D / 2 - 0.3, "metal", { name = "Beam" })
		end
		for i = 0, 2 do
			pen:box(5, 4.4, 4, -14 + i * 6.4, 0, -D / 2 - 3.4, if i == 1 then "accent2" else "board+", { ry = i * 7 - 6, name = "Case" })
		end
		local screen = pen:box(24, 12, 0.4, 0, 8.4, -D / 2 + 1.3, "accent2", { name = "Screen" })
		pen:box(25.4, 13.4, 0.5, 0, 7.7, -D / 2 + 1, "dark")
		pen:text(screen, "Back", o.text or "TONIGHT", { glow = 1.6, pixels = 24 })
		pen:light(screen, "Surface", { brightness = 1.4, range = 28, angle = 110, face = "Back" })
		-- the roof: two long beams, cross beams, a cloth over the back half
		for _, z in { D / 2 - 3, -D / 2 + 1 } do
			pen:box(W + 7, 1.2, 1.2, 0, H - 0.4, z, "metal", { name = "Beam" })
		end
		for i = -2, 2 do
			pen:box(0.7, 0.8, D - 4, i * 10.4, H + 0.6, -1, "metal", { name = "Beam" })
		end
		pen:bar(W + 5, 0.4, D * 0.72, 0, H + 2.4, -3.4, "cloth", { rx = -7, name = "Roof" })
		pen:bar(W + 5, 1.6, 0.4, 0, H + 2.7, D * 0.36 - 3.5, "cloth2", { name = "Roof", pass = true })
		-- lamps on the front beam: heads that look at the stage, each with a soft visible ray
		for i = 0, 5 do
			local x = -W / 2 + 4 + i * (W - 8) / 5
			local look = if i % 2 == 0 then a else b
			local head = pen:at(x, H - 1.4, D / 2 - 3, 0, 24 + (i % 3) * 5, (i - 2.5) * -5)
			head:pole(2, 1.5, 0, -1.6, 0, "dark", { pass = true, name = "Lamp" })
			local lens = head:pole(0.24, 1.2, 0, -1.8, 0, look, { pass = true, name = "Lens" })
			if i % 2 == 0 then
				head:light(lens, "Spot", { brightness = 4, range = 34, angle = 46, face = "Left" })
			end
			head:pole(17, 3.4, 0, -19, 0, look, { pass = true, name = "Ray", Transparency = 0.93, CastShadow = false })
		end
		-- a microphone, a drum, an instrument at the side
		pen:pole(4.6, 0.2, 2, 4, 5, "dark", { pass = true })
		pen:ball(0.6, 2, 8.7, 5.1, "metal", { pass = true })
		pen:pole(2.2, 3.4, -9, 4, -3, "accent")
		pen:pole(0.2, 3.5, -9, 6.1, -3, "white")
		pen:pole(1.4, 2, -12, 4.4, -1.6, "accent2")
		pen:pole(0.12, 2.6, -7, 8, -4, "gold", { rx = 12, pass = true })
		pen:pole(4, 0.2, -7, 4, -4, "metal", { pass = true })
	end,
}

Show["arena-seats"] = {
	say = "One segment of an arena: a wall towards the fight (+z) and two rising rows of seats behind it. The plan arena sets them in a circle.", size = { 14, 9, 15 }, folder = "Buildings",
	options = { w = "width at the wall (14)", far = "width at the back (16)", wall = "look of the wall (stone)", seat = "look of the seats (plank)", rows = "how many rows (2)" },
	make = function(pen: any, o: any)
		local w, far, rows = o.w or 14, o.far or 16.6, o.rows or 2
		local wall, seat = o.wall or "stone", o.seat or "plank"
		pen:box(w, 5.4, 1.4, 0, -0.4, -0.2, wall, { name = "Wall" })
		pen:box(w, 0.7, 2, 0, 5, -0.2, wall .. "+")
		pen:box(w - 0.1, 1, 1.9, 0, -0.4, -0.1, wall .. "-", { name = "Foot" })
		for i = 1, rows do
			local t = i / (rows + 0.6)
			local wide = w + (far - w) * t
			local y = 1.6 + i * 2.4
			pen:box(wide, y + 0.4, 4.4, 0, -0.4, -1 - i * 4.4 + 2.2, wall .. "-", { name = "Row" })
			pen:box(wide, 0.5, 2.6, 0, y, -1 - i * 4.4 + 1.6, seat .. "~", { name = "Seat" })
		end
		local wide = w + (far - w) * 0.98
		local z = -1 - rows * 4.4 - 0.6
		pen:box(wide, 1.6 + rows * 2.4 + 3.4, 1.2, 0, -0.4, z, wall)
		pen:box(wide, 0.6, 1.8, 0, 1.6 + rows * 2.4 + 3, z, wall .. "+")
		pen:box(1.6, 1.6 + rows * 2.4 + 5, 2.2, -wide / 2, -0.4, z, wall .. "+", { name = "Pillar" })
	end,
}

return Show
