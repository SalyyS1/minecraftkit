--!strict
-- The plan of this world. make.luau builds it: change places here, not there. x runs to the right, z towards the visitor.
return {
	-- the ready arrangement of the kit it stands on (rbx parts --world lists all), and its options
	place = "orbit-garden",
	with = {},
	-- the board with the name of the game
	sign = { x = -11.4, z = 33.6, face = { 2, 50 }, deck = true, lift = 3.2, w = 7, h = 2.2, high = 0.6, glow = 1.4 },
	-- where the ten coins lie, first those on the way to the landmark. Each moves to the next free spot by itself.
	coins = {
		{ 0, 31 }, { 6, 23 }, { 18, 6 }, { 15, -14 }, { 0, -20 }, { -15, -14 },
		{ -26, 2 }, { -40, -10 }, { 8, -44 }, { 41, 8 },
	},
}
