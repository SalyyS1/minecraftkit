--!strict
-- The plan of this world. make.luau builds it: change places here, not there. x runs to the right, z towards the visitor.
return {
	-- the ready arrangement of the kit it stands on (rbx parts --world lists all), and its options
	place = "plaza",
	with = {},
	-- the board with the name of the game
	sign = { x = -6, z = 78, face = { -34, 98 }, glow = 1.6 },
	-- where the ten coins lie, first those on the way to the landmark. Each moves to the next free spot by itself.
	coins = {
		{ -22, 74 }, { -6, 50 }, { -22, 14 }, { 24, -14 }, { -20, -22 },
		{ 0, -64 }, { -62, 40 }, { 62, 36 }, { 72, -36 }, { -70, -40 },
	},
}
