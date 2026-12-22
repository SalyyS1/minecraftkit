execute unless score @s seasons.quest matches 0 run return run function seasons:ui/close
execute unless function seasons:lib/near_mira run return run function seasons:ui/close
scoreboard players set @s seasons.quest 1
scoreboard players set @s seasons.found 0
tag @s remove seasons.found_1
tag @s remove seasons.found_2
tag @s remove seasons.found_3
playsound minecraft:block.note_block.chime player @s ~ ~ ~ 1 1.4
function seasons:ui/open {page:"mira/accepted"}
