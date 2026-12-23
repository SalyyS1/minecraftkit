--!strict
-- The plan of this world. make.luau builds it: change places here, not there. x runs to the right, z towards the visitor.
return {
	-- the ready arrangement of the kit it stands on (rbx parts --world lists all), and its options
	place = "village",
	with = { landmark = "keep" },
	-- the board with the name of the game
	sign = { x = -8, z = 73, face = { -31, 96 } },
	-- where the ten coins lie, first those on the way to the landmark. Each moves to the next free spot by itself.
	coins = {
		{ -27, 80 }, { -16, 62 }, { -9, 42 }, { -3, 22 }, { -14, 2 }, { 12, -14 },
		{ 5, -40 }, { 10, -66 }, { 18, -96 }, { 28, -124 },
	},
}
