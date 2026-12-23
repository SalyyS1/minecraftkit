--!strict
-- The plan of this world. make.luau builds it: change places here, not there. x runs to the right, z towards the visitor.
return {
	-- the ready arrangement of the kit it stands on (rbx parts --world lists all), and its options
	place = "camp",
	with = {},
	-- the board with the name of the game
	sign = { x = 22, z = 70, face = { 10, 94 }, glow = 1.2 },
	-- where the ten coins lie, first those on the way to the landmark. Each moves to the next free spot by itself.
	coins = {
		{ 7, 70 }, { 14, 46 }, { 6, 20 }, { 8, -30 }, { -26, 8 },
		{ -30, 26 }, { 40, 14 }, { 66, -34 }, { -16, 56 }, { -28, -38 },
	},
}
