--!strict
-- @part icons | over 100 icons drawn from plain frames in two colours, nothing is uploaded | needs nothing
--
-- UI.icon("coin", 24) draws one in the colours of the style. Directly:
--   Icons.draw("coin", 24, Color3.fromHex("FFC21A"), Color3.fromHex("B87A00")).Parent = someFrame
--   Icons.names()                          every name, sorted
--   Icons.add("anchor", "ring 12 5 3 2 a | line 12 8 12 21 2.4 a | arc 12 12 9 2.4 100 260 a")
--
-- An icon is one line of shapes on a grid of 24 x 24, x to the right, y down, later shapes on top. Tones: a first, b second colour.
--   disc x y radius tone                   ring x y radius width tone           arc x y radius width from to tone (degrees, 0 = up)
--   box x y w h corner tone [turn]         hoop x y w h corner width tone [turn]  (an empty box)
--   leaf x y w h tl tr br bl tone [turn]   (four corners of their own)          oval x y w h tone [turn]
--   line x1 y1 x2 y2 width tone            tri x1 y1 x2 y2 x3 y3 tone           star x y radius tone
--   pie x y radius from to tone            moon x y radius dx dy tone           (a disc with a round bite, dx dy = side of the bite)
-- Keep details at 1.4 or wider, else they vanish at 24 pixels. It does not draw outlines around a whole icon.

local Icons = {}

local SHAPES: { [string]: string } = {
	-- money and rewards
	coin = "disc 12 12 10.5 a | ring 12 12 8.4 1.5 b | box 12 12 3 8.6 1.4 b",
	coins = "disc 15.4 8.8 7.6 b | disc 9 14.4 8.2 a | ring 9 14.4 6.3 1.4 b | box 9 14.4 2.5 6.4 1.2 b",
	gem = "tri 2 10.2 22 10.2 12 21.8 a | box 12 7.4 11.6 5.8 0 a | tri 6.4 4.5 6.4 10.3 2 10.3 a | tri 17.6 4.5 17.6 10.3 22 10.3 a | tri 8 10.2 16 10.2 12 21.2 b | tri 8 10.2 16 10.2 12 5 b",
	cash = "box 12 12 21.5 13.5 2.4 a | ring 12 12 4.4 1.7 b | disc 5 12 1.4 b | disc 19 12 1.4 b",
	ticket = "box 12 12 21.5 13.5 2.6 a | box 16 8 1.6 2.4 0.7 b | box 16 12 1.6 2.4 0.7 b | box 16 16 1.6 2.4 0.7 b | line 6 10 11.4 10 1.7 b | line 6 14 9.6 14 1.7 b",
	tag = "box 14 12 14 12 2 a | tri 8.4 6 8.4 18 1.6 12 a | disc 7.6 12 1.6 b | line 12.6 12 17.6 12 1.8 b",
	chest = "leaf 12 8 20 8.4 6 6 0.4 0.4 a | box 12 16.6 20 8.4 1.8 a | box 12 12.3 20 1.8 0 b | box 12 13.4 5 6 1.4 b | disc 12 13.2 1.2 a",
	gift = "box 12 16 16.4 10.6 1.8 a | box 12 9 19.6 5 1.4 a | box 12 14 3.8 14.6 0 b | ring 8.5 4.4 3.4 1.8 b | ring 15.5 4.4 3.4 1.8 b",
	crown = "tri 2.8 18.4 2.8 7.4 10.8 18.4 a | tri 12 4.4 5 18.4 19 18.4 a | tri 21.2 18.4 21.2 7.4 13.2 18.4 a | box 12 19 18.4 4 1 a | disc 2.9 6.4 1.8 b | disc 12 3.4 1.9 b | disc 21.1 6.4 1.8 b | box 12 19 13 1.5 0.7 b",
	trophy = "ring 5.8 7.8 4.2 1.9 a | ring 18.2 7.8 4.2 1.9 a | leaf 12 8.8 12.4 12.6 1.2 1.2 6.2 6.2 a | box 12 16.6 2.8 5 0 a | box 12 20.4 11 3.2 1.3 b | star 12 8.2 3.6 b",
	medal = "box 8.4 5.6 5 10 0.6 b 20 | box 15.6 5.6 5 10 0.6 b -20 | disc 12 15 7.4 a | ring 12 15 5.6 1.4 b | star 12 15.2 3 b",
	star = "star 12 13 12 a",
	heart = "disc 8 9 5.6 a | disc 16 9 5.6 a | box 12 13 11.2 11.2 1 a 45 | arc 8 9 3.6 1.5 270 360 b",
	key = "ring 7.6 7.6 6.2 2.8 a | line 11.6 11.6 20.4 20.4 2.8 a | line 16.6 16.6 19.4 13.8 2.6 a | line 20 20 21.6 18.4 2.6 a | disc 7.6 7.6 1.3 b",
	lock = "hoop 12 7.8 10.4 11.6 5.2 2.4 b | box 12 15.4 17 12 2.6 a | disc 12 14.2 2 b | box 12 17 1.9 4 0.9 b",
	unlock = "hoop 16.6 7 9.6 11 4.8 2.3 b | box 10.4 15.4 17 12 2.6 a | disc 10.4 14.2 2 b | box 10.4 17 1.9 4 0.9 b",
	luck = "disc 8 7.6 4.3 a | disc 16 7.6 4.3 a | disc 8 15 4.3 a | disc 16 15 4.3 a | line 12.4 12 15.4 21.8 1.9 b | disc 12 11.3 2.4 b",
	dice = "box 12 12 19 19 3.8 a | disc 7.4 7.4 1.8 b | disc 16.6 7.4 1.8 b | disc 12 12 1.8 b | disc 7.4 16.6 1.8 b | disc 16.6 16.6 1.8 b",
	-- places and things to open
	bag = "hoop 12 5.2 7 6 3 1.9 a | leaf 12 14 17 16 6.4 6.4 3 3 a | box 12 17.2 10.6 5.8 1.6 b | line 7.4 10.4 16.6 10.4 1.6 b",
	shop = "box 12 16 17 11 1.4 a | box 9 18 4.6 7 0.8 b | box 15.6 16.6 4.4 4 0.8 b | box 3.9 5.6 5.6 5.4 0.6 a | box 9.3 5.6 5.5 5.4 0 b | box 14.7 5.6 5.5 5.4 0 a | box 20.1 5.6 5.6 5.4 0.6 b | disc 3.9 8.4 2.8 a | disc 9.3 8.4 2.75 b | disc 14.7 8.4 2.75 a | disc 20.1 8.4 2.8 b",
	cart = "line 2.4 4.6 5.4 4.6 2.2 a | line 5.4 4.6 8.4 15.8 2.2 a | box 14 10.6 11.6 7.4 0.8 a | tri 6 6.9 8.8 6.9 8.8 14.3 a | tri 19.4 6.9 22.2 6.9 19.4 14.3 a | disc 10 19.6 2.2 b | disc 17.8 19.6 2.2 b",
	house = "box 17.4 6.6 3 6 0.4 a | tri 12 2.4 1.6 12.4 22.4 12.4 a | box 12 16.4 15 9.6 1.2 a | box 12 18 4.4 6.4 0.8 b",
	map = "box 5.3 11.4 6.8 16.8 0.8 a | box 12 13 6.8 16.8 0.4 b | box 18.7 11.4 6.8 16.8 0.8 a | line 17 7.8 20.2 11 1.5 b | line 20.2 7.8 17 11 1.5 b | disc 5.2 15.6 1.3 b | disc 5.4 11 1 b",
	pin = "leaf 12 10 14.4 14.4 7.2 7.2 0.6 7.2 a 45 | disc 12 10 3.1 b",
	compass = "ring 12 12 10.8 2.1 a | tri 17 7 10.2 9.8 14.2 13.8 a | tri 7 17 9.8 10.2 13.8 14.2 b",
	flag = "line 5.4 3 5.4 21.4 2.2 b | tri 6.8 3 6.8 14.6 22 8.8 a",
	quest = "box 12 12 14.4 17 0.6 a | box 12 3.8 19 3.8 1.9 b | box 12 20.2 19 3.8 1.9 b | line 8 9 16 9 1.6 b | line 8 12.2 16 12.2 1.6 b | line 8 15.4 13 15.4 1.6 b",
	book = "leaf 7 12 9.8 17 2.4 0.4 0.4 2.4 a | leaf 17 12 9.8 17 0.4 2.4 2.4 0.4 a | line 12 5 12 20 1.5 b | line 5 8.4 8.6 8.4 1.5 b | line 5 12 8.6 12 1.5 b | line 15.4 8.4 19 8.4 1.5 b",
	calendar = "box 12 13 19.6 17 2.6 a | leaf 12 6.8 19.6 4.8 2.4 2.4 0 0 b | line 7.4 2.6 7.4 6.2 2.2 a | line 16.6 2.6 16.6 6.2 2.2 a | box 7.4 13 3 3 0.7 b | box 12 13 3 3 0.7 b | box 16.6 13 3 3 0.7 b | box 7.4 17.6 3 3 0.7 b",
	clock = "disc 12 12 10.8 a | line 12 12.4 12 6 2.2 b | line 12 12.4 16.2 14.6 2.2 b",
	hourglass = "tri 5.2 4 18.8 4 12 13 a | tri 5.2 20 18.8 20 12 11 a | line 5 3.6 19 3.6 2.6 b | line 5 20.4 19 20.4 2.6 b",
	-- fights and tools
	sword = "box 14.2 9.8 4 14 0 a 45 | tri 17.7 3.5 20.5 6.3 21.9 2.1 a | line 17.4 6.6 10.6 13.4 1.4 b | line 5.6 11.4 12.6 18.4 2.8 b | line 8.2 15.8 4.6 19.4 2.8 a | disc 3.9 20.1 2 b",
	shield = "leaf 12 8.2 17.6 11.4 2 2 0 0 a | tri 3.2 13.8 20.8 13.8 12 22.4 a | leaf 16.4 8.2 8.8 11.4 0 2 0 0 b | tri 12 13.8 20.8 13.8 12 22.4 b",
	bow = "arc 7 12 10.6 2.4 8 172 a | line 8.4 2.6 8.4 21.4 1.4 b | line 2.6 12 18 12 1.9 b | tri 22.6 12 17 8.6 17 15.4 b",
	bolt = "tri 15 1.6 4.6 13.8 13.4 13.8 a | tri 9 22.4 19.4 10.2 10.6 10.2 a",
	fire = "leaf 12 13.4 14.4 14.4 1 7.2 7.2 7.2 a 45 | leaf 17 11.6 7.4 7.4 0.6 3.7 3.7 3.7 a 58 | leaf 12 16.6 7.4 7.4 0.6 3.7 3.7 3.7 b 45",
	bomb = "disc 10.4 14 8.2 a | box 16.2 8.2 5 5 0.9 a 45 | arc 20 9.6 4.4 1.8 270 360 b | disc 20.6 4.6 2.2 b | arc 10.4 14 5.6 1.7 275 345 b",
	skull = "disc 12 10.2 8.8 a | box 12 17.6 10 6.8 1.8 a | disc 8.5 11 2.5 b | disc 15.5 11 2.5 b | tri 12 13 10.5 15.8 13.5 15.8 b | box 10.4 19.8 1.3 3 0.5 b | box 13.6 19.8 1.3 3 0.5 b",
	target = "ring 12 12 10.8 2.7 a | ring 12 12 6.2 2.4 b | disc 12 12 2 a",
	potion = "box 12 3.6 6.8 2.8 1 b | box 12 7 4.4 5.4 0 a | disc 12 15 7.6 a | pie 12 15 5.8 90 270 b | disc 13.6 12.6 1.1 b",
	wand = "line 3.8 20.2 13.6 10.4 2.8 b | star 16.4 8 7 a | disc 6 6.6 1.4 a | disc 20 18.4 1.4 a",
	hammer = "line 4.6 20 13.4 9.8 2.8 b | box 15 8 14 6.6 1.4 a 41",
	pickaxe = "line 4.6 20 15.4 8 2.6 b | arc 7.6 15.6 14 3.2 12 82 a",
	axe = "line 5.6 21 14.6 3.4 2.6 b | box 14.6 8.4 5 7 0.6 a 27 | pie 12.4 7.2 11 82 152 a",
	-- nature and food
	fish = "leaf 10 12 11.6 11.6 5.8 0.8 5.8 0.8 a 45 | tri 15.4 12 22 6.6 22 17.4 a | disc 6.4 10.6 1.4 b | arc 7.6 12 5 1.5 50 130 b",
	rod = "line 3.8 21 17.4 3.6 2.2 a | line 17.4 3.6 19.8 13.6 1.4 b | arc 17.6 15 3.1 1.6 90 270 b | disc 8.8 16.8 2.6 b",
	seed = "leaf 12 15 11.6 11.6 1 5.8 5.8 5.8 a 45 | line 12 8.4 12 3.6 1.8 b | leaf 15.4 3.6 5.6 5.6 2.8 0.4 2.8 0.4 b | arc 12 15.4 3.8 1.6 180 265 b",
	leaf = "leaf 12.8 11.2 16 16 8 0.8 8 0.8 a | line 3 21 15 9 2 b | line 11 13 11 8.6 1.5 b | line 11 13 15.4 13 1.5 b",
	flower = "disc 12 5.4 4 a | disc 18.3 9.9 4 a | disc 15.9 17.3 4 a | disc 8.1 17.3 4 a | disc 5.7 9.9 4 a | disc 12 12 3.7 b",
	tree = "box 12 19.8 3.8 5.4 0.8 b | tri 12 1.4 4.8 9.8 19.2 9.8 a | tri 12 5.8 3 17.4 21 17.4 a",
	egg = "oval 12 13.4 16 18.4 a | oval 12 11.4 13 18.4 a | disc 8.6 10.4 1.7 b | disc 14.8 13.6 2.3 b | disc 9.6 17 1.5 b | disc 13.2 6.8 1.2 b",
	paw = "oval 12 16.4 11.6 9.4 a | oval 4.4 11 4.4 6 a -22 | oval 9 5.8 4.6 6.6 a -8 | oval 15 5.8 4.6 6.6 a 8 | oval 19.6 11 4.4 6 a 22",
	apple = "oval 8.6 14.2 12 14.8 a | oval 15.4 14.2 12 14.8 a | line 12 8.2 12.8 3.8 1.8 b | leaf 16.2 4.4 5.6 5.6 2.8 0.4 2.8 0.4 b",
	meat = "line 13 13 18.8 18.8 3 b | disc 20.6 18.2 2.1 b | disc 18.2 20.6 2.1 b | oval 9.4 9.4 16.4 13.4 a 45 | arc 8.6 8.6 4.2 1.6 270 360 b",
	wood = "box 12 7.6 20.6 7.4 3.7 a | box 12 16.4 20.6 7.4 3.7 a | disc 5.4 7.6 3.7 b | disc 5.4 16.4 3.7 b | ring 5.4 7.6 2.2 1 a | ring 5.4 16.4 2.2 1 a",
	stone = "box 12 14.4 19.6 11.6 4.4 a | box 10.8 10.4 11.6 9.4 3.4 a 18 | line 14.6 7.8 12.6 11.4 1.6 b | line 12.6 11.4 15.6 14 1.6 b | line 15.6 14 14.2 18.2 1.6 b",
	drop = "leaf 12 14 14 14 0.8 7 7 7 a 45 | arc 12 14.4 4.6 1.7 180 265 b",
	snow = "line 12 2.4 12 21.6 2.1 a | line 3.7 7.2 20.3 16.8 2.1 a | line 20.3 7.2 3.7 16.8 2.1 a | line 9 3.6 12 6.4 1.6 a | line 15 3.6 12 6.4 1.6 a | line 9 20.4 12 17.6 1.6 a | line 15 20.4 12 17.6 1.6 a | disc 12 12 2.7 b",
	sun = "disc 12 12 5.6 a | line 12 1.8 12 4 2.2 b | line 12 20 12 22.2 2.2 b | line 1.8 12 4 12 2.2 b | line 20 12 22.2 12 2.2 b | line 4.8 4.8 6.4 6.4 2.2 b | line 19.2 4.8 17.6 6.4 2.2 b | line 4.8 19.2 6.4 17.6 2.2 b | line 19.2 19.2 17.6 17.6 2.2 b",
	moon = "moon 12 12 10.4 6.4 -3.6 a | disc 17.6 8 1.3 b | disc 20.6 13 1 b",
	cloud = "disc 6.8 14.6 4.8 a | disc 12.6 10.6 6.6 a | disc 18 14.8 4.4 a | box 12.4 16.8 12 5.2 2 a | line 8 17.2 14.6 17.2 1.6 b",
	-- moving
	boat = "box 12 18 11 5.6 1.6 a | tri 1.8 15.2 7.4 15.2 7.4 20.8 a | tri 22.2 15.2 16.6 15.2 16.6 20.8 a | line 12 2.8 12 15 1.8 b | tri 13.6 3.4 13.6 13.4 20.8 13.4 a | tri 10.4 6 10.4 13.4 4.8 13.4 b",
	car = "leaf 12 8.8 14 7.4 3.8 3.8 0.2 0.2 a | box 12 14.6 21.6 7 2.2 a | leaf 8.8 9 5 4 2.2 0.4 0.3 0.3 b | leaf 15.2 9 5 4 0.4 2.2 0.3 0.3 b | disc 6.6 18 3 b | disc 17.4 18 3 b | disc 6.6 18 1.2 a | disc 17.4 18 1.2 a",
	boot = "leaf 9 9 8 13 1.4 1.4 0 0 a | leaf 12.6 16 15.2 6.4 0.4 3.4 0.6 1 a | box 12.6 20.2 16 2.4 1.2 b | line 6.6 6.8 11.4 6.8 1.7 b",
	feet = "oval 7.2 8 6 9.6 a -8 | disc 7.9 16 2.5 a | oval 16.8 11 6 9.6 b 8 | disc 16.1 19 2.5 b",
	jump = "line 12 16.6 12 5 3 a | line 12 4.6 6.2 10.4 3 a | line 12 4.6 17.8 10.4 3 a | line 5 21 19 21 2.4 b",
	arrow = "line 3.8 12 19 12 3.2 a | line 20 12 13.4 5.4 3.2 a | line 20 12 13.4 18.6 3.2 a",
	back = "line 5 12 20.2 12 3.2 a | line 4 12 10.6 5.4 3.2 a | line 4 12 10.6 18.6 3.2 a",
	left = "line 15.4 4.4 7.8 12 3.6 a | line 7.8 12 15.4 19.6 3.6 a",
	right = "line 8.6 4.4 16.2 12 3.6 a | line 16.2 12 8.6 19.6 3.6 a",
	up = "line 4.4 15.8 12 8.2 3.6 a | line 12 8.2 19.6 15.8 3.6 a",
	down = "line 4.4 8.2 12 15.8 3.6 a | line 12 15.8 19.6 8.2 3.6 a",
	swap = "line 3.8 7.2 19 7.2 2.6 a | line 19.8 7.2 15.8 3.2 2.6 a | line 19.8 7.2 15.8 11.2 2.6 a | line 20.2 16.8 5 16.8 2.6 b | line 4.2 16.8 8.2 12.8 2.6 b | line 4.2 16.8 8.2 20.8 2.6 b",
	refresh = "arc 12 12.6 9.4 2.8 66 362 a | tri 11.6 0.2 11.6 9 18 4.6 a",
	-- signs
	gear = "box 12 12 5 21.4 1.2 a | box 12 12 5 21.4 1.2 a 45 | box 12 12 5 21.4 1.2 a 90 | box 12 12 5 21.4 1.2 a 135 | disc 12 12 8 a | disc 12 12 3.5 b",
	search = "ring 10 10 7.9 2.8 a | line 15.8 15.8 20.6 20.6 3.4 a | arc 10 10 3.8 1.5 270 360 b",
	plus = "line 12 4 12 20 3.8 a | line 4 12 20 12 3.8 a",
	minus = "line 4 12 20 12 3.8 a",
	check = "line 3.8 12.8 9.4 18.4 3.8 a | line 9.4 18.4 20.2 6 3.8 a",
	cross = "line 5.4 5.4 18.6 18.6 3.8 a | line 18.6 5.4 5.4 18.6 3.8 a",
	menu = "line 4 6 20 6 2.8 a | line 4 12 20 12 2.8 a | line 4 18 20 18 2.8 a",
	list = "disc 4.4 6 1.9 b | disc 4.4 12 1.9 b | disc 4.4 18 1.9 b | line 9.8 6 20.4 6 2.6 a | line 9.8 12 20.4 12 2.6 a | line 9.8 18 20.4 18 2.6 a",
	grid = "box 7 7 8.4 8.4 2 a | box 17 7 8.4 8.4 2 b | box 7 17 8.4 8.4 2 b | box 17 17 8.4 8.4 2 a",
	info = "disc 12 12 10.8 a | disc 12 7 1.9 b | box 12 14 3.3 8.4 1.5 b",
	question = "disc 12 12 10.8 a | arc 12 9.4 4.4 2.4 278 474 b | line 14 11.4 12 13.7 2.4 b | disc 12 17.7 1.6 b",
	alert = "tri 12 2.6 2 20.4 22 20.4 a | line 12 4 3 20 2 a | line 12 4 21 20 2 a | line 3 20.4 21 20.4 2 a | line 12 9.6 12 14 2.6 b | disc 12 17.8 1.5 b",
	bell = "disc 12 3.8 1.8 a | leaf 12 11.4 13.6 14.4 6.8 6.8 0.6 0.6 a | box 12 17.8 19 2.9 1.45 a | pie 12 20 2.9 90 270 b",
	play = "tri 7.4 4.6 7.4 19.4 19.6 12 a | line 7.4 5 7.4 19 2.8 a | line 7.4 5 19 12 2.8 a | line 7.4 19 19 12 2.8 a",
	pause = "box 7.8 12 4.6 16 1.6 a | box 16.2 12 4.6 16 1.6 a",
	trash = "box 12 3.6 7 3 1.2 a | box 12 6.2 18.4 3 1.4 a | leaf 12 15 14.4 13.6 0.4 0.4 2.6 2.6 a | line 9.2 11.6 9.2 18 1.7 b | line 14.8 11.6 14.8 18 1.7 b",
	pencil = "box 13.8 10.2 5.6 14.6 1.2 a 45 | tri 6.4 13.4 10.6 17.6 3 21 b | line 16 5.2 18.8 8 1.5 b",
	eye = "oval 12 12 22 14.4 a | disc 12 12 4.4 b | disc 12 12 1.7 a",
	hidden = "oval 12 12 22 14.4 a | disc 12 12 4.4 b | line 4 20 20 4 2.8 b",
	-- sound and people
	music = "line 9 5.6 9 17 2.2 a | line 19.4 3.6 19.4 15 2.2 a | line 9 5.2 19.4 3.4 3.4 a | oval 6.4 17.8 7.4 5.8 a -18 | oval 16.8 15.8 7.4 5.8 a -18",
	sound = "box 5 12 6 7.4 1.2 a | tri 3.6 12 12.4 3.6 12.4 20.4 a | arc 11.4 12 6.2 2.2 45 135 b | arc 11.4 12 10.6 2.2 45 135 b",
	mute = "box 5 12 6 7.4 1.2 a | tri 3.6 12 12.4 3.6 12.4 20.4 a | line 16 9 21.6 15 2.3 b | line 21.6 9 16 15 2.3 b",
	chat = "box 12 10.4 21 14.6 4.6 a | tri 5.6 15.4 12 15.4 5.6 21.8 a | disc 7.4 10.4 1.6 b | disc 12 10.4 1.6 b | disc 16.6 10.4 1.6 b",
	mail = "box 12 12 21.4 15.6 2.4 a | line 3.6 6.8 12 13 1.9 b | line 20.4 6.8 12 13 1.9 b",
	person = "disc 12 7 5 a | leaf 12 18 17.6 9.4 7.6 7.6 1.6 1.6 a",
	people = "disc 17.4 8 3.9 b | leaf 17.2 17.4 11.4 8 5 5 1.4 1.4 b | disc 8.8 7.6 4.6 a | leaf 8.8 18 15.4 9 6.6 6.6 1.6 1.6 a",
	friend = "disc 9 7.4 4.6 a | leaf 9 17.8 15 8.8 6.6 6.6 1.6 1.6 a | line 19.4 6 19.4 13.2 2.4 b | line 15.8 9.6 23 9.6 2.4 b",
	hand = "box 12.6 15.8 11.8 10.4 4.4 a | line 8.1 14 8.1 6 2.7 a | line 11.3 13 11.3 3.8 2.7 a | line 14.5 13 14.5 4.2 2.7 a | line 17.5 14.4 17.5 6.8 2.5 a | line 8.6 18 4.2 13.2 2.7 a",
	shirt = "box 12 13.6 12 15.2 1.4 a | box 5.6 7.8 6.4 7.6 1.4 a 35 | box 18.4 7.8 6.4 7.6 1.4 a -35 | pie 12 5.8 3.4 90 270 b",
	hat = "leaf 12 9.6 12.6 11 4.4 4.4 0.4 0.4 a | box 12 17 22 4 2 a | box 12 13.4 12.6 2.6 0 b",
	palette = "oval 12 12 21.6 18.4 a | disc 6.8 10.4 1.8 b | disc 11 7 1.8 b | disc 16 8.2 1.8 b | disc 15.6 15.2 2.7 b",
	camera = "box 12 6.2 8.4 4.4 1.4 a | box 12 13.2 21.4 14.4 2.8 a | disc 12 13.2 4.9 b | disc 12 13.2 2.4 a | disc 18.8 9.2 1.2 b",
	link = "hoop 8.4 15.6 12.4 7.4 3.7 2.5 a -45 | hoop 15.6 8.4 12.4 7.4 3.7 2.5 b -45",
	share = "line 6.4 12 17.6 5.6 2 b | line 6.4 12 17.6 18.4 2 b | disc 6 12 3.6 a | disc 18 5.4 3.6 a | disc 18 18.6 3.6 a",
	pad = "box 12 12.4 21.6 12.6 6 a | line 5.2 12.4 9.8 12.4 2.1 b | line 7.5 10.1 7.5 14.7 2.1 b | disc 15.4 14.2 1.6 b | disc 18.2 10.8 1.6 b",
	mouse = "box 12 12 13 20 6.5 a | line 12 6 12 9.6 2.2 b",
	phone = "box 12 12 12.4 21 2.6 a | box 12 11 9.2 14.6 0.6 b | disc 12 20 1 b",
	spark = "tri 9.2 12 14.8 12 12 1.2 a | tri 9.2 12 14.8 12 12 22.8 a | tri 12 9.2 12 14.8 1.2 12 a | tri 12 9.2 12 14.8 22.8 12 a | disc 19.2 4.8 1.7 b | disc 4.8 19.2 1.7 b",
	robot = "line 12 2.6 12 6 1.8 b | disc 12 2.8 1.7 b | box 12 12 18 13 3.4 a | disc 8 11.6 2 b | disc 16 11.6 2 b | line 9 15.6 15 15.6 1.6 b | box 12 21 10 2.6 1.2 a",
	planet = "disc 12 12 7.6 a | oval 12 12 23 6.4 b -22 | oval 12 11.7 17 3.4 a -22 | pie 12 12 7.6 -112 68 a",
	rocket = "leaf 12 9.6 8.6 16 4.3 4.3 1 1 a | tri 7.8 12 7.8 18.4 3.4 19.6 b | tri 16.2 12 16.2 18.4 20.6 19.6 b | disc 12 8.4 2.2 b | leaf 12 20 4.6 4.6 2.3 2.3 0.4 2.3 b 45",
}

-- Colours that belong to a thing itself; everything else takes the two colours of the style.
Icons.own = {
	coin = "gold", coins = "gold", star = "gold", crown = "gold", trophy = "gold", medal = "gold", key = "gold", sun = "gold", heart = "bad", fire = "bad",
} :: { [string]: string }

local PIXELS = 1.7 -- device pixels per unit, only for the soft edge of cut shapes

-- grow: how much larger every shape is drawn; the first of two passes makes the outline this way.
type Pen = { box: Frame, size: number, a: Color3, b: Color3, grow: number }

local function plate(pen: Pen, x: number, y: number, w: number, h: number, tone: string, turn: number?): Frame
	local f = Instance.new("Frame")
	f.AnchorPoint = Vector2.new(0.5, 0.5)
	f.Position = UDim2.fromScale(x / 24, y / 24)
	f.Size = UDim2.fromScale(w / 24, h / 24)
	f.Rotation = turn or 0
	f.BorderSizePixel = 0
	f.BackgroundColor3 = if tone == "b" then pen.b else pen.a
	f.Parent = pen.box
	return f
end

local function round(f: Frame, radius: number, w: number, h: number)
	if radius > 0 then
		local corner = Instance.new("UICorner")
		corner.CornerRadius = UDim.new(math.min(0.5, radius / math.min(w, h)), 0)
		corner.Parent = f
	end
end

local function stroke(f: Frame, width: number, w: number, h: number): UIStroke
	local s = Instance.new("UIStroke")
	s.Color = f.BackgroundColor3
	s.StrokeSizingMode = Enum.StrokeSizingMode.ScaledSize
	s.Thickness = width / math.min(w, h)
	s.BorderStrokePosition = Enum.BorderStrokePosition.Inner
	s.Parent = f
	f.BackgroundTransparency = 1
	return s
end

-- Visible up to t, gone behind it (or the other way round), with an edge one pixel soft.
local function cut(parent: Instance, t: number, soft: number, kind: Enum.GradientType, turn: number, inside: boolean?): UIGradient
	local from, to = if inside then 1 else 0, if inside then 0 else 1
	local first, last = math.clamp(t - soft / 2, 0.0005, 0.998), math.clamp(t + soft / 2, 0.001, 0.9985)
	local g = Instance.new("UIGradient")
	g.Type = kind
	g.Rotation = turn
	g.Transparency = NumberSequence.new({
		NumberSequenceKeypoint.new(0, from), NumberSequenceKeypoint.new(first, from), NumberSequenceKeypoint.new(math.max(last, first + 0.0005), to), NumberSequenceKeypoint.new(1, to),
	})
	g.Parent = parent
	return g
end

local function line(pen: Pen, x1: number, y1: number, x2: number, y2: number, width: number, tone: string)
	local dx, dy = x2 - x1, y2 - y1
	local long = math.sqrt(dx * dx + dy * dy) + width
	round(plate(pen, (x1 + x2) / 2, (y1 + y2) / 2, long, width, tone, math.deg(math.atan2(dy, dx))), width / 2, long, width)
end

-- One half of a triangle: a box of a x h in its own turned space, cut from one lower corner to the top.
local function half(pen: Pen, fx: number, fy: number, ux: number, uy: number, a: number, h: number, side: number, tone: string)
	local lap = math.min(0.35, a / 4) -- reaches a little over the middle, so the two halves leave no seam
	local w = a + lap
	local mx, my = side * (a - lap) / 2, h / 2 -- middle of the box: along the base, and up
	local f = plate(pen, fx + ux * mx + uy * my, fy + uy * mx - ux * my, w, h, tone, math.deg(math.atan2(uy, ux)))
	-- the slanted side runs from (side * a, 0) to (0, h); its normal points outwards
	local nx, ny = side * h, a
	local long = math.sqrt(nx * nx + ny * ny)
	nx, ny = nx / long, ny / long
	local reach = math.min(w / math.abs(nx), h / math.abs(ny)) -- a turned gradient runs from edge to edge through the middle
	local t = 0.5 + ((side * a - mx) * nx + (0 - my) * ny) / reach
	cut(f, t, 24 / (reach * pen.size * PIXELS), Enum.GradientType.Linear, math.deg(math.atan2(-ny, nx)))
end

-- The base is a side that lies straight, else the side between the first two points, else the longest: the base has a hard edge.
local function tri(pen: Pen, x1: number, y1: number, x2: number, y2: number, x3: number, y3: number, tone: string, open: boolean?)
	if pen.grow > 0 then
		local w = pen.grow * 2
		if not open then
			line(pen, x1, y1, x2, y2, w, tone)
		end
		line(pen, x2, y2, x3, y3, w, tone)
		line(pen, x3, y3, x1, y1, w, tone)
	end
	local p = { { x1, y1 }, { x2, y2 }, { x3, y3 } }
	local best, from = -1, 1
	for i = 1, 3 do
		local q, r, top = p[i], p[i % 3 + 1], p[(i + 1) % 3 + 1]
		local dx, dy = r[1] - q[1], r[2] - q[2]
		local long = math.sqrt(dx * dx + dy * dy)
		local along = ((top[1] - q[1]) * dx + (top[2] - q[2]) * dy) / long
		if along > -0.01 and along < long + 0.01 then
			local worth = long / 100 + (if dx == 0 or dy == 0 then 2 elseif i == 1 then 1 else 0)
			if worth > best then
				best, from = worth, i
			end
		end
	end
	local q, r, top = p[from], p[from % 3 + 1], p[(from + 1) % 3 + 1]
	local base = math.sqrt((r[1] - q[1]) ^ 2 + (r[2] - q[2]) ^ 2)
	local ux, uy = (r[1] - q[1]) / base, (r[2] - q[2]) / base
	local h = (top[1] - q[1]) * uy - (top[2] - q[2]) * ux
	if h < 0 then -- the top must lie above the base in turned space
		q, r, ux, uy, h = r, q, -ux, -uy, -h
	end
	local along = (top[1] - q[1]) * ux + (top[2] - q[2]) * uy
	local fx, fy = q[1] + ux * along, q[2] + uy * along
	if along > 0.05 then
		half(pen, fx, fy, ux, uy, along, h, -1, tone)
	end
	if base - along > 0.05 then
		half(pen, fx, fy, ux, uy, base - along, h, 1, tone)
	end
end

local DRAW: { [string]: (Pen, { number }, string) -> () } = {
	box = function(pen, n, tone)
		local g = pen.grow
		round(plate(pen, n[1], n[2], n[3] + g * 2, n[4] + g * 2, tone, n[6]), n[5] + g, n[3] + g * 2, n[4] + g * 2)
	end,
	hoop = function(pen, n, tone)
		local w, h = n[3] + pen.grow * 2, n[4] + pen.grow * 2
		local f = plate(pen, n[1], n[2], w, h, tone, n[7])
		round(f, n[5] + pen.grow, w, h)
		stroke(f, n[6] + pen.grow * 2, w, h)
	end,
	leaf = function(pen, n, tone)
		local w, h = n[3] + pen.grow * 2, n[4] + pen.grow * 2
		local f = plate(pen, n[1], n[2], w, h, tone, n[9])
		local corner = Instance.new("UICorner")
		for i, name in { "TopLeftRadius", "TopRightRadius", "BottomRightRadius", "BottomLeftRadius" } do
			(corner :: any)[name] = UDim.new(math.min(0.5, (n[4 + i] + pen.grow) / math.min(w, h)), 0)
		end
		corner.Parent = f
	end,
	oval = function(pen, n, tone)
		local w, h = n[3] + pen.grow * 2, n[4] + pen.grow * 2
		cut(plate(pen, n[1], n[2], w, h, tone, n[5]), 0.985, 48 / (math.min(w, h) * pen.size * PIXELS), Enum.GradientType.Elliptical, 0)
	end,
	disc = function(pen, n, tone)
		local d = (n[3] + pen.grow) * 2
		round(plate(pen, n[1], n[2], d, d, tone), d / 2, d, d)
	end,
	ring = function(pen, n, tone)
		local d = (n[3] + pen.grow) * 2
		local f = plate(pen, n[1], n[2], d, d, tone)
		round(f, d / 2, d, d)
		stroke(f, n[4] + pen.grow * 2, d, d)
	end,
	arc = function(pen, n, tone)
		local d, more = (n[3] + pen.grow) * 2, math.deg(pen.grow / n[3])
		local f = plate(pen, n[1], n[2], d, d, tone)
		round(f, d / 2, d, d)
		cut(stroke(f, n[4] + pen.grow * 2, d, d), math.min(1, (n[6] - n[5] + more * 2) / 360), 0.006, Enum.GradientType.Conical, n[5] - more - 90)
	end,
	pie = function(pen, n, tone)
		local d, more = (n[3] + pen.grow) * 2, math.deg(pen.grow / n[3])
		local f = plate(pen, n[1], n[2], d, d, tone)
		round(f, d / 2, d, d)
		cut(f, math.min(1, (n[5] - n[4] + more * 2) / 360), 0.006, Enum.GradientType.Conical, n[4] - more - 90)
	end,
	moon = function(pen, n, tone)
		local r = n[3] + pen.grow
		local f = plate(pen, n[1], n[2], r * 2, r * 2, tone)
		round(f, r, r * 2, r * 2)
		cut(f, (n[3] * 0.86 - pen.grow) / r, 24 / (r * pen.size * PIXELS), Enum.GradientType.Radial, 0, true).Offset = Vector2.new(n[4] / r / 2, n[5] / r / 2)
	end,
	line = function(pen, n, tone)
		line(pen, n[1], n[2], n[3], n[4], n[5] + pen.grow * 2, tone)
	end,
	tri = function(pen, n, tone)
		tri(pen, n[1], n[2], n[3], n[4], n[5], n[6], tone)
	end,
	star = function(pen, n, tone)
		for i = 0, 4 do
			local angle = math.rad(72 * i)
			local dx, dy, wide = math.sin(angle), -math.cos(angle), n[3] * 0.33
			tri(pen, n[1] - dy * wide, n[2] + dx * wide, n[1] + dy * wide, n[2] - dx * wide, n[1] + dx * n[3], n[2] + dy * n[3], tone, true)
		end
	end,
}

function Icons.names(): { string }
	local list = {}
	for name in SHAPES do
		table.insert(list, name)
	end
	table.sort(list)
	return list
end

function Icons.has(name: string): boolean
	return SHAPES[name] ~= nil
end

-- One more icon for this game, in the same language of shapes.
function Icons.add(name: string, shapes: string)
	SHAPES[name] = shapes
end

-- Pictures of the owner in place of drawn icons, as soon as he has uploaded some: one file each, or many in one file.
--   Icons.use({ coin = { image = "rbxassetid://123" }, fish = { image = "rbxassetid://456", at = Vector2.new(256, 0), size = Vector2.new(128, 128) } })
-- They are shown in their own colours everywhere UI.icon is used.
export type Picture = { image: string, at: Vector2?, size: Vector2? }
local pictures: { [string]: Picture } = {}

function Icons.use(new: { [string]: Picture })
	for name, picture in new do
		pictures[name] = picture
		SHAPES[name] = SHAPES[name] or "" -- a name that only exists as a picture
	end
end

function Icons.picture(name: string): Picture?
	return pictures[name]
end

function Icons.shapes(name: string): string
	return SHAPES[name]
end

local kept: { [string]: Frame } = {}

local function paint(pen: Pen, name: string)
	for shape in SHAPES[name]:gmatch("[^|]+") do
		local word, tone, n = nil :: string?, "a", {}
		for part in shape:gmatch("%S+") do
			local number = tonumber(part)
			if number then
				table.insert(n, number)
			elseif not word then
				word = part
			else
				tone = part
			end
		end
		local draw = DRAW[word :: string]
		if not draw then
			error(`Icon "{name}": there is no shape "{word}".`, 3)
		end
		draw(pen, n, tone)
	end
end

-- A frame of size x size with the icon in it, with an outline of `wide` grid units when `outline` is a colour.
-- The same icon is drawn once and copied from then on.
function Icons.draw(name: string, size: number, a: Color3, b: Color3, outline: Color3?, wide: number?): Frame
	if not SHAPES[name] then
		local near = {}
		for _, other in Icons.names() do
			if other:sub(1, 2) == name:sub(1, 2):lower() then
				table.insert(near, other)
			end
		end
		error(`There is no icon "{name}".{if #near > 0 then ` Near it: {table.concat(near, ", ")}.` else ""} Icons.names() lists all, Icons.add makes a new one.`, 2)
	end
	local picture = pictures[name]
	if picture then
		local label = Instance.new("ImageLabel")
		label.Name, label.Size, label.BackgroundTransparency, label.BorderSizePixel = "Icon", UDim2.fromOffset(size, size), 1, 0
		label.Image, label.ScaleType = picture.image, Enum.ScaleType.Fit
		if picture.at then
			label.ImageRectOffset = picture.at
		end
		if picture.size then
			label.ImageRectSize = picture.size
		end
		return label :: any
	end
	local key = `{name} {size} {a:ToHex()} {b:ToHex()} {if outline then outline:ToHex() else "-"} {wide or 0}`
	if not kept[key] then
		local box = Instance.new("Frame")
		box.Name = "Icon"
		box.Size = UDim2.fromOffset(size, size)
		box.BackgroundTransparency = 1
		box.BorderSizePixel = 0
		if outline then
			paint({ box = box, size = size, a = outline, b = outline, grow = wide or 1.5 }, name)
		end
		paint({ box = box, size = size, a = a, b = b, grow = 0 }, name)
		kept[key] = box
	end
	return kept[key]:Clone()
end

return Icons
