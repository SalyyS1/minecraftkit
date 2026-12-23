--!strict
-- The plan of this world. make.luau builds it: change places here, not there. x runs to the right, z towards the visitor.
return {
	-- the ready arrangement of the kit it stands on (rbx parts --world lists all), and its options
	place = "main-street",
	with = {},
	-- the board with the name of the game
	sign = { x = -14, z = 68, face = { 0, 92 }, w = 10, glow = 1.8 },
	-- where the ten coins lie, first those on the way to the landmark. Each moves to the next free spot by itself.
	coins = {
		{ 2, 66 }, { 15, 48 }, { -13, 30 }, { 4, 12 }, { -18, 2 },
		{ -8, -20 }, { -34, -34 }, { -14, -48 }, { -38, -66 }, { -22, -84 },
	},
}
