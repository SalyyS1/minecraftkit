--!strict
-- The plan of this world. make.luau builds it: change places here, not there. x runs to the right, z towards the sea.
return {
	-- the ready arrangement of the kit it stands on (rbx parts --world lists all), and its options
	place = "harbour",
	with = {},
	-- the board with the name of the game; deck = true: it stands on the boards of the dock
	sign = { x = 14.2, z = 74, face = { 2, 90 }, deck = true, w = 5.6, h = 1.9, high = 2 },
	-- where the ten coins lie, first those on the way to the landmark. Each moves to the next free spot by itself.
	coins = {
		{ 2, 44, deck = true }, { 5, 22, deck = true }, { 8, -18 }, { -34, -25 }, { -62, -43 },
		{ 47, 30, deck = true }, { 78, -26 }, { 18, -60 }, { -24, -76 }, { 98, -50 },
	},
}
