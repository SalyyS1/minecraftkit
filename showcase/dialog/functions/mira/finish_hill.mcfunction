execute unless score @s seasons.quest matches 1 run return run function seasons:ui/close
execute unless score @s seasons.found matches 3 run return run function seasons:ui/close
execute unless function seasons:lib/near_mira run return run function seasons:ui/close
scoreboard players set @s seasons.quest 2
scoreboard players set @s seasons.path 2
scoreboard players add @s seasons.petals 25
scoreboard players add @s seasons.points 1
give @s minecraft:cherry_sapling 1
function seasons:mira/celebrate
function seasons:ui/open {page:"mira/end_hill"}
