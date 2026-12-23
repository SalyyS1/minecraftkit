--!strict
-- What the game keeps of a player, with the value a new player starts with. Only numbers, texts, true/false and tables of them.
-- A new field here reaches old saves by itself. Renaming or changing one needs a step in Migrations.luau.
return {
	coins = 0, -- money of the game
	found = {} :: { [string]: boolean }, -- coins of the round that is running
	rounds = 0, -- how often this player has lit the light
	best = 0, -- fastest round in seconds, 0 = none yet
	steps = {} :: { [string]: number }, -- first steps of a new player and the second in which each was done
}
