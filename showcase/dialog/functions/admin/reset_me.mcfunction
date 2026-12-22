# Start over: purse, quest, gifts, stars, card and language of the player who runs it.
function seasons:stars/forget
attribute @s minecraft:movement_speed modifier remove seasons:card
team leave @s
tag @s remove seasons.isle_spring
tag @s remove seasons.isle_summer
tag @s remove seasons.isle_autumn
tag @s remove seasons.isle_winter
scoreboard players reset @s seasons.petals
scoreboard players reset @s seasons.lang
scoreboard players reset @s seasons.path
