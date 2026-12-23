--!strict
-- Every sentence a player can read, in one place, so that it can be changed and translated without touching code.
-- {coins}, {time} and {name} are filled in by the game.
return table.freeze({
	find = "Find the coins",
	bring = "Bring them to the light",
	burning = "The light burns!",
	first = "It burns! Your time: {time}",
	best = "Your fastest light: {time}",
	slower = "It burns again: {time}. Your best is {time2}",
	paused = "It burns again! With a break in between there is no time",
	missing = "You still need {coins} more",
	other = "{name} has lit the light",
})
