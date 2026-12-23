--!strict
-- The plan of this world. make.luau builds it: change places here, not there. x runs to the right, z towards the visitor.
return {
	-- the ready arrangement of the kit it stands on (rbx parts --world lists all), and its options
	place = "village",
	with = {},
	-- the board with the name of the game
	sign = { x = 15, z = 98, face = { 6, 122 } },
	-- where the ten coins lie, first those on the way to the landmark. Each moves to the next free spot by itself.
	coins = {
		{ 2, 94 }, { 8, 62 }, { 28, 18 }, { -33, 0 }, { -5, -48 }, { -26, -72 },
		{ 60, -28 }, { 66, -84 }, { -78, -14 }, { 24, 68 },
	},
}
