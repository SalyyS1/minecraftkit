--!strict
-- The plan of this world. make.luau builds it: change places here, not there. x runs to the right, z towards the visitor.
return {
	-- the ready arrangement of the kit it stands on (rbx parts --world lists all), and its options
	place = "night-lane",
	with = {},
	-- the board with the name of the game
	sign = { x = 20.6, z = 60, face = { 4, 80 }, w = 7, h = 2.4, glow = 1.4 },
	-- where the ten coins lie, first those on the way to the landmark. Each moves to the next free spot by itself.
	coins = {
		{ 2, 58 }, { -7, 46 }, { 8, 40 }, { 0, 22 }, { -7, 4 }, { 7, -14 },
		{ -4, -34 }, { 6, -56 }, { -6, -76 }, { 2, -98 },
	},
}
